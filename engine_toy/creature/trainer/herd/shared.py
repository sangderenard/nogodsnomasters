"""One body's numbers in the places the one chip keeps them. A body with fewer joints, parts or points than the largest leaves slots empty: a joint that
turns nothing, a part without mass, a point far above everything. The physics is creature/law.py's text, untouched, and card.py holds it to that."""
from cards import *
import json
LAYOUT = json.load(open("layout.json")); WIDTHS, PARTS, POINTS = LAYOUT["widths"], LAYOUT["parts"], LAYOUT["touches"]; SLOTS = sum(WIDTHS); AHEAD = np.cumsum([0]+WIDTHS)
def slots(d, name):
    """The slot of every pin."""
    at, used = LAYOUT["slots"][name], list(AHEAD[:-1]); out = []
    for l in at: out.append(used[l]); used[l] += 1
    return np.array(out, int)
#: how each constant and state is laid: n pins, N pins and the root before them, m parts, p points; a number: as it is
KINDS = {**dict.fromkeys(("lower", "upper", "peak", "stiffness", "damping", "stop", "rotor", "drag", "top_speed", "rest", "q", "torque", "quick", "slow", "show_q", "show_torque", "want"), "n"), "axis": "n3", "offset": "n3", "like": "n-", "com": "m3", "tensor": "m33", "mass": "m",
         "carries": "mn", "touch": "p3", "touch_radius": "p", "touch_carries": "pn", "contact_n": "p", "near": "NN", "borne": "NN", "bears": "NN", "everyone": "NN", "joints": "Nn", "brain": "N1", "feels": "np", "on_part": "Np", "share": "1m", "trunk_share": "1m", "hidden": "N-", "v": "f"}
def spread(key, a, s, empty=0.):
    """Native rows to slots."""
    a = np.asarray(a, float); says = KINDS.get(key)
    if says is None: return a
    if says == "f": return np.concatenate([a[:6], spread("q", a[6:], s)])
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
    for axis, kind in enumerate(says):
        if kind in "nNmp": a = np.take(a, {"n": s, "N": np.r_[0, s+1], "m": np.arange(sizes[1]), "p": np.arange(sizes[2])}[kind], axis)
    return a
def rows(before, wide):
    out = np.zeros((len(before), wide)); out[np.arange(len(before)), before] = 1.; return out
def fitted(d, name):
    """(every constant of the chip for this body, its slots)."""
    plan, c, plain = facts(d, name); s = slots(d, name); k = {**{a: np.asarray(v, float) for a, v in d.constants.items()}, **c}; out = {}
    for a, v in k.items():
        if a == "identity": v = np.eye(6+SLOTS)
        elif a in KINDS: v = spread(a, v, s, {"lower": -1., "upper": 1., "touch_radius": -1e2, "peak": float(np.median(k["peak"])), "stiffness": float(np.median(k["stiffness"])), "damping": float(np.median(k["damping"])), "stop": 0., "rotor": float(np.max(k["rotor"])), "drag": 0., "top_speed": 1e3}.get(a, 0.))
        out[a] = np.atleast_1d(v)
    idle = np.setdiff1d(np.arange(SLOTS), s); out["axis"][idle] = [1., 0., 0.]
    for a, v in {**plain, "dt": d.sample/2}.items(): out[a] = np.array([v])
    to = np.r_[0, s+1]; before = np.zeros(SLOTS, int); before[s] = to[np.asarray(d.plan["before"], int)]
    for l in range(len(WIDTHS)): out[f"up_{l}"] = rows(before[AHEAD[l]:AHEAD[l+1]], AHEAD[l]+1)
    fill = lambda a, n: np.r_[to[np.asarray(a, int)], np.zeros(n-len(a), int)]
    out["at_part"], out["at_point"], out["at_head"] = rows(fill(plan["body"], PARTS), SLOTS+1), rows(fill(plan["contact"], POINTS), SLOTS+1), rows(to[plan["head"]], SLOTS+1)
    has = np.repeat(np.arange(POINTS) < len(d.contact_n), 3)*1.; out["counted"] = np.outer(has, has); out["floor"] = np.array([d.skeleton.floor]); return out, s
def chip_plan(b, route):
    """law.tick's layout, its index arrays the chip's inputs."""
    return {"pins": SLOTS, "levels": [(np.arange(AHEAD[l], AHEAD[l+1]), route(b[f"up_{l}"])) for l in range(len(WIDTHS))], "body": route(b["at_part"]), "contact": route(b["at_point"]), "head": route(b["at_head"])}
