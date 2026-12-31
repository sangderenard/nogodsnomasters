"""The two-sided display panel: one lit glass core between two screens, for walls, ceilings and anything it can be cast to.

The core is electroreactive glass of the white kind: a film between two panes that is clear while its alternating supply holds
it, and goes milky of itself without. Bars of lamps shine into its edges. What the film scatters comes out of both faces, so
its opacity is what turns the lamps into a glow (display_panel_law). A screen lies over each face, lit by that glow, with a DVI
input of its own.
The screens, the lamps and the glass have their own mains inlets, supplies and drives, so any of them can fail alone:

    no screen supply    the core's glow
    no lamp supply      a ghost of the picture in the milky glass, by the room's own light
    no glass supply     the picture, bright at its rim and fading to the middle
    none at all         a white wall

`panel(size)` is the reference copy. `SCALES` says what may be made larger and in what steps, `FIXED` what never changes with
the size, and `CASTS` the surfaces a flexible cast of the same layers may take instead of the flat one.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

import board_from_pcb
import board_layout
import cooling_parts
import lab_instrument
import pcb
import print_labels
import timing_card
from blueprint_machine import FRAME_DESCRIPTOR
from connector_bin import _box, _lathe, _tube, dvi_d_panel, lc_adapter
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine

IDENTITY = "display-panel"
BAR = 0.5                          # a bar of lamps, and the step a side grows by
RIM = 0.060                        # the frame's depth in from the screens' edge
CRYSTAL_HZ = 16_000_000
THICK = 0.140                      # over both screens
X, Y, Z = np.eye(3)
LAYERS = (                         # from the middle out, on either side: name, from, to, material
    ("film", 0.0, 0.0004, "electroreactive-film"), ("pane", 0.0004, 0.0104, "clear-glass"), ("backing", 0.0560, 0.0660, "clear-glass"),
    ("screen", 0.0660, 0.0700, "electroreactive-film"))        # with nothing on it, a screen looks like the core behind it


@dataclass(frozen=True)
class Axis:
    """A length that may be chosen: its least and most, its step, and what is repeated along it."""
    name: str
    low_m: float
    high_m: float
    step_m: float
    repeats: str


@dataclass(frozen=True)
class Cast:
    """A surface of the panel that a flexible cast may give another shape: the layers it is made of and how tightly it bends."""
    name: str
    layers: tuple
    least_radius_m: float
    material: str
    keeps: str


SCALES = (Axis("width", 3 * BAR, 5.0, BAR, "a lamp bar at the top and the bottom; supply modules"), Axis("height", 2 * BAR, 4.0, BAR, "a lamp bar at each side; supply modules"))
FIXED = ("thickness and layers", "lamp bar", "frame section", "control, timing and standby boards", "supply module", "DVI, control and mains connectors")
CASTS = (
    Cast("core", ("pane", "film", "pane"), 0.60, "clear silicone cast round the film", "its edges flat against the lamp bars"),
    Cast("front", ("backing", "screen"), 0.35, "clear silicone cast over a flexible screen", "its rim on the frame"),
    Cast("back", ("backing", "screen"), 0.35, "clear silicone cast over a flexible screen", "its rim on the frame"),
)

# ----------------------------------------------------------------------------------------------------------- the circuits
RATE = 60.0
#: name, label, volts, the catalogue's kind of supply (cooling_parts.POWER_KINDS), and its load in watts for a width and a height
BAR_W, SCREEN_W_M2, FILM_W_M2 = 25.0, 20.0, 5.0
SUPPLIES = (("screen", "SCREENS", 24.0, "smps", lambda w, h: 2 * w * h * SCREEN_W_M2),
            ("lamp", "LAMPS", 48.0, "smps", lambda w, h: 2 * round(w / BAR + h / BAR) * BAR_W),
            ("glass", "GLASS", 65.0, "toroid", lambda w, h: w * h * FILM_W_M2))        # the film wants plain alternating current


def modules(kind, watts, room):
    """The supply's modules: the catalogue's largest that stands in `room` metres, as many as carry the load; one of the
    least size that will do where one is enough."""
    fits = [size for size in cooling_parts.POWER_KINDS[kind] if size[3] <= room]
    need = watts * cooling_parts.VA_HEADROOM
    one = next((size for size in fits if size[0] >= need), None)
    return (one, 1) if one else (fits[-1], int(np.ceil(need / fits[-1][0])))


def _value(meaning, lanes=1):
    return pcb.Signal("f64", lanes, 1, RATE, meaning)


def circuit(identity=IDENTITY):
    """The bay's four boards. Each supply has a board of its own; the controller's law reads what each really gives."""
    volts = {name: _value("supply present") for name, *_ in SUPPLIES}
    supplies = [pcb.Board(f"{name}_supply", [pcb.Chip(f"{name}_supply", "sympy", (
        pcb.Pin("mains", "in", _value("mains present")), pcb.Pin("on", "state", volts[name])), source="display_panel_law:SUPPLY_SOURCE")]) for name, *_ in SUPPLIES]
    controller = pcb.Board("controller", [
        pcb.Chip("receiver", "nodus", (pcb.Pin("drive_fibre", "in", pcb.TENSOR_HANDLE), pcb.Pin("drive", "out", _value("front, back, lamp and glass drive", 4))),
                 source="field_tensors"),
        pcb.Chip("panel_law", "sympy", (
            *(pcb.Pin(f"{name}_supply", "in", volts[name]) for name, *_ in SUPPLIES),
            pcb.Pin("drive", "in", _value("front, back, lamp and glass drive", 4)),
            pcb.Pin("haze", "state", _value("film haze")), pcb.Pin("lamps", "state", _value("lamp current")),
            pcb.Pin("glow", "out", _value("core middle, edge and white; front and back", 5))), source="display_panel_law:PANEL_SOURCE"),
        pcb.Chip("sender", "nodus", (pcb.Pin("glow", "in", _value("core middle, edge and white; front and back", 5)), pcb.Pin("report_fibre", "out", pcb.TENSOR_HANDLE)),
                 source="field_tensors"),
        pcb.Chip("front_video", "nodus", (pcb.Pin("video", "in", FRAME_DESCRIPTOR),), source="port_split"),
        pcb.Chip("back_video", "nodus", (pcb.Pin("video", "in", FRAME_DESCRIPTOR),), source="port_split"),
    ], [pcb.Trace("receiver.drive", ("panel_law.drive",)), pcb.Trace("panel_law.glow", ("sender.glow",))])
    connectors = [pcb.Connector("front", "front_video.video", kind="dvi-d"), pcb.Connector("back", "back_video.video", kind="dvi-d"),
                  pcb.Connector("drive", "receiver.drive_fibre", kind="lc-simplex"), pcb.Connector("report", "sender.report_fibre", kind="lc-simplex")]
    leads = [pcb.Ribbon(f"{name}_lead", f"{name}_supply", "controller", 4, carries={f"{name}_supply.on": 2}, ground=(1, 4), kind="harness",
                        fixed={3: f"+{volts_dc:g}V"}) for name, _, volts_dc, *_ in SUPPLIES]
    controller.traces += [pcb.Trace(f"{name}_supply.on", (f"panel_law.{name}_supply",)) for name, *_ in SUPPLIES]
    return pcb.Machine(identity, [controller, *supplies], connectors, ribbons=leads)


# -------------------------------------------------------------------------------------------------------------- the panel
def _module(identity, x, floor, kind, wide, tall, high):
    """What stands on one supply module's board: a wound ring, or a switching supply's transformer, heatsink, capacitor and fuse."""
    top, middle = floor + 0.0008, x + wide / 2
    if kind == "toroid":
        r = wide / 2
        return [_lathe(f"{identity}_ring", (middle, top, 0.0), Y, [(0.0, 0.28 * r), (0.0, 0.85 * r), (0.15 * high, r), (0.85 * high, r), (high, 0.85 * r),
                                                                   (high, 0.28 * r)], "copper", role="transformer", segments=36),
                _lathe(f"{identity}_bolt", (middle, top, 0.0), Y, [(0.0, 0.0035), (high + 0.002, 0.0035)], "steel-plate", role="power-dress", segments=12)]
    return [_box(f"{identity}_transformer", (middle - 0.10 * wide, top + 0.45 * high, 0.0), (0.14 * wide, 0.45 * high, 0.22 * tall), (X, Y, Z),
                 "blackened_steel", role="transformer"),
            _box(f"{identity}_heatsink", (middle + 0.20 * wide, top + high / 2, 0.0), (0.004, high / 2, 0.40 * tall), (X, Y, Z), "aluminium", role="heatsink"),
            _lathe(f"{identity}_capacitor", (middle - 0.38 * wide, top, 0.20 * tall), Y, [(0.0, 0.006), (0.8 * high, 0.006), (0.84 * high, 0.005)],
                   "black_matte_paint", role="power-dress", segments=16),
            _lathe(f"{identity}_fuse", (middle + 0.38 * wide, top + 0.004, -0.25 * tall), Z, [(0.0, 0.0025), (0.020, 0.0025)], "clear-glass",
                   role="power-dress", segments=12)]


def panel(width=2.0, height=1.5, identity=IDENTITY, *, sealed=False, apart=0.0):
    """The panel, its middle at the origin, its front along +z. The electronics bay is in the bottom rail, and its
    connectors look down out of it. `sealed`: closed for good, so what lies on its boards is left to the reference copy.
    `apart`: the screens stand this far off the frame, to see into it."""
    for axis, length in zip(SCALES, (width, height)):
        if not axis.low_m <= length <= axis.high_m or abs(length / axis.step_m - round(length / axis.step_m)) > 1e-9:
            raise ValueError(f"A panel's {axis.name} is {axis.low_m} to {axis.high_m} m in steps of {axis.step_m} m, not {length}")
    m = _machine(identity, "Two-sided display panel", "A lit glass core between two screens; screens, lamps and glass each have a supply of their own.")
    at = lambda name: f"{identity}.{name}"          # noqa: E731
    w, h, deep = width / 2, height / 2, LAYERS[2][1]
    box = lambda name, low, high, material, role, **more: m.parts.append(_box(  # noqa: E731
        at(name), (np.asarray(low) + high) / 2, (np.asarray(high, float) - low) / 2, (X, Y, Z), material, role=role, **more))
    # the frame: four rails between the screens, the bottom one open below for the bay
    wall = 0.003
    box("rail_top", (-w, h - wall, -deep), (w, h, deep), "aluminium", "panel-frame",
        panel_scales=[asdict(axis) for axis in SCALES], panel_fixed=list(FIXED), panel_casts=[asdict(cast) for cast in CASTS])
    box("rail_left", (-w, -h, -deep), (-w + wall, h - wall, deep), "aluminium", "panel-frame")
    box("rail_right", (w - wall, -h, -deep), (w, h - wall, deep), "aluminium", "panel-frame")
    box("bay_floor", (-w + wall, -h, -deep), (w - wall, -h + wall, deep), "aluminium", "panel-frame")
    box("bay_roof", (-w + RIM, -h + RIM - wall, -deep), (w - RIM, -h + RIM, deep), "aluminium", "panel-frame")
    # the core, and over each face of the panel a screen under its cover glass
    for name, low, high, material in LAYERS:
        rim = RIM + 0.012 if name in ("film", "pane") else 0.0
        for side, s in (("front", 1.0), ("back", -1.0)):
            if name == "film" and s < 0:
                continue
            off = apart * (name in ("backing", "screen"))
            z = sorted((s * (low + off), s * (high + off))) if name != "film" else (-high, high)
            box(f"{side}_{name}", (-w + rim, -h + rim, z[0]), (w - rim, h - rim, z[1]), material,
                {"film": "electroreactive-film", "pane": "core-glass", "screen": "display-screen", "backing": "screen-glass"}[name],
                **({"cast": "core"} if name in ("film", "pane") else {"cast": side}))
    # a lamp bar every BAR along each edge, its lens against the core
    for edge, along, across, length, reach in (("top", X, Y, width, h), ("bottom", X, -Y, width, h), ("left", Y, -X, height, w), ("right", Y, X, height, w)):
        count = round(length / BAR)
        for k in range(count):
            low, high = (max(-length / 2 + k * BAR, -length / 2 + RIM) + 0.004, min(-length / 2 + (k + 1) * BAR, length / 2 - RIM) - 0.004)
            middle, half = (low + high) / 2, (high - low) / 2
            for name, off, thick, deep_z, material, role in (("heatsink", RIM - 0.010, 0.006, 0.030, "black_anodize", "lamp-heatsink"),
                                                             ("lens", RIM + 0.002, 0.004, 0.012, "lamp-lens-white", "edge-lamp")):
                m.parts.append(_box(at(f"{edge}_{name}_{k + 1}"), middle * along + (reach - off) * across, (half, thick, deep_z),
                                    (along, across, np.cross(along, across)), material, role=role))
    _electronics(m, identity, width, height, -h, sealed)
    m.lines += [_contact(at(f"holds_{p.identity.rpartition('.')[2]}"), m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return m


def bay(width, height, identity):
    """A panel's electronics in a tray of their own, for a panel that is all cast: a floor's membrane has no frame to hold them."""
    m = _machine(identity, "Display panel electronics", "The boards, supplies and sockets of a cast panel, in a tray.")
    w, deep, wall = width / 2, LAYERS[2][1], 0.003
    for name, low, high in (("tray", (-w, 0.0, -deep), (w, wall, deep)), ("lid", (-w, RIM - wall, -deep), (w, RIM, deep)),
                            ("end_left", (-w, wall, -deep), (-w + wall, RIM - wall, deep)), ("end_right", (w - wall, wall, -deep), (w, RIM - wall, deep))):
        m.parts.append(_box(f"{identity}.{name}", (np.asarray(low) + high) / 2, (np.asarray(high, float) - low) / 2, (X, Y, Z), "aluminium", role="panel-frame"))
    _electronics(m, identity, width, height, 0.0, True)
    m.lines += [_contact(f"{identity}.holds_{p.identity.rpartition('.')[2]}", m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return AssembledMachine(identity, "Display panel electronics", "What a cast panel runs on.", compose(
        [Placement("panel", m, (0, 0, 0)), *_ways_in(width, height, identity, 0.0)]))


def _electronics(m, identity, width, height, down, sealed):
    """The boards and sockets of a panel of this size on a bay floor whose underside is at `down`."""
    at = lambda name: f"{identity}.{name}"          # noqa: E731
    w, h, deep = width / 2, -down, LAYERS[2][1]
    # the bay, from the left: controller, timing card, standby supply, then each supply's board with its modules after it
    design = circuit(identity)
    x, edges, floor = -w + RIM, {}, -h + 0.014
    for board in ("controller", "timing", "standby", "screen_supply", "lamp_supply", "glass_supply"):
        supply = next((row for row in SUPPLIES if row[0] == board.removesuffix("_supply")), None)
        if board == "standby":            # it runs the controller from whichever mains is alive
            va, wide, tall, high, efficiency = modules("smps", 12.0, RIM - 0.020)[0]
            m.parts.append(_box(at("power_board"), (x + wide / 2, floor, 0.0), (wide / 2, 0.0008, tall / 2), (X, Y, Z), "fr4-laminate", role="power-supply",
                                supply={"kind": "smps", "va": va, "efficiency": efficiency, "rated_w": 12.0}, fed_by=[row[0] for row in SUPPLIES],
                                power_latch=cooling_parts.power_latch(m),
                                nodus_row={"row": "power_latch", "bios": "every setup step of the machine's boards",
                                           "flow": ["power_latch", "flow_break powered=0", "flow_if boot", "<BIOS>", "flow_end"]}))
            m.parts += [] if sealed else _module(at("standby"), x, floor, "smps", wide, tall, high)
            x += wide + 0.010
            continue
        made_of = timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True) if board == "timing" else design
        routed = timing_card.layout(made_of) if board == "timing" else board_from_pcb.lay_out(design, board)
        if routed.unrouted:
            raise ValueError(f"{identity}: {board} has unrouted copper: {routed.unrouted}")
        wide, tall = routed.design.width * 0.001, routed.design.height * 0.001
        if tall > 2 * deep - 0.004:
            raise ValueError(f"{identity}: {board} is {tall:.3f} m deep, and the bay is {2 * deep:.3f} m")
        made = board_layout.board_mesh(routed, at(board), (x, floor, -0.5 * tall), X, Z)
        made[0].attributes.update(role="circuit-board", fab_revision=board_layout.fabrication_key(board_layout.fabrication_files(routed)))
        if board in ("controller", "timing"):
            made[0].attributes.update(pcb_machine=asdict(made_of))
        m.parts += made[:1] if sealed else made
        edges[board] = (x, x + wide)
        x += wide + 0.010
        if supply:
            watts = supply[4](width, height)
            (va, wide, tall, high, efficiency), count = modules(supply[3], watts, RIM - 0.020)
            for k in range(count):
                m.parts.append(_box(at(f"{board}_base_{k + 1}"), (x + wide / 2, floor, 0.0), (wide / 2, 0.0008, tall / 2), (X, Y, Z), "fr4-laminate",
                                    role="supply-module", supply={"kind": supply[3], "va": va, "efficiency": efficiency, "rated_w": watts / count,
                                                                  "volts": supply[2]}))
                m.parts += [] if sealed else _module(at(f"{board}_module_{k + 1}"), x, floor, supply[3], wide, tall, high)
                x += wide + 0.005
            x += 0.010
    if x > w - 0.02:
        raise ValueError(f"{identity}: the bay is {width} m long and what is in it needs {x + w:.2f} m")
    # its connectors, each beside what it feeds, looking down
    for k, name in enumerate(("front", "back")):
        socket = dvi_d_panel(at(name), (edges["controller"][0] + 0.03 + 0.05 * k, down, 0.0), -Y, Z)
        socket[2].attributes.update(dvi_input=name, face_normal=[0.0, -1.0, 0.0])
        next(c for c in design.connectors if c.name == name).part = socket[2].identity
        m.parts += socket
        m.parts.append(print_labels.decal(at(f"{name}_label"), name.upper(), (edges["controller"][0] + 0.018 + 0.05 * k, down - 0.0005, 0.014), X, -Y, 0.004, ink="pad-white"))
    for k, name in enumerate(("drive", "report")):
        fibre = lc_adapter(at(name), (edges["controller"][0] + 0.13 + 0.03 * k, down, 0.0), -Y, Z, duplex=False, caps=False)
        fibre[1].attributes.update(compute_fiber_owner=identity, compute_fiber_port=name, panel_fibre=name)
        next(c for c in design.connectors if c.name == name).part = fibre[1].identity
        m.parts += fibre
    for name, *_ in () if sealed else SUPPLIES:         # its lead lies over the boards, from the supply's edge to the controller's
        a, b = edges[f"{name}_supply"][0] + 0.010, edges["controller"][1] - 0.010 - 0.012 * [s[0] for s in SUPPLIES].index(name)
        lead = 0.044 + 0.003 * [s[0] for s in SUPPLIES].index(name)
        z = 0.030 - 0.012 * [s[0] for s in SUPPLIES].index(name)
        m.parts.append(_tube(at(f"{name}_lead"), [(a, -h + 0.018, z), (a, -h + lead, z), (b, -h + lead, z), (b, -h + 0.018, z)], 0.0022, "black-nylon",
                             role="board-harness"))


def mains(name, label, watts, identity):
    """One supply's own way in: an IEC inlet and its rocker."""
    m = _machine(f"{identity}-{name}-mains", f"{label.title()} mains", f"Feeds the {label.lower()} and nothing else.")
    m.parts = [_box(f"{m.identity}.plate", (-0.017, 0.0, 0.001), (0.052, 0.016, 0.001), (X, Y, Z), "steel-sheet", role="structure"),
               *lab_instrument.power_inlet(m.identity, 0.0, 0.0, 0.0, rated_w=watts),
               print_labels.decal(f"{m.identity}.label", label, (-0.060, 0.0115, -0.0005), -X, -Z, 0.004, ink="pad-white")]
    m.lines += [_contact(f"{m.identity}.holds_{p.identity.rpartition('.')[2]}", m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return m


def _ways_in(width, height, identity, down):
    """The three mains inlets in the floor of the bay."""
    face_down = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])          # what looked to -z looks down
    first = width / 2 - 0.10
    return [Placement(f"{name}_mains", mains(name, label, load(width, height), identity), (first - 0.13 * k, down, 0.0), face_down)
            for k, (name, label, _, _, load) in enumerate(SUPPLIES)]


def rated(width, height):
    """What each supply takes from the line at full work, in watts."""
    return [load(width, height) / modules(kind, load(width, height), RIM - 0.020)[0][4] for *_, kind, load in SUPPLIES]


def reference(width=2.0, height=1.5, identity=IDENTITY, **how):
    """The whole device: the panel with its three mains inlets in the floor of the bay."""
    placed = [Placement("panel", panel(width, height, identity, **how), (0, 0, 0)), *_ways_in(width, height, identity, -height / 2)]
    return AssembledMachine(identity, "Two-sided display panel", "A lit glass core between two screens, for walls, ceilings and curved casts.", compose(placed))
