"""One body's numbers in the places the one chip keeps them. A body with fewer joints, parts or points than the largest leaves slots empty: a joint that
turns nothing, a part without mass, a point far above everything. The physics is creature/law.py's text, untouched, and card.py holds it to that."""
from cards import *
import control, json
LAYOUT = json.load(open("layout.json")); WIDTHS, PARTS, POINTS = LAYOUT["widths"], LAYOUT["parts"], LAYOUT["touches"]; SLOTS = sum(WIDTHS); AHEAD = np.cumsum([0]+WIDTHS)
def slots(d, name):
    """The slot of every pin."""
    at, used = LAYOUT["slots"][name], list(AHEAD[:-1]); out = []
    for l in at: out.append(used[l]); used[l] += 1
    return np.array(out, int)
#: how each constant and state is laid: n pins, N pins and the root before them, m parts, p points; a number: as it is
KINDS = {**dict.fromkeys(("lower", "upper", "peak", "stiffness", "damping", "stop", "rotor", "drag", "top_speed", "rest", "q", "torque", "quick", "slow", "show_q", "show_torque", "want"), "n"), "axis": "n3", "offset": "n3", "like": "n-", "com": "m3", "tensor": "m33", "mass": "m",
         "carries": "mn", "touch": "p3", "touch_radius": "p", "touch_carries": "pn", "contact_n": "p", "near": "NN", "borne": "NN", "bears": "NN", "everyone": "NN", "joints": "Nn", "brain": "N1", "feels": "np", "on_part": "Np", "share": "1m", "trunk_share": "1m", "hidden": "N-", "v": "f",
         **dict.fromkeys(("effort", "tight", "damped", "target", "used", "gave", "said", "known", "stand", "pull", "away", "going", "then", "torque_still", "slew", "ease_out", "ease_bend"), "n"), "ease_reach": "nn", "legs": "-n", "sway_catches": "-n",
         **dict.fromkeys(("role", "goal_share", "is_point"), "p"), "foot_points": "-p", "foot_bears": "p-", **dict.fromkeys(("uprights", "foot_bone", "leg_root", "ears"), "-N"), "own": "-m", "ghost_from": "m--", "part_thin": "m", "part_shade": "m-", "say": "N-", "y": "y", "z": "y", "row": "h"}
#: what stays with a try from one pair of ticks to the next, and what the solver told the motors, which holds for both
KEEPS, HELD = tuple(control.KEEPS), ("effort", "tight", "damped", "target")
def spread(key, a, s, empty=0.):
    """Native rows to slots."""
    a = np.asarray(a, float); says = KINDS.get(key)
    if says is None: return a
    if says == "f": return np.concatenate([a[:6], spread("q", a[6:], s)])
    n = len(s)
    if says == "y": return np.concatenate([a[:6], spread("q", a[6:6+n], s), spread("q", a[6+n:6+2*n], s), spread("spots_", a[6+2*n:].reshape(-1, 3), s).ravel()])
    if says == "h": m = (a.shape[-1]-3*n)//12; return np.concatenate([*(spread("parts_", a[4*m*i:4*m*(i+1)].reshape(m, 4), s).ravel() for i in range(3)), *(spread("q", a[12*m+n*i:12*m+n*(i+1)], s) for i in range(3))])
    for axis, kind in enumerate(says):
        if kind not in "nNmp": continue
        size, at = {"n": (SLOTS, s), "N": (SLOTS+1, np.r_[0, s+1]), "m": (PARTS, np.arange(a.shape[axis])), "p": (POINTS, np.arange(a.shape[axis]))}[kind]
        b = np.full([*a.shape[:axis], size, *a.shape[axis+1:]], empty); b[(slice(None),)*axis+(at,)] = a; a = b
    return a
def gather(key, a, s, sizes):
    """Slots back to native rows. `sizes`: (pins, parts, points)."""
    a = np.asarray(a, float); says = KINDS.get(key)
    if says is None: return a
    if says == "f": return np.concatenate([a[:6], a[6:][s]])
    if says == "y": return np.concatenate([a[:6], a[6:6+SLOTS][s], a[6+SLOTS:6+2*SLOTS][s], a[6+2*SLOTS:].reshape(POINTS, 3)[:sizes[2]].ravel()])
    for axis, kind in enumerate(says):
        if kind in "nNmp": a = np.take(a, {"n": s, "N": np.r_[0, s+1], "m": np.arange(sizes[1]), "p": np.arange(sizes[2])}[kind], axis)
    return a
KINDS.update(spots_="p-", parts_="m-")
def rows(before, wide):
    out = np.zeros((len(before), wide)); out[np.arange(len(before)), before] = 1.; return out
def fitted(d, name):
    """(every constant of the chip for this body, its slots)."""
    plan, c, plain = facts(d, name); s = slots(d, name); k = {**{a: np.asarray(v, float) for a, v in d.constants.items()}, **c}; out = {}
    for a, v in k.items():
        if a == "identity": v = np.eye(6+SLOTS)
        elif a in KINDS: v = spread(a, v, s, {"lower": -1., "upper": 1., "touch_radius": -1e2, "peak": float(np.median(k["peak"])), "stiffness": float(np.median(k["stiffness"])), "damping": float(np.median(k["damping"])), "stop": 0., "rotor": float(np.max(k["rotor"])), "drag": 0., "top_speed": 1e3}.get(a, 0.))
        out[a] = np.atleast_1d(v)
    out["present"] = np.tile(out["everyone"][:, 0], (SLOTS+1, 1)); out["ones"] = np.ones((SLOTS+1, 1)); out["example_only"] = (np.arange(LAYERS+1) == LAYERS)*1.      # what the other network cards need (nets.py)
    own = control_facts(name)[0]; out.update({a: spread(a, v, s) for a, v in own.items()})
    out.update(control.wide(SLOTS, PARTS, POINTS, d, out["mass"], out["carries"], out["rotor"], out["peak"])); out["part_thin"][len(d.mass):] = 1e9
    idle = np.setdiff1d(np.arange(SLOTS), s); out["axis"][idle] = [1., 0., 0.]
    for a, v in {**plain, "dt": d.sample/2}.items(): out[a] = np.array([v])
    to = np.r_[0, s+1]; before = np.zeros(SLOTS, int); before[s] = to[np.asarray(d.plan["before"], int)]
    for l in range(len(WIDTHS)): out[f"up_{l}"] = rows(before[AHEAD[l]:AHEAD[l+1]], AHEAD[l]+1)
    fill = lambda a, n: np.r_[to[np.asarray(a, int)], np.zeros(n-len(a), int)]
    out["at_part"], out["at_point"], out["at_head"], out["at_face"] = rows(fill(plan["body"], PARTS), SLOTS+1), rows(fill(plan["contact"], POINTS), SLOTS+1), rows(to[plan["head"]], SLOTS+1), rows(to[plan["face"]], SLOTS+1)
    has = np.repeat(np.arange(POINTS) < len(d.contact_n), 3)*1.; out["counted"] = np.outer(has, has); out["floor"] = np.array([d.skeleton.floor]); return out, s
def chip_plan(b, route):
    """law.tick's layout, its index arrays the chip's inputs."""
    return {"pins": SLOTS, "levels": [(np.arange(AHEAD[l], AHEAD[l+1]), route(b[f"up_{l}"])) for l in range(len(WIDTHS))], "body": route(b["at_part"]), "contact": route(b["at_point"]), "head": route(b["at_head"]), "face": route(b["at_face"])}
def begins(name, s):
    """What control.py keeps, at the start of a try: a body at rest that means to be as high as it stands."""
    d = kin.kin(name); start = dict(control_facts(name)[1]); _, c, _ = facts(d, name); frame, pivot, _ = places(body_law.NumPy, d.plan, d.constants, np.zeros(len(d.pins)), np.array(d.skeleton.heads[0], float), np.eye(3), np.zeros(6+len(d.pins)))
    start["height"] = np.array([float((c["share"]@(pivot[d.plan["body"]]+d.constants["com"]))[0, 1]-d.skeleton.floor)]); return {a: spread(a, v, s) for a, v in start.items()}
