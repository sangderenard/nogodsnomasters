"""kpath step tapes for the fabricator's machines: what a planner chip writes and a motion chip runs.

The layout is nodus kpath's StepTape (include/common/tensors/abstraction/kpath/kpath_tape.h) under its core metric
schema v0.1 (kpath_schema.h, MetricSchema::MakeCoreV01): per-axis deltas a step, structure-of-arrays, and per-step
channels. A tape is one f64 tensor, a field of the controller's table the planner writes and the motion chip reads:

    [magic 'KPTP', version, axis_count A, step_count S, serial]
    axis_delta[A][S]                          how far each axis moves in the step
    dt[S] feed_rate[S] interp_mode[S] tool_mode[S] tool_id[S] tool_power[S] sync_id[S] token_id[S]

Channels, by their schema names:
  dt           the step's duration (s)
  feed_rate    the path speed it reaches (units/s), for the record
  interp_mode  how the step's deltas are laid over its dt: LINEAR (constant speed), EASE_IN (from rest at constant
               acceleration), EASE_OUT (to rest at constant deceleration). A trapezoidal move is EASE_IN, LINEAR,
               EASE_OUT; a short one EASE_IN, EASE_OUT. Exact at any time into the step.
  tool_mode    what the selected tool is doing (TOOL_* below: off, spindle, vacuum, iron, uv, pump)
  tool_id      the tool selected on the head (or the liquid's reservoir on the etcher)
  tool_power   the tool's level (0..1)
  sync_id      nonzero: the step is an event, of no motion and no time: the motion chip stops on it, raises it, and
               goes on when the controller acknowledges it (an event's meaning is the machine's: EVENTS)
  token_id     the event's subject (which hole, which part, which stock)

The planner works in the machine's own axes. A move is coordinated: every axis moves along one straight line in
joint space under one speed profile, as a CNC's linear interpolation does.
"""
from __future__ import annotations

import math

import numpy as np

MAGIC, VERSION = float(0x4B505450), 1.0
CHANNELS = ("dt", "feed_rate", "interp_mode", "tool_mode", "tool_id", "tool_power", "sync_id", "token_id")
LINEAR, EASE_IN, EASE_OUT = 0, 1, 2
TOOL_OFF, TOOL_SPINDLE, TOOL_VACUUM, TOOL_IRON, TOOL_UV, TOOL_PUMP, TOOL_INK = 0, 1, 2, 3, 4, 5, 6
HEADER = 5


class Tape:
    """A tape being written: steps appended, packed at the end."""

    def __init__(self, axes, pos, serial=0):
        self.axes = list(axes)
        self.pos = [float(p) for p in pos]
        self.serial = serial
        self.steps = []                    # (deltas, channels dict)
        self.tool = {"tool_mode": TOOL_OFF, "tool_id": 0, "tool_power": 0.0}

    def _step(self, deltas, dt, feed, interp, sync=0, token=0):
        ch = {"dt": dt, "feed_rate": feed, "interp_mode": interp, "sync_id": sync, "token_id": token}
        ch.update(self.tool)
        self.steps.append((list(deltas), ch))

    def set_tool(self, mode=None, tool_id=None, power=None):
        if mode is not None:
            self.tool["tool_mode"] = mode
        if tool_id is not None:
            self.tool["tool_id"] = tool_id
        if power is not None:
            self.tool["tool_power"] = power

    def move(self, target: dict, v_max, a_max):
        """A coordinated straight move of the named axes to `target`, at most v_max along the path, a_max."""
        idx = {a: k for k, a in enumerate(self.axes)}
        d = [0.0] * len(self.axes)
        for a, t in target.items():
            d[idx[a]] = float(t) - self.pos[idx[a]]
        length = math.sqrt(sum(x * x for x in d))
        if length < 1e-12:
            return 0.0
        unit = [x / length for x in d]
        v = v_max
        if length < v * v / a_max:                         # a triangle: never reaches v_max
            v = math.sqrt(length * a_max)
        ta = v / a_max
        sa = 0.5 * v * ta                                  # the path accelerating, and decelerating
        cruise = length - 2.0 * sa
        self._step([u * sa for u in unit], ta, v, EASE_IN)
        if cruise > 1e-12:
            self._step([u * cruise for u in unit], cruise / v, v, LINEAR)
        self._step([u * sa for u in unit], ta, v, EASE_OUT)
        for k in range(len(self.pos)):
            self.pos[k] += d[k]
        return 2.0 * ta + max(cruise, 0.0) / v

    def dwell(self, seconds):
        if seconds > 0:
            self._step([0.0] * len(self.axes), float(seconds), 0.0, LINEAR)

    def event(self, sync, token=0):
        self._step([0.0] * len(self.axes), 0.0, 0.0, LINEAR, sync, token)

    def pack(self) -> np.ndarray:
        a, s = len(self.axes), len(self.steps)
        out = np.empty(HEADER + (a + len(CHANNELS)) * s)
        out[:HEADER] = (MAGIC, VERSION, a, s, self.serial)
        for k in range(a):
            out[HEADER + k * s:HEADER + (k + 1) * s] = [st[0][k] for st in self.steps]
        for j, c in enumerate(CHANNELS):
            out[HEADER + (a + j) * s:HEADER + (a + j + 1) * s] = [st[1][c] for st in self.steps]
        return out


def unpack(tape):
    """(serial, axis_count, step_count, deltas[A][S], channels{name: [S]}) or None for no tape."""
    if tape is None or len(tape) < HEADER:
        return None
    if tape[0] != MAGIC:
        raise ValueError("not a kpath tape")
    a, s, serial = int(tape[2]), int(tape[3]), int(tape[4])
    body = tape[HEADER:]
    deltas = [body[k * s:(k + 1) * s] for k in range(a)]
    ch = {c: body[(a + j) * s:(a + j + 1) * s] for j, c in enumerate(CHANNELS)}
    return serial, a, s, deltas, ch


def fraction(interp, u):
    """How far through its deltas a step is, u = time into it / its dt."""
    u = min(max(u, 0.0), 1.0)
    if interp == EASE_IN:
        return u * u
    if interp == EASE_OUT:
        return 1.0 - (1.0 - u) * (1.0 - u)
    return u


def duration(tape) -> float:
    t = unpack(tape)
    return float(np.sum(t[4]["dt"])) if t else 0.0
