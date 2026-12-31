"""Any creature, solved from its file: where its mass is, what it stands on, and what it holds upright.

Nothing here knows a species. The armature gives the linkage. The skin gives the mass: the volume it encloses,
made of what `Composition` says, shared to the bones that move it. The lowest skin gives the feet, however many. What two or more
feet hang from is the trunk. That is all `dynamics.Dynamics` and its solved righting need to stand it up.

    body = anybody.load("hound.glb")
    body.center_of_mass(), body.stance()
    d = body.dynamics(); d.step(1/120)
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, replace

import numpy as np

from . import gltf_io
from .skeleton import Bone, Skeleton, Stage, _stages

#: the cells a body's longest side is cut into to weigh it, and how many of them are looked at closely
CELLS, SAMPLES = 160, 12000
#: how far above the lowest skin still counts as sole: a share of the body's height, or of its longest side if that is more
SOLE, FLAT = .02, .006
#: a bone lighter than this share of the body rides its parent; a trunk goes on through bones heavier than the other
LIGHT, TRUNKLIKE = .0008, .06
#: a joint's stops, where a file says nothing of them (degrees), and its strength: against the weight of all it
#: carries held straight out, and for a leg against the body's weight at the leg's length (an adult's knee is .36)
REACH, HOLD, LEG = 60., 3., .36
#: and a joint the ground pushes up through, times the push of a body on half its feet, as far aside as they reach
PUSH = 1.3
#: an axis that turns less than this from stop to stop is no joint (degrees)
STIFF = 8.


@dataclass
class Composition:
    """What a body is made of, by where in it a point lies.

    Every point of the volume knows its `depth` under the skin (m), how `surrounded` it is (the share of the body's
    neighbourhood that is body too, 0 to 1) and how far off its bone's line it is, against the flesh there (`off`: 0 on
    the bone, 1 at the skin). Bone takes the middle of every segment, skin the outside, then fat in from the skin and air out from the most
    surrounded middle, each until its share is used up. The rest is muscle. `field` replaces all of that with any
    density of one's own: field(depth, surrounded, off, place) in kg/m3.
    """
    bone_thickness: float = .30                 # the bone's radius, as a share of the flesh around it
    skin_m: float = .0015
    fat: float = .18                            # share of the volume
    air: float = .04                            # lungs and gut
    bone_kg_m3: float = 1600.                   # with its marrow
    muscle_kg_m3: float = 1060.
    fat_kg_m3: float = 920.
    skin_kg_m3: float = 1100.
    air_kg_m3: float = 150.
    surrounded_kg_m3: float = 0.    # and how much heavier flesh wholly surrounded is than flesh out in the open
    neighbourhood: float = .06                  # how far around it a point looks, as a share of the body's longest side
    field: object = None

    def tissues(self, depth, surrounded, off):
        """(row of `TISSUES` for every point)."""
        kind = np.ones(len(depth), int)
        kind[off < self.bone_thickness] = 0
        rind = max(2*depth.min(), self.skin_m)                     # skin is thinner than a cell: so many of the shallowest
        skin = int(round((depth < rind).sum()*self.skin_m/rind))
        kind[np.argsort(depth)[:skin]] = 3
        soft = np.flatnonzero(kind == 1)
        middle = soft[np.argsort(-surrounded[soft]-1e-3*depth[soft]/depth.max())][:int(round(self.air*len(depth)))]
        kind[middle] = 4
        soft = np.flatnonzero(kind == 1)
        kind[soft[np.argsort(depth[soft])][:int(round(self.fat*len(depth)))]] = 2
        return kind

    def density(self, depth, surrounded, off, place):
        if self.field is not None:
            return np.broadcast_to(np.asarray(self.field(depth, surrounded, off, place), float), depth.shape)
        each = np.array([self.bone_kg_m3, self.muscle_kg_m3, self.fat_kg_m3, self.skin_kg_m3, self.air_kg_m3])[self.tissues(depth, surrounded, off)]
        return np.maximum(each+self.surrounded_kg_m3*(surrounded-.5), 1.) if self.surrounded_kg_m3 else each


TISSUES = ("bone", "muscle", "fat", "skin", "air")


@dataclass
class Volume:
    """A body as points that each stand for the same share of it, and what each knows of where it is."""
    place: np.ndarray
    each_m3: float
    owner: np.ndarray               # (points, bones) shares
    depth: np.ndarray
    surrounded: np.ndarray
    off: np.ndarray
    cell: float


@dataclass
class Parts:
    """What a body's segments are for: rows as `dynamics.Dynamics` keeps them."""
    contacts: tuple                 # (bone, place at rest, radius), of everything that can touch
    feet: list                      # (bone, ankle x pin, ankle z pin, contact rows); the pins None where unknown
    trunk: list
    chest: int
    head: int
    waist: list
    neck: list
    hips: list                      # one row of pins to a foot


class Measured(Skeleton):
    """A skeleton whose segments have been weighed, not read from a table of men."""

    def __init__(self, bones, masses, middles, tensors, floor, top):
        self._measured = np.array(middles, float), np.array(tensors, float)
        self._floor, self._top = float(floor), float(top)
        super().__init__(bones, mass_kg=float(np.sum(masses)))
        self.masses = np.array(masses, float)

    @property
    def middles(self):
        return self._measured[0]

    def segment_inertia(self, i):
        return self._measured[1][i]

    @property
    def floor(self):
        return self._floor

    @property
    def height(self):
        return self._top-self._floor


# ---------------------------------------------------------------------------------------------- weighing
def _inside(xyz, faces, low, cell, shape, axis):
    """Which cells of a grid the skin encloses, by its signed crossings along one axis: a cell inside two shells is
    inside once, and an open hem spoils only the lines that pass through it."""
    a, b = (axis+1) % 3, (axis+2) % 3
    p = (xyz-low)/cell-.5                                         # so a cell's middle is a whole number
    t = p[faces]
    u, v, w = t[..., a], t[..., b], t[..., axis]
    area = (u[:, 1]-u[:, 0])*(v[:, 2]-v[:, 0])-(u[:, 2]-u[:, 0])*(v[:, 1]-v[:, 0])
    keep = np.abs(area) > 1e-14
    u, v, w, area = u[keep], v[keep], w[keep], area[keep]
    u0, v0 = np.ceil(u.min(1)).astype(int), np.ceil(v.min(1)).astype(int)
    nu, nv = np.maximum(np.floor(u.max(1)).astype(int)-u0+1, 0), np.maximum(np.floor(v.max(1)).astype(int)-v0+1, 0)
    many = nu*nv
    row = np.repeat(np.arange(len(many)), many)
    k = np.arange(many.sum())-np.repeat(np.cumsum(many)-many, many)
    i, j = u0[row]+k//np.maximum(nv[row], 1), v0[row]+k % np.maximum(nv[row], 1)
    u, v, w, area = u[row], v[row], w[row], area[row]
    e = [((u[:, (c+1) % 3]-i)*(v[:, (c+2) % 3]-j)-(u[:, (c+2) % 3]-i)*(v[:, (c+1) % 3]-j))/area for c in range(3)]
    hit = (e[0] >= 0) & (e[1] >= 0) & (e[2] >= 0)
    at = np.clip(np.ceil(sum(e[c]*w[:, c] for c in range(3))[hit]), 0, shape[axis]).astype(int)
    grid = np.zeros((shape[a], shape[b], shape[axis]+1), np.int32)
    np.add.at(grid, (i[hit], j[hit], at), -np.sign(area[hit]).astype(int))
    return np.moveaxis(np.cumsum(grid, 2)[..., :-1] > 0, (0, 1, 2), (a, b, axis))


def _nearest(at, to):
    """(which, how far) of the nearest of `to` for every one of `at`."""
    square, near, far = (to**2).sum(1), np.empty(len(at), int), np.empty(len(at))
    for k in range(0, len(at), 400):
        q = at[k:k+400]
        d = square-2*q@to.T
        near[k:k+400] = i = d.argmin(1)
        far[k:k+400] = np.linalg.norm(q-to[i], axis=1)
    return near, far


def _flesh(rig):
    """The skin of a rig without what is worn on it, where the file says which that is and leaves a body beneath."""
    every = [p for m in rig.meshes for p in m.primitives]
    if not every:
        raise ValueError("this rig has no skin to weigh")
    worn = lambda p: p.fabric or "hair" in rig.materials[p.material].get("name", "").lower()
    return [p for p in every if not worn(p)] or every


def fill(rig, neighbourhood=Composition.neighbourhood):
    """The `Volume` a rig's skin encloses: measured unfolded, as it was bound, and carried to the pose the file holds."""
    prims = _flesh(rig)
    folded = rig.folded if all(p.unposed is not None for p in prims) else None
    xyz = np.concatenate([p.positions if folded is None else p.unposed for p in prims])
    first = np.cumsum([0]+[len(p.positions) for p in prims])
    faces = np.concatenate([p.faces+k for p, k in zip(prims, first)])
    joints, weights = np.concatenate([p.joints for p in prims]), np.concatenate([p.weights for p in prims])
    span = np.ptp(xyz, axis=0)
    cell = span.max()/CELLS
    # off the skin's own round numbers, so no line runs along an edge
    low = xyz.min(0)-cell*np.array([1.3719, 1.4142, 1.2361])
    shape = np.ceil((xyz.max(0)+1.5*cell-low)/cell).astype(int)
    body = sum(_inside(xyz, faces, low, cell, shape, axis).astype(int) for axis in range(3)) >= 2
    cells = np.argwhere(body)
    if not len(cells):
        raise ValueError("this rig's skin encloses nothing")
    count = len(cells)
    if count > SAMPLES:
        cells = cells[np.linspace(0, count-1, SAMPLES).astype(int)]
    at = low+(cells+.5)*cell
    # how surrounded: the share of a box about each point that is body, read off a running sum
    r = max(int(round(neighbourhood*CELLS)), 1)
    wide = np.pad(body, r+1).astype(np.int32)
    total = wide.cumsum(0).cumsum(1).cumsum(2)
    a, b = cells, cells+2*r+1
    pick = lambda x, y, z: total[x[:, 0], y[:, 1], z[:, 2]]
    inside = pick(b, b, b)-pick(a, b, b)-pick(b, a, b)-pick(b, b, a)+pick(a, a, b)+pick(a, b, a)+pick(b, a, a)-pick(a, a, a)
    # how deep: to the nearest cell of the body that has air beside it
    open_ = np.pad(body, 1)
    core = open_[1:-1, 1:-1, 1:-1].copy()
    for axis in range(3):
        for way in (1, -1):
            core &= np.roll(open_, way, axis)[1:-1, 1:-1, 1:-1]
    rind = np.argwhere(body & ~core)
    _, depth = _nearest(at, low+(rind+.5)*cell)
    near, _ = _nearest(at, xyz)
    n = len(rig.bones)
    owner = np.zeros((len(at), n))
    np.add.at(owner, (np.arange(len(at))[:, None], joints[near]), weights[near])
    whose = owner.argmax(1)
    # how far off the bone: each point against the line its own segment runs along
    heads, best = np.array([b[2] for b in rig.bones], float), whose
    if folded is not None:
        heads = np.array([np.linalg.solve(m, [*h, 1])[:3] for m, h in zip(folded, heads)])
    off = np.empty(len(at))
    depth = depth+.5*cell
    for i in np.unique(best):
        mine = best == i
        ends = [heads[j] for j, b in enumerate(rig.bones) if b[1] == i]
        middle = at[mine].mean(0)
        away = np.full(mine.sum(), np.inf)
        for end in ends or [2*middle-heads[i]]:
            d = end-heads[i]
            if not ends or np.linalg.norm(d) < .5*np.linalg.norm(2*middle-heads[i]):       # joints bunched at one end say nothing of where the bone runs
                d = 2*middle-2*heads[i]
            k = np.clip((at[mine]-heads[i])@d/max(d@d, 1e-12), 0, 1)
            away = np.minimum(away, np.linalg.norm(at[mine]-heads[i]-k[:, None]*d, axis=1))
        off[mine] = away/(away+depth[mine])
    if folded is not None:
        at = np.einsum("pb,bij,pj->pi", owner, folded[:, :3], np.pad(at, ((0, 0), (0, 1)), constant_values=1.))
    for name, share in (rig.extras.get("light") or {}).items():       # fur and feather: so much of what it looks
        owner[:, [i for i, b in enumerate(rig.bones) if b[0] == name]] *= share
    return Volume(at, count*cell**3/len(at), owner, depth, inside/(2*r+1)**3, off, cell)


def weigh(volume, made=None):
    """(mass, middle, inertia about it) of every bone, for a body made of `made`."""
    v, made = volume, made or Composition()
    share = v.owner*(made.density(v.depth, v.surrounded, v.off, v.place)*v.each_m3)[:, None]
    mass = share.sum(0)
    middle = (v.place.T@share/np.where(mass > 0, mass, 1)).T
    tensor = np.zeros((len(mass), 3, 3))
    for i in np.flatnonzero(mass):
        d = v.place-middle[i]
        square = np.einsum("p,pa,pb->ab", share[:, i], d, d)
        tensor[i] = np.trace(square)*np.eye(3)-square+mass[i]*v.cell**2/6*np.eye(3)
    return mass, middle, tensor


# ---------------------------------------------------------------------------------------------- reading its build
def _soles(rig):
    """Skin low enough to stand on, by the bone that moves it: {bone: places}."""
    out, prims = {}, [p for m in rig.meshes for p in m.primitives]          # shoes too: they are what stands
    ys = np.concatenate([p.positions[:, 1] for p in prims])
    floor, top = ys.min(), ys.max()
    span = np.ptp(np.concatenate([p.positions for p in prims]), axis=0).max()
    for p in prims:
        low = p.positions[:, 1] < floor+max(SOLE*(top-floor), FLAT*span)
        owner = np.take_along_axis(p.joints, p.weights.argmax(1)[:, None], 1)[:, 0]
        for i in np.unique(owner[low]):
            out.setdefault(int(i), []).append(p.positions[low & (owner == i)])
    return {i: np.concatenate(v) for i, v in out.items()}, float(floor), float(top)


def _line(parent, i):
    out = []
    while i >= 0:
        out.append(i)
        i = parent[i]
    return out


def measure(rig, made=None, volume=None):
    """A `Measured` skeleton of any rig, with its `parts`."""
    names, parent = [b[0] for b in rig.bones], [b[1] for b in rig.bones]
    heads, n = np.array([b[2] for b in rig.bones], float), len(names)
    if parent.count(-1) != 1:
        raise ValueError(f"a body has one root bone, and this rig has {parent.count(-1)}")
    jointed = rig.extras.get("joints") or {}
    volume = volume or fill(rig, (made or Composition()).neighbourhood)
    mass, middle, tensor = weigh(volume, made)
    for name, kg in (rig.extras.get("mass") or {}).items():            # a machine's parts have known weights: their shapes say the rest
        i = names.index(name)
        mass[i], tensor[i] = kg, tensor[i]*(kg/max(mass[i], 1e-12))
    middle[mass == 0] = heads[mass == 0]
    size = volume.owner.sum(0)*volume.each_m3
    total = mass.sum()
    soles, floor, top = _soles(rig)
    under = [[j for j in range(n) if i in _line(parent, j)] for i in range(n)]
    whole = np.array([mass[u].sum() for u in under])
    solid = mass > LIGHT*total

    # a foot is the highest of touching bones that hang from one another
    grounded = {i: next(j for j in reversed(_line(parent, i)) if j in soles) for i in soles}
    # and toes that spread from one light bone are one foot
    while True:
        feet = sorted(set(grounded.values()))
        bears = [sum(f in u for f in feet) for u in under]
        spread = [i for i in range(n) if bears[i] >= 2 and mass[i] < TRUNKLIKE*total and parent[i] >= 0 and bears[i] < len(feet)
                  and not any(bears[j] >= 2 for j in under[i] if j != i)]
        if not spread:
            break
        grounded = {i: spread[0] if g in under[spread[0]] else g for i, g in grounded.items()}
    trunk = [i for i in range(n) if solid[i] and bears[i] >= 2] or [int(np.argmax(mass))]
    legs = [[i for i in _line(parent, f) if i not in trunk and bears[i] == 1] for f in feet]
    legged = {i for leg in legs for i in leg}
    while True:                                                   # and on through what is as heavy as a trunk
        more = [j for j in range(n) if parent[j] == trunk[-1] and j not in legged and j not in trunk and mass[j] > TRUNKLIKE*total
                and mass[j] > .5*mass[trunk[-1]] and whole[j] > 1.01*mass[j]]
        if not more:
            break
        trunk.append(max(more, key=lambda j: whole[j]))
    # the head ends the heaviest branch off the trunk's middle plane that is no leg
    across = float(mass[trunk]@middle[trunk, 0]/mass[trunk].sum())
    branch = [j for j in range(n) if parent[j] in trunk and j not in trunk and j not in legged and solid[under[j]].any()]
    central = [j for j in branch if abs(heads[j, 0]-across) < .03*(top-floor)] or branch
    named = [i for i in range(n) if "head" in names[i].lower() and solid[i]]
    if named:
        head = max(named, key=lambda i: mass[i])
    elif central:
        limb = under[max(central, key=lambda j: whole[j])]
        head = [i for i in limb if mass[i] > .25*mass[limb].max()][-1]
    else:
        head = trunk[-1]

    bones, tails = [], np.empty((n, 3))
    for i in range(n):
        below = [j for j in range(n) if parent[j] == i and solid[under[j]].any()]
        tails[i] = heads[max(below, key=lambda j: whole[j])] if below else heads[i]+2*(middle[i]-heads[i]) if solid[i] else heads[i]
        length = max(np.linalg.norm(tails[i]-heads[i]), 1e-3)
        radius = math.sqrt(size[i]/(math.pi*length))
        stages = ()
        if parent[i] >= 0 and solid[i]:
            arm = np.linalg.norm((mass[under[i]]@middle[under[i]])/whole[i]-heads[i])
            peak = HOLD*9.81*whole[i]*arm
            if i in legged:
                peak = max(peak, LEG*9.81*total*max(heads[i, 1]-floor, 2*radius)*2/len(feet))
            elif i in trunk:
                peak = max(peak, LEG*9.81*total*max(heads[i, 1]-floor, 2*radius))
            stands = [soles[j] for j in under[i] if j in soles and grounded[j] in feet]
            if stands and i not in trunk:                       # the ground pushes up through it, as far aside as its soles reach
                aside = np.concatenate(stands)[:, [0, 2]]-heads[i, [0, 2]]
                peak = max(peak, PUSH*9.81*total*np.linalg.norm(aside, axis=1).max()*2/len(feet))
            peak = max(peak, .02)
            if said := jointed.get(names[i]):                   # the file knows this joint: its own axes, its own stops
                stages = tuple(Stage(tuple(axis), math.radians(low), math.radians(high), peak, letter, True)
                               for letter, axis, (low, high) in zip("xyz", said["axes"], said["stops"]) if high-low >= STIFF)
            else:
                stages = _stages(*((axis, -REACH, REACH, peak) for axis in ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))))
        bones.append(Bone(names[i], names[parent[i]] if parent[i] >= 0 else None, tuple(heads[i]), stages, max(mass[i]/total, 1e-9), tuple(tails[i]), radius))
    s = Measured(bones, mass, middle, tensor, floor, top)

    rows, spots = [], []
    for f in feet:
        mine, owner = [], []
        for i, g in grounded.items():
            if g == f:
                mine.append(soles[i]), owner.extend([i]*len(soles[i]))
        mine = np.concatenate(mine)
        chosen = sorted({int(np.argmax(mine[:, 0]*x+mine[:, 2]*z)) for x in (1, -1) for z in (1, -1)})
        rows.append(list(range(len(spots), len(spots)+len(chosen))))
        spots += [(owner[k], np.array([mine[k, 0], floor, mine[k, 2]]), 0.) for k in chosen]
    for i in range(n):
        if solid[i] and i not in feet and i not in soles:
            spots.append((i, heads[i], min(bones[i].radius, heads[i, 1]-floor-1e-3)))
    pins = lambda row: [k for i in row for k in s.pins_of[i]]
    s.parts = Parts(tuple(map(np.array, zip(*spots))), [(f, None, None, r) for f, r in zip(feet, rows)], trunk, trunk[-1], head,
                    pins(trunk[1:]), pins([i for i in _line(parent, head) if i not in trunk]), [pins(leg[-1:]) for leg in legs])
    return s


class Body:
    """A creature nobody described: its file, weighed and able to stand."""

    def __init__(self, rig, *, made=None):
        self.rig, self.made = rig, made or made_of(rig)
        self.volume = fill(rig, self.made.neighbourhood)
        self.skeleton = measure(rig, self.made, self.volume)
        self.angles, self.root, self.turn = np.zeros(len(self.skeleton.pins)), self.skeleton.heads[0].copy(), np.eye(3)

    def remake(self, **made):
        """The same body of other stuff: `remake(fat=.4, bone_thickness=.2)`, or a `field` of one's own."""
        self.made = replace(self.made, **made)
        if "neighbourhood" in made:
            self.volume = fill(self.rig, self.made.neighbourhood)
        self.skeleton = measure(self.rig, self.made, self.volume)
        return self

    def composition(self):
        """What share of its mass each tissue is."""
        v = self.volume
        kind = self.made.tissues(v.depth, v.surrounded, v.off)
        rho = replace(self.made, field=None).density(v.depth, v.surrounded, v.off, v.place)
        return {name: float(rho[kind == k].sum()/rho.sum()) for k, name in enumerate(TISSUES)}

    def alike(self, *, high=1., kg=60.):
        """The same body at the size the righting is tuned for: its weight `high` up and `kg` heavy. (body, scale).

        Bodies of one shape move alike whatever their size, a small one faster: `t` seconds of this one are
        t/sqrt(scale) of the real one's.
        """
        scale = high/(self.center_of_mass()[1]-self.skeleton.floor)
        denser = kg/(self.skeleton.masses.sum()*scale**3)
        rig = copy.deepcopy(self.rig)
        rig.bones = [(b[0], b[1], np.asarray(b[2])*scale, *b[3:]) for b in rig.bones]
        for m in rig.meshes:
            for p in m.primitives:
                p.positions = p.positions*scale
                p.unposed = None if p.unposed is None else p.unposed*scale
        if rig.folded is not None:
            rig.folded[:, :3, 3] *= scale
        if "mass" in rig.extras:
            rig.extras = {**rig.extras, "mass": {n: m*denser*scale**3 for n, m in rig.extras["mass"].items()}}
        stuff = {f: getattr(self.made, f)*denser for f in Composition.__dataclass_fields__ if f.endswith("kg_m3")}
        body = Body(rig, made=replace(self.made, skin_m=self.made.skin_m*scale, **stuff))
        had = {p.identity: a for p, a in zip(self.skeleton.pins, self.angles)}      # a part may be just light enough to lose its pins
        body.angles = np.array([had.get(p.identity, 0.) for p in body.skeleton.pins])
        body.root, body.turn = self.root*scale, self.turn.copy()
        return body, scale

    def poise(self, most=35.):
        """Lean on its ankles until its weight falls over the middle of its two feet, soles still flat. A body drawn
        without a thought for its weight stands on this."""
        s = self.skeleton
        feet = [f[0] for f in s.parts.feet]
        pins = [next(k for k in s.pins_of[f] if s.pins[k].stage.letter == "x") for f in feet]
        flat = np.mean([s.parts.contacts[1][row].mean(0) for *_, row in s.parts.feet], 0)

        def lean(angle):
            self.angles[pins] = angle
            turns, places = s.forward(self.angles, s.heads[0], np.eye(3))
            self.turn = turns[feet[0]].T
            self.root = s.heads[feet[0]]+self.turn @ (s.heads[0]-places[feet[0]])
            return (self.center_of_mass()-flat)[2]

        low, high = max(-math.radians(most), *s.lower[pins]), min(math.radians(most), *s.upper[pins])
        a, b = lean(low), lean(high)
        if a*b > 0:
            raise ValueError("no lean its ankles have puts its weight over its feet")
        for _ in range(40):
            mid = (low+high)/2
            low, high = (mid, high) if lean(mid)*a > 0 else (low, mid)
        return self

    def center_of_mass(self, angles=None):
        """(m), in the pose it is in or one given."""
        s = self.skeleton
        turns, places = s.forward(self.angles if angles is None else angles, self.root, self.turn)
        return s.masses@(places+np.einsum("bij,bj->bi", turns, s.middles-s.heads))/s.masses.sum()

    def stance(self):
        """What it stands on and how safely: feet, the outline they make, and how far inside it the weight falls (m)."""
        s = self.skeleton
        bone, at, _ = s.parts.contacts
        turns, places = s.forward(self.angles, self.root, self.turn)
        spots = places[bone]+np.einsum("bij,bj->bi", turns[bone], at-s.heads[bone])
        spots = spots[[k for *_, row in s.parts.feet for k in row]]
        low = spots[spots[:, 1] < spots[:, 1].min()+SOLE*s.height]
        edge = outline(low[:, [0, 2]])
        return {"feet": [s.bones[f[0]].name for f in s.parts.feet], "outline": edge, "margin": margin(edge, self.center_of_mass()[[0, 2]])}

    def dynamics(self, *, tensors="numpy"):
        """It, standing, on the solved righting. "compiled" builds kernels for this layout, once, in some minutes."""
        from .dynamics import Dynamics
        d = Dynamics(self.skeleton, tensors=tensors)
        d.place(self.angles, self.root, self.turn)
        d.balance = "intent"
        return d


def made_of(rig):
    """What a file from the creature maker says its body is made of; any other body is an ordinary one."""
    said = (rig.extras.get("made") or {}) if rig.extras.get("schema") == "creature-body-v1" else {}
    plain = {k: float(v) for k, v in said.items() if k in Composition.__dataclass_fields__ and k != "field"}
    return Composition(**plain)


def load(source, *, made=None):
    """Any skinned character file, whatever its bones are called."""
    return Body(gltf_io.read(source), made=made)


def outline(points):
    """The convex outline of points on the ground, in order round it."""
    p = sorted(map(tuple, np.asarray(points, float)))
    cross = lambda o, a, b: (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    halves = []
    for row in (p, p[::-1]):
        half = []
        for q in row:
            while len(half) > 1 and cross(half[-2], half[-1], q) <= 0:
                half.pop()
            half.append(q)
        halves += half[:-1]
    return np.array(halves)


def margin(edge, point):
    """How far inside an outline a point is; negative outside (m)."""
    after = np.roll(edge, -1, 0)
    along = after-edge
    size = np.maximum(np.linalg.norm(along, axis=1), 1e-12)
    return float(((along[:, 0]*(point[1]-edge[:, 1])-along[:, 1]*(point[0]-edge[:, 0]))/size).min())
