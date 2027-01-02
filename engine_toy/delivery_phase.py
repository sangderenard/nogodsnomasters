"""Path-resolved pupil estimate for a stationary, weakly guiding circular fiber.

Finite skew rays propagate down the unrolled cable at its measured arclength.
The two reflection eigenphases are given separately. No bend-induced mode
conversion, stress birefringence, scramble or measured intermodal coherence.
This estimate is deliberately not a calibration for the interferometer.
"""
from contextlib import closing
import numpy as np
from camera_designer import volume_march as vm
from camera_designer.wave_t4_calibrations import C_LIGHT
from camera_software.complex_optical_operators import dielectric_interface,optical_phase
from scatter_return import _mesh


def guide(position,slope,length,radius,n,na,*,phase):
    """Exact circular billiard positions. A skew ray's chord angle is invariant."""
    p = np.asarray(position,dtype=np.float64)
    d = np.asarray(slope,dtype=np.float64)
    speed = np.linalg.norm(d,axis=1)
    if np.any(speed>na) or np.any(np.linalg.norm(p,axis=1)>radius):
        raise ValueError("Unaccepted entrance ray")
    cos = np.sqrt(1.-(speed/n)**2)
    travelled = length/cos
    traverse = travelled*speed/n
    unit = np.divide(d,speed[:,None],out=np.zeros_like(d),where=speed[:,None]>0)
    a = (p*unit).sum(1)
    half = np.sqrt(np.maximum(0.,radius**2-(p*p).sum(1)+a*a))
    first = half-a
    hit = (traverse>=first)&(speed>0)
    if np.any(half[hit]<=0.):
        raise ValueError("Grazing boundary has no finite chord")
    count = np.zeros(len(p),dtype=np.int64)
    count[hit] = 1+np.floor((traverse[hit]-first[hit])/(2*half[hit])).astype(np.int64)
    contact = p+unit*first[:,None]
    reflection = unit-2*half[:,None]*contact/radius**2
    turn = np.arctan2(unit[:,0]*reflection[:,1]-unit[:,1]*reflection[:,0],(unit*reflection).sum(1))
    def spin(x,angle):
        c,s = np.cos(angle),np.sin(angle)
        return np.column_stack((c*x[:,0]-s*x[:,1],s*x[:,0]+c*x[:,1]))
    last = spin(contact,turn*(count-1))
    forward = spin(unit,turn*count)
    end = p+traverse[:,None]*unit
    end[hit] = last[hit]+forward[hit]*(traverse-first-2*half*(count-1))[hit,None]
    jones = np.ones((len(p),2),complex)
    if phase:
        clad = np.sqrt(n*n-na*na)
        for i in np.flatnonzero(hit):
            ray = np.r_[cos[i],unit[i]*speed[i]/n]
            wall = np.r_[0.,contact[i]/radius]
            result = dielectric_interface(ray,wall,n,clad)
            if not result.total_internal_reflection:
                raise ValueError("Launched outside the guide's total-reflection cone")
            jones[i] = np.diag(result.reflection.matrix)**int(count[i])
    return end,forward*speed[:,None],n*travelled,count,jones


def trace(doc,link,power,*,phase=False):
    """Native glass march, aperture/NA clipping, guided transport and exit pupil."""
    from scipy.stats import qmc
    from light_table_delivery import _channel
    k = link["channel"]
    parts = _channel(doc,k)
    cable = parts["delivery-guide",None]
    spec = cable["cable_spec"]
    core,na = spec["core_radius_m"],spec["numerical_aperture"]
    wave = link["wavelength_m"]
    origin = np.asarray(doc["calibration_origin_m"])
    lens = parts["delivery-lens","launch"]
    medium = vm.glass(lens["material"])
    from dataclasses import replace
    medium = replace(medium,absorption=lambda w:np.full_like(w,link["glass_absorption_per_m"]))
    n = float(medium.index(np.array([wave]))[0])
    def march(element,p,d,target,normal):
        with closing(vm.Body(_mesh(doc,element))) as body:
            v = vm.march(body,medium,p,d,np.full(len(p),wave),seed=911)
        if np.any(np.isin(v["ending"],[vm.UNFINISHED,vm.LOST])):
            raise ValueError("Unresolved path inside delivery glass")
        ray = v["direction"]
        forward = ray@normal
        good = (v["ending"]==vm.LEFT)&(v["entries"]==1)&(v["faces"]==2)&(forward>0)
        step = np.divide((target-v["position_m"])@normal,forward,
                         out=np.zeros(len(p)),where=good)
        return (v["position_m"]+ray*step[:,None]-target,ray,v["power"],v["path_m"]+step,
                good&(step>=0))
    launch = parts["emitter","pump"]["pump_emitter"]
    exit_face = parts["emitter","exit"]["emitter"]
    axis = np.array(launch["direction"])
    u = np.array(lens["lathe_u"])
    basis = np.stack((u,np.cross(axis,u)))
    def tip(end):
        return parts["delivery-socket",end]["ports"][0]["position"]-origin
    uv = qmc.Sobol(2,scramble=True,seed=112).random_base2(power)
    angle = 2*np.pi*uv[:,1]
    uv = np.sqrt(uv[:,:1])*np.column_stack((np.cos(angle),np.sin(angle)))
    p = launch["face_center_m"]-origin+uv@basis*launch["beam_diameter_m"]/2
    delta,d,w,air,ok = march(lens,p,np.broadcast_to(axis,p.shape),tip("launch"),axis)
    before_switch = int(ok.sum())
    ok &= (np.linalg.norm(delta,axis=1)<=core)&(np.linalg.norm(d@basis.T,axis=1)<=na)
    incoming = dict(candidate=len(w),passed=int(ok.sum()),before_switch=before_switch,
                    absorbed=float(np.mean(1.-w)),transmitted=float(w[ok].sum()/len(w)))
    pos,angles,flow,bounces,jones = guide(delta[ok]@basis.T,d[ok]@basis.T,cable["length_m"],
                                        core,n,na,phase=phase)
    out = dict(candidate=len(pos),passed=0,absorbed=0.,transmitted=0.)
    if not len(pos):
        return dict(launch=incoming,collimator=out),None
    direction = angles@basis+np.sqrt(1.-(angles*angles).sum(1,keepdims=True))*axis
    face = np.array(exit_face["face_center_m"])
    offset,ray,t,drift,valid = march(parts["delivery-lens","collimator"],tip("collimator")+pos@basis,
                                   direction,face-origin,axis)
    valid &= np.linalg.norm(offset,axis=1)<=exit_face["beam_diameter_m"]/2
    # The physical stop is a further 1 mm beyond the reference disc.
    bezel = next(n for n in doc["nodes"] if n.get("placement")==parts["emitter","exit"]["placement"]
                 and n["identity"].endswith("laser.bezel"))
    front, = bezel["ports"]
    delta_z = np.subtract(front["position"],face)@axis
    stop = offset+ray*np.divide(delta_z,ray@axis,out=np.zeros(len(t)),where=valid)[:,None]
    valid &= np.linalg.norm(stop@basis.T,axis=1)<=front["radius_m"]
    accepted = w[ok]
    weights = (accepted*t)[valid]
    out.update(passed=int(valid.sum()),absorbed=float(np.average(1.-t,weights=accepted)),
               transmitted=float(weights.sum()/accepted.sum()))
    optics = dict(launch=incoming,collimator=out)
    if not phase or not valid.any():
        return optics,None
    length = (air[ok]+flow+drift)[valid]
    carrier = np.fromiter((optical_phase(C_LIGHT/wave,s) for s in length),np.complex128)
    data = dict(origin_m=offset[valid]+face,direction=ray[valid],wave_m=np.full(len(length),wave),
                channel=np.full(len(length),k),slot=np.full(len(length),link["slot"]),
                path_m=length,bounces=bounces[valid],phasor_sp=carrier[:,None]*jones[valid],
                weight=weights/weights.sum())
    return optics,data


def emitted(doc,reading,*,power=12):
    """Regenerate absolute launch packets for a measured driver solve."""
    rows = []
    for link,source in zip(doc["delivery"]["links"],reading["channels"],strict=True):
        if source["channel"]!=link["channel"]:
            raise ValueError("Driver and linked bank order differ")
        if source["delivered_w"]<=0:
            continue
        optics,paths = trace(doc,link,power,phase=True)
        if paths is None or optics!=link["optics"]:
            raise ValueError("Recalibrate for this cable, lens and sample count")
        paths["power_w"] = paths.pop("weight")*source["delivered_w"]
        rows.append(paths)
    if not rows:
        raise ValueError("No driven exit")
    return {key:np.concatenate([r[key] for r in rows]) for key in rows[0]}
