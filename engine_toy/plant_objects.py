"""Plants as objects: the shape of each kind as segments, and the records its table is laid from.

A segment is a stem and the leaf at its end, each a body of its own that the table (nodus plants.h) scales with its growth and hangs
when it is dry. The law that grows them is plant_law.py; here is only where each segment goes when it is grown, so a vine follows
what it climbs. A kind is a list of Segments, parents before children.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from types import SimpleNamespace

import numpy as np

import connector_bin as cbin
import plant_law
from light_modifiers import _panel
from light_table_parts import _machine

UP = np.array((0., 1., 0.))


@dataclass
class Segment:
    parent: int                 # -1: from the root
    base: np.ndarray            # where its stem starts and ends when it is grown
    tip: np.ndarray
    stem: object                # its two bodies, modelled where they stand
    leaf: object
    droop: np.ndarray           # the level axis its leaf hangs about when it is dry
    vigor: float = 1.
    grown: tuple = (0., 0.)     # how grown its stem and its leaf start


def _unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def _blade(machine, name, foot, along, face, length, width, material, *, fold=.18, heart=0.):
    """A leaf blade in two halves folded along its midrib: from ``foot``, ``along`` it, its upper side to ``face``."""
    along = _unit(along)
    side = _unit(np.cross(along, face))
    up = np.cross(side, along)
    at = lambda u, v, lift=0.: np.asarray(foot) + length * u * along + width * v * side + (lift + fold * abs(v)) * width * up
    for hand in (-1, 1):
        machine.parts.append(_panel(f"{name}_{'lr'[hand > 0]}", at(0., 0.), at(-heart, .36 * hand), at(.42, .5 * hand), at(1., 0., -.12),
                                    material, role="plant"))


def clover(origin=(0., 0., 0.), stalks=5):
    """A clover: stalks from one crown, three leaflets on each."""
    rng, segments = np.random.default_rng(31), []
    for k in range(stalks):
        turn = 2 * np.pi * (k + .3 * rng.uniform(-1, 1)) / stalks
        out = np.array((np.cos(turn), 0., np.sin(turn)))
        high, reach = rng.uniform(.075, .125), rng.uniform(.045, .075)
        base = np.asarray(origin) + .006 * out
        tip = base + reach * out + high * UP
        stem = _machine(f"clover-stalk-{k}", "Clover stalk", "One stalk.")
        stem.parts.append(cbin._tube("stalk", [base, base + .30 * reach * out + .55 * high * UP, tip], .0022, "garden-leaf", sides=5, role="plant"))
        leaf = _machine(f"clover-leaf-{k}", "Clover leaf", "Three leaflets.")
        for j in range(3):
            a = turn + 2 * np.pi * j / 3
            way = np.array((np.cos(a), .18, np.sin(a)))
            _blade(leaf, f"leaflet_{j}", tip, way, UP + .35 * out, .040, .036, "garden-leaf-light" if k % 2 else "garden-leaf")
        segments.append(Segment(-1, base, tip, stem, leaf, np.cross(UP, out), float(rng.uniform(.85, 1.15)), (.7, .6)))
    return segments


def vine(path, *, step=.16, seed=1, grown=.5, leaf=.11, trail=(), stem_radius=.006, name="pothos"):
    """A climbing vine along ``path`` (points it has been trained on), a leaf at every node, alternately to each side.

    ``trail``: (share of the way along, hanging length) of runners that fall free. ``grown``: the share that starts grown."""
    path = np.asarray(path, float)
    rng, segments = np.random.default_rng(seed), []
    lengths = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))

    def runner(points_at, total, parent, start):
        count = max(2, round(total / step))
        for k in range(count):
            a, b = (points_at(total * (k + j) / count) for j in (0, 1))
            index, along = len(segments), _unit(b - a)
            hand = 1 if (k + seed) % 2 else -1
            level = _unit(np.cross(along, UP)) if abs(along[1]) < .95 else _unit((np.cos(2.4 * k + seed), 0., np.sin(2.4 * k + seed)))
            out = _unit(hand * level + .25 * along + rng.uniform(-.25, .25, 3))
            stem = _machine(f"{name}-stem-{seed}-{index}", "Pothos stem", "One internode.")
            bow = (a + b) / 2 + .10 * step * hand * level
            stem.parts.append(cbin._tube("stem", [a, bow, b], stem_radius, "garden-leaf", sides=6, role="plant"))
            blade = _machine(f"{name}-leaf-{seed}-{index}", "Pothos leaf", "One heart-shaped leaf on its stalk.")
            size = leaf * rng.uniform(.75, 1.2)
            end = b + .5 * size * _unit(out + .5 * UP)
            blade.parts.append(cbin._tube("petiole", [b, (b + end) / 2 + .06 * size * UP, end], .35 * stem_radius, "garden-leaf-light", sides=5, role="plant"))
            _blade(blade, "blade", end, out - .55 * UP, UP + .5 * out, size, .82 * size, "garden-leaf-light" if rng.uniform() < .35 else "garden-leaf", heart=.14)
            place = (start + k) / max(1., start + count)
            whole = float(place < grown)
            segments.append(Segment(parent, a, b, stem, blade, _unit(np.cross(UP, out)), float(rng.uniform(.8, 1.2)), (whole, .9 * whole)))
            parent = index
        return count

    along = lambda s: np.array([np.interp(s, lengths, path[:, i]) for i in range(3)])
    main = runner(along, lengths[-1], -1, 0)
    for share, fall in trail:
        node = min(main - 1, int(share * main))
        foot = segments[node].tip
        swing = rng.uniform(-.06, .06, 2)
        runner(lambda s: foot + np.array((swing[0] * np.sin(3 * s), -s, swing[1] * np.sin(3 * s))), fall, node, node)
    return segments


def trained(machine, planting, plants, prefix, **care):
    """The plants' bodies as parts of a machine that stands somewhere: each names its place in the planting (plantings reads it back).

    ``care`` is what records() is told about the planting: its pace, its shade, how it is watered."""
    for p, segments in enumerate(plants):
        for k, s in enumerate(segments):
            for body in ("stem", "leaf"):
                for j, part in enumerate(getattr(s, body).parts):
                    seat = {"planting": planting, "plant": p, "segment": k, "body": body}
                    if j == 0:
                        centre = np.asarray(part.position)
                        seat |= {"parent": s.parent, "base": (s.base - centre).tolist(), "tip": (s.tip - centre).tolist(),
                                 "droop": s.droop.tolist(), "vigor": s.vigor, "grown": list(s.grown), "care": care}
                    machine.parts.append(replace(part, identity=f"{prefix}_{p}.{body}_{k}_{j}", attributes={**part.attributes, "plant_seat": seat}))


def plantings(nodes):
    """The plantings among a scene's nodes, where they stand in it: what the package lays their tables from."""
    found, care = {}, {}
    for node in nodes:
        if seat := node.get("plant_seat"):
            segment = found.setdefault(seat["planting"], {}).setdefault((seat["plant"], seat["segment"]), {"stem": [], "leaf": []})
            segment[seat["body"]].append(node["identity"])
            if "base" in seat and seat["body"] == "stem":
                at = np.asarray(node["reference_position"])
                segment.update({"parent": seat["parent"], "droop": seat["droop"], "vigor": seat["vigor"], "grown": seat["grown"],
                            "base": (at + seat["base"]).tolist(), "tip": (at + seat["tip"]).tolist()})
                care[seat["planting"]] = seat["care"]
    return [{"owner": owner, "care": care[owner], "plants": [[segments[p, k] for p, k in sorted(segments) if p == plant] for plant in sorted({p for p, _ in segments})]}
            for owner, segments in found.items()]


def law_record(product, base=None):
    """The compiled law (plant_law.compile_law's folder, or its copy in a package) as the build reads it."""
    from pathlib import Path

    manifest = json.loads((Path(product) / "plant-law-product.json").read_text(encoding="utf-8"))
    if manifest["lanes"] != plant_law.LANES:
        raise ValueError("The plant law was compiled for other lanes")
    library = (Path(product) / manifest["library"]).resolve()
    words = [json.dumps((library.relative_to(Path(base).resolve()) if base else library).as_posix()), json.dumps(manifest["entry"]), len(manifest["inputs"]), len(manifest["outputs"]),
             *map(json.dumps, (*manifest["inputs"], *manifest["outputs"]))]
    return "map_plant_law " + " ".join(map(str, words))


def records(owner, plants, poses, *, interval=.5, days_per_second=.01, shade=0., tended=0., stock="", world=0, grown=0., least=0.,
            buried=0., yard=(0., 0.), origin=(0., 0., 0.)):
    """The planting ``owner``: plants as (agent or -1, segments); ``poses(plant, segment, "stem" | "leaf")`` gives each body's pose."""
    number = lambda values: " ".join(f"{float(v):.9g}" for v in values)
    name = json.dumps(owner)
    yield (f"map_plants {name} {number((interval, days_per_second, shade, tended))} {json.dumps(stock)} {world} "
           f"{number((grown, least, buried, *yard, *origin))}")
    for p, (agent, segments) in enumerate(plants):
        for k, s in enumerate(segments):
            s = SimpleNamespace(**s) if isinstance(s, dict) else s
            yield (f"map_plant_segment {name} {p} {agent} {s.parent} {poses(p, k, 'stem')} {poses(p, k, 'leaf')} "
                   f"{number((*s.base, *s.tip, *s.droop, s.vigor, *s.grown))}")
