"""Dark Studio removable witness samples. Distances in metres.

A balloon has a measured shape parameter and an assumed uniform equibiaxial
stretch. Incompressibility conserves material volume per reference area.
The tied stem is fixture geometry, not part of the heated membrane.
"""
import numpy as np
from connector_bin import _lathe,_box
from scatter_cluster import _seat,X,Y,Z
from material_physics import substance,profile

SAMPLES={
    "sensor":("Sensor card · five bands","card-stock"),
    "paper":("Paper","card-stock"),
    "balloon":("Balloon · stretched elastomer","elastomer"),
    "tinder":("Tinder · cotton swatch","bed-linen"),
    "pine":("Dry pine","pine-framing"),
    "white":("White enamel on steel","white-enamel"),
    "black":("Black paint on steel","black_matte_paint"),
    "steel":("Bare carbon steel","steel-plate"),
    "stainless":("Stainless steel","stainless-steel"),
    "aluminium":("Aluminium","aluminium"),
    "copper":("Copper","copper"),
    "brass":("Brass","brass"),
}
REST_RADIUS=.009
REST_WALL=.00020
SEGMENTS=96


def sensor_placement(target,half):
    """Land the studio sensor's own port on the witness plane, facing the bank."""
    from light_table_parts import kit,sensor_card
    from light_table_scene import Placement,port_landing
    # The square extends all the way down to the BA1. Use a signed
    # permutation to carry its -Z normal to -X and its tangent to -Z.
    height=kit("ba1")[2]+half
    card=sensor_card(sensor_height_m=height,sensor_half_m=(half,half))
    rotation=((0.,0.,1.),(0.,1.,0.),(-1.,0.,0.))
    face,=(part for part in card.parts if "sensor" in part.attributes)
    face.attributes.update(sample="sensor",sample_label=SAMPLES["sensor"][0])
    return Placement("witness",card,port_landing(card,"sensor-face",target,rotation),rotation)


def witness_node(head):
    node,=(n for n in head["nodes"] if n["part_role"]=="aim-card" or
           (n.get("placement")=="witness" and n.get("sample")=="sensor"))
    return node


def mount(m,name,half,stretch=2.5):
    if name=="sensor":
        raise ValueError("Mount the sensor by its sensor-face port")
    label,material=SAMPLES[name]
    base=substance(profile(material)["substance"])
    attrs=dict(sample=name,sample_label=label,thermal_density_kg_m3=base.density_kg_m3,
        thermal_specific_heat_j_kg_k=base.specific_heat_j_kg_k,
        thermal_conductivity_w_m_k=base.conductivity_w_m_k)
    if name!="balloon":
        return _seat(m,_box("aim.card",.0001*X,(.0001,half,half),np.eye(3),material,
                 role="aim-card",mass_kg=.0002*(2*half)**2*base.density_kg_m3,**attrs))
    if not np.isfinite(stretch) or not 1.5<=stretch<=3.:
        raise ValueError("Choose a balloon stretch between 1.5 and 3")
    r=REST_RADIUS*stretch
    wall=REST_WALL/stretch**2
    phi=np.linspace(-np.pi/2,np.pi/2,SEGMENTS//2+1)
    radius=r*np.cos(phi)
    radius[[0,-1]]=0.
    balloon=_seat(m,_lathe("aim.card",r*X,Y,list(zip(r*np.sin(phi),radius)),material,
         role="aim-card",segments=SEGMENTS,mass_kg=4*np.pi*r*r*wall*base.density_kg_m3,
         thermal_domain="shell",thermal_shell_thickness_m=wall,stretch=stretch,
         rest_wall_m=REST_WALL,balloon_radius_m=r,**attrs))
    _seat(m,_lathe("aim.tie",r*X-r*Y,-Y,[(0.,0.),(0.,.0012),(.0015,.002),
        (.0024,.0014),(.005,.0033),(.005,.0027),(.003,.0007),(.003,0.)],
        material,role="balloon-knot",segments=36,mass_kg=.00001),balloon)
    return balloon


def absorption(material,waves_m,measurements=None):
    """Fraction of incident energy that becomes heat. Missing bands stay missing."""
    from studio_materials import normal_reflectance
    waves=np.asarray(waves_m,float)*1.e9
    result=np.full(waves.shape,np.nan)
    metal={"aluminium":"aluminum","copper":"copper"}.get(material)
    if metal:
        from thick_lens_focus_lab import _CONDUCTOR_NK_CATALOG
        x,n,k=_CONDUCTOR_NK_CATALOG[metal].T
        ok=(waves>=x[0])&(waves<=x[-1])
        result[ok]=1.-normal_reflectance(np.interp(waves[ok],x,n),np.interp(waves[ok],x,k))
    for row in measurements or ():
        nm,r,t=(float(row[k]) for k in ("nm","R","T"))
        if not np.isfinite([nm,r,t]).all() or nm<=0 or min(r,t)<0 or r+t>1.:
            raise ValueError("Need positive wavelength and energy-conserving hemispherical R and T")
        result[np.isclose(waves,nm,atol=1.e-4,rtol=0.)]=1.-r-t
    return result


def failure(card,temperature_k,times_s,limit=None):
    """Only assess a reference tested at the same material, strain and wall."""
    result=dict(status="unknown",reason="No matching material failure calibration")
    if not limit or any(limit.get(key)!=card.get(key) for key in
                        ("material","stretch","rest_wall_m")) or not limit.get("source"):
        return result
    threshold=float(limit["temperature_k"])
    dwell=float(limit["dwell_s"])
    if not np.isfinite([threshold,dwell]).all() or threshold<=0 or dwell<=0:
        raise ValueError("Invalid material reference")
    # Require the same site to be above threshold for the full interval.
    hot=np.asarray(temperature_k)>=threshold
    duration=np.zeros(hot.shape[1:])
    for i,step in enumerate(np.diff(times_s)):
        duration=np.where(hot[i]&hot[i+1],duration+step,0.)
        if np.any(duration>=dwell):
            return dict(status="limit crossed",time_s=float(times_s[i+1]),source=limit["source"])
    return dict(status="below reference",source=limit["source"])


def balloon_trial(card,record,levels,*,absorbed_j,exposure_s,cool_s=.25,calibration=None):
    """Finite straight flights ending on a triangulated shell. Conserve each deposit."""
    from thermal_domains import build_thermal_assembly
    from scipy.spatial import cKDTree
    if card.get("sample")!="balloon" or exposure_s<=0 or cool_s<=0 or absorbed_j<0:
        raise ValueError("Expected balloon, nonnegative energy and positive times")
    calibration=calibration or {}
    body=build_thermal_assembly(dict(nodes=[card],edges=[]))
    state,=body.states.values()
    d=state.domain
    verts=d.vertices-np.asarray(card["reference_position"])
    take=record["hit"]
    x=record["card_x_m"][take]-record["target_x_m"]-card["balloon_radius_m"]
    xyz=np.column_stack((x,record["card_yz_m"][take]))
    channels=record["source"][take]
    weights=record["fraction"][take]*np.asarray(levels)[channels]
    bands=record["wave_m"][take]
    if not len(xyz) or not np.isfinite(weights).all() or weights.min()<0 or not weights.sum():
        raise ValueError("No illuminated balloon samples in this exposure")
    alpha=absorption(card["material"],bands,calibration.get("spectra"))
    spectral=np.isfinite(alpha[weights>0]).all()
    if spectral:
        weights*=np.nan_to_num(alpha)
    if weights.sum()<=0:
        raise ValueError("No absorbed light in the calibrated bands")
    # Locate the actual face, then deposit onto its three vertices. Pick
    # by line-of-sight intersection, independent of any temperature result.
    tri=verts[d.triangles]
    tree=cKDTree(tri.mean(axis=1))
    _,near=tree.query(xyz,k=12)
    a,b,c=np.moveaxis(tri[near],2,0)
    normal=np.cross(b-a,c-a)
    area2=(normal**2).sum(2)
    q=xyz[:,None,:]
    def fraction(u,v):
        return (np.cross(u-q,v-q)*normal).sum(2)/area2
    bary=np.stack([fraction(b,c),fraction(c,a),fraction(a,b)],axis=-1)
    inside=(bary.min(2)>=0.)
    dist=np.abs(((q-a)*normal).sum(2))/np.sqrt(area2)
    choice=np.argmin(np.where(inside,dist,np.inf),axis=1)
    row=np.arange(len(xyz))
    if not inside[row,choice].all():
        raise ValueError("Flight missed the triangular witness shell")
    face=d.triangles[near[row,choice]]
    source=np.zeros_like(state.temperature_k)
    np.add.at(source,face,bary[row,choice]*weights[:,None])
    source*=absorbed_j/(source.sum()*exposure_s)
    times=np.r_[np.linspace(0.,exposure_s,13),exposure_s+np.linspace(0.,cool_s,25)[1:]]
    temperatures=[state.temperature_k.copy()]
    for t,dt in zip(times[:-1],np.diff(times)):
        body.step(float(dt),source_w={d.identity:source} if t<exposure_s else {})
        temperatures.append(state.temperature_k.copy())
    rise=np.array(temperatures)-temperatures[0]
    return dict(vertices_m=verts,triangles=d.triangles,temperature_rise_k=rise,
                hit_m=xyz,wave_m=bands,weights=weights,seconds=times,
                peak_k=float(rise.max()),final_peak_k=float(rise[-1].max()),
                stored_j=float(rise[-1]@state.capacity_j_k),exposure_s=exposure_s,
                absorbed_j=absorbed_j,stretch=card["stretch"],radius_m=card["balloon_radius_m"],
                thickness_m=d.thickness_m,calibrated_bands=bool(spectral),
                failure=failure(card,temperatures,times,calibration.get("failure")),
                max_surface_error_m=float(dist[row,choice].max()))

