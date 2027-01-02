"""Bake the measured source-bank mesh positions without tracing or displaying rays."""
import argparse
import json
from pathlib import Path

import numpy as np
from numpy.lib.format import open_memmap

from camera_designer.light_bake import LightBake
from drone_thruster_pack import _turn
from scan_telemetry_roll_card import _publish, prepare_card


def bake_positions(disk,receipt,output):
    source = json.loads(receipt.read_bytes())
    rows = source["results"]
    ticks = [row["tick"] for row in rows]
    if source["driven_axis"]!="source-roll" or ticks!=list(range(0,128000,125)):
        raise ValueError("Expected the complete first 1024-position source-roll receipt")
    if any(row["angle_deg"]["head_coupling_roll"] or row["angle_deg"]["front-roll"] for row in rows):
        raise ValueError("The source bank must be the only axis moving")
    output.mkdir(parents=True,exist_ok=False)
    fixture = LightBake(disk/source["fixture"])
    job,moving,_,axis,pivot,_,_,_ = prepare_card(fixture,output)
    scene = job["scene"]
    original = np.asarray(scene[3][moving],np.float64)
    vertices, order = np.unique(original.reshape(-1,3),axis=0,return_inverse=True)
    faces = order.reshape(-1,3).astype(np.uint32)
    native = job["fixture_faces"]
    owners = np.full(len(scene[3]),-1,dtype=np.int32)
    names = []
    for index,part in enumerate(fixture.meta["notes"]["parts"]):
        names.append(part["part"])
        indices = native[part["start"]:part["start"]+part["count"]]
        owners[indices[indices>=0]] = index
    if np.any(owners[moving]<0):
        raise ValueError("A moving triangle has no saved part identity")
    materials = np.ascontiguousarray(scene[1][moving,14]).view(np.uint32)
    np.savez_compressed(output/"topology.npz",faces=faces,native_triangle=moving,
                        part_index=owners[moving],material_index=materials)
    angles = np.array([row["angle_deg"]["source-roll"] for row in rows],dtype=np.float64)

    # Rotation into the same diagram frame as the fixed fixture. The shared
    # faces index pretransformed position arrays, so playback needs no solver.
    centered = vertices-pivot
    along = np.outer(centered@axis,axis)
    radial = centered-along
    tangent = np.cross(axis,radial)
    portion = along+pivot
    scratch = np.empty_like(vertices)
    staged = output/"positions.partial.npy"
    frames = open_memmap(staged,mode="w+",dtype=np.float64,shape=(len(rows),len(vertices),3))
    print(f"{len(rows)} positions; {len(vertices)} shared vertices; {len(faces)} triangles",
          flush=True)
    for index,angle in enumerate(angles):
        radians = np.deg2rad(angle%360.)
        np.multiply(radial,np.cos(radians),out=frames[index])
        np.multiply(tangent,np.sin(radians),out=scratch)
        frames[index] += scratch
        frames[index] += portion
        if (index+1)%128==0:
            print(index+1,flush=True)

    for index in (0,127,511,1023):
        direct = (vertices-pivot)@_turn(axis,angles[index]%360.).T+pivot
        np.testing.assert_allclose(frames[index],direct,rtol=0.,atol=2e-12)
    if np.max(np.linalg.norm(frames[0]-frames[511],axis=1))<.001:
        raise RuntimeError("The source mesh did not rotate")
    frames.flush()
    del frames
    staged.replace(output/"positions.npy")
    data = dict(schema="source-bank-mesh-positions-v1",count=len(rows),vertices=len(vertices),
                triangles=len(faces),units="m",dtype="float64",axis=axis.tolist(),pivot_m=pivot.tolist(),
                motion="source-roll",source_receipt=str(receipt),
                time_s=[row["t_s"] for row in rows],ticks=ticks,angles_deg=angles.tolist(),
                topology="topology.npz",positions="positions.npy",parts=names,
                fixed_fixture="fixture.json",fixed_base_bake=str(fixture.folder),
                render_or_trace=False)
    _publish(output/"mesh-positions.json",data)
    print(output,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disk",type=Path)
    parser.add_argument("receipt",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    bake_positions(args.disk,args.receipt,args.output)
