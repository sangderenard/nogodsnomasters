"""Floor-edge audit of the house walk map: every floor edge ends at more floor, a wall or a rail, never open air.

The walker (Nodus `walk_world.cpp`) is a point with a radius. It is held up while its centre is over a walk surface
within a step of its feet, and it is stopped sideways only by a collision box that overlaps its body's height; a box
whose top is within a step is climbed instead. So a floor edge with neither more floor nor a tall enough box beyond
it is a place the walker steps off and falls from, to whatever is below or to the bottom of the world.

`open_floor_edges(walk)` walks across every edge of every walk surface of `house_walk.house_walk`'s map (room
floors, stair treads, terrain surfaces), from INSIDE m inside the edge to OUT m beyond it, every SPACING m along it,
and returns the edges it could cross, grouped by surface edge. A crossing is closed by:

  floor   another walk surface BESIDE m beyond the edge, within one step up or one riser down
  wall    collision boxes on the way that stand from within a step of the floor to at least RAIL above it
  bound   the plan's own limit: the walker is clamped to the world's extent (`WalkWorld::walk`)

What it does not know: a door or gate is taken in the pose the map was made with, the pond's ground and the dig
banks are other machines' surfaces (their edges are listed, under their own place names), and a gap narrower than
the walker's stride is still a gap to a walker who stops on it.

Run it from this folder:  python house_floor_edges.py [report.json]
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np

STEP = .202        # walk_world.h WalkWorld::step_height
RADIUS = .25       # walk_world.h WalkWorld::radius
BODY = 1.9         # the walker's standing height (eye 1.65 + radius)
RISER = .21        # the most a walker steps down without it being a drop
RAIL = .90         # a guard's least height above the floor it guards
INSIDE, OUT, BESIDE, SPACING = .30, .30, .04, .25


def _surfaces(walk):
    for place, items in walk["floor_surfaces"].items():
        for surface in items:
            yield place, surface["part"], np.asarray(surface["polygon_m"], float)
    for link in walk["connections"]:
        if link["kind"] == "stair":
            for surface in link["treads"]:
                yield link["id"], surface["part"], np.asarray(surface["polygon_m"], float)
    for surface in walk.get("terrain_surfaces", ()):
        yield "terrain", surface["part"], np.asarray(surface["polygon_m"], float)


def open_floor_edges(walk):
    """The floor edges a walker can cross into open air: one record per surface edge, the deepest drop first.

    Each record: place, part, edge (0..3), samples, from/to (the crossing points' ends, m), drop_m (least, most),
    guard_m (the heights of what stands there short of a rail; None where nothing does) and lands (whether another
    walk surface is below: False means only a box top or the world's bottom stops the fall).
    """
    surfaces = list(_surfaces(walk))
    low, high = [], []
    for box in walk["collision_boxes"]:
        centre = np.asarray(box["center_m"], float)
        extent = np.abs(np.asarray(box["axes"], float).T) @ np.asarray(box["half_extent_m"], float)
        low.append(centre - extent)
        high.append(centre + extent)
    low, high = np.asarray(low), np.asarray(high)
    tops = np.array([polygon[:, 1].mean() for _, _, polygon in surfaces])
    origins = np.array([polygon[0] for _, _, polygon in surfaces])
    side_a = np.array([polygon[1] - polygon[0] for _, _, polygon in surfaces])
    side_b = np.array([polygon[3] - polygon[0] for _, _, polygon in surfaces])
    every = np.concatenate([polygon for _, _, polygon in surfaces])
    plan_low, plan_high = every.min(axis=0), every.max(axis=0)
    bottom = min(float(low[:, 1].min()), float(tops.min()))

    def under(point):
        delta = point - origins
        s = np.einsum("ij,ij->i", delta, side_a) / np.einsum("ij,ij->i", side_a, side_a)
        t = np.einsum("ij,ij->i", delta, side_b) / np.einsum("ij,ij->i", side_b, side_b)
        return tops[(s >= -1e-6) & (s <= 1 + 1e-6) & (t >= -1e-6) & (t <= 1 + 1e-6)]

    def guard(start, end, floor):
        """How high the boxes met on the way stand above the floor, stacked from within a step of it; None for none."""
        travel = end - start
        enter, leave = np.zeros(len(low)), np.ones(len(low))
        for axis in (0, 2):
            a, b = low[:, axis] - RADIUS - start[axis], high[:, axis] + RADIUS - start[axis]
            if abs(travel[axis]) < 1e-9:
                miss = (a > 0) | (b < 0)
                enter, leave = np.where(miss, 2., enter), np.where(miss, -1., leave)
            else:
                u, v = a / travel[axis], b / travel[axis]
                enter, leave = np.maximum(enter, np.minimum(u, v)), np.minimum(leave, np.maximum(u, v))
        met = (enter <= leave) & (high[:, 1] > floor + STEP + 1e-6) & (low[:, 1] < floor + BODY)
        if not met.any():
            return None
        reach = floor + STEP
        for a, b in sorted(zip(low[met, 1].tolist(), high[met, 1].tolist())):
            if a <= reach + 1e-6:
                reach = max(reach, b)
        return reach - floor

    found = defaultdict(list)
    for place, part, polygon in surfaces:
        floor = float(polygon[:, 1].mean())
        middle = polygon.mean(axis=0)
        for edge in range(4):
            a, b = polygon[edge], polygon[(edge + 1) % 4]
            along = b - a
            length = float(np.linalg.norm(along))
            if length < 1e-6:
                continue
            normal = np.cross(along / length, [0., 1., 0.])
            if normal @ ((a + b) / 2 - middle) < 0:
                normal = -normal
            count = max(1, int(length / SPACING))
            for i in range(count):
                at = a + along * ((i + .5) / count)
                beside = under(at + normal * BESIDE)
                if ((beside <= floor + STEP + 1e-6) & (beside >= floor - RISER)).any():
                    continue
                end = at + normal * OUT
                if not (plan_low[0] + RADIUS <= end[0] <= plan_high[0] - RADIUS
                        and plan_low[2] + RADIUS <= end[2] <= plan_high[2] - RADIUS):
                    continue
                stands = guard(at - normal * INSIDE, end, floor)
                if stands is not None and stands >= RAIL - 1e-6:
                    continue
                below = under(end)
                below = below[below < floor - RISER]
                found[place, part, edge].append((end, floor - (float(below.max()) if below.size else bottom),
                                                 stands, bool(below.size)))
    records = []
    for (place, part, edge), crossings in found.items():
        drops = [drop for _, drop, _, _ in crossings]
        records.append({"place": place, "part": part, "edge": edge, "samples": len(crossings),
                        "from": np.round(crossings[0][0], 3).tolist(), "to": np.round(crossings[-1][0], 3).tolist(),
                        "drop_m": [round(min(drops), 3), round(max(drops), 3)],
                        "guard_m": sorted({None if g is None else round(g, 3) for _, _, g, _ in crossings},
                                          key=lambda g: -1. if g is None else g),
                        "lands": sorted({lands for _, _, _, lands in crossings})})
    return sorted(records, key=lambda record: -record["drop_m"][1])


def by_place(records):
    """{place: (edges, samples, deepest drop)}, the deepest first."""
    places = defaultdict(lambda: [0, 0, 0.])
    for record in records:
        entry = places[record["place"]]
        entry[0] += 1
        entry[1] += record["samples"]
        entry[2] = max(entry[2], record["drop_m"][1])
    return dict(sorted(((place, tuple(entry)) for place, entry in places.items()), key=lambda item: -item[1][2]))


if __name__ == "__main__":
    from building_parts import studio_cutaway
    from house_walk import house_walk

    edges = open_floor_edges(house_walk(studio_cutaway().document))
    for place, (count, samples, drop) in by_place(edges).items():
        print(f"{place:28s} {count:3d} edges {samples:4d} crossings, drop to {drop:.2f} m")
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as out:
            json.dump(edges, out, indent=1)
