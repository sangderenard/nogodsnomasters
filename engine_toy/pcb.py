"""A machine's electronics as boards of chips joined by traces: the representation every lowering reads.

A machine is one Nodus table. Its boards carry chips; every chip is a row of that table and every trace a field the
rows share. Its connectors are where cables attach, and a cable is an edge between two tables: an EdgeTensorFifo
whose contract is spelled here in the FIFO's own terms.

  Signal   what a trace or cable carries, per frame packet: element type, lanes, frame (samples a packet), rate.
           A complex element (c128) is carried as paired f64 lanes (re, im), as Turing's compiled nodal solver
           carries phasors, so a c128 signal of L lanes is 2L f64 elements a sample.
  Chip     one of three kinds, each lowering one way:
             sympy   a compiled law row (SymPy -> LLVM), stepped once a sample over the frame
             linear  a law row whose body is one linear solve (Turing's nodal solver for complex networks)
             nodus   an existing or compiled Nodus row (a row tool such as the batched tone row, nodus.fftfree, ...)
           A chip names its pins and each pin's Signal; `state` pins are carried from tick to tick by the table.
  Trace    one writer pin to one or more reader pins on the same machine, all of one Signal. A field of the table.
  Connector  a board pin brought out to a panel jack: the place a cable attaches. Its Signal is the cable's.
  Ribbon   a board-to-board cable inside one machine (an IDC ribbon between two box headers, or a power harness
           on Molex housings): which trace rides
           which conductor, and which conductors are ground. Once a machine declares ribbons, every trace that
           crosses from one board to another must ride a conductor of a ribbon joining those two boards, one
           conductor a lane, never on a ground conductor; the ribbon stays a field of the same table (no FIFO).
  Fifo     a cable's edge contract: stride (f64 elements a packet), slots, keep (0: a full ring refuses the write,
           lossless KPN backpressure; k > 0: keep the newest k, the oldest dropped), readers, and the latency it costs.
  Schedule a table's contract: its period (frame / rate), its class (realtime, normal, background), its deadline,
           and the order its rows run in (traces sorted writer before reader; a loop must pass through a state pin).

`plan(bench)` checks every trace and cable (types, lanes, frames, rates must agree), orders each table's rows and
derives every table's schedule and every cable's FIFO. Nothing here runs a signal: it is the schematic the Nodus
lowering is built from, so a photo, a cable's jacket and the scheduler all read the same contract.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil

#: storage elements a sample-lane takes, and their storage type: a contact is a byte, c128 is paired f64
ELEMENTS = {"bool": 1, "i32": 1, "i64": 1, "f64": 1, "c128": 2}
STORAGE = {"bool": "u8", "i32": "i32", "i64": "i64", "f64": "f64", "c128": "f64"}
#: a radio trigger's air latency (the receiver's decode), added to its edge
RADIO_LATENCY_S = 0.0003
#: sympy: a compiled law; linear: one linear solve; nodus: a nodus row tool, table or canvas; python: a prototype
#: in a socket, run by nodus's interpreted Python row (python_row_tool.h): its function's arguments are its pins
#: rest: a network board's REST chip: it holds only its contract YAML (rest_chip: each endpoint and the board pin it
#: drives or reads), served by nodus's REST server row among every other machine's manifests
CHIP_KINDS = ("sympy", "linear", "nodus", "python", "rest", "memory", "bios")

#: a memory chip's media: volatile (lost at power off), and how it is addressed: a heap of allocations by handle,
#: or a file system by path (a disk holding an image, as the server's); a mask ROM holds the image it was made
#: with by path, and refuses every write after (a device's intrinsic tables: the rhythm machines' scale ROM)
MEDIA = {"rom": dict(volatile=False, by="path", read_only=True),
         "sram": dict(volatile=True, by="handle"), "dram": dict(volatile=True, by="handle"),
         "flash": dict(volatile=False, by="handle"), "eeprom": dict(volatile=False, by="handle"),
         "disk": dict(volatile=False, by="path")}
#: a pin's element as a nodus Python row port type; a pin of more than one element is one Bytes port
PYTHON_PORT = {"f64": "Float64", "i32": "Int32", "i64": "Int64", "bool": "UInt8"}
#: how a pin's elements pack into a Bytes port (little-endian, STORAGE's widths)
PACK = {"f64": "<d", "i32": "<i", "i64": "<q", "bool": "<B"}


def pack(values, element):
    """a pin's elements as the bytes its Bytes port carries."""
    import struct
    return b"".join(struct.pack(PACK[element], v if element == "f64" else int(v)) for v in values)


def unpack(data, element):
    """a Bytes port's bytes as the pin's elements."""
    import struct
    return [v for (v,) in struct.iter_unpack(PACK[element], bytes(data))]
CLASSES = ("realtime", "normal", "background")
DIRECTIONS = ("in", "out", "state")


@dataclass(frozen=True)
class Signal:
    element: str = "f64"
    lanes: int = 1
    frame: int = 1             # samples in one packet
    rate_hz: float = 48000.0   # samples a second
    meaning: str = "voltage"   # voltage, control, spectrum, lane, ... (what a reader may assume)

    def __post_init__(self):
        if self.element not in ELEMENTS:
            raise ValueError(f"unknown element {self.element!r}: one of {sorted(ELEMENTS)}")
        if self.lanes < 1 or self.frame < 1 or self.rate_hz <= 0:
            raise ValueError(f"a signal needs lanes, frame >= 1 and a positive rate: {self}")

    @property
    def stride(self) -> int:
        """storage elements (STORAGE[element]) in one packet: the FIFO's stride."""
        return ELEMENTS[self.element] * self.lanes * self.frame

    @property
    def period_s(self) -> float:
        return self.frame / self.rate_hz

    def legend(self) -> str:
        return f"{self.meaning} {self.element}x{self.lanes} /{self.frame} @{self.rate_hz:g}"


TENSOR_HANDLE = Signal("i64", rate_hz=60., meaning="Nodus AbstractTensor handle")


RESIDENT_VIDEO_FRAME = Signal("i64", 3, 1, 60, "Resident GPU frame descriptor")

@dataclass(frozen=True)
class Pin:
    name: str
    direction: str
    signal: Signal

    def __post_init__(self):
        if self.direction not in DIRECTIONS:
            raise ValueError(f"pin {self.name!r}: direction {self.direction!r} not in {DIRECTIONS}")


@dataclass
class Chip:
    name: str
    kind: str
    pins: tuple
    source: str = ""            # the law module, row tool id or row request that builds it
    batch: int = 1              # instances in one row (the triple oscillator's tone row: 3)
    settings: dict = field(default_factory=dict)   # stateful parameters (pots, switches) held by the row
    bus: tuple = ()             # the memory chips it addresses (reads or writes): storage is reached, never wired

    def __post_init__(self):
        if self.kind not in CHIP_KINDS:
            raise ValueError(f"chip {self.name!r}: kind {self.kind!r} not in {CHIP_KINDS}")
        if self.kind == "memory":
            if self.settings.get("medium") not in MEDIA:
                raise ValueError(f"memory chip {self.name!r}: medium {self.settings.get('medium')!r} not in {tuple(MEDIA)}")
            if int(self.settings.get("capacity_bytes", 0)) <= 0:
                raise ValueError(f"memory chip {self.name!r} declares no capacity_bytes")
        names = [p.name for p in self.pins]
        if len(names) != len(set(names)):
            raise ValueError(f"chip {self.name!r} names a pin twice")

    def pin(self, name) -> Pin:
        for p in self.pins:
            if p.name == name:
                return p
        raise KeyError(f"chip {self.name!r} has no pin {name!r}")


@dataclass
class Trace:
    writer: str                 # "chip.pin"
    readers: tuple              # ("chip.pin", ...)


@dataclass
class Connector:
    name: str                   # the panel jack's name
    pin: str                    # "chip.pin" it brings out
    part: str = ""              # the panel part's identity (the jack in the mesh)
    kind: str = "bnc"           # bnc, rca, de9, phone-3.5, pc-sync, radio, ...
    channel: int = 0            # a radio connector's channel (its DIP switch); 0 for a wired one
    lane: int | None = None     # one lane of a several-lane pin brought out alone (a band of a batched row: its
                                # own jack); the jack's Signal is that lane's (lanes = 1). None: the whole pin


@dataclass
class Ribbon:
    name: str
    a: str                      # board name at one end
    b: str                      # board name at the other
    pins: int                   # conductors (an IDC ribbon: 10, 16, 20, 26, 34, 40, 50)
    carries: dict = field(default_factory=dict)    # trace writer "chip.pin" -> first conductor (1-based)
    ground: tuple = ()          # conductors tied to ground at both headers
    fixed: dict = field(default_factory=dict)      # conductor -> what else it carries (SCK, LATCH, +5V, +12V)
    part: str = ""              # the ribbon's identity in the mesh (connector_bin.ribbon_cable)
    kind: str = "idc"           # idc (a ribbon between box headers), harness (power wires on Molex housings), or a
                                # board-to-board link with no cable: card-edge (b's gold fingers in a's edge socket,
                                # b standing off a at right angles) or mezzanine (b stacked over a on a stacking
                                # socket and header, parallel)
    buses: tuple = ()           # memory chips whose bus (address, data, select) the ribbon carries to the other board
    pitch: float = 2.54         # a board-to-board link's contact pitch (mm): 2.54, 2.0, or 1.27 for density


@dataclass
class Board:
    name: str
    chips: list
    traces: list = field(default_factory=list)
    rules: str = "standard"


@dataclass
class Machine:
    name: str
    boards: list
    connectors: list = field(default_factory=list)
    klass: str = "normal"       # realtime, normal, background
    ribbons: list = field(default_factory=list)

    def chips(self) -> dict:
        out = {}
        for b in self.boards:
            for c in b.chips:
                if c.name in out:
                    raise ValueError(f"{self.name}: chip {c.name!r} on two boards")
                out[c.name] = c
        return out

    def panel_controls(self):
        """Controls the board explicitly wires to programmable chip inputs."""
        owners = {chip.name:(board,chip) for board in self.boards for chip in board.chips}
        controls = {}
        for connector in self.connectors:
            if connector.kind != "panel-control":
                continue
            name, field = _split(connector.pin)
            board, chip = owners[name]
            pin = chip.pin(field)
            if not connector.part or connector.part in controls or pin.direction not in ("in","state") or not chip.source:
                raise ValueError(f"{self.name}: invalid panel control {connector.name}")
            controls[connector.part] = {"board":board.name,"chip":chip.name,"firmware":chip.source,"pin":pin.name}
        return controls


def machine_from_record(record):
    """Reload a composed machine's serialized PCB declaration."""
    boards = []
    for board in record["boards"]:
        chips = []
        for chip in board["chips"]:
            pins = tuple(Pin(p["name"],p["direction"],Signal(**p["signal"])) for p in chip["pins"])
            chips.append(Chip(**{**chip,"pins":pins}))
        boards.append(Board(board["name"],chips,[Trace(**trace) for trace in board["traces"]],
                            rules=board.get("rules","standard")))
    ribbons = []
    for ribbon in record.get("ribbons", ()):
        fixed = {int(conductor):purpose for conductor,purpose in ribbon.get("fixed",{}).items()}
        ribbons.append(Ribbon(**{**ribbon,"fixed":fixed}))
    return Machine(record["name"],boards,[Connector(**connector) for connector in record["connectors"]],
                   record["klass"],ribbons)


def placed_panel_controls(nodes, *, orphaned=None):
    """The same placed PCB-to-control bindings for flat and 3D presentations."""
    parts = {node["identity"] for node in nodes}
    controls = {}
    for node in nodes:
        if not (record := node.get("pcb_machine")):
            continue
        if not any(connector["kind"] == "panel-control" for connector in record.get("connectors", ())):
            continue
        owner, separator, _ = node["identity"].rpartition("/")
        for part, spec in machine_from_record(record).panel_controls().items():
            source = f"{owner}{separator}{part}"
            if source not in parts:
                if orphaned is None:
                    raise ValueError(f"{node['identity']} has an invalid panel control {source}")
                orphaned.append({**spec, "placement": node["identity"], "part": source})
                continue
            if source in controls:
                raise ValueError(f"{node['identity']} has an invalid panel control {source}")
            controls[source] = {**spec,"placement":node["identity"]}
    return controls


@dataclass
class Cable:
    writer: str                 # "machine.connector"
    reader: str
    slots: int = 0              # 0: derive (enough for the reader's frame plus one packet in flight)
    keep: int = 0               # 0 lossless; k > 0 keep the newest k
    circuit: bool = False       # True: a conductor of one circuit (a flash head's cable, a speaker lead): the two
                                # machines' chips are solved in one table, the cable a trace, never a FIFO


@dataclass
class Bench:
    machines: list
    cables: list = field(default_factory=list)


# --------------------------------------------------------------------------------------------- the derived contracts
@dataclass(frozen=True)
class Fifo:
    writer: str
    reader: str
    signal: Signal
    stride: int
    slots: int
    keep: int
    packets_per_read: int        # reader frame / writer frame: packets the reader takes a tick
    latency_s: float

    radio_channel: int = 0

    def legend(self) -> str:
        """What the cable's jacket says (or, for a radio link, the channel's label): its queue and its load."""
        queue = "KPN LOSSLESS" if self.keep == 0 else f"NEWEST {self.keep}"
        air = f"RADIO CH {self.radio_channel} | " if self.radio_channel else ""
        return f"{air}{queue} | {self.signal.legend()} | {self.slots} slots"


@dataclass(frozen=True)
class Schedule:
    machine: str
    klass: str
    period_s: float
    deadline_s: float
    rows: tuple                  # chip names in run order
    fields: tuple                # trace fields of the table: (name, Signal)
    state: tuple                 # fields the table carries tick to tick


def _split(ref):
    head, _, tail = ref.partition(".")
    if not tail:
        raise ValueError(f"{ref!r} is not 'name.pin'")
    return head, tail


def _same(a: Signal, b: Signal, where: str):
    if (a.element, a.lanes, a.rate_hz, a.meaning) != (b.element, b.lanes, b.rate_hz, b.meaning):
        raise ValueError(f"{where}: {a.legend()} meets {b.legend()}")


def _order(machine: Machine) -> tuple:
    """Rows in run order: every writer before its readers; a loop must pass through a state pin."""
    chips = machine.chips()
    after = {n: set() for n in chips}           # chip -> chips that must run before it
    for b in machine.boards:
        for t in b.traces:
            wc, wp = _split(t.writer)
            if chips[wc].pin(wp).direction == "state":
                continue                         # a state pin is last tick's value: no ordering
            for r in t.readers:
                rc, _ = _split(r)
                if rc != wc:
                    after[rc].add(wc)
    order, done = [], set()
    while len(order) < len(chips):
        ready = sorted(n for n in chips if n not in done and after[n] <= done)
        if not ready:
            loop = sorted(n for n in chips if n not in done)
            raise ValueError(f"{machine.name}: a loop through {loop} has no state pin: carry one value a tick, "
                             "or solve the loop inside one linear chip")
        for n in ready:
            order.append(n)
            done.add(n)
    return tuple(order)


def check_ribbons(machine: Machine):
    """Every board-crossing trace rides a ribbon between its two boards, a conductor a lane, none on ground."""
    if not machine.ribbons:
        return
    board_of = {c.name: b.name for b in machine.boards for c in b.chips}
    chips = machine.chips()
    for r in machine.ribbons:
        used = {}
        for g in r.ground:
            if not 1 <= g <= r.pins:
                raise ValueError(f"{machine.name} ribbon {r.name}: ground conductor {g} of {r.pins}")
            used[g] = "ground"
        for k, what in r.fixed.items():
            if not 1 <= k <= r.pins or k in used:
                raise ValueError(f"{machine.name} ribbon {r.name}: conductor {k} ({what}) is out of range or taken")
            used[k] = what
        for writer, first in r.carries.items():
            wc, wp = _split(writer)
            lanes = chips[wc].pin(wp).signal.lanes
            for k in range(first, first + lanes):
                if not 1 <= k <= r.pins:
                    raise ValueError(f"{machine.name} ribbon {r.name}: {writer} needs conductor {k} of {r.pins}")
                if k in used:
                    raise ValueError(f"{machine.name} ribbon {r.name}: conductor {k} carries {writer} and {used[k]}")
                used[k] = writer
    for b in machine.boards:
        if b.name == "cables":
            continue                             # circuit cables between machines, joined by _joined
        for t in b.traces:
            wc, _ = _split(t.writer)
            for rd in t.readers:
                rc, _ = _split(rd)
                ends = {board_of[wc], board_of[rc]}
                if len(ends) == 1:
                    continue
                if not any({r.a, r.b} == ends and t.writer in r.carries for r in machine.ribbons):
                    raise ValueError(f"{machine.name}: trace {t.writer} -> {rd} crosses {sorted(ends)} on no ribbon")


# --------------------------------------------------------------------------------------------- memory
class Memory:
    """One deployed unit's memory chip contents. A heap medium (SRAM, flash, EEPROM) holds allocations by
    handle: a file set (name -> text) or a tensor. A disk holds files by path, loaded from its image. Capacity is
    enforced; a volatile medium is emptied at power off. The chip's `handle` and `used` pins are written when
    something stores into it (its writer: the network board's REST chip, a firmware), so a reader can be handed
    a handle on a trace while the data itself stays in the chip."""

    def __init__(self, chip: Chip, image: dict | None = None):
        self.name, self.medium = chip.name, chip.settings["medium"]
        self.capacity = int(chip.settings["capacity_bytes"])
        self.volatile = MEDIA[self.medium]["volatile"]
        self.by = MEDIA[self.medium]["by"]
        self.cells: dict = {}
        self.last = 0
        self.sealed = False
        for path, data in (image or {}).items():
            self.write(path, data)
        self.sealed = MEDIA[self.medium].get("read_only", False)      # a ROM: its contents are its image

    @staticmethod
    def size(data) -> int:
        if isinstance(data, dict):
            return sum(Memory.size(v) for v in data.values())
        if isinstance(data, str):
            return len(data.encode())
        if isinstance(data, (int, float, bool)):
            return 8                                     # a number: one f64 word
        return int(getattr(data, "nbytes", len(data)))

    def used(self) -> int:
        return sum(self.size(v) for v in self.cells.values())

    def _room(self, data, replacing=None):
        if self.sealed:
            raise PermissionError(f"{self.name} is a {self.medium}: read only")
        old = self.size(self.cells[replacing]) if replacing in self.cells else 0
        if self.used() - old + self.size(data) > self.capacity:
            raise MemoryError(f"{self.name}: {self.size(data)} bytes into {self.capacity - self.used() + old} free")

    def alloc(self, data) -> int:
        """A heap allocation: its handle (1, 2, ...)."""
        if self.by != "handle":
            raise TypeError(f"{self.name} is a {self.medium}: write(path, data)")
        self._room(data)
        self.last += 1
        self.cells[self.last] = data
        return self.last

    def free(self, handle):
        self.cells.pop(int(handle), None)

    def update(self, handle, data):
        """Rewrite an allocation in place (a checkpoint): handle 1 is allocated on first use."""
        handle = int(handle)
        if handle not in self.cells:
            self._room(data)
            self.cells[handle] = data
            self.last = max(self.last, handle)
            return handle
        self._room(data, replacing=handle)
        self.cells[handle] = data
        return handle

    def write(self, path, data):
        if self.by != "path":
            raise TypeError(f"{self.name} is {self.medium}: alloc(data)")
        self._room(data, replacing=path)
        self.cells[path] = data

    def read(self, key, default=None):
        key = int(key) if self.by == "handle" else key
        return self.cells.get(key, default)

    def ls(self, path="/"):
        path = path.rstrip("/") + "/"
        return sorted({k[len(path):].split("/", 1)[0] + ("/" if "/" in k[len(path):] else "")
                       for k in self.cells if isinstance(k, str) and k.startswith(path)})

    def power_off(self):
        if self.volatile:
            self.cells.clear()
            self.last = 0

    def store(self, fields: dict, data) -> int:
        """Allocate `data` and write the chip's pins (handle, used) into the table's fields."""
        h = self.alloc(data)
        fields[f"{self.name}.handle"] = h
        fields[f"{self.name}.used"] = self.used()
        return h


def memory_pins():
    """A memory chip's pins: the handle of its newest allocation and the bytes used."""
    i32 = Signal("i32", 1, 1, 1.0, "handle")
    return (Pin("handle", "out", i32), Pin("used", "out", Signal("i32", 1, 1, 1.0, "bytes")))


def memory_chip(name, medium, capacity_bytes, part="", image="", keeps=()):
    """A memory chip: its medium, capacity and, for a disk, the image it holds. `keeps`: the "chip.pin" state a
    non-volatile chip checkpoints every tick and restores at power on (a firmware's progress counters)."""
    settings = {"medium": medium, "capacity_bytes": int(capacity_bytes)}
    if keeps:
        settings["keeps"] = tuple(keeps)
    if part:
        settings["part"] = part
    if image:
        settings["image"] = image
    return Chip(name, "memory", memory_pins(), source=f"{medium} {capacity_bytes} B", settings=settings)


def check_memory(machine: Machine):
    """Every chip's bus names a memory chip; one on another board is reached across a ribbon carrying its bus."""
    chips = machine.chips()
    board_of = {c.name: b.name for b in machine.boards for c in b.chips}
    for c in chips.values():
        for m in c.bus:
            if m not in chips or chips[m].kind != "memory":
                raise ValueError(f"{machine.name}: chip {c.name!r} addresses {m!r}, no memory chip")
            ends = {board_of[c.name], board_of[m]}
            if len(ends) > 1 and not any({r.a, r.b} == ends and m in r.buses for r in machine.ribbons):
                raise ValueError(f"{machine.name}: {c.name} reaches {m} across {sorted(ends)} on no ribbon")


def memories(machine: Machine, images: dict | None = None) -> dict:
    """A deployed unit's memory: name -> Memory for every memory chip (a disk loaded from images[name])."""
    images = images or {}
    return {n: Memory(c, images.get(n)) for n, c in machine.chips().items() if c.kind == "memory"}


def python_ports(chip: Chip):
    """a python chip's ports as nodus's Python row sees them: (inputs, outputs), each [(name, type)]. The inputs
    are its in and state pins, then its settings; the outputs its out and state pins. A pin of one element is a
    scalar port; a pin of more (a lane vector, a serialized frame: a tensor) is one Bytes port carrying its
    elements packed (PACK), never spread into scalars."""
    def expand(p):
        if p.signal.element not in PYTHON_PORT:
            raise ValueError(f"chip {chip.name!r} pin {p.name!r}: a Python row carries no {p.signal.element}")
        n = p.signal.lanes * p.signal.frame
        return [(p.name, PYTHON_PORT[p.signal.element] if n == 1 else "Bytes")]
    ins = [q for p in chip.pins if p.direction == "in" for q in expand(p)]
    ins += [q for p in chip.pins if p.direction == "state" for q in expand(p)]
    for key, value in chip.settings.items():
        # The fitted oscillator and its marking belong to the board netlist.
        if chip.settings.get("xtal") is True and key in ("xtal", "clock"):
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"chip {chip.name!r}: setting {key!r} is not a number; a Python row's settings are "
                             f"scalar input ports")
        ins.append((key, "Float64"))
    outs = [q for p in chip.pins if p.direction == "out" for q in expand(p)]
    outs += [q for p in chip.pins if p.direction == "state" for q in expand(p)]
    return ins, outs


def python_callable(chip: Chip):
    """the function a python chip names in its source, "module:function"."""
    import importlib
    module, _, name = chip.source.partition(":")
    if not name:
        raise ValueError(f"chip {chip.name!r}: a python chip's source is 'module:function', not {chip.source!r}")
    return getattr(importlib.import_module(module), name)


def check_python_chips(machine: Machine):
    """every python chip's function takes exactly its pinout, in order: the pinout is the API."""
    import inspect
    for chip in machine.chips().values():
        if chip.kind != "python":
            continue
        want = [n for n, _ in python_ports(chip)[0]]
        have = list(inspect.signature(python_callable(chip)).parameters)
        if want != have:
            missing = [n for n in want if n not in have]
            extra = [n for n in have if n not in want]
            raise ValueError(f"{machine.name}: chip {chip.name!r} ({chip.source}) does not take its pinout: "
                             f"missing {missing}, not pins {extra}" + ("" if missing or extra else ", out of order"))


def run_python_chip(chip: Chip, values: dict) -> dict:
    """call a python chip as nodus's Python row would: its inputs positionally, its tuple back. `values` maps pin
    names to a number, or a sequence for a pin of several elements (packed into its Bytes port here, unpacked
    from it on the way out); the result maps out and state pins the same way."""
    ins, outs = python_ports(chip)
    pins = {p.name: p for p in chip.pins}
    args = []
    for name, kind in ins:
        if name in chip.settings and name not in pins:
            args.append(chip.settings[name])
        elif kind == "Bytes":
            args.append(pack(values[name], pins[name].signal.element))
        else:
            args.append(values[name])
    result = python_callable(chip)(*args)
    if not isinstance(result, tuple) or len(result) != len(outs):
        raise ValueError(f"chip {chip.name!r} returned {len(result) if isinstance(result, tuple) else result!r}, "
                         f"not its {len(outs)} output ports")
    out = {}
    for (name, kind), v in zip(outs, result):
        if kind == "Bytes":
            v = unpack(v, pins[name].signal.element)
            n = pins[name].signal.lanes * pins[name].signal.frame
            if len(v) != n:
                raise ValueError(f"chip {chip.name!r} pin {name!r}: {len(v)} elements, not {n}")
        out[name] = v
    return out


def tick(machine: Machine, fields: dict, inputs: dict, linear: dict) -> dict:
    """PROTOTYPE of one tick of a machine's table: its rows in schedule order, each reading its in pins from the
    field its trace's writer last wrote (or, for a pin no trace feeds, from `inputs` by "chip.pin": a panel
    connector), its state pins from its own field (last tick's), and writing its out and state pins to its
    fields. Python chips run as nodus's Python row would (run_python_chip); a linear chip runs
    linear[name](chip, read, inputs) -> {pin: value}. `fields` ("chip.pin" -> number or list) is updated and
    returned: it is the table."""
    next(controller_turn(machine, fields, inputs, linear), None)
    return fields


def controller_turn(machine: Machine, fields: dict, inputs: dict, linear: dict, *, remote_chip=None):
    """Run one PCB turn, yielding the input pins of a chip installed on another table.

    Its caller returns to the scheduler and resumes this turn with the reply's
    output pins. The synchronous bench uses the same ordering and pin reads.
    """
    chips = machine.chips()
    writer = {r: t.writer for b in machine.boards for t in b.traces for r in t.readers}

    def read(chip_name, pin_name):
        ref = f"{chip_name}.{pin_name}"
        pin = chips[chip_name].pin(pin_name)
        n = pin.signal.lanes * pin.signal.frame
        if pin.direction == "state":
            got = fields.get(ref)
        elif ref in writer:
            got = fields.get(writer[ref])
        else:
            got = inputs.get(ref)
        if got is None:
            got = 0.0 if n == 1 else [0.0] * n
        return got

    for name in _order(machine):
        chip = chips[name]
        if chip.kind in ("memory", "rest"):
            continue                             # storage, and the REST chip: their pins are written when something
                                                 # stores into them or a request is delivered, not on a tick
        if chip.kind == "python":
            values = {p.name: read(name, p.name) for p in chip.pins if p.direction in ("in", "state")}
            outputs = (yield values) if name == remote_chip else run_python_chip(chip, values)
            for pin, value in outputs.items():
                fields[f"{name}.{pin}"] = value
        elif name in linear:
            for pin, value in linear[name](chip, lambda pin, _n=name: read(_n, pin), inputs).items():
                fields[f"{name}.{pin}"] = value
        else:
            raise ValueError(f"{machine.name}: no runner for {chip.kind} chip {name!r}")
    return fields


def python_row_descriptor(chip: Chip, machine_name: str, source_path: str) -> str:
    """the NODUSPYROW descriptor (python_row_tool.cpp's read_descriptor format) for a python chip: its tool id
    from its machine and name, its module and function from its source, its ports from its pins."""
    module, _, name = chip.source.partition(":")
    ins, outs = python_ports(chip)
    q = lambda t: '"' + str(t).replace("\\", "\\\\").replace('"', '\\"') + '"'      # noqa: E731
    lines = ["NODUSPYROW 2", "MODE INTERPRETED", f"TOOL_ID {q(f'chip.{machine_name}.{chip.name}')}",
             f"TOOL_NAME {q(f'{machine_name} {chip.name}')}", f"SOURCE {q(source_path)}",
             f"MODULE {q(module)}", f"CALLABLE {q(name)}"]
    lines += [f"INPUT {q(n)} {t.lower()}" for n, t in ins]
    lines += [f"OUTPUT {q(n)} {t.lower()}" for n, t in outs]
    return "\n".join(lines) + "\n"


def write_python_rows(machine: Machine, out_dir) -> list:
    """write a NODUSPYROW descriptor for each python chip, naming its module's source file, one file a chip
    (`chip.<machine>.<chip>.pyrow`), for nodus's python_row workflow to deploy. Returns the paths."""
    import importlib
    import pathlib
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for chip in machine.chips().values():
        if chip.kind != "python":
            continue
        module = importlib.import_module(chip.source.partition(":")[0])
        path = out / f"chip.{machine.name}.{chip.name}.pyrow"
        path.write_text(python_row_descriptor(chip, machine.name, str(pathlib.Path(module.__file__).resolve())))
        paths.append(path)
    return paths


def schedule(machine: Machine) -> Schedule:
    check_ribbons(machine)
    check_python_chips(machine)
    chips = machine.chips()
    fields, state = [], []
    for b in machine.boards:
        for t in b.traces:
            wc, wp = _split(t.writer)
            w = chips[wc].pin(wp)
            if w.direction == "in":
                raise ValueError(f"{machine.name}: trace from input pin {t.writer}")
            for r in t.readers:
                rc, rp = _split(r)
                p = chips[rc].pin(rp)
                if p.direction == "out":
                    raise ValueError(f"{machine.name}: trace into output pin {r}")
                _same(w.signal, p.signal, f"{machine.name} trace {t.writer} -> {r}")
                if w.signal.frame != p.signal.frame:
                    raise ValueError(f"{machine.name} trace {t.writer} -> {r}: frame {w.signal.frame} meets "
                                     f"{p.signal.frame} on one board; reframe it with a chip")
            fields.append((t.writer, w.signal))
            if w.direction == "state":
                state.append(t.writer)
    ticks = [p.signal.period_s for c in chips.values() for p in c.pins]
    period = min(ticks) if ticks else 0.0
    deadline = {"realtime": period, "normal": 4 * period, "background": float("inf")}[machine.klass]
    return Schedule(machine.name, machine.klass, period, deadline, _order(machine), tuple(fields), tuple(state))


def _connector(bench: Bench, ref: str):
    mname, cname = _split(ref)
    for m in bench.machines:
        if m.name == mname:
            for c in m.connectors:
                if c.name == cname:
                    chip, pin = _split(c.pin)
                    p = m.chips()[chip].pin(pin)
                    if c.lane is not None:
                        if not 0 <= c.lane < p.signal.lanes:
                            raise ValueError(f"{mname}.{cname}: lane {c.lane} of {c.pin}'s {p.signal.lanes}")
                        from dataclasses import replace
                        p = replace(p, signal=replace(p.signal, lanes=1))
                    return m, c, p
            raise KeyError(f"{mname} has no connector {cname!r}")
    raise KeyError(f"no machine {mname!r}")


def fifo(bench: Bench, cable: Cable) -> Fifo:
    wm, wc, wp = _connector(bench, cable.writer)
    rm, rc, rp = _connector(bench, cable.reader)
    if wp.direction == "in" or rp.direction == "out":
        raise ValueError(f"cable {cable.writer} -> {cable.reader} runs against its pins")
    _same(wp.signal, rp.signal, f"cable {cable.writer} -> {cable.reader}")
    if rp.signal.frame % wp.signal.frame:
        raise ValueError(f"cable {cable.writer} -> {cable.reader}: the reader's frame {rp.signal.frame} is not a "
                         f"whole number of the writer's {wp.signal.frame}")
    per_read = rp.signal.frame // wp.signal.frame
    # A realtime writer never waits on a slower reader: a lossless edge holds the reader's whole deadline of
    # packets beyond one read, and a reader with no deadline (background) must keep only the newest.
    need = per_read + 1
    if wm.klass == "realtime" and rm.klass != "realtime":
        if cable.keep == 0:
            reader = schedule(rm)
            if reader.deadline_s == float("inf"):
                raise ValueError(f"cable {cable.writer} -> {cable.reader}: a realtime writer cannot wait on a "
                                 "background reader; keep the newest packets (keep > 0)")
            need = per_read + ceil(reader.deadline_s / wp.signal.period_s)
    slots = cable.slots or need
    if cable.slots and cable.slots < need:
        raise ValueError(f"cable {cable.writer} -> {cable.reader}: {cable.slots} slots, but {need} are needed "
                         "so the writer never waits")
    latency = (slots * wp.signal.frame) / wp.signal.rate_hz
    return Fifo(cable.writer, cable.reader, wp.signal, wp.signal.stride, slots, cable.keep, per_read, latency)


@dataclass(frozen=True)
class Plan:
    schedules: tuple
    fifos: tuple

    def describe(self) -> str:
        lines = []
        for s in self.schedules:
            lines.append(f"table {s.machine}: {s.klass}, every {s.period_s * 1e3:.3f} ms, deadline "
                         f"{s.deadline_s * 1e3:.3f} ms")
            lines.append(f"  rows   {' -> '.join(s.rows)}")
            for name, sig in s.fields:
                tag = " (state)" if name in s.state else ""
                lines.append(f"  field  {name}: {sig.legend()}{tag}")
        for f in self.fifos:
            lines.append(f"edge {f.writer} -> {f.reader}: stride {f.stride}, slots {f.slots}, keep {f.keep}, "
                         f"{f.packets_per_read} packet(s) a read, latency {f.latency_s * 1e3:.2f} ms")
            lines.append(f"  jacket  {f.legend()}")
        return "\n".join(lines)


def _joined(bench: Bench) -> list:
    """Machines joined by circuit cables, merged: each group one Machine (one table), the cables its traces."""
    by = {m.name: m for m in bench.machines}
    group = {n: n for n in by}

    def root(n):
        while group[n] != n:
            n = group[n]
        return n
    for c in bench.cables:
        if c.circuit:
            a, b = root(_split(c.writer)[0]), root(_split(c.reader)[0])
            group[b] = a
    members = {}
    for n in by:
        members.setdefault(root(n), []).append(n)
    out = []
    for head, names in members.items():
        if len(names) == 1:
            out.append(by[names[0]])
            continue
        klass = min((by[n].klass for n in names), key=CLASSES.index)
        boards, connectors, ribbons = [], [], []
        for n in names:
            m = by[n]
            for b in m.boards:
                chips = [Chip(f"{n}/{c.name}", c.kind, c.pins, c.source, c.batch, c.settings) for c in b.chips]
                traces = [Trace(f"{n}/{t.writer}", tuple(f"{n}/{r}" for r in t.readers)) for t in b.traces]
                boards.append(Board(f"{n}/{b.name}", chips, traces, rules=b.rules))
            ribbons += [Ribbon(f"{n}/{r.name}", f"{n}/{r.a}", f"{n}/{r.b}", r.pins,
                               {f"{n}/{w}": k for w, k in r.carries.items()}, r.ground, dict(r.fixed), r.part,
                               r.kind)
                        for r in m.ribbons]
            connectors += [Connector(f"{n}/{c.name}", f"{n}/{c.pin}", c.part, c.kind, c.channel, c.lane)
                           for c in m.connectors]
        wires = []
        for c in bench.cables:
            if c.circuit and root(_split(c.writer)[0]) == head:
                _wm, wc, _ = _connector(bench, c.writer)
                _rm, rc, _ = _connector(bench, c.reader)
                wires.append(Trace(f"{_wm.name}/{wc.pin}", (f"{_rm.name}/{rc.pin}",)))
        boards.append(Board("cables", [], wires))
        out.append(Machine("+".join(names), boards, connectors, klass, ribbons))
    return out


def plan(bench: Bench) -> Plan:
    names = [m.name for m in bench.machines]
    if len(names) != len(set(names)):
        raise ValueError("two machines share a name")
    schedules = tuple(schedule(m) for m in _joined(bench))
    fifos = tuple(fifo(bench, c) for c in bench.cables if not c.circuit) + radio_links(bench)
    return Plan(schedules, fifos)


def radio_links(bench: Bench) -> tuple:
    """Every radio transmitter reaches every receiver on another machine set to its channel: an edge that keeps
    only the newest packet (a trigger the receiver missed is gone, as on air), its latency the air's."""
    tx, rx = [], []
    for m in bench.machines:
        chips = m.chips()
        for c in m.connectors:
            if c.kind != "radio":
                continue
            if not c.channel:
                raise ValueError(f"{m.name}.{c.name}: a radio connector needs its channel")
            chip, pin = _split(c.pin)
            p = chips[chip].pin(pin)
            (tx if p.direction == "out" else rx).append((m, c, p))
    links = []
    for wm, wc, wp in tx:
        for rm, rc, rp in rx:
            if rc.channel != wc.channel or rm.name == wm.name:
                continue
            _same(wp.signal, rp.signal, f"radio ch {wc.channel} {wm.name}.{wc.name} -> {rm.name}.{rc.name}")
            links.append(Fifo(f"{wm.name}.{wc.name}", f"{rm.name}.{rc.name}", wp.signal, wp.signal.stride, 1, 1,
                              1, wp.signal.period_s + RADIO_LATENCY_S, radio_channel=wc.channel))
    return tuple(links)
