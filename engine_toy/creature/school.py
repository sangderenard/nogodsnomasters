"""One network for every animal there is, grown along their family tree, with a head for each thing an animal can do.

    base      nerves.py's network in the shape of the body. Every animal uses all of it, every time.
    tree      one thin layer a branch of taxonomy.json. An animal's layer is the sum of those on its way down from the first land
              vertebrate, so what a branch learns every animal below it has, and a black bear's own numbers are only what sets it apart
              from the other bears and martens.
    heads     one for each of SKILLS. All of them answer, every time: what each joint should do if that were the thing to do now.
    judge     looks at what the brain knows and says how relevant each head is. The most relevant one drives.

Learning is weighted the same way: a head's error counts by how relevant the judge found it, so a head is shaped by its own kind of
moment and left alone by the others'. What the judge is taught is which heads were of use: the nearer a head's answer, the more relevant
it was, and the skill being practised has the benefit of the doubt (`relevance`).

AbstractTensor text. learning_chips proves the compiled chip against it and its gradients against differences before it is used.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import nerves, taxonomy

SKILLS = "balancing", "falling", "rising", "walking"
BRANCHES = tuple(taxonomy.DATA["tree"])
#: how thin a branch's layer is, a head's width, the judge's width, animals a batch
THIN, WIDE, JUDGES, BATCH = 6, 12, 24, 4
#: how much worse an answer may be (mean square, in the lessons' measure) before its head stops counting as relevant
NEAR = .25
#: what the skill being practised has over each of the others before anything is known
DOUBT = 4.
#: the least a head hears of any lesson
HEARS = .02

BASE = tuple(name for name in nerves.shapes() if name not in "OB")


def forward(x, near, up, down, branch, brain, worth, judged, parted, every, E, S1, G1, N1, U1, D1, I1, W1, S2, G2, N2, U2, D2, I2, W2, S3, G3, N3, U3, D3, I3, W3, A, C, P, Q, V, R):
    """(batch*nodes, skills): every head's effort for every joint, and in the brain's row how relevant the judge finds each."""
    n, t, h = near.shape[0], near.shape[1], E.shape[1]
    e = (x@E).tanh()
    s = ((e@S1).tanh()*(e@G1).tanh()).reshape((n, t, h))
    e = e+((near@s).reshape((n*t, h))@N1+(up@s).reshape((n*t, h))@U1+(down@s).reshape((n*t, h))@D1+e@I1).tanh()@W1
    s = ((e@S2).tanh()*(e@G2).tanh()).reshape((n, t, h))
    e = e+((near@s).reshape((n*t, h))@N2+(up@s).reshape((n*t, h))@U2+(down@s).reshape((n*t, h))@D2+e@I2).tanh()@W2
    s = ((e@S3).tanh()*(e@G3).tanh()).reshape((n, t, h))
    e = e+((near@s).reshape((n*t, h))@N3+(up@s).reshape((n*t, h))@U3+(down@s).reshape((n*t, h))@D3+e@I3).tanh()@W3
    thin = A.shape[1]//h
    e = e.reshape((n, t, h))
    e = e+(e@(branch@A).reshape((n, h, thin))).tanh()@(branch@C).reshape((n, thin, h))
    e = e.reshape((n*t, h))
    heads = ((e@P).tanh()*Q)@parted
    odds = ((brain.swapaxes(0, 1)@e@V).tanh()@R).exp()
    says = odds/(odds@every)
    return heads*worth+(brain@says)*judged


def shapes():
    h, k = nerves.HIDDEN, len(SKILLS)
    base = {name: s for name, s in nerves.shapes().items() if name in BASE}
    return {**base, "A": (len(BRANCHES), h*THIN), "C": (len(BRANCHES), THIN*h), "P": (h, k*WIDE), "Q": (1, k*WIDE), "V": (h, JUDGES), "R": (JUDGES, k)}


def fresh(seed=0, base=None):
    """Where it starts: `base` is a nerves network that has watched (weights/nerves-general.npz); a branch starts as its parent."""
    r = np.random.default_rng(seed)
    out = {name: r.normal(size=s)/math.sqrt(s[0]) for name, s in shapes().items()}
    for name in BASE:
        out[name] = np.array(base[name], float) if base is not None else out[name]*(.1 if name[0] == "W" else 1.)
    out["A"] *= math.sqrt(len(BRANCHES)/nerves.HIDDEN)
    out["C"] *= 0.
    out["Q"] *= 1/math.sqrt(WIDE)
    out["R"] *= .1
    return out


def lineage(name):
    """A row of BRANCHES: 1 for each on the way down to this animal."""
    row = np.zeros(len(BRANCHES))
    row[[BRANCHES.index(b) for b in taxonomy.lineage(name)]] = 1.
    return row


def network(batch=BATCH):
    from learning_chips import Network, Port

    t, k = nerves.NODES, len(SKILLS)
    ports = (Port("x", (batch*t, nerves.FEATURES)), *(Port(n, (batch, t, t)) for n in ("near", "up", "down")), Port("branch", (batch, len(BRANCHES))),
             Port("brain", (batch*t, batch)), Port("worth", (batch*t, k)), Port("judged", (batch*t, k)),
             Port("parted", (k*WIDE, k)), Port("every", (k, 1)))
    return Network(f"creature_school_{batch}", forward, (*ports, *(Port(n, s, True) for n, s in shapes().items())))


def asks(names, parents, felt, relevant=None):
    """The chip's inputs for a batch: each animal's name, its joints' parents and what every node of it feels (nerves.Lessons.normal).

    `relevant` (batch, skills) is how much each head's answer counts; without it all are wanted as they are."""
    n, t, k = len(names), nerves.NODES, len(SKILLS)
    wires = [np.stack(w) for w in zip(*(nerves.lines(p) for p in parents))]
    brain, worth, judged = np.zeros((n*t, n)), np.zeros((n, t, k)), np.zeros((n, t, k))
    brain[np.arange(n)*t, np.arange(n)] = 1.                                     # which row is whose brain
    judged[:, 0] = 1.
    for i, p in enumerate(parents):
        worth[i, 1:len(p)+1] = 1. if relevant is None else np.sqrt(len(SKILLS)*relevant[i])
    return {"x": np.asarray(felt, float).reshape(n*t, -1), **dict(zip(("near", "up", "down"), wires)), "branch": np.stack([lineage(a) for a in names]),
            "brain": brain, "worth": worth.reshape(n*t, k), "judged": judged.reshape(n*t, k),
            "parted": np.repeat(np.eye(k), WIDE, 0), "every": np.ones((k, 1))}


def heard(said, parents):
    """What the chip said, apart: (batch, nodes, skills) efforts, (batch, skills) relevance."""
    said = np.asarray(said).reshape(len(parents), nerves.NODES, len(SKILLS))
    return said*(np.arange(nerves.NODES) > 0)[:, None], said[:, 0]


def relevance(efforts, wanted, parents, skill):
    """How relevant each head was, to teach the judge: by how near its answer came, the practised skill with the benefit of the doubt."""
    out = np.empty((len(parents), len(SKILLS)))
    for i, p in enumerate(parents):
        missed = ((efforts[i, 1:len(p)+1]-wanted[i, 1:len(p)+1, None])**2).mean(0)
        odds = np.exp(-(missed-missed.min())/NEAR)*np.where(np.arange(len(SKILLS)) == SKILLS.index(skill[i]), DOUBT, 1.)
        out[i] = odds/odds.sum()
    return out


def lesson(names, parents, felt, wanted, skill, said):
    """One lesson from what the network just said: (the chip's inputs, its target). `wanted` (batch, nodes): the effort that was right."""
    efforts, judged = heard(said, parents)
    counts = np.maximum(judged, HEARS)
    feeds = asks(names, parents, felt, counts/counts.sum(1, keepdims=True))
    n, t, k = len(names), nerves.NODES, len(SKILLS)
    target = np.repeat(np.asarray(wanted, float)[:, :, None], k, 2)*feeds["worth"].reshape(n, t, k)
    target[:, 0] = relevance(efforts, wanted, parents, skill)
    return feeds, target.reshape(n*t, k)


def _example(batch, seed):
    r = np.random.default_rng(seed)
    parents = [[-1, 0, 1, 0, 3, -1, 5]]*batch
    names = [("Black bear", "Hen", "Lizard", "Cat")[i % 4] for i in range(batch)]
    return asks(names, parents, r.normal(size=(batch, nerves.NODES, nerves.FEATURES)))


def build(batch=BATCH, *, learns=True, directory=None):
    """The chip: forward alone, or with its graph inverse, the loss and Adam in one."""
    from .reflex import _importable, chips_directory

    _importable()
    from learning_chips import MSE, AdamCard, assemble_forward, assemble_nn_chip, compile_loss_card, invert_forward

    where = Path(directory) if directory else chips_directory()
    weights = fresh()
    weights["C"] = np.random.default_rng(3).normal(size=weights["C"].shape)*.02                   # so that the proof sees the tree
    ahead = assemble_forward(network(batch), [{**_example(batch, k), **weights} for k in (1, 2)], where)
    if not learns:
        return ahead
    back = invert_forward(ahead, where)
    r, size = np.random.default_rng(1), (batch*nerves.NODES, len(SKILLS))
    pairs = [{k: r.normal(size=size) for k in ("prediction", "target")} for _ in range(2)]
    return assemble_nn_chip(ahead, back, compile_loss_card(MSE, pairs, where), AdamCard(learning_rate=2e-3, clipping=1.), where)


def say(chip, feeds, weights):
    """The compiled forward: what `heard` takes apart."""
    from learning_chips import _feeds, _run

    native = chip.forward.native if hasattr(chip, "forward") else chip.native
    return _run(native.artifact, _feeds(native, {**feeds, **weights}))[native.output_value_ids[0]]
