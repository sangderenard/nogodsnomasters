"""The modular synth: spectral-analyzer's analytic modules as Eurorack-format modules in a 19-inch 3U case.

Format (Doepfer A-100, the format Eurorack modules share):
  panel     128.5 mm tall (3U less the rails' lips), HP = 5.08 mm wide, less 0.3 mm so neighbours clear;
            2 mm aluminium, a mounting slot at each corner 7.5 mm from the HP edge and 3 mm from the top
            and bottom edges, an M3 screw into the rail's sliding nut
  jacks     3.5 mm mono (Thonkiconn-style), 1 V an octave pitch and 0-10 V CV, 5 V gates
  power     a 10-pin (2 x 5, 2.54 mm) header on the module's board, red stripe to -12 V, a ribbon to the
            case's bus board's 16-pin socket (the bus's +5 V and gate/CV lines unused here)

Modules (each a Machine whose board carries its law; a module's jacks are its law's sockets):
  voice      voice_law: spectral-analyzer's AnalyticVoice (harmonic manifold, chirp, ADSR) - 16 HP
  lfo        lfo_law: a four-channel LFO - 12 HP
  quantizer  quantizer_law: the pitch quantizer, its scales from the scale ROM - 8 HP
  panner     panner_law: the interaural panner, mono to stereo - 6 HP

The case is a configuration: the 84 HP row (19-inch rack, 3U) with its rails, cheeks and bus board, and the
modules screwed to its rails left to right; `modular_case(row=...)` names the row.
"""
from __future__ import annotations

import importlib

import numpy as np

import connector_bin as cbin
import scale_rom
import flash_parts
from assembly_ports import PartPort
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose
from machines import MachinePart
from modular_assembly import AssembledMachine

HP = 0.00508
PANEL_H = 0.1285
PANEL_T = 0.002
CLEAR = 0.0003
#: a 19-inch rack's opening (the cheeks inside it) holds 84 HP
ROW_HP = 84
RAIL_H = 0.0105                # a rail extrusion's height (the lip the panel's slots screw to)
#: the board behind a panel, its standoffs and its depth from the panel's back
BOARD_GAP = 0.020
JACK_BUSH_Z = PANEL_T
AXIS = (0.0, 0.0, 1.0)


def _box(identity, at, half, material, role="structure", **attrs):
    return MachinePart(identity, "structural-member", tuple(at), tuple(half), mass_kg=float(
        8.0 * half[0] * half[1] * half[2] * 2700.0), material=material, part_role=role, attributes=attrs)


def _label(x, y):
    """A label's printed band on the panel's face, centred at (x, y)."""
    return {"center_m": [x, y, PANEL_T + 0.0002], "half_extent_m": [0.0045, 0.0016], "normal": list(AXIS)}


def _jack(identity, name, x, y, *, label, carries, flow):
    """A 3.5 mm mono jack through the panel at (x, y): connector_bin's detailed drawing, its bushing carrying
    the law socket (`carries`, `flow`) and a tip contact a patch cable's plug lands on."""
    parts = cbin.phone_jack(f"{identity}.{name}", (x, y, PANEL_T), AXIS, size="3.5mm", poles=2)
    head = parts[0]
    head.attributes.update(carries=carries, connector_flow=flow, control_label=label,
                           label_region=_label(x, y + 0.0068))
    tip = np.array((x, y, PANEL_T + 0.0055))
    for k, (contact, role) in enumerate((("tip", "phone-tip"), ("sleeve", "phone-sleeve"))):
        head.ports.append(PartPort(f"{head.identity}.{contact}", head.identity, "signal-contact",
                                   tip + np.array((0.0, 0.0004 * k, 0.0)), np.array(AXIS), 0.0004, False,
                                   fluid="signal", role=role))
    return parts


def module(kind, label, hp, law, knobs, jacks, *, note=""):
    """A module `hp` wide: its panel (front face at z = PANEL_T, centred on x = 0, its bottom edge at y = 0),
    `knobs` [(column, text, x_hp, y_m, angle)] and `jacks` [(name, text, carries, flow, x_hp, y_m)] on it,
    and its board behind carrying `law` ({"module", "stages", "rows"}) and the columns its knobs set. x_hp is
    the item's centre from the panel's left edge in HP."""
    identity = f"modular-{kind}"
    m = _machine(identity, label, note or f"A {hp} HP Eurorack-format module: {label}.")
    w = hp * HP - CLEAR
    left = -0.5 * w
    panel = _box(f"{identity}.panel", (0.0, 0.5 * PANEL_H, 0.5 * PANEL_T), (0.5 * w, 0.5 * PANEL_H, 0.5 * PANEL_T),
                 "aluminium", hull="front-panel", eurorack={"hp": hp, "panel_m": [w, PANEL_H]})
    m.parts.append(panel)
    # the mounting slots' screws: at 7.5 mm from the left edge (and the right, from 10 HP up)
    xs = [left + 0.0075] + ([left + w - 0.0075 - HP] if hp >= 10 else [])
    for i, x in enumerate(xs):
        for j, y in enumerate((0.003, PANEL_H - 0.003)):
            screw = _box(f"{identity}.screw_{i}{j}", (x, y, PANEL_T + 0.0011), (0.0028, 0.0028, 0.0011),
                         "steel-plate", role="fastener", shape="drum", drum_axis=list(AXIS),
                         drum_radius_m=0.0028, drum_length_m=0.0022)
            m.parts.append(screw)
            m.lines.append(_contact(f"{identity}.screw_{i}{j}_holds", panel.identity, screw.identity))
    # the board, parallel to the panel behind it, held on two standoffs by the pots' and jacks' bushings
    board = _box(f"{identity}.board", (0.0, 0.5 * PANEL_H, -BOARD_GAP),
                 (0.5 * w - 0.0008, 0.5 * (PANEL_H - 2 * RAIL_H) - 0.002, 0.0008), "fr4-laminate",
                 role="circuit-board", law=law, controls=[k[0] for k in knobs])
    m.parts.append(board)
    m.lines.append(_contact(f"{identity}.panel_holds_board", panel.identity, board.identity))
    header = _box(f"{identity}.power_header", (0.0, RAIL_H + 0.012, -BOARD_GAP - 0.0008 - 0.0043),
                  (0.0064, 0.0026, 0.0043), "black-nylon", role="connector", connector="IDC-10",
                  connector_gender="male", pinout=["-12V", "-12V", "GND", "GND", "GND", "GND", "GND", "GND",
                                                   "+12V", "+12V"])
    m.parts.append(header)
    m.lines.append(_contact(f"{identity}.board_holds_header", board.identity, header.identity))
    params = importlib.import_module(law["module"]).PARAMS
    for column, text, x_hp, y, span in knobs:
        x = left + x_hp * HP
        value = min(max(float(params.get(column, span[0])), span[0]), span[1])
        kp = flash_parts.mini_knob(identity, column, x, y, PANEL_T, label=text, value=value,
                                   **({"positions": span[2]} if len(span) > 2 else {"span": span[:2]}))
        m.parts += kp
        m.lines += [_contact(f"{identity}.panel_holds_{column}", panel.identity, kp[0].identity),
                    _contact(f"{identity}.{column}_pointer_on", kp[0].identity, kp[1].identity)]
    for name, text, carries, flow, x_hp, y in jacks:
        jp = _jack(identity, name, left + x_hp * HP, y, label=text, carries=carries, flow=flow)
        m.parts += jp
        m.lines.append(_contact(f"{identity}.panel_holds_{name}", panel.identity, jp[0].identity))
    m.document = {"eurorack": {"hp": hp, "kind": kind}}
    return m


def _law(module_name, stages):
    return {"module": module_name, "stages": list(stages), "rows": "frame"}


def voice():
    k = [("offset", "TUNE", 3, 0.106, (-24.0, 24.0)), ("harmonics", "HARM", 8, 0.106, (1.0, 16.0)),
         ("brightness", "BRIGHT", 13, 0.106, (0.0, 3.0)),
         ("warp", "WARP", 3, 0.084, (0.0, 1.0)), ("level", "LEVEL", 8, 0.084, (0.0, 1.0)),
         ("am_depth", "AM", 13, 0.084, (0.0, 1.0)),
         ("attack", "A", 2.5, 0.062, (0.001, 2.0)), ("decay", "D", 6.2, 0.062, (0.001, 2.0)),
         ("sustain", "S", 9.8, 0.062, (0.0, 1.0)), ("release", "R", 13.5, 0.062, (0.001, 4.0))]
    j = [("pitch_in", "V/OCT", "pitch", "in", 2.5, 0.036), ("gate_in", "GATE", "gate", "in", 6.2, 0.036),
         ("fm_in", "FM", "fm", "in", 9.8, 0.036), ("am_in", "AM", "am", "in", 13.5, 0.036),
         ("out", "OUT", "out", "out", 13.5, 0.016)]
    return module("voice", "Analytic voice", 16, _law("voice_law", ["note", "oscillator", "envelope", "voice"]), k, j,
                  note="Spectral-analyzer's AnalyticVoice: a harmonic manifold of up to 16 partials, its chirp and "
                       "ADSR, 1 V an octave into V/OCT, a 5 V GATE.")


def lfo():
    k = []
    for c in range(1, 5):
        x = 1.6 + (c - 1) * 2.9
        k += [(f"rate_{c}", f"RATE {c}", x, 0.106, (0.01, 20.0)),
              (f"shape_{c}", "SHAPE", x, 0.084, (0.0, 3.0, (0.0, 1.0, 2.0, 3.0))),
              (f"depth_{c}", "DEPTH", x, 0.062, (0.0, 10.0))]
    j = [("reset_in", "RESET", "reset_in", "in", 1.6, 0.016)]
    j += [(f"out_{c}", f"OUT {c}", f"out_{c}", "out", 1.6 + (c - 1) * 2.9, 0.034) for c in range(1, 5)]
    return module("lfo", "Quad LFO", 12, _law("lfo_law", ["lfo"]), k, j,
                  note="Four low-frequency oscillators (sine, triangle, saw, square), each its rate, shape and "
                       "depth; RESET restarts every phase on a rising edge.")


def quantizer():
    scales = tuple(float(i) for i in range(len(scale_rom.SCALES)))
    k = [("root", "ROOT", 2.2, 0.106, (0.0, 11.0, tuple(float(i) for i in range(12)))),
         ("scale", "SCALE", 5.8, 0.106, (0.0, scales[-1], scales)),
         ("interpolation", "MODE", 2.2, 0.084, (0.0, 2.0, (0.0, 1.0, 2.0))),
         ("portamento", "GLIDE", 5.8, 0.084, (0.0, 1.0)), ("slew", "SLEW", 4.0, 0.062, (1.0, 200.0))]
    j = [("in", "IN", "in_v", "in", 2.2, 0.034), ("out", "OUT", "out", "out", 5.8, 0.034),
         ("trig", "TRIG", "trig", "out", 5.8, 0.016)]
    return module("quantizer", "Pitch quantizer", 8, _law("quantizer_law", ["quantize"]), k, j,
                  note="1 V an octave in, the nearest degree of the scale ROM's SCALE above ROOT out, held at once, "
                       "glided or slewed; a 10 ms TRIG on each change of degree.")


def panner():
    k = [("azimuth", "AZIM", 3, 0.106, (-1.0, 1.0)), ("distance", "DIST", 3, 0.084, (0.0, 1.0)),
         ("width", "WIDTH", 3, 0.062, (0.0, 1.0))]
    j = [("in", "IN", "in_v", "in", 1.6, 0.034), ("az_cv", "AZ CV", "az_cv", "in", 4.4, 0.034),
         ("out_l", "L", "out_l", "out", 1.6, 0.016), ("out_r", "R", "out_r", "out", 4.4, 0.016)]
    return module("panner", "Interaural panner", 6, _law("panner_law", ["pan"]), k, j,
                  note="A mono signal placed by azimuth (constant power), distance and width into L and R.")


MODULES = {"voice": voice, "lfo": lfo, "quantizer": quantizer, "panner": panner}


def case(hp=ROW_HP):
    """The 19-inch 3U case: its rack ears, two cheeks, the top and bottom rails, and the bus board on the
    back with a 16-pin socket every 8 HP; its row's left edge at x = 0, the panels' bottom edge at y = 0,
    their backs at z = 0."""
    identity = "modular-case"
    m = _machine(identity, "Modular case", f"A 19-inch 3U case holding one {hp} HP row of Eurorack-format "
                                           "modules on its two rails, over a 16-pin power bus.")
    w = hp * HP
    depth = 0.11
    for side, x in (("left", -0.004), ("right", w + 0.004)):
        m.parts.append(_box(f"{identity}.cheek_{side}", (x, 0.5 * PANEL_H, -0.5 * depth),
                            (0.004, 0.5 * PANEL_H + 0.002, 0.5 * depth), "aluminium", hull="wrapper"))
        ear_x = x + (-1 if side == "left" else 1) * 0.0158
        m.parts.append(_box(f"{identity}.ear_{side}", (ear_x, 0.5 * PANEL_H, 0.001),
                            (0.0118, 0.5 * PANEL_H + 0.002, 0.001), "aluminium", hull="rack-ear",
                            rack={"units": 3}))
    for name, y in (("bottom", 0.5 * RAIL_H), ("top", PANEL_H - 0.5 * RAIL_H)):
        m.parts.append(_box(f"{identity}.rail_{name}", (0.5 * w, y, -0.004), (0.5 * w, 0.5 * RAIL_H, 0.004),
                            "aluminium", role="structure", rail={"thread": "M3", "sliding_nuts": True}))
    m.parts.append(_box(f"{identity}.floor", (0.5 * w, -0.001, -0.5 * depth), (0.5 * w, 0.001, 0.5 * depth),
                        "aluminium", hull="bottom-pan"))
    bus = _box(f"{identity}.bus_board", (0.5 * w, 0.5 * PANEL_H, -depth + 0.004),
               (0.5 * w - 0.004, 0.025, 0.0008), "fr4-laminate", role="circuit-board",
               bus={"rails": {"+12V": 1.2, "-12V": 0.6, "+5V": 0.5}})
    m.parts.append(bus)
    for k in range(hp // 8):
        m.parts.append(_box(f"{identity}.bus_socket_{k + 1}", (HP * (8 * k + 4), 0.5 * PANEL_H, -depth + 0.0088),
                            (0.0104, 0.0045, 0.004), "black-nylon", role="connector", connector="IDC-16",
                            connector_gender="female"))
    return m


#: a patch cable's plug from its tip to the end of its strain relief (connector_bin.phone_plug, 3.5 mm)
PLUG_REACH = 0.0140 + 1.6 * 0.020
#: where a seated plug's tip sits behind the jack's tip contact
PLUG_SEAT = 0.0140
CORD_RADIUS = 0.0016
PATCH_COLOURS = ("red", "yellow", "blue", "green", "orange", "violet", "white", "black")


def patch_cable(identity, a, b, *, colour="red", slack_fraction=0.35, boxes=()):
    """A 3.5 mm mono patch cable from jack contact `a` to `b` (port records, role phone-tip): a moulded TS plug
    at each end in the jack, the cord hung between them as bench_cables hangs a BNC's. Its run `connects` the
    two contacts, so bench_laws joins the sockets' columns."""
    import bench_cables
    from machines import Machine, MachineLine
    ends, parts = [], []
    for name, port in (("a", a), ("b", b)):
        if port.get("port_role", port.get("role")) != "phone-tip":
            raise ValueError(f"{identity}: end {name} is not a 3.5 mm jack's tip ({port.get('identity')})")
        at = np.asarray(port["position"], np.float64)
        out = np.asarray(port["direction"], np.float64)
        out = out / np.linalg.norm(out)
        plug = cbin.phone_plug(f"{identity}.plug_{name}", at - out * PLUG_SEAT, out, size="3.5mm", poles=2,
                               handle=f"cable-band-{colour}")
        plug[0].attributes["connected_to"] = port["identity"]
        parts += plug
        ends.append(at + out * (PLUG_REACH - PLUG_SEAT))
    route = bench_cables._through(ends, (), slack_fraction=slack_fraction, samples=32, floor_y=-1.0, boxes=boxes)
    run = MachineLine(f"{identity}.run", f"{identity}.plug_a", f"{identity}.plug_b", constraint="flexible-cable",
                      radius=CORD_RADIUS, circuit_identity=identity, material=f"cable-band-{colour}",
                      attributes={"waypoints": [list(p) for p in route],
                                  "cable_length_m": bench_cables.route_length_m(route), "cable": "3.5 mm patch",
                                  "transport_domain": "signal-electrical", "routed": True,
                                  "connects": [a["identity"], b["identity"]]})
    return Machine(identity, "3.5 mm patch cable", power="passive", medium="electrical", parts=parts, lines=[run],
                   note="A mono 3.5 mm patch cable, moulded plugs, its cord hung between two jacks.")


#: the default row, left to right
ROW = ("voice", "voice", "quantizer", "lfo", "panner", "panner")
#: the default patch: (from module index, jack, to module index, jack) - LFO 1 steps through the quantizer into
#: voice 1's pitch, LFO 2 swings panner 1, voice 1 into panner 1, the quantizer's TRIG gates voice 1, LFO 3
#: into voice 2's pitch and voice 2 into panner 2
PATCH = ((4, "out_1", 3, "in"), (3, "out", 1, "pitch_in"), (3, "trig", 1, "gate_in"), (1, "out", 5, "in"),
         (4, "out_2", 5, "az_cv"), (4, "out_3", 2, "pitch_in"), (2, "out", 6, "in"))


def modular_case(row=ROW, patch=PATCH):
    """The case with `row`'s modules screwed to its rails left to right (each panel's back on the rails' face),
    the rest of the row blank; `patch` [(from, jack, to, jack)] (modules counted from 1) cabled in 3.5 mm
    patch cables."""
    used = 0
    placements = [Placement("case", case(), (0.0, 0.0, 0.0))]
    for i, kind in enumerate(row):
        m = MODULES[kind]()
        hp = m.document["eurorack"]["hp"]
        placements.append(Placement(f"m{i + 1}_{kind}", m, ((used + 0.5 * hp) * HP, 0.0, 0.0)))
        used += hp
    if used > ROW_HP:
        raise ValueError(f"the row takes {used} HP; the case holds {ROW_HP}")
    if ROW_HP - used:
        blank = _machine("modular-blank", "Blank panel", "A blank Eurorack panel closing the row's empty HP.")
        w = (ROW_HP - used) * HP - CLEAR
        blank.parts.append(_box("modular-blank.panel", (0.0, 0.5 * PANEL_H, 0.5 * PANEL_T),
                                (0.5 * w, 0.5 * PANEL_H, 0.5 * PANEL_T), "aluminium", hull="blank-panel"))
        placements.append(Placement("blank", blank, ((used + 0.5 * (ROW_HP - used)) * HP, 0.0, 0.0)))
    doc = compose(placements)
    if patch:
        ports = {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}
        name = {i + 1: f"m{i + 1}_{kind}/modular-{kind}" for i, kind in enumerate(row)}
        cables = []
        for k, (fa, ja, fb, jb) in enumerate(patch):
            a, b = ports[f"{name[fa]}.{ja}.tip"], ports[f"{name[fb]}.{jb}.tip"]
            cables.append(Placement(f"patch_{k + 1}", patch_cable(
                f"patch_{k + 1}", a, b, colour=PATCH_COLOURS[k % len(PATCH_COLOURS)]), (0.0, 0.0, 0.0)))
        doc = compose([*placements, *cables])
    doc.update(identity="modular-case-row", label="Modular case")
    return AssembledMachine("modular-case-row", "Modular case",
                            f"A 3U modular case: {', '.join(row)} ({used} of {ROW_HP} HP).", doc)


MODULAR_PARTS = {**{f"modular-{k}": f for k, f in MODULES.items()}, "modular-case": modular_case}
