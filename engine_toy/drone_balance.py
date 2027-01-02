"""Balance one rotating nose about the fixed focus barrel, in two axial planes."""
import numpy as np
from scipy.optimize import brentq
from material_physics import profile,substance
from drone_optical_pod import MM,BRASS,housing_plate
from scatter_cluster import X,Y,Z
from functools import lru_cache


@lru_cache(maxsize=32)
def density(material):
    return substance(profile(material)["substance"]).density_kg_m3


def area_centre(loop):
    a=np.array(loop)
    b=np.roll(a,-1,axis=0)
    cross=np.cross(a,b)
    normal=cross.sum(0)
    size=np.linalg.norm(normal)
    if not size:
        raise ValueError("Degenerate face on rotating housing")
    return size/2,(cross@normal)@(a+b)/(3*size**2)


def properties(p):
    """Return machined mass and centre, independent of the mesh datum."""
    attr=p.attributes
    q=np.array(p.position,dtype=float)
    if "lathe_profile_m" in attr:
        x,r=np.array(attr["lathe_profile_m"]).T
        dx=np.roll(x,-1)-x
        s=np.roll(r,-1)
        vol=dx*np.pi/3*(r*r+r*s+s*s)
        moment=x*vol+np.pi*dx**2/12*(r*r+2*r*s+3*s*s)
        q+=np.asarray(attr["lathe_axis"])*moment.sum()/vol.sum()
        volume=abs(vol.sum())
    elif "panel_corners_m" in attr:
        area,centre=area_centre(attr["panel_corners_m"])
        moment=area*centre
        for h in attr.get("panel_holes_m",()):
            a,v=area_centre(h)
            area-=a
            moment-=a*v
        q+=moment/area
        volume=area*attr["panel_thickness_m"]
    elif "sweep_points_m" in attr:
        pts=np.array(attr["sweep_points_m"])
        lengths=np.linalg.norm(np.diff(pts,axis=0),axis=1)
        q+=np.average((pts[:-1]+pts[1:])/2,axis=0,weights=lengths)
        volume=np.pi*attr["sweep_radius_m"]**2*lengths.sum()
    else:
        volume=8*np.prod(p.half_extent_m)
    mass=volume*density(p.material)
    if not np.isfinite(q).all() or not np.isfinite(mass) or mass<=0:
        raise ValueError("No usable body on "+p.identity)
    return mass,q


def weigh(m):
    """Integrate the actual holes in the off-centre face and filter carriers."""
    from machine_package import mass_properties
    bodies=[]
    for p in m.parts:
        mass,q=properties(p)
        p.mass_kg=float(mass)
        p.attributes["centroid_offset_m"]=(q-np.asarray(p.position)).tolist()
        if p.attributes.get("stationary",False):
            continue
        bodies.append(dict(reference_position=q,mass_kg=mass))
    props=mass_properties(bodies)
    # Inertia products encode sum m*x*y and m*x*z about the shaft datum.
    cg=np.asarray(props.center_of_gravity)
    first=props.total_mass_kg*cg[1:]
    couple=sum(n["mass_kg"]*n["reference_position"][0]*n["reference_position"][1:] for n in bodies)
    return dict(mass_g=float(props.total_mass_kg*1e3),centroid_mm=(cg*1e3).tolist(),
                radial_g_mm=(first*1.e6).tolist(),couple_g_mm2=(couple*1.e9).tolist())


# The two planes lie inside separate lands of the drum, outside the wiring.
# Dimensions are x, thickness, bore and outside radius in millimetres.
PLANES=((22.,3.,17.6,21.25),(34.,3.,17.6,21.25))


def cuts(measure):
    targets=np.linalg.solve(np.array([[1.,1.],[v[0] for v in PLANES]]),
                          -np.array([measure["radial_g_mm"],measure["couple_g_mm2"]]))
    parts=[]
    for target,(x,t,ri,ro) in zip(targets,PLANES,strict=True):
        needed=np.linalg.norm(target)
        if needed==0:continue
        axis=np.r_[0.,target/needed]
        v=np.cross(X,axis)
        def outline(angle):
            a=np.linspace(-angle,angle,65)[:,None]
            vec=np.cos(a)*axis+np.sin(a)*v
            return np.vstack((ro*vec,ri*vec[::-1]))
        def error(angle):
            area,cg=area_centre(outline(angle))
            return area*t*density(BRASS)*1.e-6*np.dot(cg,axis)-needed
        if error(np.pi/2)<0:
            raise ValueError(f"Correction exceeds the {x} mm trim land: {needed:g} g mm")
        a=brentq(error,1e-10,np.pi/2)
        parts.append((x,t,outline(a)))
    return parts


def fit(m,shell,cut):
    for i,(x,thick,loop) in enumerate(cut):
        weight=housing_plate(m,f"balance.arc{i}",x*X,loop,[],thick,BRASS,"balance-sector",shell)
        weight.attributes.update(seat="internal drum land",service="replace as a matched pair")
    return weigh(m)

