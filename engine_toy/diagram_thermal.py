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


def delivery_assembly(doc,*,initial_temperature_k=293.15):
    """Insulated axial charts for the actual delivery fibers and paired glass.

    The jacket, ferrules, case and cold plate are not thermal sinks in this
    model. The glass charts preserve turned volume but average across a section.
    Neither coating hotspots nor local peak stress are resolved.
    """
    from thermal_domains import build_thermal_assembly
    from material_physics import profile,substance
    from light_table_delivery import _channel
    parts = []

    def chart(node,points,area):
        glass = substance(profile("FUSED-SILICA")["substance"])
        parts.append(dict(identity=node["identity"],material="FUSED-SILICA",
            thermal_domain="path",thermal_group=node["part_role"],
            thermal_density_kg_m3=glass.density_kg_m3,
            thermal_specific_heat_j_kg_k=glass.specific_heat_j_kg_k,
            thermal_conductivity_w_m_k=glass.conductivity_w_m_k,
            thermal_path_points_m=points,thermal_cross_section_area_m2=area,
            thermal_path_control_volumes=True))

    for link in doc["delivery"]["links"]:
        channel = _channel(doc,link["channel"])
        guide = channel["delivery-guide",None]
        line = np.asarray(guide["reference_position"])+guide["sweep_points_m"]
        tips = []
        for end in ("launch","collimator"):
            tip = channel["delivery-socket",end]["ports"][0]
            tips.append(tip["position"])
            lens = channel["delivery-lens",end]
            optic = lens["optic"]
            a,b = np.asarray(optic["vertex_m"]),np.asarray(optic["flat_m"])
            chart(lens,np.linspace(a,b,9),lens["volume_m3"]/np.linalg.norm(a-b))
        path = np.vstack([tips[0],line,tips[1]])
        if not np.isclose(np.linalg.norm(np.diff(path,axis=0),axis=1).sum(),
                          guide["length_m"],atol=1e-10,rtol=0.):
            raise ValueError("Refit moved fiber ends before simulating heat")
        chart(guide,path,np.pi*guide["cable_spec"]["cladding_radius_m"]**2)
    return build_thermal_assembly(dict(nodes=parts,edges=[]),initial_temperature_k=initial_temperature_k)


def delivery_sources(doc,assembly,drive):
    """Beer-Lambert absorption in each control volume. Scatter leaves the guide."""
    from light_table_delivery import _channel
    sources = {}
    for link,row in zip(doc["delivery"]["links"],drive["channels"],strict=True):
        if link["channel"]!=row["channel"]:
            raise ValueError("Drive and fiber order disagree")
        nodes = _channel(doc,row["channel"])
        identity = nodes["delivery-guide",None]["identity"]
        domain = assembly.states[identity].domain
        loss = (link["absorption_db_m"]+link["scatter_db_m"])*np.log(10.)/10.
        ds = domain.nodal_lengths_m
        fractions = np.exp(-loss*(np.cumsum(ds)-ds))*(-np.expm1(-loss*ds))
        sources[identity] = (row["fiber_heat_w"]*fractions/fractions.sum()
                             if np.any(fractions) else np.zeros_like(ds))
        for end,label in (("launch","launch_lens_heat_w"),("collimator","collimator_heat_w")):
            sources[nodes["delivery-lens",end]["identity"]] = row[label]
    return sources


class DeliveryCalorimeter:
    """Re-use a fixed, fitted source and its measured glass transfer.

    Each exposure starts at the same temperature. A longer lived experiment
    can register delivery_assembly with ThermalSystem and update delivery_sources
    directly on each scheduled exposure.
    """
    def __init__(self, pickup=None):
        from drone_five_focus import bench
        from drone_delivery_card import fabricate
        self.doc,_ = bench(fiber=True,driver=fabricate() if pickup is None else pickup)

    def expose(self,levels,seconds,losses,*,limit_w=20.):
        from light_table_delivery import calibrate,drive,LIMIT_W
        from thermal_domains import ThermalSystem
        levels = np.asarray(levels,float)
        if levels.shape!=(5,) or not np.isfinite(levels).all() or np.any((levels<0)|(levels>1)):
            raise ValueError("Five programmer settings in R G B NIR UV order required")
        if not np.isfinite(seconds) or not 0<seconds<=1:
            raise ValueError("Exposure needs a positive interval up to one second")
        if not np.isfinite(limit_w) or not 0<=limit_w<=LIMIT_W:
            raise ValueError("Invalid source ceiling")
        coeff = np.asarray(losses,float)
        if coeff.shape!=(5,3) or not np.isfinite(coeff).all() or (coeff<0).any():
            raise ValueError("Each wavelength needs fiber absorption, scatter and glass absorption")
        delivery = self.doc["delivery"]
        delivery.update(limit_w=limit_w,loss_basis="User-specified bulk sensitivity case")
        for link,(absorb,scatter,glass) in zip(delivery["links"],coeff,strict=True):
            link.update(absorption_db_m=float(absorb),scatter_db_m=float(scatter),
                        glass_absorption_per_m=float(glass))
        if any(link.get("calibrated_absorption_per_m")!=link["glass_absorption_per_m"]
               for link in delivery["links"]):
            calibrate(self.doc)
        reading = drive(self.doc,dict(enumerate(levels)))
        assembly = delivery_assembly(self.doc)
        source = delivery_sources(self.doc,assembly,reading)
        before = assembly.energy_j
        system = ThermalSystem(assembly,source_w=source)
        system.step(seconds)
        result = []
        for name,state in assembly.states.items():
            result.append(dict(part=name,absorbed_w=float(np.sum(source[name])),
                peak_rise_k=float(state.temperature_k.max()-293.15),
                profile_k=state.temperature_k.tolist()))
        return dict(schema="delivery-thermal-v1",duration_s=seconds,limit_w=limit_w,
            wavelengths_nm=[v["wavelength_m"]*1e9 for v in delivery["links"]],
            calibration=coeff.tolist(),reading=reading,domains=result,
            stored_j=assembly.energy_j-before,conservation_error_j=system.last_conservation_error_j,
            absorbed_j=float(sum(np.sum(x) for x in source.values())*seconds))
