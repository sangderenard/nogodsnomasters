"""Gantry motion: the axes a fabricator machine really moves, and the programs it runs on them.

A machine's controller keeps its axes' positions. A job never says where the head is at a moment: it says where
to go (the drill file's next hole, the part's reel, its pads), and the axes get there at their own speed and
acceleration. What a step does to the workpiece happens when the tool is physically there: a hole is drilled when
the bit has plunged through the board at it, a part is placed when the nozzle has come down over its footprint and
let go, a joint is soldered when the iron has dwelt on the pad.

Each axis moves point to point on a trapezoidal profile (accelerate, cruise, decelerate; a triangle when the move
is too short to reach its speed), evaluated exactly from the time since the move began, so a coarse tick loses
nothing. A move of several axes starts them together; it ends when the last arrives.

A program is a list of operations run in order:

    ("move", {axis: target, ...}, speed_scale)   the axes to their targets (speed_scale scales their speed limit)
    ("dwell", seconds)                            stay put that long (a soak, a solder feed, a cure)
    ("do", fn)                                    an action at that moment; fn() returns "" to go on, or a reason
                                                  to hold there (out of stock): it is tried again each tick

This is the Python prototype of the controller chip; its behaviour is what a row implementing it must do.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Axis:
    name: str
    pos: float
    v_max: float                # units per second
    a_max: float                # units per second squared
    lo: float = -math.inf
    hi: float = math.inf
    # the move under way: from, to, its profile's speed and times, its start
    _from: float = 0.0
    _to: float = 0.0
    _v: float = 0.0
    _ta: float = 0.0            # accelerating for this long
    _tc: float = 0.0            # then cruising for this long
    _t: float = 0.0             # time into the move
    moving: bool = False

    def start(self, target, scale=1.0):
        target = min(max(target, self.lo), self.hi)
        d = abs(target - self.pos)
        self._from, self._to, self._t = self.pos, target, 0.0
        if d < 1e-12:
            self.moving = False
            return 0.0
        v, a = self.v_max * scale, self.a_max
        if d < v * v / a:                     # never reaches its speed: a triangle
            v = math.sqrt(d * a)
        self._v, self._ta = v, v / a
        self._tc = d / v - self._ta
        self.moving = True
        return self.duration()

    def duration(self):
        return 2.0 * self._ta + self._tc if self.moving else 0.0

    def where(self, t):
        """The position t seconds into the move."""
        d = self._to - self._from
        sign = 1.0 if d >= 0 else -1.0
        a, v, ta, tc = self._v / self._ta if self._ta > 0 else 0.0, self._v, self._ta, self._tc
        if t <= ta:
            s = 0.5 * a * t * t
        elif t <= ta + tc:
            s = 0.5 * v * ta + v * (t - ta)
        else:
            r = max(0.0, 2.0 * ta + tc - t)
            s = abs(d) - 0.5 * a * r * r
        return self._from + sign * min(s, abs(d))

    def advance(self, dt):
        """Run the move dt; returns the time left over once it arrived (0 while still moving)."""
        if not self.moving:
            return dt
        self._t += dt
        total = self.duration()
        if self._t >= total:
            self.pos, self.moving = self._to, False
            return self._t - total
        self.pos = self.where(self._t)
        return 0.0


@dataclass
class Motion:
    axes: dict
    program: list = field(default_factory=list)
    held: str = ""              # why a "do" holds the program
    paused: bool = False        # HOLD: everything stops where it is
    elapsed: float = 0.0
    _op: object = None
    _dwell: float = 0.0

    def run(self, ops):
        self.program = list(ops)
        self._op, self.held, self.elapsed = None, "", 0.0

    def busy(self):
        return bool(self.program) or self._op is not None

    def estimate(self):
        """Seconds the rest of the program takes from here, by the profiles alone (no holds)."""
        pos = {k: a.pos for k, a in self.axes.items()}
        left = 0.0
        if self._op is not None:
            if self._op[0] == "move":
                left += max((a.duration() - a._t) for a in self.axes.values() if a.moving) \
                    if any(a.moving for a in self.axes.values()) else 0.0
                pos.update({k: self.axes[k]._to for k in self._op[1]})
            elif self._op[0] == "dwell":
                left += self._dwell
        for op in self.program:
            if op[0] == "move":
                longest = 0.0
                for k, target in op[1].items():
                    ax = self.axes[k]
                    probe = Axis(k, pos[k], ax.v_max, ax.a_max, ax.lo, ax.hi)
                    longest = max(longest, probe.start(target, op[2] if len(op) > 2 else 1.0))
                    pos[k] = probe._to
                left += longest
            elif op[0] == "dwell":
                left += op[1]
        return left

    def step(self, dt):
        """Run the program dt seconds: axes move, dwells count down, actions happen as they are reached."""
        if self.paused:
            return
        while dt > 1e-12:
            if self._op is None:
                if not self.program:
                    return
                self._op = self.program.pop(0)
                kind = self._op[0]
                if kind == "move":
                    scale = self._op[2] if len(self._op) > 2 else 1.0
                    for k, target in self._op[1].items():
                        self.axes[k].start(target, scale)
                elif kind == "dwell":
                    self._dwell = float(self._op[1])
            kind = self._op[0]
            if kind == "move":
                moving = [a for a in self.axes.values() if a.moving]
                if not moving:
                    self._op = None
                    continue
                spare = min(a.advance(dt) for a in moving)
                still = [a for a in moving if a.moving]   # an axis that arrived early waits for the others
                self.elapsed += dt - spare
                if still:
                    return
                dt = spare
                self._op = None
            elif kind == "dwell":
                used = min(dt, self._dwell)
                self._dwell -= used
                self.elapsed += used
                dt -= used
                if self._dwell <= 1e-12:
                    self._op = None
            elif kind == "do":
                why = self._op[1]() or ""
                if why:
                    self.held = why
                    return                 # held at this action until it can go on
                self.held = ""
                self._op = None
