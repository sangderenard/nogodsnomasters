"""The holodeck's machines: eleven rack units, each one board whose chips are named here once and used for everything.

A unit's `program` is the order its chips run in. The board's circuit, the front panel's contacts and the Nodus table that
runs it (`program_file`) are all made from it, so what is drawn is what runs. The laws are Turing's compiled products
(holodeck_rows), the OS, the map server and the hydraulic unit run Python, and three jobs that need the graphics card or the walker's
messages are catalogue rows of Nodus.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from functools import lru_cache
from importlib import import_module

import numpy as np

import automation
import avatar_battery
import avatar_card
import avatar_cord
import board_from_pcb
import board_layout
import connector_bin as cbin
import display_panel
import display_panel_law
import dungeon
import dungeon_foes
import holodeck_menu
import holodeck_os
import holodeck_rows as laws
import lab_instrument as lab
import learning_rack
import led_parts
import office_store
import pcb
import map_machine
import print_labels
import segment_display
import synth_rack_parts as rack
import timing_card
from connector_bin import dvi_d_panel, lc_adapter

DEPTH, CRYSTAL_HZ = learning_rack.DEPTH, 16_000_000
SUPERVISOR, TREADMILL, FILTER, FLOOR, PROJECTOR, HYDRAULICS, PLACE = (
    "holodeck-supervisor", "holodeck-treadmill", "holodeck-geometry-filter", "holodeck-floor", "holodeck-projector",
    "holodeck-hydraulics", "holodeck-place-server")
PANELS, BREAKERS, SCREENS = "holodeck-panel-driver", "holodeck-breakers", "holodeck-panels"
DISPLAYS = "holodeck-displays"
CHARGER, PACK = "holodeck-avatar-charger", "avatar-pack"
SYSTEM, REMOTE = "holodeck-os", "holodeck-remote"
GAME, PISTOL = "holodeck-game-card", "laser-pistol"


@dataclass(frozen=True)
class In:
    """Cables in, a field each: the newest message is the field, and `<field>_came` is 1 on the turn it came. `copper`: they
    are what the board senses on its terminals, not fibres."""
    fields: tuple
    copper: bool = False


@dataclass(frozen=True)
class Out:
    fields: tuple
    copper: bool = False


@dataclass(frozen=True)
class Video:
    """The DVI receivers: the picture on their sockets, handed to their screens."""


@dataclass(frozen=True)
class Volts:
    """The line's volts on a terminal, as a floor outlet or a supply sends them."""
    field: str


@dataclass(frozen=True)
class Message:
    """A plain message of `size` bytes as an older machine sends it, as numbers in a field."""
    field: str
    size: int


@dataclass(frozen=True)
class Window:
    """The numbers of a longer tensor from number `skip` on, as many as the field holds."""
    field: str
    skip: int


@dataclass(frozen=True)
class Packet:
    """A field sent as the plain message an older machine's port takes: a byte for each number (0 or 1), its float64s,
    or with a width of 4 the whole numbers themselves."""
    field: str
    numbers: int
    width: int

    @property
    def size(self):
        return self.numbers * self.width


@dataclass(frozen=True)
class Law:
    """A law of holodeck_rows. `keeps`: an output that is the next value of a field the law reads. `reads`: an input that is
    a field of another name."""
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
    wired: tuple = ()                  # buttons that hang elsewhere, each on a pair of its own from a terminal block behind
    own_thread: bool = False
    passive: bool = False              # what it is goes on without power: its table has no switch and no latch


UNITS = (
    Unit(HYDRAULICS, "HYDRAULIC WALL LIFT", "185 BAR RELIEF / 35 BAR PILOT", 4, 85.0, (
        In(("door_order",)), Law("holodeck_door"),
        Python("holodeck_hydraulics:lift", ("door_order", "load_pa", "swept_m3", "elapsed"),
               ("openness", "temp_k", "particulate_kg", "oil_life_frac"), ("pressure_bar", "oil_c")),
        Out(("openness",)), Row("field_poses", ("poses",), outs=("poses_out",))),
        (Gauge("pressure_bar", "BAR", "green"), Gauge("oil_c", "OIL C", "blue"))),
    Unit(TREADMILL, "TREADMILL", "THE BELT AND WHERE THE PLACE STANDS", 3, 35.0, (
        In(("occupant", "support", "running", "risen", "served", "seat")), In(("branch_v",), copper=True),
        Law("holodeck_belt", {"place_next": "place", "belt_next": "belt", "shown_next": "shown"}),
        Out(("place", "belt", "eye", "world"))),
        (Knob("top_speed", "TOP SPEED", 8.0, 0.0, 12.0, 0.5), Knob("centring", "CENTRING", 3.0, 0.0, 6.0, 0.25),
         Knob("briskness", "BRISKNESS", 14.0, 1.0, 20.0, 0.5), Gauge("belt_speed", "M/S", "red"))),
    Unit(PLACE, "MAP MACHINE", "THE MAP AROUND YOU, MADE AS YOU GO", 3, 40.0, (
        In(("place", "held", "figure_poses", "served", "creature", "carried")), In(("cord",), copper=True),
        Python("map_machine:seek", ("place", "served"), ("made",), ("cell", "made_due", "ready")),
        If("made_due", (Law("dungeon_piece"),
                        Python("map_machine:keep", ("cell", "served", "piece", "piece_ground", "made"), ("pieces", "grounds"), ("slot", "lots")), Out(("lots",)))),
        Python("map_machine:ask", ("place", "elapsed", "held", "figure_poses_came", "cord_came", "creature_came", "served", "made_due", "ready"), ("sent", "since", "asked"), ("near_due", "draw_due", "slice_due")),
        If("near_due", (Python("map_machine:near", ("tiles", "level_tiles", "made", "grounds", "sent"), (), ("near",)), Out(("near", "sent")))),
        If("figure_poses_came", (Law("holodeck_double"),)),
        If("cord_came", (Law("holodeck_lead"),)),
        If("slice_due", (Python("map_machine:draw", ("drawn", "level", "pages", "pieces", "served", "figure", "lead_faces", "creature", "draw_due", "made_due", "slot"), ("cursor", "turn"), ("geometry",)), Out(("geometry",)))))),
    Unit(GAME, "GAME CARD", "WHAT LIVES IN THE DEEP, AND WHAT YOU DO ABOUT IT", 3, 45.0, (
        In(("lots", "place", "eye", "served")), In(("shot",), copper=True), Window("bag", 3),
        Python("dungeon_foes:arena", ("lots", "place", "eye", "served", "shot", "elapsed", "bite", "downed", "crowd", "evil", "rounds"),
               ("height", "scent", "at", "heard", "clock", "health", "felled", "calm"), ("corner", "player", "aim", "living", "playing")),
        Python("dungeon_foes:trapped", ("served", "bag", "people", "remote", "aim", "health", "height", "corner", "player", "elapsed"),
               ("evil", "rounds", "spare", "wait", "dark", "beat"), ("dim", "over", "hasten")), Out(("dim", "over")),
        If("playing", (Law("dungeon_foes", {"foes_next": "foes", "scent_next": "scent"}, {"elapsed": "hasten"}),
                       Python("dungeon_foes:pick", ("foes", "height", "corner", "turn"), (), ("foe", "ground")), Law("dungeon_sprite"),
                       Python("dungeon_foes:tell", ("sprite", "aim", "reach", "served", "elapsed", "evil", "rounds", "health", "spare", "player", "height", "corner"), ("turn", "glow"), ("creature",)), Out(("creature",))))),
        (Knob("crowd", "CREATURES", 4.0, 0.0, float(dungeon_foes.FOES), 1.0), Gauge("health", "HEALTH", "green"), Gauge("rounds", "SHOTS", "blue"), Gauge("felled", "FELLED", "red"))),
    Unit(SYSTEM, "HOLODECK OS", "WALK TO WHAT YOU WANT", 3, 30.0, (
        In(("awake", "place", "occupant", "bays", "over")),
        Python("holodeck_os:run", ("menu", "awake", "place", "occupant", "bays", "bays_came", "menu_press", "over", "elapsed"),
               ("serves", "facing", "ready", "unheard", "written"), ("served", "in_menu", "page_due")),
        Out(("served",)), If("page_due", (Python("holodeck_os:sheet", ("signs", "served", "facing"), (), ("sheet",)), Out(("sheet",))))),
        (Button("menu_press", "MENU", "blue", "in_menu"),)),
    Unit(FILTER, "GEOMETRY FILTER", "THE GROUND UNDER THE ROOM", 3, 60.0, (
        In(("near", "place", "holds")), If("near_came", (Law("holodeck_filter"), Out(("area", "holds"))))), own_thread=True),
    Unit(FLOOR, "BEZIER FLOOR", "361 CUBIC PATCHES AND THEIR CONTACT", 4, 60.0, (
        In(("area", "place", "eye", "occupant", "belt", "risen")), In(("branch_v",), copper=True),
        Law("holodeck_floor", {"controls_next": "controls", "start_next": "start"}), Law("holodeck_contact"), Out(("support",)),
        Out(("floor_a",), copper=True),
        Row("lattice_surface", ("height", "slope_x", "slope_z", "lines_x", "lines_z", "solid_at"), outs=("mesh_update", "even_grid"))),
        (Knob("lift_speed", "LIFT M/S", 3.0, 0.2, 6.0, 0.2), Knob("retract", "SINK BEHIND", 1.0, 0.0, 1.0, 0.1),
         Gauge("behind_mm", "BEHIND MM", "red"), Gauge("floor_a", "AMPS", "red"))),
    Unit(PROJECTOR, "ROOM PROJECTOR", "TEN PICTURES IN ONE", 4, 220.0, (
        Row("room_projector", ("backface", "fresnel", "seam", "shadow"),
            ("occupant_eye", "world", "floor", "levels", "geometry", "sheet"), ("picture",)),),
        (Knob("backface", "BACKFACE", 0.22, 0.0, 1.0, 0.05), Knob("fresnel", "FRESNEL", 0.56, 0.0, 1.0, 0.05),
         Knob("seam", "CORNER SEAM", 1.0, 0.0, 2.0, 0.1), Knob("shadow", "SHADOW", 1.0, 0.0, 2.0, 0.1)), own_thread=True),
    Unit(PANELS, "PANEL DRIVER", "SCREENS, LAMPS AND GLASS OF SEVEN PANELS", 3, 45.0, (
        In(("levels", "awake", "glow", "openness", "dim")),
        Law("holodeck_drive", {f"{n}_next": f"{n}_switch" for n in ("screen", "lamp", "glass")}),
        Out(("drive", "skins"))),
        (Button("screen_press", "SCREENS", "blue", "screen_switch"), Button("lamp_press", "LAMPS", "amber", "lamp_switch"),
         Button("glass_press", "GLASS", "green", "glass_switch"), Knob("hold", "GLASS HOLD", 0.5, 0.0, 1.0, 0.05))),
    Unit(SUPERVISOR, "SUPERVISOR", "SHUT THE WALL, THEN TURN THE INTERIOR ON", 3, 35.0, (
        In(("openness",)), In(("dock", "flash"), copper=True),
        Law("holodeck_sequence", {f"{n}_next": n for n in ("interior", "wanted", "clock", "dock_heard", "flash_heard")}),
        Out(("claims", "levels", "awake", "risen", "running", "door_order")),
        Packet("awake", 1, 1)),
        (Button("interior_press", "INTERIOR", "green", "interior"), Button("door_press", "WALL", "red", "wanted"),
         Gauge("clock", "SECONDS", "blue")), wired=("station_door",)),
    Unit(BREAKERS, "ROOM MAINS", "TWO LEGS, 125 A MAIN, 70 A FLOOR, 20 A A PANEL", 4, 15.0, (
        Volts("line_v"), In(("load_a", "floor_a", "charger_a"), copper=True),
        Law("holodeck_breakers", {f"{n}_next": n for n in ("closed", "tripped", "heat")}),
        Out(("branch_v", "leg_volts"), copper=True)),
        (*(Button(f"{b}_press", label, "red" if b == "main" else "amber", f"{b}_on") for b, label in zip(
            laws.BREAKERS, ("MAIN", "WALL +X", "WALL -X", "WALL +Z", "WALL -Z", "CEILING", "FLOOR", "STAND"), strict=True)),
         Gauge("room_a", "AMPS", "red"), Gauge("leg_volts", "VOLTS", "green"))),
    Unit(CHARGER, "AVATAR CHARGER", "48 V DOWN THE UMBILICAL; IT HOLDS THE BODY UP FIRST", 3, 25.0, (
        In(("leg_volts", "asks"), copper=True), Law("avatar_charger"), Out(("supply_a", "mains_a"), copper=True)),
        (Knob("charge_a", "CHARGE A", avatar_battery.CHARGE_A, 0.0, avatar_battery.CHARGE_MOST, 1.0), Gauge("charge_pct", "PACK %", "green"), Gauge("mains_a", "AMPS", "red"))),
)
#: The board the second body wears (avatar_pack): it watches the battery on its back and the cord in its head. It is not in the rack.
#: These take one to ten milliseconds each of the main tick's sixteen, so they are worked beside it: once a tick, each on a thread
#: of its own. What they send is heard a tick later, as what any machine sends is.
BESIDE = (GAME, PLACE, FLOOR, SCREENS, PACK)

PACKED = Unit(PACK, "AVATAR PACK", "THE BATTERY AND THE CORD", 0, 0.0, (
    In(("seat", "supply_a", "carried"), copper=True), Volts("charger_v"),
    Law("avatar_cord", {f"{n}_next": n for n in ("points", "speeds", "plugged")}),
    Law("avatar_battery", {f"{n}_next": n for n in ("soc", "last", "closed", "caught", "jerk")}), Out(("reins", "asks", "closed", "soc", "points"), copper=True),
    Law("avatar_jacket"), Row("field_mesh", ("mesh",), outs=("mesh_update",))),
    (Button("socket_press", "UNPLUG", "blue", "plugged"), Button("breaker_press", "BATTERY", "red", "closed")))
#: The remote on the wall inside (holodeck_remote): an item, with its own cell, board and button. On the wall its contacts send a press
#: down the wire, which is dead while the interior is on; in a hand its trigger sends a flash.
HANDSET = Unit(REMOTE, "HOLODECK REMOTE", "", 0, 0.0, (
    Message("fire", 56), Window("bag", 3),
    Python("holodeck_remote:send", ("fire", "fire_came", "bag", "interior_press", "crowd", "item", "room"), ("flash", "dock")),
    Out(("flash", "dock"), copper=True)),
    (Button("interior_press", "INTERIOR", "green", "flash"),))
#: The pistol on the wall beside it (laser_pistol): an item too. A shot goes by its aerial to the game card.
SIDEARM = Unit(PISTOL, "LASER PISTOL", "", 0, 0.0, (
    Message("fire", 56), Window("bag", 3),
    Python("laser_pistol:fire", ("fire", "fire_came", "bag", "crowd", "item"), ("shot",), ("shot_due",)),
    If("shot_due", (Out(("shot",), copper=True),))))
#: The panels themselves, all in one table: each law here is the program of a chip on every panel's own boards
#: (display_panel.circuit), a row of its numbers for each panel. They stand in the room, not in the rack.
WALLS = Unit(SCREENS, "PANELS", "", 0, 0.0, (
    Video(), In(("drive", "branch_v")), Law("display_feed"),
    *(Law("display_supply", {"supply_next": f"{n}_supply"}, {"mains": f"{n}_mains"}) for n in ("screen", "lamp", "glass")),
    Law("display_panel", {"haze_next": "haze", "lamps_next": "lamps"}), Out(("glow", "load_a"))), passive=True)
BY_NAME = {unit.name: unit for unit in UNITS}
#: The displays and lamped buttons on the units' faces: the LED modules on each board's panel header, all in one table, a row
#: of numbers for each digit and each lamp. A module lights by its own unit's supply, so it is dark when the unit is.
SHOWN = tuple((unit.name, c.field if isinstance(c, Gauge) else c.lamp, c.colour, isinstance(c, Gauge))
              for gauges in (True, False) for unit in UNITS for c in unit.panel if isinstance(c, (Gauge, Button)) and isinstance(c, Gauge) == gauges)
LIT = tuple(dict.fromkeys(name for name, *_ in SHOWN))
#: the knobs of every unit: whose, its field, what it starts at and a step of it. Their pointers stand by the same law
KNOBS = tuple((unit.name, c.field, c.value, c.step) for unit in UNITS for c in unit.panel if isinstance(c, Knob))
_short = lambda name: name.removeprefix("holodeck-").replace("-", "_")  # noqa: E731
FACES = Unit(DISPLAYS, "DISPLAYS", "", 0, 0.0, (
    *(Volts(f"{_short(name)}_v") for name in LIT), *(In(tuple(f"{_short(name)}_{field}" for name, field, *_ in some)) for some in (SHOWN, KNOBS)),      # a row takes 32 at most
    Law("holodeck_displays", {"since_next": "since", "held_next": "held"}, reads={**{f"n{k}": f"{_short(name)}_{field}" for k, (name, field, *_) in enumerate(SHOWN)},
                                    **{f"v{k}": f"{_short(name)}_v" for k, name in enumerate(LIT)},
                                    **{f"k{k}": f"{_short(name)}_{field}" for k, (name, field, *_) in enumerate(KNOBS)}}),
    Row("field_poses", ("glass_poses",), outs=("glass",))), passive=True)
#: the pressed buttons' lamps in the law's order, the last two at the station inside: (their part, the number each shows)
LAMPS = (*((f"{unit.name}.lamp_{c.field}", c.lamp, unit.name) for unit in UNITS for c in unit.panel if isinstance(c, Button)),
         *((f"holodeck-station.lamp_{c.field}", c.lamp, SUPERVISOR) for unit in UNITS if unit.name == SUPERVISOR for c in unit.panel if isinstance(c, Button)))
#: every stroke of every digit, then every lamp: the parts the law's poses show and hide, in its order
STROKES = tuple(f"{name}.{field}_digit_{d}_{letter}" for name, field, _, gauge in SHOWN if gauge for d in range(laws.DIGITS) for letter in "abcdefg")
GLASS = (*STROKES, *(part for part, *_ in LAMPS))
#: the knobs' pointers, in the law's order after the glass
POINTERS = tuple(f"{name}.pointer_{field}" for name, field, *_ in KNOBS)
#: what each fibre carries: (from, its output), (to, its input), and how: a reader that falls behind gets only the `newest`,
#: or `every` message; `poses` are the walker's pose edits. The walker and the raster are the level's own, not the rack's.
WALKER, RASTER, MAINS = "walker", "raster", "mains.load"
DESK = "desk"                      # what aims the hands at the buttons
CABLES = tuple((*cable, "newest")[:3] for cable in (
    (f"{HYDRAULICS}.openness", f"{SUPERVISOR}.openness"), (f"{HYDRAULICS}.openness", f"{PANELS}.openness"), (f"{SUPERVISOR}.door_order", f"{HYDRAULICS}.door_order"),
    (f"{SUPERVISOR}.running", f"{TREADMILL}.running"), (f"{SUPERVISOR}.risen", f"{TREADMILL}.risen"),
    (f"{SUPERVISOR}.risen", f"{FLOOR}.risen"), (f"{SUPERVISOR}.levels", f"{PANELS}.levels"), (f"{SUPERVISOR}.awake", f"{PANELS}.awake"),
    (f"{PANELS}.skins", f"{PROJECTOR}.levels"), (f"{PANELS}.drive", f"{SCREENS}.drive"), (f"{SCREENS}.glow", f"{PANELS}.glow"),
    (MAINS, f"{BREAKERS}.line_v", "packet:8"), (f"{BREAKERS}.branch_v", f"{SCREENS}.branch_v"), (f"{SCREENS}.load_a", f"{BREAKERS}.load_a"),
    # the floor's articulators hang on the floor bay's breaker, beside its own supplies
    (f"{BREAKERS}.branch_v", f"{FLOOR}.branch_v"), (f"{BREAKERS}.branch_v", f"{TREADMILL}.branch_v"), (f"{FLOOR}.floor_a", f"{BREAKERS}.floor_a"),
    (f"{TREADMILL}.place", f"{PLACE}.place"), (f"{TREADMILL}.place", f"{FILTER}.place"), (f"{TREADMILL}.place", f"{FLOOR}.place"),
    (f"{TREADMILL}.belt", f"{FLOOR}.belt"), (f"{TREADMILL}.eye", f"{FLOOR}.eye"), (f"{TREADMILL}.eye", f"{PROJECTOR}.occupant_eye"),
    (f"{TREADMILL}.world", f"{PROJECTOR}.world"), (f"{PLACE}.near", f"{FILTER}.near"), (f"{PLACE}.sent", f"{FILTER}.holds"), (f"{FILTER}.holds", f"{PLACE}.held"),
    # the OS chooses by where they have walked to, and lists the avatars whose machine says they are there
    (f"{SUPERVISOR}.awake", f"{SYSTEM}.awake"), (f"{TREADMILL}.place", f"{SYSTEM}.place"), (f"{WALKER}.occupant", f"{SYSTEM}.occupant"),
    (f"{avatar_card.BOARD}.bays", f"{SYSTEM}.bays"),
    ("inventory.unclaimed fire", f"{REMOTE}.fire", "queue:56"), ("inventory.belongings", f"{REMOTE}.bag"),
    (f"{REMOTE}.flash", f"{SUPERVISOR}.flash"), (f"{REMOTE}.dock", f"{SUPERVISOR}.dock"),
    # which place is served, and where the second body's eyes are in the level: with its map chosen the room stands there. That body
    # faces the way who is inside does.
    (f"{SYSTEM}.sheet", f"{PROJECTOR}.sheet"), (f"{SYSTEM}.served", f"{TREADMILL}.served"), (f"{SYSTEM}.served", f"{PLACE}.served"), (f"{avatar_card.BOARD}.seat", f"{TREADMILL}.seat"), (f"{TREADMILL}.eye", f"{avatar_card.BOARD}.lead"),
    # the cord goes by the pack's aerial, and whether the battery is on that body by fibre: they are drawn in the shown place
    (f"{PACK}.points", f"{PLACE}.cord"), (f"{avatar_card.BOARD}.carried", f"{PLACE}.carried"),
    (f"{avatar_card.BOARD}.figure_poses", f"{PLACE}.figure_poses"), (f"{PLACE}.geometry", f"{PROJECTOR}.geometry", "every"),
    (f"{FILTER}.area", f"{FLOOR}.area"),
    # the game: where its walker is and on what ground, the shots of the pistol, and the creatures it sends to be drawn
    (f"{PLACE}.lots", f"{GAME}.lots"), (f"{TREADMILL}.place", f"{GAME}.place"), (f"{TREADMILL}.eye", f"{GAME}.eye"), (f"{SYSTEM}.served", f"{GAME}.served"),
    (f"{PISTOL}.shot", f"{GAME}.shot"), ("inventory.belongings", f"{GAME}.bag"), (f"{GAME}.over", f"{SYSTEM}.over"), (f"{GAME}.dim", f"{PANELS}.dim"), (f"{GAME}.creature", f"{PLACE}.creature"),
    ("inventory.unclaimed fire", f"{PISTOL}.fire", "queue:56"), ("inventory.belongings", f"{PISTOL}.bag"),
    (f"{FLOOR}.support", f"{TREADMILL}.support"), (f"{FLOOR}.even_grid", f"{PROJECTOR}.floor"),
    (f"{WALKER}.occupant", f"{TREADMILL}.occupant"), (f"{WALKER}.occupant", f"{FLOOR}.occupant"),
    (f"{FLOOR}.support", f"{WALKER}.confine contact"), (f"{SUPERVISOR}.claims", f"{WALKER}.confine claim"),
    (f"{SUPERVISOR}.claims", f"{RASTER}.claim"), (f"{HYDRAULICS}.poses_out", f"{WALKER}.edits", "poses"),
    # While the interior is on, whoever walks inside also walks the second player's body outside (avatar_card).
    (f"{SUPERVISOR}.awake_packet", avatar_card.SWAP, "packet:1"),
    # the charger hangs on the room's first leg, and the pack on the charger, down the cord; the pack's other two go by its aerial
    (f"{BREAKERS}.leg_volts", f"{CHARGER}.leg_volts"), (f"{CHARGER}.mains_a", f"{BREAKERS}.charger_a"), (f"{CHARGER}.supply_a", f"{PACK}.supply_a"),
    (f"{CHARGER}.volts", f"{PACK}.charger_v", "packet:8"), (f"{PACK}.asks", f"{CHARGER}.asks"),
    (f"{avatar_card.BOARD}.seat", f"{PACK}.seat"), (f"{PACK}.reins", f"{avatar_card.BOARD}.reins"), (f"{PACK}.mesh_update", f"{RASTER}.mesh"),
    (f"{avatar_card.BOARD}.poses_out", f"{DESK}.moved parts", "poses"),
    # whether the battery is on its back, by the inventory's word; and what the battery's breaker and lamps show
    (f"{avatar_card.BOARD}.carried", f"{PACK}.carried"), (f"{PACK}.closed", f"{avatar_card.BOARD}.closed"), (f"{PACK}.soc", f"{avatar_card.BOARD}.soc"),
    (f"{FLOOR}.mesh_update", f"{RASTER}.mesh"), (f"{PROJECTOR}.picture", f"{SCREENS}.picture"), (f"{SCREENS}.shown", f"{RASTER}.panel 0"),
))


#: what the boards' panel headers and supplies give the displays on their faces: no fibre, and nothing on the rack's back
FACE_CABLES = (*((f"{name}.{field}", f"{DISPLAYS}.{_short(name)}_{field}", "newest") for name, field, *_ in (*SHOWN, *KNOBS)),
               *((f"{name}.volts", f"{DISPLAYS}.{_short(name)}_v", "packet:8") for name in LIT),
               (f"{DISPLAYS}.poses_out", f"{WALKER}.edits", "poses"))


def sockets(unit, out):
    """The unit's outlets for output `out`, one for each cable that leaves it, and one a panel for what goes to the panels."""
    if (unit.name, out) == (PANELS, "drive"):
        return [f"drive_{panel}" for panel in laws.PANELS]
    count = sum(c[0] == f"{unit.name}.{out}" for c in CABLES)
    return [out + (f"_{k + 1}" if k else "") for k in range(max(count, 1))]


if (map_machine.TILE, map_machine.SIDE, map_machine.REACH, map_machine.FACES) != (laws.TILE, laws.TILES, laws.ROOM / 2 + laws.PATCH, laws.FACES):
    raise ValueError("The map server's tiles are not the Geometry Filter's")


@lru_cache(maxsize=1)
def place_roms():
    """The place the holodeck shows, as its map server holds it."""
    import holodeck_world

    return map_machine.roms(holodeck_world.triangles(), laws.FACES, more=2)


def level_rom(nodes):
    """The level the machine stands in, as the body outside has it round it: the ground, whatever of it a hand works, and the largest of
    its other parts, as plain solids in their own materials' colours, as many as the Place Server's ROM takes. A cable is a thin solid
    for each straight piece of it."""
    import studio_materials

    reach, colours = 16.0, {}
    ground = np.array([[-reach, 0, -reach], [reach, 0, -reach], [reach, 0, reach], [-reach, 0, reach]])
    faces, tints = [ground], [np.array([0.40, 0.41, 0.40])]
    solids = []
    for n in nodes:
        if not n.get("in_view", True):
            continue
        at = np.asarray(n["reference_position"], float)
        if "sweep_points_m" not in n:
            solids.append((at, np.asarray(n["body_half_extent_m"], float), np.asarray(n.get("box_axes", np.eye(3)), float), n["material"], bool(n.get("control_role"))))
            continue
        path = at + np.asarray(n["sweep_points_m"], float)
        path = path[[0, *(k for k in range(1, len(path) - 1) if np.linalg.norm(np.cross(path[k] - path[k - 1], path[k + 1] - path[k])) > 1e-9), len(path) - 1]]
        for a, b in zip(path, path[1:]):
            long = np.linalg.norm(b - a)
            if long > 1e-6:
                along = (b - a) / long
                across = np.cross(along, (0.0, 0.0, 1.0) if abs(along[2]) < 0.9 else (0.0, 1.0, 0.0))
                across /= np.linalg.norm(across)
                r = n["sweep_radius_m"]
                solids.append(((a + b) / 2, np.array([long / 2, r, r]), np.stack([along, across, np.cross(along, across)]), n["material"], False))
    size = lambda s: (s[4], float(np.sum(s[1] * np.roll(s[1], 1))))          # noqa: E731
    signs = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)])
    for at, half, axes, material, _ in sorted(solids, key=size, reverse=True)[:(map_machine.LEVEL * map_machine.SLICE - 2) // 12]:
        tint = colours.setdefault(material, np.asarray(studio_materials.transport_row(material)["albedo"], float))
        for k in range(3):
            for side in (-1.0, 1.0):
                corner = np.zeros((4, 3))
                corner[:, k], corner[:, [(k + 1) % 3, (k + 2) % 3]] = side, signs
                faces.append(at + corner * half @ axes)
                tints.append(tint)
    faces = np.array(faces)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3)
    normal = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    rest = np.concatenate([normal, np.repeat(tints, 2, axis=0), np.zeros((len(faces), 1))], axis=1)
    return map_machine.slices(np.concatenate([faces, np.repeat(rest[:, None], 3, axis=1)], axis=2), map_machine.LEVEL, more=1)


def level_ground(solids):
    """The same level underfoot, for the Place Server: the flat ground, and the top and the underside of each of `solids` (low and high
    corners), which are what stops a body there."""
    lot = map_machine.LOT * map_machine.TILE
    faces = [[(-lot, 0, -lot), (-lot, 0, 3 * lot), (3 * lot, 0, -lot)]]            # one that covers it all, with no seam in it
    for (x0, y0, z0), (x1, y1, z1) in solids:
        for y, turn in ((y1, 1), (y0, -1)):
            for corners in (((x0, z0), (x0, z1), (x1, z1)), ((x0, z0), (x1, z1), (x1, z0))):
                faces.append([(x, y, z) for x, z in corners[::turn]])
    return map_machine.tiles(faces, map_machine.LEVEL_FACES, map_machine.LOT)


#: the fields no law shapes
CROWD, POCKETS = 32, 10              # whom the inventory counts, and the slots of each
SHAPES = {"place": (1, 3), "sheet": (1, 4 + holodeck_os.WIDTH * holodeck_os.HEIGHT * 4), "signs": (1, holodeck_menu.signs(holodeck_menu.read(())).size), "fire": (1, 7), "bag": (1, CROWD * (POCKETS + 1)), "room": (1, 6), "served": (1, 8), "bays": (1, 4), "menu": (1, holodeck_menu.entries(holodeck_menu.read(())).size), "pages": (1, holodeck_menu.place(holodeck_menu.read(())).size), "occupant": (1, 10),
          "level": (1, map_machine.LEVEL * (map_machine.SLICE + 1) * map_machine.WIDTH), "level_tiles": (1, 4 + map_machine.LOT ** 2 * map_machine.LEVEL_FACES * 9), "drawn": (1, len(place_roms()["drawn"])), "tiles": (1, len(place_roms()["tiles"])), "sent": (1, 4), "cell": (1, 2), "made": (1, map_machine.RING ** 2 * 3), "pieces": (1, map_machine.RING ** 2 * (map_machine.SLICE + 1) * map_machine.WIDTH),
          "grounds": (1, map_machine.RING ** 2 * map_machine.CELL ** 2), "piece": (map_machine.SLICE + 1, map_machine.WIDTH), "piece_ground": (map_machine.CELL ** 2, 1), "held": (1, 4), "holds": (1, 4), "figure_poses": (avatar_card.GAIT_POSES, 16), "near": (laws.FACES * laws.TILES ** 2 + 1, 9), "geometry": (map_machine.SLICE + 1, map_machine.WIDTH), "creature": (map_machine.SLICE + 1, map_machine.WIDTH),
          "lots": (1, map_machine.RING ** 2 * (3 + map_machine.CELL ** 2)), "shot": (1, 7), "eye": (1, 5), "at": (1, 3), "foe": (1, dungeon_foes.NUMBERS), "spare": (dungeon_foes.SPARES, 3), "aim": (1, 7), "corner": (1, 2), "player": (1, 3),
          "foes": (dungeon_foes.FOES, dungeon_foes.NUMBERS), "scent": (dungeon_foes.SPAN,) * 2, "height": (dungeon_foes.SPAN,) * 2}


def steps(program):
    for step in program:
        yield step
        if isinstance(step, If):
            yield from steps(step.then)


#: what goes by copper from a terminal block, and the cables drawn as fibres in the rack
COPPER = {f"{unit.name}.{n}" for unit in UNITS for step in steps(unit.program) if isinstance(step, Out) and step.copper for n in step.fields}
RACKED = tuple(c for c in CABLES if c[0] not in COPPER and not any(end.partition(".")[0] in (WALKER, RASTER, "mains", SCREENS, avatar_card.BOARD, PACK, REMOTE, PISTOL, "inventory", DESK) for end in c[:2]))

#: what the rack's machines have with the service cabinet's: its walker, its renderer and its Player machine. They go by one trunk.
#: (Of the inventory's word, a terminal block: that one goes by an aerial.)
TO_CABINET = tuple(c for c in CABLES if c[0] not in COPPER and (c[0].partition(".")[0] in BY_NAME) != (c[1].partition(".")[0] in BY_NAME)
                   and {c[0].partition(".")[0], c[1].partition(".")[0]} & {WALKER, RASTER, avatar_card.BOARD})


def shapes(unit):
    """Every field of the unit's table and its shape."""
    out = {"elapsed": (1, 1)}
    for step in steps(unit.program):
        if isinstance(step, Law):
            _, takes, gives = laws.LAWS[step.name]
            out |= {step.reads.get(n, n): s for n, s in {**takes, **gives}.items() if n not in step.keeps and f"{n}_next" not in step.keeps}
            out |= {kept: gives[n] for n, kept in step.keeps.items() if kept not in out}
        elif isinstance(step, Python):
            out |= {n: SHAPES.get(n, (1, 1)) for n in (*step.takes, *step.keeps, *step.gives) if n not in out}
        elif isinstance(step, Row):
            out |= {n: (1, 1) for n in step.reads if n not in out}
        elif isinstance(step, Packet):
            out.setdefault(step.field, (1, step.numbers))
        elif isinstance(step, (If, Volts)):
            out.setdefault(step.field, (1, 1))
        elif isinstance(step, (Message, Window)):
            out[step.field] = SHAPES[step.field]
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
    pressed = {**{c.field: "panel-control" for c in unit.panel if isinstance(c, (Knob, Button))}, **{n: "terminal-block" for n in unit.wired}}
    if pressed:
        chips.append(pcb.Chip("panel", "nodus", tuple(pcb.Pin(n, "state", signal(n)) for n in pressed), source="board_controls"))
        writers |= {n: "panel" for n in pressed}
        connectors += [pcb.Connector(n, f"panel.{n}", kind=kind) for n, kind in pressed.items()]
    counts = {}
    for step in steps(unit.program):
        if isinstance(step, If):
            continue
        copper = isinstance(step, Volts) or isinstance(step, (In, Out)) and step.copper
        base = "sense" if copper and not isinstance(step, Out) else {Out: "contacts" if copper else "sender", In: "receiver", Packet: "packet", Message: "receiver", Window: "receiver"}.get(type(step)) or (step.name if isinstance(step, (Law, Row)) else step.source.partition(":")[2])
        counts[base] = counts.get(base, 0) + 1
        name = base + (str(counts[base]) if counts[base] > 1 else "")
        if copper:
            fields = (step.field,) if isinstance(step, Volts) else step.fields
            takes, gives = (fields, ()) if isinstance(step, Out) else ((), fields)
            kind, source = "nodus", "field_tensors"
            pins = [pcb.Pin(n, "in" if takes else "out", signal(n)) for n in fields] + [pcb.Pin(f"{n}_terminal", "out" if takes else "in", signal(n)) for n in fields]
            # the load is sensed by transformers round the branches' own copper: it has no terminal of its own
            connectors += [pcb.Connector(n, f"{name}.{n}_terminal", kind="terminal-block") for n in fields if n not in ("load_a", "floor_a", "charger_a", "mains_a")]
        elif isinstance(step, (Message, Window)):       # by its aerial, as the inventory's word on a pack comes
            n = step.field
            pins = [pcb.Pin(f"{n}_fibre", "in", link), pcb.Pin(n, "out", signal(n))]
            takes, gives, kind, source = (), (n,), "nodus", "field_tensors"
            connectors.append(pcb.Connector(n, f"{name}.{n}_fibre", kind="terminal-block"))
        elif isinstance(step, In):
            pins = [pcb.Pin(f"{n}_fibre", "in", link) for n in step.fields] + [pcb.Pin(n, "out", signal(n)) for n in step.fields]
            takes, gives, kind, source = (), step.fields, "nodus", "field_tensors"
            connectors += [pcb.Connector(socket, f"{name}.{n}_fibre", kind="lc-simplex") for n in step.fields
                           for socket in ([f"glow_{panel}" for panel in laws.PANELS] if n == "glow" else [n])]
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
            kept = tuple(dict.fromkeys(step.keeps.values()))
            takes = tuple(n for n in reads if n not in kept and (n in writers or n in _made(unit)))
            gives = (*(n for n in writes if n not in step.keeps), *kept)
            pins = [pcb.Pin(n, "in", signal(n)) for n in takes] + [pcb.Pin(n, "state" if n in kept else "out", signal(n)) for n in gives]
            kind, source = "sympy", laws.LAWS_FROM.get(step.name) or f"holodeck_rows:{step.name.removeprefix('holodeck_').upper()}_SOURCE"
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
    shown = [(field, gauge) for name, field, _, gauge in SHOWN if name == unit.name]
    if shown:                             # what lights its face, off this board's supply: its glass hangs on the board's I/O header
        glass = sum(7 * laws.DIGITS if gauge else 1 for _, gauge in shown)
        chips.append(pcb.Chip("display_driver", "sympy", (*(pcb.Pin(n, "in", signal(n)) for n, _ in shown),
                                                          pcb.Pin("glass", "out", pcb.Signal("f64", frame=glass, rate_hz=laws.RATE * glass, meaning="segment and lamp drive"))),
                              source="holodeck_rows:DISPLAYS_SOURCE"))
        readers += [(n, "display_driver") for n, _ in shown]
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
        elif isinstance(step, Volts):
            out.add(step.field)
        elif isinstance(step, Law):
            out |= {step.keeps.get(n, n) for n in laws.LAWS[step.name][2]}
        elif isinstance(step, Python):
            out |= {*step.gives, *step.keeps}
    return out | {c.field for c in unit.panel if isinstance(c, (Knob, Button))} | {*unit.wired}


# ------------------------------------------------------------------------------------------------------------- the unit
def machine(unit):
    """The rack unit: its front panel, its fibres behind, its routed board, its timing card, its servos and its ring card."""
    design = circuit(unit)
    m, (_, y), face = rack.rack_chassis(unit.name, unit.label, unit.note, units=unit.units, depth=DEPTH, rated_w=unit.rated_w)
    top = y + 0.5 * unit.units * lab.RACK_U - 0.014

    def words(name, text, x, at, size=0.0034, behind=False):
        z, side = (-DEPTH - 0.001, -1.0) if behind else (face + 0.001, 1.0)
        m.parts.append(print_labels.decal(f"{unit.name}.{name}", text, (x, at, z), (side, 0.0, 0.0), (0.0, 0.0, side),
                                          size, ink="pad-black"))

    words("title", unit.label, -0.175, top, 0.0048)
    contacts = {c.name: c for c in design.connectors if c.kind == "panel-control"}
    controls = [c for c in unit.panel if not isinstance(c, Gauge)]
    for k, c in enumerate(controls):
        x, at = -0.150 + 0.062 * k, y - 0.008
        if len(controls) > 4:          # two lines of four, and the gauges beside them
            x, at = -0.150 + 0.062 * (k % 4), y + 0.026 - 0.054 * (k // 4)
        spec = {"setting": c.field, "law_column": c.field, "control_label": c.label}
        if isinstance(c, Knob):
            # it turns without end, as the diagnostic bench's do; what it sets keeps to what the machine can do (holodeck_rows)
            parts, lines = lab.knob(unit.name, c.field, x, at, face, {**spec, "control_role": c.field, "control_step": c.step,
                                                                      "control_multiplicative": False})
            contact = parts[0]
        else:
            parts, lines = led_parts.lit_button(unit.name, c.field, x, at, face, c.colour, {**spec, "control_role": "momentary"},
                                                {"column": c.lamp, "threshold": 0.5})
            parts[1].material = led_parts.DARK[parts[1].material]      # the cap is dark glass; its lamp is what is lit
            contact = parts[1]
        m.parts += parts
        m.lines += lines
        contacts[c.field].part = contact.identity
        words(f"{c.field}_label", c.label, x - 0.020, at - 0.021)
    for k, c in enumerate(g for g in unit.panel if isinstance(g, Gauge)):
        at = y + (0.026 - 0.052 * k if len(unit.panel) - len(controls) > 1 else 0.004)
        m.parts += segment_display.window(f"{unit.name}.{c.field}_window", (0.145, at), (0.046, 0.017), face)
        m.parts += segment_display.field(unit.name, c.field, "8" * c.digits, 0.145 - 0.5 * (c.digits - 1) * (segment_display.WIDTH + 0.30) * 0.018, at, face, height=0.018, colour=c.colour,
                                         column=c.field, fmt=f"{{:0{c.digits}d}}", label=c.label)
        words(f"{c.field}_label", c.label, 0.145, at + 0.0245)       # clear of the window's frame
    fibres = [c for c in design.connectors if c.kind == "lc-simplex"]
    for k, c in enumerate(fibres):
        rows = 1 + (len(fibres) > 8)
        parts = lc_adapter(f"{unit.name}.{c.name}", (-0.172 + min(0.036, 0.29 / -(-len(fibres) // rows)) * (k // rows), y + (0.018 - 0.036 * (k % 2)) * (rows - 1), -DEPTH),
                           (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), duplex=False, caps=False)
        c.part = parts[1].identity
        parts[1].attributes.update(compute_fiber_owner=unit.name, compute_fiber_port=c.name)
        m.parts += parts
    for k, c in enumerate(c for c in design.connectors if c.kind == "dvi-d"):
        socket = dvi_d_panel(f"{unit.name}.dvi_{k + 1}", (-0.165 + 0.055 * (k % 6), y + 0.056 - 0.112 * (k // 6), -DEPTH), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))
        c.part = socket[2].identity
        socket[2].attributes.update(screen_outlet=c.name, face_normal=[0.0, 0.0, -1.0])
        m.parts += socket
    for k, c in enumerate(c for c in design.connectors if c.kind == "terminal-block"):      # its copper: a block for each, behind
        name = f"{unit.name}.{c.name}_block"
        m.parts.append(cbin._box(name, (-0.12 + 0.11 * k, y - 0.030, -DEPTH - 0.012), (0.045, 0.014, 0.012), np.eye(3), "black_matte_paint", role="terminal-block",
                                 terminal=c.name))
        c.part = name
        words(f"{c.name}_words", c.name.replace("_", " ").upper(), -0.12 + 0.11 * k, y - 0.012, behind=True)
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
IDENTITY, RACK_UNITS = "holodeck-rack", 40
#: what is plugged into each of the rack's strips: one has ten outlets
STRIPS = (tuple(unit.name for unit in UNITS if unit.name not in (CHARGER, SYSTEM, GAME)), (CHARGER, SYSTEM, GAME))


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


def loose_boards(unit):
    """The boards of a machine that is not in the rack: its circuit, and (routed board, its name, its machine) of the main and the timing one."""
    design = circuit(unit)
    routed = board_from_pcb.lay_out(design, "main")
    if routed.unrouted:
        raise ValueError(f"The board of {unit.name} has unrouted copper: {routed.unrouted}")
    clock = timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True)
    return design, ((routed, f"{unit.name}.main", design), (timing_card.layout(clock), f"{unit.name}.timing", clock))


def rack_of_units():
    """The units in an open rack, heaviest lowest, each under its own name: what it hangs is what `RACKED` joins."""
    import crt_bench

    return crt_bench.racked_bench(IDENTITY, "Holodeck rack", "The holodeck's twelve machines, outside the room they run.", RACK_UNITS,
                                  [[(unit.name, machine(unit))] for unit in UNITS], [], rack_style="open", keep_order=True, mau=True,
                                  binder=False, remote_wall=True, extras=_cords, aux_strips=("wall",), aux_loads=dict.fromkeys(STRIPS[1], 0))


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
    glass: tuple = ()                  # the pose of each part in GLASS
    knobs: tuple = ()                  # of each of KNOBS, what holodeck_rows.knob_constants asks
    stones: tuple = ()                 # the pose of each of the labyrinth's pieces
    spots: tuple = ()                  # and of each spot of blood and mark of a bullet
    stands: tuple = (0.0, 0.0, 0.0)    # the level's floor under the room's middle
    level: object = None               # the level itself as the Place Server holds it (level_rom), and underfoot (level_ground)
    level_tiles: object = None
    seat: tuple = ()                   # the second body's eye and where it looks, at first
    plug: tuple = ()                   # where its cord leaves the post, and which way
    jacket: tuple = ()                 # the drawn cord's first vertex in the package, and how many it has
    cord_boxes: tuple = ()             # what stands on the floor that the cord lies round: low and high corners
    names: tuple = ()                  # what the avatars' cards say, bay by bay
    remote: tuple = ()                 # the remote's ROM: how many the inventory counts, its number there, the room's corners
    pistol: tuple = ()                 # the pistol's: how many the inventory counts, and its number there
    double: str = "human"              # whose body (avatar_card.BODIES) walks in the shown place


EVEN = 64                              # the floor's samples a side for the projector
CUBE = 512                             # pixels a side of what the eye sees around it


def _double(site):
    import holodeck_double
    import holodeck_world

    drawn = place_roms()["drawn"].reshape(-1, map_machine.SLICE + 1, map_machine.WIDTH)
    return holodeck_double.constants(site.double, site.stands, holodeck_world.BOX, len(drawn), drawn[0, 0, 2])


def _lead(site):
    import avatar_pack
    import holodeck_double
    import holodeck_world

    return holodeck_double.lead_constants(site.stands, holodeck_world.BOX, avatar_pack.worn_box(), avatar_pack.post_boxes(site.stands))


#: What a level brings for units of its own, beside its laws (holodeck_rows.LAWS, LAWS_FROM) and its fields' shapes (SHAPES):
#: law -> what makes its ROM from the site, and unit -> what makes the values its fields start with.
ROMS, STARTS = {}, {}


def constants(law, site):
    """The law's own numbers: its ROM."""
    if law in ROMS:
        return ROMS[law](site)
    x, y, z = site.origin
    half = laws.ROOM / 2
    return {
        "holodeck_door": lambda: laws.door_constants([x, y]),
        "holodeck_belt": lambda: {"bay": laws.floor_constants()["bay"], "origin": site.origin, "eye_slots": np.eye(5), "world_slots": np.eye(5)},
        "holodeck_double": lambda: _double(site), "holodeck_lead": lambda: _lead(site),
        "dungeon_piece": dungeon.constants, "dungeon_foes": dungeon_foes.foes_constants, "dungeon_sprite": dungeon_foes.sprite_constants,
        "holodeck_filter": laws.filter_constants,
        "holodeck_floor": laws.floor_constants,
        "holodeck_contact": lambda: {**laws.contact_constants(site.machine), "origin": site.origin},
        "holodeck_drive": laws.drive_constants,
        "holodeck_breakers": laws.breakers_constants,
        "display_feed": lambda: display_panel_law.feed_constants(np.array([display_panel.rated(*size) for size in laws.SIZES])),
        "display_supply": dict, "avatar_charger": dict, "avatar_battery": avatar_battery.constants,
        "avatar_cord": lambda: avatar_cord.constants() | {"harness": site.plug[0], "harness_out": site.plug[1]} | avatar_cord.box_constants(site.cord_boxes),
        "avatar_jacket": lambda: avatar_cord.jacket_constants() | {"harness": site.plug[0]},
        "display_panel": laws.panel_constants,
        "holodeck_displays": lambda: laws.displays_constants(
            [(k, LIT.index(name)) for k, (name, _, _, gauge) in enumerate(SHOWN) if gauge],
            [(next(k for k, (owner, field, *_) in enumerate(SHOWN) if (owner, field) == (name, lamp)), LIT.index(name)) for _, lamp, name in LAMPS],
            site.knobs or [(0.0, 0.0, 0.0, value, step) for _, _, value, step in KNOBS]),
        "holodeck_sequence": lambda: laws.sequence_constants(site.machine, (x - half, y - 0.1, z - half), (x + half, y + laws.HEIGHT, z + half)),
    }[law]()


@lru_cache(maxsize=2)
def _menu(names):
    pages = holodeck_menu.read(names)
    slices = holodeck_menu.place(pages).shape[1]
    taken = {map_machine.LEVEL + 1, map_machine.RING ** 2 + map_machine.GUESTS, 2 + len(place_roms()["drawn"]) // ((map_machine.SLICE + 1) * map_machine.WIDTH)}
    if taken & {slices + k for k in range(len(pages))}:
        raise ValueError("A page of the menu has as many slices as another place, which it then does not replace")
    return pages


def menu(site):
    """The pages of the OS's menu, with this level's avatars."""
    return _menu(tuple(site.names))


def starts(unit, site):
    """What the unit's fields hold when it is switched on: its knobs' places, and what a machine that has not run knows."""
    import holodeck_world

    out = {c.field: c.value for c in unit.panel if isinstance(c, Knob)}
    x, z = site.start
    y = max(0.0, float(holodeck_world.ground(np.array([x]), np.array([z]))[0]) - laws.MIDDLE)
    if unit.name in (TREADMILL, FILTER, FLOOR, PLACE):
        out["place"] = (x, y, z)
    if unit.name == PLACE:
        out |= place_roms() | {"level": level_rom(()) if site.level is None else site.level,
                               "level_tiles": level_ground(()) if site.level_tiles is None else site.level_tiles,
                               "pages": holodeck_menu.place(menu(site))}
    if unit.name == SYSTEM:
        out["menu"], out["signs"] = holodeck_menu.entries(menu(site)), holodeck_menu.signs(menu(site))
    if unit.name in (SYSTEM, PLACE, TREADMILL):       # the menu's first page, until the OS has said something
        out["served"] = (2.0, 1.0, *(0.0,) * 6)
    if unit.name == SYSTEM:
        out |= {"serves": 2.0, "unheard": 1e3, "written": -1.0}
    if unit.name == SUPERVISOR:        # it has heard of no press of the remote's yet
        out |= {n: -1.0 for n in ("dock", "flash", "dock_heard", "flash_heard")}
    if unit.name == REMOTE:
        out |= dict(site.remote)
    if unit.name == PISTOL:
        out |= dict(site.pistol)
    if unit.name == GAME:              # it has heard of no shot yet
        remote = dict(site.remote)
        out |= {"heard": -1.0, "health": 100.0, "served": (2.0, 1.0, *(0.0,) * 6), "rounds": float(dungeon_foes.CELLS * dungeon_foes.ROUNDS),
                "people": float(CROWD), "remote": remote["item"], "bag": np.full((1, CROWD * (POCKETS + 1)), float(remote["item"]))}      # nobody is trapped until it is known who has what
    if unit.name == TREADMILL:
        out["seat"] = site.seat or np.zeros(6)
    if unit.name == FLOOR:
        out["start"] = [np.floor((v - laws.ROOM / 2) / laws.PATCH) - 1 for v in (x, z)]
    if unit.name == SUPERVISOR:
        out["wanted"] = 1.0            # the wall stands open for whoever comes
    if unit.name == PANELS:            # its three switches are in
        out |= {"screen_switch": 1.0, "lamp_switch": 1.0, "glass_switch": 1.0}
    if unit.name == BREAKERS:
        out["closed"] = np.ones(laws.N + 1)
    if unit.name == SCREENS:           # its rockers are in, and its glass has never been held
        out |= {"rockers": np.ones((laws.N, 3)), "haze": np.ones(laws.N)}
    if unit.name == PACK:              # plugged in, and the cord as the diagnostic bench's simulator lays it from there to the post
        points = avatar_cord.rest(site.seat, *site.plug)[0]
        out |= {"soc": avatar_battery.START, "seat": site.seat, "last": site.seat[:3], "plugged": 1.0, "points": points, "closed": 1.0, "carried": 1.0}
    if unit.name == HYDRAULICS:
        out |= {"temp_k": 294.15, "oil_life_frac": 1.0}
    if unit.name in STARTS:
        out |= STARTS[unit.name](site)
    return out


def unrun(nodes):
    """Every chip on a board of the room that no row of its machine's table runs: there must be none, or the board is only
    drawn. The display drivers of all the units run in one table (FACES), as the panels' chips do in theirs. A rack unit's board is made from its program; a panel's own boards were designed apart (display_panel), and all
    the panels run in one table, so there each chip's program is looked for among that table's."""
    steps_of = {name: [*steps(unit.program), *(steps(FACES.program) if name in LIT else ())] for name, unit in {**BY_NAME, SCREENS: WALLS, PACK: PACKED, REMOTE: HANDSET, PISTOL: SIDEARM}.items()}

    def runs(program, chip):
        module, _, name = chip["source"].partition(":")
        if chip["kind"] == "sympy":
            source = getattr(__import__(module), name)
            return any(isinstance(s, Law) and laws.LAWS[s.name][0] == source for s in program)
        if chip["kind"] == "python":
            return any(isinstance(s, Python) and s.source == chip["source"] for s in program)
        kinds = {"field_tensors": (In, Out, Packet, Volts, Message, Window), "port_split": (Video,), "board_controls": (object,)}
        return any(isinstance(s, kinds.get(chip["source"], ())) or isinstance(s, Row) and s.name == chip["source"] for s in program)

    found, panels = [], set()
    for n in nodes:
        design = n.get("pcb_machine")
        # a backplane has sockets and no chips: there is nothing on it to run
        if not design or design["name"] == timing_card.machine(crystal_hz=CRYSTAL_HZ, boot=True).name or not any(b["chips"] for b in design["boards"]):
            continue
        program = steps_of.get(design["name"])
        if program is None:
            panels.add(n["identity"].split("/")[0])
            program = steps_of[SCREENS]
        found += [f"{n['identity']}: {chip['name']}" for board in design["boards"] for chip in board["chips"] if not runs(program, chip)]
    if panels != set(laws.PANELS):
        found.append(f"the panels standing in the room are {sorted(panels)}, and those that run are {sorted(laws.PANELS)}")
    return found


def cable_sizes():
    """Every cable between two units whose ends are not the same size: there must be none, for a row that gets fewer numbers
    than it reads fails on every tick, and what it drives stands still."""
    units, wrong = {**BY_NAME, DISPLAYS: FACES, SCREENS: WALLS, PACK: PACKED, REMOTE: HANDSET, PISTOL: SIDEARM}, []
    for source, sink, *_ in (*CABLES, *FACE_CABLES):
        ends = [(units.get(name), field) for name, _, field in (source.rpartition("."), sink.rpartition("."))]
        if all(unit for unit, _ in ends):
            sizes = [int(np.prod(shapes(unit)[field])) if field in shapes(unit) else None for unit, field in ends]
            if None not in sizes and sizes[0] != sizes[1]:
                wrong.append(f"{source} is {sizes[0]} numbers and {sink} is {sizes[1]}")
    return wrong


def wrong_answers(unit, values):
    """What a unit's Python chips answer when run once with what its fields start with, where that is not what the board has them
    declared to give: first its `gives`, then its `keeps`, each of its field's size. Nodus runs a chip that answers otherwise too,
    and drops the answer, on every tick."""
    sizes, wrong = {n: int(np.prod(s)) for n, s in shapes(unit).items()}, []

    def run(program):
        for step in program:
            if isinstance(step, If):
                run(step.then)
            if not isinstance(step, Python):
                continue
            start = {n: np.resize(np.asarray(values.get(n, 0.0), np.float64).ravel(), sizes[n]) for n in (*step.takes, *step.keeps)}
            module, _, name = step.source.partition(":")
            answer = getattr(import_module(module), name)(*(v.tobytes() if len(v) > 1 else float(v[0]) for v in start.values()))
            answer = answer if isinstance(answer, tuple) else (answer,)
            fields = (*step.gives, *step.keeps)
            if len(answer) != len(fields):
                wrong.append(f"{step.source} answers {len(answer)} things for {len(fields)}")
            for field, one in zip(fields, answer):
                right = isinstance(one, (bytes, bytearray)) and len(one) == 8 * sizes[field] if sizes[field] > 1 else isinstance(one, (int, float))
                if not right:
                    wrong.append(f"{step.source} answers {type(one).__name__}{f' of {len(one)} bytes' if isinstance(one, bytes) else ''} for {field}, which is {sizes[field]} numbers")

    run(unit.program)
    return wrong


def program_file(unit, site, products, folder):
    """The unit as its table runs it (build_chips.cpp): its fields and what they start with, then its rows in order.
    `products` names each law's compiled receipt, and `folder` is the package they are all in."""
    fields = {n: int(np.prod(s)) for n, s in shapes(unit).items()}
    values, rows, made = starts(unit, site), [], _made(unit)
    if wrong := wrong_answers(unit, values):
        raise ValueError("Chips that do not answer as their boards have them: " + "; ".join(wrong))
    chips = {} if unit.passive else {c.source: name for name, c in circuit(unit).chips().items() if c.kind == "python"}

    def lay(program):
        for step in program:
            if isinstance(step, (In, Out)):
                rows.append(" ".join(("in" if isinstance(step, In) else "out", *step.fields)))
            elif isinstance(step, Video):
                rows.append("video")
            elif isinstance(step, Volts):
                rows.append(f"message {step.field} 8 0")
            elif isinstance(step, Message):
                rows.append(f"message {step.field} {step.size} 0")
            elif isinstance(step, Window):
                rows.append(f"window {step.field} {step.skip}")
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
                    kept = [f for given, f in step.keeps.items() if given == f"{n}_next"]
                    bind[n] = step.reads.get(n, kept[0] if kept else n)
                    if n in rom:
                        bind[n] = f"{step.name.removeprefix('holodeck_')}_{n}"
                        fields[bind[n]] = int(np.prod(shape))
                        values[bind[n]] = rom[n]
                    elif n != "elapsed" and bind[n] not in made and n not in values:
                        raise ValueError(f"Nothing on {unit.name} gives {step.name} its {n}")
                bind |= {n: step.keeps.get(n, n) for n in gives}
                rows.append(f'law "{products[step.name]}" ' + " ".join(f"{c} {f}" for c, f in bind.items()))
            elif isinstance(step, Python):
                rows.append(f'python "chips/chip.{unit.name}.{chips[step.source]}.pyrow"')
            elif step.name == "field_poses":
                rows.append(" ".join(("poses", *step.reads, *map(str, {"glass_poses": site.glass, "stones": site.stones, "spots": site.spots}.get(step.reads[0], site.door_poses)))))
            elif step.name == "field_mesh":
                rows.append(" ".join(map(str, ("mesh", *step.reads, *site.jacket))))
            elif step.name == "lattice_surface":
                first, capacity = site.membrane
                half = laws.ROOM / 2
                rows.append(f"surface {first} {capacity} {laws.CORNERS} {EVEN} {-half} {-half} {half} {half} 0 -0.02 0 0 0")
            else:
                slices = max(map_machine.LEVEL + 1, map_machine.RING ** 2 + map_machine.GUESTS, 2 + len(place_roms()["drawn"]) // ((map_machine.SLICE + 1) * map_machine.WIDTH))
                rows.append(f'projector "chips/world.vert" "chips/world.frag" "chips/screens.frag" {map_machine.SLICE} {slices} '
                            f"{laws.ROOM} {laws.HEIGHT} {laws.RISE} {EVEN} {EVEN} {CUBE} {site.picture_size[0]} {site.picture_size[1]}")
                for name, *numbers in site.pictures:
                    rows.append(f'region "{name}" ' + " ".join(f"{v:.9g}" for n in numbers for v in np.ravel(n)))

    lay(unit.program)
    given = {n for row in rows if row.startswith("out ") for n in row.split()[1:]}
    if shown := [n for n in dict.fromkeys(field for name, field, *_ in (*SHOWN, *KNOBS) if name == unit.name) if n not in given]:
        rows.append(" ".join(("out", *shown)))
    numbers, lines = [], ["thread"] * (unit.own_thread or unit.name in BESIDE) + ["passive"] * unit.passive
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


def unit_records(units, owners, board, site, receipts, folder, strips, cables):
    """The level's records of `units`: each one's table with its program, its timing crystal, the strips they are plugged into
    and every cable. `owners` and `board` name each unit's machine in the level and its table; `strips` is (name, its loads)."""
    import json
    import shutil
    from pathlib import Path

    import pcb

    q, chips = json.dumps, folder / "chips"
    chips.mkdir(parents=True, exist_ok=True)
    for unit in units:
        for chip in () if unit.passive else circuit(unit).chips().values():
            if chip.kind == "python":        # its program goes with the level, and runs from there
                module = chip.source.partition(":")[0] + ".py"
                shutil.copyfile(Path(__file__).resolve().with_name(module), chips / module)
                (chips / f"chip.{unit.name}.{chip.name}.pyrow").write_text(pcb.python_row_descriptor(chip, unit.name, str(chips / module)))
        yield f"map_chip_machine {q(owners[unit.name])} {q(board[unit.name])} {q(program_file(unit, site, receipts, folder))}"
        if not unit.passive:
            yield f'timing_crystal {q(board[unit.name])} "Y1" "{CRYSTAL_HZ // 1_000_000} MHz"'
    for name, loads in strips:
        yield "map_rack_strip " + " ".join(q(word) for word in (name, *(board[load] for load in loads)))
    for writer, reader, kind in cables:
        ends = [(board.get(m, m), port) for m, _, port in (writer.partition("."), reader.partition("."))]
        yield "map_chip_cable " + " ".join(q(word) for end in ends for word in end) + f" {kind}"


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
    boards = {"timing-card": timing_card.layout(clock), **{unit.name: board_from_pcb.lay_out(circuit(unit), "main") for unit in (*UNITS, PACKED)},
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
