"""Expose the real telemetry witness card at electrical roll-clock triggers."""
from argparse import ArgumentParser
from contextlib import closing
import json
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Event, Thread
import time

import numpy as np

from camera_designer.light_bake import LightBake
from camera_designer.studio_beam_preview_worker import BeamBursts, _prepare, _roots
from camera_designer.studio_t5_scene import trace_native_studio_beams
from dark_studio_beams import _studio_surface_row
from diagram_pose_schedule import AXES
from drone_thruster_pack import _turn
from light_table_scene import compose
from studio_witness import sensor_placement, witness_node
from telemetry_roll_bench import RollBench, full_turn
from vehicle_mesh import _node_solid_geometry


FORWARD = np.array([1.,0.,0.])
HALF_M = .025
PIXELS = 48
ATOL = 4.e-6


def _publish(path, document):
    staged = path.with_suffix(".json.next")
    staged.write_text(json.dumps(document,allow_nan=False),encoding="utf-8")
    for attempt in range(24):
        try:
            staged.replace(path)
            return
        except PermissionError:
            if attempt == 23:
                raise
            time.sleep(.05)


def prepare_card(bake, work):
    """Append the stock card and base to the exact saved fixture mesh."""
    config = json.loads((bake.folder/"job/config.json").read_bytes())
    fixtures = config["fixtures"]
    parts = bake.meta["notes"]["parts"]
    vertices = np.asarray(fixtures["vertices"],np.float64).reshape(-1,3,3)
    focus = next(part for part in parts if part["role"]=="focus-barrel")
    barrel = vertices[focus["start"]:focus["start"]+focus["count"]].reshape(-1,3)
    axis = (barrel.min(axis=0)+barrel.max(axis=0))/2
    target = axis.copy()
    target[0] = vertices[:,:,0].max()+.100
    card_graph = compose([sensor_placement(target,HALF_M)])
    face = witness_node(card_graph)
    normal = np.asarray(face["sensor"]["face_normal"])
    tangent = np.asarray(face["sensor"]["tangent"])
    up = np.cross(tangent,normal)
    first = len(vertices)
    face_triangles = []
    for node in card_graph["nodes"]:
        mesh = _node_solid_geometry(node)[0].reshape(-1,3,3)
        if node["identity"]==face["identity"]:
            relative = mesh-target
            face_triangles.extend(first+np.flatnonzero(np.max(np.abs(relative@normal),axis=1)<ATOL))
        material = len(fixtures["pbr"])//16
        fixtures["pbr"].extend(_studio_surface_row(node["material"]).tolist())
        fixtures["material_ids"].extend([material]*len(mesh))
        fixtures["vertices"].extend(mesh.ravel().tolist())
        first += len(mesh)
    if not face_triangles:
        raise ValueError("The authored sensor card has no front-face triangles")
    config["triangle_budget"] = first+32
    config_path = work/"fixture.json"
    config_path.write_text(json.dumps(config),encoding="utf-8")
    job = _prepare(bake.folder/"job/subject.npz",config_path,None)
    native = job["fixture_faces"]
    face_ids = native[np.asarray(face_triangles)]
    if np.any(face_ids<0):
        raise ValueError("The native scene culled the sensor face")

    focus_roles = {"aiming-lens", "aiming-lens-cell", "focus-barrel", "focus-cell",
                   "focus-negative", "focus-limit", "exit-stop"}
    rotor = next(row for row in parts if row["part"]=="source-roll/canister.rotor")
    ring = vertices[rotor["start"]:rotor["start"]+rotor["count"]].reshape(-1,3)
    pivot = (ring.min(axis=0)+ring.max(axis=0))/2
    green = next(i for i,name in job["native_to_laser"].items() if name=="laser-green")
    axis = job["scene"][0][green,12:15].astype(float)
    axis /= np.linalg.norm(axis)
    moving = []
    for row in parts:
        name = row["part"]
        sampler = ("/survey/reader/" in name or "/survey/head/forward/" in name) and row["role"] not in focus_roles
        if sampler or name.startswith("bank/") or name in ("source-roll/canister.rotor","cap-spindle/cap.spindle"):
            moving.extend(native[row["start"]:row["start"]+row["count"]])
    moving = np.asarray(moving,dtype=np.int64)
    moving = moving[moving>=0]
    if (not len(moving) or np.intersect1d(moving,face_ids).size
            or not np.isin(list(job["native_to_laser"]),moving).all()):
        raise ValueError("The rotating bank must carry its emitters and leave the card fixed")
    return job,moving,face_ids,axis,pivot,target,tangent,up


def posed_job(job,moving,axis,pivot,angle):
    """Pose the bank geometry and its native launch faces as one rigid group."""
    rotation = _turn(axis,angle%360.)
    geometry,shade,material,vertices,*rest = job["scene"]
    packed = geometry.copy()
    tri = vertices.copy()
    moved = (tri[moving]-pivot)@rotation.T+pivot
    tri[moving] = moved
    # Preserve the scene builder's material and boundary tags in columns 3, 7, 11 and 15.
    packed[moving,0:3] = moved[:,0]
    packed[moving,4:7] = moved[:,1]-moved[:,0]
    packed[moving,8:11] = moved[:,2]-moved[:,0]
    packed[moving,12:15] = geometry[moving,12:15]@rotation.T
    source = job["native_ids"]
    return dict(job,scene=(packed,shade,material,tri,*rest),
                launch_scene=(packed[source],shade[source],material,tri[source]))


def expose(bake,job,moving,face_ids,axis,pivot,target,tangent,up,angle,ray_budget):
    """Expose one frozen trigger pose through the existing native beam worker."""
    posed = posed_job(job,moving,axis,pivot,angle)
    with closing(BeamBursts.from_prepared(posed,gpu=False)) as worker:
        roots, rays = bake.burst(worker,42,ray_budget)
    channels = len(job["wavelengths"])
    image = np.zeros((channels,PIXELS,PIXELS),np.float64)
    arrivals = np.zeros(channels,np.int64)
    launch = np.zeros(channels,np.float64)
    if rays:
        start = rays["bounce"]==0
        launch += np.bincount(rays["lane"][start],weights=rays["power"][start],minlength=channels)
        hit = np.isin(rays["hit_triangle"],face_ids)&((rays["end_m"]-rays["start_m"])@FORWARD>0.)
        delta = rays["end_m"][hit]-target
        xy = np.stack((delta@tangent,delta@up),axis=1)
        inside = np.all(np.abs(xy)<=HALF_M,axis=1)
        mapped = np.clip(np.floor((xy[inside]/(2*HALF_M)+.5)*PIXELS),0,PIXELS-1).astype(int)
        lane = rays["lane"][hit][inside]
        np.add.at(image,(lane,PIXELS-1-mapped[:,1],mapped[:,0]),rays["power"][hit][inside])
        arrivals += np.bincount(lane,minlength=channels)
    total = image.sum(axis=(1,2))
    pixels = np.column_stack(np.nonzero(np.any(image>0.,axis=0)))
    return dict(roots=roots, hits=arrivals.tolist(), received=total.tolist(), launched=launch.tolist(),
                spots=[[int(y),int(x),*image[:,y,x].tolist()] for y,x in pixels])


def card_control(job,face_ids,target):
    """Land one direct native test ray on the card, outside the scanned assembly."""
    roots,_ = _roots(job,42,128,None,triangle_seeds=True)
    indices = [i for i,row in enumerate(roots)
               if job["native_to_laser"][int(row[7])-1]=="laser-green"]
    if not indices:
        raise ValueError("The witness positive control needs a green pen root")
    ray = roots[indices[:1]].copy()
    ray[:,:3] = target-.020*FORWARD
    ray[:,4:7] = FORWARD
    hits = []
    with closing(BeamBursts.from_prepared(job,gpu=False)) as worker:
        trace_native_studio_beams(job["scene"],job["wavelengths"],job["spheres"],ray,
            bounds_m=job["bounds"],max_bounces=1,top_k_per_bounce=1,
            source_groups=job["native_to_laser"],tracer=worker.tracer,segment_sink=hits.append)
    count = sum(int(np.count_nonzero(np.isin(batch["hit_triangle"],face_ids))) for batch in hits)
    if count!=1:
        raise RuntimeError("The direct native witness ray did not hit the card face")
    return dict(kind="separate direct-ray witness check", rays=1,hits=count)


def clocked_events(bench,program,stop,wall_rate,*,after_tick=-1):
    """Free-running shutter clock. Native transport consumes its latest snapshots."""
    queue = Queue(maxsize=3)

    def producer():
        start = None
        first_t = None
        try:
            for event in bench.shutter_events(program,continuous=True):
                if event["tick"]<=after_tick:
                    continue
                if start is None:
                    start,first_t = time.monotonic(),event["t_s"]
                if stop.wait(max(0.,start+(event["t_s"]-first_t)/wall_rate-time.monotonic())):
                    return
                while not stop.is_set():
                    try:
                        queue.put(event,timeout=.25)
                        break
                    except Full:
                        continue
        except Exception as error:
            while not stop.is_set():
                try:
                    queue.put(error,timeout=.5)
                    break
                except Full:
                    continue

    thread = Thread(target=producer,name="telemetry-roll-clock",daemon=True)
    thread.start()
    try:
        while not stop.is_set():
            event = queue.get()
            if isinstance(event,Exception):
                raise event
            yield event
    finally:
        stop.set()
        thread.join(timeout=2.)


def run(disk,output,samples,period_s,ray_budget,*,continuous=False,wall_rate=.3,resume=False):
    started = time.monotonic()
    output.mkdir(parents=True,exist_ok=resume)
    fixture = json.loads((disk/"telemetry-fold.json").read_bytes())["bake"]
    bake = LightBake(disk/fixture)
    bench = RollBench()
    program = full_turn(samples,period_s)
    state = dict(schema="telemetry-roll-card-scan-v1", status="preparing",fixture=fixture,
                 count=samples if continuous else samples+1,pixels=PIXELS,half_m=HALF_M,rate_hz=bench.rate_hz,
                 continuous=continuous,wall_rate=wall_rate,exposures=0,driven_axis=AXES[0],
                 step_deg=360./samples,
                 ray_budget=ray_budget,results=[],program=program)
    pointer = disk/"telemetry-source-roll-scan.json"
    local = output/"scan.json"
    if resume:
        recovered = json.loads(local.read_bytes())
        for key in ("fixture","program","driven_axis","continuous","ray_budget"):
            if recovered[key]!=state[key]:
                raise ValueError(f"Saved scan has a different {key}")
        if not continuous or not recovered["results"]:
            raise ValueError("Resume needs an existing continuous source scan")
        state = recovered
        state.pop("error",None)
        state["status"] = "resuming"
    def publish_live():
        try:
            _publish(pointer,state)
        except PermissionError:
            print("Live snapshot temporarily busy; local scan receipt preserved",flush=True)
    try:
        publish_live()
        job,moving,face_ids,axis,pivot,target,tangent,up = prepare_card(bake,output)
        state.update(status="exposing",wavelengths_nm=(1000*np.asarray(job["wavelengths"])).tolist(),
                     card_center_m=target.tolist(),bounce_limit=job["config"]["max_bounces"],
                     card_control=card_control(job,face_ids,target))
        publish_live()
        dose = np.zeros((PIXELS,PIXELS,len(job["wavelengths"])),np.float64)
        integrated_s = 0.
        previous_t = None
        latest = state["results"][-1] if resume else None
        after_tick = latest["tick"] if latest else -1
        wall_offset = latest["wall_s"] if latest else 0.
        if latest:
            previous_t = latest["t_s"]
            integration = state["integration"]
            integrated_s = integration["time_s"]
            for y,x,*spectral in integration["spots"]:
                dose[y,x] = spectral
        shutter_interval = period_s/samples
        stop = Event()
        events = clocked_events(bench,program,stop,wall_rate,after_tick=after_tick) if continuous else bench.shutter_events(program)
        for event in events:
            # The same tick provides the winding current, encoder angle and
            # shutter trigger. Native transport may finish later in wall time.
            angle = event["angle_deg"][AXES[0]]
            readout = expose(bake,job,moving,face_ids,axis,pivot,target,tangent,up,angle,ray_budget)
            # Hold the preceding measured sample for its own interval only.
            # A dropped shutter leaves a gap instead of adding an invented reading.
            if previous_t is not None:
                interval = min(event["t_s"]-previous_t,shutter_interval)
                incident = np.asarray(latest["launched"],float)
                for y,x,*spectral in latest["spots"]:
                    ratio = np.divide(spectral,incident,out=np.zeros_like(incident),where=incident>0.)
                    dose[y,x] += interval*ratio
                integrated_s += interval
            previous_t,latest = event["t_s"],readout
            pixels = np.column_stack(np.nonzero(np.any(dose>0.,axis=2)))
            state["integration"] = dict(time_s=integrated_s,
                units="received-to-launched fraction times simulated seconds",
                band_sum=dose.sum(axis=(0,1)).tolist(),
                spots=[[int(y),int(x),*dose[y,x].tolist()] for y,x in pixels])
            state["results"].append(dict(event,**readout,wall_s=wall_offset+time.monotonic()-started))
            state["exposures"] += 1
            if continuous:
                if state["exposures"]==samples:
                    _publish(output/"first-turn.json",state)
                state["results"] = state["results"][-2*samples:]
            _publish(local,state)
            publish_live()
            print(state["exposures"],round(angle,3),readout["hits"],flush=True)
        state["status"] = "complete"
    except KeyboardInterrupt:
        state["status"] = "stopped"
    except Exception as error:
        state.update(status="error",error=str(error))
        raise
    finally:
        _publish(local,state)
        publish_live()


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("disk",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--samples",type=int,default=24)
    parser.add_argument("--period",type=float,default=24.)
    parser.add_argument("--rays",type=int,default=800)
    parser.add_argument("--continuous",action="store_true")
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--wall-rate",type=float,default=.3,help="Simulated seconds per wall second")
    args = parser.parse_args()
    if not np.isfinite(args.wall_rate) or args.wall_rate<=0.:
        parser.error("--wall-rate needs a positive finite rate")
    run(args.disk,args.output,args.samples,args.period,args.rays,
        continuous=args.continuous,wall_rate=args.wall_rate,resume=args.resume)
