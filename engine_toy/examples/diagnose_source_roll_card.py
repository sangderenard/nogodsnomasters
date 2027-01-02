"""Render and identify native solid strikes from one measured source-roll shutter pose."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil

import numpy as np

from camera_designer.light_bake import LightBake
from camera_designer.light_bake_picture import drawn, exposures
from camera_designer.light_window import LightWindow, jpeg
from camera_designer.studio_beam_preview_worker import BeamBursts
from dark_photo_server import camera
from scan_telemetry_roll_card import prepare_card, posed_job, _publish


def measure(bake,job,moving,face_ids,axis,pivot,target,snapshot,ray_budget):
    angle = snapshot["angle_deg"]["source-roll"]
    posed = posed_job(job,moving,axis,pivot,angle)
    raw = []
    with closing(BeamBursts.from_prepared(posed,gpu=False)) as worker:
        roots = worker.burst(42,ray_budget,raw.append)
    if not raw:
        raise RuntimeError("Native tracer reported no segments")
    rays = {name:np.concatenate([chunk[name] for chunk in raw]) for name in raw[0]}
    parts = bake.meta["notes"]["parts"]
    ids = np.full(len(posed["scene"][3]),-1,np.int32)
    native = job["fixture_faces"]
    for index,part in enumerate(parts):
        mapped = native[part["start"]:part["start"]+part["count"]]
        ids[mapped[mapped>=0]] = index
    end,start = rays["end_m"],rays["start_m"]
    tri = rays["hit_triangle"]
    strikes = np.flatnonzero(tri>=0)
    mirror = next(i for i,row in enumerate(parts)
                  if row["part"].startswith("fold/") and row["role"]=="optic")
    mirror_rows = strikes[ids[tri[strikes]]==mirror]
    folded_tags = np.unique(rays["ray_tag"][mirror_rows])
    bounce_at_mirror = {int(tag):int(rays["bounce"][mirror_rows][rays["ray_tag"][mirror_rows]==tag].min())
                        for tag in folded_tags}
    corridor = (np.linalg.norm(start[:,1:]-target[1:],axis=1)<.022)&(start[:,0]>=pivot[0]-.002)
    outward = strikes[corridor[strikes]&(end[strikes,0]>start[strikes,0]+1.e-6)]
    outward = np.array([i for i in outward if int(rays["ray_tag"][i]) in bounce_at_mirror
                         and rays["bounce"][i]>bounce_at_mirror[int(rays["ray_tag"][i])]],dtype=np.int64)

    def last_hits(rows):
        order = rows[np.argsort(-rays["bounce"][rows].astype(float),kind="stable")]
        _, keep = np.unique(rays["ray_tag"][order],return_index=True)
        return order[keep]

    def grouped(rows,leg):
        groups = []
        for part in np.unique(ids[tri[rows]]):
            if part<0:
                continue
            hits = rows[ids[tri[rows]]==part]
            center = np.mean(end[hits],axis=0)
            # Anchor each marker to an actual strike on that part.
            point = end[hits[np.argmin(np.linalg.norm(end[hits]-center,axis=1))]]
            groups.append(dict(part=parts[part]["part"],role=parts[part]["role"],leg=leg,
                count=len(hits),point_m=point.tolist(),furthest_m=float(end[hits,0].max())))
        return sorted(groups,key=lambda part:-part["count"])

    downstream = grouped(last_hits(outward),"after fold")
    upstream = grouped(last_hits(strikes[~np.isin(rays["ray_tag"][strikes],folded_tags)]),"before fold")
    groups = downstream+upstream
    print("shutter",snapshot["tick"],angle,"roots",roots,"fold mirror tags",len(folded_tags),
          "forward leg tags",len(np.unique(rays["ray_tag"][outward])),flush=True)
    for row in downstream[:6]+upstream[:5]:
        print(row,flush=True)

    record = dict(tick=snapshot["tick"],t_s=snapshot["t_s"],angle_deg=angle,roots=roots,
                  folded_tags=len(folded_tags),forward_tags=len(np.unique(rays["ray_tag"][outward])),
                  card_hits=int(np.isin(tri,face_ids).sum()),groups=groups)
    return posed,rays,record


def diagnose(disk, output, tick=None, sweep=False):
    output.mkdir(parents=True, exist_ok=False)
    scan = json.loads((disk/"telemetry-source-roll-scan.json").read_bytes())
    snapshot = scan["results"][-1] if tick is None else next(row for row in scan["results"] if row["tick"]==tick)
    angle = snapshot["angle_deg"]["source-roll"]
    bake = LightBake(disk/scan["fixture"])
    job,moving,face_ids,axis,pivot,target,tangent,up = prepare_card(bake,output)
    capture_budget = 4000 if sweep else scan["ray_budget"]
    sweep_records = []
    if sweep:
        eligible = [row for row in scan["results"] if row["tick"]%16000==0 and row["tick"]<=48000]
        for sample in eligible:
            _,_,count = measure(bake,job,moving,face_ids,axis,pivot,target,sample,capture_budget)
            sweep_records.append(count)
    posed,rays,record = measure(bake,job,moving,face_ids,axis,pivot,target,snapshot,capture_budget)
    native = job["fixture_faces"]
    roots = record["roots"]
    # Draw the same native rays over the exact posed triangle snapshot.
    config = job["config"]
    fixtures = config["fixtures"]
    source = np.asarray(fixtures["vertices"]).reshape(-1,3,3)
    kept = native>=0
    source[kept] = posed["scene"][3][native[kept]]
    fixtures["vertices"] = source.ravel().tolist()
    render_dir = output/"view.lightbake"
    (render_dir/"job").mkdir(parents=True)
    (render_dir/"job/config.json").write_text(json.dumps(config),encoding="utf-8")
    shutil.copyfile(bake.folder/"bake.json",render_dir/"bake.json")
    render = LightBake(render_dir)
    square = dict(side="front",centre_m=[.055,.02,0.],span_m=.39)
    view = camera(dict(angle="overhead-parts",width=800,square=square))
    name = "shutter-diagnosis"
    render.add_view(name,view)
    render.surfaces(name,omit_roles=("fold-shield-panel","coolant-jacket-shell","coolant-jacket-cap",
        "coolant-jacket-liner","radiator-fin","reader-jacket","spherical-shell","mirror-block","cowl-face"))
    window = LightWindow(render,name,history=1)
    window.add(bake._columns(rays,bake.meta["contract"]["thinning"],42),roots)
    film = window.film()
    scale = exposures(render,film,{source:1. for source in render.meta["sources"]})
    picture = drawn(render,name,film,{source:3.*value for source,value in scale.items()},
                    parts=8,bloom=.035,outlines=.72)
    (output/"ray-stops.jpg").write_bytes(jpeg(picture,quality=94))
    marks = ([row for row in record["groups"] if row["leg"]=="after fold"][:3]
             +[row for row in record["groups"] if row["leg"]=="before fold"][:3])
    for mark in marks:
        mark["pixel"] = np.asarray(view.pixel(np.asarray([mark["point_m"]]))).reshape(2).tolist()
    card_pixel = np.asarray(view.pixel(np.asarray([target]))).reshape(2).tolist()
    record.update(width=view.width,height=view.height,card_pixel=card_pixel,marks=marks,
                  sweep=sweep_records)
    _publish(output/"ray-stops.json",record)
    published = disk/"telemetry-source-ray-stops"
    published.mkdir(exist_ok=True)
    shutil.copyfile(output/"ray-stops.jpg",published/"ray-stops.jpg")
    _publish(published/"ray-stops.json",record)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disk",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--tick",type=int)
    parser.add_argument("--sweep",action="store_true")
    args = parser.parse_args()
    diagnose(args.disk,args.output,args.tick,args.sweep)
