"""What is inside a creature: an anatomy laid out from its own skeleton, skin and mass, for `wounds` to put a bullet through.

Spine, ribs, skull and limb bones, heart, lungs, liver, kidneys, gut, brain, cord and the great vessels, each where its own trunk, neck and
head put it. What a bullet does there, what becomes of the animal, and where the numbers are from: see `wounds`.

    inside = lay_out(body)                              # once for a body: shapes at rest, each on a bone
    wound = path(inside, turns, places, muzzle, direction, get_calibre("9mm"))
    life = wounds.hurt(inside.fresh(), wound.passed, inside.shapes)
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

import wounds
from wounds import DENSITY, KINDS, PARTS, SHARE


@dataclass
class Inside:
    skeleton: object
    kg: float
    names: list                 # of every shape. The first shape that holds a point owns it
    shapes: np.ndarray          # wounds.SHAPE numbers a shape; its body is the bone that carries it
    flesh: np.ndarray           # wounds.FLESH numbers a point
    spacing: float
    brain_m3: float

    @property
    def joints(self):
        return self.skeleton.heads

    def fresh(self, size=1.):
        """It unhurt, and `size` times as large as it was made."""
        return wounds.fresh(self.kg*size**3, self.brain_m3*size**3)

    def onto(self, bodies):
        """(flesh, shapes) for a body posed in fewer pieces than it has bones: which piece carries each bone."""
        flesh, shapes = self.flesh.copy(), self.shapes.copy()
        flesh[:, 4], shapes[:, 2] = np.asarray(bodies)[flesh[:, 4].astype(int)], np.asarray(bodies)[shapes[:, 2].astype(int)]
        return flesh, shapes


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
    fat = np.sort(depth)[int(made.fat*len(at))]
    part = [PARTS.index(n) if n in PARTS else 0 for n in name]
    shapes = np.column_stack([kind, part, bone, np.array(round_, float), radius, a, b, np.array(axes).reshape(-1, 9)]).astype(float)
    flesh = np.column_stack([at, depth, owner, np.full(len(at), fat)]).astype(float)
    return Inside(s, kg, name, shapes, flesh, volume.each_m3**(1/3), 4*math.pi/3*float(np.prod(half_brain)))


@dataclass
class Wound:
    passed: np.ndarray          # wounds.strike
    line: np.ndarray
    speeds: np.ndarray
    names: list                 # what it went through, in order

    @property
    def joules(self):
        return float(self.passed[:, 4].sum())

    @property
    def metres(self):
        return float(self.passed[:, 3].sum())


def poses(turns, places):
    """A skeleton's pose as matrices a body: the axes' images as rows, then the joint's place."""
    out = np.zeros((len(turns), 4, 4))
    out[:, :3, :3], out[:, 3, :3], out[:, 3, 3] = np.transpose(turns, (0, 2, 1)), places, 1.
    return out


def path(inside, turns, places, muzzle, direction, calibre, reach=30.):
    """One bullet of a calibre through a posed body, or None where it passes by."""
    way, muzzle = np.asarray(direction, float)/np.linalg.norm(direction), np.asarray(muzzle, float)
    far = max(float(((places-muzzle) @ way).min()), 0.)
    bullet = calibre.muzzle_m_s*math.exp(-calibre.drag_k_per_m*far), calibre.mass_kg, calibre.diameter_m, calibre.length_m, calibre.hardness_pa, calibre.yaw_rad
    passed, line, speeds = wounds.strike(muzzle, way, bullet, inside.flesh, inside.shapes, inside.joints, poses(turns, places), inside.spacing, reach)
    if not len(passed):
        return None
    names = [inside.names[int(w)] if w >= 0 else f"{KINDS[int(k)]} of {_plain(inside.skeleton.bones[int(b)].name)}" for w, k, b, *_ in passed]
    return Wound(passed, line, speeds, list(dict.fromkeys(names)))


def _plain(name):
    return name.replace(".L", "").replace(".R", "").lower()
