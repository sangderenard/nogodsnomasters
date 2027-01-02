"""Bench survey with the stand held fixed and the hull indexed on its docking joint.

Only the acquisition side reads the product stage. The mapper receives encoder
angles, calibrated exit rays, ranges and radiometry in the starting hull frame.
"""
from contextlib import closing
from pathlib import Path
import json
import numpy as np

from drone_thruster_pack import _turn, _pose
from drone_studio import fixture, UP
from drone_survey_head import seated, package, IN_SOCKET
from drone_scan_head import Raster, station, mirror_basis, bounce, MirrorSurface
from drone_five_projector import Projector
from drone_imaging import BANDS_NM, diffuse_table
from drone_accessory_ring import MID, BACK, FRONT, WALL, MM
from drone_scan import SIDE
from diagram_emission import Terminal
from drone_range_focus import card_flights
from camera_designer.light_bake import LightBake


def mount(bank_dir, out, stops):
    """Seat the real assembly, then index the attached stand and read its joint."""
    from machine_object_export import json_graph
    from dark_studio_bench import _aim_plus_z
    source = json.loads((bank_dir/"experiment.json").read_bytes())
    lens = Projector(card_mm=50,focus_mm=5.5,cased=True,exit_mm=4.8)
    # This archived survey calibrates the single two-flat bench pupil only.
    head = seated(package(source["bank"],source["optics"],projector=lens,driven=False))
    machine = fixture(forward_head=head,dock_stops=stops)
    doc = machine.document
    if not doc["dock_connected"]:
        raise ValueError("Stand is not locked")
    def part(role):
        node, = (n for n in doc["nodes"] if n.get("placement")=="forward" and n.get("part_role")==role)
        return node
    socket = part("ball-socket")
    centre = np.asarray(socket["reference_position"])
    origin = np.array([0.,doc["hull_height_m"],0.])
    frame = np.asarray(_aim_plus_z(np.zeros(3),np.asarray(socket["lathe_axis"])))
    axis = part("exit-fold")
    datum = frame.T@(np.asarray(axis["reference_position"])-centre)
    from drone_scan_head import PIVOT, OFFSET
    np.testing.assert_allclose(datum,IN_SOCKET@(PIVOT+OFFSET),atol=1e-12)
    pupil, = {n["aperture_m"] for n in doc["nodes"] if n.get("placement")=="forward"
              and n.get("part_role")=="receiver-stop"}
    out.mkdir(parents=True,exist_ok=True)
    (out/"mounted.json").write_text(json.dumps(json_graph(doc),separators=(",",":"),allow_nan=False))
    info = dict(pivot_m=(centre-origin).tolist(),frame=frame.tolist(),height_m=float(origin[1]),
                aperture_m=pupil,stops=doc["dock_sweep"],instrument=doc["forward_optics"],
                components=len(doc["nodes"]),clock_contact=any(e["identity"]=="flightlight.sync" for e in doc["edges"]))
    (out/"encoders.json").write_text(json.dumps(info,indent=2))
    return info



def calibrate(incident, protected, out):
    """One measured near-axis flight per colour through both flats at all 1,024 strobes."""
    from drone_scan_head import OFFSET
    from drone_map import unit
    from drone_scan_head import scanner
    pre,cover = LightBake(incident),LightBake(protected)
    instrument = Terminal(cover)
    if (instrument.slot!="open" or not instrument.protected or pre.meta["notes"].get("scan_deg") is not None
            or pre.meta["notes"]["drawing"]!=instrument.notes["drawing"]):
        raise ValueError("Match the pre-mirror bake and the protected open head")
    proj = Projector(**instrument.notes["drawing"])
    p,q,w,arm = card_flights(pre)
    d = unit(q-p)
    # Use genuine T5 samples, without inventing five identical coaxial rays.
    names = ["laser-red","laser-green","laser-blue","laser-nir","laser-uv"]
    chosen = []
    for name in names:
        index = np.flatnonzero((arm==pre.meta["sources"].index(name))&(w>0)&(d[:,0]>0))
        chosen.append(index[np.argmax(d[index,0])])
    p,d = p[chosen],d[chosen]
    rig = station(proj)
    raster = Raster(rig,clock="camera",phase_deg=90./SIDE)
    flat, = raster.mirrors
    fold, = (n for n in rig["nodes"] if n.get("part_role")=="exit-fold")
    def optical_surface(part):
        return (MirrorSurface(r_max=part["clear_radius_m"]),
                np.subtract(part["reference_position"],rig["calibration_origin_m"]),
                np.asarray(part["face_normal"]))
    a,pa,na = optical_surface(flat)
    b,pb,nb = optical_surface(fold)
    basis_b = mirror_basis(nb,0.,0.)
    frame,angles,barrier = raster.schedule(flat)
    lane = []
    for nm in BANDS_NM:
        k, = np.flatnonzero(np.isclose(instrument.waves*1.e9,nm,atol=1.e-7,rtol=0))
        lane.append(k)
    parts = scanner(proj,finder=True,wheels=["open","open"],protected=True).parts
    wheel, = (n for n in parts if n.part_role=="beam-wheel")
    stops = [(BACK-WALL/2,2.61*MM),(MID-1,wheel.attributes["aperture_m"]),
             (MID+1,wheel.attributes["aperture_m"]),(FRONT+WALL/2,2.61*MM)]
    records = []
    for i,(s,angle) in enumerate(zip(frame.slices,angles,strict=True)):
        basis = mirror_basis(na,*angle)
        if not s.flash_active or not s.sensor_integrating:
            raise ValueError("Incomplete exposure")
        for j,(start,ray) in enumerate(zip(p,d)):
            reflected = bounce(a,basis,pa,start,ray)
            if reflected is None:
                continue
            reflected = bounce(b,basis_b,pb,*reflected[:2])
            if reflected is None:
                continue
            at,direction,_ = reflected
            def reach(x):
                return at+direction*((x-at[0])/direction[0])
            if direction[0]<=0 or any(np.linalg.norm((reach(x*MM)-OFFSET)[1:])>radius for x,radius in stops):
                continue
            records.append((at,reach(instrument.x),s.flash_weight*flat["reflectance"]*fold["reflectance"],
                            lane[j],j,i,-1))
    raster.coordinator.finish_frame()
    keys = ("start_m","end_m","power","lane","source","bounce","hit_triangle")
    streams = instrument.window({key:np.asarray(x) for key,x in zip(keys,zip(*records))})
    beyond = streams["end_m"][:,0]>instrument.exit
    x,y = streams["start_m"][beyond],streams["end_m"][beyond]
    direct = unit(y-x)
    origins = x+direct*((instrument.exit-x[:,0])/direct[:,0])[:,None]
    # Reverse the return strokes before building cells. Retain the slice identities.
    index = np.arange(SIDE**2).reshape(SIDE,SIDE)
    index[1::2] = index[1::2,::-1].copy()
    sites = (streams["source"][beyond],streams["bounce"][beyond])
    shape = (len(lane),len(angles))
    exits = np.full((*shape,3),np.nan)
    dirs = np.full_like(exits,np.nan)
    energy = np.zeros(shape)
    exits[sites],dirs[sites],energy[sites] = origins,direct,streams["power"][beyond]
    # Rim clipping is a measurement. Leave those sites dark and keep their
    # slice addresses so adjacent returns cannot fill the holes.
    print("Open sites per band",(energy>0).sum(1),flush=True)
    if not np.all(energy[1]>0):
        raise ValueError("Select a fully transmitted reference raster")
    data = dict(exit_m=exits[:,index],direction=dirs[:,index],throughput=energy[:,index],
        slice_id=index,angle_deg=angles[index],time_s=np.asarray(raster.times[0])[index],
        exposure_s=frame.t1-frame.t0,bands_nm=BANDS_NM,selected_flights=chosen,
        input_position_m=p,input_direction=d,clock=raster.clock)
    np.savez_compressed(out/"raster.npz",**data)
    print("Transmitted",len(direct),"camera seconds",data["exposure_s"],"angular spread",
          np.ptp(np.rad2deg(np.arctan2(dirs[1,:,1:],dirs[1,:,:1])),axis=0),flush=True)
    return data



def socket_raster(bake,eye,*,side=SIDE):
    """Step the socket, holding the scan flats still. Calibrate at the outer cap.

    One measured near-axis pilot flight per band, just as for calibrate().
    A site here is a separate stationary pointing, not a 1/1024 exposure.
    No divergence, elapsed slew time or detector SNR is inferred by this pass.
    """
    from diagram_emission import Emission
    from drone_mirror_block import EYES
    from drone_thruster_pack import TRAVEL_DEG
    meta=bake.meta["notes"]
    if eye not in dict(EYES) or not meta.get("driven") or meta.get("wheels")!=["open","open"]:
        raise ValueError("Use a fitted mirror block and open service wheels")
    if meta["route"] not in (eye,"both") or eye in meta["closed"]:
        raise ValueError("Selected exit is closed")
    if type(side) is not int or side<2:
        raise ValueError("A square of at least two pointings per side is required")
    data=Emission(bake).saved(bake).bake()
    selected=[]
    for nm in BANDS_NM:
        good=((data["exit_yz_m"][:,1]*dict(EYES)[eye]>0)&
              (np.abs(data["wave_m"]*1e9-nm)<1e-6)&(data["fraction"]>0))
        candidates=np.flatnonzero(good)
        if not candidates.size:
            raise ValueError(f"No calibrated {nm:g} nm flight through {eye}")
        selected.append(candidates[np.argmax(data["direction"][good,0])])
    p=np.column_stack([np.full(len(selected),data["exit_x_m"]),data["exit_yz_m"][selected]])
    d=data["direction"][selected]
    grid=np.linspace(-TRAVEL_DEG,TRAVEL_DEG,side)
    bases=np.array([[IN_SOCKET.T@a@b@IN_SOCKET for y in grid for a,b in [_pose(x,y)]]
                    for x in grid])
    return dict(exit_m=np.einsum("abij,kj->kabi",bases,p),
        direction=np.einsum("abij,kj->kabi",bases,d),
        throughput=np.broadcast_to(data["fraction"][selected,None,None],(len(selected),side,side)).copy(),
        bands_nm=BANDS_NM,selected_flights=selected,pointing_deg=grid,
        source_job=data["job"],eye=eye,mode="socket-stepped")


def pose(cal,info,pitch,pan,hull_deg):
    """Map the probe exits through the two socket axes and about the stationary dock."""
    tilt,turn = _pose(pitch,pan)
    hull = _turn(UP,hull_deg)
    basis = hull@info["frame"]@tilt@turn@IN_SOCKET
    return (hull@info["pivot_m"]+cal["exit_m"]@basis.T,cal["direction"]@basis.T)


def cast(worker,origin,ray,active):
    import drone_scan
    from scatter_experiment import measure_batch
    packed = np.zeros((1,1,int(active.sum()),drone_scan.INTENT_WORDS),np.float32)
    packed[0,0,:,:3] = origin[active]
    packed[0,0,:,3:6] = ray[active]
    scan = measure_batch(worker,drone_scan.tag_batch(packed))
    distance = np.full(active.shape,np.nan)
    hit = np.full(active.shape,-1,dtype=int)
    distance[active] = scan.range_m.ravel()
    hit[active] = scan.triangle.ravel()
    return distance,hit


def environment(stage,product_deg,info):
    """Split the stationary scene from the archived subject, checking the import ordering."""
    meta = json.loads((stage/"stage.json").read_bytes())
    request = json.loads((stage/"product-request.json").read_bytes())
    asset, = request["objAssets"]
    if not np.isclose(meta["scale"],1.) or asset["digest"]!=meta["shot"]:
        raise ValueError("Need the same full-scale product stage")
    tri = np.fromfile(stage/"stage.f64","<f8").reshape(-1,3,3)
    rows = np.fromfile(stage/"rows.i32","<i4")
    if len(tri)!=meta["faces"] or len(rows)!=len(tri):
        raise ValueError("Truncated stage")
    end = len(tri)-meta["subjectFaces"]
    product = np.array(asset["geometry"]["vertices"]).reshape(-1,3,3)
    # The OBJ importer centres and normalises its source. Invert exactly the
    # two-box placement published by drone_stage before checking all faces.
    box = meta["box"]
    k = (box["max"][0]-box["min"][0])/np.ptp(product[:,:,0])
    metres = (product-product.min((0,1)))*k+box["min"]
    np.testing.assert_allclose(tri[end:]-meta["origin"],metres,atol=1.e-7,rtol=0.)
    # Transform only the simulator's world. The acquisition and mapper stay in
    # the zero-encoder frame, with no access to the product shot origin or yaw.
    world = (tri[:end]-meta["origin"])@_turn(UP,product_deg)-info["height_m"]*UP
    pbr = np.fromfile(stage/"stage-pbr.f64","<f8").reshape(-1,16)
    return world,diffuse_table(pbr,BANDS_NM)[rows[:end]]


def body_mesh(out,info):
    """Self-occlusion with the actual chassis, arms, lighting and docking equipment."""
    import engine_mesh
    doc = json.loads((out/"mounted.json").read_bytes())
    # Optical clearance up to the protective glass is handled by the two
    # mirrors and cover. Other seats lie behind the chassis.
    doc["nodes"] = [n for n in doc["nodes"] if n.get("placement")=="craft"]
    ids = {n["identity"] for n in doc["nodes"]}
    doc["edges"] = [e for e in doc["edges"] if e["a"] in ids and e["b"] in ids]
    mesh = engine_mesh.merge_engine_meshes(engine_mesh.build_engine_mesh(doc))
    return mesh.tri_vertices()-info["height_m"]*UP


def first_return(distance,hit,d,normal,albedo,aperture,throughput):
    valid = hit>=0
    band = np.broadcast_to(np.arange(len(BANDS_NM))[:,None,None],hit.shape)
    cosine = np.abs(np.sum(normal[hit[valid]]*d[valid],axis=-1))
    incidence = np.full(hit.shape,np.nan)
    incidence[valid] = albedo[hit[valid],band[valid]]*cosine
    return incidence*(aperture/distance)**2*throughput


def capture(stage,out,*,product_deg,pitches,pan=0.,label="pass"):
    """One five-line timed raster at each settled pose. T1 gives direct first-return range."""
    import pygame,drone_scan
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    info = json.loads((out/"encoders.json").read_bytes())
    cal = dict(np.load(out/"raster.npz"))
    scene,albedo = environment(stage,product_deg,info)
    chassis = body_mesh(out,info)
    print("Stationary triangles",len(scene),"chassis",len(chassis),flush=True)
    normal = np.cross(scene[:,1]-scene[:,0],scene[:,2]-scene[:,0])
    normal /= np.linalg.norm(normal,axis=1,keepdims=True)
    root = Path(volume_march.__file__).resolve().parents[1]
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        with closing(drone_scan.T1Scanner(root,drone_scan.scene_buffers(chassis,_build_gpu_bvh))) as worker:
            allowed = {}
            for pitch in pitches:
                o,d = pose(cal,info,pitch,pan,0.)
                active = cal["throughput"]>0
                _,hit = cast(worker,o,d,active)
                allowed[pitch] = active & (hit<0)
                print("Self occluded",pitch,int((hit>=0).sum()),flush=True)
            worker.upload(drone_scan.scene_buffers(scene,_build_gpu_bvh))
            for j,pitch in enumerate(pitches):
                active = allowed[pitch]
                blocked = (cal["throughput"]>0)&~active
                stops = info["stops"]
                dist,flux = [],[]
                for base in range(0,len(stops),12):
                    batch = stops[base:base+12]
                    o,d = map(np.asarray,zip(*(pose(cal,info,pitch,pan,s["hull_deg"]) for s in batch)))
                    distance,hit = cast(worker,o,d,np.broadcast_to(active,o.shape[:-1]))
                    power = first_return(distance,hit,d,normal,albedo,info["aperture_m"],cal["throughput"])
                    dist.append(distance)
                    flux.append(power)
                ranges,received = np.concatenate(dist),np.concatenate(flux)
                np.savez_compressed(out/f"{label}-{j:02d}.npz",pitch=pitch,pan=pan,
                    rotor_deg=[s["rotor_deg"] for s in stops],hull_deg=[s["hull_deg"] for s in stops],
                    blocked=blocked,range_m=ranges,received=received)
                print(label,pitch,"returns",np.isfinite(ranges).sum(),"radiometry",np.isfinite(received).sum(),flush=True)
    finally:
        pygame.display.quit()



def benchmark(stage,out,*,product_deg):
    """Measure wall time and the camera-driven scene clock independently of map fitting."""
    import time,pygame,drone_scan
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    root = Path(volume_march.__file__).resolve().parents[1]
    started = time.perf_counter()
    info = json.loads((out/"encoders.json").read_bytes())
    cal = dict(np.load(out/"raster.npz"))
    scene,albedo = environment(stage,product_deg,info)
    chassis = body_mesh(out,info)
    normal = np.cross(scene[:,1]-scene[:,0],scene[:,2]-scene[:,0])
    normal /= np.linalg.norm(normal,axis=1,keepdims=True)
    grid = np.arange(-18.,19.,3.)
    stationary = [(p,y,0.) for p in grid for y in grid]
    stops = info["stops"]
    sparse = np.round(np.arange(len(grid))*len(stops)/len(grid)).astype(int).tolist()
    order = sparse+[i for i in range(len(stops)) if i not in sparse]
    turning = [(p,0.,stops[i]["hull_deg"]) for i in order for p in grid]
    timing = Raster(station(Projector(card_mm=50,focus_mm=5.5,cased=True,exit_mm=4.8)),
                    clock="camera",phase_deg=90./SIDE)
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        with closing(drone_scan.T1Scanner(root,drone_scan.scene_buffers(chassis,_build_gpu_bvh))) as worker:
            masks = {}
            for p,y,_ in stationary:
                o,d = pose(cal,info,p,y,0.)
                _,index = cast(worker,o,d,cal["throughput"]>0)
                masks[p,y] = (index<0)&(cal["throughput"]>0)
            worker.upload(drone_scan.scene_buffers(scene,_build_gpu_bvh))
            setup = time.perf_counter()-started
            print("setup",setup,"clock",timing.clock,flush=True)
            counts = np.zeros(SIDE**2,dtype=int)
            counts[cal["slice_id"]] = (cal["throughput"]>0).sum(axis=0)
            table = dict(setup_s=setup,clock=timing.clock,passes={})
            for label,plan in (("fixed",stationary),("turn",turning)):
                t0 = timing.coordinator.scene_time_s
                elapsed,deltas,returns,flux = [],[],[],[]
                start = time.perf_counter()
                for k,(p,y,h) in enumerate(plan):
                    frame,angles,barrier = timing.schedule(timing.mirrors[0])
                    if not np.allclose(angles[cal["slice_id"]],cal["angle_deg"],rtol=0,atol=1e-8):
                        raise ValueError("The camera clock departed from its calibrated raster")
                    for s in frame.slices:
                        barrier.record_emission_work_dispatched(s.slice_id,int(counts[s.slice_id]))
                    o,d = pose(cal,info,p,y,h)
                    distance,hit = cast(worker,o,d,masks[p,y])
                    received = first_return(distance,hit,d,normal,albedo,info["aperture_m"],cal["throughput"])
                    timing.coordinator.finish_frame()
                    timing.materialized()
                    timing.finish()
                    timing.barriers.clear()
                    timing.keys.clear()
                    timing.times.clear()
                    timing.angles.clear()
                    returns.append(distance)
                    flux.append(received)
                    deltas.append(timing.coordinator.scene_time_s-t0)
                    elapsed.append(time.perf_counter()-start)
                    if k==0 or (k+1)%120==0 or k==len(plan)-1:
                        print(label,k+1,"wall",round(elapsed[-1],3),"scene",round(deltas[-1],4),flush=True)
                summary = dict(frames=len(plan),scene_s=deltas[-1],wall_s=elapsed[-1],
                    equal_frames=len(stationary),equal_scene_s=deltas[len(stationary)-1],
                    equal_wall_s=elapsed[len(stationary)-1],self_clipped=int(sum((~masks[p,y]&(cal["throughput"]>0)).sum() for p,y,h in plan)))
                table["passes"][label] = summary
                np.savez(out/(label+"-timed.npz"),pose_deg=np.asarray(plan),range_m=returns,received=flux,
                         elapsed_s=elapsed,scene_s=deltas)
                (out/"timing.json").write_text(json.dumps(table,indent=2))
    finally:
        pygame.display.quit()

