"""Coherent normal-incidence dielectric films for a removable injection corrector.

Power-normalized outside the stack. n + ik and forward exp(+i k z), as in T4.
The two macroscopic substrate faces are separate ports. A stack includes all
internal reflections between its own layers. No etalon feedback across the carrier.
"""
from functools import lru_cache
from pathlib import Path
import numpy as np
from camera_software.complex_optical_operators import dielectric_interface, optical_phase
from camera_designer.wave_t4_calibrations import C_LIGHT
from scatter_cluster import X


@lru_cache(maxsize=1)
def constants():
    data = {}
    with Path(__file__).with_name("drone_coating_nk.txt").open(encoding="utf-8-sig") as table:
        for line in table:
            if line.startswith("#") or not line.strip():
                continue
            name,w,n,k = line.split()
            data.setdefault(name,[]).append((float(w)*1.e-6,float(n),float(k)))
    return {name:np.asarray(rows,float).T for name,rows in data.items()}


def index(name,lam):
    if name not in constants():
        raise ValueError("Available film measurements are MgF2, SiO2 and Ta2O5")
    w,n,k = constants()[name]
    if not w[0]<=lam<=w[-1]:
        raise ValueError(f"No measured {name} film data at this wavelength")
    return complex(np.interp(lam,w,n),np.interp(lam,w,k))


def stack(layers,lam,ni,nt):
    """Ordered (material, nm) pairs, incident side first. Return r,t at film boundaries."""
    if not layers:
        face = dielectric_interface(X,-X,ni,nt)
        return face.reflection.matrix[0,0],face.transmission.matrix[0,0]
    ns = [ni]
    phase = []
    for name,depth in layers:
        if not np.isfinite(depth) or depth<=0:
            raise ValueError("Every film needs a positive finite thickness in nm")
        n = index(name,lam)
        ns.append(n)
        phase.append(np.exp(2j*np.pi*n*depth*1e-9/lam))
    r = (ns[-1]-nt)/(ns[-1]+nt)
    t = 2*ns[-1]/(ns[-1]+nt)
    for a,b,p in reversed(list(zip(ns,ns[1:],phase))):
        front = (a-b)/(a+b)
        back = p*p*r
        denom = 1+front*back
        t = (1+front)*p*t/denom
        r = (front+back)/denom
    return r,t*np.sqrt(nt/ni)


def film_port(layers,lam,ni,nt):
    """The evaporated stack occupies air that the nominal T4 step already traversed."""
    r,t = stack(layers,lam,ni,nt)
    air = sum(depth for _,depth in layers)*1e-9
    return t*optical_phase(C_LIGHT/lam,-air),dict(reflection=float(abs(r)**2),
        transmission=float(abs(t)**2),absorption=float(1-abs(r)**2-abs(t)**2),
        phase_rad=float(np.angle(t)),extent_m=air)
