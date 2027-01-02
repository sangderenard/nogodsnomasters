"""Dark Studio measurements for the removable twin-objective receiver."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import json
import time
import numpy as np

from camera_designer import wave_t4_calibrations as w
from camera_software.complex_optical_operators import (
    ComplexOperatorStateBlock, ComplexOpticalOperator, ComplexSourceMode, TransverseBasis,
    dielectric_interface, install_source_mode_block, optical_phase, parse_wave_exit_states)
from drone_interferometer import Design, WHEEL_HEAD, fixture, split, X, Y, Z, UM, WAVE, NORMAL, PITCH, vm, z
from drone_optical_bench import disc, _mesh, solve_drive, illumination, kit


def rim_test(doc, wavelength, out):
    """Native T4 edge capture on the fitted launch stop. Keep tag and Jones records intact."""
    from camera_designer.studio_optical_elements import PlacedStudioAperture, compile_aperture_rim_graph
    from camera_software.optical_transport_graph import install_optical_graph
    from camera_software.physical_aperture import LivePhysicalAperture
    node = z.part(doc,"launch-stop")
    radius = node["aperture_m"]
    thickness = node["thickness_m"]
    centre = np.array(node["reference_position"])-doc["calibration_origin_m"]+X*thickness/2
    # Keep the calibration tracer's distant sentinel outside the footprint.
    calibration_offset = .003*Z
    centre += calibration_offset
    physical = LivePhysicalAperture.circular_hole("launch-stop",opening_radius_m=radius,
        assembly_radius_m=max(r for _,r in node["lathe_profile_m"]),thickness_m=thickness)
    placed = PlacedStudioAperture(node["placement"],node["identity"],physical,
        tuple(centre),tuple(X),tuple(centre),radius+15*UM)
    compiled = compile_aperture_rim_graph([placed],lane_count=1,patch_radius_m=8*UM,longitudinal_steps=8)
    tr = w.tracer([wavelength])
    bound = install_optical_graph(tr,compiled,exact_t2_registered=False)
    tr.ensure_pipeline(max_children=1,min_amplitude=1e-14,seed=42,capture_wave_exit_states=True,
        wave_grid_dx_m=.5*UM,caller_queue_bound=65536,wave_cohort_lanes=1)
    pitch = 1.5*UM
    line = np.arange(-radius-16*UM,radius+16*UM,pitch)+pitch/2
    uv = np.stack(np.meshgrid(line,line),-1).reshape(-1,2)
    uv = uv[np.linalg.norm(uv,axis=1)<radius+16*UM]
    origin = centre-40*UM*X+uv[:,0:1]*Y+uv[:,1:]*Z
    tags = np.arange(1,len(origin)+1,dtype=np.uint64)
    modes = ComplexOperatorStateBlock()
    modes.add_basis(TransverseBasis(Y,Z,X))
    modes.add_operator(ComplexOpticalOperator())
    modes.add_source_mode(ComplexSourceMode(jones=np.array([1.,0.]),power_weight=1.,
        coherence_id=1,basis_id=0,tube_area_m2=pitch**2))
    install_source_mode_block(tr,tags,modes,mode_indices=np.zeros(len(tags),np.uint32))
    tr.submit_rays(origin,np.tile(X,(len(tags),1)),np.ones((len(tags),1),np.complex128),
                   tags=tags,max_bounces=3,min_amplitude=1e-14)
    rows = []
    deadline = time.monotonic()+90.
    while True:
        busy = tr.in_flight_count()
        chunk = np.asarray(tr.drain_wave_exit_states(65536))
        got = len(chunk)+len(tr.drain_records_raw(65536))
        if len(chunk):
            rows.append(parse_wave_exit_states(chunk).copy())
        if not busy and not got:
            break
        if time.monotonic()>deadline:
            raise TimeoutError("T4 exit queue")
        if not got:
            time.sleep(.005)
    if not rows:
        raise RuntimeError("No aperture exits")
    records = np.concatenate(rows)
    np.savez_compressed(out/"rim.npz",records=records,launch=origin,tags=tags,wavelength_m=wavelength)
    zones = bound.contract()["wave_arenas"]
    for zone in zones:
        zone["center_m"] = (np.asarray(zone["center_m"])-calibration_offset).tolist()
        aperture = dict(zone["aperture_material"])
        aperture["painted_center_m"] = (np.asarray(aperture["painted_center_m"])-calibration_offset).tolist()
        zone["aperture_material"] = aperture
        zone["exit_records"] = int(np.count_nonzero(records["arena_id"]==zone["context_id"]))
    (out/"rim-zones.json").write_text(json.dumps(dict(role=node["part_role"],wavelength_m=wavelength,
        frame="instrument",probe_count=len(tags),
        calibration_offset_m=calibration_offset.tolist(),zones=zones),indent=2))
    return dict(arenas=len(bound.wave_arenas),rays=len(tags),exits=len(records),
                flags=np.unique(records["record_flags"]).tolist(),
                min_anchor=float(records["phase_anchor_quality"].min()))


def refract(direction, normal, ni, nt, *, reflect=False):
    """Vectorise the same Dark Table face and turn laws used for the glass march."""
    m = np.broadcast_to(normal,direction.shape)
    ci = -(direction*m).sum(1)
    if np.any(ci<=0):
        raise ValueError("Wrong plate side")
    face = vm.law("face",ci=ci,n1=ni,n2=nt)
    turn = vm.law("turn",ci=ci,n1=ni,n2=nt,ct=face["cosine"],dx=direction[:,0],
        dy=direction[:,1],dz=direction[:,2],mx=m[:,0],my=m[:,1],mz=m[:,2])
    return vm._unit(turn,"r" if reflect else "t")


def project(p,d,axis,value):
    run = (value-p@axis)/(d@axis)
    if (run<0).any():
        raise ValueError("Encountered an optical plane behind the beam")
    return p+d*run[:,None],run


def arm(doc,spec,wave,uv,watts,reference,*,seed=19,illumination_field=None,polarization=0):
    """Follow a direct reflected cohort to the common exit plane, retaining its OPL.

    The balls use the volume marcher's own sampling of Fresnel loss. The
    pickoff uses both ports of the selected chief-ray Jones component.
    """
    n,front,back,chord,offset = split(wave,spec)
    if polarization not in (0,1):
        raise ValueError('Select s or p in the plate incidence basis')
    k = polarization
    r,t = front.reflection.matrix[k,k],front.transmission.matrix[k,k]
    rr,tt = back.reflection.matrix[k,k],back.transmission.matrix[k,k]
    a = front.transmitted_direction
    axis,side = (X,Z) if reference else (Z,X)
    objective = z.part(doc,"reference-objective" if reference else "receiver-objective")
    base = np.asarray(objective["reference_position"])-doc["calibration_origin_m"]-spec.arm*axis
    pole = uv[:,0:1]*(X+Z)+uv[:,1:]*Y
    origin = pole-(spec.input_at+uv[:,0:1])*X
    # The propagated pupil already includes the trip from the foil to x=0.
    # Only the final axial offset to the tilted splitting surface is outstanding.
    phase_path = uv[:,0].copy()
    if illumination_field is None:
        phase_path += spec.input_at
    weight = np.full(len(uv),watts/len(uv))
    pupil_index = np.arange(len(uv))
    carrier = np.ones(len(uv),complex)
    if illumination_field is not None:
        # A scalar field on the splitter plane, sampled at equal pupil areas.
        # Paraxial chief directions through the two matching objectives.
        weight *= abs(illumination_field)**2
        carrier = np.divide(illumination_field,abs(illumination_field),
                            out=np.zeros_like(carrier),where=abs(illumination_field)>0)
    flights = []
    def flight(p,q,power,tag):
        flights.append((p.copy(),q.copy(),np.broadcast_to(power,(len(p),)).copy(),tag))
    def through(p,d,body,seed,weight):
        hit = vm.march(body,vm.glass("N-BK7"),p,d,wave,seed=seed,
            sink=lambda idx,s,e,wgt,inside:flight(s,e,weight[idx]*wgt,"objective"))
        ok = (hit["ending"]==vm.LEFT)&(hit["faces"]==2)&(hit["entries"]==1)
        return ok,hit["position_m"][ok],hit["direction"][ok],hit["path_m"][ok],hit["power"][ok]
    if reference:
        p = pole+chord*a
        flight(pole,p,weight*abs(t)**2,"plate")
        phase_path += n*chord
        # Secondary front-facing beam reflects from the rear, sees the
        # physical sample baffle, and stops there if its entire footprint misses.
        ghost = p+chord*back.reflected_direction
        flight(p,ghost,weight*abs(t*rr)**2,"secondary")
        blocked = z.part(doc,"sample-baffle")
        cutoff = np.asarray(blocked["reference_position"])-doc["calibration_origin_m"]
        if (np.linalg.norm((ghost-cutoff)[:,:2],axis=1)<blocked["aperture_m"]).any():
            raise ValueError("Plate ghost enters the sample objective")
        flight(ghost,ghost+(cutoff[2]-ghost[:,2:])*Z,weight*abs(t*rr*tt)**2,"secondary")
        pick = t*tt
    else:
        flight(origin,pole,weight,"injection")
        p = pole
        pick = r
    weight *= abs(pick)**2
    flat, = (q for q in doc["nodes"] if q.get("part_role")==("reference-flat" if reference else "sample-flat"))
    contact = (np.array(flat["reference_position"])-doc["calibration_origin_m"])@axis-spec.flat/2
    with closing(vm.Body(_mesh(doc,objective))) as body:
        keep,p,d,opl,trans = through(p,np.tile(axis,(len(p),1)),body,seed,weight)
        phase_path,weight = phase_path[keep]+opl,weight[keep]*trans
        carrier,pupil_index = carrier[keep],pupil_index[keep]
        q,run = project(p,d,axis,contact)
        ok = np.ones(len(p),bool)
        def radial(point):
            return np.hypot((point-base)@side,(point-base)@Y)
        for at in (spec.arm,spec.arm+spec.foil):
            ok &= radial(project(p,d,axis,at)[0])<=spec.stop
        flight(p[ok],q[ok],weight[ok],"focus")
        phase_path,weight = phase_path[ok]+run[ok],weight[ok]
        carrier,pupil_index = carrier[ok],pupil_index[ok]
        p,d = q[ok],refract(d[ok],-axis,1.,n,reflect=True)
        face_r = dielectric_interface(axis,-axis,1.,n).reflection.matrix[k,k]
        weight *= abs(face_r)**2
        ok = np.ones(len(p),bool)
        for at in (spec.arm,spec.arm+spec.foil):
            ok &= radial(project(p,d,axis,at)[0])<=spec.stop
        keep,p,d,opl,trans = through(p[ok],d[ok],body,seed+1,weight[ok])
        phase_path,weight = phase_path[ok][keep]+opl,weight[ok][keep]*trans
        carrier,pupil_index = carrier[ok][keep],pupil_index[ok][keep]
    q,run = project(p,d,NORMAL,spec.plate if reference else 0.)
    keep = radial(project(p,d,axis,spec.arm-.001-spec.foil)[0])<=95*UM
    flight(p[keep],q[keep],weight[keep],"return")
    phase_path,weight = phase_path[keep]+run[keep],weight[keep]
    carrier,pupil_index = carrier[keep],pupil_index[keep]
    p,d = q[keep],d[keep]
    if reference:
        # The direct reflection at the back is a second displaced ghost.
        secondary = refract(d,NORMAL,1.,n,reflect=True)
        gf,_ = project(p,secondary,Z,-spec.sensor_at+.00028)
        guard = z.part(doc,"field-stop")
        centre = np.asarray(guard["reference_position"])-doc["calibration_origin_m"]
        margin = np.linalg.norm((gf-centre)[:,:2],axis=1).min()-guard["aperture_m"]
        flight(p,gf,weight*abs(r)**2,"secondary")
        d = refract(d,NORMAL,1.,n)
        q,run = project(p,d,NORMAL,0.)
        flight(p,q,weight*abs(t)**2,"plate")
        p,d,phase_path = q,refract(d,NORMAL,n,1.,reflect=True),phase_path+n*run
        combine = t*rr
    else:
        margin = None
        d = refract(d,-NORMAL,1.,n)
        combine = t
    q,run = project(p,d,NORMAL,spec.plate)
    flight(p,q,weight*abs(combine)**2,"plate")
    d,phase_path = refract(d,-NORMAL,n,1.),phase_path+n*run
    weight *= abs(combine*tt)**2
    exit_plane = -.00085
    p,run = project(q,d,Z,exit_plane)
    target,_ = project(q,d,Z,-spec.sensor_at)
    flight(q,target,weight,"detector")
    phase_path += run
    factor = pick*face_r*combine*tt
    phasor = np.fromiter((optical_phase(w.C_LIGHT/wave,l) for l in phase_path),np.complex128)
    return dict(xy=p[:,:2],path_m=phase_path,watts=weight,phasor=phasor*carrier*(factor/abs(factor)),
                target=target,ghost_margin_m=margin,flights=flights,plane_m=exit_plane,pupil_index=pupil_index)


def field_at_chip(arm,doc,wavelength,spec,*,grid=512,dx=PITCH/4):
    """Re-grid the direct pupil's phase and ray power, then propagate in air with native T4."""
    from scipy.ndimage import gaussian_filter
    at = np.asarray(z.part(doc,"optical-detector")["reference_position"])-doc["calibration_origin_m"]
    if not len(arm["xy"]):
        raise ValueError("The objective passed no light")
    bins = np.floor((arm["xy"]-at[:2])/dx+grid/2).astype(int)
    if bins.min()<0 or bins.max()>=grid:
        raise ValueError("Increase the T4 window to include the exit pupil")
    idx = bins[:,1]*grid+bins[:,0]
    def smooth(values):
        return gaussian_filter(np.bincount(idx,weights=values,minlength=grid*grid).reshape(grid,grid),1.)
    weighted = arm["watts"]*arm["phasor"]
    p = smooth(arm["watts"])
    wave = smooth(weighted.real)+1j*smooth(weighted.imag)
    u = np.divide(wave,np.sqrt(p),out=np.zeros_like(wave),where=p>0)
    field_stop = z.part(doc,"field-stop")
    stop_z = (np.asarray(field_stop["reference_position"])-doc["calibration_origin_m"])[2]
    x,y = w.grid(grid,dx)
    mask = np.hypot(x+dx/2,y+dx/2)<=field_stop["aperture_m"]
    at_stop = w.propagate(u,dx,arm["plane_m"]-stop_z-field_stop["thickness_m"],[wavelength])[0]
    out = w.propagate(at_stop*mask,dx,field_stop["thickness_m"],[wavelength])[0]
    return w.propagate(out*mask,dx,stop_z+spec.sensor_at,[wavelength])[0]


def pixels(field,stride=4):
    n = field.shape[-1]//stride
    return field.reshape(*field.shape[:-2],n,stride,n,stride).sum(axis=(-3,-1))


def demodulate(frames,steps):
    """Return the sample times conjugate reference from intensity measurements alone."""
    steps = np.asarray(steps,dtype=float)
    M = np.stack([np.ones_like(steps),2*np.cos(steps),2*np.sin(steps)],axis=1)
    if len(frames)!=len(steps) or np.linalg.matrix_rank(M)!=3:
        raise ValueError("Need at least three independent phase samples")
    dc,i,q = np.tensordot(np.linalg.pinv(M),frames,axes=(1,0))
    return dc,i+1j*q


def read_sensor(frames,wave,exposure_s=None,*,chip=None):
    """Develop actual four-step irradiance samples through the mono sensor back."""
    from camera_software.sensor_back import (SensorBackProfile,SensorChipSpec,RawHandoffContext,
        _DevelopDigitalHook,_ReadoutDigitalHook)
    if chip is None:
        chip = SensorChipSpec(pixel_pitch_um=PITCH*1e6,cfa_layout="MONO",apply_cfa_weights=False)
    photons = frames*wave/(6.62607015e-34*w.C_LIGHT)
    exposure = (.65*chip.full_well_e/(photons.max()*chip.qe_peak)
                if exposure_s is None else float(exposure_s))
    if not np.isfinite(exposure) or exposure<=0:
        raise ValueError("Positive exposure required")
    sensor = SensorBackProfile(sensor_chip=chip,exposure_time_s=exposure)
    ctx = RawHandoffContext(photons,sensor)
    _DevelopDigitalHook(sensor)(ctx)
    _ReadoutDigitalHook(sensor)(ctx)
    adu = np.rint(ctx.adu)
    saturated = np.any((ctx.electrons>=chip.full_well_e)|(adu>=chip.white_level_adu),axis=0)
    return chip,exposure,adu,saturated


def fringe_pixels(adu,black_level,steps,saturated):
    """Only measured counts and the known phase steps enter the fringe selection."""
    dc,estimated = demodulate(adu-black_level,steps)
    valid = (dc>=.05*dc.max()) & ~saturated
    visibility = np.divide(2*abs(estimated),dc,out=np.zeros_like(dc),where=dc>0)
    valid &= visibility>.25
    if not valid.any():
        raise ValueError("No usable fringes")
    return dict(estimate=estimated,valid=valid,visibility=visibility)


def phase_steps(doc,wave):
    from optical_bench_parts import pose_bench_joint
    flat = z.part(doc,"reference-flat")
    drive_spec = flat["piezo_drive"]
    quantum = drive_spec["travel_m"]/(2**drive_spec["dac_bits"]-1)
    codes = np.rint(np.arange(4)*wave/(8*quantum)).astype(int)
    samples = []
    datum = flat["reference_position"][0]
    for code in codes:
        pose_bench_joint(doc,flat["identity"],code*quantum)
        samples.append(z.part(doc,"reference-flat")["reference_position"][0]-datum)
    return codes,samples,4*np.pi*np.asarray(samples)/wave


def fringe_stack(a,b,steps):
    # Piston approximation during sub-micron translations. One exposure
    # per pose, with intensity integrated over the silicon before readout.
    return np.stack([pixels(abs(a+b*np.exp(1j*phi))**2) for phi in steps])


def capture(out,spec=Design(),*,count=32768,profile="laser_532nm_green",source_index=None,
            reducer=False,exposure_s=None,setting=1.,trim_m=0.,reducer_design=None):
    from machine_object_export import json_graph
    from plate_splitter import Plate
    out.mkdir(exist_ok=True,parents=True)
    spacing = None
    if reducer:
        from drone_reducer import Reducer,pupil
        from drone_laser_wheel import module
        from camera_designer.studio_named_emitters import named_emitter
        e = module(source_index)[1] if source_index is not None else dict(profile=profile)
        centre = (e["inline_profile"]["spectral"] if "inline_profile" in e else
                  named_emitter(e["profile"])[0]["definition"]["spectral"])["center_um"]
        reducer_design = reducer_design or Reducer()
        spacing = reducer_design.spacing(centre*1e-6)+trim_m
    elif trim_m or reducer_design:
        raise ValueError("Lens trim needs the beam reducer")
    doc = fixture(spec,profile=profile,source_index=source_index,reducer_spacing_m=spacing,reducer_design=reducer_design)
    if source_index is None:
        drive = solve_drive(doc,{0:setting})
        _,waves,gains = illumination(doc)
        wave, = waves
        gain, = gains
        source, = (n["emitter"] for n in doc["nodes"] if "emitter" in n)
    else:
        import drone_laser_wheel
        drive,wave,gain,source = drone_laser_wheel.drive(doc,setting)
    np.testing.assert_allclose(source["direction"],X,atol=1e-12)
    np.testing.assert_allclose((np.asarray(source["face_center_m"])-doc["calibration_origin_m"])[1:],0.,atol=1e-12)
    watts = kit("cps_power_w")*gain*(spec.stop*2/source["beam_diameter_m"])**2
    (out/"bench.json").write_text(json.dumps(json_graph(doc)))
    print("Powered",wave,kit("cps_power_w")*gain,flush=True)
    uv = disc(count,spec.stop)
    illumination_field = None
    if reducer:
        from scipy.interpolate import RegularGridInterpolator
        info,fields = pupil(wave,spec,reducer_design,spacing=spacing)
        # Integrate over the common clear entrance that both rear stops see.
        radius = min(z.part(doc,k+"-baffle")["aperture_m"] for k in ("sample","reference"))
        uv = disc(count,radius)
        uv_grid = (fields["axis_m"],)*2
        field = RegularGridInterpolator(uv_grid,fields["splitter"])(uv)
        illumination_field = field*np.sqrt(np.pi*radius**2)
        watts = kit("cps_power_w")*gain
        info["sampled_plate_fraction"] = float(np.mean(abs(illumination_field)**2))
        (out/"reducer.json").write_text(json.dumps(info,indent=2))
        np.savez_compressed(out/"reducer.npz",**fields)
    legs = [arm(doc,spec,wave,uv,watts,r,illumination_field=illumination_field) for r in (False,True)]
    print("return",[(len(a["xy"]),a["watts"].sum(),a["ghost_margin_m"]) for a in legs],flush=True)
    signals = [field_at_chip(a,doc,wave,spec) for a in legs]
    a,b = signals
    codes,samples,steps = phase_steps(doc,wave)
    frames = fringe_stack(a,b,steps)
    dc,measured = demodulate(frames,steps)
    truth = pixels(a*np.conj(b))
    chip,exposure,adu,saturated = read_sensor(frames,wave,exposure_s)
    fringe = fringe_pixels(adu,chip.black_level_adu,steps,saturated)
    estimated,valid,visibility = fringe["estimate"],fringe["valid"],fringe["visibility"]
    ref_only = np.repeat(pixels(np.abs(b)**2)[None],4,axis=0)
    _,blind = demodulate(ref_only,steps)
    error = np.angle(estimated*np.conj(truth))
    flights = sum([leg.pop("flights") for leg in legs],[])
    start,end,power,kind = zip(*flights)
    np.savez_compressed(out/"rays.npz",start_m=np.vstack(start),end_m=np.vstack(end),
        power=np.concatenate(power),kind=np.repeat(kind,list(map(len,power))),wave_m=wave)
    np.savez_compressed(out/"reading.npz",sample=a,reference=b,steps=steps,frames=frames,adu=adu,
         phase_origin_x_m=info["source_plane_x_m"] if reducer else -spec.input_at,
         arm_path_origin_x_m=0. if reducer else -spec.input_at,
         visibility=visibility,valid=valid,measured=measured,estimate=estimated,truth=truth,
         phase_error=error,**{f"{name}_{key}":arm[key] for name,arm in zip(("sample","ref"),legs)
                            for key in ("path_m","watts","xy","phasor")})
    result = dict(source=source["profile"],channel=source_index,
        setting=setting,gain=gain,source_w=kit("cps_power_w")*gain,plate_um=spec.plate/UM,
        spacing_m=spacing,step_m=spec.sample_step,black_adu=chip.black_level_adu,
        plate=Plate(spec.plate).measure(wave),pupil_w=watts if not reducer else watts*info["admitted"],nominal_pitch_um=PITCH*1e6,
        supply_w=drive["supply_w"],count=count,paths=[len(a["xy"]) for a in legs],
        power_w=[float(np.sum(abs(f)**2)) for f in signals],ghost_margin_um=legs[1]["ghost_margin_m"]*1e6,
        codes=codes.tolist(),steps_nm=(np.asarray(samples)*1e9).tolist(),exposure_us=exposure*1e6,
        median_visibility=np.median(visibility[valid]),usable=int(valid.sum()),clipped=int(saturated.sum()),
        ideal_max_phase_error_rad=abs(np.angle(measured[valid]*np.conj(truth[valid]))).max(),
        noisy_rms_rad=np.sqrt(np.mean(error[valid]**2)),reference_only_w=abs(blind).max(),
        integrated_phase_rad=float(np.angle(estimated[valid].sum())))
    (out/"reading.json").write_text(json.dumps(result,indent=2))
    print(result,flush=True)
    return result


def sweep(out,*,count=16384,design=WHEEL_HEAD,setting=1.,exposure_s=None):
    """Five successive powered detents. All share the same physical splitter and sensor."""
    out = Path(out)
    results = []
    for k in (1,3,4,2,0):
        target = out/str(k)
        result = capture(target,design,count=count,source_index=k,reducer=True,
                         setting=setting,exposure_s=exposure_s)
        if result["ghost_margin_um"]<=0:
            raise ValueError("Back-surface reflection enters the field stop")
        results.append(result)
        (out/"readings.json").write_text(json.dumps(results,indent=2))
    return results


def displacement(first,second,wavelength_m):
    """Phase difference at the same silicon sites, weighted by measured fringe strength."""
    use = first["valid"] & second["valid"]
    a,b = first["estimate"][use],second["estimate"][use]
    if not len(a) or not np.any(a*b):
        raise ValueError("No common illuminated pixels")
    return float(np.angle(np.vdot(a,b))*wavelength_m/(4*np.pi)),int(use.sum())


def fixed_test(out,*,count=16384,exposure_s=10e-6,setting=.02):
    """Double the measurement with a translated test coupon. One shutter across all lines."""
    full = json.loads((out/"readings.json").read_text())
    if sorted(r["channel"] for r in full)!=list(range(5)):
        raise ValueError("Run the full-drive sweep first")
    test = out/"fixed"
    for key,step in (("zero",0.),("shift",WHEEL_HEAD.sample_step)):
        sweep(test/key,count=count,design=replace(WHEEL_HEAD,sample_step=step),
              exposure_s=exposure_s,setting=setting)
    report = []
    for row in full:
        k = str(row["channel"])
        lam = row["plate"]["wavelength_nm"]*1e-9
        with (np.load(out/k/"reading.npz") as original,
              np.load(test/"zero"/k/"reading.npz") as zero,
              np.load(test/"shift"/k/"reading.npz") as moved):
            _,_,_,clipped = read_sensor(original["frames"],lam,exposure_s)
            delta,common = displacement(zero,moved,lam)
        a,b = [json.loads((test/sub/k/"reading.json").read_text()) for sub in ("zero","shift")]
        report.append(dict(channel=int(k),nm=lam*1e9,exposure_us=exposure_s*1e6,
            full_drive_clipped=int(clipped.sum()),setting=setting,
            source_uW=b["source_w"]*1e6,clipped=[a["clipped"],b["clipped"]],
            shared_pixels=common,displacement_nm=delta*1e9,travel_nm=(b["step_m"]-a["step_m"])*1e9))
    report.sort(key=lambda x:x["nm"])
    (test/"comparison.json").write_text(json.dumps(report,indent=2))
    return report


def repeatability(out,repeats=32):
    """Repeat only electronics noise. The same two recorded optical fields stay fixed."""
    fixed = out/"fixed"
    results = []
    for row in json.loads((fixed/"comparison.json").read_text()):
        lam = row["nm"]*1.e-9
        shutter = row["exposure_us"]*1.e-6
        captures = []
        for key in ("zero","shift"):
            with np.load(fixed/key/str(row["channel"])/"reading.npz") as archive:
                captures.append((archive["frames"],archive["steps"]))
        motion = []
        clipped = 0
        for _ in range(repeats):
            samples = []
            for frames,steps in captures:
                chip,_,adu,mask = read_sensor(frames,lam,shutter)
                clipped += int(mask.sum())
                samples.append(fringe_pixels(adu,chip.black_level_adu,steps,mask))
            delta,_ = displacement(*samples,lam)
            motion.append(delta*1e9)
        results.append(dict(nm=row["nm"],mean_nm=np.mean(motion),std_nm=np.std(motion,ddof=1),
                            clipped=clipped,measurements_nm=motion))
    (fixed/"readout-noise.json").write_text(json.dumps(results,indent=2))
    return results


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--wheel",action="store_true",help="Measure each of the five powered detents")
    mode.add_argument("--fixed",action="store_true",help="Repeat a wheel sweep at fixed exposure and reduced drive")
    mode.add_argument("--readout-noise",action="store_true",help="Repeat sensor readout on the fixed pair")
    parser.add_argument("--count",type=int)
    args = parser.parse_args()
    if args.readout_noise:
        repeatability(args.out)
    elif args.fixed:
        print(fixed_test(args.out,count=args.count or 16384))
    elif args.wheel:
        sweep(args.out,count=args.count or 16384)
    else:
        capture(args.out,count=args.count or 32768)
