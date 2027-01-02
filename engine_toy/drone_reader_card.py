"""Removable survey sequencer and coherent readout card for the main journal."""
from functools import lru_cache
import numpy as np
import pcb
from camera_dt import DT
from drone_scan import SIDE

XTAL = 16_000_000
ARM, PAIR, FINDER, ANALYSE, DOCK = 1, 2, 4, 8, 16
# Three spare bits of the existing J_IO logic word feed the axial guide board.
BASIC, PILOT, RANGE = 1<<25, 1<<26, 1<<27
ANALYZERS = ("clear","H","V","CW","CCW")


def selection(beam,finder,analyzer,focus_um):
    from drone_accessory_ring import BEAM,CAMERA
    if not isinstance(focus_um,int) or not 3100<=focus_um<=10200:
        raise ValueError("Focus group must be inside 3100 to 10200 micrometres")
    return BEAM.index(beam) | CAMERA.index(finder)<<2 | ANALYZERS.index(analyzer)<<4 | (focus_um-3100)<<7


def prescription(word):
    from drone_accessory_ring import BEAM,CAMERA
    if word<0 or word>>7>7100 or (word>>2)&3>=len(CAMERA) or (word>>4)&7>=len(ANALYZERS):
        raise ValueError("Invalid wheel, analyzer or focus code")
    return BEAM[word&3],CAMERA[(word>>2)&3],ANALYZERS[(word>>4)&7],3100+(word>>7)


# One control word per command. Zero is the disconnected, dark state.
# The shutter is the time owner. Encoder and gate edges share its epoch.
def sequence(interval, logic, shaft_deg, centre_deg, width_deg, toe_deg, index, detent, feedback_a, feedback_b):
    if (not np.isfinite([interval,shaft_deg,centre_deg,width_deg,toe_deg]).all() or
            not 0<=logic<2**28 or not 0<=width_deg<=360 or not 0<=toe_deg<=18 or
            not 0<=index<SIDE**2 or detent not in range(len(ANALYZERS))):
        raise ValueError("Invalid shutter command, sector or encoder")
    basic = bool(logic & BASIC)
    if ((logic & (PILOT|RANGE) and not basic) or
            (basic and (logic & (PAIR|FINDER|ANALYSE) or (logic & (PILOT|RANGE))==(PILOT|RANGE)))):
        raise ValueError("Select exactly one guide exposure or one advanced exposure")
    requested = (logic & (BASIC-1))>>5
    beam,view,analyzer,_ = prescription(requested)
    paired = bool(logic & PAIR)
    finder = bool(logic & FINDER)
    polar = bool(logic & ANALYSE)
    if logic & DOCK and index:
        raise ValueError("A docked mirror uses one shutter per radial sample")
    counts = interval*XTAL/(1 if logic & DOCK else SIDE**2)
    if interval<0 or (interval and (round(counts)<1 or abs(counts-round(counts))>1e-8)):
        raise ValueError("Camera duration cannot be subdivided on this crystal")
    armed = (not basic and bool(logic & ARM) and interval>0 and
             abs((shaft_deg-centre_deg+180.)%360.-180.)<=width_deg/2 and
             feedback_a==requested and (not paired or feedback_b==requested) and
             ANALYZERS[detent]==analyzer and polar==(detent!=0) and not (polar and finder)
             and (view if finder else beam)!="dark")
    # Both sockets have independent lasers. No optical power divider in mono.
    toe = toe_deg if paired else 0.
    return (int(armed and not finder),int(armed and paired and not finder),
            int(armed and finder),int(armed and paired and finder),
            toe,-toe,round(counts)*index,round(counts),int(armed and polar),-1 if basic else requested,requested if paired else -1)


def decode(enable, fringes):
    """Per-eye ADC window. Dark, clipped and reference-only returns are invalid.

    Four phase steps, black and white, then (datum S,P and shot S,P) x 4 ADC
    counts. Both detents must refer to a stationary, registered footprint.
    """
    from drone_phase_bench import demodulate
    invalid = (pcb.pack([0.]*10,"f64"),)
    if not enable:
        return invalid
    raw = np.asarray(pcb.unpack(fringes,"f64"))
    if raw.shape!=(22,) or not np.isfinite(raw).all():
        return invalid
    black,white = raw[4:6]
    adc = raw[6:].reshape(4,4).T
    if white<=black or (adc>=white).any() or (adc<=0).any():
        return invalid
    try:
        dc,field = demodulate(adc-black,raw[:4])
    except ValueError:
        return invalid
    if np.any(dc<=0) or np.any(2*abs(field)<=.25*dc):
        return invalid
    s,p = field[2:]/field[:2]
    # The datum is a calibrated polarization-preserving return in the same
    # channel basis. Strength is relative to it, not absolute hemispherical R.
    strength = (abs(s)**2+abs(p)**2)/2
    psi = np.arctan2(abs(p),abs(s))
    delta = np.angle(p*np.conj(s))
    return (pcb.pack([1.,strength,psi,delta,np.angle(s),np.angle(p),
                      s.real,s.imag,p.real,p.imag],"f64"),)


def machine():
    pulse = pcb.Signal("bool",rate_hz=12800.,meaning="shutter gate")
    data = pcb.Signal("f64",frame=22,rate_hz=12800.,meaning="registered fringe ADC")
    result = pcb.Signal("f64",frame=10,rate_hz=12800.,meaning="valid R psi delta phases complex sp")
    def port(key,direction,element):
        return pcb.Pin(key,direction,pcb.Signal(element,rate_hz=12800.,meaning=key))
    seq = pcb.Chip("sequence","python",(
        pcb.Pin("interval","in",DT),port("logic","in","i32"),
        *(port(k,"in","f64") for k in ("shaft_deg","centre_deg","width_deg","toe_deg")),
        port("index","in","i32"),port("detent","in","i32"),
        port("feedback_a","in","i32"),port("feedback_b","in","i32"),
        *(pcb.Pin(k,"out",pulse) for k in ("laser_a","laser_b","finder_a","finder_b")),
        port("pan_a","out","f64"),port("pan_b","out","f64"),
        port("mirror_tick","out","i32"),port("dwell","out","i32"),
        pcb.Pin("read","out",pulse),port("move_a","out","i32"),port("move_b","out","i32")),source="drone_reader_card:sequence",
        settings=dict(xtal=True,clock="16 MHz"))
    eyes = [pcb.Chip(name,"python",(pcb.Pin("enable","in",pulse),pcb.Pin("fringes","in",data),
             pcb.Pin("profile","out",result)),source="drone_reader_card:decode") for name in ("eye_a","eye_b")]
    board = pcb.Board("timing",[seq,*eyes],[pcb.Trace("sequence.read",("eye_a.enable","eye_b.enable"))],
                      rules="coarse")
    design = pcb.Machine("survey", [board])
    pcb.check_python_chips(design)
    pcb.plan(pcb.Bench([design],[]))
    return design


@lru_cache(maxsize=1)
def artwork():
    from board_from_pcb import lay_out
    job = lay_out(machine(),"timing")
    if job.unrouted:
        raise ValueError(f"Unrouted survey traces {job.unrouted}")
    return job


def fabricate(folder):
    """Order the actual controller and inspect the pickup against the ordered files."""
    import board_layout as bl
    from card_diagnostic_bench import diagnostic_fabricator
    from fab_chips import drill_hits
    from drone_course_fabrication import FabricatedCard
    layout = artwork()
    server = diagnostic_fabricator()
    order,short = server.fabricate(layout)
    if short:
        raise RuntimeError(f"Stock shortfall {short}")
    for _ in range(4000):
        server.tick(15.)
        if order.state in ("done","failed"):
            break
    if order.state!="done":
        raise RuntimeError((order.state,order.log))
    board, = server.bus.finished_outputs.values()
    job = server.bus.layout_for(board)
    files = bl.fabrication_files(layout)
    drills = drill_hits(files[f"{job.design.name}.drl"])
    expected = {c.ref for c in job.design.components if c.requires_placement}
    if (board.where!="done" or board.fabrication_key!=bl.fabrication_key(files) or
            any(server.store.get(f"{board.path}/{name}")!=v for name,v in files.items()) or
            set(board.placed)!=expected or set(board.soldered)!=expected or
            set(board.holes)!={(x,y) for x,y,_ in drills} or
            set(board.riveted)!={(x,y) for x,y,d in drills if d==bl.VIA_DRILL}):
        raise RuntimeError("Pickup failed artwork, assembly or drill inspection")
    receipt = dict(state=order.state,fabrication_key=board.fabrication_key,
        size_mm=[job.design.width,job.design.height],soldered=sorted(board.soldered),
        holes=len(board.holes),vias=len(board.riveted),nets=job.design.nets,
        unrouted=job.unrouted,trace_mm=bl.rules(job.design)[1])
    result = FabricatedCard(job,board,receipt,files)
    result.write(folder)
    return result


class SurveyReceiver:
    """Host-side pin adapter. The camera owns time and supplies every strobe.

    There is no local elapsed time or polling. One call accepts one shutter
    event with an encoder reading, and returns the actual sequence chip pins.
    """
    def __init__(self,logic=0,*,centre_deg=0.,width_deg=360.,toe_deg=0.):
        self.design = machine()
        self.chips = self.design.chips()
        self.controls = dict(logic=logic,centre_deg=centre_deg,width_deg=width_deg,toe_deg=toe_deg)

    def pulse(self,frame,s,shaft_deg,detent=0,*,feedback,guide=None):
        dock = self.controls["logic"] & DOCK
        if len(frame.slices)!=(1 if dock else SIDE**2) or frame.slices[s.slice_id] is not s:
            raise ValueError("Wrong shutter program or stale pulse")
        args = dict(self.controls,interval=frame.t1-frame.t0,index=s.slice_id,
                    shaft_deg=shaft_deg,detent=detent,feedback_a=feedback[0],feedback_b=feedback[1])
        if not s.sensor_integrating or (not s.flash_active and not args["logic"] & (FINDER|BASIC)):
            args["logic"] &= ~ARM
        gates = pcb.run_python_chip(self.chips["sequence"],args)
        if abs((s.t0-frame.t0)*XTAL-gates["mirror_tick"])>.5 or abs((s.t1-s.t0)*XTAL-gates["dwell"])>.5:
            raise ValueError("Camera strobe and crystal disagree")
        if args["logic"] & BASIC:
            if guide is None or not dock or "ranger" not in guide.chips():
                raise ValueError("Basic mode requires a fitted guide and a single camera strobe")
            opened=bool(args["logic"] & ARM and abs((shaft_deg-args["centre_deg"]+180)%360-180)<=args["width_deg"]/2)
            pins=pcb.tick(guide,{},{"pilot.drive":1.,"pilot.enable":bool(args["logic"]&PILOT),
                                  "ranger.enable":bool(args["logic"]&RANGE)},
                          {"shutter":lambda chip,read,inputs:{"x_sync":opened and s.flash_active}})
            gates.update(guide_read=opened,guide_lamp=pins["pilot.light"],guide_range=pins["ranger.emit"])
        return gates

    def export(self,folder):
        from dataclasses import asdict
        import json
        rows = pcb.write_python_rows(self.design,folder)
        fields = ["nodus.table-class.v1","class SurveyReceiver"]
        types = dict(bool="uint8",i32="int32",f64="float64")
        for chip in self.chips.values():
            for p in chip.pins:
                fields.append(f"field {chip.name}_{p.name} {types[p.signal.element]} {p.signal.stride}")
        (folder/"survey.class.txt").write_text("\n".join(fields)+"\n")
        (folder/"survey.pcb.json").write_text(json.dumps(asdict(self.design),indent=2))
        return rows

