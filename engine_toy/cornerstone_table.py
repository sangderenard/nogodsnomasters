"""Six range heads on the Dark Studio table. Offline T1 metrology experiment.

The scene builder and the independent validation below know where parts were
placed. The surveyor receives only local beam directions, measured ranges,
the gauge edge length and the nominal M6 grid pitch.
"""
import argparse
from contextlib import closing
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

import drone_scan
from cornerstone_survey import register
from light_table_parts import optical_block
from light_table_scene import Placement, compose, yaw
from scatter_ball import aimable

EDGE = .050
# M6 board pitches in X,Z and requested elevation in degrees. Avoid edge-on
# views of the gauge. Each station must see two vertical faces and its top.
STATIONS = ((10,7,16), (5,11,18), (-9,8,17), (-11,-6,18), (-5,-11,16), (9,-9,17))


def table():
    from dark_studio_bench import dark_studio_bench_placements, _aim_plus_z
    stock,_,deck,beam = dark_studio_bench_placements()
    fit = [p for p in stock if p.name in ("product_stage","breadboard")]
    board, = (p for p in fit if p.name=="breadboard")
    bed, = (part.attributes["breadboard"] for part in board.machine.parts if "breadboard" in part.attributes)
    pitch = bed["pitch_m"]
    x,_,z = board.at_m
    centre = np.array([x,beam,z])
    seat = beam-EDGE/2
    fit.append(Placement("gauge-seat", optical_block(5*pitch,seat-deck,5*pitch),(x,deck,z)))
    for name,(ix,iz,elevation) in zip(drone_scan.HEADS,STATIONS,strict=True):
        rise = np.hypot(ix,iz)*pitch*np.tan(np.deg2rad(elevation))
        at = centre + [ix*pitch,rise,iz*pitch]
        # Seat the socket level on a straight riser. Pitch the ball in its socket.
        turn = _aim_plus_z(at,centre+[0.,rise,0.])
        head = aimable(pitch=elevation)
        flange, = (p for p in head.build_graph()["nodes"] if p.get("part_role")=="mounting-flange")
        radius = max(r for _,r in flange["lathe_profile_m"])
        foot = at + np.asarray(turn) @ [0.,0.,np.mean([v[0] for v in flange["lathe_profile_m"]])]
        fit.append(Placement(name+"-post", optical_block(.036,at[1]-deck-radius,.025),
                             (foot[0],deck,foot[2]),turn))
        fit.append(Placement(name,head,tuple(at),turn))
    doc = compose(fit)
    doc.update(identity="cornerstone-survey",label="Dark Studio • Cornerstone survey")
    return doc,centre,pitch


def camera(nodes):
    """A right-handed datum on the fitted head, including roll from detector clocking."""
    def one(role):
        part, = (n for n in nodes if n.get("part_role")==role)
        return part
    lens = one("receiver-objective")["optic"]
    detector = one("optical-detector")
    stop = one("receiver-stop")
    sensor = detector["sensor"]
    pole = np.asarray(lens["vertex_m"])
    axis = pole-np.asarray(detector["reference_position"])
    distance = np.linalg.norm(axis)
    forward = axis/distance
    if not (np.allclose(forward,lens["axis"]) and np.allclose(forward,sensor["face_normal"]) and
            np.allclose(stop["reference_position"],pole)):
        raise ValueError("Objective, detector and stop do not share a datum")
    # The positive image tangent sees the opposite side of the object.
    right = -np.asarray(sensor["tangent"])
    axes = np.column_stack([right,np.cross(forward,right),forward])
    if not np.allclose(axes.T @ axes,np.eye(3),atol=1e-12):
        raise ValueError("Detector clocking is inconsistent with the optical axis")
    side = sensor["side"]
    uv = ((np.arange(side)+.5)*2/side-1)*sensor["radius_m"]
    u,v = np.meshgrid(uv,-uv)
    local = np.stack([u,v,np.full_like(u,distance)],axis=-1)
    local /= np.linalg.norm(local,axis=-1,keepdims=True)
    return pole,axes,local,np.hypot(u,v)<=sensor["radius_m"]


def beams(doc):
    heads = [camera([n for n in doc["nodes"] if n.get("placement")==name]) for name in drone_scan.HEADS]
    poles,axes,local,mask = map(np.array, zip(*heads))
    records = np.zeros((*mask.shape,drone_scan.INTENT_WORDS),np.float32)
    records[...,:3] = poles[:,None,None]
    records[...,3:6] = np.einsum("nij,nuvj->nuvi",axes,local)
    records.view(np.int32)[...,9] = np.arange(len(heads))[:,None,None]
    return drone_scan.tag_batch(records),local,mask,(poles,axes)


def geometry(doc):
    from vehicle_mesh import _node_solid_geometry
    return np.concatenate([_node_solid_geometry(n)[0].reshape(-1,3,3) for n in doc["nodes"]
                           if n.get("render_primitive") is not False])


def specimen(centre):
    from camera_designer.obj_loader import load_obj
    from obj_assets import _bunny_source, _BUNNY_CREDIT
    # Use the same bundled, digest-checked OBJ and Y-up orientation as Studio.
    triangles = load_obj(_bunny_source())[0].astype(float)
    triangles *= .074 / np.ptp(triangles[...,1])
    triangles += centre + [0.,-EDGE/2-triangles[...,1].min(),0.]
    return triangles,_BUNNY_CREDIT


def scan(doc, centre, pitch):
    import pygame
    from camera_designer import volume_march
    from demo_pluck_gl import _build_gpu_bvh
    from scatter_experiment import measure_batch

    rays,local,mask,truth = beams(doc)
    def buffers(triangles):
        return drone_scan.scene_buffers(triangles,_build_gpu_bvh)

    bunny,credit = specimen(centre)
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        root = Path(volume_march.__file__).resolve().parents[1]
        with closing(drone_scan.T1Scanner(root,buffers(geometry(doc)))) as worker:
            empty = measure_batch(worker,rays).range_m
            def observe(triangles):
                # Static scene and interchangeable object use the same rays.
                # A nearer background hit occludes the object, including its mount.
                worker.upload(buffers(triangles))
                distance = measure_batch(worker,rays).range_m
                return np.where(mask & (~np.isfinite(empty) | (distance<empty)),distance,np.nan)
            gauge = []
            for dx,dz in ((0,0),(1,0),(0,1),(-1,-1)):
                base = centre+[pitch*dx,-EDGE/2,pitch*dz]
                cube = compose([Placement("cornerstone",optical_block(EDGE,EDGE,EDGE),tuple(base))])
                gauge.append(observe(geometry(cube)))
            sample = observe(bunny)
    finally:
        pygame.display.quit()
    return local,np.array(gauge),sample,truth,credit


def score(surveys,truth,holdout,pitch):
    # Only here are the independently authored scene poses available.
    poles,axes = truth
    pairs = []
    for i,j in itertools.combinations(range(len(surveys)),2):
        delta,rotation = surveys[j].relative_to(surveys[i])
        expected = axes[i].T @ (poles[j]-poles[i])
        drift = Rotation.from_matrix(rotation.T @ axes[i].T @ axes[j]).magnitude()
        pairs.append(dict(origin=drone_scan.HEADS[i],target=drone_scan.HEADS[j],
                          baseline_m=float(np.linalg.norm(delta)),translation_m=delta.tolist(),
                          rotation=rotation.tolist(),error_um=float(np.linalg.norm(delta-expected)*1e6),
                          angle_error_deg=float(np.rad2deg(drift))))
    # The extra diagonal move is never used for calibration. A measured
    # point must land on the boundary of the moved cube in the survey frame.
    offset = np.array([-pitch,0.,-pitch])
    distances = []
    for s,p in zip(surveys,holdout,strict=True):
        xyz = s.transform(p[np.isfinite(p).all(axis=-1)])
        if len(xyz)==0:
            raise ValueError("Missing check exposure")
        d = np.abs(xyz-offset)-EDGE/2
        outside = np.linalg.norm(np.maximum(d,0.),axis=1)
        distances.append(outside+np.minimum(np.max(d,axis=1),0.))
    return pairs,[float(np.sqrt(np.mean(v**2))*1e6) for v in distances]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out",type=Path)
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True,exist_ok=False)
    doc,centre,pitch = table()
    print("Table",len(doc["nodes"]),"parts",pitch,"m pitch",flush=True)
    local,gauge,sample,truth,credit = scan(doc,centre,pitch)
    print("Finite returns per camera",np.isfinite(gauge).sum(axis=(2,3)),np.isfinite(sample).sum(axis=(1,2)))
    np.savez_compressed(out/"readings.npz",directions=local,gauge_m=gauge,bunny_m=sample,pitch_m=pitch,edge_m=EDGE)
    surveys = [register(d,gauge[:3,i],edge_m=EDGE,pitch_m=pitch) for i,d in enumerate(local)]
    pairs,check = score(surveys,truth,gauge[3,...,None]*local,pitch)
    cloud = np.stack([s.transform(r[...,None]*d) for s,r,d in zip(surveys,sample,local,strict=True)])
    counts = np.isfinite(sample).sum(axis=(1,2))
    if not np.all(counts):
        raise ValueError("At least one camera did not see the specimen")
    np.savez_compressed(out/"registered.npz",points_m=cloud)
    report = dict(source=credit,pitch_m=pitch,edge_m=EDGE,heads=[
        dict(head=h,centre_m=s.centre.tolist(),axes=s.axes.tolist(),fit_rms_um=1e6*s.fit_rms_m,
             move_error_um=1e6*s.move_error_m,check_rms_um=c,face_samples=s.face_samples.tolist(),
             bunny_returns=int(n)) for h,s,c,n in zip(drone_scan.HEADS,surveys,check,counts,strict=True)],
        pairs=pairs)
    (out/"survey.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("Worst pair (um, deg)",max(p["error_um"] for p in pairs),max(p["angle_error_deg"] for p in pairs))
    print("Independent check, RMS um",check)


if __name__=="__main__":
    main()

