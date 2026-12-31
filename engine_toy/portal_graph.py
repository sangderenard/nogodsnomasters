"""A running graph as a place: every table a small round room, every cable a tube with a trumpet at each end that opens into one.

    PORTAL_GRAPH=reading.json python blank_map.py OUT --union-template --room portal_graph 0 0 0

The reading is one instance as a graph page has it (`canvases`, `wires`). The rooms and the tubes are one closed inside: a tube's
mouth is the very hole in the room's wall. What a cable carried while it was listened to is painted round its tube, inside and out,
as a glowing band: its colour and its turns say how many packets a tick, and the rings on it lie the way they went.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

IDENTITY = "Portal graph"
MOUTH, THROAT, FLARE = 0.72, 0.36, 0.75       # m: a tube's radius where it opens, and between; and how soon it narrows
ROOM = 1.70                                   # m: the least radius of a room
FLOOR = 0.62                                  # a room's floor under its middle, of its radius
SKIN = 0.05                                   # m of wall
TURN = 1.0                                    # m: the sharpest bend of a tube
SIDES = 10                                    # of a tube, and so of a hole
GAP = 2.6                                     # m between rooms, at least
BAND = 0.6                                    # radians: the graph page's ring of leaves, up and down
DOOR = 0.95                                   # m: the radius of the way in from the ground
#: packets a tick at which the paint changes, and its colours: nothing seen, then blue to red
STEPS = (0.0, 0.003, 0.03, 0.3, 1.0, 3.0)
PAINT = ((0.10, 0.30, 0.62), (0.04, 0.20, 1.0), (0.0, 0.75, 0.95), (0.05, 0.95, 0.25), (1.0, 0.75, 0.05), (1.0, 0.30, 0.03), (1.0, 0.04, 0.05))
FINISHES = {                                  # colour, roughness, metal, what it shines
    "graph-hull": ((0.46, 0.50, 0.58), 0.38, 0.35, 0.0), "graph-wall": ((0.72, 0.74, 0.76), 0.65, 0.0, 0.0), "graph-floor": ((0.20, 0.21, 0.24), 0.7, 0.0, 0.0),
    "graph-tube": ((0.40, 0.44, 0.52), 0.32, 0.45, 0.0), "graph-bore": ((0.50, 0.53, 0.58), 0.5, 0.0, 0.0), "graph-rack": ((0.07, 0.08, 0.09), 0.4, 0.3, 0.0),
    "graph-lamp": ((1.0, 0.90, 0.72), 0.5, 0.0, 3.0), **{f"graph-flow-{k}": (c, 0.5, 0.0, 0.9 if k else 0.30) for k, c in enumerate(PAINT)}}


@dataclass
class Graph:
    names: list
    busy: np.ndarray                          # seconds a run of each table
    ends: np.ndarray                          # (cables, 2): from, to
    rate: np.ndarray                          # packets a tick over each
    where: np.ndarray                         # (tables, 3): the page's place for each, on a sphere of radius 1


def read(path):
    """One instance's reading, its tables placed as the graph page places them: a tree halved along the longer side of its patch."""
    with open(path, encoding="utf-8") as f:
        instance = json.load(f)
    canvases, number, names, busy = instance["canvases"], {}, [], []
    for c, canvas in enumerate(canvases):
        for t, table in enumerate(canvas["tables"]):
            number[c, t] = len(names)
            names.append(table["name"])
            busy.append(table["s"] / max(table["runs"], 1))
    cables = [((c, e[0]), (c, e[1]), e[4]) for c, canvas in enumerate(canvases) for e in canvas["edges"]]
    cables += [((w[0], w[1]), (w[2], w[3]), w[6]) for w in instance["wires"]]
    cables = [(number[a], number[b], m[2] / max(m[1], 1)) for a, b, m in cables if a in number and b in number]

    def leaves(c, seen=()):
        for t, table in enumerate(canvases[c]["tables"]):
            yield number[c, t]
            for kid in table["kids"]:
                if kid not in seen:
                    yield from leaves(kid, (*seen, c))

    order = [*dict.fromkeys(leaves(0))]
    order += [k for k in range(len(names)) if k not in set(order)]
    where = np.zeros((len(names), 3))

    def put(mine, l0, l1, b0, b1):
        if len(mine) == 1:
            along, up = (l0 + l1) / 2, (b0 + b1) / 2
            where[mine[0]] = np.cos(up) * np.cos(along), np.sin(up), np.cos(up) * np.sin(along)
            return
        half = len(mine) // 2
        share = half / len(mine)
        if l1 - l0 >= b1 - b0:
            middle = l0 + (l1 - l0) * share
            put(mine[:half], l0, middle, b0, b1), put(mine[half:], middle, l1, b0, b1)
        else:
            middle = b0 + (b1 - b0) * share
            put(mine[:half], l0, l1, b0, middle), put(mine[half:], l0, l1, middle, b1)

    put(order, -np.pi, np.pi, -BAND, BAND)
    return Graph(names, np.array(busy), np.array([c[:2] for c in cables], int).reshape(-1, 2), np.array([c[2] for c in cables], float), where)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _across(d):
    """Two directions square to `d` and to each other."""
    u = _unit(np.cross(d, (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)))
    return u, np.cross(d, u)


def _ports(toward, radius, fixed=0):
    """The holes' directions: as near to where their tubes go as they fit beside each other, over the floor. The first `fixed` stay."""
    out, least = _unit(toward + 1e-3 * np.random.default_rng(len(toward)).normal(size=toward.shape)), 2.12 * np.arcsin(MOUTH / radius)
    low = -FLOOR + np.sin(np.arcsin(MOUTH / radius))
    for _ in range(400):
        apart = out[:, None] - out[None]
        near = np.linalg.norm(apart, axis=2) + 9 * np.eye(len(out))
        push = np.maximum(0, 2 * np.sin(least / 2) - near)
        if push.max() < 1e-3 and out[fixed:, 1].min(initial=0) >= low - 1e-6:
            break
        move = 0.4 * (push[..., None] * apart / near[..., None]).sum(1)
        move[:fixed] = 0
        out = _unit(out + move)
        out[fixed:, 1] = np.maximum(out[fixed:, 1], low)
        out = _unit(out)
    return out


class _Heap(dict):
    def add(self, finish, corners, normals):
        self.setdefault(finish, []).append((np.asarray(corners, float).reshape(-1, 3), np.asarray(normals, float).reshape(-1, 3)))

    def grid(self, finish, points, normals, wrap=True, back=False):
        """A sheet of (rows, columns) points; `back` shows its other side."""
        a, b = np.arange(len(points) - 1), np.arange(points.shape[1] - (not wrap))
        i, j = (k.ravel() for k in np.meshgrid(a, b, indexing="ij"))
        n = (j + 1) % points.shape[1]
        at = np.stack([np.stack([i, j]), np.stack([i, n]), np.stack([i + 1, n]), np.stack([i, j]), np.stack([i + 1, n]), np.stack([i + 1, j])], axis=2)
        if back:
            at, normals = at[:, :, [0, 2, 1, 3, 5, 4]], -normals
        self.add(finish, points[at[0], at[1]], normals[at[0], at[1]])

    def box(self, finish, low, high):
        low, high = np.asarray(low, float), np.asarray(high, float)
        for k in range(3):
            a, b = (k + 1) % 3, (k + 2) % 3
            for side, end in ((-1, low), (1, high)):
                q = np.zeros((4, 3))
                q[:, k], q[:, a], q[:, b] = end[k], (low[a], high[a], high[a], low[a]), (low[b], low[b], high[b], high[b])
                n = np.zeros(3)
                n[k] = side
                self.add(finish, q[[0, 1, 2, 0, 2, 3] if side > 0 else [0, 2, 1, 0, 3, 2]], np.tile(n, (6, 1)))


def _room(heap, at, radius, ports, wide, busy):
    """A ball with a hole for each port (its direction and its half angle), a floor in it, a lamp over it and a small rack."""
    from scipy.spatial import ConvexHull

    turn = 2 * np.pi * np.arange(SIDES) / SIDES
    rings = [np.cos(w) * d + np.sin(w) * (np.cos(turn)[:, None] * u + np.sin(turn)[:, None] * v) for d, w in zip(ports, wide) for u, v in [_across(d)]]
    k = np.arange(80) + 0.5
    up, along = 1 - 2 * k / 80, np.pi * (1 + 5 ** 0.5) * k
    fill = np.column_stack([np.sqrt(1 - up * up) * np.cos(along), up, np.sqrt(1 - up * up) * np.sin(along)])
    if len(ports):
        fill = fill[(fill @ np.asarray(ports).T < np.cos(1.15 * np.asarray(wide))).all(1)]
    points = np.concatenate([*rings, fill])
    owner = np.concatenate([np.repeat(np.arange(len(rings)), SIDES), -1 - np.arange(len(fill))])
    faces = ConvexHull(points).simplices
    faces = faces[~((owner[faces[:, 0]] == owner[faces[:, 1]]) & (owner[faces[:, 1]] == owner[faces[:, 2]]))]
    p = points[faces]
    away = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * p.mean(1)).sum(1) < 0
    p[away] = p[away][:, ::-1]
    heap.add("graph-hull", at + radius * p, p)
    heap.add("graph-wall", at + (radius - SKIN) * p[:, ::-1], -p[:, ::-1])
    floor, across = at[1] - FLOOR * radius, np.sqrt(1 - FLOOR ** 2) * (radius - SKIN)
    round_ = np.column_stack([np.cos(turn) * across, np.zeros(SIDES), np.sin(turn) * across]) + (at[0], floor, at[2])
    middle = np.array([at[0], floor, at[2]])
    for finish, height, size, side in (("graph-floor", 0.0, 1.0, 1), ("graph-lamp", (FLOOR + 0.93) * radius, 0.16, -1)):
        disc = middle + (round_ - middle) * size + (0, height, 0)
        fan = [(middle + (0, height, 0), disc[(j + (side > 0)) % SIDES], disc[(j + (side < 0)) % SIDES]) for j in range(SIDES)]
        heap.add(finish, fan, np.tile((0.0, side, 0.0), (3 * SIDES, 1)))
    # the rack stands where no tube opens, its face to the middle; what glows on it is how long a run of the table takes
    around = np.radians(np.arange(0, 360, 15))
    spots = np.column_stack([np.cos(around), np.full(24, -0.45), np.sin(around)])
    free = spots[np.argmin((_unit(spots) @ np.asarray(ports).T).max(1) if len(ports) else np.zeros(24))]
    x, z = at[0] + free[0] * 0.55 * radius, at[2] + free[2] * 0.55 * radius
    heap.box("graph-rack", (x - 0.19, floor, z - 0.19), (x + 0.19, floor + 0.86, z + 0.19))
    share = float(np.clip((np.log10(max(busy, 1e-7)) + 6) / 4, 0.05, 1))
    heap.box(f"graph-flow-{1 + min(5, int(6 * share))}", (x - 0.14, floor + 0.86, z - 0.14), (x + 0.14, floor + 0.86 + 0.34 * share, z + 0.14))


def tightest(points):
    """The radius of the sharpest bend of a line, in metres."""
    step = np.diff(points, axis=0)
    long = np.linalg.norm(step, axis=1)
    turn = np.arccos(np.clip((step[1:] * step[:-1]).sum(1) / (long[1:] * long[:-1]), -1, 1))
    return float(((long[1:] + long[:-1]) / 2 / np.maximum(turn, 1e-9)).min())


def _curve(a, da, b, db, bend):
    """From mouth to mouth, with as small a swing as leaves every bend wide enough for who goes through (`TURN`)."""
    apart = np.linalg.norm(b - a)
    t = np.linspace(0, 1, 65)[:, None]
    found = None
    reaches = (*np.clip(np.array([0.42, 0.6, 0.85]) * apart, 1.6, 14.0), 3.0, 4.5, 6.0, 8.0)
    u, v = _across(_unit(b - a) if apart > 1e-6 else da)
    ways = [np.zeros(3), *(size * (np.cos(w) * u + np.sin(w) * v) for size in (2.5, 5.0) for w in np.arange(0, 2 * np.pi, np.pi / 3))]
    for aside, reach in ((w, r) for w in ways for r in reaches):              # straight there, and only then round about
        first, last = a + reach * da + bend + aside, b + reach * db + bend + aside
        points = (1 - t) ** 3 * a + 3 * t * (1 - t) ** 2 * first + 3 * t * t * (1 - t) * last + t ** 3 * b
        wide = tightest(points)
        if found is None or wide > found[0]:
            found = wide, points
        if wide >= TURN:
            break
    return found[1]


def _tube(heap, points, phase_a, phase_b, rate):
    """The tube along `points`, its ring of corners beginning at `phase_a` and ending at `phase_b` (both square to it there)."""
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    whole = length[-1]
    ends = np.array([0, 0.14, 0.34, 0.62, 1.0, 1.6])
    ends = ends[ends < whole / 2.2]
    middle = np.linspace(ends[-1], whole - ends[-1], max(3, int((whole - 2 * ends[-1]) / 2.8) + 2))[1:-1]
    s = np.concatenate([ends, middle, whole - ends[::-1]])
    line = lambda q: np.column_stack([np.interp(q, length, points[:, k]) for k in range(3)])          # noqa: E731

    def frame(q):
        place, way = line(q), _unit(line(np.minimum(q + 0.02, whole)) - line(np.maximum(q - 0.02, 0)))
        side = np.zeros_like(place)
        side[0] = _unit(phase_a - way[0] * (phase_a @ way[0]))
        for k in range(1, len(q)):
            side[k] = _unit(side[k - 1] - way[k] * (side[k - 1] @ way[k]))
        return place, way, side, np.cross(way, side)

    radius = lambda q: THROAT + (MOUTH - THROAT) * (np.exp(-(np.clip(q, 0, whole) / FLARE) ** 1.4) + np.exp(-(np.clip(whole - q, 0, whole) / FLARE) ** 1.4))         # noqa: E731
    slope = lambda q: (radius(q + 0.01) - radius(q - 0.01)) / 0.02          # noqa: E731
    place, way, side, up = frame(s)
    off = np.arctan2(phase_b @ up[-1], phase_b @ side[-1])
    off -= 2 * np.pi / SIDES * np.round(off * SIDES / (2 * np.pi))
    turn = 2 * np.pi * np.arange(SIDES) / SIDES + (s / whole * off)[:, None]
    out = np.cos(turn)[..., None] * side[:, None] + np.sin(turn)[..., None] * up[:, None]
    lean = _unit(out - slope(s)[:, None, None] * way[:, None])
    heap.grid("graph-tube", place[:, None] + radius(s)[:, None, None] * out, lean)
    heap.grid("graph-bore", place[:, None] + (radius(s) - 0.02)[:, None, None] * out, lean, back=True)
    # the paint: a band wound round it, once when nothing was seen and oftener the more it carried, and rings on it
    step = int(np.searchsorted(STEPS, rate, side="right")) if rate > 0 else 0
    paint = f"graph-flow-{step}"
    q = np.linspace(0.25, whole - 0.25, int(np.clip(whole * (1.0 + step * 0.4), 12, 80)))
    place, way, side, up = frame(q)
    angle = 2 * np.pi * q / (9.0 - 1.25 * step)
    broad = 0.42 + 0.06 * step
    edge = angle[:, None] + np.array([-broad, 0.0, broad])
    out = np.cos(edge)[..., None] * side[:, None] + np.sin(edge)[..., None] * up[:, None]
    for lift, back in ((0.012, False), (-0.032, True)):
        heap.grid(paint, place[:, None] + (radius(q) + lift)[:, None, None] * out, out, wrap=False, back=back)
    for at in np.linspace(0, whole, 2 * step + 1, endpoint=False)[1:]:           # a cone each, its point the way they went
        g = np.array([at - 0.10, at + 0.16])
        place, way, side, up = frame(g)
        ring = 2 * np.pi * np.arange(SIDES) / SIDES
        out = np.cos(ring)[None, :, None] * side[:, None] + np.sin(ring)[None, :, None] * up[:, None]
        for lift, back in (((0.075, 0.016), False), ((-0.080, -0.036), True)):
            heap.grid(paint, place[:, None] + (radius(g) + lift)[:, None, None] * out, _unit(out + 0.25 * way[:, None]), back=back)


def build(graph):
    """(finish -> (corners, normals)), the rooms' middles and radii, and which one stands on the ground: the lowest, its floor at 0."""
    count = len(graph.names)
    holes = np.bincount(graph.ends.ravel(), minlength=count)
    lowest = int(np.lexsort((holes, np.round(graph.where[:, 1], 2)))[0])
    holes[lowest] += 1
    half = np.minimum(np.radians(22.8), np.arccos(1 - 0.60 / np.maximum(holes, 1)) / 1.15)
    radii = np.maximum(ROOM, MOUTH / np.sin(half))
    size = np.sqrt((np.square(2 * radii + GAP).sum()) / (4 * np.pi * np.sin(BAND)))
    at = graph.where * size
    for _ in range(300):
        apart = at[:, None] - at[None]
        far = np.linalg.norm(apart, axis=2) + 1e6 * np.eye(count)
        push = np.maximum(0, radii[:, None] + radii[None] + GAP - far)
        if push.max() < 0.02:
            break
        at = at + 0.35 * (push[..., None] * apart / far[..., None]).sum(1)
    others = np.arange(count) != lowest
    at = at - (*at[lowest, [0]], (at[:, 1] - radii)[others].min(initial=0) - 0.4, *at[lowest, [2]])
    at[lowest, 1] = FLOOR * radii[lowest]                     # it alone comes down to stand on the ground
    middle = at.mean(0)
    wide, ports, of = [np.arcsin(MOUTH / r) for r in radii], [], []
    for k in range(count):
        mine = [(e, side) for e, ends in enumerate(graph.ends) for side in (0, 1) if ends[side] == k]
        toward = [_unit(at[graph.ends[e][1 - side]] - at[k]) if graph.ends[e][1 - side] != k else _unit(at[k] - middle) for e, side in mine]
        if k == lowest:
            away = (at[k] - middle) * (1, 0, 1)
            toward.insert(0, _unit(_unit(away) * np.sqrt(1 - 0.11 ** 2) - (0, 0.11, 0)))
        found = _ports(np.array(toward).reshape(-1, 3), radii[k], int(k == lowest)) if toward else np.zeros((0, 3))
        ports.append(found)
        of.append({m: j + (k == lowest) for j, m in enumerate(mine)})
    heap = _Heap()
    for k in range(count):
        halves = np.full(len(ports[k]), wide[k])
        if k == lowest:
            halves[0] = np.arcsin(DOOR / radii[k])
        _room(heap, at[k], radii[k], ports[k], halves, graph.busy[k])
    struck, lines = 0, []
    for e, (a, b) in enumerate(graph.ends):
        da, db = ports[a][of[a][e, 0]], ports[b][of[b][e, 1]]
        pa, pb = at[a] + da * radii[a] * np.cos(wide[a]), at[b] + db * radii[b] * np.cos(wide[b])
        bend = np.zeros(3)
        for _ in range(24):                       # round the rooms that stand between its ends
            points = _curve(pa, da, pb, db, bend)
            apart = points[4:-4, None] - at[None]
            far = np.linalg.norm(apart, axis=2)
            into = radii + 0.55 - far
            into[:, [a, b]] = np.where(far[:, [a, b]] < radii[[a, b]] + 0.05, into[:, [a, b]], -1)
            i, j = np.unravel_index(into.argmax(), into.shape)
            if into[i, j] <= 0:
                break
            bend = bend + _unit(apart[i, j]) * (into[i, j] + 0.3) * 1.5
            if _ == 11:                           # the way it was pushed is shut: begin again, straight up and over
                bend = np.array([0.0, 6.0, 0.0])
        else:
            struck += 1
        lines.append(points)
        _tube(heap, points, _across(da)[0], _across(db)[0], graph.rate[e])
    return {f: tuple(np.concatenate(rows) for rows in zip(*each)) for f, each in heap.items()}, at, radii, lowest, struck, lines


def finish(name):
    from engine_mesh import Material

    @dataclass(frozen=True)
    class Shining(Material):
        shine: float = 0.0

        def pbr_record(self):
            record = super().pbr_record()
            record[8:11] = [self.shine * c for c in self.albedo]
            return record

    colour, roughness, metal, shine = FINISHES[name]
    return Shining(name.replace("-", "_"), name.replace("-", " "), colour, roughness=roughness, metallic=metal,
                   spec_strength=0.65 * (1 - roughness) + 0.3 * metal, shininess=float(np.clip(2 / roughness ** 4 - 2, 4, 160)), shine=shine)


@lru_cache(maxsize=1)
def built():
    return build(read(os.environ["PORTAL_GRAPH"]))


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    players, placements = (), ()

    def __init__(self, at, products):
        self.at = np.asarray(at, float) + (0, 0, -4.0)

    def seat(self, first_pose):
        return first_pose

    def items(self):
        return iter(())

    def pose_of(self, identity):
        return 0

    def meshes(self):
        for name, (corners, normals) in built()[0].items():
            yield f"{IDENTITY}/{name}/shell", corners, normals, self.at, "elastomer", finish(name)

    def screens(self):
        return []

    def shown(self, identity, first_panel=0):
        return None

    def solids(self):
        return iter(())

    def records(self, folder, graph, drawn, controls):
        return iter(())
