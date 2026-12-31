"""Practice: a network drives a creature, and the laws tell it at every moment what they would have done.

    python -m creature.practise general.npz recordings/ person --rounds 4      # weights/balancing/person-nerves.npz

A network that has only watched stands no better than someone who has only watched: its first small mistake takes it somewhere it has
never been. So it drives, more of the time each round, gets into its own kinds of trouble, and learns the way out of them from
the laws, beside what it learned watching. The general weights are where each creature starts; what it ends with is its own.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import nerves, record

HOME = Path(__file__).resolve().parent/"weights"
TROUBLES = "still", "nudged", "shoved", "twice", "still", "nudged", "shoved", "shaking"
#: the effort is what drives: how much more than the other questions it counts here
DRIVES = 4.

_made = {}


def drive(args):
    """One run with the network in charge `heard` of the time's effort; its columns, without the group's empty room."""
    from . import anybody, live, toys
    file, group, weights, heard, trouble, seed = args
    if file not in _made:
        _made[file] = live.Herd([(toys if group == 2 else anybody).load(file)])
    herd = _made[file]
    n = len(herd[0].body.dynamics().pins)
    rows = record.run(herd, herd[0].body, trouble, np.random.default_rng(seed), lambda one: nerves.Mind(one, weights, heard=heard))
    for k in ("joints", "rates", "felt", "effort", "taught", "feet", "pain", "damage"):
        rows[k] = rows[k][:, :n+(k in ("feet", "pain", "damage"))]
    return rows


def louder(weights):
    """The same network, with the effort counting for DRIVES times as much in its lessons."""
    w, at = {k: np.array(v, float) for k, v in weights.items()}, nerves.ASKED_JOINT.index("effort")
    w["scale_joint"][at] /= DRIVES
    w["O"][:, at] *= DRIVES
    return w


def practise(weights, watched, like, file, group, *, rounds=4, runs=32, steps=1500, rate=1e-3, hands=2, seed=0, say=print, keep=None):
    chip, r = nerves.build(), np.random.default_rng(seed)
    w = louder(weights)
    seen = nerves.Recording(watched, like)
    scale = {k[6:]: v for k, v in w.items() if k.startswith("scale_")}
    every, about = [], {k: v for k, v in np.load(watched).items() if k in ("limits", "parent")}
    trainer = nerves.Trainer(chip, {k: v for k, v in w.items() if not k.startswith("scale_")})
    with ProcessPoolExecutor(hands) as pool:
        for k in range(rounds):
            heard = lambda i: 1. if i % 2 else (k+1)/(rounds+1)
            jobs = [(file, group, w, heard(i), TROUBLES[i % len(TROUBLES)], [seed, k, i]) for i in range(runs)]
            new = [x for x in pool.map(drive, jobs) if len(x["time"]) > 20]
            up = [np.mean(x["left"][0] < 0) for x in new]
            for x in new:
                x["run"] = np.full(len(x["time"]), len(every), "i4")
                x["trouble"] = np.zeros(len(x["time"]), "i4")
                every.append(x)
            own = nerves.Recording.of({**{c: np.concatenate([x[c] for x in every]) for c in every[0]}, **about}, seen.name, like)
            lessons, marks = nerves.Lessons([own, own, own, seen], scale), []
            for i in range(steps):
                feeds, y = lessons.batch(r, lambda o: o.usable, creatures=4)
                marks.append(trainer.step(feeds, y, rate*(.02+.98*(1-(k*steps+i)/(rounds*steps)))))
            w = {**trainer.weights(), **{"scale_"+a: b for a, b in scale.items()}}
            say(f"{seen.name}: round {k+1}, stood through {np.mean(up):.0%} of its runs before this lesson; loss {np.mean(marks[:100]):.3f} to {np.mean(marks[-100:]):.3f}")
            if keep:
                Path(keep).parent.mkdir(parents=True, exist_ok=True)
                np.savez(keep, **w)
    return w


def main():
    from . import anybody, live, toys, window
    ask = argparse.ArgumentParser(prog="creature.practise")
    ask.add_argument("general", type=Path)
    ask.add_argument("recordings", type=Path)
    ask.add_argument("who", nargs="+")
    ask.add_argument("--rounds", type=int, default=4)
    ask.add_argument("--runs", type=int, default=32)
    ask.add_argument("--steps", type=int, default=1500)
    ask.add_argument("--hands", type=int, default=2)
    said = ask.parse_args()
    nerves.build(1, learns=False)
    stock = {("house-" if g == 2 else "")+f.stem: (g, f) for _, g, f in window.stock()}
    for who in said.who:
        group, file = stock[who]
        like = nerves.describe(live.Herd([(toys if group == 2 else anybody).load(file)])[0])
        practise(dict(np.load(said.general)), said.recordings/f"{who}.npz", like, file, group, rounds=said.rounds, runs=said.runs, steps=said.steps, hands=said.hands,
                 say=lambda line: print(line, flush=True), keep=HOME/"balancing"/f"{who}-nerves.npz")


if __name__ == "__main__":
    main()
