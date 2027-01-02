"""Removable crossed phase ruling at the guide laser exit, receiver left bare.

Two separable sinusoidal phases on one surface. Retain their analytic order
weights, including energy outside the camera. Scalar thin-phase design only.
"""
from functools import lru_cache
import numpy as np
from scipy.constants import c
from scipy.special import jv
from connector_bin import _lathe
from scatter_cluster import _seat,X,Y,Z
from drone_guide_range import (AVG_W,WAVE_M,STEPS,TONES_HZ,THROUGHPUT,CONTRAST,
                               digitise,scan,instrument,expose)
from drone_track_readout import camera,pupil_area,beams,z
from drone_guide_tracks import tape_brdf


def mount(m,panel,aim):
    from drone_accessory_ring import prescription
    centre=aim@(.010*Y)
    # The ruling is the outermost plane, coplanar with the receiver objective.
    seat=_seat(m,_lathe("guide.clip",centre,aim@Z,
        [(.021,.00103),(.021,.00160),(.024,.00160),(.024,.00125),
         (.0234,.00125),(.0234,.00103),(.021,.00103)],
        "black_anodize",segments=64,role="scatter-clip"),panel)
    spec=dict(prescription(),pitch_m=4.2e-6,relief_pv_m=1.60e-6,diameter_m=.00250,
        thickness_m=.00060,clear_width_m=.00206,clear_height_m=.00206,
        axis=(aim@Z).tolist(),ruled_axis=(aim@X).tolist(),crossed=True)
    _seat(m,_lathe("guide.scatter",centre,aim@Z,[(.0234,0.),(.0234,.00125),
        (.024,.00125),(.024,0.)],"N-BK7",segments=64,role="guide-grating",optic=spec),seat)


@lru_cache(maxsize=4)
def ruling(glass,pitch,depth):
    from light_table_layout import _law
    from phase_grating_bench import exposure
    # Native T4 comparison for principal orders on a finite line sensor.
    check=exposure(dict(glass=glass,pitch_m=pitch,relief_pv_m=depth),
                   np.array([WAVE_M]),screen_m=.0016)["results"][0]
    m=np.arange(-int(pitch/WAVE_M),int(pitch/WAVE_M)+1)
    sine=np.array([_law("landing",m=float(k),wavelength=WAVE_M,pitch=pitch,
           dx=0.,dz=1.,nx=0.,nz=1.,rx=1.,rz=0.,gx=0.,gz=.0016,ux=1.,uz=0.)["sine"] for k in m])
    energy=jv(m,check["phase_rad"])**2
    u,v=np.meshgrid(sine,sine)
    z2=1-u*u-v*v
    forward=z2>0
    local=np.column_stack([u[forward],v[forward],np.sqrt(z2[forward])])
    fraction=np.outer(energy,energy)[forward]
    return local,fraction,check


def pattern(doc,head,rows,*,clear=False):
    chip,src,eye,axis,_=instrument(doc,head)
    plate,=(n for n in doc["nodes"] if n.get("placement")==head and n.get("part_role")=="guide-grating")
    spec=plate["optic"]
    np.testing.assert_allclose(np.array(plate["reference_position"])+.024*axis-
        [0,doc["hull_height_m"],0],src,atol=1.e-10,rtol=0.)
    if not spec["crossed"]:
        raise ValueError("Expected crossed guide insert")
    right=np.cross((src-eye)/np.linalg.norm(src-eye),axis)
    if clear:
        return chip,src,eye,axis[None,:],np.ones(1),None
    local,fraction,check=ruling(spec["glass"],spec["pitch_m"],spec["relief_pv_m"])
    return chip,src,eye,local@np.array([right,np.cross(axis,right),axis]),fraction,check


def readout(doc,head,rows,raw):
    """Convert measured modulation lengths to axial depth for the receiving pixel.

    This inverse knows the fixed geometry between emitter and array and the
    measured lens distortion only. No order index or ground truth is passed in.
    """
    chip,src,eye,_,_=instrument(doc,head)
    active,_,_,_,rays=camera(doc,rows,head)
    distances=np.full(active.shape,np.nan)
    noise=distances.copy()
    # The chip reports parallel-axis standoff. Undo that calibration and
    # solve the bistatic ellipse along the measured pixel bearing.
    data=np.array(list(scan(chip,raw[active])),float)
    b=src-eye
    d=data[:,0]
    length=d+np.hypot(d,np.linalg.norm(b))
    dot=rays@b
    distances[active]=(length**2-b@b)/(2*(length-dot))
    noise[active]=data[:,1]*(1+d/np.hypot(d,np.linalg.norm(b)))*(
        1+(b@b-dot**2)/(length-dot)**2)/2
    return distances,noise


def fire(worker,tri,diffuse,overlay,doc,rows,head,*,seconds=.008,clear=False):
    """First-bounce bench. Bin all paths by physical pixel before detection."""
    chip,src,eye,direction,weight,reference=pattern(doc,head,rows,clear=clear)
    period=expose(chip,head,seconds=seconds)
    if period<=0:
        raise ValueError("No receiver strobe")
    active,_,axis,_,_=camera(doc,rows,head)
    # Site addresses use the same tangent as drone_guide_ir.camera.
    sensor,=(n["sensor"] for n in doc["nodes"] if n.get("placement")==head
             and n.get("guide_receiver") and n.get("part_role")=="optical-detector")
    across=-np.array(sensor["tangent"])
    up=np.cross(axis,across)
    length,index=beams(worker,np.broadcast_to(src,direction.shape),direction)
    take=(index>=0)&(length>0)&(diffuse[index]>0)
    taps=np.zeros((z.SIDE,z.SIDE,2,4))
    if take.any():
        loc=src+direction[take]*length[take,None]
        to=loc-eye
        back=np.linalg.norm(to,axis=1)
        to/=back[:,None]
        leg,receiver=beams(worker,np.broadcast_to(eye,loc.shape),to)
        visible=(receiver>=0)&(leg>=back-1.e-5)
        ang=np.degrees(np.arccos(np.clip(to@axis,-1,1)))
        rad=np.interp(ang,rows[:,0],rows[:,1])
        xy=to@np.column_stack((across,-up))
        xy*=np.divide(rad,np.linalg.norm(xy,axis=1),out=np.zeros_like(rad),
                     where=np.linalg.norm(xy,axis=1)>0)[:,None]
        col,row=np.floor((xy/z.IMAGE+1)*z.SIDE/2).astype(int).T
        visible&=(ang<=rows[-1,0])&active[row,col]
        a,b,d=tri[index[take]].transpose(1,0,2)
        n=np.cross(b-a,d-a)
        n/=np.linalg.norm(n,axis=1)[:,None]
        incidence=np.abs(np.einsum("ij,ij->i",to,n))
        brdf=tape_brdf(np.einsum("ij,ij->i",direction[take],to),overlay)
        area=np.interp(ang,rows[:,0],pupil_area(rows,z.CLEAR))
        watts=visible*AVG_W*weight[take]*incidence*brdf*area/back**2
        phase=(back+length[take])[:,None,None]*(2*np.pi*np.asarray(TONES_HZ)[None,:,None]/c)
        np.add.at(taps,(row,col),watts[:,None,None]*THROUGHPUT*(1+CONTRAST*np.cos(STEPS-phase)))
    raw=digitise(taps,period).reshape(z.SIDE,z.SIDE,8)
    return raw,reference



def trial(folder):
    from contextlib import closing
    from pathlib import Path
    import json,pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    from drone_scan import HEADS,T1Scanner,scene_buffers
    from drone_track_readout import lane,qualify
    from drone_studio import fixture
    from machine_object_export import json_graph
    doc=fixture(guide_ir=True,guide_scatter=True).document
    (folder/"guide-scatter.json").write_text(json.dumps(json_graph(doc),allow_nan=False))
    rows=np.load(folder.parent/"side850.npz")["rows"]
    rows=rows[rows[:,0]<=qualify(rows)["half_deg"]]
    tri,diffuse,spec=lane(with_overlay=True)
    root=Path(volume_march.__file__).resolve().parents[1]
    frames={}
    report={}
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        with closing(T1Scanner(root,scene_buffers(tri,_build_gpu_bvh))) as worker:
            for head in HEADS:
                for clear in (True,False):
                    raw,ref=fire(worker,tri,diffuse,spec,doc,rows,head,clear=clear)
                    distances,noise=readout(doc,head,rows,raw)
                    label=head+("_clear" if clear else "_fan")
                    frames[label+"_adu"]=raw.astype(np.uint16)
                    frames[label+"_m"]=distances
                    frames[label+"_sigma_m"]=noise
                    valid=np.isfinite(distances)
                    report[label]=dict(accepted=int(valid.sum()),clipped=int((raw>=65535).any(-1).sum()),
                        median_m=float(np.median(distances[valid])) if valid.any() else None)
                    print(label,report[label],flush=True)
    finally:
        pygame.display.quit()
    report["principal_order_check"]=ref
    np.savez_compressed(folder/"range-raw.npz",**frames)
    (folder/"range-raw.json").write_text(json.dumps(report,allow_nan=False,indent=2))


if __name__=="__main__":
    from pathlib import Path
    import sys
    trial(Path(sys.argv[1]))
