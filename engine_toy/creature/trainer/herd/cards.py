"""What drives a body and what it wants, as laws in tensor text, the same on NumPy as on a chip. A tick is three of them in a row:

    mind   every tick: the network. It senses, sees and remembers, and says twelve things of every joint and nine of the whole body
    will   the first of every pair of ticks: the creatures' own control step (control.py), balance solver and all, steered by what was said
    move   every tick: the solver's answer, the example's own forces, the network's spring and its push, each let through as much as was said, into creature/law.py

mind    one network for every animal, one cell at each joint and one for the brain (Turing's PerforatedRecurrentTransition). Each cell has a
        memory of its own, kept for the whole try, and hears its neighbours', everything carried by it, everything that carries it, and the brain's.
        It starts out saying nothing, and then the balance solver has the body, exactly as it was written.
sight   each eye throws 32 x 32 rays fixed in the head (aware.SEE's own law of what a ray says: a floor light and dark in slow waves, a bright sky), and the
        image goes in raw. In some tries a mirror stands before it, and there the rays end on its own body, moving as it moves.
layers  six small layers that can be switched in on top of it, each only when it is needed. What switches them is a discriminator: every motion of the
        pose library has a token of its own, learned, and the discriminator reads the token of the motion asked for, and what the body senses and
        remembers, and opens or shuts each layer. A shut layer adds nothing; an open one costs a little (`open`, below). A seventh gate is the example's:
        its pose and the forces it takes come in as a signal, and how relevant the discriminator finds it scales both what they do and what is learned from them.
score   what a body wants, tick by tick, and how far it is from an example when it is shown one (mirror neurons)."""
import numpy as np
from body import *
import kin
from creature import law as body_law, nerves, resonance, school
from src.common.tensors.abstract_nn.perforated_recurrent import PerforatedRecurrentTransition

MEMORY, DENDRITES, EVERY, GOALS = 32, 24, 4, ("fall", "lie", "rise", "walk", "mirror")
#: what is said of every joint: where it should be, how firm, a push of its own, how much of the solver, the laws that take a strength for each (steer.LAWS), and how
#: much of the example's forces and of its pose. The brain's own row says instead how much the one sum cares for each thing, and where the weight is to be
SAID = "place", "firm", "push", "share", "brace", "yields", "slack", "let_go", "crouch", "settle", "copy_force", "copy_pose"
CARES = "weight", "height", "chest", "head", "pose"; WHOLE = (*CARES, "ahead", "aside", "high", "crouched"); SAYS = len(SAID)
RAYS, GLANCE = 32, 16                                                        # rays across and down an eye, and how many numbers an image is taken in as
CELL = PerforatedRecurrentTransition(retain=.8)
JOINT, BRAIN = 4+11+3, 3+3+3+1+len(GOALS)+len(school.BRANCHES)+1
#: every motion drawn in library.py, by the kind of body it was drawn for; the first is for what has no example, such as how a horse should fall
IDENTITIES = ("its own way", "roll back (person)", "roll ahead (person)", "lie down (person)", "get up (person)", "walk (person)", "land (frog)", "lie down (frog)", "get up (frog)", "hop (frog)",
              "lie down (theropod)", "get up (theropod)", "walk (theropod)", "lie down (bird)", "get up (bird)", "walk (bird)", "lie down (horse)", "get up (horse)", "walk (horse)", "lie down (quadruped)", "get up (quadruped)", "walk (quadruped)",
              *(f"{how} ({kind})" for kind in ("person", "theropod", "bird", "horse", "quadruped") for how in ("walk slowly", "walk backwards")),      # new ones go last: a saved brain keeps its rows
              *(f"{how} (person)" for how in ("walk carrying", "walk with a lantern", "walk with a tool", "walk pistol ready", "walk aiming")))
TOKEN, LAYERS, RANK, SWITCH = 16, 6, 16, 24                                  # numbers in a token, switchable layers, how wide each is, how wide the discriminator is
PUSH = .5                                                                   # of a joint's peak, the most it says by itself
WANTS = "self", "ears", "horizon", "tip", "pain", "low", "behind", "effort", "mirror", "open", "step", "ready", "useful"         # the last two are the counterweights', on a card of their own (control.counterpoise)
BLANK = .5                                                                  # a grey image says nothing


def shapes():
    h, x = MEMORY, 5*MEMORY
    return {"J": (JOINT, h), "B": (BRAIN, h), "input_weight": (x, h), "recurrent_weight": (h, h), "hidden_bias": (1, h), "dendrite_input_weight": (x, DENDRITES), "dendrite_recurrent_weight": (h, DENDRITES),
            "dendrite_bias": (1, DENDRITES), "dendrite_gain": (1, DENDRITES), "dendrite_route": (DENDRITES, h), "output_weight": (h, SAYS), "direct_weight": (x, SAYS), "output_bias": (1, SAYS),
            "token": (len(IDENTITIES), TOKEN), "D": (TOKEN+BRAIN+h, SWITCH), "D_bias": (1, SWITCH), "gate": (SWITCH, LAYERS+1), "gate_bias": (1, LAYERS+1), "look": (RAYS*RAYS, GLANCE), "look_bias": (1, GLANCE), "glance": (2*GLANCE, h), "L": (2*h, LAYERS*RANK), "L_bias": (1, LAYERS*RANK), "L_out": (LAYERS*RANK, SAYS)}


def fresh(seed=0):
    r = np.random.default_rng(seed); w = {k: r.normal(size=s)/np.sqrt(s[0]) for k, s in shapes().items()}
    w["dendrite_gain"] = np.ones(shapes()["dendrite_gain"]); w["hidden_bias"] *= .1; w["dendrite_bias"] *= .3
    w["token"] *= np.sqrt(len(IDENTITIES)); w["gate_bias"] *= 0.; w["L_bias"] *= .3
    for k in ("output_weight", "direct_weight", "output_bias", "L_out"): w[k] = 0.*w[k]
    return w


def sight(xp, plan, c, frame, pivot, com, glass=None):
    """What every ray says, an eye after the other (aware.SEE). `glass`: a mirror standing on the floor: (whether there is one, its x and z, the way it faces)."""
    R = frame[plan["face"]].reshape(3, 3); eyes = pivot[plan["face"]].reshape(1, 3)+c["eye_at"]@R.swapaxes(0, 1); way = c["eye_way"]@R.swapaxes(0, 1); at = c["eye_of"]@eyes; tall = c["tall"]; i = lambda a, k: a[:, k]
    yes = lambda d: xp.where(d > 0., 1.+0.*d, 0.*d); up = -1.*i(way, 1); hits = yes(up-.02); down = xp.maximum(up, .02+0.*up); above_ = i(at, 1)-c["floor"]; above_ = above_*yes(above_); far = above_/down
    def floor(x, z): return 1.+hits*(.45+.2*(xp.sin(x*(6./tall))+xp.sin(z*(6./tall)))-1.)/(1.+far*(.25/tall))
    x, z = i(at, 0)+far*i(way, 0), i(at, 2)+far*i(way, 2); plain = floor(x, z)
    if glass is None: return plain, way
    there, px, pz, fx, fz = (glass[k:k+1] for k in range(5)); toward = -1.*(i(way, 0)*fx+i(way, 2)*fz); off = (i(at, 0)-px)*fx+(i(at, 2)-pz)*fz; reach = off/xp.maximum(toward, .02+0.*toward)
    gx, gy, gz = i(at, 0)+reach*i(way, 0)-px, i(at, 1)+reach*i(way, 1)-c["floor"], i(at, 2)+reach*i(way, 2)-pz; side = gx*fz-gz*fx
    inside = there*yes(toward-.02)*yes(off)*yes(1.-hits+hits*(far-reach))*yes(2.25*tall*tall-side*side)*yes(gy)*yes(2.2*tall-gy)
    back = lambda a, b: 2.*((a-px)*fx+(b-pz)*fz); r = back(x, z); shown = floor(x-r*fx, z-r*fz)                                       # a mirror shows what is before it as far behind it
    m = com.shape[0]; r = back(com[:, 0:1], com[:, 2:3]); parts = xp.concatenate([com[:, 0:1]-r*fx, com[:, 1:2], com[:, 2:3]-r*fz], 1); rel = [parts[:, k:k+1].swapaxes(0, 1)-at[:, k:k+1] for k in range(3)]; along = rel[0]*way[:, 0:1]+rel[1]*way[:, 1:2]+rel[2]*way[:, 2:3]
    wide = rel[0]*rel[0]+rel[1]*rel[1]+rel[2]*rel[2]-along*along; cover = .5*(1.-(3.*(wide*c["part_thin"]-1.)).tanh())*yes(along); front = cover*((along-along[:, 0:1])*(-8./tall)).exp(); total = front.sum(1)+1e-5      # nearness counted from its first part: Turing's reverse of a division leaves 1e-12 in what it divides by
    body = (front@c["part_shade"]).reshape(total.shape[0])/total; solid = 1.-(-3.*cover.sum(1)).exp(); return plain+inside*(shown+solid*(body-shown)-plain), way


def horizon(xp, c, seen, way):
    """How much bright sky stands over a darker floor, and that the eyes have some of each (trainer/arena.h)."""
    sky = .5+.5*((way[:, 1]+.02)*(1./.05)).tanh(); k, f = sky.sum().reshape(1), (1.-sky).sum().reshape(1); light, dark = (sky*seen).sum().reshape(1)/(k+1e-9), ((1.-sky)*seen).sum().reshape(1)/(f+1e-9)
    return (k*f+1e-12).sqrt()/(k+f)*(light-dark)


def sensed(xp, plan, c, s, goal, show, glass, blind=False):
    """(what each joint senses, what the whole body does, what the eyes see). Every network card is given the same (nets.py)."""
    n = c["lower"].shape[0]; span = c["upper"]-c["lower"]
    column = lambda a: a.reshape(n, 1)
    joint = xp.concatenate([column((2.*(s["q"]-c["lower"])/span-1.)), column((c["beat"]*.25*s["v"][6:]).tanh()), column(s["torque"]/c["peak"]), (c["feels"]@(s["contact_n"]*(1./c["weight"])).reshape(-1, 1)).tanh(), c["like"],
        column(s["pull"]/c["peak"]), column(show["on"]*2.*(show["q"]-s["q"])/span), column(show["on"]*show["torque"]/c["peak"])], 1)          # what the solver last asked, and the example beside it
    turn = s["turn"]; image = None
    if not blind: frame, pivot, _ = places(xp, plan, c, s["q"], s["hips"], turn, s["v"]); com = pivot[plan["body"]]+body_law.carry(xp, frame[plan["body"]], c["com"]); image, _ = sight(xp, plan, c, frame, pivot, com, glass)
    brain = xp.concatenate([turn[1:2], (s["v"][0:3].reshape(1, 3)@turn*(2./c["pace"])).tanh(), (s["v"][3:6].reshape(1, 3)@turn*(.5*c["beat"])).tanh(), (s["hips"][1:2]*(1./c["stands"])).reshape(1, 1), goal.reshape(1, len(GOALS)), c["lineage"], c["one"]], 1)
    return joint, brain, image


def mind(xp, plan, c, s, w, goal, identity, show, glass):
    """(what is said, every cell's memory after, how far open each layer and the example's gate are)."""
    h = s["hidden"]; joint, brain, image = sensed(xp, plan, c, s, goal, show, glass)
    glance = ((image.reshape(2, RAYS*RAYS)-BLANK)@w["look"]+w["look_bias"]).tanh().reshape(1, 2*GLANCE)@w["glance"]
    e = (c["joints"]@(joint@w["J"])+c["brain"]@(brain@w["B"]+glance)).tanh()
    x = xp.concatenate([e, c["near"]@h, c["borne"]@h, c["bears"]@h, c["everyone"]@h], 1)
    said, memory = CELL.forward(x, h, **{k: w[k] for k in shapes() if k.startswith(("input_", "recurrent_", "hidden_", "dendrite_", "output_", "direct_"))}, dendrite_mask=c["mask"])
    asked = xp.concatenate([identity.reshape(1, len(IDENTITIES))@w["token"], brain, h[0:1]], 1); call = ((asked@w["D"]+w["D_bias"]).tanh()@w["gate"]+w["gate_bias"]).tanh()
    gates = s["gates"]+c["quickly"]*(.5+.5*call.reshape(LAYERS+1)-s["gates"])                          # a layer takes a moment to open or shut
    said = said+((xp.concatenate([memory, e], 1)@w["L"]+w["L_bias"]).tanh()*(gates[:LAYERS].reshape(1, LAYERS)@c["layer"]))@w["L_out"]
    return said, memory, gates


def heard(c, said):
    """What was said, by name: of every joint, and of the whole body."""
    n = c["lower"].shape[0]; y, whole = c["joints"].swapaxes(0, 1)@said, (c["brain"].swapaxes(0, 1)@said).reshape(SAYS); return {a: y[:, i:i+1].reshape(n) for i, a in enumerate(SAID)}, {a: whole[i:i+1] for i, a in enumerate(WHOLE)}


def shared_(c, j, gates, show):
    """How much of the solver, of the network's own spring, of the example's forces and of its pose is let through at every joint."""
    solver = 1.+j["share"].tanh(); spring = above(1.-solver); fits = gates[LAYERS:LAYERS+1]*show["on"]; return solver, spring, fits*(.5+.5*j["copy_force"].tanh()), fits*(.5+.5*j["copy_pose"].tanh())


def steered(xp, c, said, gates, show):
    """What control.py asks for. A law that is off as a creature stands is a hair open, so that there is a slope to open it by."""
    j, w = heard(c, said); opens = lambda x: .5+.5*(x-2.5).tanh(); cares = xp.concatenate([(2.302585093*w[a].tanh()).exp() for a in CARES]); span = c["upper"]-c["lower"]; _, _, _, like = shared_(c, j, gates, show)
    return dict(brace=opens(j["brace"]), yields=opens(j["yields"]), slack=opens(j["slack"]), let_go=opens(j["let_go"]), crouch=opens(j["crouch"]), crouched=opens(w["crouched"]), settle=1.+j["settle"].tanh(), ahead=.3*w["ahead"].tanh(), aside=.3*w["aside"].tanh(),
                high=1.+.8*w["high"].tanh(), cares=cares), .5*span*j["place"].tanh()+like*(show["q"]-c["rest"])


def moved(xp, plan, c, s, said, gates, show, surface, dt):
    """One tick of the body: every drive as native.DRIVES has it in the sum, mixed with the example's forces and the network's own spring and push."""
    j, _ = heard(c, said); solver, spring, force, like = shared_(c, j, gates, show); span = c["upper"]-c["lower"]; q = s["q"]; firm, held = 1.+.5*j["firm"].tanh(), .5+.5*(j["firm"]+1.5).tanh(); a = solver*(1.-force)*firm
    tight, damped = a*s["tight"]+spring*c["stiffness"]+1e-6*c["stiffness"], solver*(1.-force)*s["damped"]+spring*c["damping"]; there = c["rest"]+.5*span*j["place"].tanh(); there = there+like*(show["q"]-there); off = s["target"]-q; near = .05+0.*off
    stretch = xp.minimum(xp.maximum(off, -1.*near), near); pull = a*s["tight"]*stretch+solver*(1.-force)*s["effort"]+spring*held*c["stiffness"]*(there-q)+PUSH*c["peak"]*j["push"].tanh()+force*show["torque"]
    past = xp.maximum(c["lower"]-q, 0.*q)+xp.minimum(c["upper"]-q, 0.*q); stops = xp.where(past != 0, 1.+0.*q, 0.*q); k = {**c, "stiffness": tight, "damping": damped, "drag": c["drag"]+stops*2.*(c["damping"]-damped)}      # a stop rubs as it always did
    return body_law.tick(xp, plan, k, q, s["hips"], s["turn"], s["v"], q+pull/tight, 1., surface, dt)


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


def astray(xp, c, s):
    """How far the feet on their way are from the curves their steps were planned along (trainer/arena.h, STEP)."""
    yes = lambda d: xp.where(d > 0., 1.+0.*d, 0.*d); got, many = 0., 0.
    for f in (s["stride"], s["shift"]):
        flies = yes(f[1:2]-.5)*(1.-yes(-1.*f[19:20])); d = f[28:31]; got = got+flies*over(((d*d).sum()+1e-18).sqrt().reshape(1)*(1./(.12*c["tall"]))); many = many+flies
    return got/xp.maximum(many, 1.+0.*many)


def score(xp, plan, c, s, counts, show):
    """(what is lacking in all, each of WANTS, and the jolts' two memories after)."""
    frame, pivot, spin = places(xp, plan, c, s["q"], s["hips"], s["turn"], s["v"]); n = c["lower"].shape[0]; tall = c["tall"]; turn = s["turn"]
    body = plan["body"]; m = len(body); com = pivot[body]+body_law.carry(xp, frame[body], c["com"])
    middle, trunk = (c["share"]@com), (c["trunk_share"]@com)
    off = (middle-trunk)@turn-c["apart"]                                                             # the two centres, as the body itself sees them
    lean = .5*(1.-turn[1, 1:2])
    whirl = spin[plan["head"]]*(.5*c["beat"]); image, way = sight(xp, plan, c, frame, pivot, com); sees = horizon(xp, c, image, way)*(1./c["clear"])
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
    lacks = xp.concatenate([over((off*off).sum()*(100./(tall*tall))).reshape(1)+over(lean*(1./.15)), over((whirl*whirl).sum()).reshape(1), above(1.-sees), lean,
                            (ache+(ache*ache+1.).sqrt()).log().reshape(1), short*short*4.+lean, slack*slack, ((s["torque"]/c["peak"])*(s["torque"]/c["peak"])).sum().reshape(1)*(1./c["n"]), mirror.reshape(1), s["gates"][:LAYERS].sum().reshape(1)*(1./LAYERS), astray(xp, c, s)])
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
    plan = {**d.plan, "head": np.array([head]), "face": np.array([int(np.argmax(control_facts(name)[0]["uprights"][1]))])}; dt = d.sample/2
    c = {**{a: np.asarray(k[a], float) for a in ("lower", "upper", "peak", "stiffness", "axis", "offset", "com")}, "like": like, "near": near, "borne": up, "bears": down, "everyone": np.outer(np.ones(n+1), np.eye(n+1)[0]),
         "joints": np.eye(n+1)[:, 1:], "brain": np.eye(n+1)[:, :1], "feels": np.tril(np.ones(1))*0+on[1:], "lineage": school.lineage(kin.CAST[name][1])[None], "one": np.ones((1, 1)), "mask": (np.random.default_rng(7).random((1, DENDRITES)) < .75)*1., "rest": np.zeros(n), "clear": np.ones(1), "layer": np.repeat(np.eye(LAYERS), RANK, 1),
         "share": share, "trunk_share": trunk, "apart": share@com-trunk@com, "on_part": on}
    plain = {"n": float(n), "beat": float(beat), "weight": weight, "tall": float(tall), "pace": float(tall**.5), "stands": float(d.skeleton.heads[0][1]), "quickly": float(1-np.exp(-dt/beat/QUICK)), "slowly": float(1-np.exp(-dt/beat/SLOW))}
    # the eyes: aware.eyes' own places and middle, its random rays spread out evenly
    grid = np.linspace(-.8, .8, RAYS); v, u = np.meshgrid(grid[::-1], grid, indexing="ij"); way = np.concatenate([np.stack([e*.5+u, -.35+v, 1.+0.*u], -1).reshape(-1, 3) for e in (1., -1.)]); way /= np.linalg.norm(way, axis=1, keepdims=True); thick = 1.3*(3*np.maximum(np.asarray(d.mass, float), 1e-9)/(4e3*np.pi))**(1/3)
    c.update(eye_way=way, eye_of=np.repeat(np.eye(2), RAYS*RAYS, 0), part_thin=1/thick**2, part_shade=(.05+.9*(np.arange(len(d.mass))*.618034 % 1))[:, None], eye_at=control_facts(name)[0]["eye_at"])
    see = {**k, **c, **plain, "floor": d.skeleton.floor}; see = {a: plain_(v) for a, v in see.items()}; c["clear"] = np.asarray(horizon(body_law.NumPy, see, *sight(body_law.NumPy, plan, see, frame.view(Plain), pivot.view(Plain), com.view(Plain)))); return plan, c, plain
_known = {}
def control_facts(name):
    """What control.py needs of a body, and how its memory begins."""
    import control
    if name not in _known: _known[name] = control.facts(kin.whole(name), kin.kin(name))
    return _known[name]
from creature.aware import QUICK, SLOW
class Plain(resonance._Plain):
    """NumPy speaking the words above: what each chip is held against."""
    tanh, log, exp = lambda x: np.tanh(x), lambda x: np.log(x), lambda x: np.exp(x)
def plain_(a): return np.array(a, float).view(Plain)
