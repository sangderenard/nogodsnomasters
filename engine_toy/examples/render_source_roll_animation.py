"""Native Dark Studio exposures at recorded source-bank encoder poses."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from camera_designer.beam_diagram import OverheadPlane
from camera_designer.light_bake import LightBake, _raster
from camera_designer.light_bake_picture import drawn, exposures
from camera_designer.light_window import LightWindow
from camera_designer.studio_beam_preview_worker import BeamBursts
from scan_telemetry_roll_card import _publish, posed_job, prepare_card


class Display(LightBake):
    """Use the native diagram's own raster for selected cutaway surfaces."""
    def __init__(self,bake,folder,pbr):
        self.folder,self.meta = folder,bake.meta
        self._lane_weight,self._seen = None,{}
        self.pbr = pbr

    def surfaces(self,name,*,omit_roles=()):
        if name not in self._seen:
            seen = _raster(self.view(name),self.vertices)
            index = seen.pop("triangle")
            materials = self.materials[index]
            pbr = np.asarray(self.pbr,np.float32).reshape(-1,16)
            seen["material"] = np.where(index>=0,materials,-1).astype(np.int32)
            seen["albedo"] = np.where(index[...,None]>=0,pbr[materials,:3],0.).astype(np.float32)
            self._seen = {name:seen}
        return self._seen[name]


def record(disk,output,full_turn=None):
    output.mkdir(parents=True,exist_ok=False)
    if full_turn:
        scan = json.loads(full_turn.read_bytes())
        events = scan["results"]
        if (scan["driven_axis"]!="source-roll" or len(events)!=1024
                or [row["tick"] for row in events]!=list(range(0,128000,125))):
            raise ValueError("Expected the complete first 1024-position source-bank receipt")
        published = disk/"telemetry-source-full-turn"
        if (published/"animation.json").exists():
            raise FileExistsError("This disk already has a full-turn animation run")
        published.mkdir(exist_ok=True)
    else:
        scan = json.loads((disk/"telemetry-source-roll-scan.json").read_bytes())
        events = [row for row in scan["results"] if row["turn"]==scan["results"][-1]["turn"]]
        if len(events)<20:
            events = scan["results"][-20:]
        indices = np.rint(np.linspace(0,len(events)-1,20)).astype(int)
        if len(set(indices))!=20:
            raise ValueError("The live scan has fewer than twenty measured poses")
        events = [events[i] for i in indices]
        published = disk/"telemetry-source-animation"
    bake = LightBake(disk/scan["fixture"])
    job,moving,face_ids,axis,pivot,target,_,_ = prepare_card(bake,output)
    native = job["fixture_faces"]
    fixtures = job["fixture"]
    materials = np.asarray(fixtures["material_ids"])
    parts = bake.meta["notes"]["parts"]
    side_roles = {"mirror-block","focus-barrel","rail-guide","rail-carriage","mirror-box-coupling",
                  "service-lid-skirt","coolant-jacket-cap","sampler-neck"}
    def selection(pred):
        original = np.concatenate([np.arange(p["start"],p["start"]+p["count"])
                                   for p in parts if pred(p)])
        return original[native[original]>=0]
    main = selection(lambda p:p["part"].startswith(("bank/","fold/","source-roll/")) or p["role"] in side_roles)
    main = np.r_[main,np.flatnonzero(native>=0)[-24:]]
    axial = selection(lambda p:p["part"].startswith("bank/") and p["role"] in
                      {"emitter","bezel-retainer","line-id"})
    planes = (OverheadPlane.square("front",[.05,.015,0.],.37,550),
              OverheadPlane.square("bottom",pivot,.049,320))
    display = Display(bake,output/"raster",fixtures["pbr"])
    clips = []
    captures = []
    receipt = dict(frames=captures,bounce_limit=job["config"]["max_bounces"],published=False,
                   total=len(events),display_frame_ms=62.5 if full_turn else 220,
                   artifact_dir=str(output))
    if full_turn:
        _publish(published/"animation.json",receipt)
    side_gains = None
    axial_gains = None
    for index,event in enumerate(events,1):
        angle = event["angle_deg"]["source-roll"]
        posed = posed_job(job,moving,axis,pivot,angle)
        with closing(BeamBursts.from_prepared(posed,gpu=False)) as worker:
            roots,rays = bake.burst(worker,42,1600)
        images = []
        for view,chosen,kind in zip(planes,(main,axial),("side","axial"),strict=True):
            name = f"{index:02d}-{kind}"
            display.add_view(name,view)
            display.vertices = posed["scene"][3][native[chosen]]
            display.materials = materials[chosen]
            window = LightWindow(display,name,history=1)
            window.add(rays,roots)
            film = window.film()
            reference = side_gains if kind=="side" else axial_gains
            if reference is None:
                reference = {k:3.*v for k,v in exposures(display,film,{k:1. for k in bake.meta["sources"]}).items()}
                if kind=="side":
                    side_gains = reference
                else:
                    axial_gains = reference
            images.append(Image.fromarray(drawn(display,name,film,reference,parts=8,bloom=.035,outlines=0.)))
        frame = Image.new("RGB",(900,590),(10,13,19))
        frame.paste(images[0],(10,30))
        frame.paste(images[1],(570,75))
        pen=ImageDraw.Draw(frame)
        pen.text((16,9),f"Side cutaway | Source roll {angle%360.:07.3f} deg | {event['t_s']:.4f} s",fill="#eaf0f9")
        pen.text((574,54),"Axial view of rotating source faces",fill="#eaf0f9")
        pen.text((574,420),f"Frame {index:04d}/{len(events)} | native roots {roots}",fill="#eaf0f9")
        pen.text((574,441),"Head and front drives held at 0 deg",fill="#9eafbc")
        if rays:
            tag = rays["source"] == bake.meta["sources"].index("laser-green")
            incoming = rays["bounce"]==0
            origin = np.mean(rays["start_m"][tag&incoming],axis=0).tolist() if np.any(tag&incoming) else None
            hits = int(np.isin(rays["hit_triangle"],face_ids).sum())
        else:
            origin,hits = None,0
        captures.append(dict(index=index,tick=event["tick"],t_s=event["t_s"],angle_deg=angle,
                             green_launch_m=origin,roots=roots,card_hits=hits))
        pen.text((574,462),f"Sensor card hits: {hits}",fill="#9eafbc")
        digits=4 if full_turn else 2
        name=f"frame-{index:0{digits}d}.jpg"
        frame.save(output/name,quality=92)
        if full_turn:
            shutil.copyfile(output/name,published/name)
            _publish(published/"animation.json",receipt)
        else:
            clips.append(frame)
        print(index,round(angle,3),roots,hits,flush=True)
    centers = np.asarray([p["green_launch_m"] for p in captures if p["green_launch_m"] is not None])
    if len(centers)<2 or np.max(np.linalg.norm(centers-centers[0],axis=1))<.001:
        raise RuntimeError("Measured green launch origins did not rotate in the output")
    if full_turn:
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","warning","-framerate","16",
            "-i",str(output/"frame-%04d.jpg"),"-c:v","libx264","-pix_fmt","yuv420p",
            "-movflags","+faststart",str(output/"source-roll.mp4")],check=True)
        shutil.copyfile(output/"source-roll.mp4",published/"source-roll.mp4")
    else:
        clips[0].save(output/"source-roll.webp",save_all=True,append_images=clips[1:],
                      duration=220,loop=0,quality=88)
        published.mkdir(exist_ok=True)
        shutil.copyfile(output/"source-roll.webp",published/"source-roll.webp")
        for row in captures:
            name=f"frame-{row['index']:02d}.jpg"
            shutil.copyfile(output/name,published/name)
    receipt["published"] = True
    _publish(output/"animation.json",receipt)
    _publish(published/"animation.json",receipt)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disk",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--full-turn",type=Path,help="Measured first-turn JSON receipt")
    args=parser.parse_args()
    record(args.disk,args.output,args.full_turn)
