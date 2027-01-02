"""Dark Table beacon acquisition from a wide exposure. The aim code sees pixels only."""
from contextlib import ExitStack,closing
from pathlib import Path
import json
import numpy as np
from drone_optical_bench import setup, bodies, trace, axial, z, solve_drive, illumination, vm
from scatter_mirror import card_geometry
from drone_thruster_pack import _pose


def read_target(image,calibration):
    # Calibrated centroid of received power. Signal axes point right and up.
    xy = np.stack(np.meshgrid(np.arange(z.SIDE)+.5,np.arange(z.SIDE)+.5),-1)
    if image.sum()<=0: raise ValueError("No beacon")
    p = (image[...,None]*xy).sum((0,1))/image.sum()
    v = (p-z.SIDE/2)*2*z.IMAGE/z.SIDE
    r = np.linalg.norm(v)
    if r==0:return np.zeros(2)
    angle=np.interp(r,calibration[:,1],np.radians(calibration[:,0]))
    return np.degrees(angle)*v/r


def capture(doc,body,points,axis,rows):
    # Rotate the barrel about the ball centre. The spot and table stay put.
    rx,ry=_pose(*axis)
    src=(points+z.FRONT*z.Z)@(rx@ry)-z.FRONT*z.Z
    radius=np.linalg.norm(src[:,:2],axis=1)
    angle=np.degrees(np.arctan2(radius,src[:,2]))
    offset=np.interp(angle,rows[:,0],rows[:,5])
    rng=np.random.default_rng(991)
    u=rng.uniform(0.,np.pi*2,len(src))
    pupil=(-src[:,:2]/radius[:,None]*offset[:,None]+
           .00043*np.sqrt(rng.random((len(src),1)))*np.column_stack([np.sin(u),np.cos(u)]))
    ids,p,d,w=trace(doc,body,src,pupil,532e-9,752)
    t=(-axial(doc,"optical-detector")-p[:,2])/d[:,2]
    uv=-(p[:,:2]+t[:,None]*d[:,:2])
    good=(t>0)&(np.linalg.norm(uv,axis=1)<z.IMAGE)
    bins=np.floor((1+uv[good]/z.IMAGE)*z.SIDE/2).astype(int)
    img=np.zeros((z.SIDE,z.SIDE))
    np.add.at(img,(bins[:,1],bins[:,0]),w[good])
    return img


def run(out):
    angles=(0.,0.)
    report=[]
    for zoom in (0.,1.):
        doc=setup(.42,zoom,target_x=.103)
        with ExitStack() as stack:
            optics=bodies(doc,stack)
            if zoom==0:
                solve_drive(doc,{0:1.})
                rays,_,gains=illumination(doc,side=160)
                if gains[0]<=0:raise ValueError("Unpowered laser")
                r=rays.reshape(-1,rays.shape[-1]).astype(np.float64)
                with closing(vm.Body(card_geometry(doc))) as card:
                    face,distance=card.nearest(r[:,:3],r[:,3:6])
                if (face<0).any():raise ValueError("Missed card")
                points=r[:,:3]+distance[:,None]*r[:,3:6]
                rows=np.load(out/"wide-4800.npz")["rows"]
            else:
                rows=np.load(out/"field-1.0-0.42.npz")["rows"]
            rows=rows[rows[:,3]>.8]
            image=capture(doc,optics,points,angles,rows)
            measured=read_target(image,rows)
            report.append(dict(zoom=zoom,command_deg=list(angles),image_deg=measured.tolist(),
                        counts=float(image.sum())))
            np.save(out/f"acquire-{int(zoom)}.npy",image)
            if zoom==0:
                angles=(-measured[1],measured[0])
                print("detected",measured,flush=True)
    receipt=dict(exposures=report,reference_deg=float(np.degrees(np.arctan2(points[:,0].mean(),points[:,2].mean()))),
                 residual_deg=float(np.linalg.norm(measured)))
    (out/"aim.json").write_text(json.dumps(receipt,indent=2))
    print(receipt,flush=True)


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
