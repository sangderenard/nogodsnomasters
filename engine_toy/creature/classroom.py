"""The cave animals' lessons, one short try at a time, for as long as anybody lets them.

    python -m creature.classroom black-bear --turns 200

The order is the one the creatures were always meant to learn in: what movement feels like (nerves-general, from recordings), then
balancing, then falling without getting hurt, then getting up, then walking. A skill is opened when the one before it goes well enough
(`OPENS`), and what is open is practised in turn. Getting somewhere is worth something from the very first try, so an animal that
topples forward onto its next foot is already paid for the metre.

A turn is one try of one version of the network on a stretch of labyrinth (`way`): mostly level, then up or down its stairs. Versions
come in mirrored pairs that differ only in how the heads turn what a joint knows into effort; the better of a pair pulls the network its
way, each head as much as the judge thought it relevant while it ran (`school`). Nothing else says what is right.

A turn knows all it needs from the state, which is plain arrays: a table can take one whenever its clock comes round, stop, and go on.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

from . import nerves, record, school

#: ticks before anything happens to it, and after
STILL, AFTER = 48, 720
#: how big a nudge is and how far a step goes, of the size of what is nudged; mirrored pairs to a step
NUDGE, STEP, PAIRS = .15, .1, 4
#: what a skill must come to, on average over its last tries, for the next one to open
OPENS = {"balancing": .80, "falling": -.25, "rising": .45, "walking": math.inf}
#: what a body length gained along the way is worth in each skill
GAINED = {"balancing": .05, "falling": 0., "rising": .05, "walking": .50}
#: how much the running average of a skill's merit keeps of itself
KEEPS = .9
EFFORT = nerves.ASKED_JOINT.index("effort")


class Pupil(nerves.Mind):
    """The school's network in one body. Every head answers; the one the judge finds most relevant drives."""

    _ahead = None

    def __init__(self, one, name, weights, **kw):
        self.name, self.judged, self.parents = name, [], [(one.spans["before"][:len(one.body.dynamics().pins)].astype(int)-1).tolist()]
        super().__init__(one, weights, **kw)

    @staticmethod
    def chip():
        if Pupil._ahead is None:
            Pupil._ahead = school.build(1, learns=False)
        return Pupil._ahead

    def think(self, feeds):
        asks = school.asks([self.name], self.parents, feeds["x"].reshape(1, nerves.NODES, -1))
        efforts, judged = school.heard(school.say(self.chip(), asks, self.weights), self.parents)
        self.judged.append(judged[0])
        out = np.zeros((nerves.NODES, nerves.ASKED))
        out[:, EFFORT] = efforts[0, :, int(judged[0].argmax())]
        return out


def way(rng, size, tread=.18, deep=.48, hard=1.):
    """A stretch of labyrinth ahead (+z) as the contact law has ground: (height, x0, x1, z0, z1), the first under its feet.

    `size` is the body's own (m to its hips): nobody is asked up a step higher than a third of that. `hard` 0 is all level."""
    step = min(tread, size/3)*hard*rng.choice((-1., 0., 1.))
    begins, wide = size*rng.uniform(1., 2.5), 1.2
    rows = [(0., -wide, wide, -4., begins)]
    rows += [(step*(k+1), -wide, wide, begins+k*deep, begins+(k+1)*deep) for k in range(6)]
    rows.append((step*6, -wide, wide, begins+6*deep, begins+6*deep+40.))
    return np.array(rows)


def trouble(skill, rng, hard):
    """What happens to it: how fast it is pushed (of the root of its size, m/s) and from where (rad; 0 is from behind)."""
    speed = {"balancing": rng.uniform(.1, .1+.9*hard), "falling": rng.uniform(1.6, 2.6), "rising": rng.uniform(1.4, 2.), "walking": rng.uniform(0., .3)}[skill]
    return speed, 0. if skill == "walking" else rng.uniform(0., 2*math.pi)


def merit(skill, up, late, hurt, gained):
    """What a try was worth. `up` the share of the time it stood, `late` of the last third, `hurt` its damage beside what the same
    trouble does to a body that just drops (1 is as much), `gained` body lengths along the way."""
    stood = {"balancing": up, "falling": 0., "rising": late, "walking": .5*up}[skill]
    pain = {"balancing": .1, "falling": .5, "rising": .1, "walking": .1}[skill]
    return stood-pain*min(hurt, 5.)+GAINED[skill]*float(np.clip(gained, -2., 20.))


class Try:
    """One try by a body of creature.live, as many ticks at a time as anybody has time for. `ran` once it is over:
    (up, late, damage, gained, relevance of each head while it ran)."""

    def __init__(self, one, name, weights, skill, rng_ground, rng_trouble, hard):
        self.one, s = one, one.spans
        for c, column in enumerate(way(rng_ground, float(s["hips"][1]), hard=hard).T):
            s[("height", "x0", "x1", "z0", "z1")[c]][:] = column
        one.mind = self.mind = Pupil(one, name, weights)
        speed, at = trouble(skill, rng_trouble, hard)
        self.push = speed*one.tall**.5*math.sin(at), speed*one.tall**.5*math.cos(at)
        self.stood, self.begins, self.done, self.ran = [], 0., 0, None

    def go(self, ticks=STILL+AFTER):
        """True when it is over."""
        one, s = self.one, self.one.spans
        for _ in range(min(ticks, STILL+AFTER-self.done) if self.ran is None else 0):
            if self.done == STILL:
                one.pain.clear()
                self.begins = float(s["sense"][16])
                one.shove(*self.push)
            one.tick()
            self.done += 1
            if not np.isfinite(s["q"]).all():
                self.ran = 0., 0., 1e6, 0., np.full(len(school.SKILLS), 1/len(school.SKILLS))
                return True
            if self.done > STILL:
                self.stood.append(s["being"][4] >= .85)
        if self.done == STILL+AFTER and self.ran is None:
            gained = (float(s["sense"][16])-self.begins)/one.tall
            self.ran = np.mean(self.stood), np.mean(self.stood[-AFTER//3:]), float(one.pain.damage.sum()), gained, np.mean(self.mind.judged, 0)
        return self.ran is not None


def begin(names, seed=0, base=None):
    """The state everybody starts from."""
    k, wide = len(school.SKILLS), len(school.SKILLS)*school.WIDE
    return {**{"w_"+n: v for n, v in school.fresh(seed, base).items()}, "turn": np.zeros(1), "open": np.ones(1),
            "marks": np.zeros((len(names), k)), "tries": np.zeros((len(names), k)), "drops": np.zeros((len(names), k)),
            "slope": np.zeros(wide), "slow": np.zeros(wide), "wide": np.zeros(1), "steps": np.zeros(1), "first": np.zeros(1), "seed": np.full(1, float(seed))}


def planned(state, names):
    """What the coming turn is, all of it from the state: who, which skill, which pair of versions, and which half of it."""
    turn, open_ = int(state["turn"][0]), int(state["open"][0])
    pair, half = divmod(turn, 2)
    lot, _ = divmod(pair, PAIRS)
    who, skill = lot % len(names), (lot//len(names)) % open_
    return who, skill, pair, half


def versions(state, pair, half):
    """This half's weights, and the nudge of the pair."""
    w = {n[2:]: v for n, v in state.items() if n.startswith("w_")}
    by = np.random.default_rng([int(state["seed"][0]), 7, pair]).normal(size=w["Q"].size)
    size = np.sqrt((w["Q"]**2).mean())
    return {**w, "Q": w["Q"]+(NUDGE*size*by*(1-2*half)).reshape(w["Q"].shape)}, by


def learned(state, names, ran, worth):
    """The state after a turn whose version was worth `worth`; `ran` is what it was (`planned`) and how relevant each head was."""
    who, skill, pair, half, relevant = ran
    out = {k: np.array(v) for k, v in state.items()}
    n = out["tries"][who, skill]
    out["marks"][who, skill] += (worth-out["marks"][who, skill])*max(1-KEEPS, 1/(n+1))
    out["tries"][who, skill] += 1
    out["turn"] += 1
    if not half:
        out["first"][:] = worth
        return out
    _, by = versions(state, pair, 0)
    out["slope"] += (out["first"][0]-worth)*by*np.repeat(relevant*len(school.SKILLS), school.WIDE)/PAIRS
    if pair % PAIRS == PAIRS-1:
        k = int(out["steps"][0])+1
        slow, wide = .7*out["slow"]+.3*out["slope"], .95*out["wide"][0]+.05*(out["slope"]**2).mean()
        size = np.sqrt((out["w_Q"]**2).mean())
        out["w_Q"] = out["w_Q"]+(STEP*size*(slow/(1-.7**k))/(np.sqrt(wide/(1-.95**k))+1e-9)).reshape(out["w_Q"].shape)
        out["slow"], out["wide"][:], out["steps"][:], out["slope"] = slow, wide, k, np.zeros_like(slow)
    last = int(out["open"][0])-1
    if last < len(school.SKILLS)-1 and (out["tries"][:, last] >= 2*PAIRS).all() and out["marks"][:, last].mean() > OPENS[school.SKILLS[last]]:
        out["open"] += 1
    return out


def trying(state, names, bodies, hard=1.):
    """The try the state says comes next. The first of a skill by an animal is by a body that just drops: what its pain is measured by."""
    who, skill, pair, half = planned(state, names)
    weights, _ = versions(state, pair, half)
    if not state["drops"][who, skill]:
        weights = {**weights, "P": weights["P"]*0., "Q": weights["Q"]*0.}
    same = lambda k: np.random.default_rng([int(state["seed"][0]), k, pair])                     # both halves meet the same ground and trouble
    return Try(bodies(names[who]), names[who], weights, school.SKILLS[skill], same(1), same(2), hard)


def over(state, names, ran):
    """The state after that try, and a line to say about it."""
    who, skill, pair, half = planned(state, names)
    name, what, (up, late, damage, gained, relevant) = names[who], school.SKILLS[skill], ran
    if not state["drops"][who, skill]:
        state = {**state, "drops": state["drops"].copy()}
        state["drops"][who, skill] = max(damage, 1e-2)
        return state, f"{name}, {what}: dropped, and that hurt {damage:.3f}"
    worth = merit(what, up, late, damage/state["drops"][who, skill], gained)
    return learned(state, names, (who, skill, pair, half, relevant), worth), f"{name}, {what}: up {up:.0%}, {gained:+.2f} of its size along, worth {worth:.3f}"


def turn(state, names, bodies, hard=1.):
    """One try from start to end."""
    one = trying(state, names, bodies, hard)
    one.go()
    return over(state, names, one.ran)


def general():
    """nerves-general, apart: the base every animal starts from, and the measure its senses are in."""
    w = dict(np.load(Path(__file__).parent/"weights"/"nerves-general.npz"))
    return {k: w[k] for k in school.BASE}, {k: v for k, v in w.items() if k.startswith("scale_")}


def main():
    from . import anybody, live, window
    ask = argparse.ArgumentParser(prog="creature.classroom")
    ask.add_argument("who", nargs="+")
    ask.add_argument("--turns", type=int, default=200)
    ask.add_argument("--keep", type=Path)
    said = ask.parse_args()
    files = {f.stem: f for _, g, f in window.stock() if g != 2}
    names = [w.replace("-", " ").capitalize() for w in said.who]
    herds = {n: live.Herd([anybody.load(files[w])]) for n, w in zip(names, said.who)}
    base, scale = general()

    def bodies(name):
        return live.Live(herds[name], herds[name][0].body)

    state = begin(names, base=base)
    if said.keep and said.keep.exists():
        state = dict(np.load(said.keep))
    for _ in range(said.turns):
        state, line = turn({**state, **{"w_"+k: v for k, v in scale.items()}}, names, bodies)
        print(line, flush=True)
        if said.keep:
            np.savez(said.keep, **state)


if __name__ == "__main__":
    main()
