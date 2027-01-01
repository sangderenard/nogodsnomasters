"""The labyrinth's stones: a few pieces, each a body of its own that is set down wherever somebody can see (labyrinth.lay).

    node      a cell's floor and ceiling
    plug      the wall on a side of a cell that has no way out
    link k    the way from a cell to its neighbour, k treads up; the steep ones are narrow
    pinch     where a web ends: a crack that gets too tight for anybody
    slab      the stone that comes down in a gate
    torch, lantern, water, rock
    pour      water running down a wall
    bear      the stock black bear (creature/stock/animals) as it got to be down here, cut into the 14 bodies it walks with

A piece stands as in a cell whose floor's middle is at 0, on the cell's +z side. `meshes(kind, k)` gives finish -> (corners, normals),
`solids(kind)` what of it is solid, boxes of (low, high).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from hub_room import HALL, HEIGHT, RADIUS, SEED, _Heap, _stones, torch, turned
from labyrinth import CEILING, CELL, EDGE, HALF, LAP, SECTOR, SHAFT, STEEP, TOP, TREAD

H = HALL / 2                       # m: from a cell's middle to its walls
FAR = CELL - H                     # where the neighbour's cell begins
MOUTH = CELL * (HALF + 1) - H      # and how far from the nexus's middle the first cells do
TALL, LOW = CEILING, 2.10             # m: a cell's ceiling, and a way's over each of its treads
DOWN, UP = 0.60, 0.60              # how far a wall goes on below the floor and above the ceiling
TIGHT = 0.45                       # m: half a steep way's width
LOOKS = 6                          # how many pieces of a kind differ
FINISHES = {"lab-water": ((0.006, 0.012, 0.014), 0.06, 0.0, "elastomer"), "lab-fall": ((0.11, 0.15, 0.18), 0.07, 0.0, "elastomer"),
            "lab-flame": ((1.0, 0.46, 0.13), 0.90, 0.0, "elastomer"), "lab-rope": ((0.30, 0.22, 0.12), 0.90, 0.0, "elastomer"), "lab-sky": ((0.62, 0.78, 1.0), 0.60, 0.0, "elastomer"), "lab-chip": ((0.46, 0.43, 0.38), 0.85, 0.0, "concrete"), "lab-blood": ((0.16, 0.004, 0.003), 0.12, 0.0, "elastomer"),
            "lab-skin": ((0.62, 0.74, 0.84), 0.42, 0.0, "elastomer"), "lab-eye": ((1.0, 0.03, 0.02), 0.25, 0.0, "elastomer"), "lab-slab": ((0.040, 0.050, 0.070), 0.72, 0.0, "concrete")}


def width(k):
    return TIGHT if k >= 2 else H


def _panel(heap, rng, corner, along, up, wide, tall, stone=(0.24, 0.46), course=(0.16, 0.26), bulge=0.04, grid=4):
    """A wall of stones from `corner`, `wide` m along and `tall` m up. It faces along x up."""
    corner, along, up = (np.asarray(v, float) for v in (corner, along, up))
    face, rows, y = np.cross(along, up), [], 0.0
    while y < tall - 0.01:
        high = tall - y if tall - y < course[1] * 1.3 else rng.uniform(*course)
        cuts = np.cumsum(rng.uniform(*stone, int(wide / stone[0]) + 2)) - rng.uniform(0, stone[0])
        cuts = np.concatenate([[0], cuts[(cuts > 0.09) & (cuts < wide - 0.09)], [wide]])
        rows += [((a + b) / 2, (b - a) / 2 - 0.0026, y + high / 2, high / 2 - 0.010) for a, b in zip(cuts, cuts[1:])]
        y += high
    rows = np.array(rows)

    def on(k, u, v, out):
        return (corner + (rows[k, 0] + rows[k, 1] * u)[..., None] * along + (rows[k, 2] + rows[k, 3] * v)[..., None] * up + out[..., None] * face).reshape(-1, 3)

    _stones(heap, rng, len(rows), on, bulge, grid)
    back = corner - 0.004 * face - 0.02 * (along + up)                           # it goes on under what it meets
    wide, tall = wide + 0.04, tall + 0.04
    heap.add("hub-mortar", [back, back + wide * along, back + wide * along + tall * up, back + tall * up], [(0, 1, 2), (0, 2, 3)], smooth=False)


X, Y, Z = np.eye(3)
FLAT = {"stone": (0.20, 0.36), "course": (0.17, 0.28), "bulge": 0.012}
OVER = {"stone": (0.34, 0.60), "course": (0.30, 0.46), "bulge": 0.035}


def _floor(heap, rng, low, high, y):
    _panel(heap, rng, (low[0], y, high[1]), X, -Z, high[0] - low[0], high[1] - low[1], **FLAT)


def _ceiling(heap, rng, low, high, y):
    _panel(heap, rng, (low[0], y, low[1]), X, Z, high[0] - low[0], high[1] - low[1], **OVER)


def _link(heap, rng, k):
    """Its ceiling is LOW over its highest tread: whoever comes down has the head over the next treads while they still stand on this one."""
    w, deep, over = width(k), (FAR - H) / max(k, 1), k * TREAD + LOW
    for s in range(max(k, 1)):
        y, a, b = TREAD * (s + 1 if k else 0), H + s * deep, H + (s + 1) * deep
        _floor(heap, rng, (-w, a), (w, b), y)
        if k:
            _panel(heap, rng, (w, y - TREAD, a), -X, Y, 2 * w, TREAD, course=(TREAD, TREAD + 0.01), bulge=0.010)
    _ceiling(heap, rng, (-w, H), (w, FAR), over)
    if over > TALL:                                                              # above the lower cell's ceiling, towards the stairs
        _panel(heap, rng, (-w, TALL - 0.02, H), X, Y, 2 * w, over - TALL + 0.04, course=(0.08, 0.16), bulge=0.010)
    low, top = -0.05, k * TREAD + TALL + 0.05
    _panel(heap, rng, (w, low, FAR), -Z, Y, FAR - H, top - low)
    _panel(heap, rng, (-w, low, H), Z, Y, FAR - H, top - low)
    for z, way, y in ((H, -1, 0.0), (FAR, 1, k * TREAD)):                       # over the way at both ends, and beside a narrow one
        if y + TALL > over:
            _panel(heap, rng, (-way * H, over, z), way * X, Y, 2 * H, y + TALL + 0.05 - over, course=(0.08, 0.16), bulge=0.015)
        if w < H:
            for x in (-H, w):
                _panel(heap, rng, (x if way > 0 else x + H - w, y - 0.05, z), way * X, Y, H - w, TALL + 0.1, bulge=0.02)


def _pinch(heap, rng):
    a, b, c, d = 0.60, 0.07, LOW, 0.55
    length = float(np.hypot(FAR - H, a - b))
    along = np.array([b - a, 0, FAR - H]) / length
    _panel(heap, rng, (-a, -0.05, H), (-along[0], 0, along[2]), Y, length, LOW + 0.1, bulge=0.06)
    _panel(heap, rng, (b, -0.05, FAR), (-along[0], 0, -along[2]), Y, length, LOW + 0.1, bulge=0.06)
    _floor(heap, rng, (-a, H), (a, FAR), 0.0)
    slope = np.array([0, d - c, FAR - H])
    _panel(heap, rng, (-a, c, H), X, slope / np.linalg.norm(slope), 2 * a, float(np.linalg.norm(slope)), **OVER)
    for x in (-H, a):
        _panel(heap, rng, (x + H - a, -0.05, H), -X, Y, H - a, TALL + 0.1, bulge=0.01)
    _panel(heap, rng, (H, LOW, H), -X, Y, 2 * H, TALL + 0.05 - LOW, course=(0.1, 0.2), bulge=0.015)


def _slab(heap, rng):
    """One dressed stone with a ring cut in it, its foot worn by the floor it has come down on."""
    half, z = 0.15, (H + FAR) / 2
    heap.box("lab-slab", (-H, 0.0, z - half), (H, LOW + 0.1, z + half))
    for side in (-1, 1):
        for r, depth in ((0.50, 0.030), (0.34, 0.045), (0.10, 0.06)):
            a = np.linspace(0, 2 * np.pi, 33)[:-1]
            k = np.arange(32)
            ring = lambda q, out: np.stack([q * np.cos(a) * side, 1.15 + q * np.sin(a), 0 * a + z + side * (half + out)], -1)        # noqa: E731
            points = np.concatenate([ring(r, 0.0), ring(r - 0.02, depth), ring(r - 0.09, depth), ring(max(r - 0.11, 0.0), 0.0)])
            faces = np.concatenate([np.concatenate([np.stack([m * 32 + k, m * 32 + (k + 1) % 32, (m + 1) * 32 + (k + 1) % 32], 1),
                                                    np.stack([m * 32 + k, (m + 1) * 32 + (k + 1) % 32, (m + 1) * 32 + k], 1)]) for m in range(3)])
            heap.add("lab-slab", points, faces)


def _rock(heap, rng):
    """A block out of the ceiling, about its middle."""
    n = 9
    u, v = np.meshgrid(np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, 2 * n), indexing="ij")
    p = np.stack([np.sin(u) * np.cos(v), np.cos(u), np.sin(u) * np.sin(v)], -1)
    size = rng.uniform(0.26, 0.40, 3)
    lump = 1 + 0.10 * np.sin(p @ rng.normal(0, 3, 3) + rng.uniform(0, 6)) + 0.07 * np.sin(p @ rng.normal(0, 6, 3))
    p = np.sign(p) * np.abs(p) ** 0.72 * size * lump[..., None]
    a = np.arange(n * 2 * n).reshape(n, 2 * n)
    f = np.concatenate([np.stack([a[:-1, :-1], a[1:, 1:], a[1:, :-1]], -1).reshape(-1, 3), np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:]], -1).reshape(-1, 3)])
    heap.add(f"hub-cobble-{rng.integers(3)}", p.reshape(-1, 3), f)


def _lantern(heap, rng):
    """What a visitor carries, hung from the hand before them and to the right; 0 is the eye, and they look along +x."""
    at = np.array([0.56, -0.44, 0.19])
    heap.lathe("hub-iron", [(0.0, -0.075), (0.050, -0.070), (0.046, -0.055), (0.0, -0.055)], at, 12)
    heap.lathe("hub-iron", [(0.050, 0.060), (0.030, 0.090), (0.008, 0.100), (0.0, 0.100)], at, 12)
    for a in np.arange(4) * np.pi / 2 + 0.4:
        x, z = at[0] + 0.044 * np.cos(a), at[2] + 0.044 * np.sin(a)
        heap.box("hub-iron", (x - 0.003, at[1] - 0.06, z - 0.003), (x + 0.003, at[1] + 0.065, z + 0.003))
    heap.lathe("lab-flame", [(0.0, -0.052), (0.020, -0.038), (0.026, -0.016), (0.015, 0.018), (0.0, 0.050)], at, 10)


def _water(heap, rng):
    half = SECTOR * CELL / 2 + H
    a = np.linspace(-half, half, 25)
    x, z = np.meshgrid(a, a, indexing="ij")
    y = 0.006 * (np.sin(1.9 * x + 0.7 * z) + np.sin(-1.1 * x + 2.3 * z) + np.sin(2.9 * x - 1.7 * z))
    k = np.arange(25 * 25).reshape(25, 25)
    f = np.concatenate([np.stack([k[:-1, :-1], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 3), np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:]], -1).reshape(-1, 3)])
    p = np.stack([x, y, z], -1).reshape(-1, 3)
    heap.add("lab-water", p, f)
    heap.add("lab-water", p - (0, 0.01, 0), f[:, ::-1])


def _pour(heap, rng):
    """Water down a wall: threads that swell and thin again every LAP, so that going down by one it looks as before."""
    y = np.arange(0.0, TOP + 2 * LAP + 1e-6, LAP / 12)
    for _ in range(7):
        x, r, lag, a = rng.uniform(-0.50, 0.50), rng.uniform(0.004, 0.013), rng.uniform(0, 2 * np.pi), np.arange(6) * np.pi / 3
        beat = 2 * np.pi * y / LAP + lag
        wide, mid = r * (1.0 + 0.55 * np.sin(beat) + 0.25 * np.sin(2 * beat)), x + 0.012 * np.sin(beat + 1.0)
        p = np.stack([mid[:, None] + 1.7 * wide[:, None] * np.cos(a), np.repeat(y[:, None], 6, 1), H - 0.055 + wide[:, None] * np.sin(a)], -1).reshape(-1, 3)
        k = np.arange((len(y) - 1) * 6).reshape(-1, 6)
        n = np.roll(k, -1, 1)
        heap.add("lab-fall", p, np.concatenate([np.stack([k, k + 6, n], -1).reshape(-1, 3), np.stack([n, k + 6, n + 6], -1).reshape(-1, 3)]))


# the bones of each of the bear's bodies, the one it hangs from first
BEAR = (("Pelvis", "Loin", "Ribs", "Tail", "Tail tip", "Shoulder blade.L", "Shoulder blade.R"), ("Neck", "Head", "Snout", "Ear.L", "Ear.R"),
        *((f"{bone}.{side}",) for bone in ("Upper arm", "Forearm", "Hand", "Thigh", "Shin", "Foot") for side in "LR"))


@lru_cache(maxsize=1)
def _stock_bear():
    from pathlib import Path

    from creature import gltf_io

    return gltf_io.read(Path(gltf_io.__file__).parent / "stock/animals/black-bear.glb")


def bear_joints():
    at = {name: place for name, _, place in _stock_bear().bones}
    return np.array([at[bones[0]] for bones in BEAR], float)


@lru_cache(maxsize=None)
def _bear(k):
    """One body of it, about its joint. Where two meet both have the skin, so a bent joint does not gape."""
    rig, heap = _stock_bear(), _Heap()
    names, skin = [name for name, _, _ in rig.bones], rig.meshes[0].primitives[0]
    mine = np.isin(skin.joints, [names.index(b) for b in BEAR[k]])
    held = (skin.weights * mine).sum(1) > 0.18
    faces = skin.faces[held[skin.faces].any(1)]
    used, faces = np.unique(faces, return_inverse=True)
    faces = faces.reshape(-1, 3)
    points = skin.positions[used] - bear_joints()[k]
    heap.rows["lab-skin"] = [(points[faces].reshape(-1, 3), skin.normals[used][faces].reshape(-1, 3))]
    if k == 1:                                                                   # it has never seen daylight: pale, without its fur, and its eyes are red
        head = next(np.asarray(place, float) for name, _, place in rig.bones if name == "Head")
        for side in (-1, 1):
            ray = skin.positions - (head + (side * 0.052, 0.035, 0.0))
            front = skin.positions[(np.hypot(ray[:, 0], ray[:, 1]) < 0.02) & (ray[:, 2] > 0)]
            eye = front[np.argmax(front[:, 2])] if len(front) else head + (side * 0.052, 0.035, 0.09)
            heap.lathe("lab-eye", [(0.0, -0.011), (0.008, -0.008), (0.011, 0.0), (0.008, 0.008), (0.0, 0.011)], eye - bear_joints()[k], 8)
    return heap.done()


def _node(heap, rng):
    _floor(heap, rng, (-H, -H), (H, H), 0.0)
    _ceiling(heap, rng, (-H, -H), (H, H), TALL)


def _shaft(heap, rng):
    """An end of a way with no ceiling: its walls go on up, to a grate with light over it that looks like day."""
    _floor(heap, rng, (-H, -H), (H, H), 0.0)
    for quarter in range(4):
        one = _Heap()
        _panel(one, rng, (H, TALL - 0.03, H), -X, Y, 2 * H, SHAFT - TALL + 0.03)
        for name, parts in turned(one.done(), quarter * np.pi / 2).items():
            heap.rows.setdefault(name, []).append(parts)
    p = np.array([(x, SHAFT, z) for x in (-H, H) for z in (-H, H)])
    heap.add("lab-sky", p, [(0, 2, 1), (1, 2, 3)], smooth=False)
    heap.add("lab-sky", p, [(0, 1, 2), (1, 3, 2)], smooth=False)
    for k in np.linspace(-H + 0.12, H - 0.12, 6):
        heap.box("hub-iron", (k - 0.014, SHAFT - 0.09, -H), (k + 0.014, SHAFT - 0.06, H))
        heap.box("hub-iron", (-H, SHAFT - 0.12, k - 0.014), (H, SHAFT - 0.09, k + 0.014))


def _ladder(heap, rng):
    """A shaft with an iron ladder up its +z wall, a rung every 0.28 m (ISO 14122-4 allows 0.225 to 0.300)."""
    _shaft(heap, rng)
    z = H - 0.17
    for x in (-0.22, 0.22):
        heap.box("hub-iron", (x - 0.022, 0.0, z - 0.011), (x + 0.022, SHAFT - 0.3, z + 0.011))
        for y in np.arange(0.6, SHAFT - 0.3, 1.4):
            heap.box("hub-iron", (x - 0.012, y, z), (x + 0.012, y + 0.02, H))
    for y in np.arange(0.28, SHAFT - 0.35, 0.28):
        heap.box("hub-iron", (-0.22, y - 0.011, z - 0.011), (0.22, y + 0.011, z + 0.011))


def _rope(heap, rng):
    """A shaft with a rope down its middle, three strands laid round one another and a knot every 0.56 m."""
    _shaft(heap, rng)
    y = np.arange(0.35, SHAFT - 0.05, 0.03)
    for strand in np.arange(3) * 2 * np.pi / 3:
        turn, a = strand + y * 2 * np.pi / 0.16, np.arange(6) * np.pi / 3
        swell = 1.0 + 1.1 * np.exp(-(((y - 0.35) % 0.56 - 0.28) / 0.035) ** 2)
        x, z, r = 0.011 * swell * np.cos(turn), 0.011 * swell * np.sin(turn), 0.0115 * swell
        p = np.stack([x[:, None] + r[:, None] * np.cos(a), np.repeat(y[:, None], 6, 1), z[:, None] + r[:, None] * np.sin(a)], -1).reshape(-1, 3)
        k = np.arange((len(y) - 1) * 6).reshape(-1, 6)
        n = np.roll(k, -1, 1)
        heap.add("lab-rope", p, np.concatenate([np.stack([k, k + 6, n], -1).reshape(-1, 3), np.stack([n, k + 6, n + 6], -1).reshape(-1, 3)]))


@lru_cache(maxsize=1)
def hallways():
    """The four hallways between the nexus's round wall and the labyrinth's first cells, as they stand about the nexus's middle."""
    heap = _Heap()
    for quarter in range(4):
        one, rng = _Heap(), np.random.default_rng((SEED, 8, quarter))
        near, end = float(np.sqrt(RADIUS ** 2 - H * H)) - 0.03, MOUTH
        _floor(one, rng, (-H, near), (H, end), 0.0)
        _ceiling(one, rng, (-H, near), (H, end), LOW)
        _panel(one, rng, (H, -0.05, end), -Z, Y, end - near, LOW + 0.1)
        _panel(one, rng, (-H, -0.05, near), Z, Y, end - near, LOW + 0.1)
        _panel(one, rng, (H, LOW, near), -X, Y, 2 * H, HEIGHT - LOW, course=(0.2, 0.3), bulge=0.03)
        _panel(one, rng, (-H, LOW, end), X, Y, 2 * H, TALL + 0.05 - LOW, course=(0.08, 0.16), bulge=0.015)
        for name, (corners, normals) in turned(one.done(), quarter * np.pi / 2).items():
            heap.rows.setdefault(name, []).append((corners, normals))
    return heap.done()


@lru_cache(maxsize=1)
def rock_about():
    """The inside of a box round everything: the rock one would see through a joint, and where no stone has been set down."""
    heap, half, high = _Heap(), (EDGE + 1) * CELL - 0.2, 11.8
    p = np.array([(x, y, z) for x in (-half, half) for y in (-high, high) for z in (-half, half)])
    f = [(0, 3, 1), (0, 2, 3), (4, 7, 6), (4, 5, 7), (0, 5, 4), (0, 1, 5), (2, 7, 3), (2, 6, 7), (0, 6, 2), (0, 4, 6), (1, 7, 5), (1, 3, 7)]
    heap.add("hub-mortar", p, f, smooth=False)
    return heap.done()


MAKES = {"node": _node, "plug": lambda heap, rng: _panel(heap, rng, (H, -0.05, H), -X, Y, 2 * H, TALL + 0.1), "pinch": _pinch, "slab": _slab, "rock": _rock,
         "ladder": _ladder, "rope": _rope, "lantern": _lantern, "water": _water, "pour": _pour, **{f"link {k}": (lambda heap, rng, k=k: _link(heap, rng, k)) for k in range(STEEP + 1)}}


@lru_cache(maxsize=None)
def _made(kind, look):
    if kind == "torch":
        return torch(H)
    heap = _Heap()
    MAKES[kind](heap, np.random.default_rng((SEED, 7, *kind.encode(), look)))
    return heap.done()


def meshes(kind, k):
    if kind == "bear":
        return _bear(k)
    return _made(kind, k % LOOKS)


@lru_cache(maxsize=None)
def spot(blood, look):
    """Blood on the stones, with what splashed from it, or the crushed stone a bullet leaves on one. It lies on y = 0, facing up: what
    stops a bullet is the flat behind the stones, so a mark stands out of it as far as they do."""
    heap, rng = _Heap(), np.random.default_rng((SEED, 9, int(blood), look))
    drops = [(0.0, 0.0, 0.055)] + [(r * np.cos(a), r * np.sin(a), s) for r, a, s in zip(rng.uniform(0.06, 0.14, 7), rng.uniform(0, 2 * np.pi, 7), rng.uniform(0.006, 0.020, 7))] if blood else [(0.0, 0.0, 0.022)]
    for x, z, r in drops:
        n = 18 if r > 0.03 else 9
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        out = r * (1 + 0.22 * np.convolve(np.tile(rng.normal(0, 1, n), 3), (0.25, 0.5, 0.25), "same")[n:2 * n])
        high = 0.022 if blood else 0.056                                         # over the curve of a cobble
        rings = [(1.0, -0.006), (0.94, high - 0.004), (0.70, high)] if blood else [(1.9, -0.006), (1.5, high - 0.012), (1.0, high), (0.45, high - 0.010)]
        p = np.array([(x + k * o * np.cos(t), y, z + k * o * np.sin(t)) for k, y in rings for o, t in zip(out, a)] + [(x, rings[-1][1], z)])
        k = np.arange(n)
        nxt = (k + 1) % n
        f = [t for i in range(len(rings) - 1) for t in np.concatenate([np.stack([i * n + k, (i + 1) * n + k, i * n + nxt], 1), np.stack([i * n + nxt, (i + 1) * n + k, (i + 1) * n + nxt], 1)])]
        last = (len(rings) - 1) * n
        heap.add("lab-blood" if blood else "lab-chip", p, [*f, *np.stack([last + k, np.full(n, len(p) - 1), last + nxt], 1)])
    return heap.done()


def solids(kind):
    far, low, top = H + 0.35, -DOWN, TALL + UP
    if kind == "node":
        return [((-H, low, -H), (H, 0.0, H)), ((-H, TALL, -H), (H, top, H))]
    if kind in ("ladder", "rope"):
        return [((-H, low, -H), (H, 0.0, H)), ((-H, SHAFT, -H), (H, SHAFT + 0.3, H)),
                *(((-far, TALL, a), (far, SHAFT, b)) for a, b in ((-far, -H), (H, far))), *(((a, TALL, -H), (b, SHAFT, H)) for a, b in ((-far, -H), (H, far)))]
    if kind == "plug":
        return [((-H, low, H), (H, top, far))]
    if kind == "pinch":
        out = [((-H, low, H), (H, 0.0, FAR))]
        for s in range(4):
            a, b = H + s * (FAR - H) / 4, H + (s + 1) * (FAR - H) / 4
            w = 0.60 - 0.53 * (s + 1) / 4
            out += [((-far, low, a), (-w, top, b)), ((w, low, a), (far, top, b)), ((-w, LOW - 1.55 * (s + 1) / 4, a), (w, top, b))]
        return out
    if kind == "slab":
        return [((-H, 0.0, (H + FAR) / 2 - 0.15), (H, LOW + 0.1, (H + FAR) / 2 + 0.15))]
    if kind == "rock":
        return [((-0.28, -0.28, -0.28), (0.28, 0.28, 0.28))]
    if kind.startswith("link"):
        k = int(kind.split()[1])
        w, deep, top = width(k), (FAR - H) / max(k, 1), k * TREAD + top
        out = [((-far, low, H), (-w, top, FAR)), ((w, low, H), (far, top, FAR))]
        for s in range(max(k, 1)):
            y, a, b = TREAD * (s + 1 if k else 0), H + s * deep, H + (s + 1) * deep
            out.append(((-w, low, a), (w, y, b)))
        return out + [((-w, k * TREAD + LOW, H), (w, top, FAR))]
    return []
