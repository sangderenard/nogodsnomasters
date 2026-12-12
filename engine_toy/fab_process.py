"""What the fabricator's machines do to a board: the etcher's and the assembler's processes, and the bus the server
reaches them through.

Prototypes, and chips: each process is its machine's controller chip, in a socket on nodus's Python call-out row; its
pins are the machine's REST contract (controls in, lamps and state out, the job's files fetched from the server's
disk). It steps with time: a stage takes as long as it takes, its button's lamp lit while it runs.

  etcher     takes a presensitised blank from its stack when it is given a job (the board's Gerbers), then
               EXPOSE    UV through the artwork                     coated -> exposed
               DEVELOP   the exposed resist washed off              exposed -> developed
               ETCH      the bare copper etched away (TEMP sets     developed -> unstripped
                         the bath's temperature, so the time)
               RINSE     the resist stripped, the board rinsed      unstripped -> etched (wet)
               DRAIN     the tank drained, the board dried          wet -> dry
             a stage pressed out of order, or with no board, is a fault the server sees in /state.
  assembler  given a job (the board's drill, placement and BOM files), it
               HOME      homes its gantry; with no board on the plate it takes the etcher's finished one
                         (the operator carries it across)
               DRILL     drills every hole in the drill file and sets a rivet in each via   etched -> drilled
               PICK      takes the next part in the placement file from its stock and places it
               SOLDER    solders that part's pads
             a part whose stock is empty holds the job (HOLD and PICK lit) until the bin is filled.

Times are a small desktop fab's: minutes in the tank, seconds a part.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

import re

import numpy as np

import stock as stock_mod

_GERBER_XY = re.compile(r"X(-?\d+)Y(-?\d+)D0[12]")


def _tour(points):
    """A nearest-next path through the points from the one nearest the origin: the drill's route."""
    left = list(points)
    out = []
    cur = (0.0, 0.0)
    while left:
        k = min(range(len(left)), key=lambda i: (left[i][0] - cur[0]) ** 2 + (left[i][1] - cur[1]) ** 2)
        cur = left.pop(k)
        out.append(cur)
    return out

ETCH_S_AT_45C = 480.0       # an etch at 45 C; every 10 C cooler doubles it
STAGE_S = {"expose": 90.0, "develop": 60.0, "rinse": 60.0, "drain": 45.0}
HOME_S, DRILL_S, RIVET_S, PICK_S, SOLDER_S_PAD = 6.0, 1.5, 2.0, 5.0, 1.2
SOLDER_MM_PAD = 6.0          # solder wire a joint takes


@dataclass
class Workpiece:
    name: str                   # the board's name
    path: str                   # where its files are on the server's disk
    stage: str = "coated"
    wet: bool = False
    placed: list = field(default_factory=list)
    soldered: list = field(default_factory=list)
    where: str = "etcher"


class Process:
    """A machine's controller: its controls, its lamps, what it is doing, how long that has left."""
    buttons = ()

    def __init__(self, bus, name):
        self.bus, self.name = bus, name
        self.controls = {}
        self.running, self.left, self.total = None, 0.0, 0.0
        self.fault, self.holding = "", ""
        self.path = None

    def _run(self, name, seconds):
        self.running, self.left, self.total = name, seconds, seconds

    def progress(self):
        """How far through its stage it is, 0..1."""
        return 1.0 - self.left / self.total if self.running and self.total > 0 else 0.0

    def put(self, pin, value):
        kind, _, name = pin.partition(".")
        if pin == "job":
            self.path = value
            self.fault = ""
            self.load(value)
            return value
        self.controls[name] = value
        if name in self.buttons and value and self.running is None:
            self.fault = ""
            why = self.start(name)
            if why:
                self.fault = f"{name}: {why}"
            elif self.running is None:      # done at once (nothing to do)
                pass
        return value

    def get(self, pin):
        if pin == "state":
            return self.state()
        if pin.startswith("indicators."):
            col = pin.split(".", 1)[1]
            if col == "hold_lamp":
                return 1 if self.holding else 0
            return 1 if self.running and col == f"{self.running}_lamp" else 0
        return self.controls.get(pin.split(".", 1)[1], 0)

    def step(self, dt):
        if self.running is None or self.holding:
            return
        self.left -= dt
        if self.left <= 0.0:
            done, self.running, self.left = self.running, None, 0.0
            self.total = 0.0
            self.finish(done)

    def state(self):
        return {"machine": self.name, "running": self.running or "", "left_s": round(self.left, 1),
                "fault": self.fault, "holding": self.holding}

    def load(self, path):
        pass


class Etcher(Process):
    buttons = ("expose", "develop", "etch", "rinse", "drain")
    order = {"expose": "coated", "develop": "exposed", "etch": "developed", "rinse": "unstripped"}
    after = {"expose": "exposed", "develop": "developed", "etch": "unstripped", "rinse": "etched"}

    def __init__(self, bus):
        super().__init__(bus, "etcher")
        self.board: Workpiece | None = None
        self.controls.update(temp=0.6, time=0.35, vent=False)

    def temperature_c(self):
        return 20.0 + 40.0 * float(self.controls.get("temp", 0.6))

    def load(self, path):
        if self.board is not None and self.board.where == "etcher":
            self.fault = f"job: {self.board.name} is still in the tank"
            return
        if not self.bus.stock.take("blank"):
            self.fault = "job: no blanks"
            return
        name = path.rstrip("/").rsplit("/", 1)[-1]
        edge = self.bus.store.get(f"{path}/{name}-Edge_Cuts.gbr")
        xy = [(int(m.group(1)) * 1e-6, int(m.group(2)) * 1e-6) for m in _GERBER_XY.finditer(edge)]
        self.size_mm = (max(p[0] for p in xy), max(p[1] for p in xy))
        self.board = Workpiece(name, path)
        self.bus.boards_in_work[name] = self.board

    def start(self, button):
        b = self.board
        if b is None or b.where != "etcher":
            return "no board in the tank"
        if button == "drain":
            if not b.wet:
                return "nothing to drain"
            self._run("drain", STAGE_S["drain"])
            return ""
        if b.stage != self.order[button]:
            return f"needs a {self.order[button]} board, this one is {b.stage}"
        if button == "etch":
            self._run("etch", ETCH_S_AT_45C * 2.0 ** ((45.0 - self.temperature_c()) / 10.0))
        else:
            self._run(button, STAGE_S[button])
        return ""

    def finish(self, button):
        b = self.board
        if button == "drain":
            b.wet = False
            return
        b.stage = self.after[button]
        b.wet = button == "rinse" or b.wet

    def state(self):
        s = super().state()
        if self.board:
            s.update(board=self.board.name, stage=self.board.stage, wet=self.board.wet,
                     temp_c=round(self.temperature_c(), 1))
        return s


class Assembler(Process):
    buttons = ("home", "drill", "pick", "solder", "print", "hold")

    def __init__(self, bus):
        super().__init__(bus, "assembler")
        self.board: Workpiece | None = None
        self.order, self.holes, self.footprints, self.pads = [], 0, {}, {}
        self.vias = 0
        self.solder_mm = 0.0
        self.next_part = None

    def load(self, path):
        """The files the server points it at: the placement order, the drill file's hole count, the BOM."""
        name = path.rstrip("/").rsplit("/", 1)[-1]
        disk = self.bus.store
        rows = list(csv.reader(io.StringIO(disk.get(f"{path}/{name}-pos.csv"))))[1:]
        self.order = [r[0] for r in rows]
        self.footprints = {r[0]: r[2] for r in rows}
        self.at = {r[0]: (float(r[3]), float(r[4])) for r in rows}
        edge = disk.get(f"{path}/{name}-Edge_Cuts.gbr")
        xy = [(int(m.group(1)) * 1e-6, int(m.group(2)) * 1e-6) for m in _GERBER_XY.finditer(edge)]
        self.size_mm = (max(p[0] for p in xy), max(p[1] for p in xy)) if xy else (100.0, 100.0)
        drill = disk.get(f"{path}/{name}.drl").splitlines()
        tools = {ln.split("C")[0]: float(ln.split("C")[1]) for ln in drill if ln.startswith("T") and "C" in ln}
        tool, self.holes, self.vias = None, 0, 0
        hits = []
        for ln in drill:
            if ln in tools:
                tool = ln
            elif ln.startswith("X"):
                x, y = (float(v) for v in ln[1:].split("Y"))
                hits.append((x, y))
                if tools.get(tool) == 0.5:                # the via size
                    self.vias += 1
                else:
                    self.holes += 1
        self.hits = _tour(hits)                           # the drill's path: nearest hole next
        job = self.bus.layouts.get(name)
        self.pads, self.pad_xy = {}, {}
        if job is not None:
            for ref, _num, x, y, *_ in job.pads:
                self.pads[ref] = self.pads.get(ref, 0) + 1
                self.pad_xy.setdefault(ref, []).append((x, y))

    def start(self, button):
        b = self.board
        if button == "home":
            if b is None or b.where != "assembler":
                fin = next((w for w in self.bus.boards_in_work.values()
                            if w.where == "etcher" and w.stage == "etched" and not w.wet), None)
                if fin is not None:
                    fin.where = "assembler"
                    self.board = fin
                    self.bus.etcher.board = None
                    self.bus.log.append(f"{fin.name}: carried from the etcher to the assembler's plate")
            self._run("home", HOME_S)
            return ""
        if b is None or b.where != "assembler":
            return "no board on the plate"
        if button == "drill":
            if b.stage != "etched":
                return f"needs an etched board, this one is {b.stage}"
            self._run("drill", self.holes * DRILL_S + self.vias * RIVET_S)
            if not self.bus.stock.take("rivet", self.vias):
                self.holding = f"out of rivet (needs {self.vias})"
            return ""
        if b.stage != "drilled":
            return f"needs a drilled board, this one is {b.stage}"
        if button == "pick":
            left = [r for r in self.order if r not in b.placed]
            if not left:
                return "every part is placed"
            ref = left[0]
            key = stock_mod.key_of(self.footprints[ref])
            if not self.bus.stock.take(key):
                self.holding = f"out of {key} for {ref}"
                self._run("pick", PICK_S)
                self.next_part = ref
                return ""
            self.next_part = ref
            self._run("pick", PICK_S)
            return ""
        if button == "solder":
            todo = [r for r in b.placed if r not in b.soldered]
            if not todo:
                return "nothing placed to solder"
            self.next_part = todo[0]
            self._run("solder", self.pads.get(todo[0], 2) * SOLDER_S_PAD)
            return ""
        if button in ("print", "hold"):
            return "" if button == "hold" else "no print job"
        return "unknown"

    def refill(self):
        """A bin was filled: a held pick goes on."""
        if self.holding and self.running == "pick" and self.next_part:
            key = stock_mod.key_of(self.footprints[self.next_part])
            if self.bus.stock.take(key):
                self.holding = ""
        elif self.holding.startswith("out of rivet") and self.bus.stock.take("rivet", self.vias):
            self.holding = ""

    def finish(self, button):
        b = self.board
        if button == "drill":
            b.stage = "drilled"
        elif button == "pick":
            b.placed.append(self.next_part)
        elif button == "solder":
            b.soldered.append(self.next_part)
            self.solder_mm += self.pads.get(self.next_part, 2) * SOLDER_MM_PAD
            if len(b.soldered) == len(self.order):
                b.where = "done"
                self.bus.log.append(f"{b.name}: every part placed and soldered")

    def state(self):
        s = super().state()
        if self.board:
            s.update(board=self.board.name, stage=self.board.stage, placed=len(self.board.placed),
                     soldered=len(self.board.soldered), of=len(self.order), solder_mm=round(self.solder_mm))
        return s


class FabBus:
    """The server's NIC to the machines: the etcher's and the assembler's controllers, and for every other machine
    its controls held as set (a lamp shows its switch)."""

    def __init__(self, stock=None):
        self.stock = stock or stock_mod.fabricator_stock()
        self.etcher, self.assembler = Etcher(self), Assembler(self)
        self.values = {}
        self.layouts = {}               # board name -> board_layout.Job (the files' source, for the board's mesh)
        self.boards_in_work = {}
        self.log = []
        self.clock = 0.0
        self.store = None

    def attach(self, server):
        self.store = server.store

    def __call__(self, machine, pin, value):
        proc = {"etcher": self.etcher, "assembler": self.assembler}.get(machine)
        if proc is not None:
            return proc.put(pin, value) if value is not None else proc.get(pin)
        key = f"{machine}.{pin}"
        if value is not None:
            self.values[key] = value
            return value
        if pin == "state":
            return {"machine": machine, "running": "", "fault": "", "holding": ""}
        if pin.startswith("indicators."):
            col = pin.split(".", 1)[1]
            return 1 if self.values.get(f"{machine}.controls.{col.removesuffix('_lamp')}") else 0
        return self.values.get(key, 0)

    def step(self, dt):
        self.clock += dt
        self.etcher.step(dt)
        self.assembler.step(dt)


def publish(server, job, files_dir):
    """A routed board's files onto the server's disk at /boards/<name>/, its layout known to the bus."""
    import pathlib
    name = job.design.name
    for f in pathlib.Path(files_dir).iterdir():
        if f.name.startswith(name):
            server.store.put(f"/boards/{name}/{f.name}", f.read_text())
    if hasattr(server.bus, "layouts"):
        server.bus.layouts[name] = job
    return f"/boards/{name}"


def workpiece_mesh(job, board: Workpiece, identity, origin, u, v):
    """The board as it stands in the fabricator: its stage, the parts placed and soldered so far."""
    import board_layout as bl
    stage = board.stage if board.stage != "drilled" or not board.placed else "drilled"
    return bl.board_mesh(job, identity, origin, u, v, stage=stage, placed=set(board.placed),
                         soldered=set(board.soldered), silkscreen=False)


def place_on(machine_mesh, job, board: Workpiece):
    """Replace the machine's stand-in workpiece (its board, its copper, its placed parts) with the real board, laid
    flat where the stand-in lay, its long side across."""
    import numpy as np
    ident = machine_mesh.parts[0].identity.split(".")[0]
    old = next(p for p in machine_mesh.parts if p.identity == f"{ident}.board")
    cx, cy, cz = old.position
    gone = {f"{ident}.board", f"{ident}.board_copper"}
    machine_mesh.parts = [p for p in machine_mesh.parts
                          if p.identity not in gone and not p.identity.startswith(f"{ident}.placed_")]
    d = job.design
    # x along the rack, y toward the back (-Z): the top face up
    origin = (cx - 0.5e-3 * d.width, cy + 0.0008, cz + 0.5e-3 * d.height)
    machine_mesh.parts += workpiece_mesh(job, board, f"{ident}.workpiece", origin, (1, 0, 0), (0, 0, -1))
    for p in machine_mesh.parts:                          # the plate's clamps close on the board's ends
        if p.identity in (f"{ident}.clamp_l", f"{ident}.clamp_r"):
            side = -1.0 if p.identity.endswith("_l") else 1.0
            p.position = (cx + side * (0.5e-3 * d.width + p.half_extent_m[0]), p.position[1], p.position[2])
    return machine_mesh


# ------------------------------------------------------------------------------------------ poses
# Where a machine's parts are at a moment comes from what it is doing and the job's files, never from a routine
# made for one board: the drill visits the drill file's holes, the pick nozzle goes from the part's stock to the
# placement file's position, the iron visits the part's pads, the UV head rasters the board's extent.

#: each tool's tip from the head's reference (the gantry carriage), along x; the head sits HEAD_DZ behind the beam
TOOL_DX = {"pick": -0.020, "solder": -0.006, "print": 0.008, "drill": 0.025}
HEAD_DZ = 0.016
UV_DX, UV_SPAN_Z = -0.006, 0.020                  # the UV window's offset on the etcher's head, the band it exposes
KIT_POCKET = 0.014                                # a kitting tray pocket's pitch


_GEOMETRY = {}


def assembler_geometry():
    """The assembler as built: its plate's centre and extent, each feeder's pick point (its tape's front end)."""
    if "assembler" not in _GEOMETRY:
        import fabricator
        m = fabricator.assembler()
        parts = {p.identity: p for p in m.parts}
        plate = parts["assembler.plate"]
        feeders = []
        for k in range(4):
            f = parts[f"assembler.feeder_{k}"]
            feeders.append((f.position[0] + f.half_extent_m[0], f.position[2]))
        _GEOMETRY["assembler"] = {"plate": plate.position, "plate_half": plate.half_extent_m, "feeders": feeders}
    return _GEOMETRY["assembler"]


def kit_pockets(stock):
    """The kitting tray at the plate's right end: a pocket for every stock item not on a reel, in stock order,
    its centre (x, z) in the rack's frame. What the operator kits from the hoppers and drawers for a job."""
    g = assembler_geometry()
    px, _, pz = g["plate"]
    hx, _, hz = g["plate_half"]
    keys = [i.key for i in stock.items.values() if not i.held.startswith("reel:")]
    x = px + hx - 0.012
    return {k: (x, pz + hz - 0.010 - j * KIT_POCKET) for j, k in enumerate(keys)}


def _source(bus, key):
    """Where the nozzle takes a part of this stock key: its reel's feeder, else its kitting pocket."""
    item = bus.stock.items.get(key)
    if item is not None and item.held.startswith("reel:"):
        return assembler_geometry()["feeders"][int(item.held.split(":")[1]) - 1]
    return kit_pockets(bus.stock).get(key, assembler_geometry()["plate"][::2])


def _on_plate(asm, xy):
    """A point on the board (mm from its lower left) in the rack's frame: the board centred on the plate, its x
    across, its y toward the back."""
    px, _, pz = assembler_geometry()["plate"]
    w, h = asm.size_mm
    return (px + 1e-3 * (xy[0] - 0.5 * w), pz - 1e-3 * (xy[1] - 0.5 * h))


def assembler_pose(asm):
    """fabricator.assembler's keyword arguments for the moment: the tool down and the head over its target."""
    g = assembler_geometry()
    px, _, pz = g["plate"]
    tool, target = "pick", (px - 0.10, pz + 0.04)          # parked: over the feeders' ends
    f = asm.progress()
    if asm.running == "drill" and getattr(asm, "hits", None):
        tool = "drill"
        target = _on_plate(asm, asm.hits[min(int(f * len(asm.hits)), len(asm.hits) - 1)])
    elif asm.running == "pick" and asm.next_part:
        tool = "pick"
        src = _source(asm.bus, stock_mod.key_of(asm.footprints[asm.next_part]))
        dst = _on_plate(asm, asm.at[asm.next_part])
        # out to the stock for the first half, then across to the board
        target = src if (f < 0.5 or asm.holding) else (src[0] + (dst[0] - src[0]) * (f - 0.5) / 0.5,
                                                         src[1] + (dst[1] - src[1]) * (f - 0.5) / 0.5)
    elif asm.running == "solder" and asm.next_part:
        tool = "solder"
        pads = asm.pad_xy.get(asm.next_part) or [asm.at[asm.next_part]]
        target = _on_plate(asm, pads[min(int(f * len(pads)), len(pads) - 1)])
    return {"tool": tool, "head": (target[0] - TOOL_DX[tool] - px, target[1] - HEAD_DZ - pz)}


def etcher_pose(et):
    """fabricator.etcher's keyword arguments: the door shut while it works, the bath's level, the head's place
    (rastering the board's extent during EXPOSE, parked at the back otherwise)."""
    f = et.progress()
    running = et.running
    door = 0.0 if running else 55.0
    level = 0.0
    if running in ("develop", "etch", "rinse"):
        level = 0.7
    elif running == "drain":
        level = 0.7 * (1.0 - f)
    head = (0.0, -0.06)
    if running == "expose" and et.board is not None:
        w, h = et.size_mm if hasattr(et, "size_mm") else (200.0, 100.0)
        passes = max(1, int(np.ceil(h * 1e-3 / UV_SPAN_Z)))
        k = min(int(f * passes), passes - 1)
        t = f * passes - k
        sweep = t if k % 2 == 0 else 1.0 - t            # back and forth, a band a pass
        x = 1e-3 * w * (sweep - 0.5)
        z = -1e-3 * h * ((k + 0.5) / passes - 0.5)
        head = (x - UV_DX, z - HEAD_DZ)
    return {"door_deg": door, "mode": "spray" if running == "etch" and et.controls.get("spray") else "bath",
            "level": level, "head": head}


def scene(bus):
    """The etcher and the assembler as they stand now: each built at its pose, the board where it is, at its
    stage, the kitting tray beside the assembler's board."""
    import fabricator
    import connector_bin as cbin
    import print_labels
    et, asm = bus.etcher, bus.assembler
    e = fabricator.etcher(**etcher_pose(et))
    if et.board is not None and et.board.where == "etcher" and et.board.name in bus.layouts:
        place_on(e, bus.layouts[et.board.name], et.board)
    a = fabricator.assembler(**assembler_pose(asm))
    if asm.board is not None and asm.board.where in ("assembler", "done") and asm.board.name in bus.layouts:
        place_on(a, bus.layouts[asm.board.name], asm.board)
    g = assembler_geometry()
    y = g["plate"][1] + g["plate_half"][1]
    pockets = kit_pockets(bus.stock)
    zs = [z for _, z in pockets.values()]
    x = next(iter(pockets.values()))[0]
    a.parts.append(cbin._box("assembler.kit_tray", (x, y + 0.002, 0.5 * (max(zs) + min(zs))),
                             (0.009, 0.002, 0.5 * (max(zs) - min(zs)) + 0.0075), np.eye(3), "polypropylene-black",
                             role="kit-tray", kit={k: bus.stock.items[k].count for k in pockets}))
    for k, (px, pz) in pockets.items():
        a.parts.append(cbin._box(f"assembler.kit_{k}", (px, y + 0.0042, pz), (0.0075, 0.0002, 0.0055), np.eye(3),
                                 "fr4-laminate" if bus.stock.items[k].count else "black_matte_paint",
                                 role="kit-pocket", stock=k))
        a.parts.append(print_labels.decal(f"assembler.kit_{k}_label", k.split("-")[0][:6].upper(),
                                          (px, y + 0.0046, pz), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]),
                                          0.0016, ink="pad-white"))
    return {"etcher": e, "assembler": a}
