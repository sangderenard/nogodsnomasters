"""Calorimeter for the diagram witness. Exposure energy is an explicit input.

T5 saves relative source weights. Do not interpret diagram gain or the number
of casts as watts. Use the measured spatial distribution for a specified
absorbed dose, with the target's own material and insulated boundaries.
"""
import numpy as np


def thermal_card(card,shape=(3,21,21)):
    from material_physics import profile,substance
    from thermal_domains import build_thermal_assembly
    material = substance(profile(card["material"])["substance"])
    node = dict(card,thermal_domain="volume",thermal_grid_shape=shape,
                thermal_density_kg_m3=material.density_kg_m3,
                thermal_specific_heat_j_kg_k=material.specific_heat_j_kg_k,
                thermal_conductivity_w_m_k=material.conductivity_w_m_k)
    return build_thermal_assembly(dict(nodes=[node],edges=[]))


def expose(assembly,yz,power,*,absorbed_j,exposure_s,cool_s=0.):
    """Apply the measured hits to the front face, splitting each between grid nodes."""
    state, = assembly.states.values()
    d = state.domain
    half = np.array(d.half_extent_m[1:])
    n = np.array(d.shape[1:])-1
    yz = np.asarray(yz,float)
    power = np.asarray(power,float)
    if (not np.isfinite([absorbed_j,exposure_s,cool_s]).all() or
            min(absorbed_j,cool_s)<0 or exposure_s<=0 or yz.shape!=(power.size,2)
            or power.ndim!=1 or not np.isfinite(yz).all() or not np.isfinite(power).all()
            or np.any(abs(yz)>half) or np.any(power<0) or power.sum()<=0):
        raise ValueError("Need illuminated in-bounds hits, nonnegative energy and positive duration")
    pos = (.5+.5*yz/half)*n
    cell = np.minimum(pos.astype(int),n-1)
    f = pos-cell
    watts = np.zeros(d.shape)
    for corner in ((0,0),(1,0),(0,1),(1,1)):
        weight = np.prod(np.where(corner,f,1-f),axis=1)
        np.add.at(watts[0],tuple((cell+corner).T),power*weight)
    watts *= absorbed_j/(exposure_s*watts.sum())
    before = state.temperature_k.copy()
    assembly.step(exposure_s,source_w={d.identity:watts})
    peak = state.temperature_k-before
    if cool_s:
        assembly.step(cool_s)
    rise = state.temperature_k-before
    return dict(shape=list(d.shape),size_mm=(2000*np.array(d.half_extent_m)).tolist(),
        material=d.material,absorbed_j=absorbed_j,exposure_s=exposure_s,cool_s=cool_s,
        peak_k=float(peak.max()),final_peak_k=float(rise.max()),rise_k=rise,
        stored_j=float(np.sum(rise*state.capacity_j_k)),watts=watts)
