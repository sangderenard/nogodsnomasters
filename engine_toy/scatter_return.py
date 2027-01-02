"""One exposure of the Dark Studio scatter head, in metres and optical watts.

The diffuse card is sampled in proportion to the deposited flux. Connect each
sample to a point on the pupil by a backwards visibility ray via the return
flat, then follow that light through the actual glass to the detector. No
scene colour or geometric range is placed in the receiver's pixel buffer.
"""
from contextlib import closing
from dataclasses import dataclass

import numpy as np

from light_table_parts import kit
from scatter_mirror import _unit, card_geometry


@dataclass
class Exposure:
    wavelengths_m: np.ndarray
    watts: np.ndarray
    samples: np.ndarray
    card_w: np.ndarray
    visible: int = 0
    entered: int = 0


def _part(doc,role):
    part, = (n for n in doc["nodes"] if n.get("part_role")==role)
    return part


def _mesh(doc,node):
    from vehicle_mesh import _node_solid_geometry
    return _node_solid_geometry(node)[0].reshape(-1,3,3)-doc["calibration_origin_m"]


def _pixels(xy, half, side):
    """Square detector, row zero at the top, positive second coordinate up."""
    rc = (1.+xy[:,[1,0]]*[-1.,1.]/half)*side/2
    return np.minimum(rc.astype(int),side-1).T


def iris(radius, blades=8):
    from camera_software.physical_aperture import LivePhysicalAperture
    return LivePhysicalAperture.iris("scatter-stop",blade_count=blades,opening_radius_m=radius,
                                    assembly_radius_m=.005,thickness_m=.0004)


def receive(doc, calibration, points, gains, rho, *, seed=0, packet_w=None, return_dir=None):
    """One pupil sample per diffuse landing. Spectral bands are time-separated.

    points are the outbound card landings in the calibration frame, with
    NaN at misses. rho is the card's *diffuse* reflectance at each wavelength.
    """
    from camera_designer import volume_march as vm
    from camera_designer.parametric_surfaces import MirrorSurface, SensorSurface

    mirror, lens, stop, detector = (_part(doc,k) for k in (
        "receive-mirror","receiver-objective","receiver-stop","optical-detector"))
    origin = np.array(doc["calibration_origin_m"])
    aperture, spec = stop["aperture_m"],detector["sensor"]
    shape = (len(calibration.wavelengths),spec["side"],spec["side"])
    out = Exposure(calibration.wavelengths.copy(),np.zeros(shape),np.zeros(shape,dtype=np.int32),
                   np.zeros((shape[0],256,256)))
    flux = kit("cps_power_w")*np.asarray(gains)[:,None,None]*calibration.fraction
    if points.shape != (*flux.shape,3) or rho.shape != flux.shape or not np.isfinite(flux).all() or (flux<0).any():
        raise ValueError("Each calibrated spot needs a landing and nonnegative finite incident power")
    if packet_w is not None:
        if packet_w.shape!=flux.shape or packet_w.dtype!=np.float64:
            raise ValueError("One float64 watt reading per launch required")
        packet_w.fill(0.)
    valid = np.isfinite(points).all(axis=-1) & (flux>0.)
    card = card_geometry(doc)
    lo,hi = card.min(axis=(0,1)),card.max(axis=(0,1))
    valid &= ((points[...,:2]>=lo[:2]) & (points[...,:2]<hi[:2])).all(axis=-1)
    band = np.nonzero(valid)[0]
    rc = _pixels(points[valid][:,:2]-(lo+hi)[:2]/2,(hi-lo)[:2][::-1]/2,256)
    np.add.at(out.card_w,(band,*rc),flux[valid])
    valid &= np.isfinite(rho) & (rho>0.)
    if not valid.any():
        return out
    p,band = points[valid],np.nonzero(valid)[0]
    watts = flux[valid]*rho[valid]
    rng = np.random.default_rng(seed)
    phi = rng.uniform(0.,2*np.pi,len(p))
    radius = aperture*np.sqrt(rng.random(len(p)))
    pupil = np.zeros_like(p) + (np.array(stop["reference_position"])-origin)
    pupil[:,1:] += radius[:,None]*np.stack((np.cos(phi),np.sin(phi)),axis=1)
    normal = np.array(mirror["face_normal"])
    centre = np.array(mirror["reference_position"])-origin + normal*mirror["panel_thickness_m"]/2
    virtual = p-2*((p-centre)@normal)[:,None]*normal
    ray = _unit(virtual-pupil)
    outline = np.array(mirror["panel_corners_m"])+centre
    with closing(vm.Body(outline[[(0,1,2),(0,2,3)]],closed=False)) as flat:
        which,distance = flat.nearest(pupil,ray)
    mask = which>=0
    if stop.get("iris_blades"):
        offsets = pupil - (np.asarray(stop["reference_position"])-origin)
        mask &= iris(aperture,stop["iris_blades"]).open_mask(offsets[:,1],offsets[:,2])
    blockers = [_mesh(doc,n) for n in doc["nodes"] if n.get("part_role")=="receiver-cap"]
    if blockers:
        with closing(vm.Body(np.concatenate(blockers),closed=False)) as hood:
            mask &= hood.nearest(pupil,ray)[1]>distance
    if not mask.any():
        return out
    pivot = pupil[mask]+distance[mask,None]*ray[mask]
    toward = MirrorSurface()
    reflected = np.array([toward.reflect(d,normal) for d in ray[mask]])
    with closing(vm.Body(card,closed=False)) as target:
        face,travel = target.nearest(pivot,reflected)
        visible = (face>=0) & (target.normals[face,2]<0.)
    out.visible = int(visible.sum())
    if not out.visible:
        return out
    ids = np.flatnonzero(mask)[visible]
    # One Monte Carlo draw from a uniform disk. Include Lambert's cosine,
    # pupil foreshortening and inverse-square spreading over the unfolded path.
    length = distance[ids]+travel[visible]
    weight = watts[ids]*mirror["reflectance"]*aperture**2*reflected[visible,2]*ray[ids,0]/length**2
    channel = band[ids]
    with closing(vm.Body(_mesh(doc,lens))) as body:
        trace = vm.march(body,vm.glass(lens["material"]),pivot[visible],-ray[ids],
                         calibration.wavelengths[channel],seed=seed)
    out.entered = int((trace["entries"]>0).sum())
    sensor = SensorSurface(z_pos=(np.array(detector["reference_position"])-origin)[0],r_max=spec["radius_m"])
    t,hit,_ = sensor.intersect_batch(trace["position_m"][:,::-1],trace["direction"][:,::-1])
    ok = (trace["ending"]==vm.LEFT) & (trace["entries"]>0) & np.isfinite(t) & (t>0.)
    rc = _pixels(hit[ok,:2],spec["radius_m"],spec["side"])
    received = weight[ok]*trace["power"][ok]
    if packet_w is not None:
        packet_w.flat[np.flatnonzero(valid)[ids[ok]]] = received
    if return_dir is not None:
        return_dir.reshape(-1,3)[np.flatnonzero(valid)[ids[ok]]] = -reflected[visible][ok]
    np.add.at(out.watts,(channel[ok],*rc),received)
    np.add.at(out.samples,(channel[ok],*rc),1)
    return out
