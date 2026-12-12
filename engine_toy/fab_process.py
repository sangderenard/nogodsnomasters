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
import math
import io
from dataclasses import dataclass, field

import re

import numpy as np

import gantry_motion as gm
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
SOAK_S = {"develop": 60.0, "rinse": 60.0}
DRY_S = 20.0                 # air off the bubblers after the drain
SOLDER_S_PAD = 1.2           # the iron's dwell on a pad while the wire feeds
SOLDER_MM_PAD = 6.0          # solder wire a joint takes
PRESS_S = 0.6                # a rivet pressed home
VIA_MM = 0.5                 # the drill file's via tool
UV_SCAN_M_S = 0.004          # the UV window's scan speed: a point under it gets about 4 s
UV_DX, UV_SPAN_Z = -0.006, 0.020   # the UV window's offset on the etcher's head, the band it exposes a pass
FILL_LEVEL = 0.7             # the bath over the board


@dataclass
class Workpiece:
    name: str                   # the board's name
    path: str                   # where its files are on the server's disk
    stage: str = "coated"
    wet: bool = False
    placed: list = field(default_factory=list)
    soldered: list = field(default_factory=list)
    where: str = "etcher"
    holes: list = field(default_factory=list)       # (x, y) mm drilled so far
    riveted: list = field(default_factory=list)     # (x, y) mm vias with their rivet set
    tinned: dict = field(default_factory=dict)      # ref -> pads soldered so far


class Process:
    """A machine's controller: its controls, its lamps, its axes and the program it is running on them.

    A button starts a program built from the job's files and the machine as built; how long it takes is how long
    its axes take to do it. A step's effect on the workpiece happens at the moment in the program where the tool
    does it."""
    buttons = ()

    def __init__(self, bus, name, axes):
        self.bus, self.name = bus, name
        self.controls = {}
        self.motion = gm.Motion(axes)
        self.running = None
        self.fault = ""
        self.path = None

    @property
    def holding(self):
        return self.motion.held

    @property
    def axes(self):
        return {k: a.pos for k, a in self.motion.axes.items()}

    def _run(self, name, ops):
        self.running = name
        self.motion.run(list(ops) + [("do", self._done)])

    def _done(self):
        self.running = None
        return ""

    def progress(self):
        """How far through its program it is, 0..1, by time."""
        if not self.running:
            return 0.0
        left = self.motion.estimate()
        return self.motion.elapsed / max(self.motion.elapsed + left, 1e-9)

    def put(self, pin, value):
        kind, _, name = pin.partition(".")
        if pin == "job":
            self.path = value
            self.fault = ""
            self.load(value)
            return value
        self.controls[name] = value
        if name == "hold":
            self.motion.paused = bool(value)
            return value
        if name in self.buttons and value and self.running is None:
            self.fault = ""
            why = self.start(name)
            if why:
                self.fault = f"{name}: {why}"
        return value

    def get(self, pin):
        if pin == "state":
            return self.state()
        if pin.startswith("indicators."):
            col = pin.split(".", 1)[1]
            if col == "hold_lamp":
                return 1 if (self.holding or self.motion.paused) else 0
            return 1 if self.running and col == f"{self.running}_lamp" else 0
        return self.controls.get(pin.split(".", 1)[1], 0)

    def step(self, dt):
        self.motion.step(dt)

    def state(self):
        return {"machine": self.name, "running": self.running or "",
                "left_s": round(self.motion.estimate(), 1) if self.running else 0.0,
                "fault": self.fault, "holding": self.holding,
                "axes": {k: round(v, 4) for k, v in self.axes.items()}}

    def load(self, path):
        pass


def _edge_size(disk, path, name):
    edge = disk.get(f"{path}/{name}-Edge_Cuts.gbr")
    xy = [(int(m.group(1)) * 1e-6, int(m.group(2)) * 1e-6) for m in _GERBER_XY.finditer(edge)]
    return (max(p[0] for p in xy), max(p[1] for p in xy)) if xy else (100.0, 100.0)


class Etcher(Process):
    """Door, pump and UV head. EXPOSE shuts the door and rasters the UV window over the board's extent at its scan
    speed; DEVELOP, ETCH and RINSE pump their liquid up over the board, soak, and (but the rinse) pump it back;
    DRAIN lets the rinse out and dries the board on the bubblers' air."""
    buttons = ("expose", "develop", "etch", "rinse", "drain")
    order = {"expose": "coated", "develop": "exposed", "etch": "developed", "rinse": "unstripped"}
    after = {"expose": "exposed", "develop": "developed", "etch": "unstripped", "rinse": "etched"}
    liquid_of = {"develop": "developer", "etch": "etchant", "rinse": "rinse"}
    PARK = (0.0, -0.06)

    def __init__(self, bus):
        super().__init__(bus, "etcher", {
            "door": gm.Axis("door", 55.0, 40.0, 80.0, 0.0, 95.0),          # degrees open
            "level": gm.Axis("level", 0.0, 0.0175, 0.05, 0.0, 1.0),       # the bath's level, of the tank's depth
            "hx": gm.Axis("hx", self.PARK[0], 0.10, 1.0, -0.16, 0.16),     # the head over the tank, from its centre
            "hz": gm.Axis("hz", self.PARK[1], 0.10, 1.0, -0.09, 0.09)})
        self.board: Workpiece | None = None
        self.liquid = "etchant"
        self.controls.update(temp=0.6, time=0.35, vent=False)
        self.size_mm = (100.0, 100.0)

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
        self.size_mm = _edge_size(self.bus.store, path, name)
        self.board = Workpiece(name, path)
        self.bus.boards_in_work[name] = self.board

    def _set(self, **kw):
        def act():
            for k, v in kw.items():
                setattr(self.board, k, v)
            return ""
        return ("do", act)

    def _liquid(self, what):
        def act():
            self.liquid = what
            return ""
        return ("do", act)

    def start(self, button):
        b = self.board
        if b is None or b.where != "etcher":
            return "no board in the tank"
        shut, open_ = ("move", {"door": 0.0}), ("move", {"door": 55.0})
        if button == "drain":
            if not b.wet:
                return "nothing to drain"
            self._run("drain", [shut, ("move", {"level": 0.0}), ("dwell", DRY_S), self._set(wet=False), open_])
            return ""
        if b.stage != self.order[button]:
            return f"needs a {self.order[button]} board, this one is {b.stage}"
        if button == "expose":
            w, h = (1e-3 * v for v in self.size_mm)
            passes = max(1, math.ceil(h / UV_SPAN_Z))
            ops = [shut]
            for k in range(passes):                       # back and forth, a band a pass
                z = -h * ((k + 0.5) / passes - 0.5) - HEAD_DZ
                xs = (-0.5 * w - UV_DX, 0.5 * w - UV_DX)
                a, c = xs if k % 2 == 0 else xs[::-1]
                ops += [("move", {"hx": a, "hz": z}), ("move", {"hx": c}, UV_SCAN_M_S / 0.10)]
            ops += [("move", {"hx": self.PARK[0], "hz": self.PARK[1]}), self._set(stage="exposed"), open_]
            self._run("expose", ops)
            return ""
        soak = (ETCH_S_AT_45C * 2.0 ** ((45.0 - self.temperature_c()) / 10.0) if button == "etch"
                else SOAK_S[button])
        ops = [shut, self._liquid(self.liquid_of[button]), ("move", {"level": FILL_LEVEL}), ("dwell", soak),
               self._set(stage=self.after[button])]
        if button == "rinse":
            ops += [self._set(wet=True)]                  # the board stays under the rinse till DRAIN
        else:
            ops += [("move", {"level": 0.0}), open_]      # pumped back to its reservoir
        self._run(button, ops)
        return ""

    def state(self):
        s = super().state()
        s.update(liquid=self.liquid)
        if self.board:
            s.update(board=self.board.name, stage=self.board.stage, wet=self.board.wet,
                     temp_c=round(self.temperature_c(), 1))
        return s


class Assembler(Process):
    """One head over the plate, four tools on it. HOME homes the axes (and takes the etched board when one is
    waiting); DRILL drills every hole of the drill file along a nearest-next path, then sets a rivet in each via;
    PICK takes the next part of the placement file from where its stock is and sets it on its footprint; SOLDER
    puts the iron on each pad of the next placed part. HOLD stops the axes where they are."""
    buttons = ("home", "drill", "pick", "solder", "print")

    def __init__(self, bus):
        g = assembler_geometry()
        super().__init__(bus, "assembler", {
            "hx": gm.Axis("hx", *g["park"][:1], 0.20, 2.0, -0.20, 0.17),   # the head from the plate's centre
            "hz": gm.Axis("hz", g["park"][1], 0.20, 2.0, -0.09, 0.07),
            "down": gm.Axis("down", 0.0, 2.0, 30.0, 0.0, 1.0)})             # the tool's stroke let down
        self.tool, self.spindle, self.carrying = "pick", False, None
        self.board: Workpiece | None = None
        self.order, self.footprints, self.at = [], {}, {}
        self.hits, self.vias = [], []
        self.pad_xy = {}
        self.solder_mm = 0.0
        self.next_part = None
        self.size_mm = (100.0, 100.0)
        self.controls.update(speed=0.5, iron=0.7)

    def load(self, path):
        """The files the server points it at: the placement file, the board's edge, the drill file."""
        name = path.rstrip("/").rsplit("/", 1)[-1]
        disk = self.bus.store
        rows = list(csv.reader(io.StringIO(disk.get(f"{path}/{name}-pos.csv"))))[1:]
        self.order = [r[0] for r in rows]
        self.footprints = {r[0]: r[2] for r in rows}
        self.at = {r[0]: (float(r[3]), float(r[4])) for r in rows}
        self.size_mm = _edge_size(disk, path, name)
        drill = disk.get(f"{path}/{name}.drl").splitlines()
        tools = {ln.split("C")[0]: float(ln.split("C")[1]) for ln in drill if ln.startswith("T") and "C" in ln}
        tool, hits, vias = None, [], []
        for ln in drill:
            if ln in tools:
                tool = ln
            elif ln.startswith("X"):
                x, y = (float(v) for v in ln[1:].split("Y"))
                hits.append((x, y))
                if tools.get(tool) == VIA_MM:
                    vias.append((x, y))
        self.hits = _tour(hits)                           # the drill's path: nearest hole next
        self.vias = _tour(vias)
        job = self.bus.layouts.get(name)
        self.pad_xy = {}
        if job is not None:
            for ref, _num, x, y, *_ in job.pads:
                self.pad_xy.setdefault(ref, []).append((x, y))

    # ---- the program's pieces
    def _scale(self):
        return 0.25 + 1.5 * float(self.controls.get("speed", 0.5))

    def _over(self, tool, point):
        """The head's (hx, hz) that puts `tool`'s tip over a point (rack x, z)."""
        px, _, pz = assembler_geometry()["plate"]
        return {"hx": point[0] - TOOL_DX[tool] - px, "hz": point[1] - HEAD_DZ - pz}

    def _go(self, tool, point):
        return ("move", self._over(tool, point), self._scale())

    def _select(self, tool, spindle=False):
        def act():
            self.tool, self.spindle = tool, spindle
            return ""
        return [("move", {"down": 0.0}), ("do", act)]

    def _do(self, fn):
        return ("do", fn)

    def start(self, button):
        b = self.board
        if button == "home":
            def take_board():
                fin = next((w for w in self.bus.boards_in_work.values()
                            if w.where == "etcher" and w.stage == "etched" and not w.wet), None)
                if fin is not None and (b is None or b.where != "assembler"):
                    fin.where = "assembler"
                    self.board = fin
                    self.bus.etcher.board = None
                    self.bus.log.append(f"{fin.name}: carried from the etcher to the assembler's plate")
                return ""
            park = assembler_geometry()["park"]
            self._run("home", self._select("pick") + [("move", {"hx": park[0], "hz": park[1]}), ("do", take_board)])
            return ""
        if b is None or b.where != "assembler":
            return "no board in the clamps"
        if button == "drill":
            if b.stage != "etched":
                return f"needs an etched board, this one is {b.stage}"
            ops = self._select("drill", spindle=True)
            for hit in self.hits:
                def bored(h=hit):
                    b.holes.append(h)
                    return ""
                ops += [self._go("drill", _on_plate(self, hit)),
                        ("move", {"down": 1.0}, 0.10),            # the plunge at its feed
                        ("do", bored), ("move", {"down": 0.0})]
            ops += self._select("pick")
            src = _source(self.bus, "rivet")
            for via in self.vias:
                def take(v=via):
                    return "" if self.bus.stock.take("rivet") else "out of rivet"

                def hold(v=via):
                    self.carrying = "rivet"
                    return ""

                def set_(v=via):
                    self.carrying = None
                    b.riveted.append(v)
                    return ""
                ops += [self._go("pick", src), ("move", {"down": 1.0}), ("do", take), ("do", hold),
                        ("move", {"down": 0.0}), self._go("pick", _on_plate(self, via)),
                        ("move", {"down": 1.0}), ("dwell", PRESS_S), ("do", set_), ("move", {"down": 0.0})]

            def drilled():
                b.stage = "drilled"
                return ""
            self._run("drill", ops + [("do", drilled)])
            return ""
        if b.stage != "drilled":
            return f"needs a drilled board, this one is {b.stage}"
        if button == "pick":
            left = [r for r in self.order if r not in b.placed]
            if not left:
                return "every part is placed"
            ref = left[0]
            key = stock_mod.key_of(self.footprints[ref])
            self.next_part = ref

            def take():
                return "" if self.bus.stock.take(key) else f"out of {key} for {ref}"

            def lift():
                self.carrying = ref
                return ""

            def release():
                self.carrying = None
                b.placed.append(ref)
                return ""
            self._run("pick", self._select("pick") + [
                self._go("pick", _source(self.bus, key)), ("move", {"down": 1.0}), ("do", take), ("do", lift),
                ("move", {"down": 0.0}), self._go("pick", _on_plate(self, self.at[ref])),
                ("move", {"down": 1.0}), ("do", release), ("move", {"down": 0.0})])
            return ""
        if button == "solder":
            todo = [r for r in b.placed if r not in b.soldered]
            if not todo:
                return "nothing placed to solder"
            ref = todo[0]
            self.next_part = ref
            ops = self._select("solder")
            pads = self.pad_xy.get(ref) or [self.at[ref]]
            for pad in pads:
                def joint(r=ref):
                    b.tinned[r] = b.tinned.get(r, 0) + 1
                    self.solder_mm += SOLDER_MM_PAD
                    return ""
                ops += [self._go("solder", _on_plate(self, pad)), ("move", {"down": 1.0}),
                        ("dwell", SOLDER_S_PAD), ("do", joint), ("move", {"down": 0.0})]

            def done():
                b.soldered.append(ref)
                if len(b.soldered) == len(self.order):
                    b.where = "done"
                    self.bus.log.append(f"{b.name}: every part placed and soldered")
                return ""
            self._run("solder", ops + [("do", done)])
            return ""
        if button == "print":
            return "no print job"
        return "unknown"

    def refill(self):
        """A bin was filled: a held pick tries its stock again on the next tick by itself."""
        return self.holding

    def state(self):
        s = super().state()
        s.update(tool=self.tool, spindle=self.spindle, carrying=self.carrying or "")
        if self.board:
            s.update(board=self.board.name, stage=self.board.stage, drilled=len(self.board.holes),
                     of_holes=len(self.hits), placed=len(self.board.placed), soldered=len(self.board.soldered),
                     of=len(self.order), solder_mm=round(self.solder_mm))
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
    extra = {}
    if board.stage == "etched" and (board.holes or board.riveted):      # being drilled: the holes so far
        extra = {"holes": list(board.holes), "riveted": list(board.riveted)}
    return bl.board_mesh(job, identity, origin, u, v, stage=board.stage, placed=set(board.placed),
                         soldered=set(board.soldered), silkscreen=False, **extra)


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


# ------------------------------------------------------------------------------------------ geometry
# Where the machines' things are as built: the tools on the assembler's head, its plate, its feeders, the kitting
# tray. The controllers move to these; nothing here is made for one board.

#: each tool's tip from the head's reference (the gantry carriage), along x; the head sits HEAD_DZ behind the beam
TOOL_DX = {"pick": -0.020, "solder": -0.006, "print": 0.008, "drill": 0.025}
HEAD_DZ = 0.016
KIT_POCKET = 0.014                                # a kitting tray pocket's pitch


_GEOMETRY = {}


def assembler_geometry():
    """The assembler as built: its plate's centre and extent, each feeder's pick point (its tape's front end),
    the head's park (the pick nozzle over the feeders' ends)."""
    if "assembler" not in _GEOMETRY:
        import fabricator
        m = fabricator.assembler()
        parts = {p.identity: p for p in m.parts}
        plate = parts["assembler.plate"]
        feeders = []
        for k in range(4):
            f = parts[f"assembler.feeder_{k}"]
            feeders.append((f.position[0] + f.half_extent_m[0] - 0.004, f.position[2]))
        park = (-0.10 - TOOL_DX["pick"], 0.04 - HEAD_DZ)
        _GEOMETRY["assembler"] = {"plate": plate.position, "plate_half": plate.half_extent_m, "feeders": feeders,
                                  "park": park}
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
    """fabricator.assembler's keyword arguments read off the controller's axes as they are."""
    ax = asm.axes
    return {"tool": asm.tool, "head": (ax["hx"], ax["hz"]), "down": ax["down"], "spindle": asm.spindle}


def etcher_pose(et):
    """fabricator.etcher's keyword arguments read off its axes: door, bath level and liquid, head."""
    ax = et.axes
    return {"door_deg": ax["door"], "mode": "bath", "level": ax["level"], "head": (ax["hx"], ax["hz"]),
            "liquid": et.liquid}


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
    if asm.carrying:                                      # what the nozzle holds, hanging under its tip
        tip = next(p for p in a.parts if p.identity == "assembler.tool_pick")
        reach = 0.012 + 0.018 * asm.axes["down"] if asm.tool == "pick" else 0.012
        tx, ty, tz = tip.position[0], tip.position[1] - reach, tip.position[2]
        job = bus.layouts.get(asm.board.name) if asm.board else None
        comp = next((c for c in job.design.components if c.ref == asm.carrying), None) if job else None
        if comp is None:                                  # a rivet
            a.parts.append(cbin._lathe("assembler.carried", (tx, ty - 0.0018, tz), (0.0, 1.0, 0.0),
                                       [(0.0, 0.0), (0.0, 0.0003), (0.0016, 0.0003), (0.0016, 0.0006),
                                        (0.0018, 0.0006), (0.0018, 0.0)], "tinned-copper", role="carried"))
        else:
            import board_layout as bl
            h = 0.0081 if comp.footprint.name.startswith("7SEG") else 1e-3 * getattr(comp.footprint, "height", 3.5)
            base = np.array([tx, ty - h, tz])
            u, v, n = np.array([1.0, 0, 0]), np.array([0, 0, -1.0]), np.array([0, 1.0, 0])
            cx, cy = comp.at

            def at(x, y, z=0.0):
                return tuple((base + u * (x - cx) * 1e-3 + v * (y - cy) * 1e-3 + n * z).tolist())
            a.parts += bl._part_mesh(comp, "assembler.carried", at, u, v, n)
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
