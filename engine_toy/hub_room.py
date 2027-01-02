"""The portal hub: a round cellar of dark blue cobble with a ring of doors, as many as there are services running.

Everything on the ring is a `bay`: a door with its sheet, a torch on the wall beside it and a wooden sign over it. A bay is one body
with one pose, so the ring is laid once with MOST bays and a law turns each to its place (`ring`): n bays stand evenly round the
circle, the rest are out of sight. The signs are in runes, and the runes say nothing.

    stone()         the room: finish -> (corners, normals), each (3 triangles, 3), its middle on the ground at 0
    bay(k)          bay k as it stands at angle 0, on +z, facing the middle
    ring(n)         where n bays stand: each one's angle
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

import portal_bodies as bodies

RADIUS = 4.6                       # m to the wall's face
HEIGHT = 2.75                      # m: a walker's crown is at 1.75 and a jump lifts it under a metre
MOST = 12                          # bays the circle has room for
DOOR_AT = RADIUS - 0.10            # m: how far out a door's sheet stands
HALL = 1.30                        # m across a hallway: one to every quarter of the compass, and no door stands there
CLEAR, SPREAD = 20 / 90, 66 / 90     # of a quarter: where its first door stands, and how far the others go on from there
SEED = 1131                        # the stones and the runes are the same every time

#: name -> (colour, roughness, metal, what it is made of)
FINISHES = {
    "hub-cobble-0": ((0.026, 0.040, 0.072), 0.62, 0.0, "concrete"), "hub-cobble-1": ((0.034, 0.050, 0.086), 0.55, 0.0, "concrete"),
    "hub-cobble-2": ((0.020, 0.030, 0.058), 0.70, 0.0, "concrete"), "hub-mortar": ((0.010, 0.012, 0.018), 0.95, 0.0, "concrete"),
    "hub-wood": ((0.070, 0.038, 0.018), 0.80, 0.0, "studio-oak"), "hub-rune": ((0.006, 0.005, 0.004), 0.90, 0.0, "studio-oak"),
    "hub-iron": ((0.030, 0.029, 0.030), 0.55, 0.7, "steel-plate"), "hub-char": ((0.012, 0.009, 0.008), 0.95, 0.0, "studio-oak"),
    "hub-flame": ((1.0, 0.42, 0.10), 0.90, 0.0, "elastomer"),
}


class _Heap:
    """Triangles by finish."""

    def __init__(self):
        self.rows = {}

    def add(self, finish, points, faces, smooth=True):
        from creature import gltf_io

        points, faces = np.asarray(points, float), np.asarray(faces, int)
        corners = points[faces]
        if smooth:
            normals = gltf_io.smooth_normals(points, faces)[faces]
        else:
            n = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
            normals = np.repeat((n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12))[:, None], 3, axis=1)
        self.rows.setdefault(finish, []).append((corners.reshape(-1, 3), normals.reshape(-1, 3)))

    def box(self, finish, low, high, turn=None, at=(0, 0, 0)):
        x, y, z = (np.array([low[i], high[i]]) for i in range(3))
        p = np.array([(a, b, c) for a in x for b in y for c in z], float)
        f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
        self.add(finish, (p if turn is None else p @ np.asarray(turn).T) + at, f, smooth=False)

    def lathe(self, finish, profile, at, sides=14):
        """(radius, height) pairs turned about the upright through `at`."""
        a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        p = np.array([(r * np.cos(t), y, r * np.sin(t)) for r, y in profile for t in a]) + at
        k = np.arange(sides)
        f = [t for i in range(len(profile) - 1) for t in np.concatenate([
            np.stack([i * sides + k, (i + 1) * sides + k, i * sides + (k + 1) % sides], 1),
            np.stack([i * sides + (k + 1) % sides, (i + 1) * sides + k, (i + 1) * sides + (k + 1) % sides], 1)])]
        self.add(finish, p, f)

    def done(self):
        return {name: tuple(np.concatenate(each) for each in zip(*rows)) for name, rows in self.rows.items()}


GRID = 5                           # a stone's face has this many corners each way


def _stones(heap, rng, count, face, bulge, grid=GRID):
    """Stones on a surface. `face(k, u, v, out)` places the point (u, v) of stone k, each -1..1, raised by `out`."""
    u, v = np.meshgrid(np.linspace(-1, 1, grid), np.linspace(-1, 1, grid), indexing="ij")
    fall = (1 - np.abs(u) ** 3.2) * (1 - np.abs(v) ** 3.2)                     # flat on top, down to the mortar at its edge
    a = np.arange(grid * grid).reshape(grid, grid)
    quad = np.concatenate([np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:]], -1).reshape(-1, 3), np.stack([a[:-1, :-1], a[1:, 1:], a[:-1, 1:]], -1).reshape(-1, 3)])
    kinds = rng.integers(0, 3, count)
    for kind in range(3):
        points, faces = [], []
        for k in np.flatnonzero(kinds == kind):
            lean = rng.normal(0, 0.16, 2)
            top = bulge * (0.65 + 0.7 * rng.random()) * (1 + lean[0] * u + lean[1] * v) + rng.normal(0, 0.0022, u.shape)
            round_ = 1 - 0.13 * (u * v) ** 2                                   # its corners are worn
            points.append(face(k, u * round_, v * round_, fall ** 0.45 * top - 0.012 * (fall < 1e-6)))
            faces.append(quad + grid * grid * (len(points) - 1))
        if points:
            heap.add(f"hub-cobble-{kind}", np.concatenate(points), np.concatenate(faces))


def _clear(t, half):
    """What is left of a stone from t - half to t + half round the wall, without the mouths of the four hallways."""
    gap = np.arcsin(HALL / 2 / RADIUS) + 0.0026
    low, high = t - half, t + half
    for k in range(int(np.floor(low / (np.pi / 2))), int(np.ceil(high / (np.pi / 2))) + 1):
        a, b = k * np.pi / 2 - gap, k * np.pi / 2 + gap
        if low < b and high > a:
            return [((x + y) / 2, (y - x) / 2) for x, y in ((low, min(high, a)), (max(low, b), high)) if y - x > 0.02]
    return [(t, half)]


@lru_cache(maxsize=1)
def stone():
    rng, heap = np.random.default_rng(SEED), _Heap()
    # the wall, course on course, no joint above a joint
    y, wall = 0.0, []
    while y < HEIGHT - 0.02:
        tall = min(rng.uniform(0.15, 0.25), HEIGHT - y)
        cuts = np.cumsum(rng.uniform(0.24, 0.46, 200))
        cuts = cuts[: np.searchsorted(cuts, 2 * np.pi * RADIUS)] / (2 * np.pi * RADIUS)
        edges = np.append(cuts / cuts[-1], 1 + cuts[0] / cuts[-1]) * 2 * np.pi + rng.uniform(0, 6)
        wall += [((a + b) / 2, (b - a) / 2 - 0.0026, y + tall / 2, tall / 2 - 0.011) for a, b in zip(edges, edges[1:])]
        y += tall
    # a hallway's mouth has no stones; those beside it end at its jamb
    wall = np.array([(m, h, *up) for t, half, *up in wall for m, h in _clear(t, half)])

    def on_wall(k, u, v, out):
        t, r = wall[k, 0] - wall[k, 1] * u, RADIUS - out
        return np.stack([r * np.sin(t), wall[k, 2] + wall[k, 3] * v, r * np.cos(t)], -1).reshape(-1, 3)

    _stones(heap, rng, len(wall), on_wall, 0.045)
    # the floor in rings, trodden flat; the ceiling the same, of larger stones that hang lower towards the wall
    for level, up, deep, low, high, bulge in ((0.0, 1, 0.20, 0.17, 0.30, 0.014), (HEIGHT, -1, 0.34, 0.30, 0.55, 0.05)):
        slabs, r = [], 0.0
        while r < RADIUS - 0.02:
            wide = min(deep * rng.uniform(0.85, 1.15), RADIUS - r)
            n = max(int(round(2 * np.pi * (r + wide / 2) / rng.uniform(low, high))), 3 if r < 0.01 else 6)
            turn = rng.uniform(0, 6)
            slabs += [(turn + 2 * np.pi * (k + 0.5) / n, np.pi / n - 0.012 / (2 * r + wide), r + wide / 2, wide / 2 - 0.010) for k in range(n)]
            r += wide
        slabs = np.array(slabs)

        def on_flat(k, u, v, out, slabs=slabs, level=level, up=up):
            t, q = slabs[k, 0] - up * slabs[k, 1] * u, slabs[k, 2] + slabs[k, 3] * v
            return np.stack([q * np.sin(t), level + up * (out - (0.014 if up > 0 else 0.0)), q * np.cos(t)], -1).reshape(-1, 3)

        _stones(heap, rng, len(slabs), on_flat, bulge)
    # what is behind the stones
    a = np.linspace(0, 2 * np.pi, 97)
    ring_ = np.stack([np.sin(a), 0 * a, np.cos(a)], -1) * (RADIUS + 0.004)
    k = np.arange(96)
    solid = np.array([m for m in range(96) if _clear(float(a[m] + a[m + 1]) / 2, np.pi / 96) == [((a[m] + a[m + 1]) / 2, np.pi / 96)]])
    heap.add("hub-mortar", np.concatenate([ring_, ring_ + (0, HEIGHT, 0)]), np.concatenate([np.stack([solid, solid + 98, solid + 1], 1), np.stack([solid, solid + 97, solid + 98], 1)]))
    for y, way in ((-0.022, 1), (HEIGHT + 0.006, -1)):
        points = np.concatenate([[(0, y, 0)], ring_ + (0, y, 0)])
        heap.add("hub-mortar", points, np.stack([0 * k, k + 1, k + 2], 1)[:, ::way], smooth=False)
    return heap.done()


def _runes(heap, rng, x, y, z, tall, count):
    """Marks cut in a sign that faces -z: a stave and a few twigs each. They are no alphabet."""
    pitch = tall * 0.62
    for k in range(count):
        at = x + (k - (count - 1) / 2) * pitch
        strokes = [((0.0, -0.5), (0.0, 0.5))]
        for _ in range(rng.integers(1, 4)):
            side, foot, reach = rng.choice((-1, 1)), rng.uniform(-0.40, 0.35), rng.uniform(0.18, 0.34)
            strokes.append(((0.0, foot), (side * reach * 0.8, foot + rng.choice((-1, 1)) * reach * 0.8)))
        if rng.random() < 0.35:
            strokes.append(((0.24, -0.5), (0.24, 0.5)))
        for (x0, y0), (x1, y1) in strokes:
            y0, y1 = np.clip((y0, y1), -0.5, 0.5)
            a, b = np.array([at + x0 * tall, y + y0 * tall]), np.array([at + x1 * tall, y + y1 * tall])
            way = (b - a) / (np.linalg.norm(b - a) + 1e-9)
            across = np.array([-way[1], way[0]]) * tall * 0.055
            p = np.array([[*(a - across), z], [*(b - across * 0.6), z], [*(b + across * 0.6), z], [*(a + across), z]])
            heap.add("hub-rune", p, [(0, 2, 1), (0, 3, 2)] if np.cross(p[1] - p[0], p[2] - p[0])[2] > 0 else [(0, 1, 2), (0, 2, 3)], smooth=False)


def torch(out):
    """A torch on a wall whose face is `out` m away on +z: an iron ring on a plate, a stave leaning out of it, and its flame."""
    heap = _Heap()
    heap.box("hub-iron", (-0.045, 1.42, out - 0.075), (0.045, 1.66, out - 0.045))
    heap.lathe("hub-iron", [(0.040, 1.535), (0.046, 1.535), (0.046, 1.565), (0.040, 1.565), (0.040, 1.535)], (0, 0, out - 0.13), 12)
    heap.lathe("hub-wood", [(0.0, 1.38), (0.017, 1.385), (0.026, 1.70), (0.0, 1.70)], (0, 0, out - 0.13), 10)
    heap.lathe("hub-char", [(0.026, 1.67), (0.042, 1.69), (0.045, 1.75), (0.030, 1.785), (0.0, 1.79)], (0, 0, out - 0.13), 10)
    for size, off in ((1.0, 0.0), (0.62, 0.020), (0.5, -0.022)):
        heap.lathe("hub-flame", [(0.0, 1.755), (0.026 * size, 1.775), (0.034 * size, 1.80), (0.024 * size, 1.80 + 0.07 * size), (0.0, 1.80 + 0.145 * size)], (off, 0, out - 0.13 - abs(off) * 0.4), 9)
    return heap.done()


@lru_cache(maxsize=MOST)
def bay(k):
    rng, heap = np.random.default_rng((SEED, k)), _Heap()
    # the door, its sheet still, facing the middle (-z)
    turn = np.diag([-1.0, 1.0, -1.0])
    for finish, corners, normals in bodies.surfaces(bodies.door("sheet"), bodies.hang("sheet"), turn, (0.0, 0.0, DOOR_AT)):
        heap.rows.setdefault(finish, []).append((corners.reshape(-1, 3), normals.reshape(-1, 3)))
    # the sign: a split board on two spikes, a little crooked
    tilt = np.radians(rng.uniform(-3.5, 3.5))
    c, s = np.cos(tilt), np.sin(tilt)
    lean = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    middle, half = np.array([0.0, 2.43, DOOR_AT - 0.06]), np.array([rng.uniform(0.36, 0.48), 0.085, 0.014])
    heap.box("hub-wood", -half, half, lean, middle)
    for side in (-1, 1):
        heap.lathe("hub-iron", [(0.0, -0.011), (0.011, -0.008), (0.011, 0.008), (0.0, 0.011)], middle + lean @ (side * half[0] * 0.86, half[1] * 0.4, -half[2]), 8)
    mark = _Heap()
    _runes(mark, rng, 0.0, 0.0, -half[2] - 0.0015, 0.105, int(half[0] * 2 / 0.075) - 1)
    for finish, (corners, normals) in mark.done().items():
        heap.rows.setdefault(finish, []).append((corners @ lean.T + middle, normals @ lean.T))
    # the torch, to one side
    a = np.pi / MOST                                                            # half way to the next bay when the ring is full
    wall = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    for finish, (corners, normals) in torch(RADIUS).items():
        heap.rows.setdefault(finish, []).append((corners @ wall.T, normals @ wall.T))
    return heap.done()


def ring(n):
    """The angle each of n bays stands at, about the upright, from +z: spread over the four quarters, clear of the hallways between them."""
    if not 0 <= n <= MOST:
        raise ValueError(f"The ring has room for {MOST} doors, not {n}")
    # a place is one of MOST, three to a quarter: what lies between the last of them and the next hallway is that hallway's
    at = np.floor(MOST * np.arange(n) / max(n, 1) + 1e-9) * 4 / MOST + 1e-9
    return (np.floor(at) + CLEAR + SPREAD * (at - np.floor(at))) * np.pi / 2


def turned(rows, angle):
    c, s = np.cos(angle), np.sin(angle)
    turn = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return {name: (corners @ turn.T, normals @ turn.T) for name, (corners, normals) in rows.items()}
