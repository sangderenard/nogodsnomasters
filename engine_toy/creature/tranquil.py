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
#: bracing, the other way on the same dial. Muscles that pull against each other cancel, and what is left of their frustrated torque is a
#: stiffer, better damped joint. How much of it is left a joint further from the core, or from a joint that is giving way
FADE = .6
#: a joint is giving way when it is turned against its own push: at this (rad/s for a weight 1 m up, at full strength) entirely so,
#: and how long a joint remembers that it was (s for a weight 1 m up)
GIVES, MINDS = .5, .3


def hops(one):
    """(joints between each two pins, joints between each pin and the core), along the body's own graph."""
    s, n = one.spans, len(one.spans["sway"])
    skeleton = one.body.skeleton
    pins = one.pins = [i for i, p in enumerate(skeleton.pins) if p.stage.simulated]
    bones, parent = [skeleton.pins[i].bone for i in pins], skeleton.parent
    jointed = set(bones)

    def line(i):
        out = []
        while i >= 0:
            if i in jointed:
                out.append(i)
            i = parent[i]
        return out
    lines = {b: line(b) for b in jointed}
    apart = lambda a, b: len(set(lines[a]) ^ set(lines[b]))
    core = [b for b in jointed if b in set(skeleton.parts.trunk)] or [min(jointed, key=lambda b: len(lines[b]))]
    far, out = np.full((n, n), np.inf), np.full(n, np.inf)
    for i, a in enumerate(bones):
        out[i] = min(apart(a, b) for b in core)
        far[i, :len(bones)] = [apart(a, b) for b in bones]
    return far, out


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
        self.calm, self.quiet, self.seen = 0., 1., []
        self.used = np.zeros(len(s["sway"]))                                # to the tranquilizer, muscle by muscle
        self.tension = np.ones(len(self.used))
        self.core = self.local = 0.                                         # how many times stiffer the ears' alarm, and a joint giving way, make a joint
        far, out = hops(one)
        self.reach, self.radiates = np.where(np.isfinite(far), FADE**np.where(np.isfinite(far), far, 0), 0.), np.where(np.isfinite(out), FADE**np.where(np.isfinite(out), out, 0), 0.)
        self.gave, self.braced = np.zeros(len(self.used)), np.zeros(len(self.used))

    @property
    def on(self):
        return self.strength or self.core or self.local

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
        self.quiet = quiet if np.isfinite(push) else 1.                       # until it has felt anything there is no trouble
        over = SETTLES if quiet > self.calm else WAKES
        self.calm += (quiet-self.calm)*min(1., seconds/self.beat/over)
        if self.tolerance:
            s = self.one.spans
            pushing = np.minimum(np.abs(s["torque"])/(HARD*s["peak"]), 1.)*self.calm
            self.used += seconds/self.beat*(pushing*(1-self.used)/BUILDS-self.used/LEAKS)
        s, n = self.one.spans, len(self.used)
        if self.local:
            against = -s["torque"]/s["peak"]*s["v"][6:6+n]*self.beat
            self.gave = np.maximum(self.gave*math.exp(-seconds/self.beat/MINDS), np.clip(against/GIVES, 0., 1.))
        self.braced = self.one.scale["brace"]*self.core*(1-self.calm)*self.radiates+self.one.scale["yields"]*self.local*(self.reach*self.gave).max(1)
        self.tension = np.maximum(.05, 1-self.one.scale["slack"]*self.strength*self.calm*(1-self.used)+self.braced)

    def want(self, want, target):
        """The setpoints for a drive this slack."""
        if not self.keeps:
            return want
        # a limb swung out is braced where the swing has it, not pulled back to the pose
        swing, s = self.one.swing.state, self.one.spans
        pose = target+swing["away"][0]
        return pose+(want-pose)/self.tension+(self.tension-1)*s["damping"]/s["stiffness"]*swing["going"][0]/self.tension
