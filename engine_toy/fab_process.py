"""The etcher and the assembler as physical machines, each run by its controller board's chips (fab_chips).

Every tick (fab_chips.PERIOD_S) a machine's controller table runs as nodus would run it (pcb.tick: its python chips
in their sockets, in trace order): the planner turns the job's files into a kpath tape, the motion chip moves the
axes along it, the firmware runs the panel. This module is only what the chips cannot be: the machine itself.
The axes are where the motion chip puts them; what the tools do happens where the tools are:

  etcher     a blank is taken from its stack when the network board hands it a job. Under the UV window (the UV on,
             the door shut) each part of the board takes its dose: once all of it has had enough, it is exposed.
             Under a liquid it soaks: developer develops an exposed board, etchant (its time set by the bath's
             temperature) etches a developed one, the rinse strips and rinses an etched one; out of the rinse, with
             the bubblers' air on, it dries.
  assembler  HOME's end takes the etcher's finished board onto the plate (the operator carries it across). A plunge
             bores a hole where the bit is; the nozzle down on a reel's tape or a kit pocket picks up a part if the
             stock has one (the vacuum switch says so; till then the firmware holds); let go over the board, the
             part lands where it is, and counts if that is its footprint; the iron dwelling on a pad tins it; a
             rivet pressed at a via sets it.

The network board's REST endpoints are the controller's pins: buttons and knobs in, lamps out, PUT /job hands the
files over (the drill, placement, copper and edge files: what the planner reads), GET /state reads the firmware's
state and the machine's.
"""
from __future__ import annotations

import copy
import csv
import io
import math
from dataclasses import dataclass, field
from functools import lru_cache

import re

import numpy as np

import fab_chips as fc
import fab_support
import fab_kpath as kp
import pcb
import stock as stock_mod

_GERBER_XY = re.compile(r"X(-?\d+)Y(-?\d+)D0[12]")

#: what the etcher's chemistry needs (a little under what its planner gives each soak)
DOSE_S = 3.0                 # UV seconds a point of the resist needs
DEVELOP_S, RINSE_S = 50.0, 45.0
DRY_S = 15.0
SOLDER_MM_PAD = 6.0          # solder wire a joint takes
BOARD_LEVEL = 0.30           # the board sits this far up the tank: a bath over it soaks it


def etch_s(temp_c):
    return 0.9 * fc.ETCH_S_AT_45C * 2.0 ** ((45.0 - temp_c) / 10.0)


#: a reel feeder: the time to index its tape one pocket, the pocket pitch, and the reel's hub radius (the turn
#: per pocket fed is pitch / radius, a little more than it really is once tape is wound on, which reads fine)
FEEDER_INDEX_S, REEL_PITCH_M, REEL_HUB_M = 0.3, 0.004, 0.010
INK_SLOP_MM = 0.05            # how far off its dot a jet's drop may land and still make it


@dataclass
class Workpiece:
    name: str                   # the board's name
    path: str                   # where its files are on the server's disk
    stage: str = "coated"
    wet: bool = False
    placed: list = field(default_factory=list)
    soldered: list = field(default_factory=list)
    where: str = "etcher"
    fabrication_key: str = ""
    holes: list = field(default_factory=list)       # (x, y) mm bored so far
    riveted: list = field(default_factory=list)     # (x, y) mm vias with their rivet set
    cut: list = field(default_factory=list)         # the ends of the outline's cuts reached so far: (x, y) mm
    tinned: dict = field(default_factory=dict)      # ref -> pads soldered so far
    soak: dict = field(default_factory=dict)        # liquid -> seconds under it this stage
    dose: object = None                             # UV seconds a cell of a 2 mm grid over the board
    dry: float = 0.0
    inked: set = field(default_factory=set)         # legend dots printed: (x, y) mm, rounded to 1 um
    stroked: set = field(default_factory=set)       # legend outline strokes printed: their index


class Machine:
    """A machine: its controller's table (pcb.tick over its board), its panel's inputs, its sensors."""
    ops = ()
    buttons_pin = ()

    def __init__(self, bus, name, controller: pcb.Machine, axes, setup=""):
        self.bus, self.name = bus, name
        self.controller = controller
        pcb.check_python_chips(controller)
        pcb.check_ribbons(controller)
        pcb.check_memory(controller)
        self.memory = pcb.memories(controller)              # this unit's memory chips' contents
        self.setup = setup
        self.runners = fc.runners(self.memory["jobmem"], setup)
        self.powered = True
        self.hung = False                                   # its controller stopped (a crashed firmware): no ticks
        self.beat = 0                                       # controller ticks since power on: the heartbeat
        self.fields = {}
        self.inputs = {}
        self.controls = {}
        self.axis_names = axes
        self.board: Workpiece | None = None
        self.path = None
        self.world_fault = ""
        self._seen = None
        self.fields["motion.base"] = list(self.home_axes())
        self.offset = [0.0] * len(axes)                     # where each axis really is, less where the controller
        self._clock = 0.0                                    # counts it: nonzero till a homing cycle latches it

    def home_axes(self):
        return [0.0] * len(self.axis_names)

    # ---- the REST pins
    def put(self, pin, value):
        _kind, _, name = pin.partition(".")
        if pin == "job":
            self.path = value
            self.world_fault = ""
            self.load(value)
            return value
        self.controls[name] = value
        return value

    def get(self, pin):
        if not self.powered:
            return None                                     # no answer from a machine with its power off
        if pin == "state":
            return self.state()
        if pin.startswith("indicators."):
            col = pin.split(".", 1)[1]
            if col == "hold_lamp":
                return int(bool(self.fields.get("firmware.hold_lamp", 0)) or bool(self.controls.get("hold")))
            # lit while it runs, or while its press waits on the button's input for the controller to take it
            pressed = self.controls.get(col.removesuffix("_lamp").replace("print", "print"))
            return int(bool(self.fields.get(f"firmware.{col}", 0)) or bool(pressed))
        return self.controls.get(pin.split(".", 1)[1], 0)

    def _panel(self):
        for b in self.ops:
            pin = "print_" if b == "print" else b
            self.inputs[f"firmware.{pin}"] = 1 if self.controls.get(b) else 0
        self.inputs["motion.hold"] = 1 if self.controls.get("hold") else 0

    # ---- power (its PDU outlet) and the EEPROM checkpoint
    def power(self, on):
        """Its outlet switched. Off: the controller stops, its volatile memory (the job's SRAM, the planner's
        plan) is lost. On: the controller boots, the firmware's kept state restored from the EEPROM; the motors
        hold where they stopped. A part on the nozzle drops when the vacuum dies."""
        on = bool(on)
        if on == self.powered:
            return
        if not on:
            for mem in self.memory.values():
                mem.power_off()
            self.powered = False
            self.on_power_loss()
            return
        real = list(self.axes.values())                     # the motors hold where they stopped; the step
        homing = self.controller.chips()["motion"].settings  # counters start again from the home coordinates
        counted = [h if d else r for r, h, d in zip(real, homing["home"], homing["seek_dir"])]
        self.offset = [r - c for r, c in zip(real, counted)]
        self.fields = {"motion.base": counted}
        nv = self.memory.get("nvram")
        if nv is not None:
            self.fields.update(nv.read(1, {}) or {})
        self.runners = fc.runners(self.memory["jobmem"], self.setup)
        self.inputs = {}
        for b in self.ops:                                  # the knobs stay where they are set; no press is pending
            self.controls[b] = 0
        self.powered, self.hung, self.beat, self._clock, self._seen = True, False, 0, 0.0, None

    def on_power_loss(self):
        pass

    def _checkpoint(self):
        nv = self.memory.get("nvram")
        if nv is None:
            return
        keeps = self.controller.chips()["nvram"].settings.get("keeps", ())
        nv.update(1, {k: self.fields.get(k, 0) for k in keeps})

    def step(self, dt):
        """dt seconds of the machine: its controller's ticks, the physics after each."""
        if not self.powered or self.hung:
            self.physics(dt) if self.powered else None     # a hung controller: the world goes on, no one steers
            return
        self._clock += dt
        while self._clock >= fc.PERIOD_S - 1e-9:
            self._clock -= fc.PERIOD_S
            panel = self._begin_controller_turn()
            pcb.tick(self.controller, self.fields, self.inputs, self.runners)
            self._finish_controller_turn(*panel)

    def _begin_controller_turn(self):
        self._panel()
        self.inputs["motion.switch"] = self._switches()
        return (self.fields.get("firmware.request", 0), list(self.axes.values()),
                int(self.fields.get("motion.found", 0) or 0))

    def _finish_controller_turn(self, before, real, found):
        latched = int(self.fields.get("motion.found", 0) or 0) & ~found
        if latched:                                     # a counter set on its switch: the motor did not move
            pos = self.fields.get("motion.pos") or self.fields.get("motion.base")
            for k in range(len(self.offset)):
                if latched >> k & 1:
                    self.offset[k] = real[k] - pos[k]
        self.beat += 1
        self._checkpoint()
        self.physics(fc.PERIOD_S)
        if self.fields.get("firmware.request", 0) != before:    # the press was taken: the button lets go
            for b in self.ops:
                self.controls[b] = 0

    # ---- reading the chips
    @property
    def axes(self):
        """Where the axes really are: the controller's count plus what it lost when its power went."""
        pos = self.fields.get("motion.pos") or self.fields.get("motion.base")
        return dict(zip(self.axis_names, (p + o for p, o in zip(pos, self.offset))))

    def _switches(self):
        """The home switches, half flags: 1 on the home side of each motor axis's home position."""
        st = self.controller.chips()["motion"].settings
        out = 0
        for k, (x, h, d) in enumerate(zip(self.axes.values(), st["home"], st["seek_dir"])):
            if d and (x - h) * d >= -1e-12:
                out |= 1 << k
        return out

    @property
    def running(self):
        op = int(self.fields.get("firmware.op", 0) or 0)
        return self.ops[op - 1] if op else None

    @property
    def holding(self):
        if self.fields.get("firmware.hold_lamp"):
            return self.hold_reason()
        return ""

    def hold_reason(self):
        return "waiting"

    def progress(self):
        t = kp.unpack(self.fields.get("cam.tape"))
        if not self.running or t is None:
            return 0.0
        cur = int(self.fields.get("motion.cursor", 0))
        done = sum(t[4]["dt"][:cur]) + float(self.fields.get("motion.t_in", 0.0))
        return done / max(sum(t[4]["dt"]), 1e-9)

    def state(self):
        fault = {0: "", 1: "every part is done", 2: "nothing to do"}.get(int(self.fields.get("firmware.fault", 0)), "")
        tape = self.fields.get("cam.tape")
        left = 0.0
        if self.running and tape is not None and len(tape):
            left = kp.duration(tape) * (1.0 - self.progress())
        return {"machine": self.name, "beat": self.beat, "running": self.running or "", "left_s": round(left, 1),
                "fault": self.world_fault or fault, "holding": self.holding,
                "homing": bool(self.fields.get("firmware.seek", 0)),
                "axes": {k: round(float(v), 4) for k, v in self.axes.items()}}

    def tool(self):
        return (int(self.fields.get("motion.tool_mode", 0) or 0), int(self.fields.get("motion.tool_id", 0) or 0),
                float(self.fields.get("motion.tool_power", 0.0) or 0.0))

    def event(self):
        """The event the motion chip raises, once per raising: (sync, token) or None."""
        ev = int(self.fields.get("motion.event", 0) or 0)
        if not ev:
            self._seen = None
            return None
        key = (self.fields.get("motion.serial"), self.fields.get("motion.cursor"))
        if key == self._seen:
            return None
        self._seen = key
        return ev, int(self.fields.get("motion.token", 0) or 0)

    def load(self, path):
        pass

    def physics(self, dt):
        pass

    def _take_job(self, path, files):
        """The network board's PUT /job: the REST chip writes the job's files, fetched from the server's disk,
        into the job memory; the memory's handle rides the ribbon to the planner's job pin."""
        name = path.rstrip("/").rsplit("/", 1)[-1]
        got = {k: self.bus.store.get(f"{path}/{name}{suffix}") for k, suffix in files.items()}
        mem = self.memory["jobmem"]
        for h in list(mem.cells):                           # the previous job is freed first
            mem.free(h)
        mem.store(self.fields, got)
        self.fields["rest.job"] = path
        return got


def _edge(disk, path, name):
    return fc.edge_size(disk.get(f"{path}/{name}-Edge_Cuts.gbr").encode())


class Etcher(Machine):
    ops = fc.ETCH_OPS

    def __init__(self, bus, controller=None):
        super().__init__(bus, "etcher", controller or fc.etcher_machine(), ("door", "level", "hx", "hz"))
        self.controls.update(temp=0.6, time=0.35, vent=False)
        self.size_mm = (100.0, 100.0)
        self.waiting_reservoir = ""

    def home_axes(self):
        return [fc.DOOR_OPEN, 0.0, fc.ETCHER_PARK[0], fc.ETCHER_PARK[1]]

    @property
    def liquid(self):
        mode, tid, _p = self.tool()
        return getattr(self, "_liquid", "etchant") if mode != kp.TOOL_PUMP else fc.RESERVOIRS[tid]

    def temperature_c(self):
        return 20.0 + 40.0 * float(self.controls.get("temp", 0.6))

    def _panel(self):
        super()._panel()
        self.inputs["firmware.temp"] = float(self.controls.get("temp", 0.6))
        self.waiting_reservoir = ""
        for operation, liquid in fc.ETCH_BATHS.items():
            pin = f"firmware.{operation}"
            supply = self.bus.stock.items.get(liquid)
            if self.inputs[pin] and (supply is None or supply.count == 0):
                self.inputs[pin] = 0
                self.waiting_reservoir = liquid

    @property
    def holding(self):
        if self.powered and self.waiting_reservoir:
            return f"load at etcher:{self.waiting_reservoir}"
        return super().holding

    def load(self, path):
        if self.board is not None and self.board.where == "etcher":
            self.world_fault = f"job: {self.board.name} is still in the tank"
            return
        if not self.bus.stock.take("blank"):
            self.world_fault = "job: no blanks"
            return
        name = path.rstrip("/").rsplit("/", 1)[-1]
        files = self._take_job(path, fc.ETCH_FILES)
        self.size_mm = fc.edge_size(files["edge"])
        self.board = Workpiece(name,path,fabrication_key=self.bus.fabrication_keys.get(path,""))
        w, h = self.size_mm
        self.board.dose = np.zeros((max(1, int(math.ceil(h / 2))), max(1, int(math.ceil(w / 2)))))
        self._liquid = "etchant"

    def physics(self, dt):
        b = self.board
        ax = self.axes
        mode, tid, power = self.tool()
        if mode == kp.TOOL_PUMP:
            self._liquid = fc.RESERVOIRS[tid]
        if b is None or b.where != "etcher":
            return
        # UV: the window over the board, the door shut
        if mode == kp.TOOL_UV and power > 0 and ax["door"] < 1.0 and b.stage == "coated":
            w, h = self.size_mm
            wx = 1e3 * (ax["hx"] + fc.UV_DX) + 0.5 * w        # the window's centre, board mm
            wy = 0.5 * h - 1e3 * (ax["hz"] + fc.HEAD_DZ)
            rows, cols = b.dose.shape
            xs = (np.arange(cols) + 0.5) * w / cols
            ys = (np.arange(rows) + 0.5) * h / rows
            under = (np.abs(ys[:, None] - wy) <= 0.5e3 * fc.UV_SPAN_Z) & (np.abs(xs[None, :] - wx) <= 1e3 * fc.UV_HALF_X)
            b.dose[under] += dt * power
            if (b.dose >= DOSE_S).all():
                b.stage = "exposed"
        # the bath
        submerged = ax["level"] >= BOARD_LEVEL
        if submerged:
            liquid = self._liquid
            b.soak[liquid] = b.soak.get(liquid, 0.0) + dt
            b.wet, b.dry = True, 0.0
            if liquid == "developer" and b.stage == "exposed" and b.soak[liquid] >= DEVELOP_S:
                b.stage, b.soak = "developed", {}
            elif liquid == "etchant" and b.stage == "developed" and b.soak[liquid] >= etch_s(self.temperature_c()):
                b.stage, b.soak = "unstripped", {}
            elif liquid == "rinse" and b.stage == "unstripped" and b.soak[liquid] >= RINSE_S:
                b.stage, b.soak = "etched", {}
        elif b.wet and self._liquid == "rinse" and mode == kp.TOOL_OFF and power > 0:
            b.dry += dt                                        # the bubblers' air over the drained board
            if b.dry >= DRY_S:
                b.wet = False
        elif b.wet and self._liquid != "rinse":
            b.wet = False                                      # a chemical drips off as it is pumped back

    def state(self):
        s = super().state()
        s.update(liquid=self._liquid if hasattr(self, "_liquid") else "", level=round(self.axes["level"], 3))
        if self.board:
            s.update(board=self.board.name, stage=self.board.stage, wet=self.board.wet,
                     temp_c=round(self.temperature_c(), 1))
        return s


class Assembler(Machine):
    ops = fc.ASM_OPS

    def __init__(self, bus, controller=None):
        self.setup = feeder_setup(bus.stock)                # the feeder setup file, as the operator kitted it
        super().__init__(bus, "assembler", controller or fc.assembler_machine(), ("hx", "hz", "down"), setup=self.setup)
        self.carrying = None
        self.solder_mm = 0.0
        self.size_mm = (100.0, 100.0)
        self.controls.update(speed=0.5, iron=0.7)
        self.placed_firmware = False
        self.firmware_request = b""
        self._firmware_turn = None
        self._firmware_ticket = 0
        self.hits, self.parts, self.pads_of = [], [], {}
        # each reel feeder: whether a part sits in its pickup pocket, how long it has been indexing, how many
        # pockets it has fed. A take empties the pocket; the feeder indexes the tape one pitch once the nozzle
        # has lifted clear, which takes FEEDER_INDEX_S: a nozzle back sooner finds the pocket empty and waits.
        self.feeders = {it.key: {"slot": int(it.held.split(":")[1]), "ready": it.count > 0, "t": 0.0, "fed": 0,
                                 "full": it.count}
                        for it in bus.stock.items.values() if it.held.startswith("reel:")}

    def _index_feeders(self, dt):
        lifted = self.axes["down"] < 0.5
        for key, f in self.feeders.items():
            if f["ready"] or not lifted:
                continue
            f["t"] += dt
            if f["t"] >= FEEDER_INDEX_S and self.bus.stock.items[key].count > 0:
                f["ready"], f["t"], f["fed"] = True, 0.0, f["fed"] + 1

    def reel_state(self):
        """Each reel slot's tape left (a fraction of a full reel), its turn (rad) and whether its pocket holds a
        part: for drawing."""
        out = {}
        for key, f in self.feeders.items():
            left = self.bus.stock.items[key].count / max(f["full"], 1)
            out[f["slot"]] = {"left": left, "turn": f["fed"] * REEL_PITCH_M / REEL_HUB_M, "ready": f["ready"]}
        return out

    def on_power_loss(self):
        self._firmware_turn = None
        self.firmware_request = b""
        if self.carrying:
            self.bus.log.append(f"{self.board.name if self.board else 'assembler'}: power lost: "
                                f"the {self.carrying} on the nozzle dropped")
            self.carrying = None

    @property
    def waiting_for_firmware(self):
        return self._firmware_turn is not None

    def step(self, dt):
        if not self.placed_firmware or not self.powered or self.hung:
            super().step(dt)
            return
        if self.waiting_for_firmware:
            return
        self._clock += dt
        if self._clock < fc.PERIOD_S - 1e-9:
            return
        self._clock -= fc.PERIOD_S
        from assembler_job_io import send_request
        from secrets import randbits

        if not self._firmware_ticket:
            self._firmware_ticket = 1 + randbits(48)
        self._firmware_ticket += 1
        panel = self._begin_controller_turn()
        turn = pcb.controller_turn(self.controller, self.fields, self.inputs, self.runners, remote_chip="firmware")
        self.firmware_request = send_request(self._firmware_ticket, next(turn))
        self._firmware_turn = (turn, panel)

    def firmware_reply(self, packet):
        """Complete the one reserved controller turn on its returned register packet."""
        if self._firmware_turn is None or not any(packet):
            return
        from assembler_job_io import receive_reply

        ticket, outputs = receive_reply(packet)
        if ticket != self._firmware_ticket:
            return
        turn, panel = self._firmware_turn
        self._firmware_turn = None
        self.firmware_request = b""
        try:
            turn.send(outputs)
        except StopIteration:
            self._finish_controller_turn(*panel)
        else:
            raise RuntimeError("The assembler sent a second firmware request in a single controller turn")

    def home_axes(self):
        return [fc.PARK[0], fc.PARK[1], 0.0]

    @property
    def tool(self):
        return fc.TOOLS[int(self.fields.get("motion.tool_id", 0) or 0)]

    @property
    def spindle(self):
        return int(self.fields.get("motion.tool_mode", 0) or 0) == kp.TOOL_SPINDLE

    @property
    def next_part(self):
        k = int(self.fields.get("firmware.item", 0) or 0)
        return self.parts[k][0] if self.running in ("pick", "solder") and k < len(self.parts) else None

    def hold_reason(self):
        return f"out of stock for {self.next_part or 'a rivet'}: the nozzle is down at an empty place"

    def _panel(self):
        super()._panel()
        self.inputs["firmware.speed"] = float(self.controls.get("speed", 0.5))
        self.inputs["cam.iron"] = min(1.0, max(0.0, float(self.controls.get("iron", 0.7))))
        self.inputs["firmware.vacuum"] = 1 if self.carrying else 0

    def load(self, path):
        files = self._take_job(path, fc.ASM_FILES)
        # what the machine's physics needs to know of the board: where its holes, parts and pads are
        self.size_mm = fc.edge_size(files["edge"])
        self.hits = fc.drill_hits(files["drill"])
        self.cuts = [xy for path in fc.edge_cuts(files["edge"]) for xy in path[1:]]
        self.dots, self.strokes = fc.silk_image(files.get("silk", ""))
        self._stroke_hit = {}
        self.parts = fc.placements(files["centroid"])
        self.pads_of = fc.pad_flashes(files["copper"])

    @property
    def order(self):
        return [p[0] for p in self.parts]

    @property
    def footprints(self):
        return {p[0]: p[1] for p in self.parts}

    def tip(self, tool=None):
        """Where a tool's tip is, in board mm (x, y) and in head frame (x, z)."""
        tool = tool or self.tool
        ax = self.axes
        x, z = ax["hx"] + fc.TOOL_DX[tool], ax["hz"] + fc.HEAD_DZ
        w, h = self.size_mm
        return (1e3 * x + 0.5 * w, 0.5 * h - 1e3 * z), (x, z)

    def _near(self, points, at, within):
        best = min(points, key=lambda p: (p[0] - at[0]) ** 2 + (p[1] - at[1]) ** 2, default=None)
        if best is None or math.hypot(best[0] - at[0], best[1] - at[1]) > within:
            return None
        return best

    def swept(self):
        """The path the head ran this tick, replayed off the tape it ran: [(axes at start, axes at end, tool mode,
        tool)] a tape step at a time, so a move that starts and ends within one tick is still seen."""
        prev, self._tape_at = getattr(self, "_tape_at", None), (
            int(self.fields.get("motion.cursor", 0) or 0), float(self.fields.get("motion.t_in", 0.0) or 0.0),
            int(self.fields.get("motion.serial", 0) or 0), list(self.fields.get("motion.base") or []))
        got = kp.unpack(self.fields.get("cam.tape"))
        if prev is None or got is None or got[0] != prev[2] or prev[2] != self._tape_at[2] or not prev[3]:
            return []
        _ser, na, ns, deltas, ch = got
        (c0, t0, _s0, base), (c1, t1) = prev, self._tape_at[:2]
        base, out = list(base), []
        for k in range(c0, min(c1 + 1, ns)):
            dt, interp = float(ch["dt"][k]), int(ch["interp_mode"][k])
            d = [float(deltas[a][k]) for a in range(na)]
            f0 = kp.fraction(interp, t0 / dt) if k == c0 and dt > 0 else 0.0
            f1 = kp.fraction(interp, t1 / dt) if k == c1 and dt > 0 else 1.0
            p0 = [b + x * f0 + o for b, x, o in zip(base, d, self.offset)]
            p1 = [b + x * f1 + o for b, x, o in zip(base, d, self.offset)]
            out.append((p0, p1, int(ch["tool_mode"][k]), fc.TOOLS[int(ch["tool_id"][k])]))
            if k < c1:
                base = [b + x for b, x in zip(base, d)]
        return out

    def _ink(self, b):
        """While the print head fires, low over the board, its jets mark the image's dots it passes over and the
        outline strokes whose ends it passes: along each tape step the head ran this tick."""
        if b is None or b.where != "assembler" or not self.dots and not self.strokes:
            return
        w, h = self.size_mm

        def board(p):
            x, z = p[0] + fc.TOOL_DX["print"], p[1] + fc.HEAD_DZ
            return 1e3 * x + 0.5 * w, 0.5 * h - 1e3 * z

        for p0, p1, mode, tool in self.swept():
            if mode != kp.TOOL_INK or tool != "print" or min(p0[2], p1[2]) < 0.98:
                continue
            (x0, y0), (x1, y1) = board(p0), board(p1)
            dx, dy = x1 - x0, y1 - y0
            L2 = dx * dx + dy * dy

            def off(px, py):
                u = 0.0 if L2 < 1e-12 else min(max(((px - x0) * dx + (py - y0) * dy) / L2, 0.0), 1.0)
                return math.hypot(px - (x0 + u * dx), py - (y0 + u * dy))

            for x, y, s_ in self.dots:
                if off(x, y) <= 0.5 * s_ + INK_SLOP_MM:
                    b.inked.add((round(x, 3), round(y, 3)))
            for k, ((ax_, ay), (bx, by), wd) in enumerate(self.strokes):
                got = self._stroke_hit.get(k, 0)
                got |= (1 if off(ax_, ay) <= 0.5 * wd + INK_SLOP_MM else 0) | \
                       (2 if off(bx, by) <= 0.5 * wd + INK_SLOP_MM else 0)
                self._stroke_hit[k] = got
                if got == 3:
                    b.stroked.add(k)

    @property
    def tool_mode(self):
        return int(self.fields.get("motion.tool_mode", 0) or 0)

    def physics(self, dt):
        b = self.board
        self._index_feeders(dt)
        self._ink(b)
        ev = self.event()
        if ev is None:
            if self.carrying is None and self.fields.get("firmware.hold_lamp"):
                ev = (fc.E_TAKE, -1)                     # the nozzle still down at an empty place: try again
            else:
                return
        sync, token = ev
        down = self.axes["down"] >= 0.98
        if sync == fc.E_HOME:
            fin = self.bus.etcher.board
            if fin is not None and fin.path != self.fields.get("rest.job"):
                self.world_fault = "The board in the etcher does not match the assembler's job"
                return
            if (fin is not None and fin.where == "etcher" and fin.stage == "etched" and not fin.wet and
                    (b is None or b.where != "assembler")):
                fin.where = "assembler"
                self.board = fin
                self.bus.etcher.board = None
                self.bus.log.append(f"{fin.name}: carried from the etcher to the assembler's plate")
            return
        if sync == fc.E_TAKE and down and self.carrying is None:
            _xy, (x, z) = self.tip("pick")
            spot = self._near([(fx, fz, key) for key, fx, fz in fc.feeder_setup(self.setup)],
                              (x, z), 0.003)
            feeder = self.feeders.get(spot[2]) if spot is not None else None
            if feeder is not None and not feeder["ready"]:
                return                                       # the pocket is empty till the tape indexes
            if spot is not None and self.bus.stock.take(spot[2]):
                self.carrying = spot[2]
                if feeder is not None:
                    feeder["ready"], feeder["t"] = False, 0.0
            return
        if b is None or b.where != "assembler" or not down:
            return
        at, _ = self.tip()
        if sync == fc.E_BORE and self.tool == "drill" and self.spindle:
            hit = self._near(self.hits, at, 0.05)
            if hit is not None and (hit[0], hit[1]) not in b.holes:
                b.holes.append((hit[0], hit[1]))
        elif sync == fc.E_CUT and self.tool == "drill" and self.spindle:
            end = self._near(self.cuts, at, 0.05)
            if end is not None and end not in b.cut:
                b.cut.append(end)
        elif sync == fc.E_PRESS and self.carrying == "rivet":
            hit = self._near([h for h in self.hits if (h[0], h[1]) in b.holes], at, 0.05)
            if hit is not None:
                b.riveted.append((hit[0], hit[1]))
                self.carrying = None
        elif sync == fc.E_PLACE and self.carrying:
            spot = self._near([(p[2], p[3], p[0], p[1]) for p in self.parts], at, 0.1)
            if spot is not None and stock_mod.key_of(spot[3]) == self.carrying and spot[2] not in b.placed:
                b.placed.append(spot[2])
            self.carrying = None
        elif sync == fc.E_JOINT and self.tool == "solder":
            for ref, pads in self.pads_of.items():
                if ref in b.placed and self._near(pads, at, 0.05) is not None:
                    b.tinned[ref] = b.tinned.get(ref, 0) + 1
                    self.solder_mm += SOLDER_MM_PAD
                    if b.tinned[ref] >= len(pads) and ref not in b.soldered:
                        b.soldered.append(ref)
                    break
        if b.stage == "etched" and self.hits and len(b.holes) == len(self.hits) and len(b.cut) == len(self.cuts) and \
                len(b.riveted) == sum(1 for h in self.hits if abs(h[2] - 0.5) < 1e-6):
            b.stage = "drilled"
        if self.parts and len(b.soldered) == len(self.parts) and b.where == "assembler":
            self.bus.finish_board(b)
            self.bus.log.append(f"{b.name}: every part placed and soldered")

    def refill(self):
        """A bin was filled: the nozzle, still down at the place, picks up on the next tick by itself."""
        return self.holding

    def state(self):
        s = super().state()
        s.update(tool=self.tool, spindle=self.spindle, carrying=self.carrying or "")
        if self.board:
            s.update(board=self.board.name, stage=self.board.stage, drilled=len(self.board.holes),
                     of_holes=len(self.hits), placed=len(self.board.placed), soldered=len(self.board.soldered),
                     of=len(self.parts), solder_mm=round(self.solder_mm))
        return s


def feeder_setup(stock) -> str:
    """The assembler's feeder setup file: each stock key and where its parts are taken (the nozzle's tip, head
    frame: m from the plate's centre): a reel's tape end, or a kitting tray pocket."""
    g = assembler_geometry()
    px, _, pz = g["plate"]
    rows = ["key,x,z"]
    for item in stock.items.values():
        if item.held.startswith("reel:"):
            fx, fz = g["feeders"][int(item.held.split(":")[1]) - 1]
        else:
            fx, fz = kit_pockets(stock).get(item.key, (None, None))
            if fx is None:
                continue
        rows.append(f"{item.key},{fx - px:.6f},{fz - pz:.6f}")
    return "\n".join(rows) + "\n"


class Programmer:
    """The chip programmer on the network: PUT /job names a chip's directory on the server's disk (its contract
    and its source); it reads the chip into its source bed and runs the first stage, the compiler's extraction
    trial (chip_programmer.trial): site 1's PASS lamp lights for a chip that can be compiled now, FAIL for one
    refused, and GET /state carries the trial. It keeps a heartbeat like any controller, for the watchdog."""

    def __init__(self, bus):
        self.bus = bus
        self.powered, self.beat, self.result, self.path, self._clock = True, 0, None, None, 0.0
        self.targets = {}

    def power(self, on):
        if not on:
            self.result = None
        self.powered = bool(on)

    def reserve_target(self, job):
        """Seat a blank from this programmer's hopper for the named LINK job."""
        if type(job) is not int or not 0 < job < 2**64:
            raise ValueError("A programmer target needs a positive contract identity")
        if job in self.targets:
            if self.targets[job] is None:
                return
            raise ValueError("This programmer job already settled its target")
        if not self.powered:
            raise RuntimeError("The chip programmer is powered off")
        stock = self.bus.stock
        target = stock.items["programmable-blank"]
        if not stock.take(target.key):
            raise RuntimeError(f"No programmable blanks. Load at {target.held}")
        self.targets[job] = None

    def settle_target(self, job, adopted):
        """Keep the programmed target or return its blank after a refusal."""
        previous = self.targets[job]
        if previous is not None:
            if previous != adopted:
                raise ValueError("This programmer target already has a different outcome")
            return
        if not adopted:
            self.bus.stock.refill("programmable-blank",1)
        self.targets[job] = adopted

    def compile_wasm(self, source, equations, directory):
        """Export a digital chip product from the powered programmer."""
        from chip_programmer import Programmer

        if not self.powered:
            raise ValueError("The chip programmer is powered off")
        return Programmer().compile_wasm(source, equations, directory)

    def burn(self, source, request, contract, **options):
        """Reserve one target IC for the powered programmer's native LINK job."""
        import chip_programmer as cp

        job = options["contract_id"]
        self.reserve_target(job)
        completed = False
        try:
            programmed = cp.Programmer().burn(source,request,contract,**options)
            completed = True
            return programmed
        finally:
            self.settle_target(job,completed)

    def put(self, pin, value):
        if not self.powered:
            return None
        if pin == "job":
            import chip_programmer as cp
            import yaml
            self.path = value
            contract = yaml.safe_load(self.bus.store.get(f"{value}/contract.yaml"))
            self.result = cp.trial(contract["source"])
            self.result["chip"] = contract["name"]
            return value
        return value

    def get(self, pin):
        if not self.powered:
            return None
        if pin == "state":
            r = self.result or {}
            return {"machine": "programmer", "beat": self.beat, "running": "", "fault": "", "holding": "",
                    "chip": r.get("chip", ""), "trial": r.get("verdict", ""), "source": r.get("source", ""),
                    "decisions": r.get("decisions", [])}
        col = pin.split(".", 1)[1]
        verdict = (self.result or {}).get("verdict")
        if col == "site_1_pass":
            return int(verdict in ("compiles", "host-calls"))
        if col == "site_1_fail":
            return int(verdict in ("refused", "no-compiler"))
        return 0

    def step(self, dt):
        if self.powered:
            self._clock += dt
            n = int(self._clock / fc.PERIOD_S)
            self.beat += n
            self._clock -= n * fc.PERIOD_S


class BenchPrinter(Machine):
    """A prepared print tape drives the bench machine's existing Kpath motion chip."""

    def __init__(self, *, identity="filament-printer"):
        super().__init__(None,"filament-printer",fc.printer_machine(),("x","z","lift"))
        self.identity = identity
        self.stock = stock_mod.bench_printer_stock()
        self.job = None
        self.serial = 0
        self._next_pickup = 1

    def start(self,key,quantity,filament_mm3,tape):
        if not self.powered or self.job is not None:
            return False
        if self.stock.items[key].held != "drawer:PRINTED" or type(quantity) is not int or quantity <= 0:
            raise ValueError("A print needs a valid part in the bench's printed-parts tray")
        clip = np.array(tape,dtype=float,copy=True)
        if clip.ndim != 1 or not np.isfinite(clip).all():
            raise ValueError("Expected a finite prepared Kpath tape")
        loaded = kp.unpack(clip)
        if (not loaded or loaded[1] != 3 or loaded[2] < 2 or clip[1] != kp.VERSION or
                len(clip) != kp.HEADER+(3+len(kp.CHANNELS))*loaded[2]):
            raise ValueError("Expected a three-axis print tape")
        _,_,_,deltas,channels = loaded
        past = channels["sync_id"][:-1]
        mode = channels["tool_mode"]
        extrude = mode == fc.PRINT_EXTRUDE
        travel = np.cumsum(deltas,axis=1)
        width,depth,height = fc.PRINT_VOLUME_M
        if (np.any(past) or channels["sync_id"][-1] != fc.PRINT_FINISHED or
                mode[-1] != kp.TOOL_OFF or not np.any(extrude) or
                np.any((mode != kp.TOOL_OFF) & ~extrude) or np.min(channels["dt"]) < 0 or
                np.any(np.abs(travel[0]) > width*.5) or np.any(np.abs(travel[1]) > depth*.5) or
                np.any((travel[2] < -1e-9) | (travel[2] > height))):
            raise ValueError("Tape must extrude within the bed and finish with the tool off")
        if type(filament_mm3) is not int or filament_mm3 <= 0:
            raise ValueError("The prepared print must declare its filament use in cubic millimetres")
        if self.stock.items["filament"].count < filament_mm3:
            return False
        self.serial += 1
        clip[4] = self.serial
        handle = self.memory["jobmem"].alloc(clip)
        self.stock.take("filament",filament_mm3)
        self.fields["motion.base"] = [0.,0.,0.]
        self.job = (key,quantity,handle)
        return True

    def _panel(self):
        super()._panel()
        self.inputs["motion.tape"] = self.memory["jobmem"].read(self.job[2]) if self.job else fc.NO_TAPE

    def physics(self,dt):
        if self.job and self.fields.get("motion.event") == fc.PRINT_FINISHED:
            key,quantity,handle = self.job
            self.stock.refill(key,quantity)
            self.memory["jobmem"].free(handle)
            self.job = None

    def on_power_loss(self):
        if self.job:
            self.memory["jobmem"].free(self.job[2])
        self.job = None

    def pick_up(self, key, quantity, inventory):
        """Take a stack from this printer's tray into Living Map inventory."""
        from src.compiler.abstract_ui_tools import InventoryItem

        item = self.stock.items[key]
        if item.held != "drawer:PRINTED" or type(quantity) is not int or quantity <= 0:
            raise ValueError("Pickup needs a positive quantity of a printed part")
        if item.count < quantity:
            raise ValueError(f"Only {item.count} {key} in the printed-parts tray")
        identity = f"{self.identity}/pickup/{self._next_pickup}"
        carried = inventory.add(InventoryItem(f"held:{identity}",identity,item.what,
                                              properties=(("stock_key",key),),
                                              quantity=quantity,maximum_stack=quantity))
        if not self.stock.take(key,quantity):
            raise RuntimeError(f"Could not withdraw {key} from the printed-parts tray")
        self._next_pickup += 1
        return carried


class FabBus:
    """The server's NIC to the machines: the etcher's and the assembler's controllers, and for every other machine
    its controls held as set (a lamp shows its switch)."""

    def __init__(self, stock=None, *, controllers=None, output_prefix="fabricator/output"):
        self.stock = stock or stock_mod.fabricator_stock()
        self._loaded_deliveries = set()
        controllers = controllers or {}
        self.etcher = Etcher(self,controllers.get("etcher"))
        self.assembler = Assembler(self,controllers.get("assembler"))
        self.programmer = Programmer(self)
        self.values = {f"pdu.controls.outlet_{k}": 1 for k in fab_support.PDU_FEEDS}   # the outlets as built
        self.layouts = {}               # board name -> board_layout.Job (the files' source, for the board's mesh)
        self.fabrication_keys = {}      # server disk path -> revision
        self.revision_layouts = {}      # revision -> the exact layout that supplied the files
        self.finished_outputs = {}
        self.output_prefix = output_prefix
        self._next_output = 1
        self.log = []
        self.clock = 0.0
        self.store = None

    def attach(self, server):
        self.store = server.store

    def load_delivery(self, carried, identity, location):
        """Unload a carried catalogue parcel at this rack's assigned bin."""
        parcel = carried.item(identity)
        remaining = carried.remove(identity)
        self.receive_delivery(parcel,location)
        return remaining

    def receive_delivery(self, parcel, location, *, replay=False):
        """Credit stock from a parcel whose carrying inventory authorizes the handoff."""
        key = dict(parcel.properties).get("catalogue_key")
        part = self.stock.items.get(key)
        if part is None or not stock_mod.purchasable(part):
            raise ValueError("Select a carried catalogue parcel stocked by this rack")
        if location != part.held:
            raise ValueError(f"{key}: load at {part.held}")
        if parcel.entity in self._loaded_deliveries:
            if replay:
                return part.count
            raise ValueError("This parcel was already loaded")
        self.stock.refill(key,parcel.quantity)
        self._loaded_deliveries.add(parcel.entity)
        return part.count

    def layout_for(self, board):
        return self.revision_layouts.get(board.fabrication_key)

    def finish_board(self, board):
        """Advance the actual assembly workpiece into pickup custody."""
        if board.where != "assembler" or self.assembler.board is not board:
            raise ValueError("Only the board on this rack's assembler can enter pickup")
        board.where = "done"
        self.finished_outputs[self._next_output] = board
        self._next_output += 1

    def collect_output(self, number, receive):
        """Transfer a completed workpiece if the receiving inventory accepts it."""
        board = self.finished_outputs.pop(number,None)
        if board is None:
            return False
        accepted = False
        try:
            accepted = bool(receive(board))
        finally:
            if not accepted:
                self.finished_outputs[number] = board
        if not accepted:
            return False
        board.where = "collected"
        return True

    def output_manifest(self, *, pickup_bin=None):
        """Export finished output entities with their manufactured board revisions."""
        return {"schema":"machine-sim.fabricator-outputs.v1","pickup_bin":pickup_bin,"items":[
            self.output_record(number,board)
            for number,board in sorted(self.finished_outputs.items()) if board.fabrication_key
        ]}

    def output_record(self, number, board):
        return {"identity":f"{self.output_prefix}/{number}","name":board.name,
                "fabrication_key":board.fabrication_key}

    def procs(self):
        return {"etcher": self.etcher, "assembler": self.assembler, "programmer": self.programmer}

    def __call__(self, machine, pin, value):
        proc = self.procs().get(machine)
        if proc is not None:
            return proc.put(pin, value) if value is not None else proc.get(pin)
        key = f"{machine}.{pin}"
        if value is not None:
            self.values[key] = value
            if machine == "pdu" and pin.startswith("controls.outlet_"):
                fed = fab_support.PDU_FEEDS.get(int(pin.rsplit("_", 1)[1]))
                proc = self.procs().get(fed)
                if proc is not None:
                    proc.power(bool(int(value)))
                    self.log.append(f"{fed}: power {'on' if int(value) else 'off'} (pdu outlet {pin.rsplit('_', 1)[1]})")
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
        self.programmer.step(dt)


def publish(server, job, files_dir=None, *, pin_revision=False):
    """Write a routed board to the server's drive and retain its manufacturing layout."""
    import pathlib
    from board_layout import fabrication_files, fabrication_key
    from front_panel import circuit_file
    name = job.design.name
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*",name):
        raise ValueError(f"Invalid board name: {name!r}")
    files = fabrication_files(job)
    if files_dir is not None:
        folder = pathlib.Path(files_dir)
        files = {filename:(folder/filename).read_text(encoding="utf-8") for filename in files}
    key = fabrication_key(files)
    path = f"/boards/{key}/{name}" if pin_revision else f"/boards/{name}"
    server.store.put_files({f"{path}/{filename}":text for filename,text in (files | circuit_file(job)).items()})
    if hasattr(server.bus, "layouts"):
        layout = copy.deepcopy(job)
        if not pin_revision:
            server.bus.layouts[name] = layout
        server.bus.revision_layouts[key] = layout
        server.bus.fabrication_keys[path] = key
    return path


@lru_cache(maxsize=1)
def _fabricator_manifests():
    import network
    import rest_chip
    from fabricator import fabricator_rack

    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    return rest_chip.fabricator_manifests({
        name: {"nodes": [node for node in nodes if node["identity"].startswith(name + "/")]}
        for name, *_ in network.FABRICATOR
    })


def fabricate_board(layout):
    """Run the house Fabricator's authored controller jobs for one installed PCB."""
    from board_layout import fabrication_files, fabrication_key
    from server_os import Server

    bus = FabBus()
    server = Server(_fabricator_manifests(), bus)
    order, short = server.fabricate(layout)
    name = layout.design.name
    if short:
        raise RuntimeError(f"The Fabricator has no stock for {name}: {short}")
    for _ in range(4000):
        server.tick(15.0)
        if order.state in ("done", "failed"):
            break
    if order.state != "done" or len(bus.finished_outputs) != 1:
        raise RuntimeError(f"The Fabricator left {name} {order.state}")
    (board,) = bus.finished_outputs.values()
    key = fabrication_key(fabrication_files(layout))
    required = {component.ref for component in layout.design.components if component.requires_placement}
    if board.fabrication_key != key:
        raise RuntimeError(f"The Fabricator returned revision {board.fabrication_key} for {name}; expected {key}")
    if board.where != "done" or set(board.soldered) != required:
        raise RuntimeError(f"The Fabricator left {name} at {board.where} with missing or unexpected joints: "
                           f"{sorted(required.symmetric_difference(board.soldered))}")
    return board


_FABRICATED_PRODUCTS = {}


def fabricated_board_mesh(layout, identity, origin, u, v):
    """Fit a completed Fabricator product and associate its revision with the installed copy."""
    from board_layout import fabrication_files, fabrication_key

    key = fabrication_key(fabrication_files(layout))
    if key not in _FABRICATED_PRODUCTS:
        _FABRICATED_PRODUCTS[key] = fabricate_board(layout)
    board = _FABRICATED_PRODUCTS[key]
    parts = workpiece_mesh(layout, board, identity, origin, u, v)
    parts[0].attributes.update(fab_revision=board.fabrication_key, fabricated=True)
    return parts


def workpiece_mesh(job, board: Workpiece, identity, origin, u, v):
    """The board as it stands in the fabricator: its stage, the parts placed and soldered so far."""
    import board_layout as bl
    extra = {}
    if board.stage == "etched" and (board.holes or board.riveted):      # being drilled: the holes so far
        extra = {"holes": list(board.holes), "riveted": list(board.riveted)}
    printed = set()                                        # a legend text shows once its dots are all inked
    for k, (text, x, y, hgt) in enumerate(bl.silk(job)):
        need = {(round(px, 3), round(py, 3)) for px, py, _s in bl.silk_text(text, x, y, hgt)}
        if need and need <= board.inked:
            printed.add(k)
    return bl.board_mesh(job, identity, origin, u, v, stage=board.stage, placed=set(board.placed),
                         soldered=set(board.soldered), silkscreen=printed, cut=board.stage not in ("coated", "exposed", "developed", "etched"), **extra)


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

TOOL_DX, HEAD_DZ = fc.TOOL_DX, fc.HEAD_DZ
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
    """The kitting tray at the plate's right end: a pocket for components kitted from the hoppers or drawers,
    its centre (x, z) in the rack's frame. What the operator kits from the hoppers and drawers for a job."""
    g = assembler_geometry()
    px, _, pz = g["plate"]
    hx, _, hz = g["plate_half"]
    keys = [i.key for i in stock.items.values()
            if i.held.startswith(("hopper:", "drawer:")) and i.key != "programmable-blank"]
    x = px + hx - 0.012
    return {k: (x, pz + hz - 0.010 - j * KIT_POCKET) for j, k in enumerate(keys)}


def assembler_pose(asm):
    """fabricator.assembler's keyword arguments read off the motion chip's axes."""
    ax = asm.axes
    return {"tool": asm.tool, "head": (ax["hx"], ax["hz"]), "down": ax["down"], "spindle": asm.spindle,
            "reels": asm.reel_state()}


def etcher_pose(et):
    """fabricator.etcher's keyword arguments read off its axes: door, bath level and liquid, head."""
    ax = et.axes
    return {"door_deg": ax["door"], "mode": "bath", "level": ax["level"], "head": (ax["hx"], ax["hz"]),
            "liquid": getattr(et, "_liquid", "etchant")}


def output_scene(bus):
    """The pickup drawer and a sample of the workpieces it currently holds."""
    import fab_support
    drawer = fab_support.output_bin()
    drawer.attributes = {"outputs":[{"id":number,"part":board.name}
                                    for number,board in sorted(bus.finished_outputs.items())]}
    tray = next(part for part in drawer.parts if part.part_role == "output-tray")
    tx,ty,tz = tray.position
    height = ty+tray.half_extent_m[1]+.0016
    for number,board in sorted(bus.finished_outputs.items(),reverse=True)[:3]:
        if (job := bus.layout_for(board)) is None:
            continue
        if (job.design.width*.0005 > tray.half_extent_m[0] or
                job.design.height*.0005 > tray.half_extent_m[2]):
            continue
        origin = (tx-job.design.width*.0005,height,tz+job.design.height*.0005)
        drawer.parts.extend(workpiece_mesh(job,board,f"fabricator-output.board_{number}",origin,
                                           (1,0,0),(0,0,-1)))
        height += .019
    return drawer


def scene(bus):
    """The etcher and the assembler as they stand now: each built at its pose, the board where it is, at its
    stage, the kitting tray beside the assembler's board."""
    import fabricator
    import connector_bin as cbin
    import print_labels
    et, asm = bus.etcher, bus.assembler
    e = fabricator.etcher(**etcher_pose(et))
    if et.board is not None and et.board.where == "etcher" and (job := bus.layout_for(et.board)) is not None:
        place_on(e, job, et.board)
    a = fabricator.assembler(**assembler_pose(asm))
    if asm.board is not None and asm.board.where == "assembler" and (job := bus.layout_for(asm.board)) is not None:
        place_on(a, job, asm.board)
    elif asm.board is None or asm.board.where != "assembler":
        a.parts = [part for part in a.parts if part.part_role not in {"workpiece","component"}]
    if asm.carrying:                                      # what the nozzle holds, hanging under its tip
        tip = next(p for p in a.parts if p.identity == "assembler.tool_pick")
        reach = 0.012 + 0.018 * asm.axes["down"] if asm.tool == "pick" else 0.012
        tx, ty, tz = tip.position[0], tip.position[1] - reach, tip.position[2]
        job = bus.layout_for(asm.board) if asm.board else None
        ref = asm.next_part if asm.carrying != "rivet" else None
        comp = next((c for c in job.design.components if c.ref == ref), None) if job else None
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
    return {"etcher": e, "assembler": a, "output": output_scene(bus)}
