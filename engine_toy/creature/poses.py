"""The twenty poses, as pin angles and places for the hands to reach.

A pose is authored once for any body: joint angles in degrees, and hands sent to landmarks ON the body (the
waist, the chin, the other arm), found by solving the arm's own pins inside their stops. The result is an
angle for every pin, which can be shown as it is or requested from the drives.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .dynamics import Surface, contact_points
from .skeleton import HEIGHT_M, axis_rotation

#: rest-pose points a hand can be sent to: bone, then x (outward on the hand's own side), y, z
LANDMARKS = {
    "waist": ("Hips", (.165, 1.045, .035)), "pocket": ("Hips", (.180, .945, .050)), "hair": ("Head", (.095, 1.665, .015)),
    "chin": ("Head", (.012, 1.487, .105)), "ear": ("Head", (.105, 1.585, .015)), "neck": ("Neck", (.062, 1.462, .050)),
    "other arm": ("UpperChest", (-.105, 1.245, .175)), "under other arm": ("UpperChest", (-.100, 1.190, .150)),
    "cup": ("UpperChest", (.055, 1.265, .270)), "phone": ("UpperChest", (.045, 1.215, .285)), "clasp": ("UpperChest", (.055, 1.430, .300)),
    "armrest": ("Hips", (.27, 1.13, .18)), "lap": ("Hips", (.11, 1.06, .28)), "ankle": ("Hips", (.17, .99, .33)),
}
FINGERS = ("Index", "Middle", "Ring", "Little")

RELAXED = {"UpperArm.*/z": -76, "UpperArm.*/x": -6, "LowerArm.*/y": -16, "Hand.*/z": -4, "UpperLeg.*/z": 2}
SEATED = {"UpperLeg.*/x": -84, "UpperLeg.*/z": 6, "LowerLeg.*/x": 82, "Foot.*/x": 2}


@dataclass(frozen=True)
class Pose:
    """Angles use '*' for both sides (written for the left, mirrored on the right)."""
    angles: dict = field(default_factory=dict)
    reach: dict = field(default_factory=dict)       # side -> (landmark, elbow direction x-outward, y, z)
    curl: dict = field(default_factory=dict)        # side -> 0 open .. 1 fist
    lean: tuple = (0., 0., 0.)                      # the hips' own turn, degrees
    seat: float | None = None                       # height of what it sits on
    table: float | None = None
    holds: str | None = None
    needs: str | None = None                        # what the scene has to supply
    planted: tuple = ("L", "R")                     # feet that carry it, flat; "toe L" for one up on its toes


def _stand(more=None, **kw):
    return Pose({**RELAXED, **(more or {})}, **kw)


OUT = (1., -.5, -.6)       # elbows out and back
DOWN = (.35, -1., .1)
POSES = {
    "Standing, hands on hips": _stand(reach={"L": ("waist", OUT), "R": ("waist", OUT)}, curl={"L": .25, "R": .25}),
    "Standing, arms relaxed": _stand({"Spine/z": 2, "Head/z": -3, "UpperLeg.R/z": -5}),
    "One hand touching hair": _stand({"Head/z": -7, "Head/y": -8, "Spine/z": 3}, reach={"L": ("hair", (1., -.1, .3))}, curl={"L": .35}),
    "Both hands in pockets": _stand(reach={"L": ("pocket", OUT), "R": ("pocket", OUT)}, curl={"L": .5, "R": .5}),
    "Sitting with elbows on table": Pose({**RELAXED, **SEATED, "Spine/x": 14, "Chest/x": 8, "Head/x": -8}, seat=.46, table=.74, needs="chair and table",
                                         reach={"L": ("clasp", (.3, -1., .6)), "R": ("clasp", (.3, -1., .6))}, curl={"L": .6, "R": .6}),
    "Leaning against a wall": _stand({"Spine/x": -5, "Head/x": 6, "UpperLeg.*/x": -9, "UpperLeg.R/x": -32, "LowerLeg.R/x": 62, "Foot.R/x": 14, "Foot.L/x": 6},
                                     lean=(-3, 0, 0), reach={"L": ("pocket", OUT)}, curl={"L": .5}, needs="wall behind", planted=("L",)),
    "Sitting sideways in a chair": Pose({**RELAXED, **SEATED, "Spine/y": 16, "Chest/y": 14, "Head/y": 26, "UpperLeg.L/z": 3, "UpperLeg.R/z": 3},
                                        seat=.46, lean=(0, -62, 0), needs="chair", reach={"L": ("armrest", DOWN), "R": ("lap", DOWN)}, curl={"L": .3, "R": .25}),
    "Looking over shoulder": _stand({"Spine/y": 14, "Chest/y": 16, "Neck/y": 20, "Head/y": 34, "Head/z": -4}, lean=(0, 118, 0)),
    "Arms crossed": _stand(reach={"L": ("other arm", (.8, -.8, .3)), "R": ("under other arm", (.8, -.8, .3))}, curl={"L": .45, "R": .45}),
    "Holding a coffee cup": _stand({"Head/x": 4}, reach={"R": ("cup", DOWN), "L": ("cup", DOWN)}, curl={"L": .55, "R": .55}, holds="cup"),
    "Holding a handbag": _stand({"LowerArm.R/y": 62, "UpperArm.R/x": -16}, curl={"R": .85}, holds="handbag"),
    "One hand on chin": _stand({"Head/x": 5, "Head/z": -4}, reach={"R": ("chin", DOWN), "L": ("under other arm", (.8, -.8, .3))}, curl={"R": .6, "L": .4}),
    "Adjusting an earring": _stand({"Head/z": 8, "Head/y": 12}, reach={"R": ("ear", (.8, -.7, .3))}, curl={"R": .55}),
    "Looking down at phone": _stand({"Neck/x": 14, "Head/x": 22}, reach={"R": ("phone", DOWN)}, curl={"R": .5}, holds="phone"),
    "Sitting cross-legged": Pose({**RELAXED, "UpperLeg.*/x": -82, "UpperLeg.*/z": 50, "UpperLeg.*/y": 28, "LowerLeg.*/x": 128, "Foot.*/x": 25,
                                  "Spine/x": 8}, seat=0., reach={"L": ("lap", OUT), "R": ("lap", OUT)}, curl={"L": .35, "R": .35}),
    "Leaning forward slightly": _stand({"Spine/x": 12, "Chest/x": 8, "Head/x": -14, "UpperLeg.*/x": -14, "Foot.*/x": -4}, lean=(10, 0, 0),
                                       reach={"L": ("waist", OUT)}, curl={"L": .25}),
    "One shoulder toward camera": _stand({"Neck/y": -14, "Head/y": -32, "Spine/y": -6}, lean=(0, 52, 0)),
    "Hand resting on neck": _stand({"Head/z": -8, "Head/x": -3}, reach={"L": ("neck", (.9, -.5, .4))}, curl={"L": .3}),
    "Walking candidly": _stand({"UpperLeg.L/x": -24, "LowerLeg.L/x": 6, "Foot.L/x": -6, "UpperLeg.R/x": 16, "LowerLeg.R/x": 20, "Foot.R/x": 18, "Toes.R/x": -28,
                                "UpperArm.L/x": 20, "UpperArm.R/x": -26, "LowerArm.*/y": -28, "Chest/y": -6}, planted=("L", "toe R")),
    "Looking back while walking": _stand({"UpperLeg.L/x": -24, "LowerLeg.L/x": 6, "Foot.L/x": -6, "UpperLeg.R/x": 16, "LowerLeg.R/x": 20, "Foot.R/x": 18, "Toes.R/x": -28,
                                          "UpperArm.L/x": 20, "UpperArm.R/x": -26, "LowerArm.*/y": -28, "Spine/y": 16, "Chest/y": 16, "Neck/y": 22, "Head/y": 36},
                                         lean=(0, 105, 0), planted=("L", "toe R")),
}

#: gaze (yaw, pitch; degrees, + left and + down) and head attitude that go with an expression
GAZE = {"Looking contemplative": (18, -8), "Looking away, distracted": (28, 2), "Looking unimpressed": (0, 6), "Soft dreamy expression": (8, -6)}


@dataclass
class Placed:
    """A pose worked out for one skeleton."""
    angles: np.ndarray
    root: np.ndarray
    turn: np.ndarray
    surfaces: list
    missed: dict            # side -> how far a hand stopped short of its landmark (m)


def euler(degrees):
    x, y, z = np.radians(degrees)
    return axis_rotation((0, 1, 0), y) @ axis_rotation((1, 0, 0), x) @ axis_rotation((0, 0, 1), z)


def angles_from(skeleton, table):
    """Degrees by pin name into every pin's angle; a name with '*' is the left side's, mirrored to the right."""
    out = np.zeros(len(skeleton.pins))
    wild = {k: v for k, v in table.items() if "*" in k}
    for name, value in [*wild.items(), *((k, v) for k, v in table.items() if k not in wild)]:
        for side in ("L", "R") if "*" in name else (None,):
            pin = name.replace("*", side) if side else name
            mirrored = side == "R" and pin.split("/")[1][0] in "yz"
            out[skeleton.pin_index[pin]] = math.radians(-value if mirrored else value)
    return np.clip(out, skeleton.lower, skeleton.upper)


def curl_fingers(skeleton, angles, side, amount):
    for finger in FINGERS:
        for part, most in (("Proximal", 78), ("Intermediate", 92), ("Distal", 60)):
            angles[skeleton.pin_index[f"{finger}{part}.{side}/z"]] = math.radians(-most*amount) * (1 if side == "L" else -1)
    for part, most in (("Metacarpal", 22), ("Proximal", 30), ("Distal", 35)):
        angles[skeleton.pin_index[f"Thumb{part}.{side}/z"]] = math.radians(-most*amount) * (1 if side == "L" else -1)


def reach(skeleton, angles, side, landmark, elbow, rounds=120):
    """Solve one arm's pins to put the palm at a landmark, elbow the way it is asked. Returns the miss (m)."""
    k, s = skeleton.height/HEIGHT_M, 1. if side == "L" else -1.
    bone, at = LANDMARKS[landmark]
    bone = skeleton.index[bone]
    goal = np.array([at[0]*s, at[1], at[2]])*k - skeleton.heads[bone]
    chain = [p for b in ("Shoulder", "UpperArm", "LowerArm", "Hand") for p in skeleton.pins_of[skeleton.index[f"{b}.{side}"]]]
    pins_bone = [skeleton.pins[p].bone for p in chain]
    hand, fore = skeleton.index[f"Hand.{side}"], skeleton.index[f"LowerArm.{side}"]
    upper = skeleton.index[f"UpperArm.{side}"]
    palm = np.array([.075*s, -.022, 0.])*k
    way = np.array([elbow[0]*s, elbow[1], elbow[2]])
    way = way/np.linalg.norm(way)*np.linalg.norm(skeleton.heads[fore]-skeleton.heads[upper])
    rest = np.clip(np.zeros(len(chain)), skeleton.lower[chain], skeleton.upper[chain])
    best = None
    starts = [angles[chain]]
    for x, z, bend, twist in ((-40, -60, -90, 0), (-80, -70, -120, 0), (20, -50, -100, 0), (-110, -20, -130, 0), (-40, -70, -130, -80), (-20, -75, -130, 60)):
        guess = angles_from(skeleton, {"UpperArm.*/x": x, "UpperArm.*/z": z, "LowerArm.*/y": bend, "UpperArm.*/x2": twist})
        starts.append(guess[chain])
    for start in starts:
        q = angles.copy()
        q[chain] = start
        for turn in range(rounds):
            rotations, positions = skeleton.forward(q)
            axes = skeleton.pin_axes(q, rotations)[chain]
            tip = positions[hand] + rotations[hand] @ palm
            miss = positions[bone] + rotations[bone] @ goal - tip
            pole = positions[upper] + rotations[skeleton.index["UpperChest"]] @ way - positions[fore]
            weight = .25*(1-turn/rounds)
            pivots = positions[pins_bone]
            j = np.vstack([np.cross(axes, tip-pivots).T,
                           weight*np.array([np.cross(a, positions[fore]-p) if b != hand and b != fore else np.zeros(3)
                                            for a, p, b in zip(axes, pivots, pins_bone)]).T,
                           .02*np.eye(len(chain))])
            error = np.concatenate([miss, weight*pole, .02*(rest-q[chain])*.3])
            step = np.linalg.solve(j.T@j + 1e-5*np.eye(len(chain)), j.T@error)
            q[chain] = np.clip(q[chain] + np.clip(step, -.25, .25), skeleton.lower[chain], skeleton.upper[chain])
        rotations, positions = skeleton.forward(q)
        left = np.linalg.norm(positions[bone] + rotations[bone]@goal - positions[hand] - rotations[hand]@palm)
        awry = np.linalg.norm(positions[upper] + rotations[skeleton.index["UpperChest"]]@way - positions[fore])
        score = max(left-.01, 0)*20 + awry
        if best is None or score < best[0]:
            best = score, left, q[chain]
    angles[chain] = best[2]
    return float(best[1])


def ground(skeleton, angles, turn, height=0., seated=False):
    """Where the hips go so that the lowest sole, or the seat of the thighs, rests at a height."""
    rotations, positions = skeleton.forward(angles, np.zeros(3), turn)
    bones, points, radii = contact_points(skeleton)
    use = [i for i, b in enumerate(bones) if skeleton.bones[b].name.split(".")[0] in (("UpperLeg",) if seated else ("Foot", "Toes"))
           and (seated or radii[i] == 0)]
    lowest = min((positions[b] + rotations[b]@(points[i]-skeleton.heads[b]))[1]-radii[i] for i, b in ((i, bones[i]) for i in use))
    root = skeleton.heads[0].copy()
    root[1] = height-lowest
    return root


def balance(skeleton, angles, turn, planted, rounds=25):
    """Lean from the ankles, knees and hips until the feet that carry the pose are flat, level and under it."""
    bones, points, radii = contact_points(skeleton)
    masses, middle = skeleton.masses/skeleton.masses.sum(), .5*(skeleton.heads+skeleton.tails)
    pins = [k for name in ("UpperLeg", "LowerLeg", "Foot") for side in "LR" if any(p.endswith(side) for p in planted)
            for k in skeleton.pins_of[skeleton.index[f"{name}.{side}"]] if skeleton.pins[k].stage.letter[0] in "xz"]
    feet = {side: [i for i, b in enumerate(bones) if skeleton.bones[b].name in (f"Foot.{side}", f"Toes.{side}") and radii[i] == 0] for side in "LR"}
    start = angles.copy()

    def off(x):
        q = start.copy()
        q[pins] += x[2:]
        t = turn @ axis_rotation((1, 0, 0), x[0]) @ axis_rotation((0, 0, 1), x[1])
        rotations, positions = skeleton.forward(q, np.zeros(3), t)
        center = masses @ (positions + np.einsum("bij,bj->bi", rotations, middle-skeleton.heads))
        soles, rows = [], []
        for foot in planted:
            on = feet[foot[-1]][-1:] if foot.startswith("toe") else feet[foot]
            at = np.array([positions[bones[i]] + rotations[bones[i]] @ (points[i]-skeleton.heads[bones[i]]) for i in on])
            soles.append(at.mean(0))
            if len(on) > 1:
                rows += list(rotations[skeleton.index[f"Foot.{foot}"]][[0, 2], 1])
        middle_of = np.mean(soles, 0)
        rows += [4*(center-middle_of)[0], 4*(center-middle_of)[2], *(8*(s[1]-soles[0][1]) for s in soles[1:])]
        return np.concatenate([rows, .02*x])

    x = np.zeros(2+len(pins))
    for _ in range(rounds):
        now = off(x)
        j = np.array([(off(x+1e-5*e)-now)/1e-5 for e in np.eye(len(x))]).T
        step = np.linalg.lstsq(j, -now, rcond=None)[0]
        x = x+np.clip(step, -.2, .2)
        x[2:] = np.clip(start[pins]+x[2:], skeleton.lower[pins]+.01, skeleton.upper[pins]-.01)-start[pins]
        if np.abs(step).max() < 1e-6:
            break
    out = start.copy()
    out[pins] += x[2:]
    return out, turn @ axis_rotation((1, 0, 0), x[0]) @ axis_rotation((0, 0, 1), x[1])


def solve(skeleton, pose, gaze=(0, 0)):
    """A pose worked out on this skeleton: every pin's angle, and where the hips are."""
    if isinstance(pose, str):
        pose = POSES[pose]
    k = skeleton.height/HEIGHT_M
    angles = angles_from(skeleton, pose.angles)
    missed = {side: reach(skeleton, angles, side, *how) for side, how in pose.reach.items()}
    for side in "LR":
        curl_fingers(skeleton, angles, side, pose.curl.get(side, .18))
    for side in "LR":
        for letter, value in (("y", gaze[0]), ("x", gaze[1])):
            angles[skeleton.pin_index[f"Eye.{side}/{letter}"]] = math.radians(value)
    angles = np.clip(angles, skeleton.lower, skeleton.upper)
    turn = euler(pose.lean)
    if pose.seat is None:
        angles, turn = balance(skeleton, angles, turn, pose.planted)
    floor = skeleton.floor
    root = ground(skeleton, angles, turn, floor if pose.seat is None else floor + pose.seat*k, pose.seat is not None)
    surfaces = [Surface(floor)]
    if pose.seat:
        surfaces.append(Surface(floor + pose.seat*k, (-.24*k, .24*k), (-.24*k, .24*k)))
    if pose.table:
        surfaces.append(Surface(floor + pose.table*k, (-.6*k, .6*k), (.26*k, .9*k)))
    return Placed(angles, root, turn, surfaces, missed)


def clips(skeleton):
    """Idle, Walk and Wave: the same three in-place clips the House's other bodies carry."""
    def key(more):
        return angles_from(skeleton, {**RELAXED, **more})
    breath = [0, .9, 1.8, 2.7, 3.6]
    idle = [key({"Chest/x": c, "Head/z": h, "Spine/z": s}) for c, h, s in ((0, 0, 0), (-1.5, 2.5, 1), (0, 0, 0), (-1.5, -2.5, -1), (0, 0, 0))]
    gait, times = [], [i*1.04/8 for i in range(9)]
    for i in range(9):
        a = math.tau*i/8
        row = {}
        for side, phase in (("L", a), ("R", a+math.pi)):
            swing = max(0., math.sin(phase))              # this foot is in the air
            row.update({f"UpperLeg.{side}/x": -4 + 24*math.cos(phase),
                        f"LowerLeg.{side}/x": 7 + 50*swing, f"Foot.{side}/x": 4*math.cos(phase) - 6*swing,
                        f"UpperArm.{side}/x": -6 - 20*math.cos(phase)})
        row.update({"LowerArm.*/y": -24, "Chest/y": 5*math.cos(a), "Spine/y": -3*math.cos(a)})
        gait.append(key(row))
    wave = [key({} if lift == 0 else {"UpperArm.R/z": -30, "UpperArm.R/x": -20, "LowerArm.R/y": 95, "UpperArm.R/x2": -80, "Hand.R/z": lift, "Head/z": 4})
            for lift in (0, 0.01, 25, -20, 25, -20, 0)]
    out = {"Idle": (breath, idle), "Walk": (times, gait), "Wave": ([0, .35, .55, .77, .99, 1.2, 1.6], wave)}
    return {name: (np.array(t, float), np.array(q), np.array([ground(skeleton, a, np.eye(3), skeleton.floor) for a in q])) for name, (t, q) in out.items()}
