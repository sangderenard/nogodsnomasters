"""What is inside a creature, what a bullet does on its way through it, and what the animal can still do after.

There are no hit points. A body is laid out from its own skeleton and skin: spine, ribs, skull and limb bones, heart, lungs, liver,
kidneys, gut, brain, cord and the great vessels, each where its own trunk, neck and head put it, as big as its mass says. A bullet loses
speed to whatever it passes (`path`), and leaves holes and broken bones there. What follows is plumbing and nerves (`Life`): blood runs out
of the holes as its pressure drives it, the heart pumps what is left, and the brain lasts as long as it is supplied.

    inside = lay_out(body)                              # once for a body: shapes at rest, each on a bone
    wound = path(inside, turns, places, muzzle, direction, get_calibre("9mm"))
    life = Life(inside); life.hurt(wound); life.step(dt); life.awake, life.legs

Where the numbers are from. Looked up: resistance of 10% gelatin, 340 kg/m3 and 560 kPa (Gao and others on rifle bullets in gelatin), which
stands for flesh; skin gives way at 1.25 A/m + 22 m/s (Sperrazza and Kokinakis, A/m in cm2/g); the heart is .55% of a mammal and its blood 7%;
the heart pumps 187 M^.81 mL/min at 241 M^-.25 beats (Stahl 1967); with the brain's blood stopped a person is out after 5 to 10 s, 6.4 to 6.9
on average (Rossen, Kabat and Anderson 1943); a loss of 15% of the blood changes little, from 30 to 40% the pressure falls and the mind
clouds, and over 40% is fatal untreated (the ATLS classes). NOT looked up, and marked `assumed` below: the other organs' sizes and places,
bone's strength, how much softer fat, lung and brain are than gelatin, how freely each tissue bleeds, and the pressures.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

# ------------------------------------------------------------------------------------------------ tissues
#: (half the density times the drag, kg/m3; the strength, Pa; how freely a hole in it bleeds, 1 = an open vessel)
GELATIN = 340., 560e3


def _skin_strength(thickness=.0015, mass=.008, diameter=.00902):
    """What skin must resist with so that a service pistol's bullet is stopped by it under Sperrazza and Kokinakis's speed."""
    area = math.pi*diameter**2/4
    v = 1.25*(area*1e4)/(mass*1e3)+22.
    return .5*mass*v*v/(area*thickness)


TISSUE = {
    "air": (0., 0., 0.),
    "skin": (GELATIN[0], _skin_strength(), .001),
    "fat": (300., 300e3, .001),                         # assumed
    "muscle": (*GELATIN, .004),                         # its bleeding assumed
    "gut": (320., 300e3, .006),                         # assumed
    "lung": (85., 100e3, .05),                          # a quarter as dense: assumed
    "liver": (*GELATIN, .10), "kidney": (*GELATIN, .25), "heart": (*GELATIN, 1.),
    "brain": (*(GELATIN[0], 200e3), .10), "cord": (*(GELATIN[0], 200e3), .01),
    "vessel": (GELATIN[0], 1.0e6, 1.),
    "bone": (580., 130e6, .003),                         # cortical bone's crushing strength: assumed
}
KINDS = tuple(TISSUE)
TABLE = np.array([TISSUE[k] for k in KINDS])
#: the part of a body each organ is of its mass. Heart: looked up. The rest: assumed, a person's round numbers
SHARE = {"heart": .0055, "lung": .016, "liver": .025, "kidney": .0042, "brain": .020}
DENSITY = {"heart": 1060., "lung": 250., "liver": 1060., "kidney": 1050., "brain": 1040.}
BLOOD, PRESSURE, BLOOD_KG_M3 = .07, 13300., 1060.       # of the mass; Pa (100 mmHg), assumed the same for all mammals


# ------------------------------------------------------------------------------------------------ laying it out
@dataclass
class Shapes:
    """Shapes at rest. A capsule from a to b; an ellipsoid where `round_`: middle a, half-axes as rows of `axes`. The first that holds a point owns it."""
    name: list
    kind: np.ndarray            # row of KINDS
    bone: np.ndarray            # which bone carries it
    a: np.ndarray
    b: np.ndarray
    radius: np.ndarray
    axes: np.ndarray            # (n, 3, 3): inverse, so that |axes (x-a)| <= 1 is inside
    round_: np.ndarray


@dataclass
class Inside:
    skeleton: object
    kg: float
    shapes: Shapes
    brain_m3: float
    place: np.ndarray           # points all through the flesh, at rest
    owner: np.ndarray           # the bone that carries each
    depth: np.ndarray
    cell: float
    spacing: float              # further than this from any of those points is outside
    fat_to: np.ndarray          # how deep the fat goes at each


NAMES = {"pelvis": ("Hips", "Pelvis"), "chest": ("UpperChest", "Ribs"), "neck": ("Neck",), "head": ("Head",),
         "arm": ("UpperArm", "Upper arm"), "fore": ("LowerArm", "Forearm"), "thigh": ("UpperLeg", "Thigh"), "shin": ("LowerLeg", "Shin"), "foot": ("Foot",), "hand": ("Hand",)}


def _bone(s, part, side=""):
    for n in NAMES[part]:
        if n+side in s.index:
            return s.index[n+side]
    return None


def lay_out(body, volume=None, made=None):
    """An anatomy for a measured body: every size from its own trunk's, neck's and head's girth, and its mass."""
    from . import anybody
    s, rig = body.skeleton, body.rig
    volume = anybody.fill(rig) if volume is None else volume
    made = made or anybody.Composition()
    at, owner, depth, kg = volume.place, volume.owner.argmax(1), volume.depth, float(s.masses.sum())
    name, kind, bone, a, b, radius, axes, round_ = [], [], [], [], [], [], [], []

    def add(n, k, i, p, q=None, r=0., half=None, frame=None):
        name.append(n); kind.append(KINDS.index(k)); bone.append(i); a.append(np.asarray(p, float)); b.append(np.asarray(p if q is None else q, float))
        radius.append(r); round_.append(half is not None)
        axes.append(np.zeros((3, 3)) if half is None else (np.asarray(frame)/np.asarray(half)[:, None]))

    pelvis, chest, neck, head = (_bone(s, k) for k in ("pelvis", "chest", "neck", "head"))
    top = .5*(s.heads[_bone(s, "arm", ".L")]+s.heads[_bone(s, "arm", ".R")]) if _bone(s, "arm", ".L") is not None else s.heads[neck]
    hip = .5*(s.heads[_bone(s, "thigh", ".L")]+s.heads[_bone(s, "thigh", ".R")])
    ahead = (top-hip)/np.linalg.norm(top-hip)           # from the hips to the shoulders
    side = np.array([1., 0., 0.])
    back = np.cross(ahead, side)                        # the way the spine lies: behind a person, over a beast
    frame, long = np.array([ahead, back, side]), float((top-hip) @ ahead)
    trunk, i = set(), chest                             # the bones from the chest down to the pelvis
    while i not in (-1, None):
        trunk.add(i); i = s.parent[i]
    trunk.add(pelvis)
    inner = np.isin(owner, list(trunk))
    local = (at[inner]-hip) @ frame.T

    def girth(t):
        """(middle towards the back, half its depth, half its breadth) of the trunk a share t of the way up it."""
        near = np.abs(local[:, 0]-t*long) < .09*long
        if near.sum() < 12:
            near = np.argsort(np.abs(local[:, 0]-t*long))[:40]
        low, high = np.percentile(local[near, 1], (3, 97))
        return .5*(low+high), .5*(high-low), float(np.percentile(np.abs(local[near, 2]), 94))

    def spot(t, up, out=0.):
        """A place in the trunk: t of the way from hips to shoulders, `up` from belly (-1) to back (1), `out` of half its breadth."""
        m, h, w = girth(t)
        return hip+t*long*ahead+(m+up*h)*back+out*w*side

    def carrier(t):
        """The trunk bone at a share of the way."""
        row = [i for i in trunk if s.masses[i] > 0]
        return min(row, key=lambda i: abs((s.middles[i]-hip) @ ahead-t*long))

    def organ(n, k, t, up, out, mass, shape):
        """An ellipsoid of that mass, `shape` its proportions along the trunk, to the back and aside."""
        size = (3*mass/DENSITY.get(k, 1050.)/(4*math.pi*np.prod(shape)))**(1/3)
        add(n, k, carrier(t), spot(t, up, out), half=size*np.array(shape), frame=frame)

    # ---- bones, which come first where they are. The spine: a third as thick as it is deep under the back.
    column, r_spine = .62, .075*girth(.6)[1]*2
    steps = np.linspace(-.05, 1.08, 9)
    for t, u in zip(steps, steps[1:]):
        for n, k, r, up in (("cord", "cord", .30*r_spine, column+.10), ("spine", "bone", r_spine, column)):
            add(n, k, carrier(.5*(t+u)), spot(t, up), spot(u, up), r)
    # twelve ribs to a side, from the spine round to the breastbone, where a third of them is space
    for j in range(12):
        t = .42+.60*j/11
        m, h, w = girth(t)
        ring = [hip+(t*long-.05*long*math.sin(math.pi*f))*ahead+(m+.86*h*math.cos(math.pi*f*.94))*back+.86*w*math.sin(math.pi*f*.94)*side for f in np.linspace(.06, 1., 7)]
        for p, q in zip(ring, ring[1:]):
            for way in (1., -1.):
                add("rib", "bone", carrier(t), p*[way, 1, 1], q*[way, 1, 1], .0165*long)
    # the limbs' bones and the vessels beside them
    limbs = []
    for s_, way in ((".L", 1.), (".R", -1.)):
        for chain, limb in ((("arm", "fore", "hand"), "arm"), (("thigh", "shin", "foot"), "leg")):
            row = [_bone(s, c, s_) for c in chain]
            if None in row:
                continue
            for i, j in zip(row, row[1:]):
                mine = owner == i
                wide = np.median(np.linalg.norm(np.cross(at[mine]-s.heads[i], (s.heads[j]-s.heads[i])/max(np.linalg.norm(s.heads[j]-s.heads[i]), 1e-9)), axis=1)) if mine.sum() > 5 else .02
                r = made.bone_thickness*1.1*wide
                add(f"{limb} bone{s_}", "bone", i, s.heads[i], s.heads[j], r)
                aside = np.array([-way, 0., 0.])*2.0*r  # the artery runs on the inner side of it
                add(f"{limb} artery{s_}", "vessel", i, s.heads[i]+aside, s.heads[j]+aside, .0009*kg**.36*(1. if i == row[0] else .6))
            limbs.append(limb+s_)
    # ---- neck and head
    crown = at[owner == head]
    if neck is not None and head is not None:
        p, q = spot(1.08, column), s.heads[head]
        r = .30*np.median(np.linalg.norm(np.cross(at[owner == neck]-p, (q-p)/max(np.linalg.norm(q-p), 1e-9)), axis=1)) if (owner == neck).sum() > 5 else r_spine
        add("neck cord", "cord", neck, p, q, .30*r); add("neck spine", "bone", neck, p, q, r)
        for way in (1., -1.):
            add("carotid", "vessel", neck, p-1.9*r*back+way*1.6*r*side, q-1.9*r*back+way*1.6*r*side, .0008*kg**.36)
    middle, spread = crown.mean(0), np.ptp(crown, axis=0)
    brain = .5*(s.heads[head]+middle)+np.array([0., .22*spread[1], 0.]) if back[1] > .5 else middle+np.array([0., .16*spread[1], -.06*spread[2]])
    grey = SHARE["brain"]*kg if back[1] < .5 else .011*kg**.70               # a beast's is smaller for its size: assumed
    size = (3*min(grey, .25*(owner == head).sum()*volume.each_m3*1040.)/1040./(4*math.pi*.75))**(1/3)
    half = size*np.array([.85, .85, 1.04])
    half_brain = half
    add("brain", "brain", head, brain, half=half, frame=np.eye(3))
    add("skull", "bone", head, brain, half=half+.05*spread.min(), frame=np.eye(3))
    # ---- what the trunk holds: the heart low in front between the lungs, the liver behind them, kidneys under the spine
    organ("heart", "heart", .74, -.42, .10, SHARE["heart"]*kg, (1.15, 1., .9))
    heart = spot(.74, -.42, .10)
    aorta = .0017*kg**.36
    add("aorta", "vessel", carrier(.8), heart, spot(.86, .30), aorta)
    for t, u in zip(np.linspace(.0, .86, 6), np.linspace(.0, .86, 6)[1:]):
        add("aorta", "vessel", carrier(.5*(t+u)), spot(t, .40), spot(u, .40 if u < .86 else .30), .8*aorta)
        add("great vein", "vessel", carrier(.5*(t+u)), spot(t, .36, .12), spot(u, .36, .12), .9*aorta)
    for way, n in ((1., "left"), (-1., "right")):
        organ(f"{n} lung", "lung", .76, .05, way*.45, .5*SHARE["lung"]*kg*(1.1 if way < 0 else .9), (1.55, 1.15, .62))
        organ(f"{n} kidney", "kidney", .30, .38, way*.34, .5*SHARE["kidney"]*kg, (1.5, .8, .8))
    organ("liver", "liver", .50, -.10, -.18, SHARE["liver"]*kg, (.62, 1.05, 1.35))
    m, h, w = girth(.22)
    add("gut", "gut", carrier(.22), spot(.22, -.12), half=(.30*long, .62*h, .74*w), frame=frame)
    soft = np.argsort(depth)
    fat_to = np.full(len(at), np.sort(depth)[int(made.fat*len(at))])
    return Inside(s, kg, Shapes(name, np.array(kind), np.array(bone), np.array(a), np.array(b), np.array(radius), np.array(axes), np.array(round_)),
                  4*math.pi/3*float(np.prod(half_brain)), at, owner, depth, volume.cell, 1.0*volume.each_m3**(1/3), fat_to)


# ------------------------------------------------------------------------------------------------ the bullet's way
#: how finely a way is looked at (m), and how much a yawed bullet turns when a bone pushes it aside is the impact law's
STEP = .0025


@dataclass
class Wound:
    """What one bullet did, in the order it did it."""
    passed: list                # (name, kind, metres of it, joules left there, hole m2)
    speeds: np.ndarray
    went: np.ndarray            # places, one a step
    stopped: bool
    depth: float
    joules: float
    broken: list
    cut: list


def kinds_along(inside, turns, places, line):
    """(shape row or -1, kind, owner) at every one of a line's places, for a posed body: each place is carried back to rest by the bone of
    the nearest flesh, and looked up there."""
    s = inside.skeleton
    posed = np.einsum("nij,nj->ni", turns[inside.owner], inside.place-s.heads[inside.owner])+places[inside.owner]
    apart = np.linalg.norm(line[:, None]-posed[None], axis=2)
    near = apart.argmin(1)
    # every point knows how far it is under the skin, so a ball of that size about it is body
    outside = (apart-inside.depth).min(1) > .35*inside.spacing
    own = inside.owner[near]
    rest = np.einsum("nji,nj->ni", turns[own], line-places[own])+s.heads[own]
    sh = inside.shapes
    d = sh.b-sh.a
    along = np.clip(np.einsum("nkj,kj->nk", rest[:, None]-sh.a[None], d)/np.maximum((d*d).sum(1), 1e-12), 0., 1.)
    off = np.linalg.norm(rest[:, None]-sh.a[None]-along[..., None]*d[None], axis=2)/np.maximum(sh.radius, 1e-9)
    ball = np.linalg.norm(np.einsum("kij,nkj->nki", sh.axes, rest[:, None]-sh.a[None]), axis=2)
    held = np.where(sh.round_, ball, off) <= 1.
    which = np.where(held.any(1), held.argmax(1), -1)
    depth = inside.depth[near]
    flesh = np.where(depth < inside.fat_to[near], KINDS.index("fat"), KINDS.index("muscle"))
    kind = np.where(which >= 0, sh.kind[which], flesh)
    return np.where(outside, -1, which), np.where(outside, 0, kind), own


def path(inside, turns, places, muzzle, direction, calibre, speed=None, reach=4.):
    """One bullet through a posed body. Poncelet's resistance, integrated exactly over every step: a v2 + b on the face it shows."""
    way = np.asarray(direction, float)/np.linalg.norm(direction)
    middle = np.einsum("nij,nj->ni", turns[inside.owner], inside.place-inside.skeleton.heads[inside.owner])+places[inside.owner]
    ahead = (middle-muzzle) @ way
    near = np.linalg.norm(middle-muzzle-ahead[:, None]*way, axis=1) < 3*inside.cell+.02
    if not (near & (ahead > 0)).any():
        return None
    first, last = max(ahead[near & (ahead > 0)].min()-.05, 0.), ahead[near].max()+.05
    far = np.arange(first, min(last, first+reach), STEP)
    line = muzzle+far[:, None]*way
    which, kind, own = kinds_along(inside, turns, places, line)
    if not kind.any():
        return None
    v = calibre.muzzle_m_s*math.exp(-calibre.drag_k_per_m*first) if speed is None else speed
    m, face, wide = calibre.mass_kg, math.pi*calibre.diameter_m**2/4, 1.
    yaw, soft = calibre.yaw_rad, calibre.hardness_pa < .5e9
    skin = np.flatnonzero((kind[1:] > 0) & (kind[:-1] == 0))+1
    passed, speeds, k = [], np.zeros(len(far)), 0
    for k in range(len(far)):
        speeds[k] = v
        if kind[k] == 0:
            continue
        shown = face*wide**2*min(abs(math.cos(yaw))+max(1., calibre.length_m/calibre.diameter_m)*abs(math.sin(yaw)), 4.)
        a, b, _ = TABLE[kind[k]]
        before, left = v*v, v*v
        if k in skin:                                   # the skin it goes in by, and its like where it comes out
            left -= 2*TABLE[KINDS.index("skin")][1]*.0015*shown/m
        if left > 0:
            left = (left+b/a)*math.exp(-2*a*shown*STEP/m)-b/a
        left = max(left, 0.)
        spent = .5*m*(before-left)
        n = inside.shapes.name[which[k]] if which[k] >= 0 else KINDS[kind[k]]+" of "+_plain(inside.skeleton.bones[own[k]].name)
        if passed and passed[-1][0] == n:
            passed[-1][2] += STEP; passed[-1][3] += spent; passed[-1][4] = max(passed[-1][4], shown)
        else:
            passed.append([n, KINDS[kind[k]], STEP, spent, shown])
            if kind[k] == KINDS.index("bone"):          # a bone throws it about: an eighth of a turn for a light one
                yaw = min(yaw+.35*min(calibre.length_m/calibre.diameter_m-1., 1.5), math.pi/2)
        if soft and wide < 1.6 and v > 250.:            # bare lead and hollow points open up in the first flesh they meet
            wide = min(wide+.08, 1.6)
        v = math.sqrt(left)
        if v < 1.:
            break
    joules = sum(p[3] for p in passed)
    gone = [p for p in passed if p[1] != "air"]
    broken = sorted({p[0] for p in gone if p[1] == "bone" and p[3] > 3. and p[0] not in ("rib",)})
    return Wound([tuple(p) for p in gone], speeds[:k+1], line[:k+1], v < 1., float(sum(p[2] for p in gone)), joules, broken,
                 sorted({p[0] for p in gone if p[1] == "vessel"}))


def _plain(name):
    return name.replace(".L", "").replace(".R", "").lower()


# ------------------------------------------------------------------------------------------------ what becomes of it
#: how long the mind lasts without blood (s); the pressure under which the brain goes short (Pa); assumed: how long a small hole bleeds (s)
LASTS, SHORT, CLOTS = 6.7, .55*PRESSURE, 240.


class Life:
    """A mammal's blood, breath and nerves. Everything in it is a quantity somebody could measure."""

    def __init__(self, inside):
        kg = inside.kg
        self.kg, self.volume = kg, BLOOD*kg/BLOOD_KG_M3              # m3
        self.pumps = 187.*kg**.81*1e-6/60.                           # m3/s at rest
        self.resists = PRESSURE/self.pumps
        self.blood, self.pressure, self.mind, self.air = 1., PRESSURE, 1., 1.
        self.heart, self.lungs, self.breathes, self.brain = 1., {"left lung": 1., "right lung": 1.}, 1., 1.
        self.legs = {"arm.L": 1., "arm.R": 1., "leg.L": 1., "leg.R": 1.}
        self.holes, self.seconds, self.out = [], 0., 0.
        self.organ = {"heart": SHARE["heart"]*kg/DENSITY["heart"], "brain": inside.brain_m3}
        self.why = ""

    def hurt(self, wound):
        """Put a bullet's holes in it."""
        if wound is None:
            return
        for n, kind, far, joules, hole in wound.passed:
            bleeds = TISSUE[kind][2]
            self.holes.append([hole*(.55 if kind == "vessel" else 1.)*bleeds, kind not in ("vessel", "heart"), self.seconds])
            torn = hole*far+joules/2.0e6                             # crushed, and torn by the stretch about it: assumed, 2 J to the cm3
            if kind == "heart":
                self.heart = max(0., self.heart-6.*torn/self.organ["heart"])
            elif kind == "lung":
                self.lungs[n] = max(0., self.lungs[n]-.55)           # a lung with a hole in it falls in
            elif kind == "brain":
                self.brain = max(0., self.brain-8.*torn/self.organ["brain"]-.55)
            elif n == "neck cord":
                self.legs, self.breathes = dict.fromkeys(self.legs, 0.), 0.
            elif n == "cord":
                self.legs.update({"leg.L": 0., "leg.R": 0.})
            elif kind == "bone" and " bone" in n and joules > 3.:
                limb = n.replace(" bone", "")
                self.legs[limb] = min(self.legs[limb], .1)
            elif kind == "bone" and "spine" in n and joules > 60.:   # its splinters reach the cord
                self.legs.update({"leg.L": 0., "leg.R": 0.} if n == "spine" else dict.fromkeys(self.legs, 0.))

    @property
    def awake(self):
        return self.mind > 0. and self.brain > .5

    @property
    def alive(self):
        return self.out < 240. and self.brain > 0.

    def step(self, dt):
        lost = max(1.-self.blood, 0.)
        # half of it gone and nothing comes back to the heart; the vessels draw tight as the first third goes
        fills = min(max((self.blood-.45)/.40, 0.), 1.)
        tight = 1.+.6*min(lost/.30, 1.)
        beats = self.heart*(1. if self.brain > 0. and self.out < 90. else 0.)
        self.pressure += (PRESSURE*min(beats*fills*tight, 1.15)-self.pressure)*min(dt/1.2, 1.)
        drives = math.sqrt(max(2*self.pressure/BLOOD_KG_M3, 0.))
        runs = 0.
        for area, small, since in self.holes:
            runs += .6*area*drives*(math.exp(-(self.seconds-since)/CLOTS) if small else 1.)
        runs = min(runs, 1.5*self.pumps*max(beats*fills, .15))       # no more leaves than is pumped and drains
        self.blood = max(self.blood-runs*dt/self.volume, 0.)
        works = .5*(self.lungs["left lung"]+self.lungs["right lung"])*self.breathes*(1. if self.out < 30. else 0.)
        self.air += ((1. if works > .4 else works/.4)-self.air)*min(dt/60., 1.)
        supply = min(self.pressure/SHORT, 1.)*self.air*(.25+.75*min(self.blood/.6, 1.))
        self.mind = min(max(self.mind+(supply-.55)/.55*dt/LASTS, 0.), 1.)
        self.out = self.out+dt if not self.awake else 0.
        self.seconds += dt
        return self

    def strength(self, limb):
        """What is left of a limb's push."""
        return self.legs[limb]*(min(self.pressure/PRESSURE, 1.)*.7+.3)*(1. if self.awake else 0.)

    def say(self):
        return "%5.1f s  blood %3.0f%%  pressure %3.0f mmHg  mind %3.0f%%  %s" % (self.seconds, 100*self.blood, self.pressure/133.3, 100*self.mind,
               "awake" if self.awake else "out cold" if self.alive else "dead")
