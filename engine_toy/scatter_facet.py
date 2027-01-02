"""Single-facet T4 bench calibration and independent-facet irradiance estimate.

The table is for one measured card distance. It assumes uniform illumination
of a planar facet, incidence in its long axis, no coherent addition across
facets, and paraxial propagation between the fold and the calibration card.
"""
from dataclasses import dataclass

import numpy as np

from scatter_mirror import _unit


def _frame(node):
    q = np.array(node["panel_corners_m"])
    right = _unit(q[1]-q[0])
    normal = _unit(np.array(node["face_normal"]))
    return np.array([right,np.cross(normal,right),normal])


@dataclass
class FacetTable:
    angles_deg: np.ndarray
    wavelengths_m: np.ndarray
    distance_m: float
    pitch_m: float
    intensity: np.ndarray

    def at(self, incidence_deg, band):
        if not self.angles_deg[0]<=incidence_deg<=self.angles_deg[-1]:
            raise ValueError("Incidence outside calibration")
        i = int(np.clip(np.searchsorted(self.angles_deg,incidence_deg),1,len(self.angles_deg)-1))
        a,b = self.angles_deg[i-1:i+1]
        f = (incidence_deg-a)/(b-a)
        return (1-f)*self.intensity[i-1,band]+f*self.intensity[i,band]

    def write(self,path):
        np.savez_compressed(path,**vars(self))

    @classmethod
    def read(cls,path):
        with np.load(path,allow_pickle=False) as data:
            return cls(data["angles_deg"],data["wavelengths_m"],float(data["distance_m"]),
                       float(data["pitch_m"]),data["intensity"])


def bake(node, wavelengths_m, distance_m, *, angles=(39.,42.,45.,48.,51.), n=512, dx=6e-6):
    """Measure a physical facet's projected aperture on the outgoing chief ray's normal plane."""
    from camera_designer.parametric_surfaces import MirrorSurface
    from camera_designer.wave_t4_calibrations import area_mask,propagate

    angles = np.asarray(angles,dtype=float)
    if (not np.all(np.isfinite(angles)) or len(angles)<2 or np.any(np.diff(angles)<=0)
            or angles[0]<0 or angles[-1]>=90 or distance_m<=0):
        raise ValueError("Supply increasing incidence angles and a forward plane")
    q = np.asarray(node["panel_corners_m"])@_frame(node).T
    mirror = MirrorSurface(r_max=np.linalg.norm(q,axis=1).max())
    a = np.radians(angles)
    incoming = np.stack((np.sin(a),np.zeros_like(a),-np.cos(a)),axis=1)
    t,_,normals = mirror.intersect_batch(-incoming*.01,incoming)
    if not np.isfinite(t).all():
        raise ValueError("The parametric chief ray missed the facet")
    response = []
    for ray,normal in zip(incoming,normals,strict=True):
        reflected = mirror.reflect(ray,normal)
        basis = np.array([[reflected[2],0.,-reflected[0]],[0.,1.,0.]])
        transform = np.linalg.inv(basis@np.stack((q[1]-q[0],q[3]-q[0]),axis=1))
        def inside(x,y):
            return ((abs(transform[0,0]*x+transform[0,1]*y)<=.5)
                    & (abs(transform[1,0]*x+transform[1,1]*y)<=.5))
        projected = area_mask(inside,n,dx)
        field = np.broadcast_to(projected,(len(wavelengths_m),n,n))
        # The native angular-spectrum dispatch accepts 1, 3, 4, 8, 16 or 32 lanes.
        # Independent wavelengths require no padding or cross-band mixing.
        blocks = (slice(None),) if len(field) in (1,3,4,8,16,32) else (
            slice(i,i+1) for i in range(len(field)))
        power = np.concatenate([abs(propagate(field[s],dx,distance_m,wavelengths_m[s]))**2
                                for s in blocks])
        response.append(power/power.sum((1,2),keepdims=True))
    return FacetTable(angles,np.array(wavelengths_m),distance_m,dx,np.array(response,dtype=np.float32))


def wave_landings(doc,calibration,nodes,geometric,table,*,seed=0):
    """Importance-sample the propagated spot for each illuminated facet, keeping its T1 power."""
    if table.distance_m!=doc["card_distance_m"] or not np.array_equal(table.wavelengths_m,calibration.wavelengths):
        raise ValueError("The card distance or wavelengths differ from the calibration")
    rng = np.random.default_rng(seed)
    points = np.full_like(geometric,np.nan)
    for index,node in enumerate(nodes):
        band = node["channel"]
        valid = (calibration.facets[band]==index) & np.isfinite(geometric[band]).all(axis=-1)
        count = int(valid.sum())
        if not count:
            continue
        right,_,normal = _frame(node)
        theta = np.degrees(np.arccos(abs(normal[0])))
        kernel = table.at(theta,band)
        cdf = np.cumsum(kernel.ravel(),dtype=float)
        samples = np.searchsorted(cdf,cdf[-1]*(np.arange(count)+rng.random(count))/count)
        row,col = np.unravel_index(samples,kernel.shape)
        axis = _unit(calibration.directions[band][valid].mean(axis=0))
        up = _unit(np.cross(axis,right))
        right = np.cross(up,axis)
        center = np.asarray(node["reference_position"])-doc["calibration_origin_m"]+normal*node["panel_thickness_m"]/2
        d = table.pitch_m*((col[:,None]-kernel.shape[1]//2)*right+(row[:,None]-kernel.shape[0]//2)*up)
        spots = center+d
        points[band][valid] = spots+(table.distance_m-spots[:,2,None])*axis/axis[2]
    return points
