"""Evolving a creature's strengths on what hurts: how hard each law speaks at its legs, its trunk and its other limbs, and how it steps.

    python -m creature.evolve falling hen --rounds 40         # weights/falling/hen.npz
    python -m creature.evolve balancing hen

These are parameters, not anything a network says: they are set by training and stay as they are while it runs. A set of them goes with
a skill and a creature. `falling` is judged by pain alone, from the shove until it lies still; `balancing` also by how long it was down.

Pain is counted twice: how sharp the worst of each kind was, and all the damage that added up. Each is measured against what the same
two dozen shoves do to the creature as it was built, easy and hard together, so that no kind of pain needs a price put on it: 1 is as it was, less is better.

A round tries pairs of small changes, one the mirror of the other, on the same shoves, and moves toward what hurt less.
"""
from __future__ import annotations

import argparse
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HOME = Path(__file__).resolve().parent/"weights"
#: how hard the shoves of each skill are (m/s for a weight 1 m up), and what being down for the whole of a run costs, in pain as built
SHOVES = {"falling": (.7, 1.4), "balancing": (.15, .8)}
DOWN = {"falling": 0., "balancing": 3.}
#: a run: ticks before the shove, and after it
STILL, AFTER = 40, 960
PLACES = "legs", "trunk", "limbs"
STRENGTHS = "steps", "shifts", "crouches", "braces", "lets go"
#: the size of a change tried, and of a step taken (in logarithms)
TRIES, MOVES = .2, .12


def places(one):
    """Which of PLACES each pin is in: (3, pins). A creature whose trunk is one piece has no pins there."""
    legs, d = one.spans["leg_of"] > 0, one.body.dynamics()
    trunk = np.zeros(len(legs), bool)
    trunk[:len(d.pins)] = one.spans["trunk"][d.skeleton_body] > 0
    trunk &= ~legs
    return np.array([legs, trunk, ~legs & ~trunk])


def names():
    from . import aware, live
    knobs = [f"{urge} {k}" for urge, table in (("catch", aware.CATCH), ("shift", aware.SHIFT)) for k, v in zip(aware.KNOBS, table) if v]
    return [*STRENGTHS, *(f"{law} {place}" for law in live.LAWS for place in PLACES), "swing cost", *knobs, *(f"leap {k}" for k in aware.LEAP)]


def wear(one, changes):
    """Lay a set of changes (logarithms of what each strength is multiplied by) on a creature."""
    from . import aware, counterweight, live
    by = {k: math.exp(min(max(v, -3.), 2.)) for k, v in zip(names(), changes)}
    step = one.stepping
    step.strength = min(by["steps"], 1.)
    step.shifts = min(by["shifts"], 1.)
    one.crouch.strength, one.ease.core, one.spans["adrift"][0] = min(by["crouches"], 1.5), .5*by["braces"], min(.3*by["lets go"], 1.)
    one.swing.k["cost"][:] = counterweight.COST*by["swing cost"]
    where = places(one)
    for law in live.LAWS:
        one.scale[law][:] = sum(by[f"{law} {place}"]*w for place, w in zip(PLACES, where))
    for urge, table, base in (("catch", step.k, aware.CATCH), ("shift", step.shift, aware.SHIFT)):
        for k, v in zip(aware.KNOBS, base):
            if v:
                table[k][:] = v*by[f"{urge} {k}"]
    for k, i in aware.LEAPS.items():
        one.spans["leap"][i] = aware.LEAP[k]*by[f"leap {k}"]


def suffer(one, speed, way):
    """One shove and what came of it: (damage by kind, worst by kind, share of the time it was down)."""
    for _ in range(STILL):
        one.tick()
    one.pain.clear()
    v = speed*one.tall**.5
    one.shove(v*math.sin(way), v*math.cos(way))
    down = 0
    for _ in range(AFTER):
        one.tick()
        down += one.spans["turn"][4] < .5 or one.spans["being"][4] < .5
    if not np.isfinite(one.spans["q"]).all():
        return None
    p = one.pain
    return p.damage.sum(0), np.sort(p.worst, 0)[-3:].mean(0), down/AFTER


_herds = {}


def _job(args):
    file, group, changes, speed, way = args
    from . import anybody, live, toys
    if file not in _herds:
        _herds.clear()
        _herds[file] = live.Herd([(toys if group == 2 else anybody).load(file)])
    herd = _herds[file]
    one = live.Live(herd, herd[0].body)
    if changes is not None:
        wear(one, changes)
    return suffer(one, speed, way)


def score(ran, plain, skill):
    """How much a set of runs hurt, `plain` being the runs as built it is measured against. Those need hard shoves among them: a creature
    that only met easy ones was never knocked, and any knock at all is endless beside that."""
    if any(r is None for r in ran):
        return 10.
    part = lambda k, runs: np.mean([r[k] for r in runs], 0)
    pain = np.mean([part(k, ran)/np.maximum(part(k, plain), 1e-6) for k in (0, 1)])
    return float(pain+DOWN[skill]*np.mean([r[2] for r in ran]))


def shoves(r, count, skill):
    """Hardness and direction, spread evenly and then jittered, so that no round is only easy ones."""
    low, high = SHOVES[skill]
    return [(low+(high-low)*(k+r.random())/count, 2*math.pi*(j+r.random())/count) for k, j in zip(range(count), r.permutation(count))]


def evolve(name, group, file, skill, rounds=40, pairs=6, each=6, hands=3, seed=0, say=print):
    r, n = np.random.default_rng(seed), len(names())
    at, m, s = np.zeros(n), np.zeros(n), np.zeros(n)
    with ProcessPoolExecutor(hands) as pool:
        run = lambda sets, pushes: (lambda out: [out[i:i+len(pushes)] for i in range(0, len(out), len(pushes))])(list(pool.map(_job, [(file, group, c, *p) for c in sets for p in pushes])))
        test = shoves(np.random.default_rng(99), 24, skill)              # never trained on
        quiet = np.array([-3. if k in STRENGTHS else 0. for k in names()])           # all but as built
        plain, *first = run([None, at, quiet], test)
        best = min(((score(x, plain, skill), a) for x, a in zip(first, (at, quiet))), key=lambda x: x[0])
        at = best[1].copy()
        say(f"{name} {skill}: as built {score(plain, plain, skill):.3f}, with every law on {score(first[0], plain, skill):.3f}, starting from {best[0]:.3f}")
        for k in range(1, rounds+1):
            pushes, tries = shoves(r, each, skill), r.normal(size=(pairs, n))
            ran = run([*(at+TRIES*t for t in tries), *(at-TRIES*t for t in tries)], pushes)
            marks = np.array([score(x, plain, skill) for x in ran])
            slope = ((marks[:pairs]-marks[pairs:])[:, None]*tries).mean(0)/(2*TRIES)
            m, s = .8*m+.2*slope, .95*s+.05*slope**2
            at = np.clip(at-MOVES*(m/(1-.8**k))/(np.sqrt(s/(1-.95**k))+1e-6)*(1-.7*k/rounds), -3., 2.)
            if k % 10 == 0 or k == rounds:
                mark = score(run([at], test)[0], plain, skill)
                best = min(best, (mark, at.copy()), key=lambda x: x[0])
                say(f"{name} {skill}: round {k}, {mark:.3f} on shoves it never met")
        final = run([best[1]], shoves(np.random.default_rng(7), 24, skill))[0]          # nor chosen by
        there = run([None], shoves(np.random.default_rng(7), 24, skill))[0]
    out = {"names": np.array(names()), "changes": best[1], "score": score(final, there, skill), "built": score(there, there, skill),
           "damage": np.mean([x[0] for x in final], 0), "damage_built": np.mean([x[0] for x in there], 0), "worst": np.mean([x[1] for x in final], 0), "worst_built": np.mean([x[1] for x in there], 0),
           "down": np.mean([x[2] for x in final]), "down_built": np.mean([x[2] for x in there])}
    if out["score"] >= out["built"]:
        say(f"{name} {skill}: nothing kept, {out['score']:.3f} is no better than {out['built']:.3f} as built, on 24 fresh shoves")
        return out
    (HOME/skill).mkdir(parents=True, exist_ok=True)
    np.savez(HOME/skill/f"{'house-' if group == 2 else ''}{Path(file).stem}.npz", **out)
    say(f"{name} {skill}: kept. As built {out['built']:.3f}, now {out['score']:.3f} on 24 fresh shoves; down {out['down_built']:.0%} of the time, now {out['down']:.0%}")
    return out


def load(one, skill, name):
    """Lay a kept set on a creature. False when there is none."""
    file = HOME/skill/f"{name}.npz"
    if not file.is_file():
        return False
    kept = np.load(file)
    by = dict(zip(kept["names"].tolist(), kept["changes"]))
    wear(one, [by.get(k, 0.) for k in names()])
    return True


def main():
    from . import window
    ask = argparse.ArgumentParser(prog="creature.evolve")
    ask.add_argument("skill", choices=sorted(SHOVES))
    ask.add_argument("who", nargs="*")
    ask.add_argument("--rounds", type=int, default=40)
    ask.add_argument("--hands", type=int, default=3)
    said = ask.parse_args()
    for name, group, file in window.stock():
        if not said.who or file.stem in said.who:
            evolve(name, group, file, said.skill, said.rounds, hands=said.hands, say=lambda line: print(line, flush=True))


if __name__ == "__main__":
    main()
