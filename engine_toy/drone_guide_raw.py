"""Unprocessed 16-bit guide exposures on the inside lane. No object IDs in the readout."""
from contextlib import closing
from pathlib import Path
from dataclasses import replace
import json
import numpy as np
from drone_scan import HEADS,T1Scanner,scene_buffers
from drone_track_readout import capture,lane,acceptance,qualify
from drone_phase_bench import read_sensor
from drone_guide_range import detector,WAVE_M,THROUGHPUT
from drone_guide_tracks import PITCH_M


def run(folder,*,ticks=1,flood_level=1.,name="raw-ir"):
    import pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    from PIL import Image
    from drone_guide_lamp import lamp_exposure
    from drone_lights import exposure,installed,program
    import pcb_studio
    folder=Path(folder)
    root=Path(volume_march.__file__).resolve().parents[1]
    doc=json.loads((folder/"guide-receiver.json").read_bytes())
    rows=np.load(folder.parent/"side850.npz")["rows"]
    rows=rows[rows[:,0]<=qualify(rows)["half_deg"]]
    tri,diffuse,spec=lane(with_overlay=True)
    raw=folder/name
    raw.mkdir(exist_ok=True)
    chip=replace(detector(),qe_peak=.15)
    seconds=ticks/pcb_studio.STEP_HZ
    sample=np.array([.007])
    trace,*_=exposure(installed(doc),program((0,0,0),(0,0,0),0,flood_level),seconds=seconds)
    lanes=[p["drive_lane"] for p in doc["nodes"] if p.get("part_role")=="flood-die" and p["led"]["colour"]=="nir"]
    if len(lanes)!=12 or not np.allclose(trace[:,lanes].sum(0),ticks*flood_level):
        raise ValueError("IR flood failed to gate")
    report=dict(flood_level=flood_level,exposure_s=seconds,qe_850=chip.qe_peak,black_adu=chip.black_level_adu,
        white_adu=chip.white_level_adu,read_noise_e=chip.read_noise_e,well_e=chip.full_well_e,
        tape=spec,order=HEADS,front_grid_dies=len(lanes),offset_m=sample.tolist(),
        transport="First interface on the marked lane. Tape return only. No secondary or bare-wall glints.",
        frames={})
    packets={}
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        with closing(T1Scanner(root,scene_buffers(tri,_build_gpu_bvh))) as worker:
            for head in HEADS:
                area=acceptance(doc,rows,head)
                photons={}
                for key,flood in (("flood",True),("local",False)):
                    rad=capture(worker,tri,diffuse,doc,rows,head,sample,overlay=spec,flood=flood,seconds=seconds,
                                level=flood_level if flood else 1.)
                    photons[key]=rad[0]*area*THROUGHPUT/seconds
                report["frames"][head]={}
                packets[head+"_aperture"]=area>0
                for key,watts in (("off",np.zeros_like(area)),*photons.items(),
                                  ("both",photons["flood"]+photons["local"])):
                    _,_,image,_=read_sensor(watts,WAVE_M,seconds,chip=chip)
                    counts=image.astype(np.uint16)
                    name=head+"_"+key
                    packets[name]=counts
                    Image.fromarray(counts).save(raw/(name+".png"))
                    np.savetxt(raw/(name+".csv"),counts,fmt="%d",delimiter=",")
                    clip=counts>=chip.white_level_adu
                    report["frames"][head][key]=dict(peak_adu=int(counts.max()),clipped=int(clip.sum()),
                        above_black_20_adu=int((counts>=chip.black_level_adu+20).sum()))
                print(head,report["frames"][head],flush=True)
    finally:
        pygame.display.quit()
    np.savez_compressed(raw/"detector.npz",**packets)
    (raw/"readout.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    # One identical full-scale transfer for every raw panel. No registration,
    # subtraction, interpolation, auto-gain, colour mapping or gap filling.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(4,6,figsize=(12.4,8.75),layout="constrained",facecolor="#101419")
    fig.suptitle(f"850 nm    /    Guide receiver     ·     {seconds*1e6:.0f} µs     ·     16-bit ADC",color="white",fontsize=16)
    for i,(key,label) in enumerate((("off","Dark"),("flood","Forward flood"),("local","Local lamp"),("both","Both"))):
        for j,head in enumerate(HEADS):
            ax=axes[i,j]
            ax.imshow(packets[head+"_"+key],vmin=0,vmax=65535,cmap="gray",interpolation="nearest")
            ax.set_xticks([])
            ax.set_yticks([])
            if j==0:ax.set_ylabel(label,color="white",fontsize=12)
            if not i:ax.set_title(head.title(),color="white")
            for sp in ax.spines.values():sp.set_color("#354454")
    fig.savefig(raw/"contact.png",dpi=122)
    plt.close(fig)


if __name__=="__main__":
    import sys
    run(sys.argv[1])
