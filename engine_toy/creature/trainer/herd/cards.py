"""The two chips beside the body's own: what drives it and what it wants. Both are laws in tensor text, the same on NumPy as on a chip.

mind    one network for every animal, one cell at each joint and one for the brain (Turing's PerforatedRecurrentTransition). Each cell has a
        memory of its own, kept for the whole try, and hears its neighbours', everything carried by it, everything that carries it, and the brain's.
        It says where its joint should be, how firmly it is held there, and a push of its own. It starts out saying nothing: stand, held.
layers  six small layers that can be switched in on top of it, each only when it is needed. What switches them is a discriminator: every motion of the
        pose library has a token of its own, learned, and the discriminator reads the token of the motion asked for, and what the body senses and
        remembers, and opens or shuts each layer. A shut layer adds nothing; an open one costs a little (`open`, below).
score   what a body wants, tick by tick, and how far it is from an example when it is shown one (mirror neurons)."""
import numpy as np
from body import *
import kin
from creature import law as body_law, nerves, resonance, school
from src.common.tensors.abstract_nn.perforated_recurrent import PerforatedRecurrentTransition

MEMORY, DENDRITES, EVERY, GOALS, SAYS = 32, 24, 4, ("fall", "lie", "rise", "walk", "mirror"), 3
CELL = PerforatedRecurrentTransition(retain=.8)
JOINT, BRAIN = 4+11, 3+3+3+1+len(GOALS)+len(school.BRANCHES)+1
#: every motion drawn in library.py, by the kind of body it was drawn for; the first is for what has no example, such as how a horse should fall
IDENTITIES = ("its own way", "roll back (person)", "roll ahead (person)", "lie down (person)", "get up (person)", "walk (person)", "land (frog)", "lie down (frog)", "get up (frog)", "hop (frog)",
              "lie down (theropod)", "get up (theropod)", "walk (theropod)", "lie down (bird)", "get up (bird)", "walk (bird)", "lie down (horse)", "get up (horse)", "walk (horse)", "lie down (quadruped)", "get up (quadruped)", "walk (quadruped)",
              *(f"{how} ({kind})" for kind in ("person", "theropod", "bird", "horse", "quadruped") for how in ("walk slowly", "walk backwards")),      # new ones go last: a saved brain keeps its rows
              *(f"{how} (person)" for how in ("walk carrying", "walk with a lantern", "walk with a tool", "walk pistol ready", "walk aiming")))
TOKEN, LAYERS, RANK, SWITCH = 16, 6, 16, 24                                  # numbers in a token, switchable layers, how wide each is, how wide the discriminator is
PUSH = .5                                                                   # of a joint's peak, the most it says by itself
WANTS = "self", "ears", "horizon", "tip", "pain", "low", "behind", "effort", "mirror", "open"


def shapes():
    h, x = MEMORY, 5*MEMORY
    return {"J": (JOINT, h), "B": (BRAIN, h), "input_weight": (x, h), "recurrent_weight": (h, h), "hidden_bias": (1, h), "dendrite_input_weight": (x, DENDRITES), "dendrite_recurrent_weight": (h, DENDRITES),
            "dendrite_bias": (1, DENDRITES), "dendrite_gain": (1, DENDRITES), "dendrite_route": (DENDRITES, h), "output_weight": (h, SAYS), "direct_weight": (x, SAYS), "output_bias": (1, SAYS),
            "token": (len(IDENTITIES), TOKEN), "D": (TOKEN+BRAIN+h, SWITCH), "D_bias": (1, SWITCH), "gate": (SWITCH, LAYERS), "gate_bias": (1, LAYERS), "L": (2*h, LAYERS*RANK), "L_bias": (1, LAYERS*RANK), "L_out": (LAYERS*RANK, SAYS)}


def fresh(seed=0):
    r = np.random.default_rng(seed); w = {k: r.normal(size=s)/np.sqrt(s[0]) for k, s in shapes().items()}
    w["dendrite_gain"] = np.ones(shapes()["dendrite_gain"]); w["hidden_bias"] *= .1; w["dendrite_bias"] *= .3
    w["token"] *= np.sqrt(len(IDENTITIES)); w["gate_bias"] *= 0.; w["L_bias"] *= .3
    for k in ("output_weight", "direct_weight", "output_bias", "L_out"): w[k] = 0.*w[k]
    return w


def mind(xp, c, s, w, goal, identity):
    """(what each drive is told, every cell's memory after, how far open each layer is)."""
    n = c["lower"].shape[0]; h = s["hidden"]; span = c["upper"]-c["lower"]
    column = lambda a: a.reshape(n, 1)
    joint = xp.concatenate([column((2.*(s["q"]-c["lower"])/span-1.)), column((c["beat"]*.25*s["v"][6:]).tanh()), column(s["torque"]/c["peak"]), (c["feels"]@(s["contact_n"]*(1./c["weight"])).reshape(-1, 1)).tanh(), c["like"]], 1)
    turn = s["turn"]
    brain = xp.concatenate([turn[1:2], (s["v"][0:3].reshape(1, 3)@turn*(2./c["pace"])).tanh(), (s["v"][3:6].reshape(1, 3)@turn*(.5*c["beat"])).tanh(), (s["hips"][1:2]*(1./c["stands"])).reshape(1, 1), goal.reshape(1, len(GOALS)), c["lineage"], c["one"]], 1)
    e = (c["joints"]@(joint@w["J"])+c["brain"]@(brain@w["B"])).tanh()
    x = xp.concatenate([e, c["near"]@h, c["borne"]@h, c["bears"]@h, c["everyone"]@h], 1)
    said, memory = CELL.forward(x, h, **{k: w[k] for k in shapes() if k.startswith(("input_", "recurrent_", "hidden_", "dendrite_", "output_", "direct_"))}, dendrite_mask=c["mask"])
    asked = xp.concatenate([identity.reshape(1, len(IDENTITIES))@w["token"], brain, h[0:1]], 1); call = ((asked@w["D"]+w["D_bias"]).tanh()@w["gate"]+w["gate_bias"]).tanh()
    gates = s["gates"]+c["quickly"]*(.5+.5*call.reshape(LAYERS)-s["gates"])                          # a layer takes a moment to open or shut
    said = said+((xp.concatenate([memory, e], 1)@w["L"]+w["L_bias"]).tanh()*(gates.reshape(1, LAYERS)@c["layer"]))@w["L_out"]
    y = c["joints"].swapaxes(0, 1)@said
    place, firm, push = (y[:, i:i+1].reshape(n) for i in range(3))
    there, held = c["rest"]+.5*span*place.tanh(), .5+.5*(firm+1.5).tanh()
    return s["q"]+held*(there-s["q"])+(PUSH*c["peak"]/c["stiffness"])*push.tanh(), memory, gates


def places(xp, plan, c, q, hips, turn, v):
    """Every joint's frame and spot, and how fast each turns: the first lines of law.tick."""
    frame, pivot, spin = turn.reshape(1, 3, 3), hips.reshape(1, 3), v[3:6].reshape(1, 3)
    for rows, before in plan["levels"]:
        R = frame[before]; axis = body_law.carry(xp, R, c["axis"][rows])
        pivot = xp.concatenate([pivot, pivot[before]+body_law.carry(xp, R, c["offset"][rows])]); spin = xp.concatenate([spin, spin[before]+axis*v[6:][rows].reshape(-1, 1)])
        frame = xp.concatenate([frame, xp.einsum("bij,bjk->bik", R, body_law.rotations(xp, c["axis"][rows], q[rows]))])
    return frame, pivot, spin


def above(x): return .5*(x+(x*x+1e-18).sqrt())
def over(x): return x/(1.+x)


def score(xp, plan, c, s, counts, show):
    """(what is lacking in all, each of WANTS, and the jolts' two memories after)."""
    frame, pivot, spin = places(xp, plan, c, s["q"], s["hips"], s["turn"], s["v"]); n = c["lower"].shape[0]; tall = c["tall"]; turn = s["turn"]
    body = plan["body"]; m = len(body); com = pivot[body]+body_law.carry(xp, frame[body], c["com"])
    middle, trunk = (c["share"]@com), (c["trunk_share"]@com)
    off = (middle-trunk)@turn-c["apart"]                                                             # the two centres, as the body itself sees them
    lean = .5*(1.-turn[1, 1:2])
    whirl = spin[plan["head"]]*(.5*c["beat"]); up = frame[plan["head"]].reshape(3, 3)[1, 1:2]
    # aware.hurt: impact on each part over the body's own weight, overextended, overexerted, jerked; what counts is what arena.h counts
    blow = above((c["on_part"]@s["contact_n"].reshape(-1, 1)).reshape(n+1)*(1./c["weight"])-1.)
    past = (above(c["lower"]-s["q"])+above(s["q"]-c["upper"]))/(c["upper"]-c["lower"])
    strain = (s["torque"]*s["torque"]/(c["peak"]*c["peak"])+1e-18).sqrt()
    fast = c["beat"]*s["v"][6:]; quick = s["quick"]+c["quickly"]*(fast-s["quick"]); slow = s["slow"]+c["slowly"]*(fast-s["slow"]); jerk = (quick-slow)*(quick-slow)
    ache = above(blow-.5).sum()+above(past-.5).sum()+above(strain-.9).sum()+above(jerk-.5).sum()
    stands = s["hips"][1:2]*(1./c["stands"]); short = above(1.-stands)
    speed = s["v"][0:3].reshape(1, 3)@turn[:, 2:3]*(1./c["pace"]); slack = above(1.-speed.reshape(1)*2.)
    d, e, f = s["q"]-show["q"], turn-show["turn"], stands-show["high"]; g = (s["torque"]-show["torque"])/c["peak"]
    mirror = (d*d).sum()*(4./c["n"])+(e*e).sum()+(f*f).sum()*4.+(g*g).sum()*(.25/c["n"])
    lacks = xp.concatenate([over((off*off).sum()*(100./(tall*tall))).reshape(1)+over(lean*(1./.15)), over((whirl*whirl).sum()).reshape(1), .5*(1.-up), lean,
                            (ache+(ache*ache+1.).sqrt()).log().reshape(1), short*short*4.+lean, slack*slack, ((s["torque"]/c["peak"])*(s["torque"]/c["peak"])).sum().reshape(1)*(1./c["n"]), mirror.reshape(1), s["gates"].sum().reshape(1)*(1./LAYERS)])
    return (lacks*counts).sum().reshape(1), lacks, quick, slow


def facts(d, name):
    """A body's constants for both, and the tables its tensors are routed by."""
    k = d.constants; n = len(d.pins); p = len(d.contact_n); parent = [int(b)-1 for b in d.plan["before"]]; near, up, down = (a[:n+1, :n+1] for a in nerves.lines(parent))
    tall, beat, weight = d.tall, d.beat, float(d.mass.sum()*9.81); frame, pivot, _ = places(body_law.NumPy, d.plan, k, np.zeros(n), np.array(d.skeleton.heads[0], float), np.eye(3), np.zeros(6+n))
    com = pivot[d.plan["body"]]+k["com"]; share = (d.mass/d.mass.sum())[None]; trunk = np.zeros((1, len(d.mass))); trunk[0, d.trunk] = d.mass[d.trunk]; trunk /= trunk.sum()
    depth = np.zeros(n)
    for i in range(n): depth[i] = depth[parent[i]]+1 if parent[i] >= 0 else 1
    like = np.c_[(pivot[1:]-pivot[0])/tall, k["axis"], k["upper"]-k["lower"], np.log(k["peak"]/(weight*tall)), np.log(k["stiffness"]/(weight*tall)), depth/10, np.ones(n)]          # nerves.describe
    on = np.zeros((n+1, p)); on[d.plan["contact"], np.arange(p)] = 1.
    head = int(max(np.flatnonzero(np.array(d.pin_bone) == d.head), default=-1))+1
    plan = {**d.plan, "head": np.array([head])}; dt = d.sample/2
    c = {**{a: np.asarray(k[a], float) for a in ("lower", "upper", "peak", "stiffness", "axis", "offset", "com")}, "like": like, "near": near, "borne": up, "bears": down, "everyone": np.outer(np.ones(n+1), np.eye(n+1)[0]),
         "joints": np.eye(n+1)[:, 1:], "brain": np.eye(n+1)[:, :1], "feels": np.tril(np.ones(1))*0+on[1:], "lineage": school.lineage(kin.CAST[name][1])[None], "one": np.ones((1, 1)), "mask": (np.random.default_rng(7).random((1, DENDRITES)) < .75)*1., "rest": np.zeros(n), "layer": np.repeat(np.eye(LAYERS), RANK, 1),
         "share": share, "trunk_share": trunk, "apart": share@com-trunk@com, "on_part": on}
    plain = {"n": float(n), "beat": float(beat), "weight": weight, "tall": float(tall), "pace": float(tall**.5), "stands": float(d.skeleton.heads[0][1]), "quickly": float(1-np.exp(-dt/beat/QUICK)), "slowly": float(1-np.exp(-dt/beat/SLOW))}
    return plan, c, plain
from creature.aware import QUICK, SLOW
class Plain(resonance._Plain):
    """NumPy speaking the words above: what each chip is held against."""
    tanh, log = lambda x: np.tanh(x), lambda x: np.log(x)
def plain_(a): return np.array(a, float).view(Plain)
