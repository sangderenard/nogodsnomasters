"""Cancelling a body's shake: what every joint's LOCATION is doing at its resonance, and the force that opposes it.

A window of joint locations goes through an FFT. The band's power is how hard each joint shakes (RMS). One
sample's turn of a bin's phase is the shake's true frequency, between bins as well as on them, so the shake can
be carried forward to the moment a drive will answer it. The force that opposes it there is the compensation vector. It
is held, turning at the shake's own frequency, and grows by what shake is left, so a steady shake is cancelled
and not only damped. The joints' lever arms make it drive torque.

`Settler` is the whole of it: the FFT of where every node is, the force that would settle each, and those forces put on every
joint that has a lever on them, through the feet to the ground. `Canceller` is the first, simpler one: each force goes only to
the joints between its node and the hips. The trained reflex learned with it and keeps it.

`phasors`, `cancel` and `settling` are laws like law.py's: fixed shapes, no branches, the same text on NumPy and AbstractTensor.
"""
from __future__ import annotations

import math
import tempfile
from pathlib import Path

import numpy as np

from . import law

#: samples looked at, and the bins that are shake: below them is sway and the pose itself, which balance owns
WINDOW, BINS = 32, (2, 12)
#: how much of the shake's own inertia force is put against it, how much of that is added to the held vector every
#: sample and how much of the held vector is let go, and the least shake worth answering (m, RMS)
GAIN, GATHER, RELEASE, LEAST = .3, .2, .02, 2e-5


def basis(window=WINDOW, bins=BINS):
    """The windowed transform about the window's middle, as real tables: samples by bins."""
    n = np.arange(window)-.5*(window-1)
    hann = .5+.5*np.cos(2*np.pi*n/window)
    turn = 2*np.pi*np.arange(*bins)/window
    return {"cos": hann[:, None]*np.cos(np.outer(n, turn)), "sin": -hann[:, None]*np.sin(np.outer(n, turn)), "turn": turn,
            "hann": hann, "at": n, "power": 2./(window*(hann**2).sum()), "half": .5*(window-1)}


def phasors(xp, k, x):
    """Real and imaginary parts, (bins, signals), of a window (samples, signals)."""
    return k["cos"].swapaxes(0, 1) @ x, k["sin"].swapaxes(0, 1) @ x


def cancel(xp, k, now, before, lead):
    """(RMS, velocity per sample at `lead` samples from now, the same a quarter turn on, turn per sample) of each signal's shake.

    `now` and `before` are windows one sample apart. Every bin that sees the shake gives its own estimate of it,
    and they are averaged by power, so nothing is chosen by a comparison.
    """
    a, b = phasors(xp, k, now)
    c, d = phasors(xp, k, before)
    power = a*a+b*b
    bins, signals = power.shape
    # how far past its own bin's turn each phase went in the one sample: the shake's offset from the bin
    size = xp.sqrt(power*(c*c+d*d))+1e-30
    re, im = (a*c+b*d)/size, (b*c-a*d)/size
    cos1, sin1 = xp.cos(k["turn"]).reshape(bins, 1), xp.sin(k["turn"]).reshape(bins, 1)
    slip = im*cos1-re*sin1
    slip = slip+slip*slip*slip/6.
    most = 1.5*k["bin"]
    slip = xp.minimum(most+0.*slip, xp.maximum(-1.*most+0.*slip, slip))
    turn = k["turn"].reshape(bins, 1)+slip
    # the window's own gain that far off the bin
    samples = k["at"].shape[0]
    gain = xp.sum(k["hann"].reshape(samples, 1, 1)*xp.cos(k["at"].reshape(samples, 1, 1)*slip.reshape(1, bins, signals)), axis=0)
    ahead = turn*(k["half"]+lead)
    u, v = xp.cos(ahead), xp.sin(ahead)
    # d/dt of 2/gain Re((a+ib) e^(i turn t)), at the moment asked for
    speed, quarter = -2.*turn*(a*v+b*u)/gain, -2.*turn*(a*u-b*v)/gain
    near = 1.-slip*slip/(most*most)                 # a bin that far off hardly sees the shake: leave it out
    weight = power*power*near*near
    total = xp.sum(weight, axis=0)+1e-300
    return (xp.sqrt(k["power"]*xp.sum(power, axis=0)), xp.sum(weight*speed, axis=0)/total, xp.sum(weight*quarter, axis=0)/total, xp.sum(weight*turn, axis=0)/total)


def lever_torque(xp, axes, pins_at, joints_at, carries, force):
    """What forces at joint locations ask of each pin: axis . (arm x force), over the joints it carries."""
    n, j = axes.shape[0], joints_at.shape[0]
    arm = joints_at.reshape(j, 1, 3)-pins_at.reshape(1, n, 3)
    push = force.reshape(j, 1, 3)+0.*arm
    return xp.sum(xp.sum(xp.cross(arm, push)*axes.reshape(1, n, 3), axis=2)*carries, axis=0)


class Canceller:
    """Watches a body's joint locations and answers with a setpoint offset for every simulated pin."""

    def __init__(self, dynamics, hz, *, lead=1., tensors="numpy"):
        self.d, self.hz, self.lead, self.gain, self.gather = dynamics, float(hz), float(lead), GAIN, GATHER
        self.xp = xp = law.tensors(tensors)
        self.k = {name: xp.array(value) for name, value in basis().items()}
        self.k["bin"] = 2*np.pi/WINDOW
        d = dynamics
        self.joints = d.bodies[1:]                         # the hips are the body's root, not a joint
        self.carries = d.carries[1:]
        self.stiffness = xp.host(d.constants["stiffness"])
        self.reset()

    def reset(self):
        self.seen, self.window = 0, np.zeros((WINDOW+1, 3*len(self.joints)))
        self.rms, self.hertz, self.force = np.zeros(len(self.joints)), np.zeros(len(self.joints)), np.zeros((len(self.joints), 3))
        self.held = np.zeros((2, len(self.joints), 3))      # the held vector, and itself a quarter turn on

    def watch(self, rotations, positions):
        """One more sample. Returns the setpoint offset (rad) of each simulated pin, zero until the window is full."""
        d, xp = self.d, self.xp
        self.window = np.roll(self.window, -1, axis=0)
        at = positions[self.joints]
        self.window[-1] = (at-positions[0]).ravel()
        self.seen += 1
        if self.seen <= WINDOW:
            return np.zeros(len(d.pins))
        middle = self.window.mean(0)
        rms, speed, quarter, turn = map(xp.host, cancel(xp, self.k, xp.array(self.window[1:]-middle), xp.array(self.window[:-1]-middle), self.lead))
        rms, speed, quarter, turn = (x.reshape(-1, 3) for x in (rms, speed, quarter, turn))
        self.rms = np.sqrt((rms**2).sum(1))
        self.hertz = (turn*rms**2).sum(1)/np.maximum((rms**2).sum(1), 1e-30)*self.hz/(2*np.pi)
        heed = self.rms/(self.rms+LEAST)
        against = -self.gain*d.mass[1:, None]*turn*self.hz**2*heed[:, None]*np.array([speed, quarter])
        real, imaginary = self.held
        c, s = np.cos(turn), np.sin(turn)
        self.held = (1-RELEASE)*np.array([c*real+s*imaginary, c*imaginary-s*real])+self.gather*against
        self.force = against[0]+self.held[0]
        axes = d.skeleton.pin_axes(d.angles, rotations)[d.pins]
        torque = xp.host(lever_torque(xp, xp.array(axes), xp.array(positions[d.pin_bone]), xp.array(at), xp.array(self.carries), xp.array(self.force)))
        return torque/self.stiffness


# ------------------------------------------------------------------------------------------ the whole body's answer
#: the bins it answers (7.5 to 30 Hz), how many samples ago the shake must have been the same one, how much of what is
#: found goes into the answer every sample, how sure it must be of that (the power its likeness is raised to: every joint
#: has its own likeness, so one that is unsure no longer holds the others back), how much of a joint's strength it may use, and the rounds of its two solves
#: (with 72 joints 24 rounds stop .4% short, where rounding decides the rest; 96 have settled to 1e-12)
ANSWERS, LAG, TAKE, SURE, STRENGTH, ROUNDS, BASE_ROUNDS = (2, 8), 16, .6, 1, .25, 96, 12

#: how fast a slow rock's momentum is taken out (1/s): at 5 and more it overdoes it and they never come to rest
STOP = 2.


def tables(nodes, pins, window=WINDOW, lag=LAG):
    """The constants of `settling`: the transform at four moments of one history, and what picks its columns apart."""
    k, n = basis(window, ANSWERS), np.arange(window)-.5*(window-1)
    level = np.eye(window)-1/window-np.outer(n, n)/(n@n)                              # a pose, and its drift, are not shake
    out = {}
    for name, end in (("now", 0), ("before", 1), ("was", lag), ("earlier", lag+1)):
        first = lag+1-end
        for part in ("cos", "sin"):
            wide = np.zeros((ANSWERS[1]-ANSWERS[0], window+lag+1))
            wide[:, first:first+window] = k[part].T @ level
            out[f"{part}_{name}"] = wide
    end = np.arange(window)-(window-1.)                                              # how fast it is going at the end of a parabola through it
    going = np.zeros((1, window+lag+1))
    going[0, lag+1:] = np.linalg.pinv(np.stack([np.ones(window), end, end*end], 1))[1]
    most = 1.5*2*np.pi/window
    slip = np.linspace(-most, most, 400)
    powers = np.stack([(slip/most)**(2*i) for i in range(7)], 1)
    fit = np.linalg.lstsq(powers, (k["hann"][:, None]*np.cos(np.outer(n, slip))).sum(0), rcond=None)[0]
    signals = 3*nodes+3*pins
    pick = np.eye(signals)
    out.update(going=going, turn=k["turn"][:, None], turn_cos=np.cos(k["turn"])[:, None], turn_sin=np.sin(k["turn"])[:, None], gain=fit[:, None],
               pick_x=pick[:, :nodes], pick_y=pick[:, nodes:2*nodes], pick_z=pick[:, 2*nodes:3*nodes], pick_mine=pick[:, 3*nodes:3*nodes+pins], pick_known=pick[:, 3*nodes+pins:3*nodes+2*pins], pick_turn=pick[:, 3*nodes+2*pins:],
               side=np.eye(3), six=np.eye(6), every=np.eye(pins), bins=np.ones((1, ANSWERS[1]-ANSWERS[0])))
    return out


#: the corners of a cube that make a tetrahedron: four equal weights there have the same moment about every axis
CORNERS = np.array([(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)], float)


def ghosts(mass, com, tensor):
    """(parts, 4, 3): four places on every part where a quarter of its mass each gives its mass, its middle and its whole
    moment of inertia. So what follows nodes alone knows how every limb turns, exactly."""
    out = []
    for m, c, i in zip(mass, com, tensor):
        spread, way = np.linalg.eigh((.5*np.trace(i)*np.eye(3)-i)/m)
        out.append(c+CORNERS*np.sqrt(np.maximum(spread, 0.)) @ way.T)
    return np.array(out)


def scales(build, hz):
    """What `settling` and the counterweights need of a body's size: (its weight's height, the hips' snag, how fast a rock is stopped, the sample rate)."""
    tall = build[1]
    return {"size": np.full((1, 1), float(tall)), "snag": 1e-6*np.diag([1., 1., 1., tall**2, tall**2, tall**2]), "stop": np.full((1, 1), STOP/math.sqrt(tall)), "rate": np.full((1, 1), float(hz))}


def _carried(k, moment, before, hist, lead, window=WINDOW, quarter=False):
    """(place, speed, acceleration) of every signal's shake, `lead` samples past the window's end, a sample as the unit of
    time, and its power: `cancel` said in products alone."""
    a, b, c, d = k["cos_"+moment] @ hist, k["sin_"+moment] @ hist, k["cos_"+before] @ hist, k["sin_"+before] @ hist
    power, most = a*a+b*b, 1.5*2*math.pi/window
    size = (power*(c*c+d*d)).sqrt()+1e-30
    slip = ((b*c-a*d)*k["turn_cos"]-(a*c+b*d)*k["turn_sin"])/size
    slip = slip+slip*slip*slip/6.
    far = slip*slip/(most*most)
    inside = 1./(1.+far*far*far*far)                                                 # as good as a limit, and it has a slope
    slip, far = slip*inside, far*inside*inside
    gain = 0.*far+k["gain"][6]
    for i in (5, 4, 3, 2, 1, 0):
        gain = gain*far+k["gain"][i]
    turn = k["turn"]+slip
    ahead = turn*(.5*(window-1)+lead)
    u, v = ahead.cos(), ahead.sin()
    place, speed = 2.*(a*u-b*v)/gain, -2.*turn*(a*v+b*u)/gain
    near = 1.-far
    weight = power*power*near*near
    total = k["bins"] @ weight+1e-60
    whole = lambda each: (k["bins"] @ (weight*each))/total
    if not quarter:
        return whole(place), whole(speed), -1.*whole(turn*turn*place), k["bins"] @ power
    aside = 2.*(a*v+b*u)/gain                                                       # the same shake a quarter turn on
    return (whole(place), whole(speed), -1.*whole(turn*turn*place)), (whole(aside), whole(turn*place), -1.*whole(turn*turn*aside))


def needing(**k):
    """The force each node would need to be still (N): (1, 3 nodes), along x, then y, then z."""
    return -1.*_carried(k, "now", "before", k["hist"], 1.)[2] @ k["to_needs"]*(k["rate"]*k["rate"])


def _solved(a, b, eye, ones, rounds):
    """a x = b for a positive a, by conjugate gradients, each column at its own pace: products alone, so it compiles."""
    scale = 1./(ones @ (a*eye)).transpose(0, 1)
    x = 0.*b
    left = b
    ready = scale*left
    way = ready
    had = ones @ (left*ready)
    for _ in range(rounds):
        out = a @ way
        step = had/(ones @ (way*out)+1e-60)
        x = x+step*way
        left = left-step*out
        ready = scale*left
        have = ones @ (left*ready)
        way = ready+have/(had+1e-60)*way
        had = have
    return x


def planted(side, six, snag, ones_6, axes, pins_at, nodes_at, spots, root, carries, spot_carries, load):
    """How far every node goes for a turn of each joint, axis x arm: with the loaded feet staying put, the same with the
    hips held instead, and for a move or turn of the hips, each as three tables (x, y, z) of node by joint; and how the hips
    follow."""
    u = [(axes @ side[:, i:i+1]).transpose(0, 1) for i in range(3)]
    p = [(pins_at @ side[:, i:i+1]).transpose(0, 1) for i in range(3)]

    def levers(at, held):
        x, y, z = [at @ side[:, i:i+1] for i in range(3)]
        x, y, z = x-p[0], y-p[1], z-p[2]
        return (u[1]*z-u[2]*y)*held, (u[2]*x-u[0]*z)*held, (u[0]*y-u[1]*x)*held

    def base(at):
        x, y, z = [(at-root) @ side[:, i:i+1] for i in range(3)]
        e, one = [six[i:i+1] for i in range(6)], 0.*x+1.
        return one @ e[0]+z @ e[4]-y @ e[5], one @ e[1]-z @ e[3]+x @ e[5], one @ e[2]+y @ e[3]-x @ e[4]

    feet, under = levers(spots, spot_carries), base(spots)
    stuck = snag
    asked = 0.
    for b, j in zip(under, feet):
        stuck, asked = stuck+b.transpose(0, 1) @ (load*b), asked+b.transpose(0, 1) @ (load*j)
    follow = _solved(stuck, -1.*asked, six, ones_6, BASE_ROUNDS)                      # how the hips give way so the feet do not
    hung, carried = levers(nodes_at, carries), base(nodes_at)
    return [j+b @ follow for j, b in zip(hung, carried)], hung, carried, follow


def settling(hist, axes, pins_at, nodes_at, spots, root, carries, spot_carries, load, mass, rotor, stiffness, damping, most, ones_n, ones_6, **k):
    """The torque every joint owes the shake (1, pins).

    The nodes are every part's `ghosts`, so its own moment is in them. `hist` is where every node was, what this answered, what
    else was knowingly pushed, and how every joint was turned. Each node's phasors say where its shake will be, how fast and how
    hard it is being thrown. What throws the nodes, put on every joint that has a lever on them with the loaded feet staying put,
    and each joint's own spring and damper at the turn it feels, say what must be driving it. What is
    already pushed on purpose is taken out. What is left, if it was the same LAG samples ago, is answered.
    """
    reach, _, _, _ = planted(k["side"], k["six"], k["snag"], ones_6, axes, pins_at, nodes_at, spots, root, carries, spot_carries, load)
    pulls = [j.transpose(0, 1) for j in reach]
    inertia = 0.
    for j, pull in zip(reach, pulls):
        inertia = inertia+pull @ (mass*j)
    heft = ones_n @ (inertia*k["every"]) @ ones_n.transpose(0, 1)
    inertia = inertia+k["every"]*rotor
    heft = heft/rotor.shape[1]

    def on_joints(row):
        """A node vector, weighed and put on every joint's lever."""
        out = 0.
        for pull, pick in zip(pulls, (k["pick_x"], k["pick_y"], k["pick_z"])):
            out = out+pull @ (mass*(row @ pick).transpose(0, 1))
        return out

    rate = k["rate"]
    seen = [*_carried(k, "now", "before", hist, 1., quarter=True), *_carried(k, "was", "earlier", hist, 1.+LAG, quarter=True)]
    causes = []
    for place, speed, thrown in seen:
        turned, rushed, spun = place @ k["pick_turn"], (speed @ k["pick_turn"])*rate, (thrown @ k["pick_turn"])*rate*rate
        need = on_joints(thrown*rate*rate).transpose(0, 1)+rotor*spun+stiffness*turned+damping*rushed
        causes.append(need-place @ k["pick_mine"]-place @ k["pick_known"])
    # every joint has its own: how far what drives it now is what drove it LAG samples ago, both ends of its turn compared
    now, aside, was, away = causes
    same, a, b = now*was+aside*away, now*now+aside*aside, was*was+away*away
    trust = .5*(same+(same*same).sqrt())/(.5*(a+b+((a-b)*(a-b)).sqrt())+1e-30)
    sure = trust
    for _ in range(SURE-1):
        sure = sure*trust
    want = (1.-TAKE)*(seen[0][0] @ k["pick_mine"])-TAKE*sure*now
    # a rock is too slow to be a shake: over the window it is a node going somewhere. Its momentum, stopped at STOP a second
    want = want-k["stop"]*on_joints((k["going"] @ hist)*rate).transpose(0, 1)
    # a joint gives what it has; what it is short of goes to the others, as far as they move the same nodes
    given = _within(want, most)
    short = want-given
    full = short*short/(short*short+1e-6*most*most)
    both = full.transpose(0, 1) @ full
    missed = _solved(inertia*both+k["every"]*(heft*(1.-full))+k["every"]*(1e-9*heft), (full*short).transpose(0, 1), k["every"], ones_n, ROUNDS)
    return _within(given+(1.-full)*(missed.transpose(0, 1) @ inertia), most)


def _within(x, most):
    """x no larger than `most` either way."""
    return .5*(((x+most)*(x+most)).sqrt()-((x-most)*(x-most)).sqrt())


class Settler:
    """Watches a body's nodes and answers with a setpoint offset for every simulated pin."""

    def __init__(self, dynamics, hz, *, tensors="numpy", take=True):
        d = self.d = dynamics
        self.hz, self.lead, self.take = float(hz), 1., take
        self.nodes, self.pins = 4*len(d.bodies), len(d.pins)
        self.ghosts = ghosts(d.mass, d.com, d.tensor)
        c = {name: np.asarray(v, float) for name, v in d.constants.items()}
        self.stiffness = c["stiffness"]
        self.k = {**tables(self.nodes, self.pins), **scales((d.heavy, d.tall), self.hz), "ones_n": np.ones((1, self.pins)), "ones_6": np.ones((1, 6)),
                  "carries": np.repeat(np.asarray(d.carries, float), 4, 0), "spot_carries": c["touch_carries"], "mass": np.repeat(np.asarray(d.mass, float), 4)[:, None]/4,
                  "rotor": c["rotor"][None], "stiffness": c["stiffness"][None], "damping": c["damping"][None], "most": STRENGTH*c["peak"][None]}
        self.reset()
        self.solve = _native(self) if tensors == "compiled" else lambda **now: np.asarray(settling(**{n: np.asarray(v).view(_Plain) for n, v in {**self.k, **now}.items()}))

    def reset(self):
        self.seen, self.rms = 0, np.zeros(len(self.d.bodies)-1)
        self.hist = np.zeros((WINDOW+LAG+1, 3*self.nodes+3*self.pins))
        self.torque = np.zeros(self.pins)

    def nodes_at(self, rotations, positions):
        b = self.d.bodies
        return (positions[b][:, None]+np.einsum("bij,bgj->bgi", rotations[b], self.ghosts)).reshape(-1, 3)

    def now(self, rotations, positions):
        """What `settling` is told that changes: the levers and the load on every foothold."""
        d = self.d
        body = d.bodies[d.contact_body]
        spots = positions[body]+np.einsum("bij,bj->bi", rotations[body], d.contact_at)
        load = np.maximum(d.contact_n, 0.)
        return {"hist": self.hist, "axes": d.skeleton.pin_axes(d.angles, rotations)[d.pins], "pins_at": positions[d.pin_bone], "nodes_at": self.nodes_at(rotations, positions), "spots": spots,
                "root": positions[:1], "load": (load/max(load.sum(), d.felt))[:, None]}

    def watch(self, rotations, positions):
        """One more sample. Returns the setpoint offset (rad) of each simulated pin, zero until it has seen enough."""
        d = self.d
        hidden = d.unasked if np.ndim(d.unasked) else 0.                                # a tremor is not known to whoever has it
        known = (d.sway[d.pins]-hidden)*self.stiffness-self.torque
        self.hist = np.roll(self.hist, -1, axis=0)
        self.hist[-1] = np.r_[self.nodes_at(rotations, positions).T.ravel(), self.torque, known, d.angles[d.pins]]
        self.seen += 1
        self.torque = np.zeros(self.pins)
        if self.take and self.seen > WINDOW+LAG and d.contact_n.sum() > d.felt:
            self.torque = self.solve(**self.now(rotations, positions)).ravel().copy()
        a, b = (self.k[f"{part}_now"] @ self.hist[:, :3*self.nodes] for part in ("cos", "sin"))
        self.rms = np.sqrt((basis(WINDOW, ANSWERS)["power"]*(a*a+b*b).sum(0)).reshape(3, -1, 4).sum((0, 2))/4)[1:]
        return self.torque/self.stiffness


class _Plain(np.ndarray):
    """NumPy speaking the few words the law uses."""
    sqrt, sin, cos = lambda x: np.sqrt(x), lambda x: np.sin(x), lambda x: np.cos(x)
    transpose = lambda x, a, b: np.swapaxes(x, a, b)


_chips, _chips_at = {}, None


def network(said, shapes):
    law.turing()
    from learning_chips import Network, Port
    return Network(f"creature_{said.__name__}", said, tuple(Port(n, s, n in ("hist", "away")) for n, s in shapes.items()))


def chip(fixed, now, said=None, vary=None):
    """A law as one native chip, for bodies of this many nodes, pins and footholds; `now` is one body standing, and
    `vary(random numbers, what it is given)` makes the bodies it is held to the NumPy law on."""
    from learning_chips import assemble_forward

    global _chips_at
    _chips_at = _chips_at or tempfile.TemporaryDirectory(prefix="creature-chips-")     # built anew by every program, so no two may share a place
    said, vary = said or settling, vary or (lambda r, given: {"hist": 1e-3*np.min(given.get("size", 1.))*r.normal(size=given["hist"].shape)})
    r = np.random.default_rng(0)

    def case():
        load = r.random(now["load"].shape)*(now["load"] > 0)
        given = {**fixed, **now, "load": load/load.sum()}
        return {n: np.ascontiguousarray(v, float) for n, v in {**given, **vary(r, given)}.items()}

    cases = [case(), case()]
    shapes = {n: v.shape for n, v in cases[0].items()}
    key = (said.__name__, *shapes.items())
    if key not in _chips:
        _chips[key] = assemble_forward(network(said, shapes), cases, Path(_chips_at.name)).native
    return _chips[key]


def _native(settler):
    from learning_chips import _feeds, _run
    d = settler.d
    now = settler.now(*d.skeleton.forward(d.angles, d.root, d.turn))
    if not now["load"].any():
        now["load"] = now["load"]+1.
    fixed = {n: np.ascontiguousarray(v) for n, v in settler.k.items()}
    made = chip(fixed, now)
    return lambda **now: _run(made.artifact, _feeds(made, {**fixed, **{n: np.ascontiguousarray(v, float) for n, v in now.items()}}))[made.output_value_ids[0]]
