"""What hurts, joint by joint: a table a network can feel and be scored on.

One row for the hips and one for every joint, one column for each of KINDS, each in the body's own measure so that an insect and a
mech read alike:

    impact        what the ground gives the part this joint carries, in weights of the whole body, beyond bearing its weight
    overextended  how far it is forced past its stop, of its whole range
    overexerted   the share of its strength it is using
    jerked        how far its quick speed differs from its slow one: the squared gap between two running means (in beats)

`now` is how sharp each is, `worst` the sharpest it has been, and `damage` what has added up: both matter, a fall that is one hard
knock and one that is many. `weight` and `bears` (what a joint takes without harm) are parameters for training, all 1 and 0 here.
"""
from __future__ import annotations

import math

import numpy as np

KINDS = "impact", "overextended", "overexerted", "jerked"
#: the two running means that `jerked` compares (s for a weight 1 m up)
QUICK, SLOW = .03, .4


class Pain:
    def __init__(self, one, on=False):
        self.one, self.on, n = one, on, len(one.spans["sway"])
        self.weight, self.bears = np.ones((n+1, len(KINDS))), np.zeros((n+1, len(KINDS)))
        self.clear()

    def clear(self):
        n = len(self.one.spans["sway"])
        self.now, self.worst, self.damage = (np.zeros((n+1, len(KINDS))) for _ in range(3))
        self.quick, self.slow = np.zeros(n), np.zeros(n)

    def tick(self):
        """After every tick: a knock is over in one."""
        s, now, dt = self.one.spans, self.now, self.one.dt/self.one.tall**.5
        n = len(self.quick)
        real = s["stiffness"] > 0
        push = np.bincount(s["contact"].astype(int), np.maximum(s["contact_n"], 0.), n+1)[:n+1]/(s["mass"].sum()*9.81)
        now[:, 0] = np.maximum(push-1., 0.)                                  # one leg may carry all of it without its hurting
        q, room = s["q"][:n], np.maximum(s["upper"]-s["lower"], 1e-9)
        now[1:, 1] = real*np.maximum(np.maximum(s["lower"]-q, q-s["upper"]), 0.)/room
        now[1:, 2] = real*np.abs(s["torque"])/np.maximum(s["peak"], 1e-300)
        v = s["v"][6:6+n]*self.one.tall**.5
        self.quick += (v-self.quick)*(1-math.exp(-dt/QUICK))
        self.slow += (v-self.slow)*(1-math.exp(-dt/SLOW))
        now[1:, 3] = real*(self.quick-self.slow)**2
        np.maximum(self.worst, now, out=self.worst)
        self.damage += self.weight*np.maximum(now-self.bears, 0.)*dt

    @property
    def total(self):
        return float(self.damage.sum())
