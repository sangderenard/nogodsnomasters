"""A yoke across the shoulders with a bucket on either side, to load a creature with weight it was not built for.

The bar and the two buckets are one more part of the body, fixed to the bone the shoulders are on. Its weight, its middle and its whole
moment follow the water in it, and everything that weighs, balances or pushes counts it with the rest. Water is a number a bucket; a host only sets it.
"""
from __future__ import annotations

import numpy as np

#: what a full bucket holds, and what the bar and the empty buckets weigh, of the creature's own mass
HOLDS, BAR, EMPTY = .15, .02, .01
#: how much a click pours (of a full bucket)
POURS = .2
#: `yoke`: on, water left, water right (0 to 1), and what it is now
SPANS = {"yoke": 6, "yoke_full": 6, "yoke_unit": 27, "yoke_lump": 9, "yoke_ends": 12, "yoke_at": 12, "yoke_to": 1}

YOKE = f'''
def yoke(yoke, yoke_full, yoke_unit, yoke_lump, yoke_ends, yoke_at, yoke_to, com, mass, tensor, coms, frame, pivot, whole_set):
    at = __M__ - 1
    up = yoke_to[0]
    before = 0.0
    high = 0.0
    for part in range(__M__):
        before = before + mass[part]
        high = high + mass[part] * coms[part * 3 + 1]
    after = before - mass[at]
    now = high - mass[at] * coms[at * 3 + 1]
    weight = 0.0
    mx = 0.0
    my = 0.0
    mz = 0.0
    for lump in range(3):
        water = min(max(yoke[lump], 0.0), 1.0) if lump > 0 else 0.0
        weighs = yoke[0] * (yoke_full[lump] + water * yoke_full[3 + lump])
        yoke[3 + lump] = weighs
        weight = weight + weighs
        lx = yoke_lump[lump * 3]
        ly = yoke_lump[lump * 3 + 1]
        lz = yoke_lump[lump * 3 + 2]
        mx = mx + weighs * lx
        my = my + weighs * ly
        mz = mz + weighs * lz
        now = now + weighs * (pivot[up * 3 + 1] + frame[up * 9 + 3] * lx + frame[up * 9 + 4] * ly + frame[up * 9 + 5] * lz)
    after = after + weight
    mass[at] = weight
    com[at * 3] = mx / weight if weight > 0.0 else yoke_lump[0]
    com[at * 3 + 1] = my / weight if weight > 0.0 else yoke_lump[1]
    com[at * 3 + 2] = mz / weight if weight > 0.0 else yoke_lump[2]
    for blank in range(9):
        tensor[at * 9 + blank] = 0.0
    for piece in range(3):
        heavy = yoke[3 + piece]
        dx = yoke_lump[piece * 3] - com[at * 3]
        dy = yoke_lump[piece * 3 + 1] - com[at * 3 + 1]
        dz = yoke_lump[piece * 3 + 2] - com[at * 3 + 2]
        tensor[at * 9] = tensor[at * 9] + heavy * (yoke_unit[piece * 9] + dy * dy + dz * dz)
        tensor[at * 9 + 1] = tensor[at * 9 + 1] - heavy * dx * dy
        tensor[at * 9 + 2] = tensor[at * 9 + 2] - heavy * dx * dz
        tensor[at * 9 + 3] = tensor[at * 9 + 3] - heavy * dy * dx
        tensor[at * 9 + 4] = tensor[at * 9 + 4] + heavy * (yoke_unit[piece * 9 + 4] + dx * dx + dz * dz)
        tensor[at * 9 + 5] = tensor[at * 9 + 5] - heavy * dy * dz
        tensor[at * 9 + 6] = tensor[at * 9 + 6] - heavy * dz * dx
        tensor[at * 9 + 7] = tensor[at * 9 + 7] - heavy * dz * dy
        tensor[at * 9 + 8] = tensor[at * 9 + 8] + heavy * (yoke_unit[piece * 9 + 8] + dx * dx + dy * dy)
    whole_set[13] = whole_set[13] + now / after - high / before
    for end in range(4):
        for side in range(3):
            yoke_at[end * 3 + side] = pivot[up * 3 + side] + frame[up * 9 + side * 3] * yoke_ends[end * 3] + frame[up * 9 + side * 3 + 1] * yoke_ends[end * 3 + 1] + frame[up * 9 + side * 3 + 2] * yoke_ends[end * 3 + 2]
    return yoke, yoke_at, com, mass, tensor, whole_set
'''


def lay(s, d, last, carrier, e):
    """Where it sits on this body, and what it weighs there. It weighs nothing until `yoke[0]` is 1."""
    bones, m, tall = d.skeleton, e["M"], d.tall
    if len(d.bodies) > m-1:
        raise ValueError(f"{len(d.bodies)} parts leave no room for the yoke in {m}")
    chest = d.chest
    pin, base = last[chest], np.asarray(bones.heads[carrier[chest]], float)
    arms = [np.asarray(bones.heads[i]) for i, up in enumerate(bones.parent) if up == chest and abs(bones.heads[i][0]-bones.heads[chest][0]) > .02*tall]
    top = np.asarray(max((bones.heads[chest], bones.tails[chest], *arms), key=lambda x: x[1]), float)
    middle = np.array([bones.heads[chest][0], top[1]+bones.bones[chest].radius*.5, np.mean([a[2] for a in arms]) if arms else top[2]])
    half = max([.42*tall, *(abs(a[0]-middle[0])+.22*tall for a in arms)])
    floor = float((np.asarray(bones.heads)[:, 1]).min())
    drop = min(.4*tall, .5*max(middle[1]-floor, 0.))
    ends = np.array([middle+[half, 0, 0], middle-[half, 0, 0], middle+[half, -drop, 0], middle-[half, drop, 0]])-base
    s["yoke_ends"][:], s["yoke_to"][0] = ends.ravel(), pin
    kg = d.mass.sum()
    s["yoke_full"][:] = BAR*kg, EMPTY*kg, EMPTY*kg, 0., HOLDS*kg, HOLDS*kg
    # their moments for each kilogram: a rod along x, and two squat cylinders as wide as they are deep
    r, rod = .1*tall, (2*half)**2/12
    can = [r*r/4+(1.6*r)**2/12, r*r/2, r*r/4+(1.6*r)**2/12]
    s["yoke_unit"].reshape(3, 9)[:] = [np.diag(x).ravel() for x in ([1e-3*rod, rod, rod], can, can)]
    s["yoke_lump"].reshape(3, 3)[:] = [middle-base, ends[2], ends[3]]
    s["com"].reshape(-1, 3)[m-1] = middle-base
    s["body"][m-1] = pin
    s["carries"].reshape(m, -1)[m-1] = s["carries"].reshape(m, -1)[[k for k in range(len(d.bodies)) if s["body"][k] == pin][-1]]
