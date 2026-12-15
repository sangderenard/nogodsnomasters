"""A signal-generator mainboard with interchangeable waveform sources."""

from dataclasses import asdict, replace
from functools import lru_cache
from math import isfinite
from pathlib import Path

import pcb
from simulation_override import OverridePort, SimulationOverride, TensorMessage


TABLE_SAMPLES = 256
WAVEFORM_ENTRY = "tone_sine"
MEDIA_CONTACTS = {True:("DAT2","CS","CMD","VCC","CLK","GND","DAT0","DAT1"),
                  False:("CS","CMD","GND","VCC","CLK","SHIELD","DAT0","DAT1","DAT2")}
MEDIA_SPI = ("CS","CMD","CLK","DAT0","VCC","GND")

@lru_cache(maxsize=1)
def waveform_notebook():
    """Materialize the existing Signal Math polyspline cores as a pure math chip."""
    from math import tau

    from src.common.tensors.signal_math import fit_polyspline

    lines = ["# chip: tone_sine", "# input: phase f64 1", "# output: sample f64 1", "",
             "def tone_sine(phase):", "    index = (phase * 4.0 + 0.5).floor()",
             f"    residual = (phase - index * 0.25) * {tau!r}",
             "    quadrant = index - (index * 0.25).floor() * 4.0"]
    for name in ("sin","cos"):
        core = fit_polyspline(name,epsilon=2e-13,degree=11)
        span = (core.high-core.low)/core.segments
        width = len(core.values)//core.segments
        for segment in reversed(range(core.segments)):
            center = core.low+span*(segment+.5)
            block = core.values[segment*width:(segment+1)*width]
            lines.append(f"    z = (residual - {center!r}) * {2/span!r}")
            lines.append(f"    patch = {block[-1]!r}")
            lines.extend(f"    patch = patch * z + {v!r}" for v in reversed(block[:-1]))
            lines.append(f"    {name}_value = patch" if segment == core.segments-1 else
                         f"    {name}_value = {name}_value + (residual < {core.low+span*(segment+1)!r}) * (patch - {name}_value)")
    lines += ["    lower = cos_value + (quadrant == 0.0) * (sin_value - cos_value)",
              "    upper = -cos_value + (quadrant == 2.0) * (cos_value - sin_value)",
              "    return upper + (quadrant < 2.0) * (lower - upper)"]
    return "\n".join(lines)+"\n"


def bake_wavetable(directory: Path):
    """Build the removable card's source samples before the instrument loads them."""
    import sympy as sp

    directory.mkdir(parents=True,exist_ok=True)
    path = directory/"sine-80-digit.csv"
    samples = (sp.sin(2*sp.pi*sp.Rational(i,TABLE_SAMPLES)).evalf(80) for i in range(TABLE_SAMPLES))
    path.write_text("\n".join(map(str,samples))+"\n",encoding="ascii")
    return path


def media_reader_layout(micro):
    """Route the two media connector boards at the Fabricator's fine rules."""
    import board_layout as bl

    name,pitch,half = ("microsd-reader",1.1,(6.6,7.55)) if micro else ("sd-reader",2.5,(13.8,15.5))
    contacts = MEDIA_CONTACTS[micro]
    positions = [(i-(len(contacts)-1)*.5)*pitch for i in range(len(contacts))]
    socket = bl.Footprint(name+"-socket",[bl.Pad(pin,x,-half[1]+1.8,size=.55 if micro else .9,
                                                drill=0.,face="top",h=1.35)
                                          for pin,x in zip(contacts,positions,strict=True)],half,2.1 if micro else 3.4)
    # Both readers expose the same small SPI header to the wavetable board.
    nets = {signal:[("J1",signal),("J2",str(i))] for i,signal in enumerate(MEDIA_SPI,1)}
    if not micro:
        nets["GND"].append(("J1","SHIELD"))
    width,height = (28.,26.) if micro else (42.,36.)
    board = bl.Design(name,width,height,[bl.Component("J1",socket,name,(width*.5,half[1]+.6),kind="media-socket"),
        bl.Component("J2",bl.idc(10),"3V3 SPI",(width*.5,height-5.),kind="header")],nets,rules="fine")
    return bl.route(board)


def wavetable_media_layout():
    """The dedicated SD artefact has its own plated contacts and controller footprint."""
    import board_layout as bl

    contacts = MEDIA_CONTACTS[False]
    fingers = bl.Footprint("wavetable-SD-fingers",[bl.Pad(pin,(i-4)*2.5,0.,size=.9,
                                drill=0.,face="top",h=3.8,gold=True) for i,pin in enumerate(contacts)],(11.,2.),.05)
    controller = {"CS":1,"CMD":5,"CLK":6,"DAT0":2,"VCC":8,"GND":4}
    nets = {signal:[("J1",signal),("U1",str(controller[signal]))] for signal in MEDIA_SPI}
    nets["GND"].append(("J1","SHIELD"))
    design = bl.Design("wavetable-sd-card",24.,32.,[
        bl.Component("J1",fingers,"SD storage contacts",(12.,3.5),edge="bottom"),
        bl.Component("U1",bl.dip(8),"Wave table read-only controller",(12.,18.),kind="dip"),
    ],nets,rules="fine")
    return bl.route(design)


def wavetable_card():
    """A portable Machine Sim card with the baked science asset as its media."""
    from light_table_parts import _machine
    import board_layout as bl

    card = _machine("wavetable-sd-card","Baked sine wavetable SD card","Read-only wavetable media for the signal generator.")
    layout = wavetable_media_layout()
    if layout.unrouted:
        raise ValueError("The wavetable SD card has unrouted contacts")
    card.parts.extend(bl.board_mesh(layout,"wavetable-sd-card.board",(-.012,.004,-.016),(1,0,0),(0,0,-1)))
    card.parts[0].attributes["media"] = {"kind":"sd","access":"read-only","file":"sine-80-digit.csv",
                                         "sample_count":TABLE_SAMPLES,"digits":80}
    return card


def waveform_socket():
    return SimulationOverride("tone-waveform",(
        OverridePort("phase","in",(TensorMessage("phase","f64",(1,)),)),
        OverridePort("sample","out",(TensorMessage("sample","f64",(1,)),)),
    ),f"imported.{WAVEFORM_ENTRY}.llvm",connector_profile="expansion-20")


def read_wavetable(file: Path):
    """Read one cycle of 256 normalized samples from a mounted SD image."""
    if file.suffix.lower() == ".f32":
        from struct import unpack

        data = file.read_bytes()
        if len(data) != TABLE_SAMPLES*4:
            raise ValueError(f"The wavetable needs exactly {TABLE_SAMPLES} samples")
        samples = unpack(f"<{TABLE_SAMPLES}f",data)
    else:
        samples = tuple(float(word) for word in file.read_text(encoding="utf-8").replace(","," ").split())
    if len(samples) != TABLE_SAMPLES or any(not isfinite(v) or abs(v) > 1. for v in samples):
        raise ValueError(f"The wavetable needs {TABLE_SAMPLES} samples in [-1, 1]")
    return samples


def sd_waveform(phase, wavetable):
    """Linear interpolation across the cycle, including the last-to-first seam."""
    if isinstance(wavetable,(bytes,bytearray)):
        wavetable = pcb.unpack(wavetable,"f64")
    cursor = (phase%1.)*TABLE_SAMPLES
    index = int(cursor)
    return (wavetable[index]+(cursor-index)*(wavetable[(index+1)%TABLE_SAMPLES]-wavetable[index]),)


def phase_to_card(phase, handle):
    """Update the resident one-element phase column used by the expansion edge."""
    from struct import pack

    from src.common.tensors.accelerator_backends import nodus_arena

    arena = nodus_arena.connect()
    if arena is None:
        raise RuntimeError("The waveform expansion edge needs the Nodus tensor arena")
    if not handle:
        handle = arena.create(nodus_arena.F64,(1,))
    arena.write_bytes(handle,pack("<d",phase))
    return (handle,)


def waveform_source(mode, phase, chip, front_table, rear_table, card):
    """Select the installed provider and validate the expansion port's tensor."""
    if mode == 0:
        return (chip,)
    if mode == 2:
        return sd_waveform(phase,front_table)
    if mode == 3:
        return sd_waveform(phase,rear_table)
    if mode != 1 or not card:
        return (0.,)
    from struct import unpack

    from src.common.tensors.accelerator_backends import nodus_arena

    arena = nodus_arena.connect()
    if arena is None:
        raise RuntimeError("The waveform expansion edge needs the Nodus tensor arena")
    desc = arena.describe(card)
    if desc.dtype != nodus_arena.F64 or desc.rank != 1 or desc.shape[0] != 1:
        raise ValueError("The waveform card must return one f64 sample")
    sample, = unpack("<d",arena.read_bytes(card,8))
    if not isfinite(sample) or abs(sample) > 1.:
        raise ValueError("The waveform card must return a normalized sample")
    return (sample,)


def waveform_mainboard(original):
    """Use the existing oscillator and front controls with a separate waveform signal path."""
    from crt_tone_source import params

    phase = pcb.Signal("f64",rate_hz=48000.,meaning="unit phase in cycles")
    sample = pcb.Signal("f64",rate_hz=48000.,meaning="normalized waveform sample")
    tone = original.chips()["oscillator"]
    clock = replace(tone,pins=(*tone.pins,pcb.Pin("phase","state",phase),pcb.Pin("wave_sample","state",sample)),
                    settings={**params(),"waveform_socket":True})
    socket = waveform_socket()
    program = pcb.Chip("waveform","nodus",(pcb.Pin("phase","in",phase),pcb.Pin("sample","out",sample)),
                       source=socket.local_row,settings={"pins":8,"socket":"DIP-8"})
    wavetable = pcb.Signal("f64",TABLE_SAMPLES,rate_hz=48000.,meaning="one SD cycle")
    # The carrier's small signal interface stays fixed. A card can use additional
    # inputs in its own circuit before it returns one normalized sample here.
    mux = pcb.Chip("wave_select","python",(pcb.Pin("mode","in",pcb.Signal("i32",meaning="waveform source")),
        pcb.Pin("phase","in",phase),pcb.Pin("chip","in",sample),
        pcb.Pin("front_table","in",wavetable),pcb.Pin("rear_table","in",wavetable),
        pcb.Pin("card","in",pcb.TENSOR_HANDLE),pcb.Pin("sample","out",sample)),
        source="tone_waveform_board:waveform_source")
    send = pcb.Chip("phase_out","python",(pcb.Pin("phase","in",phase),pcb.Pin("handle","state",pcb.TENSOR_HANDLE)),
                    source="tone_waveform_board:phase_to_card")
    traces = [pcb.Trace("oscillator.phase",("waveform.phase","wave_select.phase","phase_out.phase")),
              pcb.Trace("waveform.sample",("wave_select.chip",)),
              pcb.Trace("wave_select.sample",("oscillator.wave_sample",))]
    main = replace(original,name="tone-generator-waveform",boards=[pcb.Board("main",[clock,program,mux,send],traces)],
                   connectors=[*original.connectors,pcb.Connector("source","wave_select.mode","tone-generator.knob_wave_source","panel-control")])
    return socket.connect(main,"main","wave_card",{"phase":"phase_out.handle","sample":"wave_select.card"})


def waveform_generator():
    """The replacement nose and carrier use the ordinary tone-generator case."""
    import connector_bin as shapes
    import board_layout as bl
    from board_from_pcb import lay_out
    import lab_instrument as lab
    from light_table_parts import _contact
    import numpy as np
    import print_labels
    from tone_generator_parts import FACE_Z, FRONT_Y, tone_generator

    machine = tone_generator({})
    machine.label = "Signal generator with waveform socket"
    machine.identity = "tone-generator-waveform"
    board = next(part for part in machine.parts if part.identity == "tone-generator.board")
    design = waveform_mainboard(pcb.machine_from_record(board.attributes["pcb_machine"]))
    layout = lay_out(design,"main")
    if layout.unrouted:
        raise ValueError("The waveform mainboard is unrouted")
    replacement = bl.board_mesh(layout,board.identity,(-.10,.014,.040),(1,0,0),(0,0,-1))
    replacement[0].attributes.update(law=board.attributes["law"],pcb_machine=asdict(design))
    position = machine.parts.index(board)
    machine.parts[position:position+1] = replacement
    for micro,x,z,sign in ((True,.038,.084,1),(False,.033,-.084,-1)):
        reader = media_reader_layout(micro)
        if reader.unrouted:
            raise ValueError(f"{reader.design.name} has unrouted contacts")
        y = FRONT_Y-.023-.003
        origin = (x-sign*reader.design.width*.0005,y,z)
        machine.parts.extend(bl.board_mesh(reader,f"tone-generator.{reader.design.name}",origin,
                                           (sign,0,0),(0,0,-sign)))
    selector,lines = lab.knob("tone-generator","wave_source",.108,FRONT_Y-.023,FACE_Z,{
        "control_role":"wave_source","control_label":"WAVE SOURCE","law_column":"mode", "setting":"wave_source",
        "control_positions":["CHIP","CARD","MICROSD","SD"],"control_sweep_deg":120.,"control_step":1.,"control_multiplicative":False,
    },angle_deg=-60.)
    machine.parts.extend(selector)
    machine.lines.extend(lines)
    contacts = waveform_socket().contract()
    for name,legend,x,width,front,spec in (
        ("wave_card","WAVE CARD",-.066,.028,True,{"expansion_slot":contacts}),
        ("wave_microsd","MICROSD",.038,.006,True,{"media":{"kind":"microsd","samples":TABLE_SAMPLES,"accepts":["f32","csv"]}}),
        ("wave_sd","WAVETABLE SD",.033,.0129,False,{"media":{"kind":"sd","samples":TABLE_SAMPLES,"accepts":["f32","csv"]}}),
    ):
        identity = f"tone-generator.{name}"
        y = FRONT_Y-.023
        side,z,sign = ("front",FACE_Z+.001,1) if front else ("back",-FACE_Z-.001,-1)
        bezel = shapes._box(identity,(x,y,z),(width+.003,.004,.003),np.eye(3),"black-nylon",role="media-slot",
                            panel_mount={"face":side,"window_half_m":(width,.0016)},**spec)
        machine.parts += [bezel,print_labels.decal(identity+".label",legend,(x,y-.008,z),
                                                     (sign,0,0),(0,0,sign),.0027,ink="pad-white")]
        machine.lines.append(_contact(identity+".mount",f"tone-generator.{side}_panel",identity))
    return machine
