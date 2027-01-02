"""A copy of creature/motions.py from claude/portal-bodies, until that lands, with two things added: LEAD, and `ground` (what goes under the ground is pushed out).

Motions written once, on the least skeleton a motion needs, and baked onto any body that can do them.

The least skeleton is seven regions: pelvis, chest, head, two hands, two feet, and which way each elbow and knee points. Nothing else is
authored. A motion is a function of its phase (0 to 1, round and round) and of the body's own measures (`Measures`), and says where the
regions are, in metres about the spot the body is at: +z is ahead, +y up, and the left is +x.

    baked = bake(skeleton, LADDER)          # the angle of every pin at KEYS moments, found inside the joints' stops
    pose(baked, phase)                      # (angles, root, turn) at any moment: a straight mix of two keys

Something that is held stays where it is in the world: a rung, a place on a rope, the ground under a foot. `Motion.holds` says which
hands and feet hold at a phase, and `Motion.goes` how far the body gets in a cycle, so the two agree whoever the body is. What a body
cannot reach is told (`Baked.missed`), and `able` says whether it may do the motion at all. An animal has hands where its fore feet are.

A hold on a tool or a pistol is a motion of the arms alone (`OVER`). It is laid over whatever the rest of the body does: its pins are its own.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from creature.skeleton import axis_rotation, rotation_vector

KEYS = 24
#: how near a hand or foot must come to where it should be, of the leg's length; and how many other beginnings are tried for a pose
ABLE, BEGINNINGS = .03, 14
#: what the regions are called in the rigs we have: the House's people (creature.skeleton.humanoid) and the maker's (stock/animals)
REGIONS = {
    "pelvis": ("Hips", "Pelvis"), "chest": ("UpperChest", "Ribs"), "head": ("Head",),
    "hand": ("Hand",), "fore": ("LowerArm", "Forearm"), "arm": ("UpperArm", "Upper arm"),
    "foot": ("Foot",), "shin": ("LowerLeg", "Shin"), "thigh": ("UpperLeg", "Thigh"),
}
#: how far ahead of its hips a two-legged body's weight is, so that its feet come down under it (set by library.py)
LEAD = [0.]
SIDES = ("L", 1.), ("R", -1.)
#: metres between the rungs of a ladder (ISO 14122-4 allows 0.225 to 0.300), and how far a wall is behind it
RUNG, STAND_OFF = .28, .20


@dataclass(frozen=True)
class Measures:
    """What of a body a motion may know."""
    leg: float              # hip to sole, straight
    arm: float              # shoulder to palm, straight
    hips: float             # half the hips' width
    shoulders: float        # half the shoulders' width
    trunk: float            # pelvis to the shoulders, along the body
    neck: float             # the shoulders to the head
    four: bool              # it stands on its hands too
    hip_up: float           # the pelvis above the hips' joints
    eyes: float             # the eyes above the shoulders
    stands: float           # the pelvis above the ground, as the file has it standing
    foot_at: tuple          # a foot beside and before the pelvis, standing so
    hand_at: tuple
    crouched: bool = False  # it stands on two legs, but bent, as a bird does


@dataclass
class Regions:
    """Where the seven regions are."""
    pelvis: tuple = (0., 0., 0.)
    turn: tuple = (0., 0., 0.)                          # of the pelvis, degrees about x (nod forward), y (to the left), z
    chest: tuple = (0., 0., 0.)                         # the same, of the chest beside the pelvis
    head: tuple = (0., 0., 0.)                          # where the face looks in the world, the same
    hands: dict = field(default_factory=dict)           # side -> place of the palm
    feet: dict = field(default_factory=dict)            # side -> place of the sole's middle
    elbows: dict = field(default_factory=dict)          # side -> a direction
    knees: dict = field(default_factory=dict)
    sole: dict = field(default_factory=dict)            # side -> nod of the sole, degrees; absent: nobody minds
    grip: dict = field(default_factory=dict)            # side -> 0 open .. 1 fist


@dataclass(frozen=True)
class Motion:
    identity: str
    at: object                                          # (phase, Measures) -> Regions
    goes: object                                        # Measures -> (x, y, z) a cycle
    seconds: object                                     # Measures -> a cycle at its usual pace
    holds: object = lambda phase, m: {}                 # -> {"hand.L", ...}
    medium: str = "ground"                              # ground, ladder, rope, water, or hands for what is laid over
    over: bool = False


def _stays(phase, begins, lasts):
    """(holding, how far through its hold or its reach) of a limb whose hold begins at `begins` and lasts that share of a cycle."""
    p = (phase-begins) % 1.
    return (True, p/lasts) if p < lasts else (False, (p-lasts)/(1-lasts))


def _ease(t):
    return t*t*(3-2*t)


def _carried(phase, begins, lasts, stride, lift):
    """A limb that holds while the body goes `stride` a cycle, and then reaches on: (along, lifted) about its middle place."""
    holding, t = _stays(phase, begins, lasts)
    if holding:
        return stride*lasts*(.5-t), 0.
    return stride*lasts*(_ease(t)-.5), lift*math.sin(math.pi*t)


# ------------------------------------------------------------------------------------------------ on the ground
#: when each limb comes down, and for what share of a cycle it bears: two legs, and four as an animal walks (hind left, fore left, hind right, fore right)
TWO, FOUR = {"foot.L": 0., "foot.R": .5}, {"foot.L": 0., "hand.L": .25, "foot.R": .5, "hand.R": .75}
BEARS = {False: .62, True: .70}


def _walk(phase, m, pace=1.):
    if m.crouched:
        return _strut(phase, m, pace)
    beat, lasts, stride = (FOUR if m.four else TWO), BEARS[m.four], _stride(m)*pace
    at = {k: _carried(phase, b, lasts, stride, (.16 if m.four else .10)*(m.stands if m.four else m.leg)) for k, b in beat.items()}
    bob = .018*m.leg*math.cos(4*math.pi*(phase-.06))
    up = (.96*m.stands if m.four else .895*m.leg+m.hip_up)-bob*(.3 if m.four else 1.)
    out, along = (m.foot_at if m.four else (.55*m.hips, LEAD[0]))
    feet = {s: (side*out, at["foot."+s][1], along+at["foot."+s][0]) for s, side in SIDES}
    sway = math.sin(2*math.pi*(phase+.05))
    knees = {s: (.05*side, 0., 1.) for s, side in SIDES}
    if m.four:
        hands = {s: (side*m.hand_at[0], at["hand."+s][1], m.hand_at[1]+at["hand."+s][0]) for s, side in SIDES}
        return Regions((0., up, 0.), (0., 2.*sway, 1.5*sway), (0., -4.*sway, 0.), (4., 0., 0.), hands, feet, {s: (0., 0., -1.) for s, _ in SIDES}, knees)
    hands = {}
    for s, side in SIDES:                               # an arm swings against its own leg
        swing = -math.cos(2*math.pi*(phase-beat["foot."+s]))*(1 if pace >= 0 else -1)
        hands[s] = (side*(m.shoulders+.06*m.arm), up+m.trunk-m.arm*(.90-.10*abs(swing)), m.arm*(.10+.30*swing))
    sole = {s: (0. if at["foot."+s][1] == 0. else 14.*math.cos(math.pi*_stays(phase, beat["foot."+s], lasts)[1])) for s, _ in SIDES}
    return Regions((.02*m.leg*sway, up, 0.), (3., -5.*sway, 1.5*sway), (0., 9.*sway, 0.), (2., 0., 0.), hands, feet,
                   {s: (.3*side, -.2, -1.) for s, side in SIDES}, knees, sole, {s: .3 for s, _ in SIDES})


def _strut(phase, m, pace):
    """A bird's walk: from the height and over the feet it stands with, the knees never straight. Its wings are asked nothing."""
    at = {s: _carried(phase, TWO["foot."+s], BEARS[False], _stride(m)*pace, .16*m.stands) for s, _ in SIDES}
    sway = math.sin(2*math.pi*(phase+.05))
    return Regions((.02*m.leg*sway, .96*m.stands-.005*m.leg*math.cos(4*math.pi*(phase-.06)), 0.), (0., -3.*sway, 1.5*sway), (0., 3.*sway, 0.), (0., 0., 0.),
                   feet={s: (side*m.foot_at[0], at[s][1], m.foot_at[1]+at[s][0]) for s, side in SIDES}, knees={s: (.05*side, 0., 1.) for s, side in SIDES})


def _stride(m):
    """m a cycle. A person's step is about six tenths of the leg at the pace they choose. An animal's limbs reach as far as they can from the height it stands at."""
    if m.crouched:
        return min(1.15*m.leg, 1.6*math.sqrt(max((.94*m.leg)**2-(.96*m.stands-m.hip_up)**2, (.12*m.leg)**2))/BEARS[False])
    if not m.four:
        return 1.20*m.leg
    spare = min(math.sqrt(max((.94*limb)**2-(.96*m.stands)**2-max(out-wide, 0.)**2, (.12*limb)**2))
                for limb, out, wide in ((m.leg, m.foot_at[0], m.hips), (m.arm, m.hand_at[0], m.shoulders)))
    return min(1.15*m.leg, 1.6*spare/BEARS[True])


WALK = Motion("walk", _walk, lambda m: (0., 0., _stride(m)), lambda m: 2*math.pi*math.sqrt(m.leg/9.81)*.60,
              lambda phase, m: {k for k, b in (FOUR if m.four else TWO).items() if _stays(phase, b, BEARS[m.four])[0]})


# ------------------------------------------------------------------------------------------------ on a ladder
#: one limb at a time, a hand and then the other side's foot, so that three always hold
CLIMB = {"hand.L": 0., "foot.R": .25, "hand.R": .5, "foot.L": .75}
HELD = .80


def _rungs(m):
    """How many rungs a limb goes up at once: two where the body is long enough."""
    return 2 if .36*m.leg > RUNG else 1


def _on_rung(begins, want, up):
    """The middle of a limb's hold beside the body, the nearest to `want` at which what it holds is a rung: the rungs are at whole RUNGs
    above the spot the body is at when the cycle begins."""
    went = up*(begins+HELD/2)
    return round((want+went)/RUNG)*RUNG-went


def _ladder(phase, m):
    up, away = _rungs(m)*RUNG, .50*m.arm                # the body hangs this far off the rungs
    at = {k: _carried(phase, b, HELD, up, 1.) for k, b in CLIMB.items()}
    swings = .5*HELD*up
    low = math.sqrt((.96*m.leg)**2-away**2)-swings-.25*RUNG
    tall, rock = low+m.hip_up, math.sin(2*math.pi*phase)
    hands = {s: (.13*side if m.shoulders > .1 else .8*m.shoulders*side, _on_rung(CLIMB["hand."+s], tall+m.trunk+.12*m.arm, up)+at["hand."+s][0],
                 away-.08*m.arm*at["hand."+s][1]) for s, side in SIDES}
    feet = {s: (.80*m.hips*side, _on_rung(CLIMB["foot."+s], 0., up)+at["foot."+s][0], away-.16*m.leg*at["foot."+s][1]) for s, side in SIDES}
    return Regions((-.02*m.leg*rock, tall, 0.), (6., 0., 2.*rock), (2., 0., -3.*rock), (-18., 0., 0.), hands, feet,
                   {s: (.7*side, -1., -.2) for s, side in SIDES}, {s: (.55*side, .1, 1.) for s, side in SIDES}, {s: 0. for s, _ in SIDES}, {s: .8 for s, _ in SIDES})


LADDER = Motion("ladder", _ladder, lambda m: (0., _rungs(m)*RUNG, 0.), lambda m: 1.6*_rungs(m),
                lambda phase, m: {k for k, b in CLIMB.items() if _stays(phase, b, HELD)[0]}, "ladder")


# ------------------------------------------------------------------------------------------------ on a rope
#: the knees come up while the hands carry it, the feet pinch the rope, and the legs push while the hands go up one after the other
DRAWN, PINCHED = .40, .46


def _rise(phase):
    """How much of a stroke the body has come up: only while the legs push."""
    return _ease(min(max((phase-PINCHED)/(1-PINCHED), 0.), 1.))


def _rope_stroke(m):
    return .46*m.leg


def _rope(phase, m):
    stroke, risen = _rope_stroke(m), _rise(phase)*_rope_stroke(m)
    straight = .93*m.leg
    hangs = straight+risen-stroke*phase                 # it goes up by pushes, and `goes` is its even pace
    # from the pelvis: what is held goes down as the body comes up
    foot = -straight+stroke*_ease(min(phase/DRAWN, 1.))-risen
    hands = {}
    for s, side, begins in (("L", 1., .50), ("R", -1., .74)):
        reach = _ease(min(max((phase-begins)/.22, 0.), 1.))
        hands[s] = (.012*side, m.trunk-.15*m.arm+(.10*m.arm if s == "R" else 0.)+stroke*reach-risen, .30*m.arm-.07*m.arm*math.sin(math.pi*reach))
    bent = 1-(straight+foot+risen)/stroke if phase < DRAWN else 0.
    feet = {s: (.030*side, foot, .26*m.arm-.05*m.leg*math.sin(math.pi*min(phase/DRAWN, 1.))) for s, side in SIDES}
    return Regions((0., hangs, 0.), (4.+8.*(1-risen/stroke)*(bent < .5), 0., 0.), (4., 0., 0.), (-25., 0., 0.),
                   {s: (x, y+hangs, z) for s, (x, y, z) in hands.items()}, {s: (x, y+hangs, z) for s, (x, y, z) in feet.items()},
                   {s: (.8*side, -1., -.1) for s, side in SIDES}, {s: (.75*side, .2, 1.) for s, side in SIDES}, {s: 25. for s, _ in SIDES}, {s: 1. for s, _ in SIDES})


def _rope_holds(phase, m):
    held = {"hand."+s for s, begins in (("L", .50), ("R", .74)) if not 0 < phase-begins < .22}
    return held | ({"foot.L", "foot.R"} if phase >= PINCHED else set())


ROPE = Motion("rope", _rope, lambda m: (0., _rope_stroke(m), 0.), lambda m: 2.2, _rope_holds, "rope")


# ------------------------------------------------------------------------------------------------ in the water
def _crawl(phase, m):
    """Front crawl: an arm pulls under while the other goes over, six kicks to the two of them, and the body rolls with it. The hips are at 0."""
    if m.four:
        return _paddle(phase, m)
    roll = -math.sin(2*math.pi*phase)                   # the side whose arm goes over is the one that is up
    hands = {}
    for s, side, off in (("L", 1., 0.), ("R", -1., .5)):
        p = (phase+off) % 1.
        if p < .62:                                     # under: from ahead, down and back to the hip
            a = math.pi*p/.62
            ahead, down = math.cos(a), -math.sin(a)*.72
        else:                                           # over, the elbow high
            a = math.pi*(p-.62)/.38
            ahead, down = -math.cos(a), math.sin(a)*.34
        hands[s] = (side*(m.shoulders*.9+1.1*max(down, 0.)*m.arm), (.03+.55*max(down, 0.)+min(down, 0.))*m.arm, m.trunk+(.90 if ahead > 0 else .62)*ahead*m.arm)
    feet = {}
    for s, side, off in (("L", 1., 0.), ("R", -1., .5)):
        kick = math.sin(2*math.pi*(3*phase+off))
        feet[s] = (.45*m.hips*side, .13*m.leg*kick-.06*m.leg, -.955*m.leg-m.hip_up)
    return Regions((0., 0., 0.), (86., 0., 0.), (0., 32.*roll, 0.), (66., 0., 0.), hands, feet,
                   {s: (.8*side, 1., 0.) for s, side in SIDES}, {s: (0., -1., -.1) for s, _ in SIDES}, {}, {s: .1 for s, _ in SIDES})


def _paddle(phase, m):
    """As an animal swims: it trots in the water, each foot down and back spread, up and forward close."""
    at = {}
    for k, off in (("foot.L", 0.), ("hand.R", .05), ("foot.R", .5), ("hand.L", .55)):
        a = 2*math.pi*((phase+off) % 1.)
        at[k] = (.22*math.cos(a), -.14*math.sin(a))
    hands = {s: (.85*m.hand_at[0]*side, -.86*m.stands+at["hand."+s][1]*m.stands, m.hand_at[1]+at["hand."+s][0]*m.stands) for s, side in SIDES}
    feet = {s: (.85*m.foot_at[0]*side, -.86*m.stands+at["foot."+s][1]*m.stands, m.foot_at[1]+at["foot."+s][0]*m.stands) for s, side in SIDES}
    return Regions((0., 0., 0.), (-8., 0., 0.), (0., 0., 0.), (-14., 0., 0.), hands, feet, {s: (0., 0., -1.) for s, _ in SIDES}, {s: (0., 0., 1.) for s, _ in SIDES})


def _tread(phase, m):
    """Upright at one place: the hands go out and in, palms down, and the legs go round one against the other."""
    if m.four:
        return _paddle(phase, m)
    scull = math.sin(4*math.pi*phase)
    hands = {s: (side*(m.shoulders+(.34+.26*scull)*m.arm), m.trunk-.42*m.arm, (.50-.14*abs(scull))*m.arm) for s, side in SIDES}
    feet = {}
    for s, side, off in (("L", 1., 0.), ("R", -1., .5)):
        a = 2*math.pi*(phase+off)*side
        feet[s] = (side*(m.hips+.16*m.leg*(1+math.sin(a))), -.70*m.leg+.05*m.leg*math.cos(2*a), .12*m.leg+.16*m.leg*math.cos(a))
    return Regions((0., .015*m.leg*scull, 0.), (10., 0., 0.), (-4., 0., 0.), (-8., 0., 0.), hands, feet,
                   {s: (side, -.5, -.3) for s, side in SIDES}, {s: (.8*side, .2, 1.) for s, side in SIDES}, {}, {s: 0. for s, _ in SIDES})


SWIM = Motion("swim", _crawl, lambda m: (0., 0., (1.15 if not m.four else .55)*(m.leg+m.arm)), lambda m: 1.9 if not m.four else .8, medium="water")
TREAD = Motion("tread", _tread, lambda m: (0., 0., 0.), lambda m: 1.4, medium="water")


# ------------------------------------------------------------------------------------------------ what the hands hold
def _hold(hands, elbows, grip, chest=(0., 0., 0.), head=(0., 0., 0.)):
    """The arms alone, in the chest's own frame about the middle between the shoulders, in arm lengths."""
    def at(phase, m):
        up = m.leg*.95+m.hip_up
        return Regions((0., up, 0.), chest=chest, head=head, hands={s: (x*m.arm, up+m.trunk+y*m.arm, z*m.arm) for s, (x, y, z) in hands.items()},
                       feet={s: (.55*m.hips*side, 0., 0.) for s, side in SIDES}, elbows=elbows, knees={s: (0., 0., 1.) for s, _ in SIDES},
                       sole={s: 0. for s, _ in SIDES}, grip=grip)
    return at


def _over(identity, *how, **more):
    return Motion(identity, _hold(*how, **more), lambda m: (0., 0., 0.), lambda m: 1., lambda phase, m: {"foot.L", "foot.R"}, "hands", True)


_ELBOWS = {"L": (.55, -1., -.1), "R": (-.55, -1., -.1)}
#: a tool in the right hand at the side, the forearm level; a lantern held out and up; a thing carried in both hands before the belly
TOOL = _over("tool", {"R": (-.34, -.52, .42)}, {"R": (-.25, -1., -.6)}, {"R": .85})
LANTERN = _over("lantern", {"L": (.30, .02, .74)}, {"L": (.7, -1., .1)}, {"L": .9})
CARRY = _over("carry", {"L": (.20, -.55, .52), "R": (-.20, -.55, .52)}, {"L": (.6, -1., -.5), "R": (-.6, -1., -.5)}, {"L": .6, "R": .6})
#: a pistol held ready: both hands, close to the chest, the muzzle down and ahead; and aimed: the arms out evenly, the sights at the eye's height
READY = _over("pistol ready", {"R": (-.035, -.36, .50), "L": (.045, -.38, .49)}, {"L": (.8, -1., -.2), "R": (-.8, -1., -.2)}, {"L": .8, "R": .9}, head=(6., 0., 0.))
AIM = _over("pistol aim", {"R": (-.022, 0., .74), "L": (.040, -.035, .73)}, _ELBOWS, {"L": .85, "R": .95}, chest=(4., 0., 0.), head=(5., 0., 0.))
#: the grip's middle below the line of the sights (m): what is between the web of a hand and the eye
BORE_UP = .075
#: how far up and down the aim can go (degrees), baked as the two ends and the middle
TILTS = -40., 0., 40.


def aim(tilt):
    """AIM with the pistol raised `tilt` degrees: the hands go round the shoulders."""
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    def at(phase, m):
        r = AIM.at(phase, m)
        mid = np.array([0., r.pelvis[1]+m.trunk, 0.])
        up = m.eyes-BORE_UP
        turned = {k: tuple(mid+np.array([x, c*(y+up-mid[1])+s*z, c*z-s*(y+up-mid[1])])) for k, (x, y, z) in r.hands.items()}
        r.hands, r.head, r.chest = turned, (5.-.8*tilt, 0., 0.), (4.-.25*tilt, 0., 0.)
        return r
    return Motion(f"pistol aim {tilt:+.0f}", at, AIM.goes, AIM.seconds, AIM.holds, AIM.medium, True)


MOTIONS = {m.identity: m for m in (WALK, LADDER, ROPE, SWIM, TREAD, TOOL, LANTERN, CARRY, READY, *(aim(t) for t in TILTS))}


# ------------------------------------------------------------------------------------------------ onto a body
class Rig:
    """Where the regions are in a skeleton."""

    def __init__(self, skeleton):
        self.s = s = skeleton
        self.bone = {"pelvis": self._find("pelvis"), "chest": self._find("chest"), "head": self._find("head")}
        for side, _ in SIDES:
            for part in ("hand", "fore", "arm", "foot", "shin", "thigh"):
                self.bone[f"{part}.{side}"] = self._find(part, "."+side)
        stands = {row[0] for row in getattr(getattr(s, "parts", None), "feet", ())}
        for end in ("hand.L", "hand.R", "foot.L", "foot.R"):        # a horse stands on what comes after its hand
            for i in sorted(stands):
                j = i
                while j not in (-1, self.bone[end]):
                    j = s.parent[j]
                if j >= 0:
                    self.bone[end] = i
        self.tip = {}
        contacts = getattr(getattr(s, "parts", None), "contacts", None)
        for side, _ in SIDES:
            hand, foot = self.bone["hand."+side], self.bone["foot."+side]
            self.tip["hand."+side] = .5*(s.tails[hand]-s.heads[hand])
            under = None if contacts is None else contacts[1][np.asarray(contacts[0]) == foot]
            self.tip["foot."+side] = (under.mean(0) if under is not None and len(under) else np.array([*s.heads[foot][[0]], s.floor, s.heads[foot][2]]))-s.heads[foot]
        four = self.bone["hand.L"] in stands
        if four:
            for side, _ in SIDES:
                hand = self.bone["hand."+side]
                self.tip["hand."+side] = contacts[1][np.asarray(contacts[0]) == hand].mean(0)-s.heads[hand]
        at = lambda k: s.heads[self.bone[k]]
        def length(top, end):
            out, i = np.linalg.norm(self.tip[end]), self.bone[end]
            while i != self.bone[top]:
                out, i = out+np.linalg.norm(s.heads[i]-s.heads[s.parent[i]]), s.parent[i]
            return float(out)
        mid = .5*(at("arm.L")+at("arm.R"))
        self.measures = Measures(leg=length("thigh.L", "foot.L"), arm=length("arm.L", "hand.L"),
                                 hips=abs(at("thigh.L")[0]), shoulders=abs(at("arm.L")[0]),
                                 trunk=float(mid[2]-at("pelvis")[2] if four else mid[1]-at("pelvis")[1]), neck=float(np.linalg.norm(at("head")-mid)),
                                 four=four, hip_up=float(at("pelvis")[1]-at("thigh.L")[1]), eyes=float(at("head")[1]-mid[1])+.085*(at("head")[1]-s.floor)/1.52,
                                 stands=float(at("pelvis")[1]-s.floor), foot_at=self._beside("foot.L"), hand_at=self._beside("hand.L"))
        m = self.measures
        if stands and not four and m.stands < .9*(m.leg+m.hip_up):
            self.measures = replace(m, crouched=True)

    def _beside(self, end):
        x, _, z = self.s.heads[self.bone[end]]+self.tip[end]-self.s.heads[self.bone["pelvis"]]
        return abs(float(x)), float(z)

    def _find(self, region, side=""):
        for name in REGIONS[region]:
            if name+side in self.s.index:
                return self.s.index[name+side]
        raise ValueError(f"this body has no {region}{side}: a motion needs {', '.join(REGIONS[region])}")

    def pins(self, *regions):
        """The pins between the trunk and those regions' ends."""
        out = []
        for r in regions:
            i, chest, pelvis = self.bone[r], self.bone["chest"], self.bone["pelvis"]
            while i not in (chest, pelvis, -1):
                out += self.s.pins_of[i]
                i = self.s.parent[i]
        return sorted(set(out))


@dataclass
class Baked:
    motion: Motion
    measures: Measures
    angles: np.ndarray      # (KEYS, pins)
    root: np.ndarray        # (KEYS, 3): the pelvis, about the spot the body is at
    turn: np.ndarray        # (KEYS, 3, 3)
    missed: np.ndarray      # (KEYS, 4): how far hand L, hand R, foot L, foot R stopped short (m); nan where nothing was asked of it
    pins: np.ndarray        # the ones that are this motion's: all, or the arms' for one laid over


def _euler(degrees):
    x, y, z = np.radians(degrees)
    return axis_rotation((0, 1, 0), y) @ axis_rotation((1, 0, 0), x) @ axis_rotation((0, 0, 1), z)


LIMBS = ("hand.L", "fore.L", "arm.L"), ("hand.R", "fore.R", "arm.R"), ("foot.L", "shin.L", "thigh.L"), ("foot.R", "shin.R", "thigh.R")


def solve(rig, regions, start, rest, rounds=60, last=25):
    """The pins' angles that bring a body's regions there, inside its stops: (angles, missed)."""
    s, q, n = rig.s, start.copy(), len(start)
    turn, root = _euler(regions.turn), np.asarray(regions.pelvis, float)
    above = np.zeros((len(s.bones), n), bool)
    for i, p in enumerate(s.parent):
        if p >= 0:
            above[i] = above[p]
        above[i, s.pins_of[i]] = True
    pin_bone = np.array([p.bone for p in s.pins], int)
    wants = {**{"hand."+k: v for k, v in regions.hands.items()}, **{"foot."+k: v for k, v in regions.feet.items()}}
    poles = {**{"hand."+k: v for k, v in regions.elbows.items()}, **{"foot."+k: v for k, v in regions.knees.items()}}
    size = rig.measures.leg
    wish, settled = 1., False
    for k in range(rounds+last):
        if settled or k == rounds:                      # where an elbow points must not keep a hand from its hold: the wishes count for less at last
            if wish < 1.:
                break
            wish, settled = .15, False
        turns, places = s.forward(q, root, turn)
        axes, rows, off = s.pin_axes(q, turns), [], []
        # a bone that is turned by pin p moves about that pin's own joint
        def point(bone, at, goal, weight):
            rows.append(weight*(np.cross(axes, at-places[pin_bone])*above[bone][:, None]).T)
            off.append(weight*(goal-at))

        def facing(bone, goal, weight):
            rows.append(weight*(axes*above[bone][:, None]).T)
            off.append(weight*rotation_vector(goal @ turns[bone].T))
        for end, mid, top in LIMBS:
            if end not in wants:
                continue
            bone = rig.bone[end]
            point(bone, places[bone]+turns[bone] @ rig.tip[end], np.asarray(wants[end], float), 1.)
            a, b, c = places[rig.bone[top]], places[rig.bone[mid]], np.asarray(wants[end], float)
            way = np.asarray(poles.get(end, (0., 0., 0.)), float)
            line = (c-a)/max(np.linalg.norm(c-a), 1e-9)
            way = way-line*(way @ line)
            if np.linalg.norm(way) > 1e-6:              # the joint between stands off the line from top to end, on that side
                bent = np.linalg.norm((b-a)-line*((b-a) @ line))
                point(rig.bone[mid], b, a+line*((b-a) @ line)+way/np.linalg.norm(way)*bent, .12*wish)
        for side, nod in regions.sole.items():
            facing(rig.bone["foot."+side], _euler((nod, 0., 0.)), .10*size*wish)
        if getattr(rig, "ground", None) is not None:     # what would go under the ground is pushed out of it, and the limb gives way
            bones, at, radius, floor = rig.ground
            spots = places[bones]+np.einsum("bij,bj->bi", turns[bones], at); under = np.flatnonzero(spots[:, 1]-radius < floor)
            for i in under:
                rows.append(2.*(np.cross(axes, spots[i]-places[pin_bone])*above[bones[i]][:, None])[:, 1:2].T); off.append(np.array([2.*(floor-spots[i, 1]+radius[i])]))
        facing(rig.bone["chest"], turn @ _euler(regions.chest), .25*size*wish)
        facing(rig.bone["head"], _euler(regions.head), .12*size*wish)
        j, e = np.vstack([*rows, .012*size*np.eye(n)]), np.concatenate([*off, .012*size*(rest-q)])
        h, g, step, free = j.T @ j+1e-5*size**2*np.eye(n), j.T @ e, np.zeros(n), np.ones(n, bool)
        for _ in range(6):                              # a pin that is at its stop and would go on is left there, and the others make up for it
            step[free] = np.linalg.solve(h[np.ix_(free, free)], g[free]-h[np.ix_(free, ~free)] @ step[~free])
            stopped = free & ((q+step < s.lower-1e-9) | (q+step > s.upper+1e-9))
            if not stopped.any():
                break
            step[stopped] = np.clip(step[stopped], (s.lower-q)[stopped], (s.upper-q)[stopped])
            free &= ~stopped
        most = np.abs(step).max()
        moved = np.clip(q+step*min(1., .4/max(most, 1e-9)), s.lower, s.upper)
        settled, q = np.abs(moved-q).max() < 1e-3, moved
    turns, places = s.forward(q, root, turn)
    missed = [np.linalg.norm(places[rig.bone[e]]+turns[rig.bone[e]] @ rig.tip[e]-wants[e]) if e in wants else np.nan for e, *_ in LIMBS]
    return q, np.array(missed)


def bake(skeleton, motion, keys=KEYS):
    """A motion on a body: each moment is solved from the one beside it, so that they join."""
    rig = skeleton if isinstance(skeleton, Rig) else Rig(skeleton)
    s, m = rig.s, rig.measures
    rest = np.clip(np.zeros(len(s.pins)), s.lower, s.upper)
    bend = {"fore": .5, "shin": .5}
    q = rest.copy()
    for part, share in bend.items():                    # a little bent to begin with: a straight limb does not know which way to give
        for side, _ in SIDES:
            pins = s.pins_of[rig.bone[f"{part}.{side}"]]
            if pins:
                k = max(pins, key=lambda k: max(abs(s.lower[k]), abs(s.upper[k])))
                q[k] = share*(s.upper[k] if abs(s.upper[k]) > abs(s.lower[k]) else s.lower[k])
    still = motion.over
    where = [motion.at(0. if still else k/keys, m) for k in range(1 if still else keys)]
    angles, missed = np.zeros((len(where), len(q))), np.zeros((len(where), 4))
    r, limbs = np.random.default_rng(0), rig.pins("hand.L", "hand.R", "foot.L", "foot.R")

    def awry(q, miss):                                  # the nearest to the goal wins, and of those the least bent
        return np.nansum(np.maximum(miss-.01*m.leg, 0.))/m.leg+.004*np.linalg.norm(q-rest)

    def begun(regions, first):
        """Several beginnings, because an arm that starts on the wrong side of a stop never gets round it."""
        found = [solve(rig, regions, first, rest, 120)]
        for _ in range(BEGINNINGS):
            other = first.copy()
            other[limbs] = r.uniform(np.maximum(s.lower[limbs], -2.2), np.minimum(s.upper[limbs], 2.2))
            found.append(solve(rig, regions, other, rest, 120))
        return min(found, key=lambda f: awry(*f))

    q, _ = begun(where[0], q)
    best = np.full(len(where), np.inf)
    for sweep in range(1 if still else 4):              # round forwards and backwards by turns: where one way sticks, the other comes from the good side
        for k in (range(len(where)) if sweep % 2 == 0 else range(len(where)-1, -1, -1)):
            tried, miss = solve(rig, where[k], q, rest)
            if awry(tried, miss) < best[k]-1e-4:
                best[k], angles[k], missed[k] = awry(tried, miss), tried, miss
            q = angles[k].copy()
    only = rig.pins("hand.L", "hand.R") if motion.over else range(len(q))
    return Baked(motion, m, angles, np.array([r.pelvis for r in where]), np.array([_euler(r.turn) for r in where]), missed, np.array(list(only), int))


def able(baked, share=ABLE):
    """Whether this body does it: every hand and foot comes within that share of its leg of where it should be."""
    return bool(np.nanmax(baked.missed) < share*baked.measures.leg)


def mix(phase, keys=KEYS):
    """How much of each key there is at a phase: a row of `keys`. What a compiled law multiplies the keys by."""
    at = np.atleast_1d(phase)[:, None]*keys
    away = np.abs((at-np.arange(keys)+keys/2) % keys-keys/2)
    return np.clip(1-away, 0., 1.)


def pose(baked, phase, over=None):
    """(angles, root, turn) at a phase, with one that is laid `over` it."""
    w = mix(phase, len(baked.angles))[0] if len(baked.angles) > 1 else np.ones(1)
    q = w @ baked.angles
    if over is not None:
        q = q.copy()
        q[over.pins] = over.angles[0, over.pins]
    u, _, v = np.linalg.svd(np.einsum("k,kij->ij", w, baked.turn))
    return q, w @ baked.root, u @ v
