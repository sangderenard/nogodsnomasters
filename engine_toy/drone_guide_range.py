"""A single illuminated spot per guide head. The camera shutter owns the burst.

Only the transport sees the scene. The fitted ranger sees eight measured
correlation buckets and the modulation clock. This is envelope phase, not
interferometric optical phase. All pilot parameters are design assumptions.
"""
import numpy as np
from scipy.constants import c
import pcb,pcb_studio
from drone_reader_card import XTAL
from drone_zoom import IMAGE,SIDE

TONES_HZ = (XTAL,XTAL*5//4)
STEPS = np.arange(4)*np.pi/2
BASELINE_M = .010
WAVE_M = 850.e-9
AVG_W = .00030
CONTRAST = .45  # sinusoidal TX and quadrature mixing, referenced at the objective
THROUGHPUT = .6
QE = .15
MAX_M = c/(2*max(TONES_HZ))


def detector():
    from camera_software.sensor_back import SensorChipSpec
    return SensorChipSpec(pixel_pitch_um=2.e6*IMAGE/SIDE,qe_peak=QE,cfa_layout="MONO",apply_cfa_weights=False)


def install(device):
    local=device.boards[0]
    def pin(name,direction,signal=pcb_studio.CONTACT):
        return pcb.Pin(name,direction,signal)
    scalar=pcb.Signal("f64",rate_hz=pcb_studio.STEP_HZ)
    adc=pcb.Signal("f64",frame=8,rate_hz=pcb_studio.STEP_HZ,meaning="two four-tap windows, ADU")
    local.chips.append(pcb.Chip("ranger","python",(
        pin("x_sync","in"),pin("enable","in"),pin("lamp","in",device.chips()["pilot"].pin("light").signal),
        pin("ready","in"),pin("buckets","in",adc),pin("emit","out"),pin("valid","out"),
        pin("distance","out",scalar),pin("sigma","out",scalar)),
        source="drone_guide_range:ranger",settings=dict(xtal=True,clock="16 MHz")))
    local.traces[:]=[pcb.Trace("shutter.x_sync",("pilot.x_sync","ranger.x_sync")),
                     pcb.Trace("pilot.light",("ranger.lamp",))]
    for name in ("enable","ready","buckets","valid","distance","sigma"):
        device.connectors.append(pcb.Connector("range_"+name,"ranger."+name,kind="control"))
    pcb.check_python_chips(device)


def decode(counts):
    """Distance from the objective plane along the parallel transmitter ray.

    Reject wrapped disagreement instead of picking a plausible far branch.
    A scene repeating the joint ambiguity length can still alias. The two
    tones sample one stationary footprint. Sigma is shot/read noise only.
    """
    from drone_phase_bench import demodulate
    chip=detector()
    raw=np.asarray(counts,dtype=np.float64)
    if raw.size!=8 or not np.isfinite(raw).all() or (raw>=chip.white_level_adu).any() or (raw<=0).any():
        return None
    taps=(raw.reshape(2,4).T-chip.black_level_adu)*chip.electrons_per_adu
    dc,phasor=demodulate(taps,STEPS)
    amplitude=2*abs(phasor)
    noise=np.sqrt((np.maximum(dc,0)+chip.read_noise_e**2+chip.electrons_per_adu**2/12)/2)
    if np.any((dc<=0)|(amplitude<6*noise)|(amplitude>dc+6*noise)):
        return None
    # A four-tap sinusoid has equal totals on its two opposed pairs.
    if np.any(abs(taps[0]+taps[2]-taps[1]-taps[3])>6*np.sqrt(8)*noise):
        return None
    metre_per_rad=c/(2*np.pi*np.asarray(TONES_HZ))
    path=metre_per_rad*np.mod(np.angle(phasor),2*np.pi)
    sd=metre_per_rad*noise/amplitude
    if abs(path[0]-path[1])>4*np.linalg.norm(sd):
        return None
    w=1/sd**2
    total=np.average(path,weights=w)
    if total<=BASELINE_M:
        return None
    # total = axial standoff + hypot(standoff, laser to pupil separation).
    distance=(total**2-BASELINE_M**2)/(2*total)
    sigma=.5*(1+(BASELINE_M/total)**2)/np.sqrt(w.sum())
    if distance<=3*sigma or distance+3*sigma>=MAX_M:
        return None
    return float(distance),float(sigma)


def ranger(x_sync,enable,lamp,ready,buckets):
    emit=bool(x_sync and enable and not lamp)
    result=decode(pcb.unpack(buckets,"f64")) if ready and enable and not lamp else None
    return (emit,result is not None,*(result if result is not None else (0.,0.)))


def instrument(doc,head):
    parts=[n for n in doc["nodes"] if n.get("placement")==head]
    def only(role):
        part,=(n for n in parts if n.get("part_role")==role)
        return part
    src=only("range-source")
    board=only("guide-board")
    chip=pcb.machine_from_record(board["pcb_machine"])
    if src.get("pcb_pin")!="ranger.emit" or tuple(src["modulation_hz"])!=TONES_HZ:
        raise ValueError("No matching range driver")
    receiver,=(n for n in parts if n.get("part_role")=="receiver-objective"
               and "zoom." in n["identity"] and n.get("guide_receiver"))
    stop,=(n for n in parts if n.get("part_role")=="receiver-stop" and n.get("guide_receiver"))
    axis=np.asarray(receiver["optic"]["axis"])
    eye=np.asarray(receiver["optic"]["vertex_m"])-[0,doc.get("hull_height_m",0.),0]
    start=np.asarray(src["emitter"]["face_center_m"])-[0,doc.get("hull_height_m",0.),0]
    origin=start+axis*np.dot(eye-start,axis)
    if (not np.isclose(np.linalg.norm(origin-eye),BASELINE_M,rtol=0.,atol=1e-10)
        or not np.allclose(axis,src["emitter"]["direction"],rtol=0.,atol=1e-10)):
        raise ValueError("Recalibrate displaced guide beam")
    return chip,origin,eye,axis,stop["aperture_m"]


def expose(device,head,*,seconds=.008,enable=True,shutter=True,lamp=False):
    from drone_lights import shutter_waveform
    def drive(opened):
        fields=pcb.tick(device,{},{"ranger.enable":enable,"pilot.enable":lamp,"pilot.drive":1.},
                        {"shutter":lambda chip,read,inputs:{"x_sync":opened}})
        return np.array([fields["ranger.emit"]],dtype=float)
    signal,*_=shutter_waveform(head,drive,seconds=seconds,shutter=shutter)
    return signal.sum()/pcb_studio.STEP_HZ


def observe(worker,tri,diffuse,origin,eye,axis,pupil_m2,exposure_s,*,ambient_w=0.):
    """Single-bounce optical bench. No geometry, IDs or ideal ranges leave here.

    The range gate bins the whole spot on one effective detector. The diffuse
    coefficient is the measured/design band value, not a fallback for glass.
    Throughput lumps the collimator, receiving lens and area of the gate.
    """
    from drone_flood_test import beams
    if not np.isfinite([exposure_s,ambient_w]).all() or exposure_s<=0 or ambient_w<0:
        raise ValueError("A lit, positive exposure and nonnegative background are required")
    origin,eye,axis=map(np.atleast_2d,(origin,eye,axis))
    if origin.shape!=eye.shape or axis.shape!=origin.shape:
        raise ValueError("One pupil and calibrated axis per emission")
    outward,face=beams(worker,origin,axis)
    use=np.flatnonzero((face>=0)&np.isfinite(outward)&(outward>0))
    power=np.zeros(len(origin))
    optical_m=np.zeros(len(origin))
    if len(use):
        chosen=face[use]
        at=origin[use]+outward[use,None]*axis[use]
        v=at-eye[use]
        length=np.linalg.norm(v,axis=1)
        v/=length[:,None]
        back,second=beams(worker,eye[use],v)
        clear=(second==chosen)|((second>=0)&(back>=length-1.e-5))
        a,b,d=tri[chosen].transpose(1,0,2)
        n=np.cross(b-a,d-a)
        n/=np.linalg.norm(n,axis=1)[:,None]
        projected=np.einsum("ij,ij->i",v,axis[use])
        cosine=np.abs(np.einsum("ij,ij->i",n,v))
        # Collected solid angle divided by pi for a Lambertian patch.
        power[use]=(clear*AVG_W*diffuse[chosen]*cosine*np.maximum(projected,0)*pupil_m2/(np.pi*length**2))
        optical_m[use]=outward[use]+length
    return buckets(optical_m,power,exposure_s,ambient_w=ambient_w)


def buckets(optical_m,power,exposure_s,*,ambient_w=0.):
    phase=optical_m[:,None,None]*(2*np.pi*np.asarray(TONES_HZ)[None,:,None]/c)
    taps=(ambient_w+THROUGHPUT*power[:,None,None]*(1+CONTRAST*np.cos(STEPS-phase)))
    return digitise(taps,exposure_s)


def digitise(taps,exposure_s):
    from drone_phase_bench import read_sensor
    _,_,adu,saturated=read_sensor(taps.reshape(-1,8).T,WAVE_M,exposure_s/8,chip=detector())
    adu[:,saturated]=detector().white_level_adu
    return adu.T


def scan(device,buckets):
    """No scene access. Invalid ranges stay absent in the sparse output."""
    chip=device.chips()["ranger"]
    for raw in buckets:
        ports=pcb.run_python_chip(chip,dict(x_sync=False,enable=True,lamp=0.,ready=True,buckets=raw))
        yield (ports["distance"],ports["sigma"]) if ports["valid"] else (None,None)

