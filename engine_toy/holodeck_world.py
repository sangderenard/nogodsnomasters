"""The place the holodeck shows: its triangles, and the Bezier lattice its ground is held on.

The place is the storyboard's underground hall: rolling stone, three concrete steps and a broken block beside a lit shaft,
pilasters and strip lamps. The room stands somewhere in it and its floor takes the shape of the ground there. What stands
higher than the floor can reach is a kerb underfoot, too high to step over; the rest of it is drawn on the screens and on
the floor behind the kerb.

The lattice belongs to the ground, not to the room. Its seams lie `STEP` metres apart where the ground is smooth and in
pairs `SHARP` metres apart on every upright face, so a wall keeps its shape as the ground runs across the room.
"""

from functools import lru_cache

import numpy as np

STEP = 0.90
SHARP = 0.02
CEILING = 4.6
BOX = (9.0, 0.16, 0.0)                      # where the room itself stands in the place it shows; the ground is level round it
SHAFT_LIT = 0.25                            # the tag of what the shaft's glow falls on; 1 is what gives light
X0, X1, Z0, Z1 = -3.8, 12.6, -4.6, 4.6      # the hall's inner faces
SHAFT = (1.2, 4.2, 0.55, 2.35)
SHAFT_BOTTOM = -3.6
KERB = 0.45                                 # how far a solid thing's foot stands out of the ground
TALL = 1.20                                 # and from what height a thing is one
DATUM = 0.02                                # the ground's lowest, the floor at rest
OUTSIDE = 2.8                               # solid ground kept beyond the hall's faces, for the room's far side
LAMPS = (-1.5, 1.5, 4.5, 7.5, 10.5)
STONE = np.array([0.36, 0.38, 0.39])
SLAB = np.array([0.52, 0.49, 0.44])
#: what stands on the ground: x0 x1 y1 z0 z1, its colour
BLOCKS = ((-0.35, 0.70, 0.34, -0.65, 0.50, SLAB), (0.70, 1.85, 0.62, -0.65, 0.50, SLAB * 0.95),
          (1.85, 3.15, 0.86, -0.65, 0.50, np.array([0.58, 0.34, 0.24])), (3.15, 4.45, 0.46, -0.65, 0.50, SLAB * 0.90),
          (1.05, 4.45, 0.30, 0.50, 0.55, np.array([0.66, 0.54, 0.22])))
#: the room and its rack, as they stand round BOX in the level
STANDS = tuple((BOX[0] + x0, BOX[0] + x1, BOX[1] + top, BOX[2] + z0, BOX[2] + z1, np.array([0.13, 0.15, 0.18]))
               for x0, x1, top, z0, z1 in ((-2.14, 2.14, 3.14, -2.14, 2.14), (-0.47, 0.57, 1.78, 2.20, 2.88)))
PILASTERS = tuple((x - 0.25, x + 0.25, CEILING, z0, z1, np.array([0.20, 0.22, 0.25]))
                  for x in LAMPS for z0, z1 in ((Z0, -3.95), (3.95, Z1)))


def rolling(x, z):
    """The open ground's height."""
    hills = (0.56 * np.exp(-((x - 1.1) ** 2 / 3.8 + (z + 1.25) ** 2 / 1.45))
             + 0.44 * np.exp(-((x - 4.8) ** 2 / 4.2 + (z + 1.05) ** 2 / 1.9)))
    runs = np.clip((6.2 - x) / 1.4, 0.0, 1.0)        # it runs out level before the room
    return np.maximum(0.02, (hills + 0.14 * np.sin(0.55 * x + 0.35) * np.cos(0.65 * z)) * runs * runs * (3.0 - 2.0 * runs) + BOX[1])


def ground(x, z):
    """How high the place is at each point, solid things to their tops; the shaft's bottom where it is open."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    y = rolling(x, z)
    a, b, c, d = SHAFT
    y = np.where((x > a) & (x < b) & (z > c) & (z < d), SHAFT_BOTTOM, y)
    for x0, x1, top, z0, z1, _ in (*BLOCKS, *STANDS, *PILASTERS):
        y = np.where((x > x0) & (x < x1) & (z > z0) & (z < z1), np.maximum(y, top), y)
    return np.where((x < X0) | (x > X1) | (z < Z0) | (z > Z1), CEILING, y)


def level(x, z):
    """What the floor is to be at each point: the ground, or a kerb where something tall stands; 0 over the shaft."""
    y = ground(x, z)
    return np.maximum(0.0, np.where(y > TALL, rolling(x, z) + KERB, y) - DATUM)


def _edges(axis):
    low, high = (0, 1) if axis == 0 else (3, 4)
    found = {round(block[k], 6) for block in (*BLOCKS, *STANDS, *PILASTERS) for k in (low, high)}
    found |= set(SHAFT[:2] if axis == 0 else SHAFT[2:]) | ({X0, X1} if axis == 0 else {Z0, Z1})
    return sorted(found)


@lru_cache(maxsize=None)
def seams(axis):
    """The lattice's seams along x (0) or z (1): a pair on each upright face, the rest shared out between them."""
    low, high = ((X0, X1), (Z0, Z1))[axis]
    faces = _edges(axis)
    if min(np.diff(faces)) < 2 * SHARP:
        raise ValueError("Two upright faces stand closer than the lattice can hold")
    fixed = [low - OUTSIDE, *(f + s for f in faces for s in (-SHARP / 2, SHARP / 2)), high + OUTSIDE]
    out = [fixed[0]]
    for a, b in zip(fixed, fixed[1:]):
        out += np.linspace(a, b, max(1, int(np.ceil((b - a) / STEP - 1e-9))) + 1)[1:].tolist()
    return np.array(out)


def sharp_seams(axis):
    """Which inner seams bound an upright face: the surface may turn a corner there."""
    s = seams(axis)
    return np.array([min(b - a, c - b) < 1.5 * SHARP for a, b, c in zip(s, s[1:], s[2:])])


def _quad(a, b, c, d, colour, shines=False):
    p = np.array([a, b, c, a, c, d], float)
    n = np.cross(p[1] - p[0], p[2] - p[0])
    n /= np.linalg.norm(n)
    return [(*v, *n, *colour, 1.0 if shines else SHAFT_LIT) for v in p]


def triangles():
    """The place as the projector draws it: ten numbers a vertex (place, normal, colour, its tag)."""
    out = []
    xs, zs = (np.unique(np.concatenate([np.linspace(a, b, n), [e for e in _edges(k) if a < e < b]]))
              for k, (a, b, n) in enumerate(((X0, X1, 66), (Z0, Z1, 38))))
    a, b, c, d = SHAFT
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        for k, (z0, z1) in enumerate(zip(zs, zs[1:])):
            if a <= (x0 + x1) / 2 <= b and c <= (z0 + z1) / 2 <= d:
                continue
            h = lambda x, z: (x, float(rolling(x, z)), z)   # noqa: E731
            shade = STONE * (0.94 if (int(np.floor(x0)) + int(np.floor(z0))) % 2 == 0 else 1.04)
            out += _quad(h(x0, z0), h(x0, z1), h(x1, z1), h(x1, z0), shade)
    dark = np.array([0.16, 0.19, 0.22])
    out += _quad((a, SHAFT_BOTTOM, c), (a, SHAFT_BOTTOM, d), (b, SHAFT_BOTTOM, d), (b, SHAFT_BOTTOM, c), (0.08, 0.24, 0.28))
    for top, low, colour in ((0.60, -0.7, dark), (-0.7, -1.6, dark * 0.75), (-1.6, -1.82, np.array([0.14, 0.72, 0.78])),
                             (-1.82, -2.8, dark * 0.55), (-2.8, -3.02, np.array([0.85, 0.44, 0.12])), (-3.02, SHAFT_BOTTOM, dark * 0.4)):
        lit = colour.max() > 0.65
        out += _quad((a, low, c), (b, low, c), (b, top, c), (a, top, c), colour, lit)
        out += _quad((b, low, d), (a, low, d), (a, top, d), (b, top, d), colour, lit)
        out += _quad((a, low, d), (a, low, c), (a, top, c), (a, top, d), colour * 0.9, lit)
        out += _quad((b, low, c), (b, low, d), (b, top, d), (b, top, c), colour * 0.9, lit)
    for x0, x1, y, z0, z1, colour in (*BLOCKS, *STANDS, *PILASTERS):
        out += _quad((x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0), colour)
        out += _quad((x0, 0, z1), (x1, 0, z1), (x1, y, z1), (x0, y, z1), colour)
        out += _quad((x1, 0, z0), (x0, 0, z0), (x0, y, z0), (x1, y, z0), colour)
        out += _quad((x1, 0, z1), (x1, 0, z0), (x1, y, z0), (x1, y, z1), colour)
        out += _quad((x0, 0, z0), (x0, 0, z1), (x0, y, z1), (x0, y, z0), colour)
    wall, top = np.array([0.28, 0.30, 0.33]), CEILING
    out += _quad((X0, 0, Z0), (X1, 0, Z0), (X1, top, Z0), (X0, top, Z0), wall)
    out += _quad((X1, 0, Z1), (X0, 0, Z1), (X0, top, Z1), (X1, top, Z1), wall * 0.94)
    out += _quad((X1, 0, Z0), (X1, 0, Z1), (X1, top, Z1), (X1, top, Z0), wall * 0.78)
    out += _quad((X0, 0, Z1), (X0, 0, Z0), (X0, top, Z0), (X0, top, Z1), wall * 0.72)
    out += _quad((X0, top, Z0), (X1, top, Z0), (X1, top, Z1), (X0, top, Z1), (0.16, 0.18, 0.21))
    out += _quad((X1 - .08, 0, -1.05), (X1 - .08, 0, 1.05), (X1 - .08, 3.1, 1.05), (X1 - .08, 3.1, -1.05), (0.92, 0.76, 0.50), True)
    out += _quad((X0 + .08, 1.6, 1.4), (X0 + .08, 1.6, -1.4), (X0 + .08, 2.25, -1.4), (X0 + .08, 2.25, 1.4), (0.36, 0.74, 0.88), True)
    for x in LAMPS:
        out += _quad((x - .18, top - .04, -1.8), (x + .18, top - .04, -1.8), (x + .18, top - .04, 1.8), (x - .18, top - .04, 1.8),
                     (0.95, 0.92, 0.80) if x > 0 else (0.65, 0.88, 0.98), True)
    return np.array(out, np.float32)
