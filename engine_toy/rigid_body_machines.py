"""Rigid-Body & Creature Simulation Machine Rack: six Fabricator-built units,
each generated from one `program` definition so what is drawn on every board
is strictly what runs on its Nodus table (`build_chips.cpp`).

Imitates `holodeck_machines.py` 1-to-1:
  - `rig-dt-system`:       DT System LLVM handler (ONLY Python chip, `own_thread=True`, STController + Turing LLVM creature physics)
  - `rig-linkage`:         Machine Sim 4-bar + hydraulic shove linkage (compiled Turing LLVM law + `field_poses`)
  - `rig-nn-policy`:       Certified native NN Machine (compiled Turing LLVM residual policy, `own_thread=True`)
  - `rig-local-geometry`:  Local 3x3 heightfield + obstacle clearance over LC-simplex fibers (compiled Turing LLVM law)
  - `rig-supervisor`:      Bout sequencer + rack & walk-up pedestal buttons (compiled Turing LLVM law)
  - `rig-mains`:           Real 5-breaker mains distribution plugged into floor outlet (compiled Turing LLVM law)
  - `rig-displays`:        Passive 7-segment & lamp driver (`field_poses`) powered by each unit's real supply voltage
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import numpy as np

import automation
import board_from_pcb
import board_layout
import connector_bin as cbin
import lab_instrument as lab
import learning_rack
import led_parts
import manufacture
import office_store
import pcb
import print_labels
import rigid_body_dt as dt_mod
import rigid_body_laws as laws
import segment_display
import synth_rack_parts as rack
import timing_card
from connector_bin import lc_adapter

DEPTH, CRYSTAL_HZ = learning_rack.DEPTH, 16_000_000

DT_SYS = "rig-dt-system"
LINKAGE = "rig-linkage"
NN_POLICY = "rig-nn-policy"
LOCAL_GEOM = "rig-local-geometry"
SUPERVISOR = "rig-supervisor"
MAINS_UNIT = "rig-mains"
DISPLAYS = "rig-displays"


@dataclass(frozen=True)
class In:
    fields: tuple
    copper: bool = False


@dataclass(frozen=True)
class Out:
    fields: tuple
    copper: bool = False


@dataclass(frozen=True)
class Volts:
    field: str


@dataclass(frozen=True)
class Law:
    name: str
    keeps: dict = field(default_factory=dict)
    reads: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Python:
    source: str
    takes: tuple = ()
    keeps: tuple = ()
    gives: tuple = ()


@dataclass(frozen=True)
class Row:
    name: str
    reads: tuple = ()
    ins: tuple = ()
    outs: tuple = ()


@dataclass(frozen=True)
class Knob:
    field: str
    label: str
    value: float
    low: float
    high: float
    step: float


@dataclass(frozen=True)
class Button:
    field: str
    label: str
    colour: str
    lamp: str


@dataclass(frozen=True)
class Gauge:
    field: str
    label: str
    colour: str
    digits: int = 3


@dataclass(frozen=True)
class Unit:
    name: str
    label: str
    note: str
    units: int
    rated_w: float
    program: tuple
    panel: tuple = ()
    wired: tuple = ()
    own_thread: bool = False
    passive: bool = False


UNITS = (
    Unit(
        MAINS_UNIT, "RIG MAINS", "60 A MAIN, 4 BRANCH BREAKERS", 4, 15.0,
        (
            Volts("line_v"),
            In(("dt_a", "link_a", "nn_a"), copper=True),
            Law("rig_mains", {f"{n}_next": n for n in ("closed", "tripped", "heat")}),
            Out(("branch_v", "leg_volts"), copper=True),
        ),
        (
            *(Button(f"{b}_press", lbl, "red" if b == "main" else "amber", f"{b}_on")
              for b, lbl in zip(laws.BREAKERS, ("MAIN", "DT SYS", "LINK", "NN", "GEOM"), strict=True)),
            Gauge("rig_a", "AMPS", "red"),
            Gauge("leg_volts", "VOLTS", "green"),
        ),
    ),
    Unit(
        LINKAGE, "LINKAGE KINEMATICS", "MACHINE SIM 4-BAR + HYDRAULIC SHOVE", 4, 85.0,
        (
            In(("shove_cmd",)),
            In(("branch_v",), copper=True),
            Law("rig_linkage", {"stroke_next": "stroke", "vel_next": "vel"}),
            Out(("link_a",), copper=True),
            Row("field_poses", ("link_poses",), outs=("poses_out",)),
        ),
        (
            Knob("link_gain", "GAIN", 1.0, 0.2, 2.0, 0.1),
            Gauge("pressure_bar", "BAR", "green"),
            Gauge("stroke_mm", "MM", "blue"),
        ),
    ),
    Unit(
        DT_SYS, "DT SYSTEM", "MANAGED-DT LLVM CREATURE & RIGID BODY", 3, 90.0,
        (
            In(("local_geom", "policy_action", "shove_cmd", "reset_cmd")),
            In(("branch_v",), copper=True),
            Python(
                "rigid_body_dt:dt_step",
                ("local_geom", "policy_action", "shove_cmd", "reset_cmd",
                 "dt_window", "dt_max_step", "branch_v", "origin", "elapsed"),
                (),
                ("body_state", "body_poses", "tether_mesh", "dt_ms", "upright_pct", "dt_a"),
            ),
            Out(("body_state",)),
            Out(("dt_a",), copper=True),
            Row("field_poses", ("body_poses",), outs=("poses_out",)),
            Row("field_mesh", ("tether_mesh",), outs=("tether_mesh_update",)),
        ),
        (
            Knob("dt_window", "WINDOW", 0.016, 0.004, 0.032, 0.002),
            Knob("dt_max_step", "MAX DT", 0.004, 0.001, 0.016, 0.001),
            Gauge("dt_ms", "DT MS", "green"),
            Gauge("upright_pct", "UP %", "blue"),
        ),
        own_thread=False,
    ),
    Unit(
        NN_POLICY, "NN POLICY CARRIER", "CERTIFIED LLVM RESIDUAL POLICY", 3, 65.0,
        (
            In(("body_state", "local_geom", "nn_en")),
            In(("branch_v",), copper=True),
            Law("rig_nn_policy"),
            Out(("policy_action",)),
            Out(("nn_a",), copper=True),
        ),
        (
            Knob("nn_gain", "NN GAIN", 1.0, 0.0, 2.0, 0.1),
            Gauge("value_est", "VALUE", "green"),
        ),
        own_thread=True,
    ),
    Unit(
        LOCAL_GEOM, "LOCAL GEOMETRY", "3X3 GROUND & CLEARANCE FIBER TAP", 2, 25.0,
        (
            In(("body_state", "occupant")),
            Law("rig_local_geometry"),
            Out(("local_geom",)),
        ),
        (
            Gauge("clear_x", "CLR M", "blue"),
        ),
    ),
    Unit(
        SUPERVISOR, "ARENA SUPERVISOR", "BOUT SEQUENCER & PEDESTAL CONTROLS", 3, 30.0,
        (
            Law("rig_supervisor", {
                "auto_next": "auto_on", "nn_next": "nn_on",
                "timer_next": "timer", "bout_next": "bout", "pulse_next": "pulse_rem",
            }),
            Out(("shove_cmd", "reset_cmd", "nn_on")),
        ),
        (
            Knob("shove_mag", "MAG", 0.55, 0.1, 1.2, 0.05),
            Knob("shove_ang", "ANG", 0.35, -3.14, 3.14, 0.15),
            Button("shove_press", "SHOVE", "red", "shove_lamp"),
            Button("reset_press", "RESET", "amber", "reset_cmd"),
            Button("auto_press", "AUTO", "green", "auto_on"),
            Button("nn_press", "NN ON", "blue", "nn_on"),
            Gauge("bout", "BOUT", "blue"),
        ),
        wired=("ped_shove", "ped_reset", "ped_auto"),
    ),
)

BY_NAME = {unit.name: unit for unit in UNITS}

SHOWN = tuple(
    (unit.name, c.field if isinstance(c, Gauge) else c.lamp, c.colour, isinstance(c, Gauge))
    for gauges in (True, False)
    for unit in UNITS
    for c in unit.panel
    if isinstance(c, (Gauge, Button)) and isinstance(c, Gauge) == gauges
)
LIT = tuple(dict.fromkeys(name for name, *_ in SHOWN))
_short = lambda name: name.removeprefix("rig-").replace("-", "_")  # noqa: E731

FACES = Unit(
    DISPLAYS, "DISPLAYS", "", 0, 0.0,
    (
        *(Volts(f"{_short(name)}_v") for name in LIT),
        In(tuple(f"{_short(name)}_{field}" for name, field, *_ in SHOWN)),
        Law(
            "rig_displays",
            {"since_next": "since", "held_next": "held"},
            reads={
                **{f"n{k}": f"{_short(name)}_{field}" for k, (name, field, *_) in enumerate(SHOWN)},
                **{f"v{k}": f"{_short(name)}_v" for k, name in enumerate(LIT)},
            },
        ),
        Row("field_poses", ("glass_poses",), outs=("glass",)),
    ),
    passive=True,
)

# Pedestal buttons mirror supervisor lamps: shove_lamp, reset_cmd, auto_on
PEDESTAL_BUTTONS = (
    ("ped_shove", "SHOVE", "red", "shove_lamp"),
    ("ped_reset", "RESET", "amber", "reset_cmd"),
    ("ped_auto", "AUTO", "green", "auto_on"),
)

LAMPS = (
    *((f"{unit.name}.lamp_{c.field}", c.lamp, unit.name) for unit in UNITS for c in unit.panel if isinstance(c, Button)),
    *((f"rig-pedestal.lamp_{field}", lamp, SUPERVISOR) for field, _, _, lamp in PEDESTAL_BUTTONS),
)
STROKES = tuple(
    f"{name}.{field}_digit_{d}_{letter}"
    for name, field, _, gauge in SHOWN
    if gauge
    for d in range(laws.DIGITS)
    for letter in "abcdefg"
)
GLASS = (*STROKES, *(part for part, *_ in LAMPS))
POINTERS = tuple(f"{unit.name}.pointer_{c.field}" for unit in UNITS for c in unit.panel if isinstance(c, Knob))

assert sum(1 for *_, g in SHOWN if g) == laws.GAUGES, (sum(1 for *_, g in SHOWN if g), laws.GAUGES)
assert len(LAMPS) == laws.LAMPS, (len(LAMPS), laws.LAMPS)
assert len(SHOWN) == laws.VALUES, (len(SHOWN), laws.VALUES)
assert len(LIT) == laws.UNITS_LIT, (len(LIT), laws.UNITS_LIT)

WALKER, RASTER, MAINS = "walker", "raster", "mains.load"
DESK = "desk"

CABLES = tuple((*c, "newest")[:3] for c in (
    # Real mains supply & branch power feedback
    (MAINS, f"{MAINS_UNIT}.line_v", "packet:8"),
    (f"{MAINS_UNIT}.branch_v", f"{DT_SYS}.branch_v"),
    (f"{MAINS_UNIT}.branch_v", f"{LINKAGE}.branch_v"),
    (f"{MAINS_UNIT}.branch_v", f"{NN_POLICY}.branch_v"),
    (f"{DT_SYS}.dt_a", f"{MAINS_UNIT}.dt_a"),
    (f"{LINKAGE}.link_a", f"{MAINS_UNIT}.link_a"),
    (f"{NN_POLICY}.nn_a", f"{MAINS_UNIT}.nn_a"),
    # Supervisor -> DT System, Linkage, NN Policy
    (f"{SUPERVISOR}.shove_cmd", f"{DT_SYS}.shove_cmd"),
    (f"{SUPERVISOR}.shove_cmd", f"{LINKAGE}.shove_cmd"),
    (f"{SUPERVISOR}.reset_cmd", f"{DT_SYS}.reset_cmd"),
    (f"{SUPERVISOR}.nn_on", f"{NN_POLICY}.nn_en"),
    # Closed-loop LC-simplex fiber geometry & NN policy loop!
    (f"{WALKER}.occupant", f"{LOCAL_GEOM}.occupant"),
    (f"{DT_SYS}.body_state", f"{LOCAL_GEOM}.body_state"),
    (f"{DT_SYS}.body_state", f"{NN_POLICY}.body_state"),
    (f"{LOCAL_GEOM}.local_geom", f"{DT_SYS}.local_geom"),
    (f"{LOCAL_GEOM}.local_geom", f"{NN_POLICY}.local_geom"),
    (f"{NN_POLICY}.policy_action", f"{DT_SYS}.policy_action"),
    # Live pose & deformable mesh outputs -> Walker + Phong Raster (port 28)!
    (f"{LINKAGE}.poses_out", f"{WALKER}.edits", "poses"),
    (f"{DT_SYS}.poses_out", f"{WALKER}.edits", "poses"),
    (f"{DT_SYS}.tether_mesh_update", f"{RASTER}.mesh"),
))

FACE_CABLES = (
    *((f"{name}.{field}", f"{DISPLAYS}.{_short(name)}_{field}", "newest") for name, field, *_ in SHOWN),
    *((f"{name}.volts", f"{DISPLAYS}.{_short(name)}_v", "packet:8") for name in LIT),
    (f"{DISPLAYS}.poses_out", f"{WALKER}.edits", "poses"),
)

SHAPES = {
    "local_geom": (1, 16),
    "policy_action": (1, 8),
    "shove_cmd": (1, 4),
    "reset_cmd": (1, 1),
    "branch_v": (laws.N_BRANCHES, 1),
    "origin": (1, 3),
    "body_state": (1, 16),
    "body_poses": (laws.N_BODY_REGIONS, 16),
    "tether_mesh": (dt_mod.TETHER_VERTS, 6),
    "dt_ms": (1, 1),
    "upright_pct": (1, 1),
    "dt_a": (1, 1),
}

COPPER = {f"{unit.name}.{n}" for unit in UNITS for step in unit.program if isinstance(step, Out) and step.copper for n in step.fields}
RACKED = tuple(
    c for c in CABLES
    if c[0] not in COPPER
    and not any(end.partition(".")[0] in (WALKER, RASTER, "mains", DESK) for end in c[:2])
)


def sockets(unit, out):
    count = sum(c[0] == f"{unit.name}.{out}" for c in CABLES)
    return [out + (f"_{k + 1}" if k else "") for k in range(max(count, 1))]


def _made(unit):
    out = set()
    for step in unit.program:
        if isinstance(step, In):
            out |= set(step.fields)
        elif isinstance(step, Volts):
            out.add(step.field)
        elif isinstance(step, Law):
            out |= {step.keeps.get(n, n) for n in laws.LAWS[step.name][2]}
        elif isinstance(step, Python):
            out |= {*step.gives, *step.keeps}
    return out | {c.field for c in unit.panel if isinstance(c, (Knob, Button))} | {*unit.wired}


def shapes(unit):
    out = {"elapsed": (1, 1)}
    for step in unit.program:
        if isinstance(step, Law):
            _, takes, gives = laws.LAWS[step.name]
            out |= {step.reads.get(n, n): s for n, s in {**takes, **gives}.items() if n not in step.keeps and f"{n}_next" not in step.keeps}
            out |= {kept: gives[n] for n, kept in step.keeps.items() if kept not in out}
        elif isinstance(step, Python):
            out |= {n: SHAPES.get(n, (1, 1)) for n in (*step.takes, *step.keeps, *step.gives) if n not in out}
        elif isinstance(step, Row):
            for n in step.reads:
                out.setdefault(n, SHAPES.get(n, (1, 1)))
        elif isinstance(step, Volts):
            out.setdefault(step.field, (1, 1))
        elif isinstance(step, In):
            for n in step.fields:
                if n in SHAPES:
                    out[n] = SHAPES[n]
    return out


def circuit(unit):
    """Build the unit's physical PCB (`pcb.Machine`) strictly from its `program`."""
    sizes = {n: int(np.prod(s)) for n, s in shapes(unit).items()}
    link = pcb.TENSOR_HANDLE

    def signal(name):
        n = sizes[name]
        return pcb.Signal("f64", frame=n, rate_hz=laws.RATE * n, meaning="chip field")

    chips, connectors, writers, readers = [], [], {}, []
    pressed = {**{c.field: "panel-control" for c in unit.panel if isinstance(c, (Knob, Button))},
               **{n: "terminal-block" for n in unit.wired}}
    if pressed:
        chips.append(pcb.Chip("panel", "nodus", tuple(pcb.Pin(n, "state", signal(n)) for n in pressed), source="board_controls"))
        writers |= {n: "panel" for n in pressed}
        connectors += [pcb.Connector(n, f"panel.{n}", kind=kind) for n, kind in pressed.items()]

    counts = {}
    for step in unit.program:
        copper = isinstance(step, Volts) or isinstance(step, (In, Out)) and step.copper
        base = (
            "sense" if copper and not isinstance(step, Out)
            else {Out: "contacts" if copper else "sender", In: "receiver"}.get(type(step))
            or (step.name if isinstance(step, (Law, Row)) else step.source.partition(":")[2])
        )
        counts[base] = counts.get(base, 0) + 1
        name = base + (str(counts[base]) if counts[base] > 1 else "")
        if copper:
            fields = (step.field,) if isinstance(step, Volts) else step.fields
            takes, gives = (fields, ()) if isinstance(step, Out) else ((), fields)
            kind, source = "nodus", "field_tensors"
            pins = [pcb.Pin(n, "in" if takes else "out", signal(n)) for n in fields] + [
                pcb.Pin(f"{n}_terminal", "out" if takes else "in", signal(n)) for n in fields
            ]
            connectors += [
                pcb.Connector(n, f"{name}.{n}_terminal", kind="terminal-block")
                for n in fields if n not in ("dt_a", "link_a", "nn_a")
            ]
        elif isinstance(step, In):
            pins = [pcb.Pin(f"{n}_fibre", "in", link) for n in step.fields] + [pcb.Pin(n, "out", signal(n)) for n in step.fields]
            takes, gives, kind, source = (), step.fields, "nodus", "field_tensors"
            connectors += [pcb.Connector(n, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.fields]
        elif isinstance(step, Out):
            pins = [pcb.Pin(n, "in", signal(n)) for n in step.fields] + [pcb.Pin(f"{n}_fibre", "out", link) for n in step.fields]
            takes, gives, kind, source = step.fields, (), "nodus", "field_tensors"
            connectors += [pcb.Connector(sock, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.fields for sock in sockets(unit, n)]
        elif isinstance(step, Law):
            _, reads, writes = laws.LAWS[step.name]
            kept = tuple(dict.fromkeys(step.keeps.values()))
            takes = tuple(n for n in reads if n not in kept and (n in writers or n in _made(unit)))
            gives = (*(n for n in writes if n not in step.keeps), *kept)
            pins = [pcb.Pin(n, "in", signal(n)) for n in takes] + [pcb.Pin(n, "state" if n in kept else "out", signal(n)) for n in gives]
            kind, source = "sympy", f"rigid_body_laws:{step.name.removeprefix('rig_').upper()}_SOURCE"
        elif isinstance(step, Python):
            takes, gives, kind, source = step.takes, (*step.gives, *step.keeps), "python", step.source
            pins = [pcb.Pin(n, "in", signal(n)) for n in step.takes] + [pcb.Pin(n, "state" if n in step.keeps else "out", signal(n)) for n in gives]
        else:
            takes, gives, kind, source = step.reads, (), "nodus", step.name
            pins = (
                [pcb.Pin(n, "in", signal(n)) for n in step.reads]
                + [pcb.Pin(f"{n}_fibre", "in", link) for n in step.ins]
                + [pcb.Pin(f"{n}_fibre", "out", link) for n in step.outs]
            )
            connectors += [pcb.Connector(n, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.ins]
            connectors += [pcb.Connector(sock, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.outs for sock in sockets(unit, n)]
        chips.append(pcb.Chip(name, kind, tuple(pins), source=source))
        readers += [(n, name) for n in takes if n != "elapsed"]
        for n in gives:
            writers.setdefault(n, name)

    shown = [(f, g) for uname, f, _, g in SHOWN if uname == unit.name]
    if shown:
        glass = sum(7 * laws.DIGITS if g else 1 for _, g in shown)
        chips.append(pcb.Chip(
            "display_driver", "sympy",
            (*(pcb.Pin(n, "in", signal(n)) for n, _ in shown),
             pcb.Pin("glass", "out", pcb.Signal("f64", frame=glass, rate_hz=laws.RATE * glass, meaning="segment and lamp drive"))),
            source="rigid_body_laws:DISPLAYS_SOURCE",
        ))
        readers += [(n, "display_driver") for n, _ in shown]

    traces = {}
    for n, chip in readers:
        if writers.get(n) and writers[n] != chip:
            traces.setdefault(n, []).append(f"{chip}.{n}")
    return pcb.Machine(
        unit.name,
        [pcb.Board("main", chips, [pcb.Trace(f"{writers[n]}.{n}", tuple(r)) for n, r in traces.items()])],
        connectors,
    )


def machine(unit):
    """Build the physical 19-inch rack unit chassis, panel controls, gauges, LC fibers,
    Fabricator-routed PCB, 16 MHz timing card, servos, and prebuilt power drop-in."""
    design = circuit(unit)
    m, (_, y), face = rack.rack_chassis(unit.name, unit.label, unit.note, units=unit.units, depth=DEPTH, rated_w=unit.rated_w)
    top = y + 0.5 * unit.units * lab.RACK_U - 0.014

    def words(name, text, x, at, size=0.0034, behind=False):
        z, side = (-DEPTH - 0.001, -1.0) if behind else (face + 0.001, 1.0)
        m.parts.append(print_labels.decal(f"{unit.name}.{name}", text, (x, at, z), (side, 0.0, 0.0), (0.0, 0.0, side), size, ink="pad-black"))

    words("title", unit.label, -0.175, top, 0.0048)
    contacts = {c.name: c for c in design.connectors if c.kind == "panel-control"}
    controls = [c for c in unit.panel if not isinstance(c, Gauge)]
    for k, c in enumerate(controls):
        x, at = -0.150 + 0.062 * k, y - 0.008
        if len(controls) > 4:
            x, at = -0.150 + 0.062 * (k % 4), y + 0.026 - 0.054 * (k // 4)
        spec = {"setting": c.field, "law_column": c.field, "control_label": c.label}
        if isinstance(c, Knob):
            parts, lines = lab.knob(unit.name, c.field, x, at, face, {
                **spec, "control_role": c.field, "control_step": c.step, "control_multiplicative": False,
            })
            contact = parts[0]
        else:
            parts, lines = led_parts.lit_button(
                unit.name, c.field, x, at, face, c.colour,
                {**spec, "control_role": "momentary"}, {"column": c.lamp, "threshold": 0.5},
            )
            parts[1].material = led_parts.DARK[parts[1].material]
            contact = parts[1]
        m.parts += parts
        m.lines += lines
        contacts[c.field].part = contact.identity
        words(f"{c.field}_label", c.label, x - 0.020, at - 0.021)

    for k, c in enumerate(g for g in unit.panel if isinstance(g, Gauge)):
        at = y + (0.026 - 0.052 * k if len(unit.panel) - len(controls) > 1 else 0.004)
        m.parts += segment_display.window(f"{unit.name}.{c.field}_window", (0.145, at), (0.046, 0.017), face)
        m.parts += segment_display.field(
            unit.name, c.field, "8" * c.digits,
            0.145 - 0.5 * (c.digits - 1) * (segment_display.WIDTH + 0.30) * 0.018, at, face,
            height=0.018, colour=c.colour, column=c.field, fmt=f"{{:0{c.digits}d}}", label=c.label,
        )
        words(f"{c.field}_label", c.label, 0.145, at + 0.0245)

    fibres = [c for c in design.connectors if c.kind == "lc-simplex"]
    for k, c in enumerate(fibres):
        rows = 1 + (len(fibres) > 8)
        parts = lc_adapter(
            f"{unit.name}.{c.name}",
            (-0.172 + min(0.036, 0.29 / max(1, -(-len(fibres) // rows))) * (k // rows),
             y + (0.018 - 0.036 * (k % 2)) * (rows - 1), -DEPTH),
            (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), duplex=False, caps=False,
        )
        c.part = parts[1].identity
        parts[1].attributes.update(compute_fiber_owner=unit.name, compute_fiber_port=c.name)
        m.parts += parts

    for k, c in enumerate(c for c in design.connectors if c.kind == "terminal-block"):
        name = f"{unit.name}.{c.name}_block"
        m.parts.append(cbin._box(name, (-0.12 + 0.11 * k, y - 0.030, -DEPTH - 0.012), (0.045, 0.014, 0.012),
                                 np.eye(3), "black_matte_paint", role="terminal-block", terminal=c.name))
        c.part = name
        words(f"{c.name}_words", c.name.replace("_", " ").upper(), -0.12 + 0.11 * k, y - 0.012, behind=True)

    routed = board_from_pcb.lay_out(design, "main")
    if routed.unrouted:
        raise ValueError(f"{unit.name} has unrouted copper: {routed.unrouted}")
    wide, deep = routed.design.width * 0.001, routed.design.height * 0.001
    board = board_layout.board_mesh(routed, f"{unit.name}.main", (-0.5 * wide, 0.012, -0.5 * DEPTH - 0.5 * deep),
                                    (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    board[0].attributes.update(
        role="circuit-board", pcb_machine=asdict(design),
        fab_revision=board_layout.fabrication_key(board_layout.fabrication_files(routed)),
    )
    m.parts += board

    clock = timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True)
    card = board_layout.board_mesh(timing_card.layout(clock), f"{unit.name}.timing", (-0.120, y + 0.006, -0.200),
                                   (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    card[0].attributes.update(pcb_machine=asdict(clock))
    m.parts += card
    automation.fit(m)
    return office_store.prebuilt_dropin(m)


IDENTITY, RACK_UNITS = "rigid-body-rack", 22


def _cords(doc):
    from types import SimpleNamespace
    from house_compute import _rack_fiber_cords

    fifos = []
    for writer, reader, kind in RACKED:
        unit, _, out = writer.partition(".")
        leaving = [c[1] for c in CABLES if c[0] == writer]
        fifos.append(SimpleNamespace(
            writer=f"{unit}.{sockets(BY_NAME[unit], out)[leaving.index(reader)]}",
            reader=reader,
            slots=8 if kind == "every" else 1,
            keep=int(kind != "every"),
        ))
    return [_rack_fiber_cords(doc, fifos, identity="rig_links", title="Rigid-Body optical links", contract="compute_fifo")]


def rack_of_units():
    import crt_bench

    return crt_bench.racked_bench(
        IDENTITY, "Rigid-Body & Creature Sim Rack",
        "DT System LLVM handler, Machine Sim linkage kinematics, certified NN policy, local geometry & mains.",
        RACK_UNITS, [[(unit.name, machine(unit))] for unit in UNITS], [],
        rack_style="open", keep_order=True, mau=True, binder=False, remote_wall=True, extras=_cords,
    )


@dataclass(frozen=True)
class Site:
    origin: tuple
    link_poses: tuple
    body_poses: tuple
    tether: tuple
    glass: tuple = ()


def constants(law: str, site: Site):
    return {
        "rig_supervisor": laws.supervisor_constants,
        "rig_local_geometry": lambda: laws.local_geometry_constants(site.origin),
        "rig_nn_policy": laws.nn_policy_constants,
        "rig_linkage": lambda: laws.linkage_constants(site.origin),
        "rig_mains": laws.mains_constants,
        "rig_displays": lambda: laws.displays_constants(
            [(k, LIT.index(name)) for k, (name, _, _, gauge) in enumerate(SHOWN) if gauge],
            [(next(k for k, (owner, field, *_) in enumerate(SHOWN) if (owner, field) == (name, lamp)), LIT.index(name))
             for _, lamp, name in LAMPS],
        ),
    }[law]()


def starts(unit: Unit, site: Site):
    out = {c.field: c.value for c in unit.panel if isinstance(c, Knob)}
    if unit.name == MAINS_UNIT:
        out["closed"] = np.ones(len(laws.BREAKERS))
    elif unit.name == SUPERVISOR:
        out |= {"auto_on": 1.0, "nn_on": 1.0}
    elif unit.name == DT_SYS:
        out |= {
            "origin": np.asarray(site.origin, dtype=np.float64),
            "branch_v": np.full((laws.N_BRANCHES, 1), 120.0),
            "local_geom": np.array([[*(site.origin[1] + laws.STAGE_H for _ in range(9)), 0.0, 1.0, 0.0, 2.0, 2.0, 3.0, site.origin[1] + laws.STAGE_H]]),
            "body_state": np.array([[site.origin[0], site.origin[1] + laws.STAGE_H + 0.9, site.origin[2], 0, 0, 0, 1.0, 0, 4.0, 4.0, site.origin[0], site.origin[1] + laws.STAGE_H + 1.2, site.origin[2], 0, 2.0, 2.0]]),
            "body_poses": np.tile(np.eye(4).ravel(), (laws.N_BODY_REGIONS, 1)),
            "tether_mesh": np.zeros((dt_mod.TETHER_VERTS, 6)),
        }
    elif unit.name == LOCAL_GEOM:
        out["body_state"] = np.array([[site.origin[0], site.origin[1] + laws.STAGE_H + 0.9, site.origin[2], 0, 0, 0, 1.0, 0, 4.0, 4.0, site.origin[0], site.origin[1] + laws.STAGE_H + 1.2, site.origin[2], 0, 2.0, 2.0]])
    elif unit.name == NN_POLICY:
        out["nn_en"] = 1.0
    return out


def unrun(nodes):
    """Verify every chip on every drawn board has a running row in its table."""
    steps_of = {name: [*unit.program, *(FACES.program if name in LIT else ())] for name, unit in BY_NAME.items()}

    def runs(program, chip):
        module, _, name = chip["source"].partition(":")
        if chip["kind"] == "sympy":
            source = getattr(__import__(module), name)
            return any(isinstance(s, Law) and laws.LAWS[s.name][0] == source for s in program)
        if chip["kind"] == "python":
            return any(isinstance(s, Python) and s.source == chip["source"] for s in program)
        kinds = {"field_tensors": (In, Out, Volts), "board_controls": (object,)}
        return any(isinstance(s, kinds.get(chip["source"], ())) or isinstance(s, Row) and s.name == chip["source"] for s in program)

    found = []
    for n in nodes:
        design = n.get("pcb_machine")
        if not design or design["name"] == timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True).name or not any(b["chips"] for b in design["boards"]):
            continue
        program = steps_of.get(design["name"])
        if program is None:
            continue
        found += [f"{n['identity']}: {chip['name']}" for board in design["boards"] for chip in board["chips"] if not runs(program, chip)]
    return found


def program_file(unit: Unit, site: Site, products: dict[str, str], folder: Path) -> str:
    """Emit `<unit>.program.txt` + `<unit>.program.f64` for `nodus/tools/house_build/build_chips.cpp`."""
    fields = {n: int(np.prod(s)) for n, s in shapes(unit).items()}
    values, rows, made = starts(unit, site), [], _made(unit)
    chips = {} if unit.passive else {c.source: name for name, c in circuit(unit).chips().items() if c.kind == "python"}

    for step in unit.program:
        if isinstance(step, (In, Out)):
            rows.append(" ".join(("in" if isinstance(step, In) else "out", *step.fields)))
        elif isinstance(step, Volts):
            rows.append(f"message {step.field} 8 0")
        elif isinstance(step, Law):
            _, takes, gives = laws.LAWS[step.name]
            rom, bind = constants(step.name, site), {}
            for n in rom.keys() - made:
                fields.pop(n, None)
            for n, shape in takes.items():
                kept = [f for given, f in step.keeps.items() if given == f"{n}_next"]
                bind[n] = step.reads.get(n, kept[0] if kept else n)
                if n in rom:
                    bind[n] = f"{step.name.removeprefix('rig_')}_{n}"
                    fields[bind[n]] = int(np.prod(shape))
                    values[bind[n]] = rom[n]
                elif n != "elapsed" and bind[n] not in made and n not in values:
                    raise ValueError(f"Nothing on {unit.name} gives {step.name} its {n}")
            bind |= {n: step.keeps.get(n, n) for n in gives}
            rows.append(f'law "{products[step.name]}" ' + " ".join(f"{c} {f}" for c, f in bind.items()))
        elif isinstance(step, Python):
            rows.append(f'python "chips/chip.{unit.name}.{chips[step.source]}.pyrow"')
        elif step.name == "field_poses":
            if step.reads == ("glass_poses",):
                pose_list = site.glass
            elif step.reads == ("body_poses",):
                pose_list = site.body_poses
            else:
                pose_list = site.link_poses
            rows.append(" ".join(("poses", *step.reads, *map(str, pose_list))))
        elif step.name == "field_mesh":
            rows.append(" ".join(map(str, ("mesh", *step.reads, *site.tether))))

    given = {n for row in rows if row.startswith("out ") for n in row.split()[1:]}
    if shown := [n for n in dict.fromkeys(f for uname, f, *_ in SHOWN if uname == unit.name) if n not in given]:
        rows.append(" ".join(("out", *shown)))

    numbers, lines = [], ["thread"] * unit.own_thread + ["passive"] * unit.passive
    for name, count in fields.items():
        lines.append(f"field {name} {count}")
        if name in values:
            val = np.asarray(values[name], np.float64).ravel()
            if len(val) != count:
                raise ValueError(f"{unit.name}.{name} is {count} numbers, not {len(val)}")
            lines.append(f"value {name} {sum(map(len, numbers))} {count}")
            numbers.append(val)
    if unknown := values.keys() - fields.keys():
        raise ValueError(f"{unit.name} has no {sorted(unknown)}")

    path = folder / "chips" / f"{unit.name}.program.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([*lines, *rows]) + "\n", encoding="utf-8")
    (np.concatenate(numbers) if numbers else np.zeros(0)).astype("<f8").tofile(path.with_suffix(".f64"))
    return path.relative_to(folder).as_posix()


def fabricate(folder):
    """Build every board of the rack through the real existing house fabricator and assert exact `fab_revision` match."""
    import network
    import rest_chip
    from fab_process import FabBus
    from fabricator import fabricator_rack
    from server_os import Server

    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({
        name: {"nodes": [n for n in nodes if n["identity"].startswith(name + "/")]}
        for name, *_ in network.FABRICATOR
    })
    clock = timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True)
    boards = {
        "timing-card": timing_card.layout(clock),
        **{unit.name: board_from_pcb.lay_out(circuit(unit), "main") for unit in UNITS},
    }
    records = {}
    for name, routed in boards.items():
        bus = FabBus()
        server = Server(manifests, bus)
        order, short = server.fabricate(routed)
        if short:
            raise RuntimeError(f"The fabricator has no stock for {name}: {short}")
        for _ in range(4000):
            server.tick(15.0)
            if order.state in ("done", "failed"):
                break
        if order.state != "done" or not bus.finished_outputs:
            raise RuntimeError(f"The fabricator left {name} {order.state}")
        (made,) = bus.finished_outputs.values()
        key = board_layout.fabrication_key(board_layout.fabrication_files(routed))
        if made.fabrication_key != key:
            raise RuntimeError(f"The fabricator made another board than {name}: {made.fabrication_key} != {key}")
        records[name] = {"key": key, "soldered": sorted(made.soldered)}
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "fabricated-boards.json").write_text(json.dumps(records, indent=1), encoding="utf-8")
    return records


manufacture.declare_catalogue(
    "rigid-body-rack", tuple(BY_NAME),
    make="Studio", version="1", lot="rigid-body-chassis-1", batch="0",
    made_by=manufacture.FABRICATOR["assembler"],
)
