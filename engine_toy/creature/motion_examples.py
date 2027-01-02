"""Every motion written by hand, worked out on every body that can do it, as examples a network can be taught to copy.

    python -m creature.motion_examples OUT [body ...]        # OUT/<body>.npz and OUT/examples.json

Angles are radians in the order of `anybody.load(file).skeleton.pins`, which is the order the trainer's bodies are in. A cycle is KEYS even
moments; between two of them, mix their angles straight (`at`). They are shapes in time and nothing more: no force, weight or balance went
into them. `examples.json` says how each was checked and what is wrong with it.
"""
from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import anybody, motions as M
from .skeleton import rotation_vector

ENDS = "hand.L", "hand.R", "foot.L", "foot.R"
ANIMALS = Path(__file__).parent/"stock"/"animals"
GROUND = "walk", "walk slowly", "walk backwards"
#: a hold may drift by this share of the leg, a pin may be asked for this much of its drive's speed, and a joint may go this share of the leg under the ground
DRIFT, FAST, DEEP = .05, 1., .03


def _paced(name, pace):
    """The walk at another length of step. It takes as long a cycle, so it is slower over the ground."""
    return replace(M.WALK, identity=name, at=lambda phase, m: M._walk(phase, m, pace), goes=lambda m: (0., 0., pace*M._stride(m)))


def wanted(measures, person):
    """What is asked of a body: everything of a person, and of an animal what its limbs are for."""
    moves = [M.WALK, _paced("walk slowly", .5), _paced("walk backwards", -.5), M.SWIM, M.TREAD, M.LADDER, M.ROPE]
    return moves+[m for m in M.MOTIONS.values() if m.over] if person else moves if measures.four else moves[:3]       # no bird here swims or climbs


def at(angles, phase):
    """The angles at any phase, mixed from the two keys beside it."""
    return M.mix(phase % 1., len(angles))[0] @ angles if len(angles) > 1 else angles[0]


def _places(rig, q, root, turn):
    turns, places = rig.s.forward(q, root, turn)
    return turns, places, np.array([places[rig.bone[e]]+turns[rig.bone[e]] @ rig.tip[e] for e in ENDS])


def _weight(s, turns, places):
    """The centre of weight, each bone's at its own middle."""
    middles = np.asarray(s.middles() if callable(getattr(s, "middles", None)) else getattr(s, "middles", .5*(s.heads+s.tails)), float)
    return (s.masses[:, None]*(places+np.einsum("bij,bj->bi", turns, middles-s.heads))).sum(0)/s.masses.sum()


def record(rig, angles, root, turn, goes, seconds, holds, mine, **told):
    """One example's columns, and what can be said of it."""
    s, n = rig.s, len(angles)
    found = [_places(rig, *row) for row in zip(angles, root, turn)]
    columns = {"angles": angles, "root": root, "turn": turn, "turns": np.array([f[0] for f in found]), "places": np.array([f[1] for f in found]),
               "ends": np.array([f[2] for f in found]), "weight": np.array([_weight(s, f[0], f[1]) for f in found]),
               "holds": holds, "pins": mine, "goes": np.asarray(goes, float), "seconds": np.array(float(seconds))}
    if n > 1:                                           # the speed at a key is the slope through the keys beside it
        columns["rates"] = (np.roll(angles, -1, 0)-np.roll(angles, 1, 0))*n/(2*seconds)
        step = np.abs(np.roll(angles, -1, 0)-angles)*n/seconds
        fast = float((step[:, mine]/s.rate[mine]).max())
        told["fastest pin, of its drive's speed"], told["seconds its drives can follow"] = round(fast, 3), round(float(seconds)*max(1., fast), 3)
        fine, drift, since = 4*n, 0., {}
        for k in range(2*fine):                         # two rounds, between the keys too
            phase = k/fine
            w = M.mix(phase % 1., n)[0]
            u, _, v = np.linalg.svd(np.einsum("k,kij->ij", w, turn))
            ends = _places(rig, w @ angles, w @ root, u @ v)[2]+columns["goes"]*phase
            held = holds[int(math.floor(phase*n+1e-9)) % n] & holds[int(math.ceil(phase*n-1e-9)) % n]
            for e in range(4):
                if not held[e]: since.pop(e, None)
                else: drift = max(drift, float(np.linalg.norm(ends[e]-since.setdefault(e, ends[e]))))
        told["a hold drifts, of the leg"] = round(drift/rig.measures.leg, 4)
    else:
        columns["rates"] = np.zeros_like(angles)
    return columns, told


def written(rig, motion, person):
    b = M.bake(rig, motion)
    m, n = rig.measures, len(b.angles)
    holds = np.array([[e in motion.holds(k/n, m) for e in ENDS] for k in range(n)])
    mine = b.pins if person or m.four else np.setdiff1d(b.pins, rig.pins("hand.L", "hand.R"))      # a bird's wings are not arms: they are left alone
    angles = b.angles.copy()
    if len(mine) < len(b.pins):
        angles[:, np.setdiff1d(b.pins, mine)] = np.clip(0., rig.s.lower, rig.s.upper)[np.setdiff1d(b.pins, mine)]
    miss = b.missed if len(mine) == len(b.pins) or motion.over else b.missed[:, 2:]
    told = {"medium": motion.medium, "laid over": motion.over, "misses by, of the leg": round(float(np.nanmax(miss))/m.leg, 4)}
    return record(rig, angles, b.root, b.turn, motion.goes(m), motion.seconds(m), holds, mine, **told), told["misses by, of the leg"] < M.ABLE


def copied(rig, moments, goes, seconds, holds, medium):
    """Moments given as every bone's turn and the root's place, put onto the pins: each bone as near as its stops let it."""
    s, rows, left, q = rig.s, [], 0., None
    for turns, root in moments:
        q, before = np.zeros(len(s.pins)), q
        turns_found = np.empty_like(turns)
        for i, p in enumerate(s.parent):
            up = turns_found[p] if p >= 0 else np.eye(3)
            target = up.T @ turns[i]
            if p < 0:                                   # the whole body's turn is `turn`, not the root bone's pins
                turns_found[i] = turns[i]; continue
            pins = s.pins_of[i]
            if pins:
                q[pins], off = s.solve_bone(i, target, None if before is None else before[pins])
                left = max(left, off)
            turns_found[i] = up @ s.bone_rotation(i, q)
        rows.append((q, root, turns[s.parent.index(-1)]))
    columns = (np.array([r[i] for r in rows], float) for i in range(3))
    return record(rig, *columns, goes, seconds, holds, np.arange(len(s.pins)), **{"medium": medium, "laid over": False,
                                                                                "a bone is off by, degrees": round(math.degrees(left), 1)})


def cave_bear(rig):
    """The labyrinth's bear as it goes now: prowling, charging, and up on its hind legs."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import labyrinth, labyrinth_stone
    joints, groups, s = labyrinth_stone.bear_joints(), labyrinth_stone.BEAR, rig.s
    of = {name: k for k, group in enumerate(groups) for name in group}
    def moment(**how):
        rows = labyrinth.bear(joints, 0., 0., 0., 0., 0., how.get("step", 0.), how.get("up", 0.), how.get("pace", 0.))
        body = [rows[of[b.name]] if b.name in of else None for b in s.bones]
        turns = []
        for b, row, p in zip(s.bones, body, s.parent):
            turns.append(turns[p] if row is None else np.array([row[:3], row[4:7], row[8:11]]).T)
        trunk = rows[0]
        root = trunk[12:15]+np.array([trunk[:3], trunk[4:7], trunk[8:11]]).T @ (s.heads[s.parent.index(-1)]-joints[0])
        return np.array(turns), root
    out = {}
    for name, pace, metres_s in (("cave bear prowls", 0., labyrinth.PROWL), ("cave bear charges", 1., labyrinth.CHARGE)):
        moments = [moment(step=k/M.KEYS, pace=pace) for k in range(M.KEYS)]
        ends = []
        for turns, root in moments:
            places = np.array([root]*len(s.bones))
            for i, p in enumerate(s.parent):
                if p >= 0: places[i] = places[p]+turns[p] @ (s.heads[i]-s.heads[p])
            ends.append([places[rig.bone[e]]+turns[rig.bone[e]] @ rig.tip[e] for e in ENDS])
        ends = np.array(ends)
        down = ends[..., 1] < ends[..., 1].min(0)+.03*rig.measures.leg
        back = np.roll(ends[..., 2], -1, 0)-ends[..., 2]
        stride = float(-(back*down).sum()/max(down.sum(), 1)*M.KEYS)       # as far as the feet that are down go back: what would not slide
        out[name] = copied(rig, moments, (0., 0., stride), max(stride, 1e-3)/metres_s, down, "ground")
    out["cave bear rears"] = copied(rig, [moment(up=1.)], (0., 0., 0.), 1., np.array([[False, False, True, True]]), "ground")
    return out


def doorway(rig):
    """The person's poses at a portal's door and in its tube."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import portal_travel
    names, out = [bone for bone, _, _ in portal_travel.person().bones], {}
    for name in portal_travel.POSES:
        turns, places = portal_travel.stood(name)
        pick = [names.index(b.name) for b in rig.s.bones]
        tube = name in ("dive", "ride", "pulled", "sledge", "shoot")
        root = pick[rig.s.parent.index(-1)]
        out["portal "+name] = copied(rig, [(turns[pick], places[root])], (0., 0., 0.), 1., np.array([[False, False, not tube, not tube]]), "tube" if tube else "ground")
    return out


def faults(columns, told, leg):
    """What is wrong with an example, in words."""
    out = []
    if told.get("a hold drifts, of the leg", 0) > DRIFT: out.append("feet slide")
    if told.get("fastest pin, of its drive's speed", 0) > FAST: out.append("faster than the joints' drives")
    if told.get("a bone is off by, degrees", 0) > 10: out.append("bends past the joints' stops, so it is only near what was drawn")
    if told["medium"] == "ground" and columns["places"][..., 1].min() < -DEEP*leg: out.append("a joint goes into the ground")
    return out


def body(job):
    out, name = job
    made = anybody.load(ANIMALS/f"{name}.glb")
    s, person = made.skeleton, name == "person"
    rig = M.Rig(s)
    found, refused = {}, {}
    for motion in wanted(rig.measures, person):
        (columns, told), able = written(rig, motion, person)
        if able: found[motion.identity] = columns, told
        else: refused[motion.identity] = f"it stops {told['misses by, of the leg']:.0%} of its leg short"
    if name == "black-bear": found |= cave_bear(rig)
    if person: found |= doorway(rig)
    for columns, told in found.values():
        told["faults"] = faults(columns, told, rig.measures.leg)
    packed = {f"{motion}/{k}": v for motion, (columns, _) in found.items() for k, v in columns.items()}
    np.savez_compressed(out/f"{name}.npz", **{"body/pins": np.array([p.identity for p in s.pins]), "body/bones": np.array([b.name for b in s.bones]), "body/parent": np.array(s.parent),
                        "body/lower": s.lower, "body/upper": s.upper, "body/rate": s.rate, "body/heads": s.heads, "body/masses": s.masses, **packed})
    return name, {"file": f"{name}.npz", "pins": len(s.pins), "stands on four": rig.measures.four, "leg, m": round(rig.measures.leg, 3),
                  "examples": {k: {"moments": len(c["angles"]), "seconds": round(float(c["seconds"]), 3), "goes, m": [round(float(x), 3) for x in c["goes"]], **told} for k, (c, told) in found.items()},
                  "cannot": refused}


def main(out, *names):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    names = names or [f.stem for f in sorted(ANIMALS.glob("*.glb"))]
    table = json.loads((out/"examples.json").read_text()) if (out/"examples.json").exists() else {}
    with ProcessPoolExecutor(min(6, len(names))) as pool:
        for name, told in pool.map(_kept, [(out, n) for n in names]):
            table[name] = told
            print(name, ", ".join(f"{k}{' ('+'; '.join(v['faults'])+')' if v['faults'] else ''}" for k, v in told.get("examples", {}).items()), "| cannot:", told.get("cannot", told), flush=True)
    (out/"examples.json").write_text(json.dumps(table, indent=1))


def _kept(job):
    """A body without the regions a motion needs is told of, not left out in silence."""
    try: return body(job)
    except ValueError as e: return job[1], {"examples": {}, "cannot": str(e)}


if __name__ == "__main__":
    main(*sys.argv[1:])
