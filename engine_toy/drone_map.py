"""Incremental hull-frame map from a stream of indexed range and radiometry packets.

No simulation imports. A face requires all four raster neighbours from one
exposure. Holes remain holes, and unclassified range samples retain NaN spectra.
"""
import argparse
import json
from pathlib import Path
import numpy as np


def norm(x):
    return np.linalg.norm(x,axis=-1)


def unit(x):
    length = norm(x)[...,None]
    return x/np.where(length>0,length,np.nan)


def corners(a, size=1):
    return np.stack([a[:-size,:-size],a[:-size,size:],
                     a[size:,size:],a[size:,:-size]],axis=2)


def cells(points, directions, distance, fraction, aperture):
    xyz = corners(points)
    ray = corners(directions)
    mean_ray = unit(ray.mean(2))
    normal = unit(np.cross(xyz[:,:,2]-xyz[:,:,0],xyz[:,:,3]-xyz[:,:,1]))
    incidence = (normal*mean_ray).sum(-1)
    normal = np.where((incidence>0)[...,None],-normal,normal)
    step = norm(ray-np.roll(ray,1,axis=2))*corners(distance).min(2)[...,None]
    edge = norm(xyz-np.roll(xyz,1,axis=2))
    # Reject grazing silhouettes and depth jumps. Test the fourth range
    # against the plane inferred from the other three before interpolating.
    plane = unit(np.cross(xyz[:,:,1]-xyz[:,:,0],xyz[:,:,3]-xyz[:,:,0]))
    error = abs(((xyz[:,:,2]-xyz[:,:,0])*plane).sum(-1))
    good = ((edge<=3*step).all(-1) & (error<=.04*step.min(2))
            & (abs(incidence)>1/3))
    # Undo the geometric factors using *measured* range and estimated tilt.
    projected = abs((ray*normal[:,:,None,:]).sum(-1))
    factor = (corners(distance)/aperture)**2/projected
    spectrum = (corners(fraction)*factor[...,None]).mean(2)
    return good,spectrum,step.min(2),error


def patches(points, origin, good, response, pitch, returned):
    """Greedy square reductions, contingent on every original cell being supported."""
    from numpy.lib.stride_tricks import sliding_window_view as windows
    free = good.copy()
    h,w = points.shape[:2]
    indices = np.arange(h*w).reshape(h,w)
    faces, spectra, support, raw = [],[],[],[]
    for side in (16,8,4,2,1):
        if side>=min(h,w):
            continue
        blocks = windows(free,(side,side))
        candidates = blocks.all((-2,-1))
        if side>1:
            # Every cell must belong to the same measured plane and spectral
            # interval, including interior samples, before deleting any vertex.
            known = np.isfinite(response).all(-1)
            material = np.nan_to_num(response)
            span = np.ptp(windows(material,(side,side),axis=(0,1)),axis=(-1,-2))
            count = windows(known,(side,side)).sum((-1,-2))
            candidates &= ((count==0) | ((count==side**2)&(span.max(-1)<=.02)))
            for y,x in zip(*np.nonzero(candidates)):
                if not blocks[y,x].all():
                    continue
                p = points[y:y+side+1,x:x+side+1]
                n = unit(np.cross(p[0,-1]-p[0,0],p[-1,0]-p[0,0]))
                if np.max(abs((p-p[0,0])@n)) > .04*pitch[y:y+side,x:x+side].min():
                    continue
                free[y:y+side,x:x+side] = False
                q = indices[y:y+side+1,x:x+side+1]
                faces.append([q[0,0],q[0,-1],q[-1,-1],q[-1,0]])
                spectra.append(response[y:y+side,x:x+side].mean((0,1)))
                support.append(side**2)
                raw.append(returned[y:y+side,x:x+side].mean((0,1)))
        else:
            faces.extend(corners(indices)[free])
            spectra.extend(response[free])
            raw.extend(returned[free])
            support.extend([1]*int(free.sum()))
    quad = np.asarray(faces,dtype=int).reshape(-1,4)
    triangles = quad[:,[[0,1,2],[0,2,3]]].reshape(-1,3)
    pts = points.reshape(-1,3)[triangles]
    n = np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
    # A finite moving flat walks the exit pupil between strobes.
    eye = origin if origin.ndim==1 else origin.reshape(-1,3)[triangles[:,0]]
    reverse = ((pts[:,0]-eye)*n).sum(1)>0
    triangles[reverse] = triangles[reverse,::-1]
    def per_triangle(a):
        return np.repeat(np.asarray(a,dtype=np.float64).reshape(-1,response.shape[-1]),2,axis=0)
    return triangles,per_triangle(spectra),np.repeat(support,2),per_triangle(raw)


class Survey:
    def __init__(self):
        self.views = {}
        self.history = []

    def update(self, packet):
        bands = packet["bands_nm"]
        heads = packet["heads"]
        if not self.views:
            self.bands,self.heads = bands,heads
        if not np.array_equal(bands,self.bands) or not np.array_equal(heads,self.heads):
            raise ValueError("A different calibration needs its own survey")
        turn = packet["turn_deg"]
        distance = packet["range_m"]
        flux = packet["return_fraction"]
        if flux.shape!=(*distance.shape,len(bands)):
            raise ValueError("Bad spectral packet")
        for i,name in enumerate(heads):
            key = (str(name),*turn)
            org,ray = packet["origin_m"][i],packet["direction"][i]
            if key not in self.views:
                self.views[key] = dict(org=org,ray=ray,count=np.zeros_like(distance[i]),
                    length=np.zeros_like(distance[i]),n=np.zeros_like(flux[i]),power=np.zeros_like(flux[i]))
            v = self.views[key]
            if not np.array_equal(v["org"],org) or not np.array_equal(v["ray"],ray):
                raise ValueError("The indexed bearing moved during a fixed-pose survey")
            active = packet["active"][i]
            hit = active & np.isfinite(distance[i]) & (distance[i]>0)
            v["count"] += hit
            v["length"] += np.where(hit,distance[i],0.)
            valid = hit[...,None] & np.isfinite(flux[i])
            v["power"] += np.where(valid,flux[i],0.)
            v["n"] += valid
            d = v["length"]/np.where(v["count"],v["count"],np.nan)
            fraction = v["power"]/np.where(v["n"],v["n"],np.nan)
            p = org+ray*d[...,None]
            good,response,pitch,error = cells(p,ray,d,fraction,packet["aperture_m"][i])
            tri,spectrum,support,raw = patches(p,org,good,response,pitch,corners(fraction).mean(2))
            v.update(p=p.reshape(-1,3),tri=tri,spectrum=spectrum,support=support,returned=raw,
                     cells=int(good.sum()),error=error[good])
        self.history.append(dict(tilt_pan_deg=turn.tolist(),returns=int(np.isfinite(distance).sum()),
            spectrum_returns=int(np.isfinite(flux).all(-1).sum()),
            sample_sites=sum(int((v["count"]>0).sum()) for v in self.views.values()),
            supported_quads=sum(v["cells"] for v in self.views.values()),
            triangles=sum(len(v["tri"]) for v in self.views.values())))

    def save(self,path):
        views = list(self.views.values())
        def cat(field):
            return np.concatenate([v[field] for v in views])
        points = cat("p")
        used = np.isfinite(points).all(-1)
        remap = np.cumsum(used)-1
        offsets = np.cumsum([0]+[len(v["p"]) for v in views[:-1]])
        faces = np.concatenate([v["tri"]+offset for v,offset in zip(views,offsets)])
        assert used[faces].all()
        np.savez_compressed(path,points_m=points[used],triangles=remap[faces],response=cat("spectrum"),
            return_fraction=cat("returned"),bands_nm=self.bands,support_cells=cat("support"),head_names=self.heads,
            head_id=np.repeat([list(self.heads).index(k[0]) for k in self.views],[len(v["tri"]) for v in views]),
            views=np.array([v["org"] for v in views]),samples=cat("count").ravel()[used].astype(int))
        return dict(known_faces=int(np.isfinite(cat("spectrum")).all(-1).sum()),
            corner_residual_p95_mm=float(np.percentile(cat("error"),95)*1000) if len(faces) else None)


def integrate(stage):
    survey = Survey()
    frames = sorted((stage/"frames64").glob("frame-*.npz"))
    if not frames:
        raise ValueError("No raster frames")
    stats = {}
    for i,path in enumerate(frames):
        with np.load(path,allow_pickle=False) as frame:
            survey.update(frame)
            if i==0:
                stats["coarse"] = survey.save(stage/"coarse.npz")
                stats["boresight"] = {str(head):dict(median_m=float(np.nanmedian(d)),
                    active=int(a.sum()),returns=int(np.isfinite(d).sum()),
                    spectra=int(np.isfinite(f).all(-1).sum())) for head,d,a,f in
                    zip(frame["heads"],frame["range_m"],frame["active"],frame["return_fraction"])}
        if i==9:
            stats["nine"] = survey.save(stage/"nine.npz")
        print(i,survey.history[-1],flush=True)
    stats["integrated"] = survey.save(stage/"integrated.npz")
    stats["history"] = survey.history
    (stage/"survey.json").write_text(json.dumps(stats,indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",type=Path)
    integrate(parser.parse_args().stage)
