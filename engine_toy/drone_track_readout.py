"""Vision-only identification of the four longitudinal tracks from IR exposure sequences."""
from pathlib import Path
from contextlib import closing
import json
import numpy as np
from drone_guide_ir import camera,beams,qualify,z
from drone_guide_lamp import lamp_exposure
from drone_passage import Passage
from drone_scan import T1Scanner,scene_buffers
from drone_guide_tracks import WIDE_FRACTION,PITCH_M
from scipy.constants import h,c


def lane(*,with_overlay=False):
    import engine_mesh
    section=Passage()
    axis=np.zeros((4,3))
    axis[:,2]=np.array([-4.,-3.,3.,4.])/section.scale
    doc=section.guides(axis,np.array([0.,1.,0.])).build_graph()
    both=[v for v in doc["nodes"] if v["part_role"]=="transit-guide"]
    assert len(both)==2
    for guide in both:
        assert {p["track"] for p in doc["nodes"] if p["identity"].startswith(guide["identity"]+".")}==set(WIDE_FRACTION)
    nodes=[n for n in doc["nodes"] if n["identity"].startswith("transit.outbound")]
    doc.update(nodes=nodes,edges=[])
    index={n["identity"].replace(".","_"):n for n in nodes}
    mesh=engine_mesh.merge_engine_meshes(engine_mesh.build_engine_mesh(doc))
    tri=mesh.tri_vertices()+[section.lane_x_m,-section.lane_y_m,0.]
    diffuse=np.zeros(len(tri))
    overlay=None
    for name,(i,j) in zip(mesh.part_names,mesh.part_ranges):
        n=index[name.split("_",1)[1]]
        if n["part_role"]=="guide-stripe":
            lo,hi=n["diffuse_band_nm"]
            if not lo<=850<=hi:raise ValueError("Outside the sample's measured band")
            diffuse[i:j]=n["diffuse_fraction"]
            if with_overlay:
                spec=n["retroreflective_ir"]
                if overlay is not None and spec!=overlay:
                    raise ValueError("Mixed overlay rolls")
                overlay=spec
    if with_overlay:
        if not overlay or not overlay["band_nm"][0]<=850<=overlay["band_nm"][1]:
            raise ValueError("Need the installed near-IR tape")
        return tri,diffuse,overlay
    return tri,diffuse


def read(frames,*,noise_floor=0.):
    """Use temporal occupation of modulated sites, without model identities, depth or pose."""
    lo,hi=frames.min(0),frames.max(0)
    span=hi-lo
    keep=(span>.25*span.max()) & (span>noise_floor)
    if not keep.any():return dict(track=None)
    duty=(frames[:,keep]>(hi[keep]+lo[keep])/2).mean(0)
    observed=float(np.median(duty))
    rank=sorted((abs(f-observed),k) for k,f in WIDE_FRACTION.items())
    return dict(track=rank[0][1] if rank[0][0]<.1 else None,wide_fraction=observed,
                modulating_sites=int(keep.sum()),runner_up_gap=rank[1][0]-rank[0][0])


def capture(worker,tri,diffuse,doc,rows,head,travel,*,ambient=False,overlay=None,flood=False,seconds=.001,level=1.):
    import pcb_studio
    from camera_designer.emitter_profile import AngularDistribution,DirectionalModel
    active,pole,axis,o,d=camera(doc,rows,head)
    if flood:
        from drone_lights import exposure,installed,program
        trace,*_=exposure(installed(doc),program((0,0,0),(0,0,0),0,level),seconds=seconds)
        sources=[(n["emitter"],trace[:,n["drive_lane"]].sum()/pcb_studio.STEP_HZ)
                 for n in doc["nodes"] if n.get("part_role")=="flood-die" and n["led"]["colour"]=="nir"]
        if not sources:
            raise ValueError("No IR flood grid installed")
    else:
        die,=(n["emitter"] for n in doc["nodes"] if n.get("placement")==head and n.get("part_role")=="guide-ir-die")
        pulse=lamp_exposure(doc,head,enabled=True,seconds=seconds,level=level)[0]
        sources=[(die,pulse.sum()/pcb_studio.STEP_HZ)]
    shifts=np.zeros((len(travel),1,3))
    shifts[:,:,2]=travel[:,None]
    eye=(o+shifts).reshape(-1,3)
    rays=np.tile(d,(len(travel),1))
    distance,index=beams(worker,eye,rays)
    valid=(index>=0)&(diffuse[index]>0)
    ids=index[valid]
    p=eye[valid]+distance[valid,None]*rays[valid]
    n=np.cross(tri[ids,1]-tri[ids,0],tri[ids,2]-tri[ids,0])
    n/=np.linalg.norm(n,axis=1)[:,None]
    signal=np.zeros(len(index))
    for e,time in sources:
        if not len(ids) or not time:
            continue
        lamp=np.asarray(e["face_center_m"])-[0,doc["hull_height_m"],0]
        light=np.repeat(lamp+shifts,len(d),axis=1).reshape(-1,3)
        to=p-light[valid]
        r=np.linalg.norm(to,axis=1)
        to/=r[:,None]
        na=e["numerical_aperture"]
        cone=AngularDistribution(model=DirectionalModel.ETENDUE_LIMITED,numerical_aperture=na)
        cos=to@e["direction"]
        admitted=np.array([v>0 and cone.radiance_weight(v)>0 for v in cos],dtype=bool)
        if not admitted.any():
            continue
        path,face=beams(worker,light[valid][admitted],to[admitted])
        clear=np.zeros(len(ids),bool)
        clear[admitted]=(face<0)|(path>=r[admitted]-1.e-5)
        incident=clear*e["radiant_w"]*time*cos*abs((n*to).sum(1))/(np.pi*na**2*r**2)
        if overlay is None:
            response=diffuse[ids]/np.pi
        else:
            from drone_guide_tracks import tape_brdf
            response=tape_brdf(np.einsum("ij,ij->i",to,rays[valid]),overlay)
        signal[valid]+=incident*response
    values=np.zeros((len(travel),z.SIDE,z.SIDE))
    values[:,active]=signal.reshape(len(travel),-1)
    if ambient:
        # Response per W/m² of uniform incident band irradiance at the tape.
        reflected=np.zeros(len(index))
        reflected[valid]=seconds*diffuse[ids]/np.pi
        background=np.zeros_like(values)
        background[:,active]=reflected.reshape(len(travel),-1)
        return values,background,seconds
    return values


def run(out):
    import pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    root=Path(volume_march.__file__).resolve().parents[1]
    doc=json.loads((out/"pilot.json").read_bytes())
    rows=np.load(out/"side850.npz")["rows"]
    rows=rows[rows[:,0]<=qualify(rows)["half_deg"]]
    tri,diffuse=lane()
    np.savez(out/"lane-geometry.npz",tri=tri,diffuse=diffuse)
    print("triangles",len(tri),"tape",np.count_nonzero(diffuse),flush=True)
    travel=np.arange(60)*PITCH_M/30+.007
    pygame.display.init()
    signals={}
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        with closing(T1Scanner(root,scene_buffers(tri,_build_gpu_bvh))) as worker:
            for head in ("left","right","high","low"):
                signals[head]=capture(worker,tri,diffuse,doc,rows,head,travel)
    finally:pygame.display.quit()
    np.savez_compressed(out/"stripe-returns.npz",**signals)
    reports={}
    for name,f in signals.items():
        reports[name]=dict(read(f),min_lit=int(np.min((f>0).sum((1,2)))),max_lit=int(np.max((f>0).sum((1,2)))))
        print(name,reports[name],flush=True)
    (out/"track-id.json").write_text(json.dumps(reports,indent=2))


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))


def pupil_area(rows,clear):
    """Projected area [m²] of surviving entrance bundles in the 850 nm bake."""
    from drone_optical_bench import field_grid
    x,y=field_grid(clear)
    return (x[1]-x[0])*(y[1]-y[0])*rows[:,4]*rows[:,3]*np.cos(np.radians(rows[:,0]))


def acceptance(doc,rows,head):
    """A Omega [m² sr] at each site, using the measured fisheye height map."""
    mask,_,axis,_,d=camera(doc,rows,head)
    angle=np.arccos(np.clip(d@axis,-1,1))
    radians=np.radians(rows[:,0])
    r=np.interp(angle,radians,rows[:,1])
    slope=np.interp(angle,radians,np.gradient(radians,rows[:,1]))
    solid=(2*z.IMAGE/z.SIDE)**2*np.sin(angle)*slope/r
    lens,=(n for n in doc["nodes"] if n.get("placement")==head
           and n.get("guide_receiver") and n.get("part_role")=="receiver-objective")
    area=pupil_area(rows,lens["optic"]["clear_m"])
    result=np.zeros_like(mask,dtype=np.float64)
    result[mask]=solid*np.interp(angle,radians,area)
    return result


def develop(integrated,throughput,time,qe):
    from dataclasses import replace
    from drone_phase_bench import read_sensor
    from drone_guide_range import detector,WAVE_M,THROUGHPUT
    chip=replace(detector(),qe_peak=qe)
    # The transport produces J / (m² sr) integrated over the gated exposure.
    watts=integrated*throughput*THROUGHPUT/time
    _,_,adu,sat=read_sensor(watts,WAVE_M,time,chip=chip)
    return (adu-chip.black_level_adu)*chip.electrons_per_adu,sat


def identify(lit,reference,invalid):
    """Use only registered electron counts. Reject static/noisy or clipped sites."""
    from drone_guide_range import detector
    chip=detector()
    values=lit-reference
    values[:,invalid]=0
    variance=np.maximum(lit+reference,0)+2*(chip.read_noise_e**2+chip.electrons_per_adu**2/12)
    floor=10*np.sqrt(variance.max(0))
    result=read(values,noise_floor=floor)
    snr=np.divide(values,np.sqrt(variance))
    usable=(snr>=6)&~invalid
    result.update(sites_per_frame_min=int(usable.sum((1,2)).min()),
                  median_lit_snr=float(np.median(snr[usable])) if usable.any() else None)
    return result

