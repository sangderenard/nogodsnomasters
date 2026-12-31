"""Past its teacher: many slightly different versions of a network meet the same shove, and what the best of them did is the lesson.

    python -m creature.winners weights/balancing/person-nerves.npz recordings/ person --rounds 6

No law says what is right here. A try is better for staying up longer, then for hurting less (sharpest and added up, each beside what
that shove did to the network as it was), and it is a lesson only if it beat the network as it was. Each version is the network with
its last two layers nudged at random, so a try is one steady way of moving and not a shiver.

The shoves it is judged on at the end are never practised. A round that does worse on them is not kept.
"""
from __future__ import annotations

import argparse
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import nerves, practise, record

#: layers nudged, by how much of their own size; ticks before the shove and after it
NUDGED, NUDGE, STILL, AFTER = ("W2", "W3", "O"), .12, 48, 720
#: a try must beat the network as it was by this much
BETTER = .03

_made = {}


def nudged(weights, seed):
    if seed is None:
        return weights
    r = np.random.default_rng(seed)
    return {k: v+NUDGE*np.sqrt((v**2).mean())*r.normal(size=v.shape) if k in NUDGED else v for k, v in weights.items()}


def attempt(args):
    """One shove met by one version: (share of the time it stayed up, damage by kind, worst by kind, its rows). `weights` None: the laws."""
    from . import anybody, live, toys
    file, group, weights, seed, speed, way = args
    if file not in _made:
        _made[file] = live.Herd([(toys if group == 2 else anybody).load(file)])
    herd = _made[file]
    one = live.Live(herd, herd[0].body)
    n = len(one.body.dynamics().pins)
    if weights is not None:
        one.mind = nerves.Mind(one, nudged(weights, seed))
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


def train(weights, watched, like, file, group, *, hardest=1., rounds=6, each=12, tries=7, steps=700, rate=4e-4, hands=2, seed=0, say=print, keep=None):
    chip, r, job = nerves.build(), np.random.default_rng(seed), (file, group)
    seen = nerves.Recording(watched, like)
    about = {k: v for k, v in np.load(watched).items() if k in ("limits", "parent")}
    w = {k: np.array(v, float) for k, v in weights.items()}
    scale = {k[6:]: v for k, v in w.items() if k.startswith("scale_")}
    shoves = lambda r, count: [(.1+(hardest-.1)*(k+r.random())/count, 2*math.pi*(j+r.random())/count) for k, j in zip(range(count), r.permutation(count))]
    test, last = shoves(np.random.default_rng(99), 24), shoves(np.random.default_rng(7), 32)
    lessons = []
    with ProcessPoolExecutor(hands) as pool:
        first = judge(pool, job, w, test)
        mark = lambda ran, base: float(np.mean([merit(a, b) for a, b in zip(ran, base)]))
        best = mark(first, first), w
        say(f"{seen.name}: up {np.mean([x[0] for x in first]):.1%} of the time to begin with")
        for k in range(rounds):
            pushes = shoves(r, each)
            jobs = [(*job, best[1], None if t == 0 else [seed, k, i, t], *p) for i, p in enumerate(pushes) for t in range(tries+1)]
            ran, won = list(pool.map(attempt, jobs)), 0
            for i in range(each):
                group_ = ran[i*(tries+1):(i+1)*(tries+1)]
                merits = [merit(x, group_[0]) for x in group_]
                top = int(np.argmax(merits))
                better = top > 0 and merits[top] > merits[0]+BETTER
                won += better
                rows = group_[top if better else 0][3]
                if rows is not None:
                    rows["taught"] = rows["effort"]                              # what the best of them did is what was right
                    lessons.append({**rows, "run": np.full(len(rows["joints"]), len(lessons), "i4"), "trouble": np.zeros(len(rows["joints"]), "i4")})
            own = nerves.Recording.of({**{c: np.concatenate([x[c] for x in lessons]) for c in lessons[0]}, **about}, seen.name, like)
            book = nerves.Lessons([own], scale)
            trainer = nerves.Trainer(chip, {a: b for a, b in best[1].items() if not a.startswith("scale_")})
            for i in range(steps):
                feeds, y = book.batch(r, lambda o: o.usable, creatures=1)
                trainer.step(feeds, y, rate*(1-.95*i/steps))
            now = {**trainer.weights(), **{"scale_"+a: b for a, b in scale.items()}}
            ran = judge(pool, job, now, test)
            got = mark(ran, first)
            say(f"{seen.name}: round {k+1}, {won} of {each} shoves won by a new way; then up {np.mean([x[0] for x in ran]):.1%}, merit {got:.3f} against {best[0]:.3f}{', kept' if got > best[0] else ''}")
            if got > best[0]:
                best = got, now
                if keep:
                    Path(keep).parent.mkdir(parents=True, exist_ok=True)
                    np.savez(keep, **now)
        for name, who in (("laws", None), ("before", w), ("now", best[1])):
            ran = judge(pool, job, who, last)
            say(f"{seen.name}: on 32 fresh shoves, {name}: up {np.mean([x[0] for x in ran]):.1%}, never down {sum(x[0] == 1 for x in ran)}, damage {np.mean([x[1] for x in ran], 0).round(2).tolist()}, worst {np.mean([x[2] for x in ran], 0).round(2).tolist()}")
    return best[1]


def main():
    from . import anybody, live, toys, window
    ask = argparse.ArgumentParser(prog="creature.winners")
    ask.add_argument("weights", type=Path)
    ask.add_argument("recordings", type=Path)
    ask.add_argument("who")
    ask.add_argument("--hardest", type=float, default=1.)
    ask.add_argument("--rounds", type=int, default=6)
    ask.add_argument("--hands", type=int, default=2)
    said = ask.parse_args()
    group, file = {("house-" if g == 2 else "")+f.stem: (g, f) for _, g, f in window.stock()}[said.who]
    like = nerves.describe(live.Herd([(toys if group == 2 else anybody).load(file)])[0])
    train(dict(np.load(said.weights)), said.recordings/f"{said.who}.npz", like, file, group, hardest=said.hardest, rounds=said.rounds, hands=said.hands,
          say=lambda line: print(line, flush=True), keep=practise.HOME/"balancing"/f"{said.who}-winners.npz")


if __name__ == "__main__":
    main()
