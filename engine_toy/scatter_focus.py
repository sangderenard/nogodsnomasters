"""Bench focus sweep. Compare exact refracting faces at a common detector plane."""
import numpy as np

from light_table_parts import plano_convex
from optical_bench_parts import achromat_doublet
from scatter_cluster import FOCUS, FRONT, LENS_D, SENSOR_RADIUS
from scatter_return import iris
from drone_scan import SIDE


def focus_test(wavelengths_m, distance_m, *, doublet=False, radius_m=.0042):
    """Best common plane and point RMS per band, from the lens's front vertex."""
    from camera_designer.compound_optics import CompoundLens, ConicSurface, FlatSurface, TerminationReason
    from camera_designer.glass_catalog import glass
    prescription = achromat_doublet(.030,.010) if doublet else plano_convex(FOCUS,LENS_D)
    stop = iris(radius_m)
    # Equal-area sample of the pupil. Each ray leaves the same on-axis object point.
    index = np.arange(512)
    theta = index*np.pi*(3.-np.sqrt(5.))
    y,z = radius_m*np.sqrt((index+.5)/len(index))*np.array([np.cos(theta),np.sin(theta)])
    opened = stop.open_mask(y,z)
    source = np.array([FRONT-distance_m,0.,0.])
    offsets,slopes = [],[]
    for lam in wavelengths_m:
        n = float(glass("N-BK7").n(lam*1e6))
        lens = CompoundLens()
        t = prescription["center_thickness_m"]
        if doublet:
            flint = float(glass(prescription["flint_glass"]).n(lam*1e6))
            positions = [0.,prescription["crown_thickness_m"],t]
            for x,r,na,nb in zip(positions,prescription["radii_m"],[1.,n,flint],[n,flint,1.],strict=True):
                lens.add(ConicSurface(x,r,na,nb,prescription["diameter_m"]/2))
        else:
            lens.add(ConicSurface(0.,prescription["radius_of_curvature_m"],1.,n,LENS_D/2))
            lens.add(FlatSurface(t,n,1.,LENS_D/2))
        paths = [lens.trace(source,np.array([0.,u,v])-source) for u,v in zip(y[opened],z[opened])]
        if any(p.reason!=TerminationReason.PASSED for p in paths):
            raise ValueError("Pupil vignetted during focus survey")
        p = np.array([ray.origin for ray in paths])
        d = np.array([ray.direction for ray in paths])
        slope = d[:,1:]/d[:,:1]
        offsets.append(p[:,1:]-slope*p[:,:1])
        slopes.append(slope)
    b,a = np.array(offsets),np.array(slopes)
    ab,aa = (a*b).sum((1,2)),(a*a).sum((1,2))
    focus = -ab.sum()/aa.sum()
    def rms(plane):
        return np.sqrt(np.mean(np.sum((b+a*plane)**2,axis=2),axis=1))/(2*SENSOR_RADIUS/SIDE)
    return dict(plane_mm=focus*1000.,band_mm=(-1000.*ab/aa).tolist(),rms_pixels=rms(focus).tolist(),
                original_rms_pixels=rms(FOCUS).tolist(),pupil_samples=int(opened.sum()))
