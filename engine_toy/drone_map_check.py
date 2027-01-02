"""Score predictions on held-out steering angles using the existing T1 range sensor."""
from contextlib import closing
from pathlib import Path
import argparse
import json
import numpy as np
import drone_scan
from scatter_experiment import measure_batch


def check(stage):
    import pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    with np.load(stage/"nine.npz") as model:
        faces = model["points_m"][model["triangles"]]
    root = Path(volume_march.__file__).resolve().parents[1]
    pygame.display.init()
    errors,counts = [],[]
    signed = {name:[] for name in drone_scan.HEADS}
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        buffers = drone_scan.scene_buffers(faces,_build_gpu_bvh)
        with closing(drone_scan.T1Scanner(root,buffers)) as worker:
            for i in range(10,14):
                with np.load(stage/"frames64"/f"frame-{i:02d}.npz") as frame:
                    active = frame["active"] & np.isfinite(frame["range_m"])
                    rays = np.zeros((*active.shape,drone_scan.INTENT_WORDS),np.float32)
                    rays[...,:3] = frame["origin_m"][:,None,None]
                    rays[...,3:6] = frame["direction"]
                    rays.view(np.int32)[...,9] = np.arange(len(rays))[:,None,None]
                    measured = measure_batch(worker,drone_scan.tag_batch(rays))
                    overlap = active & measured.valid
                    delta = abs(measured.range_m-frame["range_m"])
                    counts.append(dict(turn_deg=frame["turn_deg"].tolist(),tested=int(active.sum()),
                        predicted=int(overlap.sum()),uncovered=int((active & ~measured.valid).sum())))
                    errors.extend(delta[overlap]*1000)
                    for j,label in enumerate(frame["heads"]):
                        signed[label].extend((measured.range_m[j]-frame["range_m"][j])[overlap[j]]*1000)
    finally:
        pygame.display.quit()
    error = np.array(errors)
    result = dict(input_mesh="nine.npz",held_out=counts,total_predicted=len(error),
        total_uncovered=sum(row["uncovered"] for row in counts),
        median_mm=float(np.median(error)),p95_mm=float(np.percentile(error,95)),
        p99_mm=float(np.percentile(error,99)),max_mm=float(error.max()),
        above_1mm=int((error>1.).sum()),above_10mm=int((error>10.).sum()))
    result["heads"] = {k:dict(predictions=len(v),predicted_too_near_10mm=int((np.array(v)<-10).sum()),
                              predicted_too_far_10mm=int((np.array(v)>10).sum()),
                              max_mm=float(max(map(abs,v),default=0))) for k,v in signed.items()}
    print(result)
    (stage/"crosscheck.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",type=Path)
    check(parser.parse_args().stage)
