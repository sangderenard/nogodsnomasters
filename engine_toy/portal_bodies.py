"""The two ways a portal carries somebody, as skinned bodies: the tube and the door.

They are the Living Data Map's two kinds. A LOCAL portal is a tube you ride through the space you are in; a NONLOCAL one is a
door, a sheet in a doorway that is crossed at once (turing: abstract_ui_doorways, abstract_ui_div_map). Here each has a skeleton
that does not depend on how it looks, and three skins to choose between:

    tube    gulp      a ribbed gullet with fat lips            door    sheet     a frame with the bare sheet in it
            hose      film on a wound wire, steel cuffs                leaf      a hinged leaf in front of the sheet
            bugle     brass collars that slide in each other           drape     two pleated curtains in front of it

The tube has a bone for each ring the map gives its curve (25), and a ring may swell, slide and tilt by itself. So the same
skin goes on any curve, and a swallowed traveller is a swelling that runs along it. The door's sheet hangs on a net of bones,
and `press` finds where it goes when a body leans on it: the membrane's rest shape over that body.

    curve(a, facing_a, b, facing_b)     the map's own cubic between two mouths
    tube(skin), door(skin)              the body: a creature.gltf_io.Character
    ride(...), press(...), ...          its bones for one moment: (turns, places); a turn may carry a size
    surfaces(character, pose)           its triangles in that moment, a material at a time
    clip(character, name, poses, times) a run of such moments, for gltf_io.write (portal_scenes.write saves every skin)
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from creature import gltf_io
from creature.skeleton import quaternion

RINGS = 25                      # the map draws a tube in 24 lengths
PITCH = 0.25                    # m between rings as modelled
LENGTH = PITCH * (RINGS - 1)
BORE = 0.32                     # m: the radius as modelled; a ring's size is its radius over this
FLARE = 0.22                    # the share of the tube over which a mouth narrows to the throat (portalTubeRadius)
SPEED = 3.2                     # m/s: the map's traversalSpeed
SHEET = (0.92, 2.06)            # m: the doorway's sheet
NET = (13, 27)                  # its bones, across and up
IN, OUT = "#42a5ff", "#ff8a3d"  # the map's portal-in and portal-out
BANDS = 9                       # the tube's colour goes from one to the other in this many steps
TUBES, DOORS = ("gulp", "hose", "bugle"), ("sheet", "leaf", "drape")


def _linear(colour):
    c = np.array([int(colour[k:k + 2], 16) for k in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


#: name -> (colour, roughness, metal): everything the skins are drawn with
FINISHES = {
    **{f"portal-band-{k}": (tuple(np.round(_linear(IN) * (1 - k / (BANDS - 1)) + _linear(OUT) * k / (BANDS - 1), 4)), 0.45, 0.0) for k in range(BANDS)},
    "portal-in": (tuple(_linear(IN).round(4)), 0.30, 0.0), "portal-out": (tuple(_linear(OUT).round(4)), 0.30, 0.0),
    "portal-gullet": ((0.30, 0.035, 0.05), 0.35, 0.0),
    "portal-wire": ((0.05, 0.05, 0.055), 0.40, 0.6), "portal-steel": ((0.55, 0.56, 0.58), 0.35, 0.9),
    "portal-brass": ((0.70, 0.45, 0.13), 0.28, 0.9), "portal-timber": ((0.36, 0.20, 0.09), 0.60, 0.0),
    "portal-paint": ((0.045, 0.12, 0.11), 0.35, 0.0), "portal-velvet": ((0.30, 0.02, 0.05), 0.90, 0.0),
    "portal-lamp": ((1.0, 0.86, 0.55), 0.50, 0.0),
}


# ------------------------------------------------------------------------------------------------ building skinned surfaces
class _Skin:
    """Triangles gathered by finish, each corner with its bones."""

    def __init__(self, bones):
        self.bones, self.sets = bones, {}

    def add(self, finish, points, normals, faces, joints, weights):
        kept = self.sets.setdefault(finish, [[], [], [], [], [], 0])
        kept[0].append(np.asarray(points, float)), kept[1].append(np.asarray(normals, float)), kept[2].append(np.asarray(faces, int) + kept[5])
        kept[3].append(np.asarray(joints, int)), kept[4].append(np.asarray(weights, float))
        kept[5] += len(points)

    def rigid(self, finish, points, normals, faces, bone):
        joints, weights = np.zeros((len(points), 4), int), np.zeros((len(points), 4))
        joints[:, 0], weights[:, 0] = bone, 1.0
        self.add(finish, points, normals, faces, joints, weights)

    def character(self, name):
        primitives, materials = [], []
        for k, (finish, (points, normals, faces, joints, weights, _)) in enumerate(self.sets.items()):
            colour, roughness, metal = FINISHES[finish]
            materials.append({"name": finish, "pbrMetallicRoughness": {"baseColorFactor": [*map(float, colour), 1.0], "metallicFactor": metal,
                                                                      "roughnessFactor": roughness}})
            primitives.append(gltf_io.Primitive(np.concatenate(points), np.concatenate(normals), np.concatenate(faces), np.concatenate(joints),
                                                np.concatenate(weights), k))
        return gltf_io.Character(self.bones, [gltf_io.Mesh(name, primitives)], materials, extras={"portal": name})


def _between(values, step, count):
    """The two bones a coordinate lies between, and its share of each."""
    at = np.clip(np.asarray(values, float) / step, 0, count - 1)
    low = np.minimum(at.astype(int), count - 2)
    return low, low + 1, at - low


def _turned(skin, finish, profile, sides=36, *, bone=None, sharp=0.75):
    """A profile of (along, radius) turned about the tube's axis; its outside is on the left of the way it runs. Each length
    follows the rings it lies between, or one ring when `bone` is given."""
    p = np.asarray(profile, float)
    way = np.diff(p, axis=0)
    out = np.stack([-way[:, 1], way[:, 0]], axis=1)
    out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
    closed = np.allclose(p[0], p[-1])
    turn = np.linspace(0, 2 * np.pi, sides + 1)
    cs = np.stack([np.cos(turn), np.sin(turn)], axis=1)
    for k in range(len(way)):
        ends = []
        for end, other in ((k, k - 1), (k + 1, k + 1)):
            n = out[k]
            beside = out[other % len(out)] if closed or 0 <= other < len(out) else n
            n = n + beside if n @ beside > sharp else n
            ends.append((p[end], n / np.linalg.norm(n)))
        points = np.concatenate([np.column_stack([cs * at[1], np.full(sides + 1, at[0])]) for at, _ in ends])
        normals = np.concatenate([np.column_stack([cs * n[1], np.full(sides + 1, n[0])]) for _, n in ends])
        a = np.arange(sides)
        b, c, d = a + 1, a + sides + 2, a + sides + 1
        faces = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        if bone is not None:
            skin.rigid(finish(points[:, 2].mean()) if callable(finish) else finish, points, normals, faces, bone)
            continue
        low, high, share = _between(points[:, 2], PITCH, RINGS)
        joints, weights = np.zeros((len(points), 4), int), np.zeros((len(points), 4))
        joints[:, 0], joints[:, 1], weights[:, 0], weights[:, 1] = low + 1, high + 1, 1 - share, share
        skin.add(finish(points[:, 2].mean()) if callable(finish) else finish, points, normals, faces, joints, weights)


def _box(skin, finish, low, high, bone, bevel=0.006):
    """A box with its edges taken off."""
    low, high = np.asarray(low, float), np.asarray(high, float)
    c, h = (low + high) / 2, (high - low) / 2
    b = min(bevel, h.min() * 0.5)
    points, normals, faces = [], [], []

    def flat(corners):
        n = np.cross(corners[1] - corners[0], corners[2] - corners[0])
        n /= np.linalg.norm(n)
        if n @ np.mean(corners, axis=0) < 0:
            corners, n = corners[::-1], -n
        k = len(points)
        points.extend(corners), normals.extend([n] * len(corners))
        faces.extend([(k, k + j, k + j + 1) for j in range(1, len(corners) - 1)])

    signs = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    at = lambda s, axis: s * (h - b) + np.eye(3)[axis] * s[axis] * b          # noqa: E731  a corner of the face on `axis`
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for side in (-1, 1):
            ring = []
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                s = np.zeros(3)
                s[axis], s[u], s[v] = side, su, sv
                ring.append(at(s, axis))
            flat(np.array(ring))
            for other in (1, -1):                                              # the edge it shares with the face on u
                s0, s1 = np.zeros(3), np.zeros(3)
                s0[axis] = s1[axis] = side
                s0[u] = s1[u] = other
                s0[v], s1[v] = -1, 1
                flat(np.array([at(s0, axis), at(s1, axis), at(s1, u), at(s0, u)]))
    for s in signs:
        flat(np.array([at(s, 0), at(s, 1), at(s, 2)]))
    skin.rigid(finish, np.array(points) + c, normals, faces, bone)


def _swept(skin, finish, path, radius, bones, sides=10):
    """A round bar along `path`; `bones(point)` gives a corner's (joints, weights)."""
    path = np.asarray(path, float)
    way = np.gradient(path, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    u = np.cross(way[0], (0, 1, 0) if abs(way[0][1]) < 0.9 else (1, 0, 0))
    rings, normals = [], []
    for at, w in zip(path, way):
        u = u - w * (u @ w)
        u /= np.linalg.norm(u)
        v = np.cross(w, u)
        turn = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        n = np.outer(np.cos(turn), u) + np.outer(np.sin(turn), v)
        rings.append(at + radius * n), normals.append(n)
    k = np.arange((len(path) - 1) * sides)
    nxt = k - k % sides + (k + 1) % sides
    faces = np.concatenate([np.stack([k, nxt, nxt + sides], 1), np.stack([k, nxt + sides, k + sides], 1)])
    joints, weights = bones(np.repeat(path, sides, axis=0))
    skin.add(finish, np.concatenate(rings), np.concatenate(normals), faces, joints, weights)


# ------------------------------------------------------------------------------------------------ the tube
def _tube_bones():
    return [("Portal", -1, np.zeros(3))] + [(f"Ring {k:02d}", 0, np.array([0.0, 0.0, k * PITCH])) for k in range(RINGS)]


def _band(along):
    return f"portal-band-{int(np.clip(along / LENGTH * BANDS, 0, BANDS - 1))}"


@lru_cache(maxsize=None)
def tube(skin):
    s = _Skin(_tube_bones())
    if skin == "gulp":
        ribs, fine = 30, 8
        along = np.linspace(0, LENGTH, ribs * fine + 1)
        plump = BORE + 0.022 + 0.055 * np.sqrt(np.abs(np.sin(np.pi * along / (LENGTH / ribs))))
        _turned(s, _band, np.column_stack([along, plump]), sharp=0.2)
        inner = np.linspace(LENGTH, 0, 97)
        _turned(s, "portal-gullet", np.column_stack([inner, BORE - 0.012 + 0.012 * np.cos(2 * np.pi * inner / 0.25)]))
        for end, finish in ((0.0, "portal-in"), (LENGTH, "portal-out")):       # lips: a fat roll over each edge
            turn = np.linspace(0, -2 * np.pi, 29) + np.pi
            _turned(s, finish, np.column_stack([end + 0.075 * np.cos(turn), BORE + 0.045 - 0.085 * np.sin(-turn)])[::1], sides=48)
    elif skin == "hose":
        coils, fine = 26, 8
        along = np.linspace(0.10, LENGTH - 0.10, coils * fine + 1)
        sag = BORE - 0.040 * np.sin(np.pi * (along - along[0]) / ((along[-1] - along[0]) / coils)) ** 2
        _turned(s, _band, np.column_stack([along, sag]), sharp=0.2)
        _turned(s, "portal-gullet", np.column_stack([along, sag - 0.004])[::-1], sharp=0.2)
        turn = np.linspace(0, 2 * np.pi * coils, coils * 28 + 1)
        wire = np.column_stack([(BORE + 0.004) * np.cos(turn), (BORE + 0.004) * np.sin(turn), along[0] + (along[-1] - along[0]) * turn / turn[-1]])
        _swept(s, "portal-wire", wire, 0.013, _follow)
        for a, b, finish in ((0.0, 0.16, "portal-in"), (LENGTH, LENGTH - 0.16, "portal-out")):
            d = np.sign(b - a)
            cuff = [(a, BORE - 0.006), (a, BORE + 0.030), (a + d * 0.03, BORE + 0.030), (a + d * 0.035, BORE + 0.014), (a + d * 0.12, BORE + 0.014),
                    (a + d * 0.125, BORE + 0.024), (b, BORE + 0.024), (b, BORE - 0.006), (a, BORE - 0.006)]
            _turned(s, "portal-steel", cuff if d > 0 else cuff[::-1], sides=48)
            _turned(s, finish, [(a + d * z, BORE + 0.0155) for z in ((0.045, 0.11) if d > 0 else (0.11, 0.045))], sides=48)
    elif skin == "bugle":
        collars = (RINGS - 1) // 2
        for k in range(collars):
            z, over = 2 * k * PITCH, 0.16 if k < collars - 1 else -0.06
            flare = np.linspace(0, 1, 9)
            outer = [(z - 0.02 + (2 * PITCH + over) * f, BORE - 0.035 + 0.080 * f ** 2.2) for f in flare]
            end = outer[-1]
            bead = [(end[0] + 0.012 * np.sin(a), end[1] + 0.012 - 0.012 * np.cos(a)) for a in np.linspace(0, 1.35 * np.pi, 9)][1:]
            inner = [(q[0], q[1] - 0.006) for q in outer[::-1]]
            _turned(s, "portal-brass", [*outer, *bead, *inner, outer[0]], bone=2 * k + 2)
            _turned(s, _band, [(z + 0.17, BORE - 0.0245 + 0.004), (z + 0.23, BORE - 0.0195 + 0.004)], bone=2 * k + 2)
        for end, finish, bone in ((0.0, "portal-in", 1), (LENGTH, "portal-out", RINGS)):
            d = 1 if end == 0 else -1
            bell = [(end + d * 0.20, BORE - 0.010), (end + d * 0.08, BORE + 0.010), (end + d * 0.01, BORE + 0.065), (end - d * 0.015, BORE + 0.120)]
            roll = [(end - d * (0.015 + 0.016 * np.sin(a)), BORE + 0.136 - 0.016 * np.cos(a)) for a in np.linspace(0, 1.4 * np.pi, 9)][1:]
            back = [(q[0] + d * 0.010, q[1] + 0.008) for q in bell[::-1]]
            loop = [*bell, *roll, *back, bell[0]]
            _turned(s, finish, loop[::-1] if d < 0 else loop, bone=bone, sides=48)
            _turned(s, finish, loop if d < 0 else loop[::-1], bone=bone, sides=48)
    else:
        raise ValueError(f"No tube is skinned {skin!r}")
    return s.character(f"tube-{skin}")


def _follow(points):
    low, high, share = _between(points[:, 2], PITCH, RINGS)
    joints, weights = np.zeros((len(points), 4), int), np.zeros((len(points), 4))
    joints[:, 0], joints[:, 1], weights[:, 0], weights[:, 1] = low + 1, high + 1, 1 - share, share
    return joints, weights


def curve(a, facing_a, b, facing_b, handle=1.0):
    """The map's cubic between two mouths (rebuildPortalGraph): each `facing` looks out of its mouth, and the tube goes the other way."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    fa, fb = (np.asarray(v, float) / np.linalg.norm(v) for v in (facing_a, facing_b))
    lift = np.clip(np.linalg.norm(b - a) * 0.28, 0.75, 3.2) * handle
    return np.array([a, a - fa * lift, b - fb * lift, b])


def _point(points, t):
    t = np.asarray(t, float)[..., None]
    return points[0] * (1 - t) ** 3 + 3 * points[1] * t * (1 - t) ** 2 + 3 * points[2] * t * t * (1 - t) + points[3] * t ** 3


def _way(points, t):
    t = np.asarray(t, float)[..., None]
    w = 3 * ((points[1] - points[0]) * (1 - t) ** 2 + 2 * (points[2] - points[1]) * t * (1 - t) + (points[3] - points[2]) * t * t)
    return w / np.linalg.norm(w, axis=-1, keepdims=True)


class Path:
    """A curve walked by its length, with the frame the map carries along it: turned only as much as the curve turns."""

    def __init__(self, points, up=(0.0, 1.0, 0.0), steps=480):
        t = np.linspace(0, 1, steps + 1)
        self.at, self.way = _point(points, t), _way(points, t)
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.at, axis=0), axis=1))])
        self.length = self.s[-1]
        up = np.asarray(up, float)
        if abs(self.way[0] @ up) > 0.97:
            up = np.array([1.0, 0.0, 0.0])
        v = up - self.way[0] * (up @ self.way[0])
        v /= np.linalg.norm(v)
        kept = [v]
        for w0, w1 in zip(self.way, self.way[1:]):
            axis, c = np.cross(w0, w1), w0 @ w1
            v = v * c + np.cross(axis, v) + axis * (axis @ v) / (1 + c)
            v = v - w1 * (v @ w1)
            v /= np.linalg.norm(v)
            kept.append(v)
        self.up = np.array(kept)

    def frame(self, s):
        """Rows (side, up, way) at length s, and the place. Past an end it goes on straight."""
        s = float(s)
        inside = np.clip(s, 0, self.length)
        way, up, at = (np.array([np.interp(inside, self.s, column) for column in rows.T]) for rows in (self.way, self.up, self.at))
        way /= np.linalg.norm(way)
        up -= way * (up @ way)
        up /= np.linalg.norm(up)
        return np.array([np.cross(up, way), up, way]), at + way * (s - inside)


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ride(skin, path, *, mouths=(0.50, 0.50), throat=0.24, gulps=(), out=1.0, pucker=(0.0, 0.0)):
    """The tube on a path. `gulps` is what it has swallowed: (metres along, half its length, how wide). `out` is how far it has
    grown from its first mouth, and `pucker` shuts a mouth."""
    turns, places = [np.eye(3)], [np.zeros(3)]
    length = path.length * out
    for k in range(RINGS):
        t = k / (RINGS - 1)
        r = throat + (mouths[0] * (1 - 0.72 * pucker[0]) - throat) * _smooth((FLARE - t) / FLARE) + (mouths[1] * (1 - 0.72 * pucker[1]) - throat) * _smooth((t - 1 + FLARE) / FLARE)
        for at, half, wide in gulps:
            r += max(wide - r, 0) * np.exp(-((t * length - at) / half) ** 4)
        rows, at = path.frame(t * length)
        along = 1.0 if skin == "bugle" else length / LENGTH                    # collars slide in each other, the others stretch
        turns.append(rows.T @ np.diag([r / BORE, r / BORE, along])), places.append(at)
    return np.array(turns), np.array(places)


# ------------------------------------------------------------------------------------------------ the door
def _net():
    x, y = np.linspace(-SHEET[0] / 2, SHEET[0] / 2, NET[0]), np.linspace(0.03, 0.03 + SHEET[1], NET[1])
    return np.stack(np.meshgrid(x, y, indexing="ij"), axis=-1)                 # (across, up, 2)


def _door_bones(skin):
    bones = [("Portal", -1, np.zeros(3)), ("Frame", 0, np.zeros(3))]
    bones += [(f"Sheet {i:02d}.{j:02d}", 0, np.array([*xy, 0.0])) for i, column in enumerate(_net()) for j, xy in enumerate(column)]
    if skin == "leaf":
        bones += [("Leaf", 0, np.array([-SHEET[0] / 2, 0.0, 0.055])), ("Handle", 0, np.array([SHEET[0] / 2 - 0.075, 1.02, 0.075]))]
    if skin == "drape":
        bones += [(f"Drape {side}{i}.{j}", 0, np.array([_drape_x(side, i / (DRAPE[0] - 1)), 0.06 + (DRAPE_TOP - 0.06) * j / (DRAPE[1] - 1), DRAPE_Z]))
                  for side in "LR" for i in range(DRAPE[0]) for j in range(DRAPE[1])]
    return bones


DRAPE, DRAPE_TOP, DRAPE_Z, DRAPE_WIDE = (6, 7), 2.17, 0.12, 0.60


def _drape_x(side, share):
    return (1 if side == "L" else -1) * (0.0 + DRAPE_WIDE * share)


@lru_cache(maxsize=None)
def door(skin):
    bones = _door_bones(skin)
    index = {name: k for k, (name, _, _) in enumerate(bones)}
    s = _Skin(bones)
    # the sheet, both its faces: the side you go in by (+z) and the side you come out by
    nx, ny = 4 * (NET[0] - 1) + 1, 4 * (NET[1] - 1) + 1
    gx, gy = np.meshgrid(np.linspace(-SHEET[0] / 2, SHEET[0] / 2, nx), np.linspace(0.03, 0.03 + SHEET[1], ny), indexing="ij")
    i0, i1, fx = _between(gx.ravel() + SHEET[0] / 2, SHEET[0] / (NET[0] - 1), NET[0])
    j0, j1, fy = _between(gy.ravel() - 0.03, SHEET[1] / (NET[1] - 1), NET[1])
    joints = np.stack([2 + i * NET[1] + j for i, j in ((i0, j0), (i1, j0), (i0, j1), (i1, j1))], axis=1)
    weights = np.stack([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy], axis=1)
    a = (np.arange(nx - 1)[:, None] * ny + np.arange(ny - 1)).ravel()
    front = np.concatenate([np.stack([a, a + ny, a + ny + 1], 1), np.stack([a, a + ny + 1, a + 1], 1)])
    for finish, side, faces in (("portal-in", 1, front), ("portal-out", -1, front[:, ::-1])):
        points = np.column_stack([gx.ravel(), gy.ravel(), np.full(gx.size, 0.0015 * side)])
        s.add(finish, points, np.tile([0.0, 0.0, side], (gx.size, 1)), faces, joints, weights)
    w, top = SHEET[0] / 2, 0.03 + SHEET[1]
    if skin in ("sheet", "leaf"):
        wood = "portal-timber" if skin == "sheet" else "portal-paint"
        for x in (-1, 1):
            _box(s, wood, (min(x * w, x * (w + 0.09)), 0.0, -0.06), (max(x * w, x * (w + 0.09)), top + 0.09, 0.06), 1, 0.010)
        _box(s, wood, (-w - 0.12, top, -0.075), (w + 0.12, top + 0.11, 0.075), 1, 0.012)
        _box(s, wood, (-w - 0.10, 0.0, -0.09), (w + 0.10, 0.03, 0.09), 1, 0.008)
        for z in (-1, 1):                                                       # the bead that holds the sheet's edge
            for x in (-1, 1):
                _box(s, "portal-brass", (min(x * w, x * (w - 0.018)), 0.03, min(z * 0.004, z * 0.018)), (max(x * w, x * (w - 0.018)), top, max(z * 0.004, z * 0.018)), 1, 0.003)
            _box(s, "portal-brass", (-w, top - 0.018, min(z * 0.004, z * 0.018)), (w, top, max(z * 0.004, z * 0.018)), 1, 0.003)
    if skin == "leaf":
        leaf, z0, z1 = index["Leaf"], 0.034, 0.074
        rails = [(0.03, 0.21), (0.86, 1.02), (1.52, 1.64), (top - 0.13, top - 0.004)]
        for x in (-1, 1):
            _box(s, "portal-paint", (min(x * (w - 0.004), x * (w - 0.12)), 0.034, z0), (max(x * (w - 0.004), x * (w - 0.12)), top - 0.004, z1), leaf, 0.005)
        _box(s, "portal-paint", (-0.05, 0.034, z0), (0.05, top - 0.004, z1), leaf, 0.005)
        for low, high in rails:
            _box(s, "portal-paint", (-w + 0.11, max(low, 0.034), z0), (w - 0.11, high, z1), leaf, 0.005)
        for (_, low), (high, _) in zip(rails, rails[1:]):
            for x0, x1 in ((-w + 0.115, -0.045), (0.045, w - 0.115)):
                _box(s, "portal-in" if low > 1.5 else "portal-paint", (x0, low - 0.004, z0 + 0.013), (x1, high + 0.004, z1 - 0.013), leaf, 0.004)
        for y in (0.30, 1.05, 1.80):
            _swept(s, "portal-brass", [(-w, y - 0.05, 0.080), (-w, y + 0.05, 0.080)], 0.010, lambda p: _one(p, 1))
        for z, way in ((z1, 1), (z0, -1)):                                     # a knob each side
            knob = [(0.0, 0.026), (0.008, 0.026), (0.010, 0.012), (0.035, 0.012), (0.045, 0.026), (0.060, 0.030), (0.074, 0.022), (0.078, 0.0005)]
            _knob(s, "portal-brass", (w - 0.075, 1.02, z), way, knob, index["Handle"])
        _box(s, "portal-paint", (-0.17, top + 0.11, -0.06), (0.17, top + 0.135, 0.06), 1, 0.006)
        _box(s, "portal-lamp", (-0.055, top + 0.135, -0.040), (0.055, top + 0.245, 0.040), 1, 0.008)
        _box(s, "portal-paint", (-0.075, top + 0.245, -0.055), (0.075, top + 0.270, 0.055), 1, 0.008)
    if skin == "drape":
        for z, r in ((DRAPE_Z, 0.018), (0.0, 0.014)):
            wide = 0.74 if z else w + 0.02
            foot = 0.0 if z else 0.02
            rail = np.array([(-wide, foot, z), *[(-wide + 0.10 - 0.10 * np.cos(q), 2.13 + 0.10 * np.sin(q), z) for q in np.linspace(0, np.pi / 2, 7)],
                             *[(wide - 0.10 + 0.10 * np.sin(q), 2.13 + 0.10 * np.cos(q), z) for q in np.linspace(0, np.pi / 2, 7)], (wide, foot, z)])
            _swept(s, "portal-steel", rail, r, lambda p: _one(p, 1), 14)
        for x in (-0.74, 0.74):
            _box(s, "portal-steel", (x - 0.11, 0.0, -0.20), (x + 0.11, 0.022, 0.30), 1, 0.006)
        for x in (-w - 0.02, w + 0.02):
            _box(s, "portal-steel", (min(x, np.sign(x) * 0.74), 0.024, -0.012), (max(x, np.sign(x) * 0.74), 0.05, 0.012), 1, 0.004)
        m, n = 121, 29
        for side in "LR":
            share, up = np.linspace(0, 1, m), np.linspace(0, 1, n)
            u, v = np.meshgrid(share, up, indexing="ij")
            pleat = 0.030 * np.sin(2 * np.pi * 8 * u) * (0.75 + 0.25 * v)
            x, y = _drape_x(side, u), 0.06 + (DRAPE_TOP - 0.06) * v
            i0, i1, fx = _between(u.ravel(), 1 / (DRAPE[0] - 1), DRAPE[0])
            j0, j1, fy = _between(v.ravel(), 1 / (DRAPE[1] - 1), DRAPE[1])
            first = index[f"Drape {side}0.0"]
            joints = np.stack([first + i * DRAPE[1] + j for i, j in ((i0, j0), (i1, j0), (i0, j1), (i1, j1))], axis=1)
            weights = np.stack([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy], axis=1)
            a = (np.arange(m - 1)[:, None] * n + np.arange(n - 1)).ravel()
            faces = np.concatenate([np.stack([a, a + n, a + n + 1], 1), np.stack([a, a + n + 1, a + 1], 1)])
            if side == "R":
                faces = faces[:, ::-1]
            for finish, way in (("portal-velvet", 1), ("portal-out", -1)):
                points = np.column_stack([x.ravel(), y.ravel(), (DRAPE_Z + pleat + 0.002 * way).ravel()])
                normals = gltf_io.smooth_normals(points, faces if way > 0 else faces[:, ::-1])
                s.add(finish, points, normals, faces if way > 0 else faces[:, ::-1], joints, weights)
            for k in range(8):                                                  # the rings it hangs by
                q = (k + 0.5) / 8
                turn = np.linspace(0, 2 * np.pi, 17)
                ring = np.column_stack([np.full(17, _drape_x(side, q)), 2.215 + 0.030 * np.cos(turn), DRAPE_Z + 0.030 * np.sin(turn)])
                low, high, f = _between([q], 1 / (DRAPE[0] - 1), DRAPE[0])
                pair = [first + low[0] * DRAPE[1] + DRAPE[1] - 1, first + high[0] * DRAPE[1] + DRAPE[1] - 1, 0, 0], [1 - f[0], f[0], 0, 0]
                _swept(s, "portal-brass", ring, 0.004, lambda p, pair=pair: (np.tile(pair[0], (len(p), 1)), np.tile(pair[1], (len(p), 1))), 6)
    elif skin not in ("sheet", "leaf"):
        raise ValueError(f"No door is skinned {skin!r}")
    return s.character(f"door-{skin}")


def _one(points, bone):
    joints, weights = np.zeros((len(points), 4), int), np.zeros((len(points), 4))
    joints[:, 0], weights[:, 0] = bone, 1.0
    return joints, weights


def _knob(skin, finish, at, way, profile, bone, sides=20):
    p = np.asarray(profile, float)
    turn = np.linspace(0, 2 * np.pi, sides + 1)
    points = np.concatenate([np.column_stack([r * np.cos(turn), r * np.sin(turn), np.full(sides + 1, z * way)]) for z, r in p]) + at
    k = (np.arange(len(p) - 1)[:, None] * (sides + 1) + np.arange(sides)).ravel()
    faces = np.concatenate([np.stack([k, k + 1, k + sides + 2], 1), np.stack([k, k + sides + 2, k + sides + 1], 1)])
    faces = faces if way > 0 else faces[:, ::-1]
    skin.rigid(finish, points, gltf_io.smooth_normals(points, faces), faces, bone)


CLING = 0.06                                 # metres


def membrane(body, *, rounds=1500):
    """How far the sheet is pushed (towards -z) at each of its corners by the triangles of a `body` leaning on it from +z: the shape
    a stretched film takes over an obstacle, its edge held; it lies back flat within some CLING of what pushes it. (across, up) on the sheet's own mesh."""
    nx, ny = 4 * (NET[0] - 1) + 1, 4 * (NET[1] - 1) + 1
    reach = np.full((nx, ny), -np.inf)
    corners = np.asarray(body, float).reshape(-1, 3, 3)
    share = np.array([(a, b, 1 - a - b) for a in np.linspace(0, 1, 6) for b in np.linspace(0, 1, 6) if a + b <= 1.0001])
    q = np.einsum("sk,tkc->tsc", share, corners).reshape(-1, 3)
    i = np.rint((q[:, 0] + SHEET[0] / 2) / SHEET[0] * (nx - 1)).astype(int)
    j = np.rint((q[:, 1] - 0.03) / SHEET[1] * (ny - 1)).astype(int)
    held = (i > 0) & (i < nx - 1) & (j > 0) & (j < ny - 1)
    np.maximum.at(reach, (i[held], j[held]), -q[held, 2] + 0.006)
    out = np.maximum(reach, 0.0)
    red = (np.add.outer(np.arange(nx), np.arange(ny)) % 2 == 0)[1:-1, 1:-1]
    hx, hy = (SHEET[0] / (nx - 1)) ** -2, (SHEET[1] / (ny - 1)) ** -2
    for _ in range(rounds):
        for colour in (red, ~red):
            near = (hx * (out[:-2, 1:-1] + out[2:, 1:-1]) + hy * (out[1:-1, :-2] + out[1:-1, 2:])) / (2 * (hx + hy) + CLING ** -2)
            new = np.maximum(out[1:-1, 1:-1] + 1.85 * (near - out[1:-1, 1:-1]), np.maximum(reach[1:-1, 1:-1], 0.0))
            out[1:-1, 1:-1][colour] = new[colour]
    return out


def ripple(at, age, *, strength=0.10):
    """The sheet just after somebody has gone through it at (x, y): rings running out from there. `age` in seconds."""
    nx, ny = 4 * (NET[0] - 1) + 1, 4 * (NET[1] - 1) + 1
    x, y = np.meshgrid(np.linspace(-SHEET[0] / 2, SHEET[0] / 2, nx), np.linspace(0.03, 0.03 + SHEET[1], ny), indexing="ij")
    r = np.hypot(x - at[0], y - at[1])
    edge = np.minimum(SHEET[0] / 2 - abs(x), np.minimum(y - 0.03, 0.03 + SHEET[1] - y))
    return strength * np.exp(-1.6 * age) * np.cos(17 * (r - 1.9 * age)) * np.exp(-((r - 0.9 * age) / 0.55) ** 2) * _smooth(edge / 0.15)


def hang(skin, pushed=None, *, leaf=0.0, part=0.0):
    """The door: how far its sheet is `pushed` (from membrane or ripple), its `leaf` open in degrees, its curtains `part`ed 0..1."""
    character = door(skin)
    turns = np.tile(np.eye(3), (len(character.bones), 1, 1))
    places = np.array([at for _, _, at in character.bones])
    if pushed is not None:
        pushed = np.asarray(pushed, float)
        sx, sy = np.gradient(pushed, SHEET[0] / (pushed.shape[0] - 1), SHEET[1] / (pushed.shape[1] - 1))
        for i in range(NET[0]):
            for j in range(NET[1]):
                k = 2 + i * NET[1] + j
                places[k, 2] -= pushed[4 * i, 4 * j]
                # its own small piece of the sheet lies along the slope there, and is stretched by it
                across, up = (np.array([1.0, 0.0, -np.clip(sx[4 * i, 4 * j], -2.5, 2.5)]), np.array([0.0, 1.0, -np.clip(sy[4 * i, 4 * j], -2.5, 2.5)]))
                wide = np.linalg.norm(across)
                across = across / wide
                up = up - across * (up @ across)
                tall = np.linalg.norm(up)
                turns[k] = np.stack([across * wide, up, np.cross(across, up / tall)], axis=1)
    for k, (name, _, at) in enumerate(character.bones):
        if name in ("Leaf", "Handle"):
            a = -np.radians(leaf)
            turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
            hinge = np.array([-SHEET[0] / 2, 0.0, 0.080])
            turns[k], places[k] = turn, hinge + turn @ (at - hinge)
        elif name.startswith("Drape"):
            side, (i, j) = name[6], map(int, name[7:].split("."))
            u, v = i / (DRAPE[0] - 1), j / (DRAPE[1] - 1)
            grip = np.exp(-((v - 0.60) / 0.22) ** 2)                            # it is pulled aside at the hand, and lags above and below
            shut = 1 - part * (0.52 + 0.30 * grip)
            places[k, 0] = (1 if side == "L" else -1) * (DRAPE_WIDE - DRAPE_WIDE * (1 - u) * shut)
            places[k, 2] += 0.05 * part * grip * (1 - u)
            turns[k] = np.diag([max(shut, 0.18), 1.0, 1 + 1.3 * part * (1 - 0.4 * grip)])
    return turns, places


# ------------------------------------------------------------------------------------------------ moving, as a file
def clip(character, name, poses, times):
    """A gltf_io.Clip of `poses`, each (turns, places) in the world as every function here gives them."""
    turns, places = (np.array([p[i] for p in poses], float) for i in (0, 1))
    sizes = np.linalg.norm(turns, axis=2)                                       # a turn may carry a size along its own axes
    turns = turns / sizes[:, :, None, :]
    parents = [parent for _, parent, _ in character.bones]
    own, stood = turns.copy(), places.copy()
    for i, parent in enumerate(parents):
        if parent >= 0:
            if abs(sizes[:, parent] - 1).max() > 1e-6:
                raise ValueError(f"{character.bones[i][0]} hangs on a bone that changes size")
            back = turns[:, parent].transpose(0, 2, 1)
            own[:, i] = back @ turns[:, i]
            stood[:, i] = np.einsum("kij,kj->ki", back, places[:, i] - places[:, parent])
    spun = np.array([[quaternion(m) for m in key] for key in own])
    return gltf_io.Clip(name, np.asarray(times, float), spun, stood[:, 0], {}, stood, sizes)


# ------------------------------------------------------------------------------------------------ a body in a moment
def surfaces(character, pose, turn=None, at=(0.0, 0.0, 0.0)):
    """(finish, corners, normals) of each material: (triangles, 3, 3) twice, turned and stood where asked."""
    turns, places = pose
    turn, at = np.eye(3) if turn is None else np.asarray(turn, float), np.asarray(at, float)
    upright = np.linalg.inv(turns).transpose(0, 2, 1)
    for mesh in character.meshes:
        for p in mesh.primitives:
            points, _ = gltf_io.skinned(character, p, turns, places)
            normals = np.einsum("vk,vkij,vj->vi", p.weights, upright[p.joints], p.normals)
            normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
            yield character.materials[p.material]["name"], (points @ turn.T + at)[p.faces], (normals @ turn.T)[p.faces]
