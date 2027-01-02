"""The lab receiver's mechanical, optical and measurement contracts."""
from pathlib import Path
import sys
import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def test_two_opposed_guide_bores():
    from drone_passage import Passage
    from vehicle_mesh import _node_solid_geometry
    path = np.outer(np.arange(7)*.03,[0.,0.,1.])
    tube = Passage()
    guides = tube.guides(path,[0.,1.,0.],tracking=False).build_graph()
    assert len(guides["nodes"])==2
    for sign,node in zip((-1.,1.),guides["nodes"],strict=True):
        xyz = _node_solid_geometry(node)[0]
        r = np.hypot(xyz[:,0]-sign*tube.lane_x_m,xyz[:,1]-tube.lane_y_m)
        np.testing.assert_allclose([r.min(),r.max()],[.88,.9])
        assert node["ports"][0]["direction"]==[0.,0.,sign]


def test_plate_and_grating_are_studio_parts():
    import studio_parts
    import optical_bench_parts as lab
    for key in ("plate-beamsplitter","phase-grating"):
        machine = lab.OPTICAL_BENCH_PARTS[key]()
        assert machine.identity==key
        entry = studio_parts.studio_part(key,machine)
        assert any(b.get("optic") for b in entry["bodies"])
        assert any(p["port_role"]=="ground-anchor" for p in entry["ports"])
        assert np.asarray(entry["triangles"]["vertices_m"]).reshape(-1,3)[:,1].min()==pytest.approx(0.)


def test_lossless_plate_sp_energy_and_ghost():
    pytest.importorskip("camera_designer.volume_march")
    from plate_splitter import Plate
    for lam in (365,450,532,632.8,850):
        answer = Plate().measure(lam*1e-9)
        np.testing.assert_allclose(np.sum([answer[k] for k in
            ("primary_sp","through_sp","secondary_sp","residual_sp")],axis=0),1.)
        assert answer["clear_to_edge_m"]>0.
        assert answer["secondary_offset_m"]>.00015
        assert answer["primary_sp"][0]>answer["primary_sp"][1]


def test_phase_head_locks_and_uses_both_glass_faces():
    pytest.importorskip("camera_designer.volume_march")
    from drone_interferometer import cartridge
    from drone_micro import microscope
    from scatter_ball import aimable
    for insert in (microscope(),cartridge()):
        graph = aimable(insert=insert).document
        assert sum(e["identity"]=="receiver.lock" for e in graph["edges"])==1


def test_four_intensity_samples_recover_cross_term_only():
    pytest.importorskip("camera_designer.wave_t4_calibrations")
    from drone_phase_bench import demodulate
    steps = np.arange(4)*1.57149
    a = np.array([.3+.2j,0.,1j])
    b = np.array([1j,1.,0.])
    frames = abs(a+b*np.exp(1j*steps[:,None]))**2
    dc,c = demodulate(frames,steps)
    np.testing.assert_allclose(dc,abs(a)**2+abs(b)**2)
    np.testing.assert_allclose(c,a*np.conj(b),atol=1e-15)
    with pytest.raises(ValueError):
        demodulate(frames,[0.]*4)



def test_all_five_detents_seat_one_source_over_the_common_bore():
    pytest.importorskip("camera_designer.volume_march")
    from drone_laser_wheel import assembly,RADIUS,Y,X
    from light_table_scene import compose
    for i in range(5):
        hub,modules = assembly(i)
        emitters = [n["emitter"] for n in compose(modules)["nodes"] if "emitter" in n]
        assert len(emitters)==5
        selected, = (e for e in emitters if np.linalg.norm(e["face_center_m"]-RADIUS*Y)<1.e-12)
        assert selected["coherence_id"]==i+1
        assert selected["gain"]==0
        np.testing.assert_allclose(selected["direction"],X,atol=1e-12)
        assert sum(p.part_role=="bezel-retainer" for p in hub.parts)==5
    with pytest.raises(ValueError):
        assembly(5)


def test_reducer_focus_and_aperture_energy():
    pytest.importorskip("camera_designer.wave_t4_calibrations")
    from drone_interferometer import WHEEL_HEAD
    from drone_reducer import Reducer,GREEN,pupil
    from light_table_parts import kit
    lens = Reducer()
    lines = np.array([365.,450.,532.,632.8,850.])*1.e-9
    spacing = np.array([lens.spacing(w) for w in lines])
    assert np.all(np.diff(spacing)>0)
    assert lens.spacing(GREEN)==pytest.approx(lens.focal_m-lens.ocular_m)
    info,_ = pupil(GREEN,WHEEL_HEAD,lens)
    assert info["exit_diameter_um"]*1e-6==pytest.approx(kit("cps_beam_d")*lens.ocular_m/lens.focal_m)
    assert 0<info["exit_diameter_um"]*1e-6<2*WHEEL_HEAD.stop
    assert .8<info["admitted"]<info["glass_power"]<1.
    np.testing.assert_allclose(info["at_plate"],info["admitted"],rtol=1e-6)


def test_displacement_uses_only_shared_sensor_sites():
    pytest.importorskip("camera_designer.wave_t4_calibrations")
    from drone_phase_bench import displacement
    delta,wave = -42e-9,532e-9
    a = dict(valid=np.array([True,False,True]),estimate=np.array([1j,1e6,1.e6j]))
    b = dict(valid=np.array([True,True,False]),estimate=np.array([1j*np.exp(4j*np.pi*delta/wave),-1e6,-1.e6j]))
    measured,n = displacement(a,b,wave)
    assert n==1 and measured==pytest.approx(delta,abs=1.e-16)
    b["valid"][0]=False
    with pytest.raises(ValueError):
        displacement(a,b,wave)


def test_detector_rejects_clipping_and_unmodulated_background():
    pytest.importorskip("camera_designer.wave_t4_calibrations")
    from drone_phase_bench import fringe_pixels
    steps = np.arange(4)*np.pi/2
    # Same mean count at all three sites. Only one has both modulation and headroom.
    counts = 512.+200.+np.cos(steps[:,None])*np.array([100.,100.,0.])
    sample = fringe_pixels(counts,512.,steps,np.array([False,True,False]))
    np.testing.assert_array_equal(sample["valid"],[True,False,False])
    assert sample["visibility"][0]==pytest.approx(.5)


def test_wheel_head_and_reducer_have_room_inside_the_optical_train():
    pytest.importorskip("camera_designer.wave_t4_calibrations")
    from drone_laser_wheel import optical_assembly
    from drone_interferometer import WHEEL_HEAD
    head = optical_assembly(1).document
    plate, = (n for n in head["nodes"] if n["part_role"]=="pickoff-plate")
    assert plate["thickness_m"]==pytest.approx(WHEEL_HEAD.plate)
    a,b = (n for n in head["nodes"] if n["part_role"]=="reducer-lens")
    assert b["reference_position"][0]-a["reference_position"][0]==pytest.approx(.01365)
    assert sum(n["part_role"]=="launch-stop" for n in head["nodes"])==1

def test_reducer_snoot_lip_and_opening():
    vm = pytest.importorskip("camera_designer.volume_march")
    from dataclasses import replace
    from drone_interferometer import WHEEL_HEAD,UM
    from drone_reducer import Reducer,GREEN,pupil
    from vehicle_mesh import _node_solid_geometry
    lens = Reducer()
    spec = replace(WHEEL_HEAD,snoot_bore_m=120*UM)
    a,b,r = lens.snoot(spec)
    assert b-a==pytest.approx(450*UM)
    assert r>spec.stop and b==-spec.input_at
    with pytest.raises(ValueError):
        lens.snoot(replace(spec,snoot_bore_m=100*UM))
    nodes = lens.hardware(lens.spacing(GREEN),spec=spec).build_graph()["nodes"]
    tube, = (p for p in nodes if p["part_role"]=="exit-snoot")
    assert tube["material"]=="black_anodize"
    assert tube["aperture_m"]==pytest.approx(r)
    lenses = [p for p in nodes if p["part_role"]=="reducer-lens"]
    assert len(lenses)==2
    for p in lenses:
        vm._check_closed(_node_solid_geometry(p)[0].reshape(-1,3,3))
    bare,_ = pupil(GREEN,WHEEL_HEAD)
    baffled,_ = pupil(GREEN,spec)
    assert baffled["outside_stop"]<bare["outside_stop"]
    assert 0<baffled["admitted"]<baffled["glass_power"]<1
