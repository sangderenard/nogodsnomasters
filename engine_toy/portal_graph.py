"""A running graph as a place: a station in space whose rooms are its tables and whose tubes are its cables.

    node portal_graph_geometry.mjs PAGE.html READING.json NAME GEOMETRY.json
    PORTAL_GRAPH=GEOMETRY.json python blank_map.py OUT --union-template --room portal_graph 0 0 0

Where everything lies is the graph page's own geometry: every table at the place it is drawn, every cable along the line it is drawn
on, only larger. The page draws cables that go the same way over one another, like the veins of a leaf. Here each is a tube of its
own, and those that run together lie packed side by side (`packed`), each on the side it will leave by. A room is as big as the
doors of all its cables need. SIZE is the scale of it all. The roots in the middle are not rooms of their own but places in one: the
habitat, a ball round them all and the largest room there is. Whatever comes to it ends at its wall, at a porthole it meets straight.

Where cables run together they are bound (`stretches`): clamps hold them, and a stretch long enough on which none comes or goes is
opened into one wide room, a sheath, whose two end walls have a porthole for every cable.

This is the outside, as it is seen from afar: a skin with as many corners as its curves need. What went over a cable is painted on
its tube: a stripe along an idle one, and round a busy one a band whose colour and turns say how many packets a tick.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import numpy as np

PHOTO, EXPOSURE, AGAIN = (3840, 2160), 1.2, 45     # pixels, stops and seconds from one round of photographs to the next
GLOW, PRODUCT = 512, "graph-light"         # points along a line of the light's picture; its files in a level's package
IDENTITY = "Portal graph"
SIZE = 48.0                                   # m: the radius of the page's sphere, and so the scale of all
THROAT = 0.045                                # m: the radius of a tube; a very little drone goes through it
FLARE, OPEN = 0.22, 1.9                       # m: how soon a tube has narrowed from its mouth, and how much wider that is
CLEAR = 0.012                                 # m between two tubes
ROOM = 0.30                                   # m: the least radius of a room
FULL = 0.42                                   # of a room's wall: what its doors may take of it
STEP = 0.16                                   # m along a cable, as it is worked with
HABITAT, BESIDE = 0.13, 1.3                   # of SIZE: its radius at least; and how far it reaches past the outermost root
BOUND, APART = 4, 2.6                        # so many cables are bound, by a clamp every so many metres
SHEATHED, LONG, WIDE, LEAST = 8, 1.8, 1.45, 0.09   # and so many, over so many metres, go through a sheath: so much wider than they are, and that much at least
STARS, SKY, FAR = 2600, 600.0, 900.0           # how many, how far out (m), and how far the level can be seen
LOW = 30.0                                    # the least height over the ground
#: packets a tick at which the paint changes, and its colours: nothing seen, then blue to red
STEPS = (0.0, 0.003, 0.03, 0.3, 1.0, 3.0)
PAINT = ((0.10, 0.30, 0.62), (0.04, 0.20, 1.0), (0.0, 0.75, 0.95), (0.05, 0.95, 0.25), (1.0, 0.75, 0.05), (1.0, 0.30, 0.03), (1.0, 0.04, 0.05))
FINISHES = {                                  # colour, roughness, metal, what it shines
    "graph-hull": ((0.46, 0.50, 0.58), 0.38, 0.35, 0.0), "graph-tube": ((0.40, 0.44, 0.52), 0.32, 0.45, 0.0),
    "graph-clamp": ((0.62, 0.56, 0.40), 0.30, 0.8, 0.0), "graph-sheath": ((0.60, 0.63, 0.68), 0.35, 0.3, 0.0),
    "graph-paint": ((0.02, 0.025, 0.035), 0.5, 0.0, 0.0),
    "graph-lamp": ((1.0, 0.90, 0.72), 0.5, 0.0, 3.0), **{f"graph-flow-{k}": (c, 0.5, 0.0, 0.9 if k else 0.30) for k, c in enumerate(PAINT)}}


@dataclass
class Graph:
    names: list
    busy: np.ndarray                          # seconds a run of each table
    where: np.ndarray                         # (tables, 3): where the page has each, y up; its sphere has the radius 1
    root: np.ndarray                          # whether it is one of the nucleus
    ends: np.ndarray                          # (cables, 2): from, to
    rate: np.ndarray                          # packets a tick over each
    lines: list                               # each cable's line on the page
    cable: list = ()                          # which one it is to the graph: (edge or wire, canvas, number)


def read(path):
    """The geometry `portal_graph_geometry.mjs` took from the page."""
    with open(path, encoding="utf-8") as f:
        page = json.load(f)
    up = lambda p: np.asarray(p, float)[..., [0, 2, 1]] * (1, 1, -1)          # noqa: E731  the page's z is up
    nodes, number = page["nodes"], {n["key"]: k for k, n in enumerate(page["nodes"])}
    beat = max(page["ticks"], 1) / max(page["run"], 1e-9)
    return Graph([n["name"] for n in nodes], np.array([n["s"] / max(n["runs"], 1) for n in nodes]), up([n["p"] for n in nodes]),
                 np.array([n["core"] > 0 for n in nodes]), np.array([(number[c["a"]], number[c["b"]]) for c in page["paths"]], int).reshape(-1, 2),
                 np.array([c["pps"] / beat for c in page["paths"]], float), [up(c["pts"]) for c in page["paths"]],
                 [tuple(c["at"]) if c.get("at") else None for c in page["paths"]])


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _across(d):
    """Two directions square to `d` and to each other."""
    u = _unit(np.cross(d, (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)))
    return u, np.cross(d, u)


class _Heap(dict):
    def __init__(self):
        super().__init__()
        self.paint = []                       # of each corner of "graph-paint": how far along its cable, and which line of the picture

    def add(self, finish, corners, normals):
        self.setdefault(finish, []).append((np.asarray(corners, float).reshape(-1, 3), np.asarray(normals, float).reshape(-1, 3)))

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


def _evenly(points, step):
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    q = np.linspace(0, length[-1], max(8, int(np.ceil(length[-1] / step)) + 1))
    return np.column_stack([np.interp(q, length, points[:, k]) for k in range(3)])


def _smooth(points):
    """A curve through the page's points, not a chain of straight pieces, in even steps."""
    from scipy.interpolate import CubicSpline

    points = points[np.concatenate([[True], np.linalg.norm(np.diff(points, axis=0), axis=1) > 1e-9])]
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    fine = CubicSpline(length, points)(np.linspace(0, length[-1], 8 * len(points)))
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    q = np.linspace(0, length[-1], max(12, int(np.ceil(length[-1] / STEP)) + 1))
    return np.column_stack([np.interp(q, length, fine[:, k]) for k in range(3)])


def _out_of(line, at, r):
    """`line` from where it leaves the ball round `at` for good."""
    inside = np.flatnonzero(np.linalg.norm(line - at, axis=1) < r)
    first = min(inside[-1] + 1 if len(inside) else 0, len(line) - 8)
    return np.concatenate([[at + r * _unit(line[first] - at)], line[first:]])


def layout(graph):
    """The rooms' middles and radii (the last is the habitat, and what is in it has none); every tube's line from wall to wall, in
    metres round the middle of it all; the two rooms at its ends; and the cable it is of: one that crosses the habitat is two tubes."""
    from scipy.spatial import cKDTree

    at = graph.where * SIZE
    doors = np.bincount(graph.ends.ravel(), minlength=len(at))
    room = np.maximum(ROOM, OPEN * THROAT * np.sqrt(doors / (4 * FULL)))
    for _ in range(300):                      # the nucleus is drawn close: rooms that touch make way
        pairs = cKDTree(at).query_pairs(2 * room.max() + 0.2, output_type="ndarray")
        apart = at[pairs[:, 1]] - at[pairs[:, 0]]
        gap = np.linalg.norm(apart, axis=1) - room[pairs].sum(1) - 0.15
        if not len(gap) or gap.min() > -1e-3:
            break
        pairs, push = pairs[gap < 0], (_unit(apart + 1e-6) * -0.5 * gap[:, None])[gap < 0]
        np.add.at(at, pairs[:, 1], push)
        np.add.at(at, pairs[:, 0], -push)
    core, heart = graph.root, len(at)
    middle = at[core].mean(0) if core.any() else np.zeros(3)
    wide = 0.0
    if core.any():
        wide = max(HABITAT * SIZE, BESIDE * (np.linalg.norm(at[core] - middle, axis=1) + room[core]).max(), 1.5 * room[~core].max(initial=0.0))
    at, room = np.concatenate([at, middle[None]]), np.concatenate([np.where(core, 0.0, room), [wide]])
    lines, ends, of = [], [], []
    for e, ((a, b), line) in enumerate(zip(graph.ends, graph.lines)):
        line = np.asarray(line, float) * SIZE
        t = np.linspace(0, 1, len(line))[:, None] ** np.array([1.0])
        line = line + (1 - t) ** 4 * (at[a] - line[0]) + t ** 4 * (at[b] - line[-1])
        line = _smooth(line)
        out = np.linalg.norm(line - middle, axis=1) > wide + 0.3
        edge = [0, *(np.flatnonzero(np.diff(out.astype(int))) + 1), len(line)]
        for lo, hi in zip(edge[:-1], edge[1:]):
            if not out[lo] or hi - lo < 12:                    # in the habitat
                continue
            piece, (one, other) = line[lo:hi], (a if lo == 0 else heart, b if hi == len(line) else heart)
            if one != other or one == heart:
                piece = _out_of(piece, at[one], room[one]) if one != heart else np.concatenate([[middle + wide * _unit(piece[0] - middle)], piece])
                piece = piece[::-1]
                piece = _out_of(piece, at[other], room[other]) if other != heart else np.concatenate([[middle + wide * _unit(piece[0] - middle)], piece])
                piece = piece[::-1]
            lines.append(piece), ends.append((one, other)), of.append(e)
    return at, room, lines, np.array(ends, int).reshape(-1, 2), np.array(of, int)


def _radius(q, whole):
    """A tube `q` metres along it: open at both ends."""
    far = lambda x: np.exp(-(np.clip(x, 0, None) / FLARE) ** 1.4)          # noqa: E731
    return THROAT * (1 + (OPEN - 1) * np.maximum(far(q), far(whole - q)))


def packed(ends_of, at, room, lines, turns=300):
    """The lines with nothing in one another: where cables run on one line they make way sideways till each has its room.

    To which side is settled before: every line is first drawn a hair towards where it is going, so of a bundle those that leave it
    first, and to the left, are on its left. How far a line has made way is evened along it, so it stays a smooth curve.
    Returns them, and by how much two tubes are still in each other at the worst place of each cable."""
    from scipy.ndimage import gaussian_filter1d
    from scipy.spatial import cKDTree

    start = np.concatenate([[0], np.cumsum([len(line) for line in lines])])
    base, whose = np.concatenate(lines), np.repeat(np.arange(len(lines)), np.diff(start))
    first, last = start[:-1], start[1:] - 1
    inner = np.ones(len(base), bool)
    inner[first] = inner[last] = False
    inside = inner.astype(float)
    inner = np.flatnonzero(inner)
    length = [np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]) for line in lines]
    thick = np.concatenate([_radius(q, q[-1]) for q in length])
    way = np.concatenate([_unit(np.gradient(line, axis=0)) for line in lines])
    off, twin = np.zeros_like(base), {}
    for e, line in enumerate(lines):
        lean = sum(gaussian_filter1d(line, w, axis=0, mode="nearest") - line for w in (10, 40, 120))
        lean = lean - (lean * way[start[e]:start[e + 1]]).sum(1)[:, None] * way[start[e]:start[e + 1]]
        lean = 0.02 * lean / (0.3 + np.linalg.norm(lean, axis=1)[:, None])
        k = twin[tuple(sorted(ends_of[e]))] = twin.get(tuple(sorted(ends_of[e])), -1) + 1
        u, v = _across(way[start[e]])
        off[start[e]:start[e + 1]] = lean + 0.004 * np.sqrt(k) * (np.cos(2.4 * k) * u + np.sin(2.4 * k) * v)
    ends = np.concatenate([first, last])
    home = np.concatenate([ends_of[:, 0], ends_of[:, 1]])
    follow = [np.concatenate([first + k, last - k]) for k in (1, 2, 3, 4)]
    balls, reach = cKDTree(at), 2 * OPEN * THROAT + CLEAR
    for turn in range(turns + 1):
        now = base + off
        if turn % 4 == 0 or turn == turns:
            pairs = cKDTree(now).query_pairs(reach + 0.08, output_type="ndarray")
            pairs = pairs[whose[pairs[:, 0]] != whose[pairs[:, 1]]]
            close = balls.query(now, k=2)[1]
        i, j = pairs.T
        apart = now[j] - now[i]
        along = _unit(way[i] + np.sign((way[i] * way[j]).sum(1) + 1e-9)[:, None] * way[j])
        beside = (apart * along).sum(1)
        apart = apart - beside[:, None] * along
        far = np.linalg.norm(apart, axis=1)
        need = np.where(np.abs(beside) < 0.6 * STEP, thick[i] + thick[j] + CLEAR - far, 0)
        if turn == turns:
            left = np.zeros(len(lines))
            np.maximum.at(left, whose[i], need - CLEAR)
            np.maximum.at(left, whose[j], need - CLEAR)
            return [now[a:b] for a, b in zip(start[:-1], start[1:])], left
        hit = need > 0
        i, j, push = i[hit], j[hit], (apart / np.maximum(far, 1e-9)[:, None] * need[:, None])[hit]
        move, count = np.zeros_like(off), np.zeros(len(off))
        np.add.at(move, j, 0.5 * push), np.add.at(move, i, -0.5 * push)
        np.add.at(count, i, 1), np.add.at(count, j, 1)
        off += move / np.maximum(1, 0.45 * count)[:, None]
        for k in close.T:                     # and out of the rooms they pass
            foreign = (k != ends_of[whose, 0]) & (k != ends_of[whose, 1]) & (room[k] > 0)
            to = now - at[k]
            d = np.linalg.norm(to, axis=1)
            into = np.where(foreign, room[k] + thick + CLEAR - d, 0)
            off += np.where(into > 0, into, 0)[:, None] * to / np.maximum(d, 1e-9)[:, None]
        if room[-1]:                          # the habitat is too big for the nearest middles to tell
            to = now - at[-1]
            d = np.linalg.norm(to, axis=1)
            into = np.maximum(room[-1] + 0.5 * THROAT - d, 0) * inside
            off += into[:, None] * to / np.maximum(d, 1e-9)[:, None]
        for _ in range(3 if turn < 0.5 * turns else 1):          # first as smooth as can be, then nothing in anything
            off[inner] += 0.5 * (0.5 * (off[inner - 1] + off[inner + 1]) - off[inner])
        # a door is in its room's wall, and the tube goes straight out of it
        out = _unit(base[ends] + off[ends] - at[home])
        off[ends] = at[home] + room[home][:, None] * out - base[ends]
        for k, (step, hold) in enumerate(zip(follow, (0.9, 0.7, 0.45, 0.2)), 1):
            goal = at[home] + (room[home] + k * 0.9 * STEP)[:, None] * out
            off[step] += hold * (goal - base[step] - off[step])


@dataclass
class Stretch:
    """Cables that run together, none coming or going."""
    cables: tuple
    points: np.ndarray                        # (slices, cables): the number of each one's point
    places: np.ndarray                        # (slices, cables, 3)

    @property
    def middle(self):
        return self.places.mean(1)

    @property
    def length(self):
        return float(np.linalg.norm(np.diff(self.middle, axis=0), axis=1).sum())


def stretches(lines, every=3):
    """Every stretch of at least BOUND cables lying against each other, the thickest first."""
    from scipy.spatial import cKDTree

    whose = np.repeat(np.arange(len(lines)), [len(line) for line in lines])
    start = np.concatenate([[0], np.cumsum([len(line) for line in lines])])
    points, way = np.concatenate(lines), np.concatenate([_unit(np.gradient(line, axis=0)) for line in lines])
    tree, touch = cKDTree(points), 5.5 * THROAT
    crowd = tree.query_ball_point(points, touch + 0.02, return_length=True)
    done, out = np.zeros(len(points), bool), []

    def slice_at(i):
        """The bundle point `i` is in, cut square to it: cable -> its point."""
        near = np.array(tree.query_ball_point(points[i], 1.6))
        beside = (points[near] - points[i]) @ way[i]
        near = near[(np.abs(beside) < 0.75 * STEP) & (np.abs(way[near] @ way[i]) > 0.85)]
        beside = np.abs((points[near] - points[i]) @ way[i])
        near = near[np.argsort(beside, kind="stable")]
        near = near[np.unique(whose[near], return_index=True)[1]]
        flat = points[near] - points[i]
        flat -= (flat @ way[i])[:, None] * way[i]
        apart = np.linalg.norm(flat[:, None] - flat[None], axis=2) < touch
        group = whose[near] == whose[i]
        while True:
            more = apart[group].any(0)
            if (more == group).all():
                return dict(zip(whose[near[group]].tolist(), near[group].tolist()))
            group = more

    for e in np.argsort([-crowd[a:b].sum() for a, b in zip(start[:-1], start[1:])], kind="stable"):
        run = []

        def close():
            if len(run) > 2 and len(run[0]) >= BOUND:
                cables = tuple(sorted(run[0]))
                number = np.array([[cut[c] for c in cables] for cut in run])
                out.append(Stretch(cables, number - start[list(cables)], points[number]))
            run.clear()

        for i in range(start[e] + 5, start[e + 1] - 5, every):
            if done[i] or crowd[i] < BOUND:
                close()
                continue
            cut = slice_at(i)
            if run and cut.keys() != run[-1].keys():
                close()
            run.append(cut)
            for k in cut.values():
                done[max(start[whose[k]], k - 1):k + 2] = True
        close()
    return sorted(out, key=lambda one: -len(one.cables))


def _outline(stretch, corners=28):
    """The tight strap round the bundle at every slice, as distances from its middle in `corners` directions; and the frame there."""
    middle = stretch.middle
    way = _unit(np.gradient(middle, axis=0))
    side = np.zeros_like(middle)
    side[0] = _across(way[0])[0]
    for k in range(1, len(middle)):
        side[k] = _unit(side[k - 1] - way[k] * (side[k - 1] @ way[k]))
    up = np.cross(way, side)
    flat = stretch.places - middle[:, None]
    x, y = (flat * side[:, None]).sum(2), (flat * up[:, None]).sum(2)
    turn = 2 * np.pi * np.arange(corners) / corners
    reach = (x[..., None] * np.cos(turn) + y[..., None] * np.sin(turn)).max(1) + THROAT
    return reach, middle, way, side, up, turn


def _strap(reach, side, up, turn, lift):
    """The corners of the convex outline whose reach in the directions `turn` is `reach` + `lift`, from the bundle's middle."""
    h = reach + lift
    bend = (np.roll(h, -1, -1) - np.roll(h, 1, -1)) / (2 * (turn[1] - turn[0]))
    x, y = h * np.cos(turn) - bend * np.sin(turn), h * np.sin(turn) + bend * np.cos(turn)
    return x[..., None] * side[..., None, :] + y[..., None] * up[..., None, :]


def _sheet(heap, finish, grid, pick=None):
    """A closed sheet of (rows, corners) points, lit as round as it is."""
    along, around = np.gradient(grid, axis=0), np.roll(grid, -1, 1) - np.roll(grid, 1, 1)
    normal = _unit(np.cross(around, along))
    out = (normal * (grid - grid.mean(1, keepdims=True))).sum(2).mean() < 0
    normal = -normal if out else normal
    i, j = (k.ravel() for k in np.meshgrid(np.arange(len(grid) - 1), np.arange(grid.shape[1]), indexing="ij"))
    if pick is not None:
        i, j = i[pick(i, j)], j[pick(i, j)]
    n = (j + 1) % grid.shape[1]
    corner = lambda g: np.stack([g[i, j], g[i, n], g[i + 1, n], g[i, j], g[i + 1, n], g[i + 1, j]], 1)          # noqa: E731
    at, lean = corner(grid), corner(normal)
    if len(at) and (np.cross(at[:, 1] - at[:, 0], at[:, 2] - at[:, 0]) * lean[:, 0]).sum() < 0:
        at, lean = at[:, [0, 2, 1, 3, 5, 4]], lean[:, [0, 2, 1, 3, 5, 4]]
    heap.add(finish, at, lean)


def _plate(heap, finish, rim, middle, out):
    n = np.arange(len(rim)), (np.arange(len(rim)) + 1) % len(rim)
    at = np.stack([np.tile(middle, (len(rim), 1)), rim[n[0]], rim[n[1]]], 1)
    if (np.cross(at[:, 1] - at[:, 0], at[:, 2] - at[:, 0]) @ out).sum() < 0:
        at = at[:, [0, 2, 1]]
    heap.add(finish, at, np.tile(out, (3 * len(rim), 1)))


def _clamp(heap, reach, middle, way, side, up, turn):
    """A band of metal round the bundle, square to it, with a bolted ear on either side."""
    broad, thick = 0.05, 0.022
    rows = [(-broad, 0.002), (-broad, thick), (broad, thick), (broad, 0.002)]
    for (a, low), (b, high) in zip(rows[:-1], rows[1:]):
        grid = np.stack([middle + x * way + _strap(reach, side, up, turn, lift) for x, lift in ((a, low), (b, high))])
        n = np.arange(len(turn)), (np.arange(len(turn)) + 1) % len(turn)
        at = np.stack([grid[0, n[0]], grid[0, n[1]], grid[1, n[1]], grid[0, n[0]], grid[1, n[1]], grid[1, n[0]]], 1)
        lean = _unit(grid[:1].repeat(2, 0) - middle) if a != b else np.tile(np.sign(a) * way, (2, len(turn), 1))
        lean = np.stack([lean[0, n[0]], lean[0, n[1]], lean[1, n[1]], lean[0, n[0]], lean[1, n[1]], lean[1, n[0]]], 1)
        if (np.cross(at[:, 1] - at[:, 0], at[:, 2] - at[:, 0]) * lean[:, 0]).sum() < 0:
            at, lean = at[:, [0, 2, 1, 3, 5, 4]], lean[:, [0, 2, 1, 3, 5, 4]]
        heap.add("graph-clamp", at, lean)
    turned = np.stack([side, up, way])
    for k, sign in ((0, 1), (len(turn) // 2, -1)):
        ear = _Heap()
        far = reach[k] + thick
        ear.box("graph-clamp", (min(sign * (far - 0.02), sign * (far + 0.06)), -0.018, -broad), (max(sign * (far - 0.02), sign * (far + 0.06)), 0.018, broad))
        ear.box("graph-hull", (sign * (far + 0.032) - 0.012, -0.045, -0.012), (sign * (far + 0.032) + 0.012, 0.045, 0.012))
        for name, parts in ear.items():
            for corners, normals in parts:
                heap.add(name, middle + corners @ turned, normals @ turned)


def bind(heap, found, lines, rates):
    """The clamps and the sheaths of every stretch. Returns, for each cable, the pieces of it (from, to: points) a sheath stands for;
    and the sheaths: their cables, middle line and how wide they are."""
    from scipy.spatial import cKDTree

    everything, whose = cKDTree(np.concatenate(lines)), np.repeat(np.arange(len(lines)), [len(line) for line in lines])
    gone, sheaths = [[] for _ in lines], []
    for one in found:
        reach, middle, way, side, up, turn = _outline(one)
        q = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(middle, axis=0), axis=1))])
        first, last = np.searchsorted(q, 0.5), np.searchsorted(q, q[-1] - 0.5)
        wide = 0
        if len(one.cables) >= SHEATHED and q[-1] >= LONG + 1 and last - first > 6:
            size = _soft_rows(reach, 6)
            most = max((WIDE - 1) * float(size.mean()), 0.18)
            # as wide as what runs beside it leaves room for, over the longest piece on which that is wide enough
            free = np.zeros(len(q))
            for k in range(first, last + 1):
                near = np.array(everything.query_ball_point(middle[k], size[k].max() + most + 0.2))
                near = near[~np.isin(whose[near], one.cables)]
                room = float(np.linalg.norm(everything.data[near] - middle[k], axis=1).min()) - THROAT - 0.04 if len(near) else 1e9
                free[k] = min(most, room - float(size[k].max()))
            clear = np.concatenate([[0], (free > LEAST).astype(int), [0]])
            begin, stop = np.flatnonzero(np.diff(clear) == 1), np.flatnonzero(np.diff(clear) == -1) - 1
            if len(begin):
                k = int(np.argmax(q[stop] - q[begin]))
                first, last = int(begin[k]), int(stop[k])
                wide = float(free[first:last + 1].min()) if q[last] - q[first] > LONG and last - first > 6 else 0
        if wide:
            part = slice(first, last + 1)
            swell = np.full(last + 1 - first, wide)
            swell[[0, -1]] *= 0.75                                   # a rounded edge
            grid = middle[part, None] + _strap(size[part], side[part], up[part], turn, swell[:, None])
            ends = [grid[0], *grid, grid[-1]]
            grid = np.stack(ends[1:-1])
            count = len(grid)
            rate = float(sum(rates[c] for c in one.cables))
            step = int(np.searchsorted(STEPS, rate, side="right")) if rate > 0 else 0
            window = lambda i, j: (j % 7 == 3) & (i > 1) & (i < count - 3) & (i % 4 != 0)          # noqa: E731, B023  lit panes, four rows of them
            _sheet(heap, "graph-sheath", grid, lambda i, j: ~window(i, j))          # noqa: B023
            _sheet(heap, f"graph-flow-{max(step, 1)}", grid, window)
            _plate(heap, "graph-hull", grid[0], middle[first], -way[first])
            _plate(heap, "graph-hull", grid[-1], middle[last], way[last])
            for c, track in zip(one.cables, one.points.T):
                gone[c].append(tuple(sorted((int(track[first]), int(track[last])))))
            sheaths.append((one.cables, middle[part], float(size[part].mean() + wide)))
        spots = [k for k in np.searchsorted(q, np.arange(0.3, q[-1] - 0.1, APART)) if not (wide and first - 1 <= k <= last + 1)]
        for k in spots:
            _clamp(heap, reach[k], middle[k], way[k], side[k], up[k], turn)
    return gone, sheaths


def _soft_rows(values, over):
    k = np.hanning(2 * over + 3)[1:-1]
    k /= k.sum()
    held = np.pad(values, ((over, over), (0, 0)), mode="edge")
    return np.stack([np.convolve(column, k, mode="valid") for column in held.T], 1)


def _tube(heap, points, rate, row, since, whole):
    """A cable's skin, a ring wherever it has turned or widened enough to be seen, and its paint: a band that winds. The band shows
    line `row` of the graph's light, this piece of the cable from `since` metres on of its `whole`."""
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    r = _radius(length, length[-1])
    way = _unit(np.gradient(points, axis=0))
    turned = np.concatenate([[0], np.cumsum(np.arccos(np.clip((way[1:] * way[:-1]).sum(1), -1, 1)))])
    step = int(np.searchsorted(STEPS, rate, side="right")) if rate > 0 else 0
    pace = turned / 0.16 + np.concatenate([[0], np.cumsum(np.abs(np.diff(np.log(r))))]) / 0.12 + length / (0.35 if step else 2.5)
    pace = np.maximum.accumulate(pace)
    keep = np.unique(np.concatenate([[0], np.searchsorted(pace, np.arange(1, np.ceil(pace[-1]))), [len(points) - 1]]))
    points, r, way, length = points[keep], r[keep], way[keep], length[keep]
    sides = 8
    side = np.zeros_like(points)
    side[0] = _across(way[0])[0]
    for k in range(1, len(points)):
        side[k] = _unit(side[k - 1] - way[k] * (side[k - 1] @ way[k]))
    up = np.cross(way, side)
    turn = 2 * np.pi * np.arange(sides) / sides
    out = np.cos(turn)[None, :, None] * side[:, None] + np.sin(turn)[None, :, None] * up[:, None]
    slope = np.gradient(r, np.maximum.accumulate(length + 1e-9 * np.arange(len(r))))
    lean = _unit(out - np.clip(slope, -2, 2)[:, None, None] * way[:, None])
    ring = points[:, None] + r[:, None, None] * out
    i, j = (k.ravel() for k in np.meshgrid(np.arange(len(points) - 1), np.arange(sides), indexing="ij"))
    # the band: along an idle vein three of its sides, round a busy one a turn in so many rings
    band = (j - i * max(1, step // 2)) % sides < 3 if step else j < 3
    n = (j + 1) % sides
    for name, here in (("graph-tube", ~band), ("graph-paint", band)):
        a, b, c = i[here], j[here], n[here]
        corner = lambda grid: np.stack([grid[a, b], grid[a, c], grid[a + 1, c], grid[a, b], grid[a + 1, c], grid[a + 1, b]], 1)          # noqa: E731
        heap.add(name, corner(ring), corner(lean))
        if name == "graph-paint":
            along = np.stack([length[a], length[a], length[a + 1], length[a], length[a + 1], length[a + 1]], 1).ravel()
            heap.paint.append(np.column_stack([(since + along) / whole, np.full(len(along), row)]))


@lru_cache(maxsize=8)
def _ball(rows):
    """A round ball: corners of its triangles, twice as many round as from pole to pole."""
    t, u = np.linspace(0, np.pi, rows + 1), np.linspace(0, 2 * np.pi, 2 * rows, endpoint=False)
    grid = np.stack([np.sin(t)[:, None] * np.cos(u), np.repeat(np.cos(t)[:, None], 2 * rows, 1), np.sin(t)[:, None] * np.sin(u)], 2)
    i, j = (k.ravel() for k in np.meshgrid(np.arange(rows), np.arange(2 * rows), indexing="ij"))
    n = (j + 1) % (2 * rows)
    first = np.stack([grid[i, j], grid[i, n], grid[i + 1, n]], 1)[i > 0]
    second = np.stack([grid[i, j], grid[i + 1, n], grid[i + 1, j]], 1)[i < rows - 1]
    return np.concatenate([first, second])


def _kept(ends, at, room, lines):
    """`packed`, from the folder PORTAL_GRAPH_KEEP names when the very same was packed before."""
    import hashlib
    import inspect

    folder = os.environ.get("PORTAL_GRAPH_KEEP")
    if not folder:
        return packed(ends, at, room, lines)
    key = hashlib.sha256(inspect.getsource(packed).encode() + inspect.getsource(_radius).encode() + repr((THROAT, FLARE, OPEN, CLEAR, STEP)).encode())
    for part in (ends, at, room, *lines):
        key.update(np.ascontiguousarray(part).tobytes())
    file = os.path.join(folder, f"packed-{key.hexdigest()[:20]}.npz")
    if not os.path.exists(file):
        done, left = packed(ends, at, room, lines)
        np.savez(file, left=left, points=np.concatenate(done))
    kept = np.load(file)
    return np.split(kept["points"], np.cumsum([len(line) for line in lines])[:-1]), kept["left"]


class Station(NamedTuple):
    mesh: dict                                # finish -> (corners, normals)
    at: np.ndarray                            # the rooms' middles and radii
    room: np.ndarray
    lines: list                               # the cables' lines, and how far each is in another
    left: np.ndarray
    sheaths: list
    paint: np.ndarray                         # of each corner of the paint: its place in the graph's light, across and down
    light: list                               # of each line: which cable of the graph it is, or None; and its metres


def build(graph):
    at, room, lines, ends, of = layout(graph)
    lines, left = _kept(ends, at, room, lines)
    rates = graph.rate[of]
    lift = np.array([0.0, LOW - (at[:, 1] - room)[room > 0].min(), 0.0])
    at = at + lift
    heap = _Heap()
    lines = [line + lift for line in lines]
    gone, sheaths = bind(heap, stretches(lines), lines, rates)
    metres = [np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]) for line in lines]
    for row, (line, rate, pieces, far) in enumerate(zip(lines, rates, gone, metres)):
        since = 0
        for a, b in sorted(pieces):           # a tube ends at a sheath's wall, open like at a room's, and goes on behind it
            if a - since > 3:
                _tube(heap, line[since:a + 1], rate, row, far[since], far[-1])
            since = b
        if len(line) - since > 3:
            _tube(heap, line[since:], rate, row, far[since], far[-1])
    if room[-1]:
        _habitat(heap, at[-1], room[-1], float(rates[(ends == len(at) - 1).any(1)].sum()))
    for p, r, busy in zip(at, room, graph.busy):
        if not r:
            continue
        ball = _ball(int(np.clip(14 * np.sqrt(r / ROOM), 12, 28)))
        # a belt of light round its middle, as broad as a run of the table takes long
        share = float(np.clip((np.log10(max(busy, 1e-7)) + 6) / 4, 0.05, 1))
        lit = np.abs(ball[:, :, 1]).max(1) < 0.12 + 0.25 * share
        for name, part in (("graph-hull", ball[~lit]), (f"graph-flow-{1 + min(5, int(6 * share))}", ball[lit])):
            if len(part):
                heap.add(name, p + r * part, part)
    _stars(heap, at[-1], len(lines))
    paint = np.concatenate(heap.paint)
    paint[:, 1] = (paint[:, 1] + 0.5) / (len(lines) + 1)          # the last line only shines
    light = [(graph.cable[e] if len(graph.cable) else None, far[-1]) for e, far in zip(of, metres)]
    return Station({f: tuple(np.concatenate(rows) for rows in zip(*each)) for f, each in heap.items()}, at, room, lines, left, sheaths, paint, light)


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


def _stars(heap, middle, row):
    """The sky: small triangles all round, as bright as a star is, few of them bright."""
    dice = np.random.default_rng(1)
    way = _unit(dice.normal(size=(STARS, 3)))
    bright = np.minimum(1, 0.12 * dice.random(STARS) ** -0.55)
    u = _unit(np.cross(way, _unit(dice.normal(size=(STARS, 3)))))
    v = np.cross(way, u)
    wide = (0.5 + 0.5 * bright)[:, None]
    corners = np.stack([middle + SKY * way + wide * (np.cos(t) * u + np.sin(t) * v) for t in (0, -2 * np.pi / 3, 2 * np.pi / 3)], 1)
    heap.add("graph-paint", corners, np.repeat(-way[:, None], 3, 1))
    heap.paint.append(np.column_stack([np.repeat(bright, 3), np.full(3 * STARS, row)]))


def _habitat(heap, at, r, rate):
    """The great ball in the middle: rings of windows with somebody in, and a belt that shines as much comes and goes."""
    ball = _ball(48)
    height, turn = ball.mean(1)[:, 1], np.arctan2(ball.mean(1)[:, 2], ball.mean(1)[:, 0])
    band = np.floor(np.degrees(np.arcsin(np.clip(height, -1, 1))) / 7.5).astype(int)
    pane = np.floor(turn / (2 * np.pi) * 96).astype(int)
    lit = (band % 3 == 0) & (np.abs(band) < 9) & (pane % 4 != 0)
    step = int(np.searchsorted(STEPS, rate, side="right")) if rate > 0 else 1
    belt = band == 1
    lit &= ~belt
    for name, part in (("graph-sheath", ball[~lit & ~belt]), ("graph-lamp", ball[lit]), (f"graph-flow-{step}", ball[belt])):
        heap.add(name, at + r * part, part)


@lru_cache(maxsize=1)
def built():
    return build(read(os.environ["PORTAL_GRAPH"]))


def views(station):
    """Where the camera in space photographs it from: (name, eye, what it looks at, degrees high)."""
    at, room = station.at, station.room
    middle, big = at[-1], int(np.argmax(room[:-1]))
    out = _unit(at[big] - middle)
    aside = _unit(np.cross(out, (0.0, 1.0, 0.0)))
    yield "station-far", middle + 2.1 * SIZE * _unit(np.array([0.68, -0.22, 0.66])), middle + (0, 0.05 * SIZE, 0), 46
    yield "station-above", middle + 2.0 * SIZE * _unit(np.array([-0.55, 0.62, -0.60])), middle, 48
    yield "station-habitat", middle + 4.6 * max(room[-1], 1) * _unit(np.array([0.5, 0.2, 0.8])), middle, 48
    yield "station-portholes", middle + 1.9 * max(room[-1], 1) * _unit(np.array([-0.7, 0.35, 0.5])), middle, 55
    yield "station-room", at[big] + 5.5 * out + 3.0 * aside, at[big] - 1.5 * out, 45


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    players, placements = (), ()

    def __init__(self, at, products):
        self.at = np.asarray(at, float)

    def seat(self, first_pose):
        return first_pose

    def items(self):
        return iter(())

    def pose_of(self, identity):
        return 0

    def meshes(self):
        for name, (corners, normals) in built().mesh.items():
            yield f"{IDENTITY}/{name}/shell", corners, normals, self.at, "elastomer", finish(name)

    def screens(self):
        """The graph's light, a line a cable. It hangs nowhere: the tubes' paint shows it."""
        return [{"identity": f"{IDENTITY}/light", "center": self.at, "right": (1, 0, 0), "up": (0, 1, 0), "half": (1, 1),
                 "pixels": (GLOW, len(built().light) + 1), "shows": "graph_light"}]

    def shown(self, identity, first_panel=0):
        if identity == f"{IDENTITY}/graph-paint/shell":
            self.panel = first_panel
            return f'panel_paint {first_panel} "{PRODUCT}.corners.u16"\nfar_plane {FAR:g}'

    def solids(self):
        return iter(())

    def records(self, folder, graph, drawn, controls, boxes=()):
        """The light's own row: which cable of the graph each line of its picture is (nodus house/graph_light.cpp)."""
        folder, station = Path(folder), built()
        np.round(np.clip(station.paint, 0, 1) * 65535).astype("<u2").tofile(folder / f"{PRODUCT}.corners.u16")
        cables = [f"{'wire' if cable and cable[0] else 'edge'} {-1 if not cable or cable[0] else cable[1]} {cable[2] if cable else 0} {metres:.3f}"
                  for cable, metres in station.light]
        (folder / f"{PRODUCT}.txt").write_text("\n".join(["nodus graph light 1", f"width {GLOW}", *cables, "still 0 0 1"]) + "\n", encoding="utf-8", newline="\n")
        shots = []
        for title, eye, toward, degrees in views(station):
            place = (*(self.at + eye), *_unit(np.asarray(toward, float) - eye))
            shots.append(f'map_level_shot "{title}" ' + " ".join(f"{v:.6g}" for v in place) + f" {degrees} {PHOTO[0]} {PHOTO[1]} {EXPOSURE}")
        return [f'map_graph_light "{PRODUCT}.txt" {self.panel}', f'map_level_camera "Space camera" {AGAIN}', *shots]
