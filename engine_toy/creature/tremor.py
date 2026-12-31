"""The shake a muscle makes by working: a small unsteadiness in the torque of every joint, a share of the torque it is making.

People hold a steady push to within about 1.7 to 2% of it (coefficient of variation, elbow and knee, young adults:
doi 10.1519/jsc.0b013e31818200dd), and their motor units pull together mostly between 1 and 12 Hz (Halliday et al. 1999,
doi 10.1152/jn.1999.82.2.664). Only that is given here. How far a limb then moves, and at which rate, is up to its own weight and
stiffness, so it can be held against what is measured: tenths of a millimetre at a hand held out, less at rest.

`tired` is the same three times as large; that factor is ours, not a measurement. `severe` is an illness rather than a tired
muscle: one slow beat in every free limb and the head, about as large as a clinical grade 2 (1 to 3 cm at the hand).
"""
from __future__ import annotations

import math

import numpy as np

#: the unsteady share of a joint's torque, and of its full strength when it does next to nothing
SHARE, FLOOR = .018, .0005
#: between these the motor units pull together (Hz, for a weight 1 m up; a smaller body's go as its limbs do, by the root of its height)
LOW, HIGH = 1., 12.
LEVELS = {"off": 0., "normal": 1., "tired": 3., "severe": 1.}
#: the beat of a severe tremor (Hz), how steady it is (radius of its pole), and its share of a joint's full strength
BEAT, RING, FORCE = 5., .995, .08


class Tremor:
    """`level` is one of LEVELS. `torque` is what it adds to each joint (N m), new every control sample."""

    def __init__(self, one, level="off", seed=0):
        self.one, self.level, self.random = one, level, np.random.default_rng(seed)
        n = len(one.spans["sway"])
        self.soft, self.slow, self.fast, self.ring = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros((2, n))
        self.torque = np.zeros(n)
        rate = 2*one.dt/one.tall**.5                                         # a sample, for a weight 1 m up
        self.pull = 1-math.exp(-2*math.pi*HIGH*rate), 1-math.exp(-2*math.pi*LOW*rate)
        a, b = self.pull
        # the size of white noise after the filters, so that `share` is a true coefficient of variation
        x = m = y = 0.
        out = []
        for i in range(4000):
            x += a*((i == 0)-x)
            m += a*(x-m)
            y += b*(m-y)
            out.append(m-y)
        self.size = math.sqrt(np.square(out).sum())
        self.turn = 2*RING*math.cos(2*math.pi*BEAT*rate), -RING*RING
        x, y, total = 1., 0., 0.
        for _ in range(8000):
            total += x*x
            x, y = self.turn[0]*x+self.turn[1]*y, x
        self.rings = math.sqrt(total)
        self.free = 1-one.swing.k["catches"].ravel()[:n]

    def watch(self):
        s, noise = self.one.spans, self.random.normal(size=len(self.torque))
        self.soft += self.pull[0]*(noise-self.soft)                          # a muscle answers its nerves twice smoothed
        self.slow += self.pull[0]*(self.soft-self.slow)
        self.fast += self.pull[1]*(self.slow-self.fast)
        size = LEVELS[self.level]*np.maximum(SHARE*np.abs(s["torque"]), FLOOR*s["peak"])
        self.torque = size*(self.slow-self.fast)/self.size
        if self.level == "severe":
            now = self.turn[0]*self.ring[0]+self.turn[1]*self.ring[1]+noise
            self.ring = np.stack([now, self.ring[0]])
            self.torque = self.torque+self.free*FORCE*s["peak"]*now/self.rings
        self.one.shaking = self.torque/s["stiffness"]
