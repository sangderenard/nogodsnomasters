"""Past its teacher: slightly different versions of a network meet the same shoves, and it moves toward the ones that did better.

    python -m creature.winners weights/balancing/person-nerves.npz person --rounds 12

No law says what is right here. A version is better for staying up longer, then for hurting less (sharpest and added up, each beside
what that shove did to the network it started as). Versions come in pairs, one the mirror of the other, that differ only in how
what a joint knows becomes effort: one steady way of moving each, and not a shiver.

Teaching the network to copy the winners' movements instead was tried first. It forgot its balance faster than it learned theirs.

A round is kept only if it does better on shoves that are never practised, and the last word is on others still.
"""
from __future__ import annotations

import argparse
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import nerves, practise, record

#: how big a nudge is, and a step (of the size of what is nudged); ticks before the shove and after it
NUDGE, STEP, STILL, AFTER = .15, .1, 48, 720
EFFORT = nerves.ASKED_JOINT.index("effort")

_made = {}


def nudged(weights, by):
    """The network with what each thing a joint knows is worth to its effort changed by `by`."""
    if by is None:
        return weights
    out = weights["O"].copy()
    out[:, EFFORT] += by
    return {**weights, "O": out}


def attempt(args):
    """One shove met by one version: (share of the time it stayed up, damage by kind, worst by kind, its rows). `weights` None: the laws."""
    from . import anybody, live, toys
    file, group, weights, by, speed, way = args
    if file not in _made:
        _made[file] = live.Herd([(toys if group == 2 else anybody).load(file)])
    herd = _made[file]
    one = live.Live(herd, herd[0].body)
    n = len(one.body.dynamics().pins)
    if weights is not None:
        one.mind = nerves.Mind(one, nudged(weights, by))
    v, was, rows, up = speed*one.tall**.5, [], [], AFTER
    for i in range(STILL+AFTER):
        if i == STILL:
            one.pain.clear()
            one.shove(v*math.sin(way), v*math.cos(way))
        one.tick()
        if not np.isfinite(one.spans["q"]).all():
            return 0., np.full(4, 1e6), np.full(4, 1e6), None
        if up == AFTER and i > STILL and one.spans["being"][4] < .85:
            up = i-STILL
        if i % record.EVERY == record.EVERY-1:
            rows.append({k: np.array(x, "f4") for k, x in record.sample(one, was).items()})
    rows = {k: np.stack([r[k] for r in rows]) for k in rows[0]}
    for k in ("joints", "rates", "felt", "effort", "taught", "feet", "pain", "damage"):
        rows[k] = rows[k][:, :n+(k in ("feet", "pain", "damage"))]
    return up/AFTER, one.pain.damage.sum(0), np.sort(one.pain.worst, 0)[-3:].mean(0), rows


def merit(ran, plain):
    """More is better: the share of the time it stayed up, less a tenth of how much it hurt beside `plain` (1 is as much)."""
    hurt = np.mean([np.minimum(ran[k]/np.maximum(plain[k], 1e-2), 5.) for k in (1, 2)])
    return ran[0]-.1*hurt


def judge(pool, job, weights, pushes):
    ran = list(pool.map(attempt, [(*job, weights, None, *p) for p in pushes]))
    return [r[:3] for r in ran]



def train(weights, name, file, group, *, hardest=1., rounds=12, pairs=8, each=8, hands=2, seed=0, say=print, keep=None):
    r, job = np.random.default_rng(seed), (file, group)
    w = {k: np.array(v, float) for k, v in weights.items()}
    size = np.sqrt((w["O"][:, EFFORT]**2).mean())
    by, slow, wide = np.zeros(len(w["O"])), 0., 0.
    shoves = lambda r, count: [(.1+(hardest-.1)*(k+r.random())/count, 2*math.pi*(j+r.random())/count) for k, j in zip(range(count), r.permutation(count))]
    test, last = shoves(np.random.default_rng(99), 24), shoves(np.random.default_rng(7), 32)
    mark = lambda ran, base: float(np.mean([merit(a, b) for a, b in zip(ran, base)]))
    with ProcessPoolExecutor(hands) as pool:
        first = judge(pool, job, w, test)
        best = mark(first, first), by
        say(f"{name}: up {np.mean([x[0] for x in first]):.1%} of the time to begin with, merit {best[0]:.3f}")
        for k in range(1, rounds+1):
            pushes, tries = shoves(r, each), r.normal(size=(pairs, len(by)))
            sets = [None, *(by+NUDGE*size*t for t in tries), *(by-NUDGE*size*t for t in tries)]
            ran = [x[:3] for x in pool.map(attempt, [(*job, w, s, *p) for s in sets for p in pushes])]
            ran = [ran[i:i+each] for i in range(0, len(ran), each)]
            marks = np.array([mark(x, ran[0]) for x in ran[1:]])
            slope = ((marks[:pairs]-marks[pairs:])[:, None]*tries).mean(0)
            slow, wide = .7*slow+.3*slope, .9*wide+.1*(slope**2).mean()
            by = by+STEP*size*(slow/(1-.7**k))/(np.sqrt(wide/(1-.9**k))+1e-9)*(1-.7*k/rounds)
            now = judge(pool, job, nudged(w, by), test)
            got = mark(now, first)
            say(f"{name}: round {k}, versions from {marks.min():.3f} to {marks.max():.3f}; now up {np.mean([x[0] for x in now]):.1%}, merit {got:.3f}{', kept' if got > best[0] else ''}")
            if got > best[0]:
                best = got, by.copy()
                if keep:
                    Path(keep).parent.mkdir(parents=True, exist_ok=True)
                    np.savez(keep, **nudged(w, by))
        for said, who in (("the laws", None), ("before", w), ("now", nudged(w, best[1]))):
            ran = judge(pool, job, who, last)
            say(f"{name}: on 32 fresh shoves, {said}: up {np.mean([x[0] for x in ran]):.1%}, never down {sum(x[0] == 1 for x in ran)}, damage {np.mean([x[1] for x in ran], 0).round(2).tolist()}, worst {np.mean([x[2] for x in ran], 0).round(2).tolist()}")
    return nudged(w, best[1])


def main():
    from . import window
    ask = argparse.ArgumentParser(prog="creature.winners")
    ask.add_argument("weights", type=Path)
    ask.add_argument("who")
    ask.add_argument("--hardest", type=float, default=1.)
    ask.add_argument("--rounds", type=int, default=12)
    ask.add_argument("--hands", type=int, default=2)
    said = ask.parse_args()
    group, file = {("house-" if g == 2 else "")+f.stem: (g, f) for _, g, f in window.stock()}[said.who]
    train(dict(np.load(said.weights)), said.who, file, group, hardest=said.hardest, rounds=said.rounds, hands=said.hands,
          say=lambda line: print(line, flush=True), keep=practise.HOME/"balancing"/f"{said.who}-winners.npz")


if __name__ == "__main__":
    main()
