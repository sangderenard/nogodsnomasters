"""The pose library: falling well, lying down, getting up and walking, drawn by hand once for a kind of body and worked onto every body of that kind.

A motion is a few moments (`Key`): when (in beats, the root of the body's height in seconds), where the pelvis is and how it is turned, and for each hand
and foot either a place on the ground it is set down at or a place beside the pelvis it is held at. Between two moments they move with an easy start and
end. creature/motions.py finds the joints' angles inside their stops. These are shapes in time; herd/forces.py finds what force each needs.

Where the shapes come from
  person, falling   aikido's rolls, back (ushiro) and forward over the arm and shoulder (mae ukemi), with no slap. In falls studied, rolling cut the blow
                    most, and the slap did not (Moon & Sosnoff 2017, PubMed 27592402); aikidoka roll with less force than others (Loughborough, 2015).
  person, down, up  tai chi's way: one foot back, sink with the trunk upright, the weight moved over before anything is lifted. Our drawing, not a study's.
  frog, falling     a toad's landing: hind limbs folded, arms reached out first, elbows straight (41 deg) and then giving 38 deg (PMC4819504, PMC5278434).
  horse, getting up forelegs out in front, up to a sit, then the head thrown down as the hindquarters push (Equus, "The physiology of rolling and rising").
  dog, getting up   from the belly without moving a foot, the hind limbs doing most of it, elbows straightening slowly throughout (Ellis et al. 2018).
  theropod          rests on its pubis; the arms prop it from sliding on while the hind legs straighten, then it tips back level (Newman 1970; Stevens 2008).
  hen               down and up between its own feet, the joints folding together (after the emu, bioRxiv 2021.11.19.469279).
  bear, elephant, lizard, hare, frog lying down and getting up: as the dog does, by likeness only.
frog, hop          the same landing at the end of a leap; frogs walk little, so it has no walk.
No way of falling was found that is known to be good for a horse, dog, hen, theropod, elephant, bear, lizard or hare: they have no falling example.
"""
from cards import *
import dataclasses, math, motions as M
from motions import Regions, SIDES
# the cartoons and the theropod call these something else
M.REGIONS = {k: v+more for (k, v), more in zip(M.REGIONS.items(), (("Hips",), ("Chest",), (), ("Paw", "Forearm"), ("Elbow",), ("Shoulder",), ("Ankle",), ("Knee",), ("Hip",)))}
MOMENTS = 40
class Key:
    def __init__(self, t, pelvis, turn=(0, 0, 0), chest=(0, 0, 0), chin=0., hands=None, feet=None, sole=None, knees=(0, .2, 1), elbows=(0, -.3, -1)): self.__dict__.update({k: v for k, v in locals().items() if k != "self"})
class Down(tuple): """A place on the ground: it stays."""
def both(x, y, z): return {s: (side*x, y, z) for s, side in SIDES}
def down(x, z, y=0.): return {s: Down((side*x, y, z)) for s, side in SIDES}
def mixed(a, b, t): return {s: (b if t else a)[s] for s in a}


def quadruped(m, belly, front_first):
    fx, fz = m.foot_at; hx, hz = m.hand_at; S, low = m.stands, m.stands-belly; stand = Key(0, (0, S, 0), hands=down(hx, hz), feet=down(fx, fz)); out = {}
    ahead, under, out_ = down(hx, hz+.34*m.arm), down(1.15*fx, fz+.10*m.leg), down(hx, hz+.66*m.arm)
    if front_first:                                                             # a horse
        sit, rest = Key(0, (0, .62*S, -.05*S), (-24, 0, 0), chin=20, hands=down(hx, hz+.30*m.arm), feet=down(1.2*fx, fz+.16*m.leg)), Key(0, (0, low, 0), hands=down(hx, hz+.16*m.arm), feet=down(1.5*fx, fz+.30*m.leg))
        out["lie down"] = [stand, Key(1.0, (0, .97*S, 0), chin=14, hands=down(hx, hz-.08*m.arm), feet=down(fx, fz+.16*m.leg)), Key(2.1, (0, .80*S, .02*S), (18, 0, 0), chin=-10, hands=down(hx, hz-.10*m.arm), feet=down(1.2*fx, fz+.20*m.leg)), re(rest, 3.4), re(rest, 4.0)]
        out["get up"] = [rest, Key(.9, (0, 1.02*low, 0), (-8, 0, 0), chin=-22, hands=down(hx, hz+.30*m.arm), feet=down(1.2*fx, fz+.18*m.leg)), re(sit, 1.8), Key(2.5, (0, .90*S, 0), (10, 0, 0), chin=30, hands=down(hx, hz+.18*m.arm), feet=down(fx, fz+.12*m.leg)), re(stand, 3.4), re(stand, 3.8)]
    else:
        rest = Key(0, (0, low, 0), hands=out_, feet=under)
        out["lie down"] = [stand, Key(.8, (0, .92*S, -.02*S), (4, 0, 0), chin=8, hands=ahead, feet=under), Key(2.0, (0, .5*(S+low), -.02*S), (5, 0, 0), hands=ahead, feet=under), re(rest, 3.2), re(rest, 3.8)]
        out["get up"] = [rest, Key(.5, (0, 1.03*low, .01*S), (3, 0, 0), chin=-8, hands=out_, feet=under), Key(1.6, (0, .5*(S+low), .01*S), (4, 0, 0), hands=ahead, feet=under), Key(2.6, (0, .96*S, .02*S), hands=ahead, feet=under), Key(3.2, (0, S, .01*S), hands=down(hx, hz+.14*m.arm), feet=under), re(stand, 3.8)]
    return out


def frog(m, belly):
    out = quadruped(m, belly, False); fx, fz = m.foot_at; hx, hz = m.hand_at; S = m.stands; folded = both(1.05*fx, -.55*S, fz+.02*m.leg); land = .55*m.arm
    fall = 4.905*m_tall(m)/S; meets = (1.25/fall)**.5                       # free fall from 2.6 of its standing height, hands down at 1.35
    fly = lambda t, z, nod, reach: Key(t, (0, (2.6-fall*t*t)*S, z), (nod, 0, 0), chin=-8, hands=both(hx, -.55*S-reach*m.arm, hz+.35*m.arm), feet=folded)
    touch = down(hx, hz+.30*m.arm+.62*m.leg); there = down(fx, fz+.62*m.leg); L = m.leg; t = meets
    out["fall"] = [fly(0, 0, 4, .0), fly(.4*t, .2*L, 9, .10), fly(.75*t, .36*L, 15, .2), Key(t, (0, 1.35*S, .47*L), (20, 0, 0), chin=-10, hands=touch, feet=folded), Key(t+.10, (0, 1.05*S, .55*L), (12, 0, 0), hands=touch, feet=folded), Key(t+.3, (0, .86*S, .62*L), (0, 0, 0), hands=touch, feet=there), Key(t+1., (0, S, .62*L), hands=down(hx, hz+.62*L), feet=there)]
    # a hop: pushed off by the hind legs, over, down on the hands, and the hind feet brought up
    up, over = (.7/fall)**.5, 1.5*L; off, top = .55, 1.30+.7; end = off+up+((top-1.35)/fall)**.5; go = .40*L; z = lambda t: go+over*(t-off)/(end-off); y = lambda t: top-fall*(t-off-up)**2; home = z(end)+.15*L
    air = lambda t, nod, reach: Key(t, (0, y(t)*S, z(t)), (nod, 0, 0), chin=-8, hands=both(hx, -.55*S-reach*m.arm, hz+.2*m.arm), feet=folded); hands, feet = down(hx, hz+.30*m.arm+home), down(fx, fz+home)
    out["hop"] = [Key(0, (0, S, 0), hands=down(hx, hz), feet=down(fx, fz)), Key(.3, (0, .88*S, -.04*L), (-6, 0, 0), hands=down(hx, hz), feet=down(fx, fz)), Key(off, (0, 1.30*S, go), (-16, 0, 0), hands=both(hx, -.5*S, hz-.1*m.arm), feet=down(fx, fz)), air(off+.7*up, -4, 0), air(off+up+.5*(end-off-up), 12, .2), Key(end, (0, 1.35*S, z(end)), (20, 0, 0), chin=-10, hands=hands, feet=folded),
                  Key(end+.12, (0, 1.02*S, home-.06*L), (12, 0, 0), hands=hands, feet=folded), Key(end+.35, (0, .86*S, home), hands=hands, feet=feet), Key(end+1., (0, S, home), hands=down(hx, hz+home), feet=feet)]
    return out


TALL = {}
def m_tall(m): return TALL[0]
def bird(m, belly):
    fx, fz = m.foot_at; fz = M.LEAD[0]; S, low = m.stands, m.stands-belly; feet = down(fx, fz); at = lambda t, y, z=0., nod=0., chin=0.: Key(t, (0, y, z), (nod, 0, 0), chin=chin, feet=feet)
    return {"lie down": [at(0, S), at(.7, .90*S, 0, 3), at(2.0, .5*(S+low), .01*S, 6), at(3.1, low, 0, 0), at(3.6, low)], "get up": [at(0, low), at(.5, 1.02*low, .02*S, 8, 10), at(1.5, .55*(S+low), .03*S, 7), at(2.5, .97*S, .01*S, 2), at(3.2, S)]}


def theropod(m, belly):
    fx, fz = m.foot_at; fz = M.LEAD[0]; S, low = m.stands, m.stands-belly; feet = down(fx, fz); prop = both(1.3*m.shoulders, -.55*m.arm, m.trunk+.62*m.arm); at = lambda t, y, z=0., nod=0., chin=0., hands=None: Key(t, (0, y, z), (nod, 0, 0), chin=chin, feet=feet, hands=hands, elbows=(0, 0, -1))
    return {"lie down": [at(0, S), at(.8, .88*S, -.02*S, 2), at(2.0, .5*(S+low), -.02*S, -4), at(3.2, low, 0, -6), at(3.8, low, 0, 0)],
            "get up": [at(0, low), at(.7, 1.01*low, 0, 12, -10, prop), at(1.7, .55*(S+low), .03*S, 16, -12, prop), at(2.6, .94*S, .02*S, 10, -6), at(3.4, S)]}


def person(m, belly):
    L, A, T = m.leg, m.arm, m.trunk; S = .96*L+m.hip_up; f = .8*m.hips; sh = m.shoulders; seat = .16*L; hang = both(1.25*sh, T-.92*A, .10*A); round_ = both(1.0*sh, T-.35*A, .62*A); pole = (.6, -.5, -.6)
    K = lambda *a, **k: Key(*a, **{"elbows": pole, **k}); feet = lambda l, r: {"L": l, "R": r}; g = lambda x, z, y=0.: Down((x, y, z)); stand = K(0, (0, S, 0), hands=hang, feet=feet(g(f, 0), g(-f, 0)))
    step = K(.9, (0, .93*S, -.10*L), (2, 0, 0), hands=round_, feet=feet(g(f, 0), g(-f, -.42*L)))
    kneel = K(2.0, (-.02*L, .56*S, -.22*L), (4, 0, 0), hands=round_, feet=feet(g(f, .10*L), g(-f, -.60*L, .05*L)), sole={"R": 60}, knees=(.1, 0, 1))
    side = K(3.0, (-.10*L, seat+.06*L, -.40*L), (-8, 0, -8), (0, 0, 4), hands={"L": (.8*sh, T-.5*A, .5*A), "R": g(-.55*L, -.62*L)}, feet=feet(g(f, .18*L), g(-.30*L, .12*L, .03*L)), knees=(-.2, .6, 1))
    sit = K(3.8, (-.10*L, seat, -.42*L), (-28, 0, 0), (14, 0, 0), 16, hands={"L": (1.0*sh, T-.55*A, .62*A), "R": (-1.0*sh, T-.55*A, .62*A)}, feet=feet(g(f, .22*L), g(-f, .22*L)), knees=(0, 1, .2))
    lie = lambda t: K(t, (-.10*L, .125*L, -.44*L), (-89, 0, 0), chin=4, hands=both(1.5*sh, T-.90*A, .02*A), feet=both(1.1*f, -.95*L-m.hip_up, .02*L), knees=(0, 0, 1), elbows=(1, -.2, .1))
    half = K(0, (-.10*L, .20*L, -.44*L), (-56, 0, 0), (18, 0, 0), 24, hands={"L": (1.0*sh, T-.55*A, .62*A), "R": (-1.0*sh, T-.55*A, .62*A)}, feet=feet(g(f, .20*L), g(-f, .20*L)), knees=(0, 1, .2))
    out = {"lie down": [stand, step, kneel, side, sit, re(half, 4.6), lie(5.6), lie(6.2)], "get up": [lie(0), re(half, .9), re(sit, 1.6), re(side, 2.4), re(kneel, 3.5), re(step, 4.6), re(stand, 5.6), re(stand, 6.0)]}
    ball = lambda t, y, z, nod, tuck=.52: K(t, (0, y, z), (nod, 0, 0), (26, 0, 0), 34, hands=both(.9*sh, T-.62*A, .58*A), feet=both(.9*m.hips, -.10*L, tuck*L), knees=(0, .6, 1))
    # ushiro ukemi: a foot back, fold, sit by the heel, round along the back, and the same way forward again onto the feet
    out["fall"] = [K(0, (0, .97*S, -.04*L), (-4, 0, 0), chin=10, hands=round_, feet=feet(g(f, 0), g(-f, 0))), K(.35, (0, .78*S, -.20*L), (4, 0, 0), (10, 0, 0), 14, hands=round_, feet=feet(g(f, 0), g(-f, -.34*L, .03*L)), sole={"R": 40}), K(.75, (-.02*L, .26*S, -.42*L), (-6, 0, 0), (22, 0, 0), 24, hands=round_, feet=feet(g(f, 0), g(-.6*f, -.06*L, .03*L)), knees=(0, 1, .6)),
        ball(1.05, .17*L, -.60*L, -48), ball(1.35, .26*L, -.78*L, -96), ball(1.6, .30*L, -.80*L, -108), ball(1.95, .18*L, -.62*L, -52), K(2.35, (-.02*L, .24*S, -.42*L), (6, 0, 0), (20, 0, 0), 18, hands=round_, feet=feet(g(f, 0), g(-.6*f, -.10*L, .03*L)), knees=(0, 1, .6)), K(2.9, (0, .62*S, -.22*L), (16, 0, 0), (6, 0, 0), 6, hands=round_, feet=feet(g(f, 0), g(-f, -.34*L, .03*L)), sole={"R": 40}), K(3.5, (0, S, -.05*L), hands=hang, feet=feet(g(f, 0), g(-f, -.1*L)))]
    # mae ukemi: a step, the right arm curved to the ground, over the arm, the shoulder and across the back, and up again
    far = .55*L; arm = {"L": (.9*sh, T-.3*A, .62*A), "R": g(-.9*sh, far+.50*L, .03*L)}
    out["fall ahead"] = [K(0, (0, .97*S, 0), (4, 0, 0), hands=round_, feet=feet(g(f, -.1*L), g(-f, 0))), K(.4, (0, .84*S, .22*L), (28, 0, 0), (14, 0, 0), 10, hands=round_, feet=feet(g(f, -.1*L, .02*L), g(-f, far))), K(.8, (0, .80*S, .55*L), (82, 0, 0), (26, 0, 0), 34, hands=arm, feet=feet((.9*m.hips, -.72*L, -.05*L), g(-f, far))),
        ball(1.1, .74*L, .98*L, 150, .30), ball(1.35, .48*L, 1.28*L, 215, .42), ball(1.6, .20*L, 1.52*L, 290), ball(1.85, .17*L, 1.72*L, 335), K(2.2, (0, .26*S, 1.86*L), (366, 0, 0), (20, 0, 0), 16, hands=round_, feet=feet(g(f, 2.24*L), g(-.6*f, 1.90*L, .03*L)), knees=(0, 1, .6)), K(2.8, (0, .66*S, 2.04*L), (374, 0, 0), (6, 0, 0), 4, hands=round_, feet=feet(g(f, 2.24*L), g(-f, 1.90*L, .03*L)), sole={"R": 40}), K(3.5, (0, S, 2.14*L), (360, 0, 0), hands=hang, feet=feet(g(f, 2.24*L), g(-f, 2.10*L)))]
    return out


def re(key, t): k = Key.__new__(Key); k.__dict__.update(key.__dict__); k.t = t; return k
def euler(t): return M._euler(t)
def between(keys, t):
    """The regions at a time: what is set down stays, what is held goes with the pelvis."""
    i = next((i for i in range(len(keys)-1) if t <= keys[i+1].t), len(keys)-2); a, b = keys[i], keys[i+1]; u = min(max((t-a.t)/(b.t-a.t), 0.), 1.)
    # an even way through the moments in the middle, still at the first and the last
    def curve(get):
        p = [np.asarray(get(k), float) for k in keys]; T = [k.t for k in keys]; slope = lambda j: 0.*p[j] if j in (0, len(p)-1) else np.where((p[j]-p[j-1])*(p[j+1]-p[j]) > 0, (p[j+1]-p[j-1])/(T[j+1]-T[j-1]), 0.)
        h = T[i+1]-T[i]; return (2*u**3-3*u**2+1)*p[i]+(u**3-2*u**2+u)*h*slope(i)+(3*u**2-2*u**3)*p[i+1]+(u**3-u**2)*h*slope(i+1)
    pelvis, turn, chest, chin = curve(lambda k: k.pelvis), curve(lambda k: k.turn), curve(lambda k: k.chest), float(curve(lambda k: k.chin)); R = euler(turn); ease = u*u*(3-2*u)
    def limb(x, y):
        local = lambda v, k: euler(k.turn).T@(np.array(v)-np.array(k.pelvis)) if isinstance(v, Down) else np.array(v, float)
        if isinstance(x, Down) and isinstance(y, Down): w = (1-ease)*np.array(x)+ease*np.array(y); w[1] += .12*min(np.linalg.norm(np.array(x)-np.array(y)), .5*np.linalg.norm(pelvis))*math.sin(math.pi*u)**2; return tuple(w)
        return tuple(pelvis+R@((1-ease)*local(x, a)+ease*local(y, b)))
    def limbs(name):
        x, y = getattr(a, name), getattr(b, name); return {s: limb((x or y)[s], (y or x)[s]) for s in (x or y)} if x or y else {}
    soles = {s: (1-ease)*(a.sole or {}).get(s, 0.)+ease*(b.sole or {}).get(s, 0.) for s, _ in SIDES} if a.sole or b.sole else {}
    way = lambda k, v: {s: tuple(R@np.array([side*v[0], v[1], v[2]])) for s, side in SIDES}
    return Regions(tuple(pelvis), tuple(turn), tuple(chest), (turn[0]+chest[0]+chin, turn[1], turn[2]), limbs("hands"), limbs("feet"), way(a, a.elbows if u < .5 else b.elbows), way(a, a.knees if u < .5 else b.knees), soles)


def rigged(s):
    """The body's regions. The cartoons' files call the side at +x right, the other bodies' left: here left is +x."""
    rig = M.Rig(s)
    if s.heads[rig.bone["thigh.L"]][0] < 0: rig.bone, rig.tip = ({k[:-1]+{"L": "R", "R": "L"}[k[-1]] if k[-2:] in (".L", ".R") else k: v for k, v in x.items()} for x in (rig.bone, rig.tip))
    return rig
def kind(name, m, upright): return "person" if upright and not m.crouched else "theropod" if name == "Theropod" else "bird" if not m.four else "frog" if name == "Frog" else "horse" if name == "Horse" else "quadruped"
def worked(name):
    """Every motion this body has: columns in the skeleton's own pins, as motion_examples has them."""
    d = kin.kin(name); s = d.skeleton; rig = rigged(s); m = rig.measures; k = d.constants; rest = np.clip(np.zeros(len(s.pins)), s.lower, s.upper); part = d.plan["contact"]; radius = k["touch_radius"]; feet = {i for f in d.feet for i in f[3]}
    _, pivot0, _ = places(body_law.NumPy, d.plan, k, np.zeros(len(d.pins)), s.heads[0], np.eye(3), np.zeros(6+len(d.pins))); low0 = pivot0[part]+k["touch"]; low0 = low0[:, 1]-radius-s.floor
    up_, chain = rig.bone["chest"], {rig.bone["pelvis"]}
    while up_ not in chain and up_ >= 0: chain.add(up_); up_ = s.parent[up_]
    trunk = [i for i, b in enumerate(part) if (s.pins[d.pins[b-1]].bone if b else rig.bone["pelvis"]) in chain]; belly = float(min(low0[trunk])) if trunk else .5*m.stands
    bones = np.array([s.pins[d.pins[b-1]].bone if b else rig.bone["pelvis"] for b in part]); rig.ground = (bones, k["touch"], radius, s.floor+.002*d.tall)
    weight = (s.masses@np.asarray(s.middles))/s.masses.sum(); M.LEAD[0] = float(weight[2]-s.heads[rig.bone['pelvis']][2]) if not m.four else 0.; TALL[0] = d.tall; upright = not m.four; which = kind(name, m, upright); belly = min(belly, .86*m.stands); made = {"person": person, "theropod": theropod, "bird": bird, "frog": frog}.get(which, lambda m, b: quadruped(m, b, which == "horse"))(m, belly); out, told = {}, []
    root0 = s.heads[rig.bone["pelvis"]]; lift = lambda q, root, turn: (lambda f, p: p[part]+np.einsum("bij,bj->bi", f[part], k["touch"])-radius[:, None]*k["up"])(*places(body_law.NumPy, d.plan, k, q[d.pins], root, turn, np.zeros(6+len(d.pins)))[:2])[:, 1]-s.floor
    if kin.CAST[name][0].startswith("House"): made.pop("fall ahead", None)      # a cartoon's head is too big to roll over
    S0 = m.stands+s.floor
    for motion, keys in made.items():
        q, ang, roots, turns, miss, deep = rest.copy(), [], [], [], [], []; T = keys[-1].t
        for part_, share in (("fore", .5), ("shin", .5)):
            for side, _ in SIDES:
                pins = s.pins_of[rig.bone[f"{part_}.{side}"]]
                if pins: j = max(pins, key=lambda j: max(abs(s.lower[j]), abs(s.upper[j]))); q[j] = share*(s.upper[j] if abs(s.upper[j]) > abs(s.lower[j]) else s.lower[j])
        bent, stuck = q.copy(), False
        for i in range(MOMENTS):
            r = between(keys, T*i/(MOMENTS-1)); up = 0.
            for again in range(4 if i else 6):                                                           # what would go under the ground lifts the whole body, and the limbs are found again
                moved = replace_(r, up, s.floor); tried, off = M.solve(rig, moved, q, rest, 90 if i == 0 and again == 0 else 30, 12)
                bad = np.nanmax(np.r_[0., off]) > .04*m.leg
                if bad and again == 0 and not stuck:                                 # a limb that has gone round the wrong way is begun afresh
                    tried, off = min([(tried, off)]+[M.solve(rig, moved, a, rest, 90, 12) for a in (bent, rest)], key=lambda f: np.nansum(f[1]))
                sunk = -lift(tried, np.array(moved.pelvis), euler(r.turn)).min(); q = tried
                if sunk < .004*d.tall: break
                up = min(up+sunk, .12*m.stands) if motion == "hop" else up+sunk      # mid-leap the limb gives way, and the body is not thrown
            stuck = np.nanmax(np.r_[0., off]) > .04*m.leg; ang.append(q); roots.append(moved.pelvis); turns.append(euler(r.turn)); miss.append(np.nanmax(np.r_[0., off[2:] if which in ("theropod", "bird") else off])/m.leg); deep.append(max(sunk, 0.)/d.tall)
        out |= {f"{motion}/angles": np.array(ang), f"{motion}/root": np.array(roots), f"{motion}/turn": np.array(turns), f"{motion}/nod": np.array([between(keys, T*i/(MOMENTS-1)).turn for i in range(MOMENTS)]), f"{motion}/seconds": np.array(T*d.beat), f"{motion}/goes": np.zeros(3)}
        told.append(f"{motion}: {T*d.beat:.2f} s, misses {np.median(miss):.3f} (most {max(miss):.3f}) of the leg, under the ground {max(deep):.3f}, down to {min(r[1] for r in roots)/S0:.2f}")
    if which == "frog": print(f"{name:13s}{which:10s} belly {belly/m.stands:.2f}  "+"; ".join(told), flush=True); return out
    # the walks, and for the person what the arms can hold meanwhile (creature/motion_examples.py's, of its motions those that need only a floor)
    rig.ground = None; legs = lambda b: b.missed if m.four or which == "person" else b.missed[:, 2:]; paced = lambda p: dataclasses.replace(M.WALK, at=lambda phase, m: M._walk(phase, m, p), goes=lambda m: (0., 0., p*M._stride(m))); walks = {"walk": (M.WALK, None), "walk slowly": (paced(.5), None), "walk backwards": (paced(-.5), None)}
    if name == "Person": walks |= {"walk carrying": (M.WALK, M.CARRY), "walk with a lantern": (M.WALK, M.LANTERN), "walk with a tool": (M.WALK, M.TOOL), "walk pistol ready": (M.WALK, M.READY), "walk aiming": (M.WALK, M.aim(0.))}
    done = {}
    for how, (walk, hold) in walks.items():
        b = done.get(id(walk)) or done.setdefault(id(walk), M.bake(rig, walk)); ang = b.angles.copy(); off = np.nanmax(legs(b))/m.leg
        if hold: o = M.bake(rig, hold); ang[:, o.pins] = o.angles[0, o.pins]; off = max(off, np.nanmax(o.missed)/m.leg)
        out |= {f"{how}/angles": ang, f"{how}/root": b.root+[0, s.floor, 0], f"{how}/turn": b.turn, f"{how}/seconds": np.array(walk.seconds(m)), f"{how}/goes": np.array(walk.goes(m))}; told.append(f"{how}: misses {off:.3f}")
    print(f"{name:13s}{which:10s} belly {belly/m.stands:.2f}  "+"; ".join(told), flush=True); return out
def replace_(r, up, floor):
    shift = lambda a: {s: (x, y+floor, z) for s, (x, y, z) in a.items()}
    q = Regions(**r.__dict__); q.pelvis = (r.pelvis[0], r.pelvis[1]+up+floor, r.pelvis[2]); q.hands, q.feet = shift(r.hands), shift(r.feet); return q
if __name__ == "__main__": name = sys.argv[1]; np.savez("poses_"+name+".npz", **worked(name))
