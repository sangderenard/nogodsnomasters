"""Tension that fades while the ears are quiet, and is back the moment they feel something.

A drive holds its joint like a spring, as stiff as it was built. A body at rest does not: it lets its muscles go slack until they
barely carry it, so a shake finds nothing to ring on. The two ears say when that is safe.
"""
from __future__ import annotations

import math

import numpy as np

#: how quiet is quiet, as two ears feel it: a push off plain weight (g), and a turning of the head (rad/s for a weight 1 m up)
PUSH, TURN = .02, .10
#: how long quiet has to last before the tension goes, and how long it takes to come back (s for a weight 1 m up)
SETTLES, WAKES = .6, .02
#: a muscle that keeps pushing while it is being slackened gets used to it: the share of its strength that counts as pushing hard,
#: how long at that until it is used to it, and how long that takes to leak away (s for a weight 1 m up)
HARD, BUILDS, LEAKS = .10, 1., 5.
#: control samples an ear averages over when it is to let a tremor pass and mind only where it is being carried (7.5 Hz and up are gone)
SLOW = 16


class Tranquil:
    """`tension` 1 is every drive as stiff as built. With `strength` .6 it sinks to .4 while the ears are quiet.

    `keeps` leaves the effort that is meant (weight, righting, settling) whole, and slackens only the spring about the pose.
    Without it the muscle just lets go of its share of everything. `tolerance`: each muscle earns its tension back by using it.
    `slow`: the ears let a tremor pass, or it would keep them awake and never sink into the slack.
    """

    def __init__(self, one, strength=0., keeps=True, tolerance=True, slow=True):
        self.one, self.strength, self.keeps, self.tolerance, self.slow = one, strength, keeps, tolerance, slow
        s, bones = one.spans, one.body.skeleton
        i = bones.parts.head
        self.pin, self.beat = one.last[i], one.tall**.5
        middle = .5*(np.array(bones.heads[i])+bones.tails[i])-bones.heads[one.carrier[i]]
        self.ears = middle+np.array([[1., 0., 0.], [-1., 0., 0.]])*max(bones.bones[i].radius, .02*one.tall)
        self.calm, self.seen = 0., []
        self.used = np.zeros(len(s["sway"]))                                # to the tranquilizer, muscle by muscle
        self.tension = np.ones(len(self.used))

    def feel(self, seconds):
        """(push off its weight at the worse ear, g; the head's turning, rad a beat)."""
        s = self.one.spans
        frame = s["frame"].reshape(-1, 3, 3)[self.pin]
        at = s["pivot"].reshape(-1, 3)[self.pin]+self.ears @ frame.T
        wide = SLOW if self.slow else 1
        self.seen = [*self.seen[-(wide+1):], (at.copy(), frame.copy())]
        if len(self.seen) < wide+2:
            return np.inf, np.inf
        mean = lambda k, i: sum(x[i] for x in self.seen[k:k+wide])/wide
        (a, b, c), (was, now) = (mean(k, 0) for k in range(3)), (mean(k, 1) for k in (1, 2))
        push = np.linalg.norm(c-2*b+a, axis=1).max()/seconds**2/9.81
        turn = np.linalg.norm(now @ was.T-np.eye(3))/math.sqrt(2)/seconds
        return push, turn*self.beat

    def watch(self, seconds):
        """Once a control sample."""
        push, turn = self.feel(seconds)
        quiet = 1/(1+(push/PUSH)**2+(turn/TURN)**2)
        over = SETTLES if quiet > self.calm else WAKES
        self.calm += (quiet-self.calm)*min(1., seconds/self.beat/over)
        if self.tolerance:
            s = self.one.spans
            pushing = np.minimum(np.abs(s["torque"])/(HARD*s["peak"]), 1.)*self.calm
            self.used += seconds/self.beat*(pushing*(1-self.used)/BUILDS-self.used/LEAKS)
        self.tension = 1-self.strength*self.calm*(1-self.used)

    def want(self, want, target):
        """The setpoints for a drive this slack."""
        return target+(want-target)/self.tension if self.keeps else want
