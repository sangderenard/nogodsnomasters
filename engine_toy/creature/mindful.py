"""What a network feels and says, as kernels on a creature's own spans: nerves.Mind for anything that runs the compiled step.

`notice` lays out the network's input from the spans (nerves.feel, and record.sample before it), `utter` turns its answer into an
effort for every drive, and `speak` puts that in place of what the laws said. The network between them is its own compiled chip.
"""
from __future__ import annotations

import numpy as np

from . import nerves, record

F, J, ASKED = nerves.FEATURES, len(nerves.JOINT), nerves.ASKED
LIKE = 11

_small = lambda v: f"((({v}) * ({v}) + 1.0).sqrt() + abs({v})).log() * (1.0 if ({v}) >= 0.0 else -1.0)"

NOTICE = f'''
def notice(q, v, torque, peak, stiffness, sway, contact, contact_n, mass, lower, upper, frame, pivot, being, sense, hips, seen, hurt_now, adrift, tip, step, mind_like, mind_mean, mind_spread, mind_ear, mind_was, mind_past, mind_set, mind_x):
    tall = sense[47]
    beat = sense[48]
    span = {record.EVERY}.0 * step[0]
    fresh = 1.0 if mind_set[0] < 0.5 else 0.0
    third = 1.0 if mind_set[0] > 1.5 else 0.0
    weight = 0.0
    for part in range(__M__):
        weight = weight + mass[part] * 9.81
    for blank in range(__N1__ * {F}):
        mind_x[blank] = 0.0
    for point in range(__P__):
        on = contact[point]
        mind_x[on * {F} + 9] = mind_x[on * {F} + 9] + max(contact_n[point], 0.0) / weight
    for pin in range(__N__):
        real = mind_like[pin * {LIKE} + {LIKE-1}]
        row = (pin + 1) * {F}
        turned = v[pin + 6] * beat
        pull = torque[pin] / max(peak[pin], 1e-300)
        told = sway[pin] * stiffness[pin] / max(peak[pin], 1e-300)
        turned1 = fresh * turned + (1.0 - fresh) * mind_past[pin * 4]
        turned2 = fresh * turned + (1.0 - fresh) * mind_past[pin * 4 + 1]
        pull1 = fresh * pull + (1.0 - fresh) * mind_past[pin * 4 + 2]
        told1 = fresh * told + (1.0 - fresh) * mind_past[pin * 4 + 3]
        mind_past[pin * 4] = turned
        mind_past[pin * 4 + 1] = turned1
        mind_past[pin * 4 + 2] = pull
        mind_past[pin * 4 + 3] = told
        borne = mind_x[row + 9]
        mind_x[row] = q[pin]
        mind_x[row + 1] = q[pin] - lower[pin]
        mind_x[row + 2] = upper[pin] - q[pin]
        mind_x[row + 3] = {_small("turned")}
        mind_x[row + 4] = {_small("turned1")}
        mind_x[row + 5] = {_small("turned2")}
        mind_x[row + 6] = pull
        mind_x[row + 7] = pull1
        mind_x[row + 8] = {_small("told1")}
        mind_x[row + 9] = {_small("borne")}
        for kind in range(4):
            ache = hurt_now[pin * 4 + 4 + kind]
            mind_x[row + 10 + kind] = {_small("ache")}
        for trait in range({LIKE}):
            mind_x[row + 14 + trait] = mind_like[pin * {LIKE} + trait]
        for cell in range({J}):
            joined = (mind_x[row + cell] - mind_mean[cell]) / mind_spread[cell]
            mind_x[row + cell] = real * max(-8.0, min(8.0, joined))
    head = mind_ear[0]
    for ear in range(2):
        for side in range(3):
            mind_was[24 + ear * 3 + side] = pivot[head * 3 + side] + frame[head * 9 + side * 3] * mind_ear[1 + ear * 3] + frame[head * 9 + side * 3 + 1] * mind_ear[2 + ear * 3] + frame[head * 9 + side * 3 + 2] * mind_ear[3 + ear * 3]
    for ear2 in range(2):
        for way in range(3):
            push = 0.0
            for along in range(3):
                at = ear2 * 3 + along
                push = push + (mind_was[24 + at] - 2.0 * mind_was[12 + at] + mind_was[at]) * frame[head * 9 + along * 3 + way]
            push = third * push / (span * span) / 9.81
            mind_x[{J} + ear2 * 3 + way] = {_small("push")}
    rx = 0.0
    ry = 0.0
    rz = 0.0
    for col in range(3):
        rx = rx + frame[head * 9 + 6 + col] * mind_was[18 + 9 + 6 + 3 + col] - frame[head * 9 + 3 + col] * mind_was[18 + 9 + 6 + 6 + col]
        ry = ry + frame[head * 9 + col] * mind_was[18 + 9 + 6 + 6 + col] - frame[head * 9 + 6 + col] * mind_was[18 + 9 + 6 + col]
        rz = rz + frame[head * 9 + 3 + col] * mind_was[18 + 9 + 6 + col] - frame[head * 9 + col] * mind_was[18 + 9 + 6 + 3 + col]
    for axis in range(3):
        spun = third * 0.5 / span * beat * (rx * frame[head * 9 + axis] + ry * frame[head * 9 + 3 + axis] + rz * frame[head * 9 + 6 + axis])
        mind_x[{J+6} + axis] = {_small("spun")}
        mind_x[{J+9} + axis] = frame[head * 9 + 3 + axis]
        mind_x[{J+12} + axis] = (being[axis] - hips[axis]) / tall
        mind_x[{J+15} + axis] = being[3 + axis]
        going = sense[12 + axis] / beat
        before = fresh * going + (1.0 - fresh) * mind_was[42 + axis]
        mind_was[42 + axis] = going
        mind_x[{J+21} + axis] = {_small("going")}
        mind_x[{J+41} + axis] = {_small("before")}
    mind_x[{J+18}] = (sense[15] - being[0]) / tall
    mind_x[{J+19}] = (sense[18] - being[1]) / tall
    mind_x[{J+20}] = (sense[16] - being[2]) / tall
    for ray in range(12):
        mind_x[{J+24} + ray] = seen[ray]
    mind_x[{J+36}] = tip[0]
    mind_x[{J+37}] = tip[1]
    mind_x[{J+38}] = tip[2] * sense[42] + tip[3] * sense[43]
    mind_x[{J+39}] = tip[2] * sense[43] - tip[3] * sense[42]
    mind_x[{J+40}] = adrift[1]
    for sign in range(2):
        held = fresh * tip[sign] + (1.0 - fresh) * mind_was[45 + sign]
        mind_was[45 + sign] = tip[sign]
        mind_x[{J+44} + sign] = held
    mind_x[{J+46}] = 1.0
    for blot in range({J}):
        mind_x[blot] = 0.0
    for fact in range({F-J}):
        known_ = (mind_x[{J} + fact] - mind_mean[{J} + fact]) / mind_spread[{J} + fact]
        mind_x[{J} + fact] = max(-8.0, min(8.0, known_))
    for old in range(6):
        mind_was[old] = mind_was[12 + old]
        mind_was[12 + old] = mind_was[24 + old]
    for cell2 in range(9):
        mind_was[33 + cell2] = frame[head * 9 + cell2]
    mind_set[0] = mind_set[0] + 1.0
    return mind_x, mind_was, mind_past, mind_set
'''

UTTER = f'''
def utter(mind_out, mind_like, mind_set, peak, stiffness, mind_effort):
    for pin in range(__N__):
        said_ = mind_out[(pin + 1) * {ASKED} + {nerves.ASKED_JOINT.index("effort")}] * mind_set[1]
        mind_effort[pin] = mind_like[pin * {LIKE} + {LIKE-1}] * 0.5 * (said_.exp() - (0.0 - said_).exp()) * peak[pin] / stiffness[pin]
    return mind_effort
'''

SPEAK = '''
def speak(mind_effort, stiffness, sway, known):
    for pin in range(__N__):
        known[pin] = known[pin] + (mind_effort[pin] - sway[pin]) * stiffness[pin]
        sway[pin] = mind_effort[pin]
    return sway, known
'''

#: the spans that say which creature, and which network
OWN = "mind_like", "mind_mean", "mind_spread", "mind_ear", "mind_set"
KERNELS = {"notice": NOTICE, "utter": UTTER, "speak": SPEAK}


def spans(e):
    n = e["N"]
    return {"mind_like": LIKE*n, "mind_mean": F, "mind_spread": F, "mind_ear": 7, "mind_was": 47, "mind_past": 4*n, "mind_set": 2, "mind_x": F*(n+1), "mind_out": ASKED*(n+1), "mind_effort": n}


def lay(one, weights):
    """A creature's own numbers for its network, written on its spans."""
    s, mind = one.spans, nerves.Mind(one, weights, tensors="none")
    s["mind_like"][:mind.like.size] = mind.like.ravel()
    s["mind_mean"][:], s["mind_spread"][:] = mind.lessons.scale["mean"], mind.lessons.scale["spread"]
    s["mind_ear"][:] = one.ease.pin, *one.ease.ears.ravel()
    s["mind_set"][:] = 0., mind.lessons.scale["joint"][nerves.ASKED_JOINT.index("effort")]
    return mind


def given(mind=None):
    """What the network's chip is given for one creature, beside `x`."""
    if mind is None:                                       # a creature with no network of its own
        shapes = {**{k: s for k, s in nerves.shapes().items()}, **{k: (1, nerves.NODES, nerves.NODES) for k in ("near", "up", "down")}, **{k: (nerves.NODES, ASKED) for k in ("joint", "brain")}}
        return {k: np.zeros(s) for k, s in shapes.items()}
    joint, brain = mind.lessons.masks(mind, 1)
    return {**mind.weights, **dict(zip(("near", "up", "down"), mind.wire)), "joint": joint[0], "brain": brain[0]}
