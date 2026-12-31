"""Balance as a learned reflex: a transformer that anticipates the righting effort.

A body feels late. Between a foot's load changing and a drive answering there is a nerve's delay, and an answer
that was right when it was felt is wrong when it lands. righting.py works out the right effort for the body as it
IS; this network is taught what that solve will ask for `NERVE` samples LATER, from what is felt now.

Every simulated pin is a token: what its drive feels, where its axis is and how it shakes, beside what the whole
body feels (its weight against its own centre, its lean, its feet). Attention lets each joint hear the others.
Each token answers with its share of the effort and with how hard the shake canceller may push there.

The network is AbstractTensor text. Turing compiles it, its graph inverse and Adam into one native training chip
(learning_chips.py). Its row sums are products with ones, because those have a compiled inverse.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

from . import dynamics as D
from . import poses
from .righting import Righting

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE/"reflex_weights.npz"
#: samples (at dynamics.CONTROL_HZ) between feeling and acting: 100 ms, about a person's balance reaction
NERVE = 12
HIDDEN, BATCH = 32, 32
#: how far back a drive remembers itself (samples), and the size of effort the network's unit answer stands for (rad)
MEMORY, UNIT = 5, .2
#: what a pin feels, in numbers (Senses), and the most random effort practice is unsteadied by (rad)
FEATURES, UNSTEADY = 254, .01
#: what the inner ear's oscillators ring at (Hz), from sway to tremor, and for how many cycles each remembers
RINGS_HZ, RINGS_FOR = (.5, 1., 2., 4., 8.), .5
#: how fast the inner ear's memories fade (s)
EAR_FADES_S = (.04, .15, .6)
#: the network's unit answers in the units above: (effort, allowance), so neither drowns the other in the loss
ANSWER = np.array([.25, 2.])


def forward(x, column, row, We, Q, K, V, A, B, Q2, K2, V2, A2, B2, O):
    """(batch*pins, features) to (batch*pins, 2): two blocks of attention over the pins, each with its own mixing."""
    n, t = column.shape[0], column.shape[1]
    h = We.shape[1]
    e = (x@We).tanh()
    q, k, v = (e@Q).tanh().reshape((n, t, h)), (e@K).tanh().reshape((n, t, h)), (e@V).reshape((n, t, h))
    w = (q@k.transpose(1, 2)).exp()
    w = w/((w@column)@row)
    e = e+(w@v).reshape((n*t, h))
    e = e+(e@A).tanh()@B
    q, k, v = (e@Q2).tanh().reshape((n, t, h)), (e@K2).tanh().reshape((n, t, h)), (e@V2).reshape((n, t, h))
    w = (q@k.transpose(1, 2)).exp()
    w = w/((w@column)@row)
    e = e+(w@v).reshape((n*t, h))
    e = e+(e@A2).tanh()@B2
    return e@O


def forward_case(x, column, row, We, Q, K, V, A, B, Q2, K2, V2, A2, B2, O,
                 We_d, We_u, V_d, V_u, B_d, B_u, V2_d, V2_u, B2_d, B2_u, O_d, O_u):
    """The general network with one case's low-rank corrections laid on what it says, never on how it attends."""
    return forward(x, column, row, We+We_d@We_u, Q, K, V+V_d@V_u, A, B+B_d@B_u, Q2, K2, V2+V2_d@V2_u, A2, B2+B2_d@B2_u, O+O_d@O_u)


#: a case's corrections: which matrices they are laid on, and their rank
CORRECTED, RANK = ("We", "V", "B", "V2", "B2", "O"), 4


def case_shapes(pins, features):
    whole = shapes(pins, features)
    return {f"{n}_{end}": s for n in CORRECTED for end, s in (("d", (whole[n][0], RANK)), ("u", (RANK, whole[n][1])))}


def fresh_case(pins, features, seed=0):
    """Corrections that correct nothing yet: one half small, the other zero."""
    r = np.random.default_rng(seed)
    return {n: r.normal(size=s)/math.sqrt(s[0]) if n.endswith("_d") else np.zeros(s) for n, s in case_shapes(pins, features).items()}


def corrected(weights, case):
    """The general weights with a case laid in, which `forward` runs at no extra cost."""
    return {n: w+case[f"{n}_d"]@case[f"{n}_u"] if n in CORRECTED else w for n, w in weights.items()}


def shapes(pins, features, hidden=HIDDEN):
    square = {name: (hidden, hidden) for name in ("Q", "K", "V", "A", "B", "Q2", "K2", "V2", "A2", "B2")}
    return {"We": (features, hidden), **square, "O": (hidden, 2)}


def fresh(pins, features, seed=0):
    r = np.random.default_rng(seed)
    small = {"V", "B", "V2", "B2", "O"}                          # each block starts as nearly nothing
    return {name: r.normal(size=s)*(.1 if name in small else 1.)/math.sqrt(s[0]) for name, s in shapes(pins, features).items()}


def case_network(batch, pins, features):
    """As `network`, but the general weights are plain inputs and only the corrections learn."""
    from learning_chips import Network, Port
    ports = [Port("x", (batch*pins, features)), Port("column", (batch, pins, 1)), Port("row", (batch, 1, pins))]
    ports += [Port(n, s) for n, s in shapes(pins, features).items()]+[Port(n, s, True) for n, s in case_shapes(pins, features).items()]
    return Network(f"creature_reflex_case_{batch}", forward_case, tuple(ports))


def network(batch, pins, features):
    from learning_chips import Network, Port
    ports = [Port("x", (batch*pins, features)), Port("column", (batch, pins, 1)), Port("row", (batch, 1, pins))]
    return Network(f"creature_reflex_{batch}", forward, tuple(ports+[Port(n, s, True) for n, s in shapes(pins, features).items()]))


def ones(batch, pins):
    return {"column": np.ones((batch, pins, 1)), "row": np.ones((batch, 1, pins))}


class _Plain(np.ndarray):
    """NumPy speaking the few words the forward text uses."""
    tanh, exp = lambda self: np.tanh(self), lambda self: np.exp(self)
    transpose = lambda self, a, b: np.swapaxes(self, a, b)


def reference(weights, x):
    """The same text on NumPy, for (batch, pins, features): what the compiled network is checked against."""
    n, t, f = x.shape
    values = {"x": x.reshape(n*t, f), **ones(n, t), **{k: weights[k] for k in shapes(t, f)}}
    return np.asarray(forward(**{k: np.asarray(v, float).view(_Plain) for k, v in values.items()})).reshape(n, t, 2)


class InnerEar:
    """The inertial memory: how the head has been moved, and what each pin's effort has led to.

    The head feels what an ear does: its own turning, and the push of the world against it, which at rest is only
    which way is up. Every pin remembers the efforts sent to it that have not landed, those that have, and the
    motion that followed. Memories fade, each at its own pace, so the network hears a history without a recording.
    """

    def __init__(self, dynamics, hz):
        self.d, self.hz = dynamics, hz
        self.fade = [min(1., 1/(hz*s)) for s in EAR_FADES_S]
        self.last = None
        self.turned, self.pushed = np.zeros((len(self.fade), 3)), np.zeros((len(self.fade), 3))
        self.sent, self.moved, self.work = (np.zeros((len(self.fade), len(dynamics.pins))) for _ in range(3))

    def feel(self, rotations, positions, pending, landed):
        """(what the head feels, (pins, traces) of consequence)."""
        d, head = self.d, self.d.head
        at, frame = positions[head]+rotations[head]@(d.skeleton.tails[head]-d.skeleton.heads[head]), rotations[head]
        before_at, before_speed, before_frame = self.last or (at, np.zeros(3), frame)
        speed = (at-before_at)*self.hz
        turning = frame.T@D.turned(frame@before_frame.T)*self.hz
        push = frame.T@((speed-before_speed)*self.hz/9.81+[0., 1., 0.]) if self.last else frame.T@[0., 1., 0.]
        rate = d.velocity[6:]
        if self.last is None:
            self.pushed[:] = push
        self.last = at, speed, frame
        for k, f in enumerate(self.fade):
            self.turned[k] += f*(turning-self.turned[k])
            self.pushed[k] += f*(push-self.pushed[k])
            self.sent[k] += f*(landed-self.sent[k])
            self.moved[k] += f*(rate-self.moved[k])
            self.work[k] += f*(landed*rate-self.work[k])
        waiting = np.array(pending) if len(pending) else np.zeros((1, len(landed)))
        ear = np.concatenate([turning*.5, self.turned.ravel(), (self.pushed*3).ravel()])
        return ear, np.concatenate([waiting[[-1]]/UNIT, waiting.mean(0)[None]/UNIT, self.sent/UNIT, self.moved, self.work/UNIT]).T


class Oscillators:
    """Complex oscillators driven by what is felt. A fading memory knows how much; these also know where in the swing.

    Each is one complex number that turns at its own frequency while it fades, z <- pole z + drive. Turning z on by
    `lead` samples is where that swing will be when an answer lands, if nothing else pushes it.
    """

    def __init__(self, signals, hz, lead, ring=RINGS_HZ, cycles=RINGS_FOR):
        ring = np.array(ring)
        fade = 1/(hz*cycles/ring)                                  # a memory of `cycles` turns, whatever the pace
        self.pole = np.exp(2j*np.pi*ring/hz-fade)[:, None]
        self.drive = 1-np.abs(self.pole)
        self.ahead = np.exp(2j*np.pi*ring*lead/hz)[:, None]
        self.z = np.zeros((len(ring), signals), complex)

    def feel(self, u):
        """One sample of the signals in; (2*rings, signals) out, real parts above imaginary."""
        self.z = self.pole*self.z+self.drive*u
        there = self.z*self.ahead
        return 2*np.concatenate([there.real, there.imag])


class Ears:
    """Two ears, one each side of the head, each feeling the push of the world where it is.

    What they feel alike is the head being carried about. Where they differ the head is turning or tilting between
    them, so the pair hears a turn begin before it has gone anywhere. A nod turns about the line through both and
    is the one thing they cannot tell apart; the head's own turning, felt beside them, has that.
    """

    def __init__(self, dynamics, hz):
        s, i = dynamics.skeleton, dynamics.head
        self.head, self.hz, self.origin = i, hz, s.heads[i]
        self.apart = 2*s.bones[i].radius
        self.at = .5*(s.heads[i]+s.tails[i])-self.origin+np.array([[.5, 0, 0], [-.5, 0, 0]])*self.apart
        self.last = None

    def feel(self, rotations, positions):
        """(alike, apart), each a push in the head's own frame: in g, and in g per head's width."""
        frame = rotations[self.head]
        at = positions[self.head]+self.at@frame.T
        before, speed = self.last or (at, None)
        now = (at-before)*self.hz
        push = np.zeros_like(at) if speed is None else (now-speed)*self.hz/9.81
        self.last = at, now
        push = (push+[0., 1., 0.])@frame
        return push.mean(0), push[0]-push[1]


class Senses:
    """What the body feels at one sample, as one row of numbers per simulated pin."""

    def __init__(self, dynamics):
        self.d = d = dynamics
        self.names = np.eye(len(d.pins))
        self.peak = d.xp.host(d.constants["peak"])
        self.past = []
        self.ear = InnerEar(d, D.CONTROL_HZ)
        self.sways = Oscillators(13, D.CONTROL_HZ, NERVE)           # the weight off its goal, the lever, the head's turning, both ears
        self.ears = Ears(d, D.CONTROL_HZ)
        self.swings = Oscillators(len(d.pins), D.CONTROL_HZ, NERVE, RINGS_HZ[1:])

    def feel(self, rotations, positions, weight, shake, pending, landed):
        d, n = self.d, len(self.d.pins)
        level = d._heading(d.turn).T
        height = max(weight[1]-positions[[f[0] for f in d.feet], 1].min(), .3)
        slack = (d.target-d.angles)[d.pins]
        own = np.stack([slack*5, d.velocity[6:]/3], 1)
        self.past = (self.past+[own])[-MEMORY:]
        axes = d.skeleton.pin_axes(d.angles, rotations)[d.pins]
        arm = (positions[d.pin_bone]-weight)/height
        joint = np.zeros(n)
        joint[:] = [d._intent[1].rms[i-1] if i > 0 else 0. for i in d.skeleton_body]
        lean = [level@v for i in (d.chest, d.head) for v in d._lean.get(i, (np.zeros(3), np.zeros(3)))]
        ear, consequence = self.ear.feel(rotations, positions, pending, landed)
        off = (level@(weight-d.goal(rotations, positions)))[[0, 2]]*15
        lever = (level@(weight-d._center(rotations, positions))-d.lever_asked)[[0, 2]]*15
        alike, apart = self.ears.feel(rotations, positions)
        sways = self.sways.feel(np.concatenate([off, lever, ear[:3], alike*3, apart*10]))
        swings = self.swings.feel(own[:, 1])
        whole = np.concatenate([ear, off, (level@d._drift)[[0, 2]]*4, lever,
            lean[0]*5, lean[1], lean[2]*5, lean[3], (level@d.velocity[:3]), (level@d.velocity[3:6])*.5,
            [d.contact_n[row].sum()/(d.mass.sum()*9.81) for *_, row in d.feet], [1.]])
        return np.concatenate([own, self.past[0], (d.torque/self.peak)[:, None], axes@level.T, arm@level.T, joint[:, None]*300,
                               shake[:, None]/UNIT, consequence, np.tile(whole, (n, 1)), self.names,
                               swings.T, np.tile(sways.ravel(), (n, 1))], 1).clip(-8, 8)


class Reflex:
    """The trained network at work: felt now, answered for when the answer lands."""

    _chips = {}

    def __init__(self, dynamics, weights=None, *, tensors="compiled"):
        self.d, self.tensors = dynamics, tensors
        self.weights = dict(np.load(WEIGHTS)) if weights is None else weights
        self.senses = Senses(dynamics)
        self.pins = len(dynamics.pins)

    def __call__(self, felt):
        out = self.run(felt)*ANSWER
        return out[:, 0]*UNIT, np.clip(out[:, 1], 0, 1)

    def run(self, felt):
        felt = felt[:, :len(self.weights["We"])]                    # senses are only ever added at the end
        if self.tensors == "numpy":
            return reference(self.weights, felt[None])[0]
        key = felt.shape
        if key not in self._chips:
            self._chips[key] = build_forward(1, *felt.shape)
        chip = self._chips[key]
        from learning_chips import _feeds, _run
        values = {"x": felt, **ones(1, self.pins), **self.weights}
        return _run(chip.artifact, _feeds(chip, values))[chip.output_value_ids[0]]


def chips_directory():
    from .native import cache
    path = cache()/"reflex"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _importable():
    from .law import turing
    turing()
    if str(HERE.parent) not in sys.path:
        sys.path.append(str(HERE.parent))


def build_forward(batch, pins, features):
    _importable()
    from learning_chips import assemble_forward
    net, w = network(batch, pins, features), fresh(pins, features)
    r = np.random.default_rng(1)
    cases = [{"x": r.normal(size=(batch*pins, features)), **ones(batch, pins), **w} for _ in range(2)]
    return assemble_forward(net, cases, chips_directory()).native


def build_training(pins, features, *, rate=2e-3, case=False):
    """The network, its graph inverse, mean squared error and Adam, as one native chip.

    With `case`, the chip that learns one case's corrections; the same chip serves every case.
    """
    _importable()
    from learning_chips import MSE, AdamCard, assemble_forward, assemble_nn_chip, compile_loss_card, invert_forward
    net, w, where = (case_network if case else network)(BATCH, pins, features), fresh(pins, features), chips_directory()
    r = np.random.default_rng(1)
    if case:
        w.update({n: r.normal(size=s)*.1 for n, s in case_shapes(pins, features).items()})
    cases = [{"x": r.normal(size=(BATCH*pins, features)), **ones(BATCH, pins), **w} for _ in range(2)]
    ahead = assemble_forward(net, cases, where)
    back = invert_forward(ahead, where)
    pairs = [{k: r.normal(size=(BATCH*pins, 2)) for k in ("prediction", "target")} for _ in range(2)]
    return assemble_nn_chip(ahead, back, compile_loss_card(MSE, pairs, where), AdamCard(learning_rate=rate, clipping=1.), where)


class Trainer:
    def __init__(self, chip, weights, general=None):
        """`weights` learn. For a case chip they are its corrections, and `general` the weights they are laid on."""
        self.chip, self.pins = chip, chip.forward.network.ports[1].shape[1]
        self.names, self.general = tuple(weights), general or {}
        self.state = {**weights, **chip.initial_optimizer_state()}

    def step(self, x, target, rate):
        """One batch: (BATCH, pins, features) and (BATCH, pins, 2). Returns the loss it had."""
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        c = self.chip
        feeds = {"x": x.reshape(-1, x.shape[-1]), **ones(BATCH, self.pins), "target": target.reshape(-1, 2), **self.general,
                 **c.controls(learning=True), "learning_rate": np.float64(rate), **self.state}
        out = prepare_artifact_execution(c.artifact, {c.columns[k]: v for k, v in feeds.items()}).run().buffers
        self.state = {k: out[c.columns[k]].copy() for k in self.state}
        return float(np.ravel(out[c.columns["loss"]])[0])

    def weights(self):
        return {name: self.state[name].copy() for name in self.names}


# ------------------------------------------------------------------------------------------ practice
#: standing poses never practised on: what the network does with these is what it does with any pose
HELD_OUT = ("Arms crossed", "Holding a handbag", "Looking over shoulder", "Leaning forward slightly", "One hand touching hair")
STANDING = tuple(n for n, p in poses.POSES.items() if p.seat is None and p.planted == ("L", "R") and p.needs is None)
_solved = {}


def any_pose(skeleton, rng):
    """A stance nobody authored: two known poses mixed, bent, twisted and crouched at random, then balanced."""
    known = [n for n in STANDING if n not in HELD_OUT]
    a, b = (_solved.setdefault(n, poses.solve(skeleton, n)) for n in rng.choice(known, 2, replace=False))
    q = a.angles+rng.uniform()*(b.angles-a.angles)
    k = skeleton.pin_index
    bend = lambda name, most: q.__setitem__(k[name], q[k[name]]+math.radians(rng.uniform(-most, most)))
    for name, most in (("Spine/x", 10), ("Spine/y", 12), ("Spine/z", 7), ("Chest/x", 8), ("Chest/y", 10), ("Head/x", 12), ("Head/y", 20)):
        bend(name, most)
    for side in "LR":
        for name, most in (("UpperArm", 35), ("LowerArm", 40)):
            for letter in "xyz":
                if f"{name}.{side}/{letter}" in k:
                    bend(f"{name}.{side}/{letter}", most)
    crouch, apart = rng.uniform(0, 28), rng.uniform(0, 7)
    for side, s in (("L", 1), ("R", -1)):
        q[k[f"UpperLeg.{side}/x"]] -= math.radians(crouch)
        q[k[f"LowerLeg.{side}/x"]] += math.radians(2*crouch)
        q[k[f"Foot.{side}/x"]] -= math.radians(crouch)
        q[k[f"UpperLeg.{side}/z"]] += s*math.radians(apart)
    q = np.clip(q, skeleton.lower, skeleton.upper)
    q, turn = poses.balance(skeleton, q, np.eye(3), ("L", "R"), rounds=12)
    return poses.Placed(q, poses.ground(skeleton, q, turn, skeleton.floor), turn, [poses.Surface(skeleton.floor)], {})


def episode(skeleton, rng, weights=None, *, seconds=2.4, hardest=.42, stance=None):
    """One stance shoved about. Returns (felt, asked) with `asked` taken NERVE samples after `felt`, and whether it stood.

    With weights the network drives and the solve only says what it would do. Without, the solve drives through the
    same late nerves, unsteadied by random effort: what is on its way must not give away what will be asked.
    """
    p = stance or any_pose(skeleton, rng)
    d = D.Dynamics(skeleton, p.surfaces)
    d.place(p.angles, p.root, p.turn)
    d.balance, d.nerve = "intent" if weights is None else "reflex", NERVE
    if weights is not None:
        d.reflex = Reflex(d, weights, tensors="numpy")
    unsteady, wander = 0. if weights is not None else rng.uniform(0, UNSTEADY), np.zeros(len(d.pins))
    d.diary = diary = []
    shoves = sorted(rng.uniform(.3, seconds-.7, rng.integers(1, 3)))
    ticks, stood = int(seconds*D.CONTROL_HZ), True
    for i in range(ticks):
        if shoves and i/D.CONTROL_HZ >= shoves[0]:
            shoves.pop(0)
            way, hard = rng.uniform(0, 2*np.pi), rng.uniform(.05, hardest)
            d.velocity[[0, 2]] += hard*np.array([np.sin(way), np.cos(way)])
        wander = .95*wander+.3*unsteady*rng.normal(size=len(wander))
        d.unasked = wander
        d.step(1/D.CONTROL_HZ, 2)
        if d.root[1] < p.root[1]-.12:
            stood = False
            break
    if len(diary) <= NERVE+4:
        return np.zeros((0, len(d.pins), 1)), np.zeros((0, len(d.pins), 2)), stood
    felt = np.array([f for f, _ in diary[:-NERVE]], np.float32)
    asked = np.array([a for _, a in diary[NERVE:]], np.float32)
    return felt[4:], asked[4:], stood
