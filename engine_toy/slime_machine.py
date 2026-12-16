"""The Slime Core and its separate Geometry rack unit."""

from dataclasses import asdict

import board_from_pcb
import board_layout
import connector_bin as connectors
import lab_instrument as lab
import pcb
import print_labels
import slime_chip
import synth_rack_parts as rack
from room_parts import _box
from video_buffer import FRAME_DESCRIPTOR

CONTROL_TOOL = "nodus.studio.slime.panel"
GEOMETRY_TOOL = "nodus.studio.slime.geometry"
CORE_UNITS, GEOMETRY_UNITS, DT_UNITS = 4, 1, 2
DT_NAME = "dt-system"
DT_PANEL = "nodus.studio.dt.panel"
DT_LINK = pcb.TENSOR_HANDLE
STATE = pcb.Signal("f64", 1, 1, 60, "Slime state packet")
GEOMETRY = pcb.Signal("f64", 1, 1, 60, "Slime Geometry poses")
STRAND_CONTROLS = (
    ("initial_x", "START X", 48., -240., 240., 8.),
    ("initial_y", "START Y", 125., 0., 380., 8.),
    ("initial_vx", "START VX", 100., -900., 900., 30.),
    ("initial_vy", "START VY", 0., -900., 900., 30.),
    ("initial_fill", "START FILL", 1., 0., 1., .05),
    ("size", "SIZE", 21., 4., 45., 1.),
    ("length", "LENGTH", 185., 40., 315., 5.),
    ("pointer_x", "PULL X", 120., -250., 250., 8.),
    ("pointer_y", "PULL Y", 210., 0., 520., 8.),
)

EVENT_CONTROLS = (
    ("break_mode", "BREAK MODE", 2., 0., 2., 1.),
    ("break_margin", "BREAK EXTRA", 150., 0., 450., 10.),
    ("drop_scale", "DROP SIZE", .86, .06, 1.66, .05),
    ("drop_carry", "DROP SPEED", .5, 0., 1., .05),
    ("reset_scale", "RESET POS", .45, 0., .9, .05),
    ("reset_kick", "RESET VY", -500., -1200., 1200., 50.),
    ("refill_after_break", "RESET FILL", 0., 0., 1., .05),
)
TIMING_CONTROLS = (
    ("dt_window", "WINDOW", .004, .001, .008, .001),
    ("dt_max_step", "MAX STEP", .004, .001, .008, .001),
)
CONTROLS = STRAND_CONTROLS + EVENT_CONTROLS + (("particle_scene", "SCENE", 0., 0., 3., 1.),)
BUTTONS = (("hold", "HOLD"), ("reset", "RESET"), ("run", "RUN"), ("step", "STEP"))


def _legend(mesh, key, text, x, y, face, size=.0032):
    mesh.parts.append(print_labels.decal(f"{mesh.identity}.{key}", text,
                                       (x, y, face+.001), (1, 0, 0), (0, 0, 1), size, ink="pad-white"))


def _fiber(mesh, key, x, y, depth, *, delay_frames=0):
    parts = connectors.lc_adapter(f"{mesh.identity}.{key}", (x, y, -depth), (0, 0, -1),
                                  (0, 1, 0), duplex=False, caps=False)
    parts[1].attributes.update(compute_fiber_port=key)
    if delay_frames:
        parts[1].attributes["delay_frames"] = delay_frames
    mesh.parts.extend(parts)
    return parts[1].identity


def _board(mesh, design, y):
    layout = board_from_pcb.lay_out(design, "main")
    parts = board_layout.board_mesh(layout, f"{mesh.identity}.main", (-.138, y-.018, -.216),
                                   (1, 0, 0), (0, 0, 1))
    # Keep the authored Fabricator design attached to one circuit-board node.
    mesh.parts.append(_box(f"{mesh.identity}.main", (-.149, y-.022, -.246), (.149, y-.020, -.050),
                           "fr4-laminate", role="circuit-board", pcb_machine=asdict(design),
                           slime_board=design.name))
    mesh.parts.extend(parts)


def core(depth):
    name = "slime-core"
    mesh, (_, y), face = rack.rack_chassis(name, "Slime Core", "SymPy strand and drop simulation.",
                                          units=CORE_UNITS, depth=depth, rated_w=12)
    signal = pcb.Signal("f64", 1, 1, 250, "Slime law scalar")
    math = slime_chip.chip()
    panel_knobs = CONTROLS
    panel_keys = (*[key for key, *_ in panel_knobs], *[key for key, _ in BUTTONS])
    panel_pins = [pcb.Pin(key, "state", signal) for key in panel_keys]
    clock = pcb.Chip("controller", "nodus",
                     (*panel_pins, pcb.Pin("state", "out", STATE),
                      pcb.Pin("step_in", "in", DT_LINK), pcb.Pin("metrics_out", "out", DT_LINK)),
                     source=CONTROL_TOOL)
    ports = [pcb.Connector("state", "controller.state", _fiber(mesh, "state", -.114, y, depth), "lc-simplex")]
    ports.extend(
        pcb.Connector(pin, "controller."+pin, _fiber(mesh, pin, x, y, depth), "lc-simplex")
        for pin, x in (("step_in", -.04), ("metrics_out", .03))
    )
    for i, (key, label, *_limits) in enumerate(panel_knobs):
        if key == "particle_scene":
            x, cy = .171, y+.040
        elif i < len(STRAND_CONTROLS):
            x, cy = -.156 + .071*(i % 5), y+.040-.044*(i//5)
        else:
            x, cy = -.159 + .053*(i - len(STRAND_CONTROLS)), y-.048
        parts, lines = lab.knob(name, key, x, cy, face+.0006,
                               {"control_pointer":f"{name}.pointer_{key}", "setting":key,
                                "control_label":label, "control_role":"knob"})
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        ports.append(pcb.Connector(key, f"controller.{key}", parts[0].identity, "panel-control"))
        _legend(mesh, key+"_label", label, x-.012, cy-.016, face)
    for i, (key, label) in enumerate(BUTTONS):
        x, cy = .098+.027*i, y-.004
        part = _box(f"{name}.{key}", (x-.008, cy-.006, face), (x+.008, cy+.006, face+.005),
                    "black-nylon", role="control-button", setting=key, control_label=label)
        mesh.parts.append(part)
        ports.append(pcb.Connector(key, f"controller.{key}", part.identity, "panel-control"))
        _legend(mesh, key+"_label", label, x-.009, cy-.018, face)
    _legend(mesh, "legend", "SLIME CORE", -.164, y+.068, face, .006)
    _legend(mesh, "socket_label", "LAW CARD", -.037, y+.060, face)
    _legend(mesh, "spare_label", "SPARE", .102, y+.060, face)
    mesh.parts.extend((
        _box(f"{name}.law_socket", (-.042,y+.070,face), (.038,y+.084,face+.005),
             "black-nylon", override_socket={"interface":"slime.core","center_m":[-.002,y+.077,face+.010],
                                             "label":"Slime law card slot"}),
        _box(f"{name}.spare_bin", (.092,y+.069,face), (.151,y+.085,face+.019),
             "black-nylon", role="slime-card-bin"),
        _box(f"{name}.scalar", (-.034,y+.073,face+.006), (.030,y+.081,face+.014),
             "fr4-laminate", override_card={"interface":"slime.core","revision":"slime-scalar","label":"Slime scalar LLVM card"}),
        _box(f"{name}.batch", (.099,y+.073,face+.020), (.144,y+.081,face+.028),
             "pvc-green", override_card={"interface":"slime.core","revision":"slime-batch","label":"Slime 65,536-lane LLVM card"}),
    ))
    # The sequencer writes the sample fields and clocks the LLVM law. The
    # returned derivatives and event parameters feed its integrator inputs.
    clock.pins += tuple(pcb.Pin("law_"+pin, direction, signal) for direction, pins in
                        (("state", slime_chip.INPUTS), ("in", slime_chip.OUTPUTS)) for pin in pins)
    traces = [pcb.Trace(f"controller.law_{pin}", (f"slime-law.{pin}",)) for pin in slime_chip.INPUTS]
    traces.extend(pcb.Trace(f"slime-law.{pin}", (f"controller.law_{pin}",)) for pin in slime_chip.OUTPUTS)
    design = pcb.Machine(name, [pcb.Board("main", [math, clock], traces)], ports)
    _board(mesh, design, y)
    return mesh, design


def geometry(depth):
    name = "slime-geometry"
    mesh, (_, y), face = rack.rack_chassis(name, "Slime Geometry", "Strand mesh and drop poses for Phong.",
                                          units=GEOMETRY_UNITS, depth=depth, rated_w=12)
    _legend(mesh, "legend", "SLIME GEOMETRY", -.157, y-.004, face, .005)
    chip = pcb.Chip("geometry", "nodus",
                    (pcb.Pin("state", "in", STATE), pcb.Pin("scene", "out", GEOMETRY),
                     pcb.Pin("rendered_frame", "in", FRAME_DESCRIPTOR), pcb.Pin("video_out", "out", FRAME_DESCRIPTOR)),
                    source=GEOMETRY_TOOL)
    ports = [pcb.Connector(key, "geometry."+key, _fiber(mesh, key, x, y, depth), "lc-simplex")
             for key, x in (("state", -.10), ("scene", .10))]
    dvi = connectors.dvi_d_panel(f"{name}.video",(.046,y,-depth),(0,0,-1),(0,1,0))
    dvi[2].attributes.update(timing_slime_dvi="out",face_normal=[0,0,-1])
    mesh.parts.extend(dvi)
    ports.append(pcb.Connector("video", "geometry.video_out", dvi[2].identity, "dvi-d"))
    design = pcb.Machine(name, [pcb.Board("main", [chip])], ports)
    _board(mesh, design, y)
    return mesh, design


def dt_system(depth):
    import timing_card

    mesh, (_, y), face = rack.rack_chassis(
        DT_NAME, "DT System", "Managed time controller for an attached law machine.",
        units=DT_UNITS, depth=depth, rated_w=12)
    _legend(mesh, "legend", "DT SYSTEM", -.166, y+.018, face, .005)
    knobs = (*((key, label) for key, label, *_ in TIMING_CONTROLS), ("dt_delay", "DELAY"))
    control_signal = pcb.Signal("f64", 1, 1, 60, "DT panel setting")
    chip = pcb.Chip("timing", "nodus",
                    (pcb.Pin("step_out", "out", DT_LINK), pcb.Pin("metrics_in", "in", DT_LINK),
                     *(pcb.Pin(key, "state", control_signal) for key, _ in knobs)), source=DT_PANEL,
                    settings={"xtal": True, "clock": "16 MHz"})
    ports = [
        pcb.Connector(pin, "timing."+pin, _fiber(mesh, pin, x, y, depth, delay_frames=int(pin == "metrics_in")),
                      "lc-simplex")
        for pin, x in (("step_out", -.04), ("metrics_in", .03))
    ]
    for (key, label), x in zip(knobs, (-.048, .041, .130)):
        parts, lines = lab.knob(DT_NAME, key, x, y-.002, face+.0006,
                              {"control_pointer":f"{DT_NAME}.pointer_{key}", "setting":key,
                               "control_label":label, "control_role":"knob"})
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        ports.append(pcb.Connector(key, "timing."+key, parts[0].identity, "panel-control"))
        _legend(mesh, key+"_label", label, x-.012, y-.026, face)
    design = pcb.Machine(DT_NAME, [pcb.Board("main", [chip])], ports)
    _board(mesh, design, y)
    gate = timing_card.machine(crystal_hz=16_000_000)
    parts = board_layout.board_mesh(timing_card.layout(gate), f"{DT_NAME}.room_timing",
                                   (.026,y+.006,-.201), (1,0,0), (0,0,1))
    parts[0].attributes.update(pcb_machine=asdict(gate), room_timing_card=True)
    mesh.parts.extend(parts)
    return mesh, design
