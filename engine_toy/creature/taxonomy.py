"""Every vertebrate as one table of bones, and a family tree to walk between them.

The bones are homologous: a dog's paw, a horse's cannon bone and a hen's wing tip are the same row, `Hand`. The tips of the
tree are animals somebody measured. What lies behind them is worked out backward: each ancestor is the body that asks
the least change of the branches around it, a short branch counting for more than a long one. So a body is a place on
the tree (`at("Dog")`, `between("Dog", "Person", .4)`), and an individual a small walk of its own from there (`one_of`).

Joint stops are inherited: a branch says only what is different about it, and whatever hangs below it has that too.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DATA = json.loads((Path(__file__).with_name("taxonomy.json")).read_text(encoding="utf-8"))
#: bone -> (parent, whether there are two); every parent stands before its children
BONES = {name: (row[0], bool(row[1])) for name, row in DATA["bones"].items()}
ROWS = list(BONES)
#: a row: the bone's own line (3), where it starts from its parent's start (3), its radius at each end (2), all against body
#: size, and whether there is such a bone at all (1)
WIDTH = 9
#: how far one individual is from its kind, as a share: along a bone, and through it
APART = {"long": .05, "thick": .08, "size": .06}


@dataclass
class Plan:
    """One body: `rows` (bones, 9) in shares of `size` (m), and each joint's stops (degrees)."""
    rows: np.ndarray
    size: float
    pelvis: np.ndarray
    stops: dict
    made: dict
    name: str
    hide: tuple = (.8, .7, .6)

    def bones(self):
        """[name, parent, head xyz, tail xyz, radius, radius, paired], in metres, leaving out what this body does not have."""
        head, tail, out, stands = {}, {}, [], {}
        for name, row, there in zip(ROWS, self.rows*self.size, self.rows[:, 8]):
            parent, paired = BONES[name]
            head[name] = self.pelvis*self.size if parent is None else head[parent]+row[3:6]
            tail[name] = head[name]+row[:3]
            here = there >= .5
            stands[name] = name if here or parent is None else stands[parent]
            if here or parent is None:
                out.append([name, None if parent is None else stands[parent], *head[name], *tail[name], *row[6:8], int(paired)])
        return out

    def page(self):
        """It as the creature maker's page takes it."""
        said = DATA["animals"].get(DATA["tree"][self.name].get("animal"), {}).get("poses", {})
        plain = lambda v: [round(float(x), 6) for x in np.ravel(v)]
        return {"bones": [[*b[:2], *plain(b[2:10]), b[10]] for b in self.bones()], "poses": {"Stand": {}, **said}, "made": self.made, "light": light(self.name), "hide": plain(self.hide),
                "joints": {n: {"axes": [plain(a) for a in j["axes"]], "stops": [plain(x) for x in j["stops"]]} for n, j in self.joints().items()}}

    def joints(self):
        """{bone: {axes: bend, side and twist in the body's frame, stops: degrees from how it stands}}, for the left."""
        rows, out = {b[0]: b for b in self.bones()}, {}
        for name, b in rows.items():
            if b[1] is not None:
                p = rows[b[1]]
                out[name] = joint(np.subtract(p[5:8], p[2:5]), np.subtract(b[5:8], b[2:5]), self.stops[name], name)
        return out


def joint(above, below, stops, name=""):
    """A joint's axes and its stops from where it stands. `stops` is [bend from, bend to, side, twist, hinge?]: a hinge's
    bend is the angle between the two bones, 0 straight, which no animal can take past straight."""
    unit = lambda v: v/max(np.linalg.norm(v), 1e-12)
    a, t = unit(np.asarray(above, float)), unit(np.asarray(below, float))
    low, high, side, twist, hinge = stops
    sense = np.array([hinge or 1., 0., 0.])
    across = np.cross(a, t)
    angle = math.degrees(math.atan2(np.linalg.norm(across), a@t))
    if hinge and angle > 20.:                                     # the limb's own plane says which way it folds
        bend = unit(across)
    else:
        bend = sense if abs(t[0]) < .8 else np.array([0., 0., 1.])
        bend = unit(bend-(bend@t)*t)
        angle = angle*np.sign(across@bend) if hinge else 0.
    if hinge:
        low, high = min(low-angle, 0.), max(high-angle, 0.)
    return {"axes": [bend, np.cross(t, bend), t], "stops": [[low, high], [-side, side], [-twist, twist]]}


def _tip(kind):
    """An animal's measured bones as rows. A bone it lacks is a point where its parent ends."""
    bones = DATA["animals"][kind]["bones"]
    head = {n: np.array(b[1:4]) for n, b in bones.items()}
    size = sum(np.linalg.norm(np.subtract(bones[n][4:7], bones[n][1:4])) for n in ("Pelvis", "Loin", "Ribs") if n in bones)
    rows, start, end = np.zeros((len(ROWS), WIDTH)), {}, {}
    for k, name in enumerate(ROWS):
        parent = BONES[name][0]
        if name in bones:
            b = bones[name]
            start[name], end[name] = head[name], np.array(b[4:7])
            rows[k, 6:8] = b[7:9]
            rows[k, 8] = size
        else:
            start[name] = end[name] = end[parent] if parent else np.zeros(3)
        if parent:
            rows[k, 3:6] = start[name]-start[parent]
        rows[k, :3] = end[name]-start[name]
    return rows/size, size, head["Pelvis"]/size, DATA["animals"][kind]["hide"]


def _coded(rows):
    """Rows as the tree walks them. A leg's bone is how long it looks from the side and which way it points, so that
    halfway between two legs is a leg and not a short one; and a bone further down is kept against the end of the last."""
    out = rows.copy()
    for leg in DATA["legs"]:
        for above, name in zip([None]+leg, leg):
            i = ROWS.index(name)
            if above:
                out[i, 3:6] -= rows[ROWS.index(above), :3]
            y, z = rows[i, 1:3]
            out[i, 1:3] = math.hypot(y, z), math.atan2(z, -y) if math.hypot(y, z) > 1e-6 else out[ROWS.index(above), 2]
    return out


def _plain(coded):
    """`_coded`, undone."""
    out = coded.copy()
    for leg in DATA["legs"]:
        for above, name in zip([None]+leg, leg):
            i = ROWS.index(name)
            reach, a = coded[i, 1:3]
            out[i, 1:3] = -reach*math.cos(a), reach*math.sin(a)
            if above:
                out[i, 3:6] += out[ROWS.index(above), :3]
    return out


def _backward():
    """The table of every branch: tips as measured, ancestors solved so that change over time is least (the sum over
    branches of change squared over time, and over how much faster than its kin a line is known to have changed)."""
    tree = DATA["tree"]
    names, at = list(tree), {n: i for i, n in enumerate(tree)}
    tips = {n: _tip(tree[n]["animal"]) for n in names if "animal" in tree[n]}
    flat = lambda r, s, p, hide: np.concatenate([_coded(r).ravel(), p, [math.log(s)], hide, [_four(r)]])
    known = {at[n]: flat(*v) for n, v in tips.items()}
    n = len(names)
    pull = np.zeros((n, n))
    for name, node in tree.items():
        if node["from"]:
            i, j = at[name], at[node["from"]]
            w = 1/(max(tree[node["from"]]["ago"]-node["ago"], 1.)*node.get("haste", 1.))
            pull[[i, j], [i, j]] += w
            pull[[i, j], [j, i]] -= w
    fixed, open_ = sorted(known), [i for i in range(n) if i not in known]
    value = np.zeros((n, len(ROWS)*WIDTH+8))
    value[fixed] = [known[i] for i in fixed]
    # a branch nobody has measured hangs from its ancestor by one line, and so is that ancestor until something says more
    value[open_] = np.linalg.solve(pull[np.ix_(open_, open_)], -pull[np.ix_(open_, fixed)]@value[fixed])
    k = len(ROWS)*WIDTH
    for name, v in zip(names, value):
        node, rows = tree[name], v[:k].reshape(-1, WIDTH)
        rows[:] = _plain(rows)
        if "size" in node:                                        # known a little: its branch's body, with that changed
            _change(rows, *(np.array([node[w].get(b, 1.) for b in ROWS])[:, None] for w in ("long", "thick")), node.get("stands", {}))
            v[k+3], v[k+4:k+7] = math.log(node["size"]), node["hide"]
        if name not in tips:
            _ground(v)
    return dict(zip(names, value))


def _four(rows):
    """Whether a measured body's forefeet are on the ground with its hind ones."""
    return float(abs(_stands(rows, 0)-_stands(rows)) < .1)


def _ground(value):
    """Stand a solved body on the ground, on all fours if more of its kin stand so than do not."""
    k = len(ROWS)*WIDTH
    rows = value[:k].reshape(-1, WIDTH)
    if value[k+7] > .5:
        _level(rows)
    value[k+1] = _stands(rows)


def _change(rows, long, thick, stands={}):
    """Lengthen and thicken bones in place; what hangs from a bone goes with its end. `stands` points a bone, seen from
    the side, so many degrees forward of straight down."""
    parent = np.array([ROWS.index(p) if p else -1 for p, _ in BONES.values()])
    ends = rows[:, :3].copy()
    for name, degrees in stands.items():
        i = ROWS.index(name)
        reach, a = np.hypot(*rows[i, 1:3]), math.radians(degrees)
        rows[i, 1:3] = -reach*math.cos(a), reach*math.sin(a)
    rows[:, :3] *= long
    for i, p in enumerate(parent):
        if p >= 0:                                                # along the parent as far as before, in shares of it; aside as it is thick
            line = ends[p]
            k = rows[i, 3:6]@line/max(line@line, 1e-12)
            rows[i, 3:6] = k*rows[p, :3]+(rows[i, 3:6]-k*line)*thick[p]
    rows[:, 6:8] *= thick


def _level(rows):
    """Pitch the trunk in front of the pelvis until the forefeet stand as low as the hind ones. An animal on four legs
    takes this from its own legs, not from an ancestor it shares with something that walks upright."""
    trunk = [ROWS.index(b) for b in ("Loin", "Ribs")]
    hung = [i for i, (p, _) in enumerate(BONES.values()) if p in ("Loin", "Ribs")]
    was = rows.copy()

    def gap(a):
        c, s = math.cos(a), math.sin(a)
        turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
        rows[trunk, :3] = was[trunk, :3]@turn.T
        rows[hung, 3:6] = was[hung, 3:6]@turn.T
        return _stands(rows, 0)-_stands(rows)

    angles = np.radians(np.arange(-90., 91.))
    gaps = np.array([gap(a) for a in angles])
    cross = [i for i in range(len(angles)-1) if gaps[i]*gaps[i+1] <= 0]
    if not cross:                                                 # its arms do not reach the ground: it stands on two
        rows[:] = was
        return
    i = min(cross, key=lambda i: abs(angles[i]))                   # the least turn that does it
    low, high = angles[i], angles[i+1]
    for _ in range(40):
        mid = (low+high)/2
        low, high = (mid, high) if gap(mid)*gaps[i] > 0 else (low, mid)
    gap((low+high)/2)


def _stands(rows, leg=1):
    """How far under the pelvis's start the feet reach (`leg` 1 the hind ones, 0 the fore)."""
    y, low = {}, 0.
    for name, row in zip(ROWS, rows):
        parent = BONES[name][0]
        y[name] = (y[parent]+row[4]) if parent else 0.
        if name in DATA["legs"][leg] and row[8] >= .5:
            low = min(low, y[name]+row[1]-row[7])
    return -low


TABLE = _backward()


def lineage(name):
    """From a branch back to the first vertebrate on land."""
    out = [name]
    while DATA["tree"][out[-1]]["from"]:
        out.append(DATA["tree"][out[-1]]["from"])
    return out


def path(a, b):
    """The way from one branch to another, through the last ancestor they share."""
    up, down = lineage(a), lineage(b)
    shared = next(n for n in up if n in down)
    return up[:up.index(shared)+1]+down[:down.index(shared)][::-1]


def stops(name):
    """Every joint's stops at a branch: its own, or else the nearest ancestor's that says."""
    out = {}
    for node in reversed(lineage(name)):
        out.update(DATA["tree"][node].get("stops", {}))
    return out


def light(name):
    """The parts that are mostly fur or feather, and how much of each is not."""
    return {k: v for node in reversed(lineage(name)) for k, v in DATA["tree"][node].get("light", {}).items()}


def _made(name):
    out = {}
    for node in reversed(lineage(name)):
        out.update(DATA["tree"][node].get("made", {}))
    return out


def _plan(value, stop, made, name):
    k = len(ROWS)*WIDTH
    return Plan(value[:k].reshape(-1, WIDTH).copy(), math.exp(value[k+3]), value[k:k+3].copy(), stop, made, name, tuple(value[k+4:k+7]))


def at(name):
    return _plan(TABLE[name], stops(name), _made(name), name)


def living():
    """Every animal alive or dug up: the tips of the tree."""
    return [n for n, node in DATA["tree"].items() if "animal" in node or "size" in node]


def between(a, b, share):
    """A body `share` of the time along the way from one branch to another: 0 is `a`, 1 is `b`."""
    way = path(a, b)
    ago = [DATA["tree"][n]["ago"] for n in way]
    along = np.cumsum([0.]+[max(abs(x-y), 1.) for x, y in zip(ago, ago[1:])])
    s = min(max(share, 0.), 1.)*along[-1]
    i = min(int(np.searchsorted(along, s, side="right"))-1, len(way)-2) if len(way) > 1 else 0
    if len(way) == 1:
        return at(a)
    k = (s-along[i])/(along[i+1]-along[i])
    p, q = stops(way[i]), stops(way[i+1])
    mixed = {n: [(1-k)*x+k*y for x, y in zip(p[n][:4], q[n][:4])]+[p[n][4] if k < .5 else q[n][4]] for n in p}
    u, v = _made(way[i]), _made(way[i+1])
    made = {n: (1-k)*u.get(n, v.get(n))+k*v.get(n, u.get(n)) for n in {**u, **v}}
    u_, v_ = TABLE[way[i]].copy(), TABLE[way[i+1]].copy()
    n = len(ROWS)*WIDTH
    for x in (u_, v_):
        x[:n] = _coded(x[:n].reshape(-1, WIDTH)).ravel()
    value = (1-k)*u_+k*v_
    value[:n] = _plain(value[:n].reshape(-1, WIDTH)).ravel()
    if 0 < k < 1:
        _ground(value)
    return _plan(value, mixed, made, way[i] if k < .5 else way[i+1])


def one_of(plan, seed):
    """An individual: the same animal, with bones a little longer or thicker of its own. The same seed is the same one."""
    r = np.random.default_rng(seed)
    long, thick = (np.exp(APART[k]*r.standard_normal((len(ROWS), 1))) for k in ("long", "thick"))
    rows = plan.rows.copy()
    # legs as long as each other, or it could not stand as its kind stands
    for leg in DATA["legs"]:
        rowsof = [ROWS.index(b) for b in leg]
        long[rowsof] = long[rowsof].mean()
    before = _stands(rows)
    _change(rows, long, thick)
    pelvis = plan.pelvis+[0., _stands(rows)-before, 0.]
    return Plan(rows, plan.size*math.exp(APART["size"]*r.standard_normal()), pelvis, plan.stops, plan.made, plan.name, plan.hide)


@dataclass
class Leg:
    """What makes one leg a haunch or a hip, flat-footed, on its toes or on its nail: continuous, and all it needs.

    `fold` is the thigh, forward of straight down (a person's 0, a cat's folded against the belly). `heel` is how steeply
    the foot stands (0 flat, 90 on the tip of the toe). `under` is how far ahead of the hip the foot bears, in leg lengths.
    `shares` are the leg's length among thigh, shin and foot. Degrees.
    """
    fold: float
    heel: float
    under: float
    shares: tuple

    def solve(self):
        """The rest of the leg, in closed form: the shin must bring the foot to where it bears.

        a sin(fold) + b sin(shin) + c cos(heel) = under. From that the hip's height, both joints' bends, and what each joint has to
        make to stand: the ground pushes straight up under the foot, so a joint's effort is how far aside of that it is.
        """
        a, b, c = self.shares
        f, h = math.radians(self.fold), math.radians(self.heel)
        need = (self.under-a*math.sin(f)-c*math.cos(h))/b
        if abs(need) > 1.:
            raise ValueError("no shin reaches: the foot is too far from under this hip")
        s = math.asin(need)
        knee, ankle = a*math.sin(f), self.under-c*math.cos(h)
        return {"shin": math.degrees(s), "knee": self.fold-math.degrees(s), "ankle": 90.-self.heel-math.degrees(s),
                "height": a*math.cos(f)+b*math.cos(s)+c*math.sin(h),
                "effort": {"hip": self.under, "knee": self.under-knee, "ankle": self.under-ankle}}


def leg(plan):
    """A body's hind leg as those numbers. Its foot is what stands on the ground: a horse's is its cannon and hoof."""
    row = {b: plan.rows[ROWS.index(b), 1:3] for b in ("Thigh", "Shin", "Foot", "Toes")}
    row["Foot"] = row["Foot"]+row.pop("Toes")
    size = {b: math.hypot(*v) for b, v in row.items()}
    whole = sum(size.values())
    way = lambda v: math.degrees(math.atan2(v[1], -v[0]))
    return Leg(way(row["Thigh"]), 90.-way(row["Foot"]), sum(v[1] for v in row.values())/whole, tuple(v/whole for v in size.values()))


def page_data():
    """All of it as the creature maker's page reads it: every branch solved, its stops resolved."""
    k = len(ROWS)*WIDTH
    clean = lambda v: [round(float(x), 5) for x in v]
    return {"rows": ROWS, "bones": BONES, "legs": DATA["legs"],
            "tree": {n: {"from": node["from"], "ago": node["ago"], "table": clean(TABLE[n][:k]), "pelvis": clean(TABLE[n][k:k+3]), "size": math.exp(TABLE[n][k+3]),
                         "hide": clean(TABLE[n][k+4:k+7]), "stops": stops(n), "made": _made(n), "four": round(float(TABLE[n][k+7]), 3), "poses": DATA["animals"].get(node.get("animal"), {}).get("poses")} for n, node in DATA["tree"].items()}}
