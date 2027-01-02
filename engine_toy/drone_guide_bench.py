"""Receiver-only range reconstruction beside isolated T1 validation surveys."""
from contextlib import closing
from pathlib import Path
import json
import numpy as np
from drone_scan import HEADS,T1Scanner,scene_buffers
from drone_guide_range import instrument,expose,observe,scan
from drone_flood_test import beams
from drone_thruster_pack import _turn
from scatter_cluster import Z


def sweep(worker,tri,diffuse,doc,head,rotations,offsets,rows,seconds=.008):
    device,origin,eye,axis,stop=instrument(doc,head)
    live=expose(device,head,seconds=seconds)
    if not live or expose(device,head,shutter=False) or expose(device,head,lamp=True):
        raise ValueError("Guide shutter interlock failed")
    origins=rotations@origin+offsets
    axes=rotations@axis
    from drone_track_readout import pupil_area,z
    if abs(stop-z.STOP)>1.e-12:
        raise ValueError("Rebake receiver after a stop change")
    pupil=pupil_area(rows,z.CLEAR)[0]
    counts=observe(worker,tri,diffuse,origins,rotations@eye+offsets,axes,pupil,live)
    # Nothing on the measurement side receives a triangle key or geometric hit.
    distance,sigma=np.asarray(list(scan(device,counts)),dtype=float).T
    result=dict(raw_adu=counts,distance_m=distance,sigma_m=sigma,
                xyz_m=origins+distance[:,None]*axes,emitter_m=origins,axis=axes)
    # Independent geometric ruler for the bench report only.
    true,face=beams(worker,origins,axes)
    expected=(face>=0)&(diffuse[face]>0)
    valid=np.isfinite(distance)
    err=distance[valid & expected]-true[valid & expected]
    report=dict(shots=len(counts),on_diffuse=int(expected.sum()),accepted=int(valid.sum()),
                off_patch_returns=int((valid&~expected).sum()),dt_per_shot_s=live,
                median_abs_mm=float(1000*np.median(abs(err))) if len(err) else None,
                median_m=float(np.nanmedian(distance)) if valid.any() else None)
    return result,report


def run(folder):
    import pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    from drone_track_readout import lane
    from drone_spin import card_scene,RADIUS,HEIGHT
    from drone_guide_tracks import REFLECTANCE
    from drone_guide_lamp import FOCUS_M
    from drone_guide_ir import camera,qualify
    root=Path(volume_march.__file__).resolve().parents[1]
    doc=json.loads((folder/"guide-fixture.json").read_bytes())
    rows=np.load(folder.parent/"side850.npz")["rows"]
    rows=rows[rows[:,0]<=qualify(rows)["half_deg"]]
    assert abs(float(np.load(folder.parent/"side850.npz")["focus_m"])-FOCUS_M)<1.e-13
    report={}
    records={}
    angle=np.linspace(-14.,14.,113)
    rotations=np.array([_turn(Z,a) for a in angle])
    tri,diffuse=lane()
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        with closing(T1Scanner(root,scene_buffers(tri,_build_gpu_bvh))) as worker:
            lamp_trial(folder,doc,rows,worker,tri,diffuse)
            for head in HEADS:
                active,*_=camera(doc,rows,head)
                result,summary=sweep(worker,tri,diffuse,doc,head,rotations,np.zeros((len(angle),3)),rows)
                summary.update(wide_sites=int(active.sum()))
                report[head]=summary
                print(head,summary,flush=True)
                for name,v in result.items():
                    records[head+"_"+name]=v
        np.savez_compressed(folder/"guide-scan.npz",encoder_deg=angle,**records)
        tri=card_scene()
        diffuse=np.full(len(tri),REFLECTANCE)  # apply guide tape to each witness card
        with closing(T1Scanner(root,scene_buffers(tri,_build_gpu_bvh))) as worker:
            distances=np.repeat([.5,.75,1.,1.5,2.,3.,4.,5.],64)
            _,origin,*_=instrument(doc,"forward")
            shifts=np.array([0.,HEIGHT,RADIUS+5.])-origin-distances[:,None]*Z
            data,report["cards"]=sweep(worker,tri,diffuse,doc,"forward",
                    np.broadcast_to(np.eye(3),(len(shifts),3,3)),shifts,rows)
            np.savez_compressed(folder/"guide-cards.npz",card_m=distances,**data)
            rows=[]
            for d in np.unique(distances):
                recovered=data["distance_m"][distances==d]
                good=recovered[np.isfinite(recovered)]
                rows.append(dict(card_m=float(d),accepted=len(good),total=len(recovered),
                    median_m=float(np.median(good)) if len(good) else None,
                    median_abs_mm=float(np.median(abs(good-d))*1000) if len(good) else None))
            report["cards"]["witness"]=rows
            print(rows,flush=True)
    finally:
        pygame.display.quit()
    (folder/"guide-scan.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    return report





def lamp_trial(folder,doc,rows,worker,tri,diffuse):
    from drone_track_readout import capture,acceptance,develop,identify
    from drone_guide_tracks import PITCH_M
    travel=np.arange(60)*PITCH_M/30+.007
    report={}
    images={}
    for head in ("left","right","high","low"):
        lamp,ambient,seconds=capture(worker,tri,diffuse,doc,rows,head,travel,ambient=True)
        area=acceptance(doc,rows,head)
        states={}
        for qe in (.05,.15,.30):
            dark,blind=develop(ambient*0,area,seconds,qe)
            reference,clip=develop(ambient*.001,area,seconds,qe)
            lit,full=develop(lamp+ambient*.001,area,seconds,qe)
            black,zero=develop(ambient*0,area,seconds,qe)
            states[str(qe)]=dict(dark=identify(black,dark,zero|blind),
                passive=identify(reference,dark,clip|blind),pilot=identify(lit,reference,clip|full))
            if qe==.15:
                for name,img in (("dark",black-dark),("passive",reference-dark),("pilot",lit-reference)):
                    images[head+"_"+name]=img
        report[head]=states
        print(head,states["0.15"],flush=True)
    np.savez_compressed(folder/"guide-frames.npz",travel_m=travel,**images)
    (folder/"guide-light.json").write_text(json.dumps(report,allow_nan=False,indent=2))
    return report


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
