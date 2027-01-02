"""Acquire direct-range frames on the product stage. No scene data crosses the recorder."""
from contextlib import closing
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation
import drone_scan
import drone_studio
from cornerstone_table import camera
from drone_thruster_pack import _pose
from scatter_ball import FRONT_Z, RADIUS
from scatter_experiment import measure_batch

BANDS_NM = np.array([632.8,532.,450.,850.,365.])


def geometry(doc):
    """Rig calibration expressed about the hull datum. No stage coordinates."""
    for name in drone_scan.HEADS:
        nodes = [n for n in doc["nodes"] if n.get("placement")==name]
        pole, axes, local, mask = camera(nodes)
        def part(role):
            node, = (n for n in nodes if n.get("part_role")==role)
            return node
        pivot = np.asarray(part("ball-socket")["reference_position"])
        np.testing.assert_allclose(pole-pivot, FRONT_Z*axes[:,2], atol=1e-9)
        # The whole moving nose occupies a reserved spherical envelope. Launch
        # exterior queries at its boundary, including the exact internal path
        # in the reported length. A turned head cannot hit its old bezel.
        ring = max(z for z,_ in part("retaining-ring")["lathe_profile_m"])
        bore = min(r for _,r in part("objective-bezel")["lathe_profile_m"])
        if np.max((ring-FRONT_Z)*np.linalg.norm(local[mask,:2],axis=1)/local[mask,2]) >= bore:
            raise ValueError("Raster clips the objective bezel")
        projection = FRONT_Z*local[...,2]
        exit_m = np.sqrt(projection**2+RADIUS**2-FRONT_Z**2)-projection
        yield (pivot-drone_studio.HEIGHT*drone_studio.UP,axes,local,mask,
               exit_m,part("receiver-stop")["aperture_m"])


def diffuse_table(pbr, bands):
    """Ideal coaxial first return. Unknown if the diffuse model doesn't apply."""
    from camera_designer.spectral_upsampling import reflectance_at
    table = np.full((len(pbr),len(bands)), np.nan)
    for i,row in enumerate(pbr):
        if row[4]>=1 or row[5]>0 or row[7]<1 or row[8:11].any() or np.any(row[:3]>1):
            continue
        table[i] = (1-row[4])*reflectance_at(row[:3],bands)
    return table


def record(stage, doc, yaw, turns, bands=BANDS_NM):
    import pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    meta = json.loads((stage/"stage.json").read_text())
    tri = np.fromfile(stage/"stage.f64","<f8").reshape(-1,3,3)
    rows = np.fromfile(stage/"rows.i32","<i4")
    table = diffuse_table(np.fromfile(stage/"stage-pbr.f64","<f8").reshape(-1,16),bands)
    if len(rows)!=len(tri) or len(tri)!=meta["faces"] or not np.isclose(meta["scale"],1.,rtol=1e-9):
        raise ValueError("A full-scale stage export is required")
    rot = Rotation.from_euler("y",yaw,degrees=True).as_matrix()
    centre = np.asarray(meta["origin"])+rot @ (drone_studio.HEIGHT*drone_studio.UP)
    pivot, frame, grid, mask, clearance, aperture = map(np.asarray,zip(*geometry(doc)))
    print("Hull calibration",pivot,frame[:,:,2],mask.sum(axis=(1,2)),flush=True)
    root = Path(volume_march.__file__).resolve().parents[1]
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        buffers = drone_scan.scene_buffers(tri,_build_gpu_bvh)
        with closing(drone_scan.T1Scanner(root,buffers)) as worker:
            for pitch,pan in turns:
                tilt,turn = _pose(pitch,pan)
                axes = frame @ tilt @ turn
                poles = pivot+FRONT_Z*axes[:,:,2]
                directions = np.einsum("nij,nuvj->nuvi",axes,grid)
                start = clearance
                rays = np.zeros((*mask.shape,drone_scan.INTENT_WORDS),np.float32)
                rays[...,:3] = centre+(poles[:,None,None]+directions*start[...,None]) @ rot.T
                rays[...,3:6] = directions @ rot.T
                rays.view(np.int32)[...,9] = np.arange(len(poles))[:,None,None]
                scan = measure_batch(worker,drone_scan.tag_batch(rays))
                hit = mask & scan.valid
                distance = np.where(hit,scan.range_m.astype(np.float64)+start,np.nan)
                # The simulator sees hit geometry. Only measured direction, range and
                # normalized flux, along with the rig calibration, leave this boundary.
                t = tri[scan.triangle[hit]].astype(float)
                normal = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
                normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
                cosine = np.abs((normal*(directions[hit] @ rot.T)).sum(axis=1))
                fraction = np.full((*mask.shape,len(bands)),np.nan)
                gain = (aperture[:,None,None]/distance)**2
                fraction[hit] = table[rows[scan.triangle[hit]]]*(cosine*gain[hit])[:,None]
                yield dict(heads=np.array(drone_scan.HEADS),turn_deg=np.array([pitch,pan]),
                           origin_m=poles,direction=directions,active=mask,range_m=distance,
                           aperture_m=aperture,bands_nm=bands,return_fraction=fraction)
    finally:
        pygame.display.quit()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",type=Path)
    parser.add_argument("--product-yaw",type=float,required=True)
    parser.add_argument("--infill",action="store_true",help="Measure the four gaps between circular rasters")
    args = parser.parse_args()
    out = args.stage/"frames64"
    out.mkdir(exist_ok=True)
    turns = [(0,0),(-16,0),(16,0),(0,-16),(0,16),(-16,-16),(-16,16),(16,-16),(16,16),(0,0)]
    start = 0
    if args.infill:
        start = len(turns)
        turns = [(p,y) for p in (-8,8) for y in (-8,8)]
    for i,frame in enumerate(record(args.stage,drone_studio.fixture(zoom=None,lights=False,arm_camera=None).document,args.product_yaw,turns),start):
        np.savez_compressed(out/f"frame-{i:02d}.npz",**frame)
        d = frame["range_m"]
        print(i,turns[i-start],np.isfinite(d).sum((1,2)),np.nanmedian(d,axis=(1,2)).round(4),
              np.isfinite(frame["return_fraction"][...,0]).sum((1,2)),flush=True)


