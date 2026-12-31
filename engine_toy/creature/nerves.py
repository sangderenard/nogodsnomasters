"""A nervous system in the shape of the body: one network for every creature, over whatever joints it has.

A node is a joint, and node 0 is the brain, at the root of the body. A joint feels only itself (its angle, its speed, its load, its
pain); the ears, the eyes, the two centres and the feeling of tipping reach only the brain. Whatever a joint is to know of the rest
has to come to it along the body, in ROUNDS exchanges. Each has three learned parts:

    impulse     what a node sends, from what it knows, and how strongly (`S`, `G`)
    line        how that travels: to the next joints, up the limb to the brain, and down from it, fading with every joint passed
                (`lines`; these are the body's own, not learned)
    reception   what a node makes of what arrives on each line, beside what it knew (`N`, `U`, `D`, `I`, `W`)

The numbers say nothing of any one creature: a joint is told apart only by what it is like (where it sits, which way it turns, how
strong it is), so the same weights run a ladybug and a horse, and a set of weights can be swapped for another at any tick.

Pretraining (`Lessons`) asks it what is about to happen: how each joint will have moved, been loaded and been hurt, what the laws tell
its drive, and where the body's balance is going. That is the same question for every kinetics recorded by record.py.

AbstractTensor text, like reflex.py: Turing compiles it, its graph inverse and Adam into one native chip (learning_chips.py).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .record import EVERY
from .reflex import _importable, chips_directory

#: nodes (72 joints and the brain), what a node is, creatures a batch
NODES, HIDDEN, BATCH = 73, 48, 16
#: how much of a signal is left after each joint it passes
FADES = .8
#: samples ahead it is asked about (100 ms; the longer look at balance and pain is 300 ms)
SOON, LATER = 3, 9
#: the brain is one node of many: how much more its answers count
HEEDED = 4.
#: what a joint feels, what the brain feels, and what each is asked
JOINT = ("angle", "below", "above", "rate", "rate before", "rate before that", "felt", "felt before", "effort before", "bears", "impact", "stretch", "strain", "jerk",
         "at x", "at y", "at z", "axis x", "axis y", "axis z", "range", "strength", "stiffness", "depth", "a joint")
BRAIN = (*(f"ear {i}" for i in range(6)), *(f"turning {a}" for a in "xyz"), *(f"up {a}" for a in "xyz"), *(f"being {a}" for a in "xyz"), *(f"leans {a}" for a in "xyz"), *(f"lever {a}" for a in "xyz"),
         *(f"drift {a}" for a in "xyz"), *(f"eye {i}" for i in range(12)), *(f"tip {i}" for i in range(4)), "indifference", *(f"drift before {a}" for a in "xyz"), "urgent before", "near before", "the brain")
ASKED_JOINT = ("turned", "rate", "felt", "effort", "impact", "stretch", "strain", "jerk")
ASKED_BRAIN = ("urgent soon", "urgent later", "drift x", "drift z", "lever x", "lever z", "leans y", "lever y")
FEATURES, ASKED = len(JOINT)+len(BRAIN), len(ASKED_JOINT)


def forward(x, near, up, down, joint, brain, E, S1, G1, N1, U1, D1, I1, W1, S2, G2, N2, U2, D2, I2, W2, S3, G3, N3, U3, D3, I3, W3, O, B):
    """(batch*nodes, features) to (batch*nodes, asked): feel, three exchanges along the body, answer."""
    n, t, h = near.shape[0], near.shape[1], E.shape[1]
    e = (x@E).tanh()
    s = ((e@S1).tanh()*(e@G1).tanh()).reshape((n, t, h))
    e = e+((near@s).reshape((n*t, h))@N1+(up@s).reshape((n*t, h))@U1+(down@s).reshape((n*t, h))@D1+e@I1).tanh()@W1
    s = ((e@S2).tanh()*(e@G2).tanh()).reshape((n, t, h))
    e = e+((near@s).reshape((n*t, h))@N2+(up@s).reshape((n*t, h))@U2+(down@s).reshape((n*t, h))@D2+e@I2).tanh()@W2
    s = ((e@S3).tanh()*(e@G3).tanh()).reshape((n, t, h))
    e = e+((near@s).reshape((n*t, h))@N3+(up@s).reshape((n*t, h))@U3+(down@s).reshape((n*t, h))@D3+e@I3).tanh()@W3
    return (e@O)*joint+(e@B)*brain


def lines(parent):
    """The body's own wiring for one creature: (near, up, down), each NODES by NODES, from its joints' parents."""
    n = len(parent)
    above = np.r_[-1, np.asarray(parent, int)+1]                     # the brain is node 0, and carries the hips' joints
    fall = np.zeros((NODES, NODES))
    for i in range(1, n+1):
        j, left = above[i], 1.
        while j >= 0:
            fall[i, j] = left                                        # row i hears j
            j, left = above[j], left*FADES
    near = ((fall == 1.) | (fall.T == 1.)).astype(float)
    even = lambda a: a/np.maximum(a.sum(1, keepdims=True), 1.)
    return even(near), even(fall.T), even(fall)


def shapes(hidden=HIDDEN):
    square = {f"{name}{k}": (hidden, hidden) for k in (1, 2, 3) for name in "SGNUDIW"}
    return {"E": (FEATURES, hidden), **square, "O": (hidden, ASKED), "B": (hidden, ASKED)}


def fresh(seed=0):
    r = np.random.default_rng(seed)
    return {name: r.normal(size=s)*(.1 if name[0] in "WOB" else 1.)/math.sqrt(s[0]) for name, s in shapes().items()}


def network(batch=BATCH):
    from learning_chips import Network, Port
    ports = [Port("x", (batch*NODES, FEATURES)), *(Port(n, (batch, NODES, NODES)) for n in ("near", "up", "down")), *(Port(n, (batch*NODES, ASKED)) for n in ("joint", "brain"))]
    return Network(f"creature_nerves_{batch}", forward, (*ports, *(Port(n, s, True) for n, s in shapes().items())))


def _example(batch, seed):
    r = np.random.default_rng(seed)
    wire = [np.tile(a, (batch, 1, 1)) for a in lines([-1, 0, 1, 0, 3, -1, 5])]
    return {"x": r.normal(size=(batch*NODES, FEATURES)), "near": wire[0], "up": wire[1], "down": wire[2],
            "joint": np.ones((batch*NODES, ASKED)), "brain": np.ones((batch*NODES, ASKED))}


def build(batch=BATCH, *, learns=True):
    """The chip: forward alone, or with its graph inverse, the loss and Adam."""
    _importable()
    from learning_chips import MSE, AdamCard, assemble_forward, assemble_nn_chip, compile_loss_card, invert_forward
    where, w = chips_directory(), fresh()
    ahead = assemble_forward(network(batch), [{**_example(batch, k), **w} for k in (1, 2)], where)
    if not learns:
        return ahead
    back = invert_forward(ahead, where)
    r = np.random.default_rng(1)
    pairs = [{k: r.normal(size=(batch*NODES, ASKED)) for k in ("prediction", "target")} for _ in range(2)]
    return assemble_nn_chip(ahead, back, compile_loss_card(MSE, pairs, where), AdamCard(learning_rate=2e-3, clipping=1.), where)


# ------------------------------------------------------------------------------------------ what it learns from
def describe(one):
    """What each joint of a `live.Live` is like, whatever creature it is in: (joints, 11), in the body's own measure.

    Looked at on another of the same body, just stood up, so that this one is not moved."""
    one = type(one)(one.herd, one.body)
    one.tick()
    s, n = one.spans, len(one.body.dynamics().pins)
    at = (s["free_pivot"][18:18+3*n].reshape(n, 3)-s["hips"])/one.tall
    axis = s["free_axis"][18:18+3*n].reshape(n, 3)
    parent = s["before"][:n].astype(int)-1
    depth = np.zeros(n)
    for i in range(n):
        depth[i] = depth[parent[i]]+1 if parent[i] >= 0 else 1
    weight = s["mass"].sum()*9.81*one.tall
    return np.c_[at, axis, s["upper"][:n]-s["lower"][:n], np.log(s["peak"][:n]/weight), np.log(s["stiffness"][:n]/weight), depth/10, np.ones(n)]


def small(v):
    """Large numbers brought near without being cut off."""
    return np.arcsinh(v)


def feel(rows, i, limits, like, before, kind="f4"):
    """What every node feels at rows `i` of a recording: (len(i), NODES, FEATURES). `before(i, k)`: the row k samples earlier in its run."""
    n, a, b = len(limits), before(i, 1), before(i, 2)
    x = np.zeros((len(i), NODES, FEATURES), kind)
    q, r = rows["joints"][i], rows["rates"]
    x[:, 1:n+1, :len(JOINT)] = np.concatenate([np.stack([
        q, q-limits[:, 0], limits[:, 1]-q, small(r[i]), small(r[a]), small(r[b]), rows["felt"][i], rows["felt"][a], small(rows["effort"][a]), small(rows["feet"][i, 1:])], -1),
        small(rows["pain"][i, 1:]), np.broadcast_to(like, (len(i), *like.shape))], -1)
    flat = lambda name, at=i: rows[name][at].reshape(len(i), -1)
    x[:, 0, len(JOINT):] = np.concatenate([small(flat("ears")), small(flat("turning")), flat("up"), flat("being"), flat("leans"), flat("lever"), small(flat("drift")), flat("eyes"), flat("tip"),
                                           flat("indifference"), small(flat("drift", a)), flat("tip", a)[:, :2], np.ones((len(i), 1))], -1)
    return x


class Recording:
    """One creature's file from record.py, as lessons: what is felt, and what then happens."""

    def __init__(self, file, like):
        z = np.load(file)
        self._lay({k: z[k] for k in z.files}, Path(file).stem, like)

    @classmethod
    def of(cls, columns, name, like):
        """From columns already in hand."""
        one = cls.__new__(cls)
        one._lay(columns, name, like)
        return one

    def _lay(self, z, name, like):
        self.name, self.like = name, np.asarray(like, "f4")
        self.rows = {k: z[k] for k in ("joints", "rates", "felt", "feet", "ears", "turning", "up", "being", "leans", "lever", "drift", "eyes", "pain", "indifference", "tip", "effort")}
        self.rows["taught"] = z["taught" if "taught" in z else "effort"]
        self.limits, self.wire, self.run, self.trouble = z["limits"].astype("f4"), lines(z["parent"]), z["run"], z["trouble"]
        n, size = len(self.run), np.bincount(self.run)
        first = np.r_[0, np.cumsum(size)][self.run]
        self.first, place = first, np.arange(n)-first
        self.usable = np.flatnonzero((place >= 2) & (place+LATER < size[self.run]))
        self.n = len(self.limits)

    def before(self, i, k):
        return np.maximum(i-k, self.first[i])

    def felt(self, i):
        return feel(self.rows, i, self.limits, self.like, self.before)

    def answers(self, i):
        """(len(i), NODES, ASKED): what happens next; for the brain, how it changes."""
        r, s, n = self.rows, i+SOON, self.n
        y = np.zeros((len(i), NODES, ASKED), "f4")
        hurt = np.max([r["pain"][i+k, 1:] for k in range(1, LATER+1)], 0)
        y[:, 1:n+1] = np.concatenate([np.stack([r["joints"][s]-r["joints"][i], small(r["rates"][s]), r["felt"][s], small(r["taught"][i])], -1), small(hurt)], -1)
        y[:, 0] = self._balance(s, i+LATER)-self._balance(i, i)
        return y

    def _balance(self, at, later):
        r = self.rows
        return np.stack([r["tip"][at, 0], r["tip"][later, 0], *small(r["drift"][at][:, [0, 2]]).T, *r["lever"][at][:, [0, 2]].T, r["leans"][at, 1], r["lever"][at, 1]], -1)

    def same(self, i):
        """The plain guess that nothing changes: the same table, filled from what is felt now. What the network has to beat."""
        r, a, n = self.rows, self.before(i, 1), self.n
        y = np.zeros((len(i), NODES, ASKED), "f4")
        y[:, 1:n+1] = np.concatenate([np.stack([0*r["joints"][i], small(r["rates"][i]), r["felt"][i], small(r["effort"][a])], -1), small(r["pain"][i, 1:])], -1)
        return y


class Lessons:
    """Many creatures' recordings, on one scale. `scale` goes with the weights, wherever they go."""

    def __init__(self, recordings, scale=None, seed=0):
        self.all = list(recordings)
        r = np.random.default_rng(seed)
        if scale is None:
            felt, asked = [], []
            for one in self.all:
                i = np.sort(r.choice(one.usable, min(300, len(one.usable)), replace=False))
                felt.append(one.felt(i)), asked.append(one.answers(i))
            real = lambda tables, node: np.concatenate([(t[:, 1:one.n+1] if node else t[:, :1]).reshape(-1, t.shape[-1]) for t, one in zip(tables, self.all)])
            spread = lambda a: np.maximum(a.std(0), 1e-3)
            j, b, k = real(felt, 1), real(felt, 0), len(JOINT)
            scale = {"mean": np.r_[j.mean(0)[:k], b.mean(0)[k:]], "spread": np.r_[spread(j)[:k], spread(b)[k:]], "joint": spread(real(asked, 1)), "brain": spread(real(asked, 0))}
            for at in (k-1, FEATURES-1):                      # these two only say what kind of node it is
                scale["mean"][at], scale["spread"][at] = 0., 1.
        self.scale = scale

    def masks(self, one, count):
        joint, brain = np.zeros((count, NODES, ASKED)), np.zeros((count, NODES, ASKED))
        joint[:, 1:one.n+1], brain[:, 0] = 1., 1.
        return joint, brain

    def set(self, one, i):
        """The chip's inputs and what it is asked, for rows `i` of one recording."""
        joint, brain = self.masks(one, len(i))
        return {"x": self.normal(one.felt(i), one.n), "joint": joint, "brain": brain}, self.scaled(one.answers(i))

    def normal(self, felt, n):
        x = np.clip((felt-self.scale["mean"])/self.scale["spread"], -8, 8).astype(float)
        x[:, 1:, len(JOINT):], x[:, 0, :len(JOINT)], x[:, n+1:] = 0., 0., 0.
        return x

    def scaled(self, y):
        return np.where(np.arange(NODES)[:, None] == 0, HEEDED*y/self.scale["brain"], y/self.scale["joint"]).astype(float)

    def batch(self, r, where, size=BATCH, creatures=8):
        """Rows from several creatures at once; `where(one)` says which of its rows may be used."""
        picks = r.choice(len(self.all), creatures, replace=len(self.all) < creatures)
        parts = []
        for p in picks:
            one, may = self.all[p], where(self.all[p])
            feeds, y = self.set(one, may[r.integers(len(may), size=size//creatures)])
            parts.append(({**feeds, **{k: np.tile(w, (size//creatures, 1, 1)) for k, w in zip(("near", "up", "down"), one.wire)}}, y))
        feeds = {k: np.concatenate([f[k] for f, _ in parts]) for k in parts[0][0]}
        return packed(feeds), np.concatenate([y for _, y in parts]).reshape(-1, ASKED)


def packed(feeds):
    return {k: v.reshape(-1, v.shape[-1]) if k in ("x", "joint", "brain") else v for k, v in feeds.items()}


def plain(weights, feeds):
    """The same sums in NumPy, for checking and for looking at."""
    from .reflex import _Plain
    as_ = lambda v: np.asarray(v, float).view(_Plain)
    return np.asarray(forward(**{k: as_(v) for k, v in feeds.items()}, **{k: as_(v) for k, v in weights.items()}))


class Trainer:
    def __init__(self, chip, weights):
        self.chip, self.names = chip, tuple(weights)
        self.state = {**{k: np.array(v, float) for k, v in weights.items()}, **chip.initial_optimizer_state()}

    def step(self, feeds, target, rate):
        """One batch; the loss it had."""
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        c = self.chip
        feeds = {**feeds, "target": target, **c.controls(learning=True), "learning_rate": np.float64(rate), **self.state}
        out = prepare_artifact_execution(c.artifact, {c.columns[k]: v for k, v in feeds.items()}).run().buffers
        self.state = {k: out[c.columns[k]].copy() for k in self.state}
        return float(np.ravel(out[c.columns["loss"]])[0])

    def weights(self):
        return {name: self.state[name].copy() for name in self.names}


def known(name):
    """The best balancing network a creature has learned, or None. `name`: its file's, with `house-` before a House guest's."""
    for kind in ("winners", "nerves"):
        file = Path(__file__).resolve().parent/"weights/balancing"/f"{name}-{kind}.npz"
        if file.is_file():
            return dict(np.load(file))
    return None


class Mind:
    """The network at work in one creature: it feels every EVERY ticks, and its word on each drive stands until it feels again.

    `heard` 1 puts it in place of the laws, 0 leaves them in charge and it only listens; between, both are heard. `swap` changes its
    weights, for another skill's, at any tick. `asked` is all it last answered, in the lessons' own measure.
    """

    _chip = None

    def __init__(self, one, weights, *, heard=1., tensors="compiled"):
        self.one, self.heard, self.tensors = one, heard, tensors
        self.n = n = len(one.body.dynamics().pins)
        parent = one.spans["before"][:n].astype(int)-1
        self.limits = np.stack([one.spans["lower"][:n], one.spans["upper"][:n]], 1)
        self.like, self.wire = describe(one), [w[None] for w in lines(parent)]
        self.share = one.spans["peak"]/one.spans["stiffness"]
        self.was, self.rows, self.effort, self.asked = [], [], np.zeros(len(self.share)), None
        self.swap(weights)

    @staticmethod
    def chip():
        if Mind._chip is None:
            Mind._chip = build(1, learns=False)
        return Mind._chip

    def swap(self, weights):
        self.weights = {k: np.asarray(v, float) for k, v in weights.items() if not k.startswith("scale_")}
        self.lessons = Lessons([], {k[6:]: np.asarray(v) for k, v in weights.items() if k.startswith("scale_")})

    def say(self, laws):
        return laws if self.asked is None else (1-self.heard)*laws+self.heard*self.effort

    def watch(self):
        """After every tick."""
        if self.one.ticks % EVERY:
            return
        from .record import sample
        n, row = self.n, sample(self.one, self.was)
        row = {k: np.array(v, float) for k, v in row.items() if k not in ("damage", "stepping", "taught")}
        for k in ("joints", "rates", "felt", "effort"):
            row[k] = row[k][:n]
        row["feet"], row["pain"] = row["feet"][:n+1], row["pain"][:n+1]
        self.rows = [*(self.rows or [row, row])[-2:], row]
        rows = {k: np.stack([x[k] for x in self.rows]) for k in row}
        x = self.lessons.normal(feel(rows, np.array([2]), self.limits, self.like, lambda i, k: i-k, "f8"), n)
        joint, brain = self.lessons.masks(self, 1)
        feeds = packed({"x": x, "joint": joint, "brain": brain, **dict(zip(("near", "up", "down"), self.wire))})
        self.x = feeds["x"]
        out = self.think(feeds)
        s = self.lessons.scale
        self.asked = np.where(np.arange(NODES)[:, None] == 0, out*s["brain"]/HEEDED, out*s["joint"])
        self.effort[:n] = np.sinh(self.asked[1:n+1, ASKED_JOINT.index("effort")])*self.share[:n]

    def think(self, feeds):
        if self.tensors != "compiled":
            return plain(self.weights, feeds)
        from learning_chips import _feeds, _run
        chip = self.chip()
        return _run(chip.native.artifact, _feeds(chip.native, {**feeds, **self.weights}))[chip.native.output_value_ids[0]]
