"""Faraday bench for the removable cap. SI, float64, monochromatic direct paths.

A single isolated contributor to the field: the front turn. Drive current
is an external test condition. The moving-charge term is conditional on the
supplied charge actually co-rotating, not all charge on the chassis.
"""
from functools import lru_cache
import numpy as np
from scipy.constants import mu_0,c
from camera_designer.beam_diagram import _Laws,_chunked
from camera_software.complex_optical_operators import JonesOperator


@lru_cache(maxsize=1)
def equations():
    import sympy as sp
    import honorary_engine_equation_catalogue as f
    # Project F16.1 onto a light path. Geometry supplies the scalar triple
    # product and midpoint quadrature supplies the integral over the wire.
    rhs=f.eq_F16_1.rhs
    integral,=rhs.atoms(sp.Integral)
    cross,=(a for a in integral.function.atoms(sp.Function) if a.func==f.cross)
    term=rhs.xreplace({integral:integral.function.xreplace({cross:sp.Symbol("projected_dl")})})
    return dict(segment=(sp.Eq(sp.Symbol("dB"),term),),rotation=(f.eq_F19_22,),
                pickup=(f.eq_F15_26,),potential=(f.eq_F15_27,),axial=(f.eq_F16_4,))


FARADAY=_Laws(equations,"camera_cap_faraday")


def charge_test(m,effective_c_m2,lifted_f):
    """One sector at alignment, before transfer. No assumed coupling efficiency."""
    if not np.isfinite([effective_c_m2,lifted_f]).all() or lifted_f<=0:
        raise ValueError("Supply measured effective surface density and lifted capacitance")
    film,=(p for p in m.parts if p.part_role=="electret")
    pad=next(p for p in m.parts if p.part_role=="charge-sector")
    if not np.allclose(pad.attributes["box_axes"],film.attributes["box_axes"]):
        raise ValueError("Start at the charger index")
    delta=(np.array(film.position)-pad.position)[1:]
    a,b=(np.asarray(p.half_extent_m)[1:] for p in (film,pad))
    area=np.prod(np.maximum(0.,np.minimum(a,delta+b)-np.maximum(-a,delta-b)))
    charge=FARADAY("pickup",1,sigma_d=[effective_c_m2],A_plate=[area])["Q_plate"]
    potential=FARADAY("potential",1,Q_plate=charge,C_plate=[lifted_f])["V_plate"]
    return dict(overlap_m2=float(area),sector_c=float(charge[0]),housing_c=-float(charge[0]),
                lifted_v=float(potential[0]))


def projected_field(wire,points,directions):
    """B along each unit ray per ampere. Open turn, no fictitious closing chord."""
    dl=np.diff(wire,axis=0)
    centres=(wire[:-1]+wire[1:])*.5
    r=points[:,None,:]-centres[None,:,:]
    distance=np.linalg.norm(r,axis=2)
    if np.any(distance==0.):
        raise ValueError("The sample intersects a filament")
    projection=np.einsum("ijk,ik->ij",np.cross(dl,r/distance[:,:,None]),directions)
    ones=np.ones(distance.size)
    field=_chunked("segment",4096,laws=FARADAY,I=ones,mu_0=mu_0*ones,r=distance.ravel(),
                   projected_dl=projection.ravel())["dB"]
    return field.reshape(distance.shape).sum(1)


def verdet(waves_m):
    # Scientific Reports 3 (2013) 1170, Table 2, fused silica. No UV
    # extrapolation. Red/IR are marked as effective silica-fibre estimates
    # from Applied Optics 35 (1996) 922, not a measurement on this window.
    nm=np.asarray(waves_m)*1.e9
    if np.any((nm<284.8)|(nm>1523.)|~np.isfinite(nm)):
        raise ValueError("Outside the silica references")
    table=np.deg2rad(np.interp(nm,[284.8,302.2,334.2,435.8,546.1,589.,632.],
                                   [1271.95,1099.53,859.462,472.837,288.477,274.55,212.213]))
    return np.where(nm<=632.,table,.142e-28*(c/waves_m)**2)


def calibration(m,record,order=4):
    """Integrate B.dl in glass for actual accepted flights, at unit current."""
    from drone_optical_cap import compare
    loop,=(p for p in m.parts if p.part_role=="inductive-loop")
    wire=np.array(loop.position)+loop.attributes["sweep_points_m"]
    paths=[]
    compare(record,"flat",paths=paths)
    ix,start,end=zip(*paths)
    v=np.array(end)-start
    length=np.linalg.norm(v,axis=1)
    d=v/length[:,None]
    x,w=np.polynomial.legendre.leggauss(order)
    field=sum(weight*.5*projected_field(wire,start+.5*(1.+at)*v,d) for at,weight in zip(x,w))
    waves=np.asarray(record["wave_m"])[list(ix)]
    rotation=_chunked("rotation",128,laws=FARADAY,V_Verdet=verdet(waves),
                      B=field,L=length)["theta_F"]
    angle=np.unwrap(np.arctan2(wire[:,2],wire[:,1]))
    return dict(turn_fraction=float((angle[-1]-angle[0])/(2*np.pi)),ray=np.asarray(ix),wavelength_m=waves,tesla_m_per_a=field*length,rad_per_a=rotation)


def state(cal,*,loop_a=0.,carried_c=0.,rpm=0.):
    """One quasistatic sample. Charge distributed uniformly on the moving arc."""
    if not np.isfinite([loop_a,carried_c,rpm]).all():
        raise ValueError("Expected finite current, charge and speed")
    # Uniformly spread charge traverses the swept arc (not the insulating gap).
    current=loop_a+carried_c*rpm/(60*cal["turn_fraction"])
    angles=cal["rad_per_a"]*current
    def rotate(t):
        s,c=np.sin(t),np.cos(t)
        return JonesOperator([[c,-s],[s,c]])
    return dict(current_a=current,rotation_rad=angles,operators=[rotate(t) for t in angles])

