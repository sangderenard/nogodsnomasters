"""Dark table polarimetry. Keep the complex reference, never infer phase from watts."""
from dataclasses import replace
import json
import numpy as np
import pcb
from camera_software.complex_optical_operators import (
    JonesOperator, ComplexSourceMode, ComplexOperatorStateBlock, optical_phase)
from drone_phase_bench import (fixture,arm,field_at_chip,phase_steps,read_sensor,pixels,
    disc,WHEEL_HEAD,kit,w,demodulate)
from drone_reader_card import machine, ARM, ANALYSE, DOCK, PAIR


def polarizer(angle_deg=None, *, transmission=1.,leakage=0.,retardance=0.):
    """Power transmissions, phase lag in radians, angle from s in the local ray basis."""
    if angle_deg is None:
        return JonesOperator.identity()
    if (not np.isfinite([angle_deg,transmission,leakage,retardance]).all() or
            not 0<=leakage<=transmission<=1):
        raise ValueError("Unphysical analyzer")
    a = np.deg2rad(angle_deg)
    c,s = np.cos(a),np.sin(a)
    axes = JonesOperator(np.array([[c,-s],[s,c]]))
    film = JonesOperator.diagonal(np.sqrt(transmission),np.sqrt(leakage)*np.exp(1j*retardance))
    return axes.compose(film).compose(axes.adjoint())


def analyzer(slot):
    """Looking into the arriving beam, e^-iwt and (horizontal,vertical) basis.

    CW rotates from horizontal toward negative vertical at a fixed plane.
    Clear removes the optic. Circular selection is an ideal quarter-wave
    retarder followed by a linear analyzer, with no hidden intensity gain.
    """
    if slot=="clear":
        return JonesOperator.identity()
    if slot in ("H","V"):
        return polarizer(0. if slot=="H" else 90.)
    if slot not in ("CW","CCW"):
        raise ValueError("Unknown analyzer detent")
    quarter = JonesOperator.diagonal(1.,1j if slot=="CW" else -1j)
    return polarizer(45.).compose(quarter)


def launch(doc,setting,origin_rad,*,azimuth_deg=45.):
    """Drive the wired five-laser table. One common optical origin per active laser."""
    from scatter_mirror import solve_drive,illumination
    from drone_phase_bench import split
    ch = doc["source_index"]
    drive = solve_drive(doc,{k:setting if k==ch else 0. for k in range(5)})
    _,waves,gains = illumination(doc)
    if any(g for i,g in enumerate(gains) if i!=ch):
        raise ValueError("An unselected laser is emitting")
    source, = (n["emitter"] for n in doc["nodes"] if n.get("emitter",{}).get("coherence_id")==ch+1)
    wave = waves[ch]
    state = ComplexOperatorStateBlock()
    basis = state.add_basis(split(wave,WHEEL_HEAD)[1].incident_basis)
    a = np.deg2rad(azimuth_deg)
    mode = ComplexSourceMode(np.exp(1j*origin_rad)*np.array([np.cos(a),np.sin(a)]),
                kit("cps_power_w")*gains[ch],source["coherence_id"],basis)
    state.add_source_mode(mode)
    return drive,wave,mode,source,state


def bench_fields(doc,spec,setting,count,origin_rad):
    drive,wave,mode,source,state = launch(doc,setting,origin_rad)
    uv = disc(count,spec.stop)
    watts = mode.power_weight*(2*spec.stop/source["beam_diameter_m"])**2
    if not watts:
        raise ValueError("Laser is below threshold")
    fields = []
    for k in range(2):
        pair = []
        for ref in (False,True):
            rays = arm(doc,spec,wave,uv,watts,ref,polarization=k,
                       illumination_field=np.full(len(uv),mode.jones[k]))
            pair.append(field_at_chip(rays,doc,wave,spec))
        fields.append(pair)
    return drive,wave,mode,np.moveaxis(np.array(fields),0,-1)


def expose(sample,reference,steps,analyzer):
    """Thin analyzer at detector, after interference. Sum orthogonal *powers*."""
    a,b = analyzer.apply(sample),analyzer.apply(reference)
    return np.stack([pixels(np.sum(abs(a+b*np.exp(1j*q))**2,axis=-1)) for q in steps])


def measure(datum,shot,steps,black,white,chip,gate):
    """A matched pixel is selected only on datum modulation, before seeing the sample."""
    _,amp = demodulate(datum.swapaxes(0,1)-black,steps)
    strength = abs(amp).min(axis=0)
    strength[(datum>=white).any(axis=(0,1))] = 0.
    y,x = np.unravel_index(strength.argmax(),strength.shape)
    raw = np.r_[steps,black,white,datum[:,:,y,x].ravel(),shot[:,:,y,x].ravel()]
    result = pcb.run_python_chip(chip,dict(enable=gate,fringes=raw))["profile"]
    return np.array(result),[int(x),int(y)],raw


def experiment(folder,channel=1,count=8192):
    """Power sweep and a calibrated surface-return injection on the real T4 fields.

    Jones coupons are applied at the return pupil. They prescribe a complex
    reflection relative to the witness. No range from T1 enters either arm.
    """
    from drone_phase_bench import split
    from camera_software.complex_optical_operators import dielectric_interface
    from scatter_cluster import X,Y
    from drone_reader_card import selection
    spec = replace(WHEEL_HEAD,sample_step=0.)
    doc = fixture(spec,source_index=channel)
    chips = machine().chips()
    sweeps = []
    for step in [0.,.02,.25,.5,1.]:
        drive,wave,mode,source,state = launch(doc,step,0.)
        sweeps.append(dict(setting=step,supply_w=drive["supply_w"],
            current_a=drive["amps"][channel],optical_w=mode.power_weight))
    # Use the emitter's measured launch plane in the no-reducer fixture.
    spec = replace(spec,input_at=float(np.subtract(doc["calibration_origin_m"],source["face_center_m"])[0]))
    drive,wave,mode,fields = bench_fields(doc,spec,.25,count,.37)
    codes,moves,steps = phase_steps(doc,wave)
    a,b = fields
    analyzers = [analyzer(key) for key in ("H","V")]
    def capture(q):
        return np.stack([expose(q,b,steps,p) for p in analyzers])
    reference = capture(a)
    # Each detent gets its own exposure, held fixed for datum and sample.
    sensors = [read_sensor(q,wave) for q in reference]
    datum = np.stack([v[2] for v in sensors])
    chip = sensors[0][0]
    n = split(wave,spec)[0]
    def surface(deg):
        rad = np.deg2rad(deg)
        return dielectric_interface(np.cos(rad)*X+np.sin(rad)*Y,-X,1.,n).reflection.matrix.diagonal()
    cases = [("datum",np.ones(2)),("42 nm",np.ones(2)*optical_phase(w.C_LIGHT/wave,84e-9)),
             ("quarter wave",np.array([1.,1j])),("blocked",np.zeros(2))]
    cases += [(f"glass {angle} deg",surface(angle)/surface(0)) for angle in (20,40,56.65,65)]
    measurements = []
    images,raws = [],[]
    for title,ratio in cases:
        # Acquisition and truth stay separate. Only the four digitized
        # intensities per detent and the calibration enter the processor.
        shot = []
        for i,p in enumerate(analyzers):
            configured = selection("open","open",("H","V")[i],5500)
            command = dict(interval=.00025,logic=ARM|PAIR|ANALYSE|DOCK|(configured<<5),shaft_deg=0.,
                           feedback_a=configured,feedback_b=configured,
                           centre_deg=0.,width_deg=1.,toe_deg=0.,index=0,detent=i+1)
            command = pcb.run_python_chip(chips["sequence"],command)
            if not command["laser_a"]:
                raise RuntimeError("No trigger from the camera board")
            q = expose(a*ratio,b,steps,p)
            shot.append(read_sensor(q,wave,sensors[i][1])[2])
        shot = np.stack(shot)
        result,xy,raw = measure(datum,shot,steps,chip.black_level_adu,chip.white_level_adu,
                                chips["eye_a"],command["read"])
        raw_input = dict(enable=command["read"],fringes=raw)
        if not np.array_equal(pcb.run_python_chip(chips["eye_b"],raw_input)["profile"],result):
            raise RuntimeError("Decoder mismatch on the common calibration fixture")
        images.append(shot)
        raws.append(raw)
        measurements.append(dict(coupon=title,valid=bool(result[0]),pixel=xy,
            relative_power=result[1] if result[0] else None,
            psi_deg=np.degrees(result[2]) if result[0] else None,
            delta_deg=np.degrees(result[3]) if result[0] else None,
            s_phase_rad=result[4] if result[0] else None,
            expected_delta_deg=np.degrees(np.angle(ratio[1]*ratio[0].conjugate())) if ratio.any() else None))
    folder.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(folder/"polar.npz",fields=fields,datum=datum,adu=np.array(images),
                        adc_packets=raws,steps=steps,source_mode=mode.packed_words())
    report = dict(wavelength_nm=wave*1e9,sweep=sweeps,exposures_s=[s[1] for s in sensors],
                  codes=codes.tolist(),samples=measurements,detector="two sequential ideal analyzer detents")
    (folder/"polar.json").write_text(json.dumps(report,indent=2))
    return report

