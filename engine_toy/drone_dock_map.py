"""Register the five independent raster returns without scene geometry or material IDs."""
import json
from pathlib import Path
import numpy as np
from scipy.spatial import Delaunay
from drone_map import Survey, unit, cells
from drone_thruster_pack import _pose, _turn
from drone_survey_head import IN_SOCKET


class Registration:
    def __init__(self,folder):
        self.info = json.loads((folder/"encoders.json").read_bytes())
        self.cal = dict(np.load(folder/"raster.npz"))
        self.xyz = self.cal["exit_m"]
        self.d = self.cal["direction"]
        self.active = self.cal["throughput"]>0
        self.regions = {}
        for i in (0,2,3,4):
            valid = np.flatnonzero(self.active[i])
            d = self.d[i].reshape(-1,3)[valid]
            t = Delaunay(d[:,1:]/d[:,:1])
            self.regions[i] = t,valid[t.simplices]

    def register(self,length,received):
        # Calibrate away exposure and optical transmission. Retain raw readings on disk.
        from drone_map import norm
        power = np.divide(received,self.cal["throughput"],out=np.full_like(received,np.nan),where=self.active)
        o,d = self.xyz,self.d
        p = o+d*length[...,None]
        target = p[1].reshape(-1,3)
        signed = np.full((*length.shape[1:],len(length)),np.nan)
        signed[:,:,1] = power[1]
        for i,(t,lookup) in self.regions.items():
            # Project each target into the other channel, correcting for pupil walk.
            pupil = o[i].reshape(-1,3)
            estimate = np.nanmean(pupil,axis=0)
            for _ in range(2):
                local = target-estimate
                k = t.find_simplex(local[:,1:]/local[:,:1])
                idx = lookup[k]
                estimate = pupil[idx].mean(1)
            row,col = np.unravel_index(idx,length.shape[1:])
            # No extrapolation, no interpolation over clipped samples or across missing rows.
            keep = (k>=0)&(np.ptp(row,axis=1)==1)&(np.ptp(col,axis=1)==1)
            ids = np.flatnonzero(keep)
            idx = idx[ids]
            a,b,c = np.moveaxis(p[i].reshape(-1,3)[idx],1,0)
            x,y = row[ids].min(1),col[ids].min(1)
            good,_,step,_ = cells(p[i],d[i],length[i],power[i,...,None],self.info["aperture_m"])
            v,w = b-a,c-a
            n = unit(np.cross(v,w))
            z = target[ids]-a
            # The independently measured green point must lie on this measured facet.
            supported = good[x,y] & (abs(np.sum(n*z,axis=1))<=.04*step[x,y])
            area = norm(np.cross(v,w))
            def side(u,v):
                return np.sum(np.cross(u,v)*n,axis=1)/area
            j,l = side(z,w),side(v,z)
            weights = np.stack((1.-j-l,j,l),axis=1)
            supported &= (weights>=0.).all(1)
            rays = d[i].reshape(-1,3)[idx]
            incidence = np.abs(np.einsum("ik,ijk->ij",n,rays))
            reflected = power[i].ravel()[idx]*length[i].ravel()[idx]**2/incidence
            projected = np.abs(np.sum(n*d[1].reshape(-1,3)[ids],axis=1))
            value = np.sum(weights*reflected,axis=1)*projected/length[1].ravel()[ids]**2
            signed.reshape(-1,len(length))[ids[supported],i] = value[supported]
        return signed

    def packets(self,path):
        with np.load(path) as packet:
            pitch,pan = float(packet["pitch"]),float(packet["pan"])
            distance,received = packet["range_m"],packet["received"]
            tilt,turn = _pose(pitch,pan)
            for i,angle in enumerate(packet["hull_deg"]):
                yaw = _turn(np.array([0.,1.,0.]),angle)
                mat = yaw@self.info["frame"]@tilt@turn@IN_SOCKET
                pole = yaw@self.info["pivot_m"]+self.xyz[1]@mat.T
                with np.errstate(invalid="ignore",divide="ignore"):
                    flux = self.register(distance[i],received[i])
                yield dict(heads=np.array(["forward"]),turn_deg=np.array([pitch,pan,angle]),
                           origin_m=pole[None],direction=(self.d[1]@mat.T)[None],
                           aperture_m=np.array([self.info["aperture_m"]]),
                           range_m=distance[i,1:2],active=self.active[1:2],
                           bands_nm=self.cal["bands_nm"],return_fraction=flux[None])


def integrate(folder):
    camera = Registration(folder)
    survey = Survey()
    stats = []
    for j,path in enumerate(sorted(folder.glob("pass-*.npz"))):
        for i,packet in enumerate(camera.packets(path)):
            survey.update(packet)
            if j==0 and i==0:
                survey.save(folder/"first.npz")
        record = dict(survey.history[-1],stops=len(survey.views))
        if j in (0,4,12):
            record.update(survey.save(folder/("equator.npz" if j==0 else "sparse.npz" if j==4 else "integrated.npz")))
        record.update(returns=sum(r["returns"] for r in survey.history),
                      spectrum_returns=sum(r["spectrum_returns"] for r in survey.history))
        stats.append(record)
        print(j,record,flush=True)
    (folder/"survey.json").write_text(json.dumps(stats,indent=2))



def validate(folder):
    """Test new bearings against only the integrated survey, using the normal T1 path."""
    from contextlib import closing
    from drone_scan import scene_buffers,T1Scanner
    from drone_dock_survey import cast
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    import pygame
    root = Path(volume_march.__file__).resolve().parents[1]
    with np.load(folder/"integrated.npz") as a:
        tri = a["points_m"][a["triangles"]]
    reference = Registration(folder)
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        errors,total = [],0
        with closing(T1Scanner(root,scene_buffers(tri,_build_gpu_bvh))) as worker:
            for p in reference.packets(folder/"held-00.npz"):
                active = p["active"] & np.isfinite(p["range_m"])
                total += int(active.sum())
                predicted,h = cast(worker,p["origin_m"],p["direction"],active)
                errors.extend(abs(predicted-p["range_m"])[h>=0])
    finally:
        pygame.display.quit()
    mm = np.array(errors)*1.e3
    data = dict(active=total,covered=len(mm),uncovered=total-len(mm),median_mm=float(np.median(mm)),
                p95_mm=float(np.percentile(mm,95)),p99_mm=float(np.percentile(mm,99)),
                above_10_mm=int((mm>10).sum()),max_mm=float(mm.max()))
    print(data)
    (folder/"validation.json").write_text(json.dumps(data,indent=2))

