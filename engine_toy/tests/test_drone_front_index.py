"""Check the machined machine and its placed graph, including live contact ports."""
import numpy as np
import pytest

pytest.importorskip("camera_designer.volume_march")
from drone_mirror_block import build,BAND
from drone_front_index import SHUTTERS
from drone_slip import inspect_rim
from drone_electrophorus import contacts
from light_table_scene import compose,Placement
from part_motion import articulation
from studio_witness import failure,absorption


def parts(index,route,closed=()):
    return build((0.,0.),("open","open"),True,route=="both",index=index,route=route,
                 cap="flat",closed=closed)


def test_alternate_index_does_not_turn_feed():
    feeds=[]
    for index,route,sign in (("near_far","pickoff",1),("far_near","through",-1)):
        m=parts(index,route,("ir","finder_through"))
        body={p.identity:p for p in m.parts}
        for k,d in (("near",sign),("far",-sign)):
            lens=body["extreme."+k+".glass"]
            np.testing.assert_allclose(lens.position[1:],[0.,d*BAND*.001],atol=1e-15)
            assert lens.attributes["carrier"]=="index.rotor"
        assert body["slide.reflector"].attributes["inserted"]==(route=="pickoff")
        assert not body["slide.plate"].attributes["inserted"]
        feeds.append([p.position for p in m.parts if p.part_role=="scanner-rim"])
        assert len(feeds[-1])==2
        assert body["armor.shell"].attributes["route"]==route
        assert body["finder.through.chip"].attributes["sensor"]["shutter_closed"]
        assert not body["finder.pickoff.chip"].attributes["sensor"]["shutter_closed"]
        assert body["gate.ir.1"].attributes["closed"]
    np.testing.assert_array_equal(*feeds)


def test_journal_contacts_gates_and_index_parent():
    m=parts("standard","both",SHUTTERS)
    g=compose([Placement("head",m,(1.,2.,3.),((0,1,0),(0,0,1),(1,0,0)))])
    by={n["identity"]:n for n in g["nodes"]}
    shell=by["head/armor.shell"]
    inspection=inspect_rim(g,shell["induction_contacts"])
    assert (inspection["tracks"],inspection["pickups"])==(2,4)
    assert inspection["isolated_with_brushes_lifted"]
    assert all(n["closed"] for n in g["nodes"] if n.get("part_role")=="microshutter")
    assert by["head/slide.plate"]["inserted"]
    assert by["head/index.rotor"]["joint"]["parent"]=="head/armor.shell"
    articulation(g)
    assert contacts(m,0.)=={"chassis":"electro.sector00","collector":"electro.sector08"}
    assert contacts(m,11.25)=={}
    assert contacts(m,180.)["collector"]=="electro.sector00"


def test_no_invented_absorption_or_failure():
    card=dict(material="elastomer",stretch=2.5,rest_wall_m=.00020)
    a=absorption("elastomer",np.array([450.,532.])*1.e-9,[dict(nm=532.,R=.1,T=.6)])
    assert np.isnan(a[0]) and a[1]==pytest.approx(.3)
    history=np.array([[300,305],[320,300],[320,305]])
    times=[0.,.05,.1]
    assert failure(card,history,times)["status"]=="unknown"
    rule=dict(card,source="synthetic test",temperature_k=310.,dwell_s=.05)
    assert failure(card,history,times,rule)["status"]=="limit crossed"
    assert failure(card,history,times,dict(rule,stretch=2.))["status"]=="unknown"
    assert failure(card,history,times,dict(rule,dwell_s=.1))["status"]=="below reference"


@pytest.mark.parametrize("index",["standard","near_far","far_near"])
@pytest.mark.parametrize("closed",[False,True])
def test_projected_clearance(index,closed):
    """Shoot parallel pupil packets into the physical shutters and guide rails."""
    from contextlib import closing
    from camera_designer import volume_march as vm
    from vehicle_mesh import _node_solid_geometry
    from drone_mirror_block import X,Y,Z
    m=parts(index,"both",SHUTTERS if closed else ())
    by={n["identity"]:n for n in m.build_graph()["nodes"]}
    gates=[_node_solid_geometry(n)[0].reshape(-1,3,3) for n in by.values()
           if n["part_role"] in ("microshutter","shutter-rail")]
    shield=_node_solid_geometry(by["guard.shield"])[0].reshape(-1,3,3)
    i=np.arange(1024)+.5
    angle=np.pi*(3.-np.sqrt(5.))*i
    uv=np.sqrt(i/len(i))[:,None]*(np.cos(angle)[:,None]*Y+np.sin(angle)[:,None]*Z)
    points=[]
    for key in SHUTTERS:
        if key=="ir":
            radius,centre=4.50,np.zeros(3)
        elif key.startswith("finder_"):
            objective=by["finder."+key[7:]+".objective"]
            radius,centre=1.14,np.array(objective["reference_position"])*1000.
        else:
            radius=2.17 if index=="standard" else 1.91
            centre=(1 if key=="pickoff" else -1)*Z*BAND
        points.append(.001*(centre*(Y+Z)+radius*uv))
    points=np.vstack(points)
    with closing(vm.Body(np.vstack(gates),closed=False)) as solid:
        faces,_=solid.nearest(points,np.tile(X,(len(points),1)))
    np.testing.assert_array_equal((faces.reshape(-1,len(i))>=0).sum(1),
                                  np.full(len(SHUTTERS),len(i) if closed else 0))
    if not closed:
        # A polygonal bore's clear disk is bounded by the apothem. Report
        # clipping at its vertices separately from travel of the gates.
        with closing(vm.Body(shield,closed=False)) as solid:
            faces,_=solid.nearest(points,np.tile(X,(len(points),1)))
        clipped=faces.reshape(-1,len(i))>=0
        assert not clipped[:,np.sqrt(i/len(i))<np.cos(np.pi/80)].any()
        assert not clipped[SHUTTERS.index("ir")].any()


@pytest.mark.parametrize("route,expected",[
    ("both","slide.plate"),("pickoff","slide.reflector"),("through","fold.through")])
def test_first_intercept_on_the_selector(route,expected):
    """The inserted glass, inserted mirror or rear fold must meet the input first."""
    from contextlib import closing
    from camera_designer import volume_march as vm
    from vehicle_mesh import _node_solid_geometry
    from drone_mirror_block import X,Y,Z
    graph=parts("standard",route).build_graph()
    names=[]
    meshes=[]
    for n in graph["nodes"]:
        if n["identity"].startswith(("slide","fold.through")):
            mesh=_node_solid_geometry(n)[0].reshape(-1,3,3)
            meshes.append(mesh)
            names.extend([n["identity"]]*len(mesh))
    i=np.arange(1024)+.5
    t=np.pi*(3.-np.sqrt(5.))*i
    start=.019*X+.0018*np.sqrt(i/len(i))[:,None]*(np.cos(t)[:,None]*Y+np.sin(t)[:,None]*Z)
    with closing(vm.Body(np.vstack(meshes),closed=False)) as solid:
        face,_=solid.nearest(start,np.tile(X,(len(i),1)))
    assert np.all(face>=0)
    assert set(np.asarray(names)[face])=={expected}


def test_mirror_shoes_travel_with_flats_and_stop_at_the_rails():
    from drone_mirror_block import translations
    for common,spacing in ((0.,1000.),(0.,-1000.),(500.,0.),(-500.,0.)):
        m=build((0.,0.),("open","open"),True,True,common_um=common,spacing_um=spacing)
        nodes={p.identity:p for p in m.parts}
        for eye,k in (("pickoff",1),("through",-1)):
            flat,=(p for p in m.parts if p.part_role=="scan-flat" and p.attributes["eye"]==eye)
            shoe=nodes["scan."+eye+".shoe1"]
            assert flat.attributes["carrier"]==shoe.identity
            assert flat.position[2]==pytest.approx(shoe.position[2])
            shift=translations(common,spacing)[eye]
            assert shoe.position[2]==pytest.approx((k*BAND+shift)*.001)
            stop=nodes["scan."+eye+".limit1."+str(int(np.sign(shift)))]
            assert abs(shoe.position[2]-stop.position[2])==pytest.approx(
                    shoe.half_extent_m[2]+stop.half_extent_m[2])
        articulation(m.build_graph())
    with pytest.raises(ValueError):
        translations(1.,1000.)


def test_angled_chief_rays_meet_and_retain_aperture_clearance():
    from drone_mirror_block import X,Z,PICK,FOLD,FACE,mirror_poses,mirror_basis
    from drone_scan_head import MirrorSurface,bounce
    goal=np.array([491.,1.,.5])
    poses=mirror_poses((0.,0.),target_mm=goal)
    for eye,x,k in (("pickoff",PICK,1),("through",FOLD,-1)):
        centre=(x*X+k*BAND*Z)*.001
        basis=mirror_basis((X-k*Z)/np.sqrt(2),*poses[eye])
        p,d,_=bounce(MirrorSurface(r_max=.0033),basis,centre,x*.001*X,k*Z)
        pos=p*1000.
        np.testing.assert_allclose(pos+d*(goal[0]-x)/d[0],goal,atol=1e-10)
        assert np.linalg.norm((pos+d*(FACE-x)/d[0]-k*BAND*Z)[1:])<1.91
    with pytest.raises(ValueError,match="mechanical"):
        build((0.,0.),("open","open"),True,True,target_mm=[91.,0.,0.])


def test_sensor_face_and_texture_are_real_geometry():
    from studio_witness import sensor_placement,witness_node
    from scatter_return import _mesh
    from drone_mirror_texture import texture
    from vehicle_mesh import _node_solid_geometry
    from camera_designer import volume_march as vm
    from contextlib import closing
    target=np.array([.091,0.,0.])
    g=compose([sensor_placement(target,.021)])
    g["calibration_origin_m"]=[0.,0.,0.]
    n=witness_node(g)
    assert n["sensor"]["face_normal"]==[-1.,0.,0.]
    np.testing.assert_allclose(n["ports"][0]["position"],target,atol=1.e-12)
    mesh=_mesh(g,n)
    np.testing.assert_allclose(mesh.min(axis=(0,1)),[.091,-.021,-.021],atol=1e-8)
    np.testing.assert_allclose(mesh.max(axis=(0,1)),[.092,.021,.021],atol=1e-8)
    spec=texture(34,70.5)
    head=build((0.,0.),("open","open"),True,True,splitter=spec)
    tiles=[n for n in head.build_graph()["nodes"] if n["part_role"]=="splitter-stripe"]
    assert len(tiles)==34
    centres=np.asarray([n["reference_position"] for n in tiles])
    np.testing.assert_allclose(np.diff(centres[:,1]),.00015,atol=1e-12)
    points=centres.copy()
    points[:,0]=.019
    with closing(vm.Body(np.vstack([_node_solid_geometry(n)[0].reshape(-1,3,3) for n in tiles]),closed=False)) as solid:
        origins=np.vstack([points,points+[0.,.000075,0.]])
        faces,_=solid.nearest(origins,np.tile([1.,0.,0.],(len(origins),1)))
        assert (faces[:34]>=0).all() and (faces[34:]<0).all()


def test_mirror_solver_obeys_locks_and_controller_keeps_independent_settings():
    from diagram_tuner import checked,controlled,control_description
    from drone_mirror_texture import fit_settings
    s=checked(dict(field="projector",scanner=True,cased=True,finder=True,wheels=["open","open"],
                   range_mm=500,sample="sensor",common_um=20.,spacing_um=60.,cap="flat"))
    plate=dict(target_x_m=.491)
    for choice in control_description()["choices"]:
        moved=controlled(s,choice["changes"])
        assert moved["common_um"]==20. and moved["cap"]=="flat"
        assert moved["stereo"]==(moved["route"]=="both")
    for invalid in (dict(split_ratio=.5),dict(common_um=500.),dict(trim_deg=[2.,0.,0.,0.])):
        with pytest.raises(ValueError):
            controlled(s,invalid)
    partial=fit_settings(plate,s,["p_fast"])
    assert partial["changes"]["trim_deg"][1:]==s["trim_deg"][1:]
    assert partial["final_miss_mm"][0]<partial["initial_miss_mm"][0]
    assert partial["final_miss_mm"][1]==partial["initial_miss_mm"][1]
    assert set(partial["changes"])=={"trim_deg"}
    both=fit_settings(plate,s,["p_fast","p_slow","t_fast","t_slow"])
    assert both["chief_separation_mm"]<.02
    assert set(both["changes"])=={"trim_deg"}
    with pytest.raises(ValueError):
        fit_settings(plate,s,[])
    with pytest.raises(ValueError):
        fit_settings(plate,s,["width_um"])
    with pytest.raises(ValueError):
        fit_settings(plate,controlled(s,dict(route="through")),["p_fast"])

