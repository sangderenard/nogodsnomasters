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


def hops(skeleton, n):
    """(joints between each two pins, joints between each pin and the core), along the body's own graph."""
    pins = [i for i, p in enumerate(skeleton.pins) if p.stage.simulated]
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


def spreads(skeleton, n):
    """(how much a joint is braced by each other that gives way, and by the core), fading along the body's own graph."""
    far, out = hops(skeleton, n)
    fades = lambda x: np.where(np.isfinite(x), FADE**np.where(np.isfinite(x), x, 0), 0.)
    return fades(far), fades(out)


class Tranquil:
    """The dials of `instinct.ease`, and what it came to. With `strength` .6 the muscles sink to .4 of their tension while the ears are quiet.

    `core` braces outward from the trunk at the ears' alarm, `local` about a joint that gives way; `tolerance` lets a muscle that keeps
    working earn its tension back.
    """

    def __init__(self, one):
        self.one, self.pin, self.ears = one, int(one.spans["ease_ears"][0]), one.spans["ease_ears"][1:].reshape(2, 3)
        self.tension, self.used, self.radiates = one.spans["tension"], one.spans["ease_used"], one.spans["ease_out"]

    @property
    def on(self):
        return bool(self.strength or self.core or self.local)


def _dial(name, i):
    return property(lambda self: self.one.spans["ease_set"][i], lambda self, x: self.one.spans["ease_set"].__setitem__(i, x))


for _i, _name in enumerate(("strength", "core", "local")):
    setattr(Tranquil, _name, _dial(_name, _i))
Tranquil.calm, Tranquil.tolerance = _dial("calm", 4), _dial("tolerance", 7)
