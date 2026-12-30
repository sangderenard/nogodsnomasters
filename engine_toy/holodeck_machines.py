"""The holodeck's machines: seven rack units, each one board whose chips are named here once and used for everything.

A unit's `program` is the order its chips run in. The board's circuit, the front panel's contacts and the Nodus table that
runs it (`program_file`) are all made from it, so what is drawn is what runs. The laws are Turing's compiled products
(holodeck_rows), the map server and the hydraulic unit run Python, and three jobs that need the graphics card or the walker's
messages are catalogue rows of Nodus.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from functools import lru_cache

import numpy as np

import automation
import board_from_pcb
import board_layout
import holodeck_rows as laws
import lab_instrument as lab
import learning_rack
import led_parts
import office_store
import pcb
import place_server
import print_labels
import segment_display
import synth_rack_parts as rack
import timing_card
from connector_bin import dvi_d_panel, lc_adapter

DEPTH, CRYSTAL_HZ = learning_rack.DEPTH, 16_000_000
SUPERVISOR, TREADMILL, FILTER, FLOOR, PROJECTOR, HYDRAULICS, PLACE = (
    "holodeck-supervisor", "holodeck-treadmill", "holodeck-geometry-filter", "holodeck-floor", "holodeck-projector",
    "holodeck-hydraulics", "holodeck-place-server")
PANELS = "holodeck-panel-driver"


@dataclass(frozen=True)
class In:
    """Cables in, a field each: the newest message is the field, and `<field>_came` is 1 on the turn it came."""
    fields: tuple


@dataclass(frozen=True)
class Out:
    fields: tuple


@dataclass(frozen=True)
class Packet:
    """A field sent as the plain message an older machine's port takes: a byte for each number, or its float64s."""
    field: str
    numbers: int
    width: int

    @property
    def size(self):
        return self.numbers * self.width


@dataclass(frozen=True)
class Law:
    """A law of holodeck_rows. `keeps`: an output that is the next value of a field the law reads."""
    name: str
    keeps: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Python:
    source: str
    takes: tuple = ()
    keeps: tuple = ()
    gives: tuple = ()


@dataclass(frozen=True)
class Row:
    """A row of Nodus's own catalogue: the fields it reads, and the cables it has of its own."""
    name: str
    reads: tuple = ()
    ins: tuple = ()
    outs: tuple = ()


@dataclass(frozen=True)
class If:
    field: str
    then: tuple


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
    own_thread: bool = False


UNITS = (
    Unit(HYDRAULICS, "HYDRAULIC WALL LIFT", "185 BAR RELIEF / 35 BAR PILOT", 4, 85.0, (
        In(("door_order",)), Law("holodeck_door"),
        Python("holodeck_hydraulics:lift", ("door_order", "load_pa", "swept_m3", "elapsed"),
               ("openness", "temp_k", "particulate_kg", "oil_life_frac"), ("pressure_bar", "oil_c")),
        Out(("openness",)), Row("field_poses", ("poses",), outs=("poses_out",))),
        (Gauge("pressure_bar", "BAR", "green"), Gauge("oil_c", "OIL C", "blue"))),
    Unit(TREADMILL, "TREADMILL", "THE BELT AND WHERE THE PLACE STANDS", 3, 35.0, (
        In(("occupant", "support", "running", "risen")), Law("holodeck_belt", {"place_next": "place", "belt_next": "belt"}),
        Out(("place", "belt", "eye", "world"))),
        (Knob("top_speed", "TOP SPEED", 1.8, 0.0, 3.0, 0.1), Knob("centring", "CENTRING", 1.5, 0.0, 4.0, 0.1),
         Knob("briskness", "BRISKNESS", 8.0, 1.0, 20.0, 0.5), Gauge("belt_speed", "M/S", "red"))),
    Unit(PLACE, "PLACE SERVER", "SERVES ONE PLACE; OWNS NO LEVEL", 3, 40.0, (
        In(("place",)),
        Python("place_server:ask", ("place", "elapsed"), ("sent", "since"), ("near_due", "draw_due")),
        If("near_due", (Python("place_server:near", ("tiles", "sent"), (), ("near",)), Out(("near",)))),
        If("draw_due", (Python("place_server:draw", ("drawn",), ("cursor",), ("geometry",)), Out(("geometry",)))))),
    Unit(FILTER, "GEOMETRY FILTER", "THE GROUND UNDER THE ROOM", 3, 60.0, (
        In(("near", "place")), If("near_came", (Law("holodeck_filter"), Out(("area",))))), own_thread=True),
    Unit(FLOOR, "BEZIER FLOOR", "361 CUBIC PATCHES AND THEIR CONTACT", 4, 60.0, (
        In(("area", "place", "eye", "occupant", "belt", "risen")),
        Law("holodeck_floor", {"controls_next": "controls", "start_next": "start"}), Law("holodeck_contact"), Out(("support",)),
        Row("lattice_surface", ("height", "slope_x", "slope_z", "lines_x", "lines_z", "solid_at"), outs=("mesh_update", "even_grid"))),
        (Knob("lift_speed", "LIFT M/S", 3.0, 0.2, 6.0, 0.2), Knob("retract", "SINK BEHIND", 1.0, 0.0, 1.0, 0.1),
         Gauge("behind_mm", "BEHIND MM", "red"))),
    Unit(PROJECTOR, "ROOM PROJECTOR", "TEN PICTURES IN ONE", 4, 220.0, (
        Row("room_projector", ("backface", "fresnel", "seam", "shadow"),
            ("occupant_eye", "world", "floor", "levels", "geometry"), ("picture",)),),
        (Knob("backface", "BACKFACE", 0.22, 0.0, 1.0, 0.05), Knob("fresnel", "FRESNEL", 0.56, 0.0, 1.0, 0.05),
         Knob("seam", "CORNER SEAM", 1.0, 0.0, 2.0, 0.1), Knob("shadow", "SHADOW", 1.0, 0.0, 2.0, 0.1)), own_thread=True),
    Unit(PANELS, "PANEL DRIVER", "SCREENS, LAMPS AND GLASS OF SIX PANELS", 3, 45.0, (
        In(("levels", "awake")),
        Law("holodeck_panels", {f"{n}_next": f"{n}_switch" for n in ("screen", "lamp", "glass")}
            | {f"{n}_next": n for n in ("supply", "haze", "lamps")}),
        Out(("skins",))),
        (Button("screen_press", "SCREENS", "blue", "screen_switch"), Button("lamp_press", "LAMPS", "amber", "lamp_switch"),
         Button("glass_press", "GLASS", "green", "glass_switch"), Knob("hold", "GLASS HOLD", 0.5, 0.0, 1.0, 0.05))),
    Unit(SUPERVISOR, "SUPERVISOR", "SHUT THE WALL, THEN TURN THE INTERIOR ON", 3, 35.0, (
        In(("openness",)),
        Law("holodeck_sequence", {"interior_next": "interior", "wanted_next": "wanted", "clock_next": "clock"}),
        Out(("claims", "levels", "awake", "risen", "running", "door_order")),
        Packet("awake", 1, 1), Packet("resident_place", 7, 8)),
        (Button("interior_press", "INTERIOR", "green", "interior"), Button("door_press", "WALL", "red", "wanted"),
         Gauge("clock", "SECONDS", "blue"))),
)
BY_NAME = {unit.name: unit for unit in UNITS}
#: what each fibre carries: (from, its output), (to, its input), and how: a reader that falls behind gets only the `newest`,
#: or `every` message; `poses` are the walker's pose edits. The walker and the raster are the level's own, not the rack's.
WALKER, RASTER, RECEIVERS = "walker", "raster", "receivers"
CABLES = tuple((*cable, "newest")[:3] for cable in (
    (f"{HYDRAULICS}.openness", f"{SUPERVISOR}.openness"), (f"{SUPERVISOR}.door_order", f"{HYDRAULICS}.door_order"),
    (f"{SUPERVISOR}.running", f"{TREADMILL}.running"), (f"{SUPERVISOR}.risen", f"{TREADMILL}.risen"),
    (f"{SUPERVISOR}.risen", f"{FLOOR}.risen"), (f"{SUPERVISOR}.levels", f"{PANELS}.levels"), (f"{SUPERVISOR}.awake", f"{PANELS}.awake"),
    (f"{PANELS}.skins", f"{PROJECTOR}.levels"),
    (f"{TREADMILL}.place", f"{PLACE}.place"), (f"{TREADMILL}.place", f"{FILTER}.place"), (f"{TREADMILL}.place", f"{FLOOR}.place"),
    (f"{TREADMILL}.belt", f"{FLOOR}.belt"), (f"{TREADMILL}.eye", f"{FLOOR}.eye"), (f"{TREADMILL}.eye", f"{PROJECTOR}.occupant_eye"),
    (f"{TREADMILL}.world", f"{PROJECTOR}.world"), (f"{PLACE}.near", f"{FILTER}.near"), (f"{PLACE}.geometry", f"{PROJECTOR}.geometry", "every"),
    (f"{FILTER}.area", f"{FLOOR}.area"),
    (f"{FLOOR}.support", f"{TREADMILL}.support"), (f"{FLOOR}.even_grid", f"{PROJECTOR}.floor"),
    (f"{WALKER}.occupant", f"{TREADMILL}.occupant"), (f"{WALKER}.occupant", f"{FLOOR}.occupant"),
    (f"{FLOOR}.support", f"{WALKER}.confine contact"), (f"{SUPERVISOR}.claims", f"{WALKER}.confine claim"),
    (f"{SUPERVISOR}.claims", f"{RASTER}.claim"), (f"{HYDRAULICS}.poses_out", f"{WALKER}.edits", "poses"),
    # While the interior is on the Game I/O's receivers are swapped: whoever walks inside walks the body outside too.
    (f"{SUPERVISOR}.awake_packet", f"{RECEIVERS}.receivers swapped", "packet:1"),
    (f"{SUPERVISOR}.resident_place_packet", f"{WALKER}.Resident place", "packet:56"),
    (f"{FLOOR}.mesh_update", f"{RASTER}.mesh"), (f"{PROJECTOR}.picture", f"{RASTER}.panel 0"),
))
RACKED = tuple(c for c in CABLES if not any(end.partition(".")[0] in (WALKER, RASTER, RECEIVERS) for end in c[:2]))


def sockets(unit, out):
    """The unit's outlets for output `out`, one for each cable that leaves it."""
    count = sum(c[0] == f"{unit.name}.{out}" for c in CABLES)
    return [out + (f"_{k + 1}" if k else "") for k in range(max(count, 1))]


if (place_server.TILE, place_server.SIDE, place_server.REACH) != (laws.TILE, laws.TILES, laws.ROOM / 2 + laws.PATCH):
    raise ValueError("The map server's tiles are not the Geometry Filter's")


@lru_cache(maxsize=1)
def place_roms():
    """The place the holodeck shows, as its map server holds it."""
    import holodeck_world

    return place_server.roms(holodeck_world.triangles(), laws.FACES)


#: the fields no law shapes
SHAPES = {"drawn": (1, len(place_roms()["drawn"])), "tiles": (1, len(place_roms()["tiles"])), "sent": (1, 4), "near": (laws.FACES * laws.TILES ** 2 + 1, 9), "geometry": (place_server.SLICE + 1, place_server.WIDTH)}


def steps(program):
    for step in program:
        yield step
        if isinstance(step, If):
            yield from steps(step.then)


def shapes(unit):
    """Every field of the unit's table and its shape."""
    out = {"elapsed": (1, 1)}
    for step in steps(unit.program):
        if isinstance(step, Law):
            _, takes, gives = laws.LAWS[step.name]
            out |= {n: s for n, s in {**takes, **gives}.items() if n not in step.keeps}
        elif isinstance(step, Python):
            out |= {n: SHAPES.get(n, (1, 1)) for n in (*step.takes, *step.keeps, *step.gives) if n not in out}
        elif isinstance(step, Row):
            out |= {n: (1, 1) for n in step.reads if n not in out}
        elif isinstance(step, Packet):
            out.setdefault(step.field, (1, step.numbers))
        elif isinstance(step, If):
            out.setdefault(step.field, (1, 1))
        elif isinstance(step, In):
            for n in step.fields:
                if n in SHAPES:
                    out[n] = SHAPES[n]
    if unit.name == PLACE:
        out["place"] = (1, 3)
    return out


# ------------------------------------------------------------------------------------------------------------ the board
def circuit(unit):
    """The unit's main board: a chip for each step of its program, and a trace from whoever writes a field to who reads it."""
    sizes = {n: int(np.prod(s)) for n, s in shapes(unit).items()}
    link = pcb.TENSOR_HANDLE

    def signal(name):
        n = sizes[name]
        return pcb.Signal("f64", frame=n, rate_hz=laws.RATE * n, meaning="chip field")

    chips, connectors, writers, readers = [], [], {}, []
    knobs = [c for c in unit.panel if isinstance(c, (Knob, Button))]
    if knobs:
        chips.append(pcb.Chip("panel", "nodus", tuple(pcb.Pin(c.field, "state", signal(c.field)) for c in knobs), source="board_controls"))
        writers |= {c.field: "panel" for c in knobs}
        connectors += [pcb.Connector(c.field, f"panel.{c.field}", kind="panel-control") for c in knobs]
    counts = {}
    for step in steps(unit.program):
        if isinstance(step, If):
            continue
        base = {In: "receiver", Out: "sender", Packet: "packet"}.get(type(step)) or (step.name if isinstance(step, (Law, Row)) else step.source.partition(":")[2])
        counts[base] = counts.get(base, 0) + 1
        name = base + (str(counts[base]) if counts[base] > 1 else "")
        if isinstance(step, In):
            pins = [pcb.Pin(f"{n}_fibre", "in", link) for n in step.fields] + [pcb.Pin(n, "out", signal(n)) for n in step.fields]
            takes, gives, kind, source = (), step.fields, "nodus", "field_tensors"
            connectors += [pcb.Connector(n, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.fields]
        elif isinstance(step, Out):
            pins = [pcb.Pin(n, "in", signal(n)) for n in step.fields] + [pcb.Pin(f"{n}_fibre", "out", link) for n in step.fields]
            takes, gives, kind, source = step.fields, (), "nodus", "field_tensors"
            connectors += [pcb.Connector(socket, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.fields for socket in sockets(unit, n)]
        elif isinstance(step, Packet):
            socket = f"{step.field}_packet"
            pins = [pcb.Pin(step.field, "in", signal(step.field)), pcb.Pin(f"{socket}_fibre", "out", pcb.Signal("bool", frame=step.size, rate_hz=laws.RATE * step.size, meaning="message bytes"))]
            takes, gives, kind, source = (step.field,), (), "nodus", "field_tensors"
            connectors.append(pcb.Connector(socket, f"{name}.{socket}_fibre", kind="lc-simplex"))
        elif isinstance(step, Law):
            _, reads, writes = laws.LAWS[step.name]
            kept = set(step.keeps.values())
            takes = tuple(n for n in reads if n not in kept and (n in writers or n in _made(unit)))
            gives = (*(n for n in writes if n not in step.keeps), *kept)
            pins = [pcb.Pin(n, "in", signal(n)) for n in takes] + [pcb.Pin(n, "state" if n in kept else "out", signal(n)) for n in gives]
            kind, source = "sympy", f"holodeck_rows:{step.name.removeprefix('holodeck_').upper()}_SOURCE"
        elif isinstance(step, Python):
            takes, gives, kind, source = step.takes, (*step.gives, *step.keeps), "python", step.source
            pins = [pcb.Pin(n, "in", signal(n)) for n in step.takes] + [pcb.Pin(n, "state" if n in step.keeps else "out", signal(n)) for n in gives]
        else:
            takes, gives, kind, source = step.reads, (), "nodus", step.name
            pins = ([pcb.Pin(n, "in", signal(n)) for n in step.reads] + [pcb.Pin(f"{n}_fibre", "in", link) for n in step.ins]
                    + [pcb.Pin(f"{n}_fibre", "out", link) for n in step.outs])
            connectors += [pcb.Connector(n, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.ins]
            connectors += [pcb.Connector(socket, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.outs for socket in sockets(unit, n)]
        chips.append(pcb.Chip(name, kind, tuple(pins), source=source))
        readers += [(n, name) for n in takes if n != "elapsed"]
        for n in gives:
            writers.setdefault(n, name)
    if unit.name == PROJECTOR:            # and a DVI outlet for every screen, each its own part of the picture
        connectors += [pcb.Connector(name, "room_projector.picture_fibre", kind="dvi-d") for name in laws.PICTURES]
    traces = {}
    for n, chip in readers:
        if writers.get(n) and writers[n] != chip:
            traces.setdefault(n, []).append(f"{chip}.{n}")
    return pcb.Machine(unit.name, [pcb.Board("main", chips, [pcb.Trace(f"{writers[n]}.{n}", tuple(r)) for n, r in traces.items()])],
                       connectors)


def _made(unit):
    """Every field some chip of the unit writes (the rest of a law's inputs are its constants)."""
    out = set()
    for step in steps(unit.program):
        if isinstance(step, In):
            out |= set(step.fields)
        elif isinstance(step, Law):
            out |= {step.keeps.get(n, n) for n in laws.LAWS[step.name][2]}
        elif isinstance(step, Python):
            out |= {*step.gives, *step.keeps}
    return out | {c.field for c in unit.panel if isinstance(c, (Knob, Button))}


# ------------------------------------------------------------------------------------------------------------- the unit
def machine(unit):
    """The rack unit: its front panel, its fibres behind, its routed board, its timing card, its servos and its ring card."""
    design = circuit(unit)
    m, (_, y), face = rack.rack_chassis(unit.name, unit.label, unit.note, units=unit.units, depth=DEPTH, rated_w=unit.rated_w)
    top = y + 0.5 * unit.units * lab.RACK_U - 0.014

    def words(name, text, x, at, size=0.0034):
        m.parts.append(print_labels.decal(f"{unit.name}.{name}", text, (x, at, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0),
                                          size, ink="pad-white"))

    words("title", unit.label, -0.175, top, 0.0048)
    contacts = {c.name: c for c in design.connectors if c.kind == "panel-control"}
    controls = [c for c in unit.panel if not isinstance(c, Gauge)]
    for k, c in enumerate(controls):
        x, at = -0.150 + 0.062 * k, y - 0.008
        spec = {"setting": c.field, "law_column": c.field, "control_label": c.label}
        if isinstance(c, Knob):
            turn = 240.0 * (c.value - c.low) / (c.high - c.low) - 120.0
            parts, lines = lab.knob(unit.name, c.field, x, at, face, {
                **spec, "control_role": c.field, "control_sweep_deg": 240.0, "control_step": c.step / (c.high - c.low),
                "control_multiplicative": False, "control_low": c.low, "control_high": c.high}, angle_deg=turn)
            contact = parts[0]
        else:
            parts, lines = led_parts.lit_button(unit.name, c.field, x, at, face, c.colour, {**spec, "control_role": "momentary"},
                                                {"column": c.lamp, "threshold": 0.5})
            contact = parts[1]
        m.parts += parts
        m.lines += lines
        contacts[c.field].part = contact.identity
        words(f"{c.field}_label", c.label, x - 0.020, at - 0.021)
    for k, c in enumerate(g for g in unit.panel if isinstance(g, Gauge)):
        at = y + (0.026 - 0.052 * k if len(unit.panel) - len(controls) > 1 else 0.004)
        m.parts += segment_display.window(f"{unit.name}.{c.field}_window", (0.145, at), (0.046, 0.017), face)
        m.parts += segment_display.field(unit.name, c.field, "0" * c.digits, 0.118, at, face, height=0.013, colour=c.colour,
                                         column=c.field, fmt=f"{{:0{c.digits}d}}", label=c.label)
    fibres = [c for c in design.connectors if c.kind == "lc-simplex"]
    for k, c in enumerate(fibres):
        rows = 1 + (len(fibres) > 8)
        parts = lc_adapter(f"{unit.name}.{c.name}", (-0.172 + 0.036 * (k // rows), y + (0.018 - 0.036 * (k % 2)) * (rows - 1), -DEPTH),
                           (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), duplex=False, caps=False)
        c.part = parts[1].identity
        parts[1].attributes.update(compute_fiber_owner=unit.name, compute_fiber_port=c.name)
        m.parts += parts
    for k, c in enumerate(c for c in design.connectors if c.kind == "dvi-d"):
        socket = dvi_d_panel(f"{unit.name}.dvi_{k + 1}", (-0.160 + 0.055 * (k % 5), y + 0.056 - 0.112 * (k // 5), -DEPTH), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))
        c.part = socket[2].identity
        socket[2].attributes.update(screen_outlet=c.name, face_normal=[0.0, 0.0, -1.0])
        m.parts += socket
    routed = board_from_pcb.lay_out(design, "main")
    if routed.unrouted:
        raise ValueError(f"{unit.name} has unrouted copper: {routed.unrouted}")
    wide, deep = routed.design.width * 0.001, routed.design.height * 0.001
    board = board_layout.board_mesh(routed, f"{unit.name}.main", (-0.5 * wide, 0.012, -0.5 * DEPTH - 0.5 * deep), (1.0, 0.0, 0.0),
                                    (0.0, 0.0, 1.0))
    board[0].attributes.update(role="circuit-board", pcb_machine=asdict(design),
                               fab_revision=board_layout.fabrication_key(board_layout.fabrication_files(routed)))
    m.parts += board
    clock = timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True)
    card = board_layout.board_mesh(timing_card.layout(clock), f"{unit.name}.timing", (-0.120, y + 0.006, -0.200), (1.0, 0.0, 0.0),
                                   (0.0, 0.0, 1.0))
    card[0].attributes.update(pcb_machine=asdict(clock))
    m.parts += card
    automation.fit(m)
    return office_store.prebuilt_dropin(m)


# ------------------------------------------------------------------------------------------------------------- the rack
IDENTITY, RACK_UNITS = "holodeck-rack", 32


def _cords(doc):
    """The rack's fibres, socket to socket."""
    from types import SimpleNamespace

    from house_compute import _rack_fiber_cords

    used, fifos = {}, []
    for writer, reader, kind in RACKED:
        unit, _, out = writer.partition(".")
        leaving = [c[1] for c in CABLES if c[0] == writer]
        fifos.append(SimpleNamespace(writer=f"{unit}.{sockets(BY_NAME[unit], out)[leaving.index(reader)]}", reader=reader,
                                     slots=8 if kind == "every" else 1, keep=int(kind != "every")))
    return [_rack_fiber_cords(doc, fifos, identity="holodeck_links", title="Holodeck optical links", contract="compute_fifo")]


def rack_of_units():
    """The units in an open rack, heaviest lowest, each under its own name: what it hangs is what `RACKED` joins."""
    import crt_bench
    from house_resident import avatar_projector

    return crt_bench.racked_bench(IDENTITY, "Holodeck rack", "The holodeck's machines, outside the room they run.", RACK_UNITS,
                                  [*([(unit.name, machine(unit))] for unit in UNITS), [("avatar_projector", avatar_projector())]], [], rack_style="open", keep_order=True, mau=True,
                                  binder=False, remote_wall=True, extras=_cords)


def hydraulic_bay():
    """The oil the wall is lifted with: the tank, the pump on it, the valve block, the cooler and the accumulator."""
    import connector_bin as cbin
    from light_table_parts import _contact, _machine
    from room_parts import _box

    m = _machine("holodeck-hydraulic-bay", "Hydraulic power unit", "40 l of oil behind a bladder, a 28 cc pump, a 185 bar relief valve and an oil cooler.")
    part = lambda name: f"{m.identity}.{name}"          # noqa: E731
    m.parts = [
        _box(part("tank"), (0.0, 0.04, -0.34), (0.36, 0.52, 0.34), "steel-plate", role="hydraulic-tank"),
        cbin._lathe(part("pump_motor"), (0.18, 0.52, -0.10), (0.0, 1.0, 0.0), [(0.0, 0.115), (0.30, 0.115), (0.32, 0.095)], "cast-iron", role="hydraulic-pump"),
        _box(part("valve_block"), (0.05, 0.52, 0.08), (0.28, 0.72, 0.28), "aluminium", role="hydraulic-manifold"),
        _box(part("oil_cooler"), (0.02, 0.76, -0.26), (0.34, 1.18, 0.24), "black_anodize", role="hydraulic-cooler"),
        cbin._lathe(part("accumulator"), (0.18, 1.20, 0.14), (0.0, 1.0, 0.0), [(0.0, 0.075), (0.42, 0.075), (0.48, 0.045)], "steel-plate", role="hydraulic-accumulator"),
    ]
    m.lines += [_contact(part(f"holds_{p.identity.rpartition('.')[2]}"), m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return m


# ------------------------------------------------------------------------------------------------- what runs each unit
@dataclass(frozen=True)
class Site:
    """Where the room stands in a level: the middle of its floor at rest, and what the level's builder gave it."""
    origin: tuple                      # the pit's bottom under the room's middle
    door_poses: tuple                  # the wall, upper arms, lower arms, barrels, rods
    membrane: tuple                    # the floor's first vertex in the package, and how many it may use
    pictures: tuple                    # the projector's regions: (name, mode, surface, x, y, w, h, corner, across, down, into)
    picture_size: tuple
    start: tuple = (0.0, 0.0)          # where in the served place the room stands at first
    machine: int = 1
    body: tuple = (0.0, 0.0, 0.0)      # where the body outside stands at first, in the level


EVEN = 64                              # the floor's samples a side for the projector
CUBE = 512                             # pixels a side of what the eye sees around it


def constants(law, site):
    """The law's own numbers: its ROM."""
    x, y, z = site.origin
    half = laws.ROOM / 2
    return {
        "holodeck_door": lambda: laws.door_constants([x, y]),
        "holodeck_belt": lambda: {"origin": site.origin, "eye_slots": np.eye(5), "world_slots": np.eye(5)},
        "holodeck_filter": laws.filter_constants,
        "holodeck_floor": laws.floor_constants,
        "holodeck_contact": lambda: {**laws.contact_constants(site.machine), "origin": site.origin},
        "holodeck_panels": laws.panels_constants,
        "holodeck_sequence": lambda: laws.sequence_constants(site.machine, (x - half, y - 0.1, z - half), (x + half, y + laws.HEIGHT, z + half)),
    }[law]()


def starts(unit, site):
    """What the unit's fields hold when it is switched on: its knobs' places, and what a machine that has not run knows."""
    import holodeck_world

    out = {c.field: c.value for c in unit.panel if isinstance(c, Knob)}
    x, z = site.start
    y = max(0.0, float(holodeck_world.ground(np.array([x]), np.array([z]))[0]) - laws.MIDDLE)
    if unit.name in (TREADMILL, FILTER, FLOOR, PLACE):
        out["place"] = (x, y, z)
    if unit.name == PLACE:
        out |= place_roms()
    if unit.name == FLOOR:
        out["start"] = [np.floor((v - laws.ROOM / 2) / laws.PATCH) - 1 for v in (x, z)]
    if unit.name == SUPERVISOR:
        out["wanted"] = 1.0            # the wall stands open for whoever comes
        out["resident_place"] = (1, 0, 0, *site.body, 0)      # house_map.h's ResidentPlace: there, where it stands at first
    if unit.name == PANELS:            # its three switches are in, and its glass has never been held
        out |= {"screen_switch": 1.0, "lamp_switch": 1.0, "glass_switch": 1.0, "haze": np.ones(6)}
    if unit.name == HYDRAULICS:
        out |= {"temp_k": 294.15, "oil_life_frac": 1.0}
    return out


def program_file(unit, site, products, folder):
    """The unit as its table runs it (build_chips.cpp): its fields and what they start with, then its rows in order.
    `products` names each law's compiled receipt, and `folder` is the package they are all in."""
    fields = {n: int(np.prod(s)) for n, s in shapes(unit).items()}
    values, rows, made = starts(unit, site), [], _made(unit)
    chips = {c.source: name for name, c in circuit(unit).chips().items() if c.kind == "python"}

    def lay(program):
        for step in program:
            if isinstance(step, (In, Out)):
                rows.append(" ".join(("in" if isinstance(step, In) else "out", *step.fields)))
            elif isinstance(step, Packet):
                rows.append(f"packet {step.field} {step.size}")
            elif isinstance(step, If):
                rows.append(f"if {step.field}")
                lay(step.then)
                rows.append("end")
            elif isinstance(step, Law):
                _, takes, gives = laws.LAWS[step.name]
                rom, bind = constants(step.name, site), {}
                for n in rom.keys() - made:
                    fields.pop(n, None)      # a law's ROM goes under the law's own name
                for n, shape in takes.items():
                    bind[n] = n
                    if n in rom:
                        bind[n] = f"{step.name.removeprefix('holodeck_')}_{n}"
                        fields[bind[n]] = int(np.prod(shape))
                        values[bind[n]] = rom[n]
                    elif n != "elapsed" and n not in made and n not in values:
                        raise ValueError(f"Nothing on {unit.name} gives {step.name} its {n}")
                bind |= {n: step.keeps.get(n, n) for n in gives}
                rows.append(f'law "{products[step.name]}" ' + " ".join(f"{c} {f}" for c, f in bind.items()))
            elif isinstance(step, Python):
                rows.append(f'python "chips/chip.{unit.name}.{chips[step.source]}.pyrow"')
            elif step.name == "field_poses":
                rows.append(" ".join(("poses", *step.reads, *map(str, site.door_poses))))
            elif step.name == "lattice_surface":
                first, capacity = site.membrane
                half = laws.ROOM / 2
                rows.append(f"surface {first} {capacity} {laws.CORNERS} {EVEN} {-half} {-half} {half} {half} 0 -0.02 0 0 0")
            else:
                slices = len(place_roms()["drawn"]) // ((place_server.SLICE + 1) * place_server.WIDTH)
                rows.append(f'projector "chips/world.vert" "chips/world.frag" "chips/screens.frag" {place_server.SLICE} {slices} '
                            f"{laws.ROOM} {laws.HEIGHT} {laws.RISE} {EVEN} {EVEN} {CUBE} {site.picture_size[0]} {site.picture_size[1]}")
                for name, *numbers in site.pictures:
                    rows.append(f'region "{name}" ' + " ".join(f"{v:.9g}" for n in numbers for v in np.ravel(n)))

    lay(unit.program)
    numbers, lines = [], ["thread"] if unit.own_thread else []
    if any(isinstance(s, If) and s.field.endswith("_came") for s in steps(unit.program)):
        fields |= {s.field: 1 for s in steps(unit.program) if isinstance(s, If)}
    for name, count in fields.items():
        lines.append(f"field {name} {count}")
        if name in values:
            value = np.asarray(values[name], np.float64).ravel()
            if len(value) != count:
                raise ValueError(f"{unit.name}.{name} is {count} numbers, not {len(value)}")
            lines.append(f"value {name} {sum(map(len, numbers))} {count}")
            numbers.append(value)
    if unknown := values.keys() - fields.keys():
        raise ValueError(f"{unit.name} has no {sorted(unknown)}")
    path = folder / "chips" / f"{unit.name}.program.txt"
    path.write_text("\n".join([*lines, *rows]) + "\n", encoding="utf-8")
    (np.concatenate(numbers) if numbers else np.zeros(0)).astype("<f8").tofile(path.with_suffix(".f64"))
    return path.relative_to(folder).as_posix()


def fabricate(folder):
    """Every board of the rack and of the display panel made by the house's fabricator, from its fabrication files to the
    soldered board. Returns each board's record; its key is the `fab_revision` of the board drawn in the level."""
    import json
    from pathlib import Path

    import display_panel
    import network
    import rest_chip
    from fab_process import FabBus
    from fabricator import fabricator_rack
    from server_os import Server

    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({name: {"nodes": [n for n in nodes if n["identity"].startswith(name + "/")]}
                                                for name, *_ in network.FABRICATOR})
    clock = timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True)
    panel = display_panel.circuit()
    boards = {"timing-card": timing_card.layout(clock), **{unit.name: board_from_pcb.lay_out(circuit(unit), "main") for unit in UNITS},
              **{f"{panel.name}.{board.name}": board_from_pcb.lay_out(panel, board.name) for board in panel.boards}}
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
            raise RuntimeError(f"The fabricator made another board than {name}")
        records[name] = {"key": key, "soldered": sorted(made.soldered)}
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "fabricated-boards.json").write_text(json.dumps(records, indent=1), encoding="utf-8")
    return records


import manufacture  # noqa: E402

manufacture.declare_catalogue("holodeck-rack", (*BY_NAME, "holodeck-hydraulic-bay"), make="Studio", version="2", lot="holodeck-chassis-2",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])
