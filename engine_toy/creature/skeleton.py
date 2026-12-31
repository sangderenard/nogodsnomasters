"""The creature's skeleton: rigid segments joined by pinned revolute stages, each turned by its own geared servo.

A joint with three freedoms is three pins in a row, the way a gimbal is built and the way URDF describes one.
Every pin is a joints.py `pinned-clevis` (five freedoms carried, one free), every drive an armature.ServoMotor
through a gearset, so the whole skeleton is an ordinary Machine Sim graph document (`Skeleton.graph`).

Frames: metres, +Y up, the creature faces +Z and its own left is +X (glTF 2.0 and VRM 1.0). At rest it stands
in the T-pose and every segment's frame is parallel to the world's, so a segment's rotation IS its pose.
Bone names are Blender's mirrored style (UpperArm.L); VRM_BONES gives each its VRM 1.0 humanoid role.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

import joints
import rotating_inertia
from armature import ServoMotor

HEIGHT_M = 1.70      # the reference stature every table below is written at
MASS_KG = 62.0

GEAR_RATIO = 100.0
MOTOR_RPM = 9000.0                    # 540 deg/s at the joint
STEEL_KG_M3 = 7850.0


@dataclass(frozen=True)
class Stage:
    """One pin: its axis in the segment's frame, its stops, and the torque and rate its drive is built for."""
    axis: tuple
    lower: float            # rad
    upper: float
    peak_nm: float
    letter: str
    simulated: bool = True  # a finger's drive holds its pose; its inertia is the hand's
    build: tuple = (1., 1.)  # the body it is built for: how many times 60 kg, and how high its weight stands (m)

    @property
    def rate(self):
        return MOTOR_RPM / GEAR_RATIO * math.tau / 60.0 / math.sqrt(self.build[1])


@dataclass(frozen=True)
class Bone:
    name: str
    parent: str | None
    head: tuple             # the joint, in the rest pose
    stages: tuple = ()
    mass_fraction: float = 0.0
    tail: tuple = (0, 0, 0)  # the far end, for its mass and its capsule
    radius: float = 0.0


X, Y, Z = (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)


def _stages(*rows, simulated=True):
    out, seen = [], {}
    for axis, lower, upper, peak in rows:
        letter = "xyz"[axis.index(1.)]
        seen[letter] = seen.get(letter, 0) + 1
        letter += "2" if seen[letter] > 1 else ""
        out.append(Stage(axis, math.radians(lower), math.radians(upper), peak, letter, simulated))
    return tuple(out)


def humanoid():
    """The authored human: segment masses are Winter's fractions, stops and torques an ordinary adult's."""
    bones = [
        Bone("Hips", None, (0, .95, 0), (), .142, (0, 1.05, 0), .125),
        Bone("Spine", "Hips", (0, 1.05, 0), _stages((X, -35, 45, 220), (Y, -25, 25, 150), (Z, -25, 25, 200)), .139, (0, 1.17, 0), .115),
        Bone("Chest", "Spine", (0, 1.17, 0), _stages((X, -20, 30, 200), (Y, -25, 25, 140), (Z, -15, 15, 180)), .108, (0, 1.30, 0), .125),
        Bone("UpperChest", "Chest", (0, 1.30, 0), (), .108, (0, 1.43, 0), .125),
        Bone("Neck", "UpperChest", (0, 1.44, .0), _stages((X, -30, 35, 45), (Y, -35, 35, 30), (Z, -20, 20, 40)), .012, (0, 1.52, .005), .05),
        Bone("Head", "Neck", (0, 1.52, .008), _stages((X, -35, 35, 35), (Y, -50, 50, 25), (Z, -25, 25, 30)), .069, (0, 1.68, .012), .09),
    ]
    for side, s in (("L", 1.), ("R", -1.)):
        def span(axis, a, b, peak):          # an angle that mirrors about the body's middle plane
            return (axis, a, b, peak) if s > 0 else (axis, -b, -a, peak)
        n = lambda name: f"{name}.{side}"
        bones += [
            Bone(n("Eye"), "Head", (s*.032, 1.592, .066), _stages((X, -25, 25, .1), (Y, -35, 35, .1), simulated=False)),
            Bone(n("Shoulder"), "UpperChest", (s*.03, 1.405, 0), _stages(span(Y, -25, 15, 60), span(Z, -8, 35, 90)), .006, (s*.16, 1.405, 0), .045),
            Bone(n("UpperArm"), n("Shoulder"), (s*.165, 1.395, 0), _stages((X, -185, 65, 90), span(Z, -100, 85, 90), (X, -95, 95, 50)), .028, (s*.43, 1.395, 0), .044),
            Bone(n("LowerArm"), n("UpperArm"), (s*.43, 1.395, 0), _stages(span(Y, -152, 0, 75), (X, -90, 90, 15)), .016, (s*.67, 1.395, 0), .034),
            Bone(n("Hand"), n("LowerArm"), (s*.67, 1.395, 0), _stages(span(Y, -30, 25, 14), span(Z, -75, 70, 18)), .006, (s*.80, 1.395, 0), .035),
            Bone(n("UpperLeg"), "Hips", (s*.088, .915, 0), _stages((X, -125, 30, 240), span(Z, -28, 60, 200), (Y, -50, 50, 90)), .100, (s*.092, .50, .005), .072),
            Bone(n("LowerLeg"), n("UpperLeg"), (s*.092, .50, .005), _stages((X, 0, 150, 220)), .0465, (s*.092, .085, -.012), .048),
            Bone(n("Foot"), n("LowerLeg"), (s*.092, .085, -.012), _stages((X, -35, 55, 170), span(Z, -25, 25, 90)), .0125, (s*.092, .03, .11), .04),
            Bone(n("Toes"), n("Foot"), (s*.092, .022, .125), _stages((X, -60, 35, 20)), .002, (s*.092, .02, .18), .02),
        ]
        for finger, z, x, lengths in (("Index", .030, .765, (.036, .023, .020)), ("Middle", .010, .770, (.040, .026, .021)),
                                      ("Ring", -.010, .766, (.036, .024, .020)), ("Little", -.029, .758, (.028, .018, .018))):
            parent = n("Hand")
            for part, length in zip(("Proximal", "Intermediate", "Distal"), lengths):
                bones.append(Bone(n(finger+part), parent, (s*x, 1.395, z), _stages(span(Z, -95, 10, .8), simulated=False)))
                parent, x = n(finger+part), x + length
        parent = n("Hand")
        for part, at, reach in (("Metacarpal", (.690, 1.385, .022), (-50, 25)), ("Proximal", (.716, 1.380, .045), (-55, 15)), ("Distal", (.742, 1.378, .062), (-75, 10))):
            bones.append(Bone(n("Thumb"+part), parent, (s*at[0], at[1], at[2]),
                              _stages(span(Y, -reach[1], -reach[0], .8), span(Z, *reach, .8), simulated=False)))
            parent = n("Thumb"+part)
    return bones


VRM_BONES = {}
for _b in humanoid():
    _stem, _, _side = _b.name.partition(".")
    if _stem == "Eye":
        VRM_BONES[_b.name] = {"L": "leftEye", "R": "rightEye"}[_side]
    elif _side:
        VRM_BONES[_b.name] = {"L": "left", "R": "right"}[_side] + _stem
    else:
        VRM_BONES[_b.name] = _stem[0].lower() + _stem[1:]


def axis_rotation(axis, angle):
    x, y, z = axis
    c, s = math.cos(angle), math.sin(angle)
    k = 1 - c
    return np.array([[c+x*x*k, x*y*k-z*s, x*z*k+y*s], [y*x*k+z*s, c+y*y*k, y*z*k-x*s], [z*x*k-y*s, z*y*k+x*s, c+z*z*k]])


def quaternion(m):
    """A rotation matrix's unit quaternion, glTF order (x, y, z, w)."""
    k = np.array([[m[0, 0]-m[1, 1]-m[2, 2], 0, 0, 0], [m[0, 1]+m[1, 0], m[1, 1]-m[0, 0]-m[2, 2], 0, 0],
                  [m[0, 2]+m[2, 0], m[1, 2]+m[2, 1], m[2, 2]-m[0, 0]-m[1, 1], 0],
                  [m[2, 1]-m[1, 2], m[0, 2]-m[2, 0], m[1, 0]-m[0, 1], m[0, 0]+m[1, 1]+m[2, 2]]])
    q = np.linalg.eigh(k, UPLO="L")[1][:, -1]
    return q if q[3] >= 0 else -q


def matrix(q):
    x, y, z, w = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def rotation_vector(m):
    q = quaternion(m)
    s = np.linalg.norm(q[:3])
    return q[:3] * (2*math.atan2(s, q[3]) / s if s > 1e-12 else 2.)


def servo(identity, stage):
    """The motor this pin needs: its rotor is a real steel disc, sized up with the torque it has to make.

    A joint of a small body turns faster, as the root of its height, and its drive's rotor and drag go with that:
    the same machine at the body's own size.
    """
    if stage.build != (1., 1.):
        heavy, tall = stage.build
        like, beat = servo(identity, replace(stage, peak_nm=stage.peak_nm/(heavy*tall), build=(1., 1.))), math.sqrt(tall)
        return replace(like, continuous_torque_nm=like.continuous_torque_nm*heavy*tall, peak_torque_nm=like.peak_torque_nm*heavy*tall, rated_rpm=MOTOR_RPM/beat,
                       bearing_drag_nm_s_rad=like.bearing_drag_nm_s_rad*heavy*tall*beat, motor_rotor_inertia_kg_m2=like.motor_rotor_inertia_kg_m2*heavy*tall*tall)
    peak = stage.peak_nm / (GEAR_RATIO * .75)
    radius = .011 * max(stage.peak_nm / 50., .02) ** .25
    mass = STEEL_KG_M3 * math.pi * radius**2 * (1.2 * radius)
    return ServoMotor(identity=identity, continuous_torque_nm=peak/3, peak_torque_nm=peak, rated_rpm=MOTOR_RPM,
                      gear_ratio=GEAR_RATIO, bearing_drag_nm_s_rad=.004*stage.peak_nm,
                      motor_rotor_inertia_kg_m2=rotating_inertia.polar_inertia("solid-disc", mass, radius))


@dataclass(frozen=True)
class Pin:
    """A stage in place: which bone it turns, and its drive."""
    identity: str
    bone: int
    stage: Stage
    drive: ServoMotor


class Skeleton:
    def __init__(self, bones=None, *, mass_kg=MASS_KG):
        self.bones = list(bones or humanoid())
        self.index = {b.name: i for i, b in enumerate(self.bones)}
        self.parent = [-1 if b.parent is None else self.index[b.parent] for b in self.bones]
        if any(p >= i for i, p in enumerate(self.parent)) or self.parent.count(-1) != 1:
            raise ValueError("bones must follow their parents, under one root")
        self.heads = np.array([b.head for b in self.bones], float)
        self.tails = np.array([b.tail if b.mass_fraction else b.head for b in self.bones], float)
        self.mass_kg = float(mass_kg)
        share = np.array([b.mass_fraction for b in self.bones])
        self.masses = self.mass_kg * share / share.sum() if share.sum() else share
        self.pins = [Pin(f"{b.name}/{s.letter}", i, s, servo(f"{b.name}/{s.letter}/servo", s))
                     for i, b in enumerate(self.bones) for s in b.stages]
        self.pin_index = {p.identity: i for i, p in enumerate(self.pins)}
        self.lower = np.array([p.stage.lower for p in self.pins])
        self.upper = np.array([p.stage.upper for p in self.pins])
        self.rate = np.array([p.stage.rate for p in self.pins])
        self.pins_of = [[k for k, p in enumerate(self.pins) if p.bone == i] for i in range(len(self.bones))]

    def scaled(self, factor, mass_kg=None):
        """The same person at another stature."""
        t = lambda p: tuple(float(v)*factor for v in p)
        return Skeleton([Bone(b.name, b.parent, t(b.head), b.stages, b.mass_fraction, t(b.tail), b.radius*factor)
                         for b in self.bones], mass_kg=mass_kg or self.mass_kg*factor**3)

    @property
    def height(self):
        """Stature: the crown sits above the head joint in the authored proportion."""
        return float(self.heads[self.index["Head"]][1] - self.floor) * HEIGHT_M / 1.52

    @property
    def floor(self):
        foot = self.heads[self.index["Foot.L"]][1]
        head = self.heads[self.index["Head"]][1]
        return float(foot - (head-foot) * .085/(1.52-.085))

    # ------------------------------------------------------------------ pose
    def bone_rotation(self, i, angles):
        out = np.eye(3)
        for k in self.pins_of[i]:
            out = out @ axis_rotation(self.pins[k].stage.axis, angles[k])
        return out

    def forward(self, angles, root=None, turn=None, free=None):
        """World rotation and joint position of every bone. `free` overrides bones that have no pins."""
        n = len(self.bones)
        rotations, positions = np.empty((n, 3, 3)), np.empty((n, 3))
        for i, p in enumerate(self.parent):
            local = free[i] if free and i in free else self.bone_rotation(i, angles)
            if p < 0:
                rotations[i] = (np.eye(3) if turn is None else turn) @ local
                positions[i] = self.heads[i] if root is None else root
            else:
                rotations[i] = rotations[p] @ local
                positions[i] = positions[p] + rotations[p] @ (self.heads[i] - self.heads[p])
        return rotations, positions

    def pin_axes(self, angles, rotations):
        """Every pin's axis in the world."""
        axes = np.empty((len(self.pins), 3))
        for i, p in enumerate(self.parent):
            frame = rotations[p] if p >= 0 else np.eye(3)
            for k in self.pins_of[i]:
                axis = self.pins[k].stage.axis
                axes[k] = frame @ axis
                frame = frame @ axis_rotation(axis, angles[k])
        return axes

    def solve_bone(self, i, target, start=None):
        """The pin angles that turn bone i closest to a rotation, inside its stops, and the angle left over."""
        pins = self.pins_of[i]
        if not pins:
            return np.zeros(0), float(np.linalg.norm(rotation_vector(target)))
        lower, upper = self.lower[pins], self.upper[pins]
        middle = np.clip(0., lower, upper)
        best = None
        for seed in ([] if start is None else [np.asarray(start, float)]) + [middle, .5*(lower+upper), .75*lower+.25*upper, .25*lower+.75*upper]:
            q = np.clip(seed, lower, upper)
            for _ in range(40):
                frame, axes = np.eye(3), []
                for k, angle in zip(pins, q):
                    axis = self.pins[k].stage.axis
                    axes.append(frame @ axis)
                    frame = frame @ axis_rotation(axis, angle)
                error = rotation_vector(target @ frame.T)
                j = np.array(axes).T
                step = j.T @ np.linalg.solve(j @ j.T + 1e-4*np.eye(3), error)
                moved = np.clip(q + step, lower, upper)
                if np.abs(moved - q).max() < 1e-9:
                    break
                q = moved
            left = float(np.linalg.norm(error))
            if best is None or left < best[1] - 1e-6:
                best = q, left
            if left < 1e-4:
                break
        return best

    # --------------------------------------------------------- Machine Sim graph
    def graph(self, placement="creature"):
        """The skeleton as a Machine Sim graph document: segments, pins, motors, and what connects them.

        part_motion.articulation reads its pins as URDF joints; DrivetrainSolver reads its motors, gearsets and
        inertias. Nothing in it is written twice: both come from the same stages the creature is posed by."""
        nodes, edges = [], []

        def node(identity, at, kind, **more):
            nodes.append({"identity": identity, "kind": kind, "placement": placement,
                          "reference_position": [float(v) for v in at], **more})

        carrier = {}
        for i, bone in enumerate(self.bones):
            under = carrier.get(bone.parent)
            stages = self.pins_of[i]
            inertia = float(np.trace(self.segment_inertia(i)) / 3)
            for order, k in enumerate(stages):
                pin, last = self.pins[k], order == len(stages)-1
                # the last pin turns the segment itself; the ones before it turn the gimbal's rings
                identity = f"{placement}/{bone.name}" if last else f"{placement}/{bone.name}-{pin.stage.letter}"
                motor = f"{placement}/motor-{bone.name}-{pin.stage.letter}"
                clevis = joints.Joint(f"{identity}-pin", kind="pinned-clevis", tube_outer_diameter_m=max(2*bone.radius*.6, .012),
                                      tube_wall_m=.003, pin_diameter_m=max(bone.radius*.2, .003))
                turn = {"type": "revolute", "axis": list(pin.stage.axis), "action": "pose", "value_deg": 0.,
                        "limit_deg": [math.degrees(pin.stage.lower), math.degrees(pin.stage.upper)]}
                if under and "joint" in under[1]:
                    turn["parent"] = under[0]
                ring = max(inertia, pin.drive.reflected_inertia_kg_m2 * .05)
                node(identity, bone.head, "rigid-segment" if last else "gimbal-ring", joint=turn, inertia_kg_m2=ring,
                     mass_kg=float(self.masses[i]) if last else 0., bone=bone.name,
                     **({"drum_radius_m": bone.radius, "far_end": [float(v) for v in self.tails[i]]} if last and bone.radius else {}))
                node(motor, bone.head, "rotating-mass", rotating_shape="solid-disc", mounted_on=under[0],
                     inertia_kg_m2=pin.drive.motor_rotor_inertia_kg_m2, drive=pin.drive.to_data())
                edges.append({"identity": f"{identity}-pin", "a": under[0], "b": identity, "constraint": "pinned-trunnion-mount",
                              "joint_type": "pinned-clevis", "released": list(clevis.type.freedoms()),
                              "axial_capacity_n": clevis.axial_capacity_n()})
                edges.append({"identity": f"{identity}-gears", "a": motor, "b": identity, "constraint": "geared-timing-drive",
                              "ratio": 1/pin.drive.gear_ratio, "max_torque_nm": pin.drive.peak_torque_nm * pin.drive.gear_efficiency})
                under = identity, nodes[-2]
            if not stages:
                identity = f"{placement}/{bone.name}"
                node(identity, bone.head, "rigid-segment", mass_kg=float(self.masses[i]), inertia_kg_m2=inertia, bone=bone.name,
                     **({"drum_radius_m": bone.radius, "far_end": [float(v) for v in self.tails[i]]} if bone.radius else {}))
                if under:
                    edges.append({"identity": f"{identity}-weld", "a": under[0], "b": identity, "constraint": "rigid-distance"})
                    # welded to its carrier, it moves on its carrier's pin
                    under = under[0], nodes[-1] if "joint" not in under[1] else under[1]
                else:
                    under = identity, nodes[-1]
            carrier[bone.name] = under
        return {"schema": "engine-toy.creature-skeleton-v1", "nodes": nodes, "edges": edges}

    @property
    def middles(self):
        """Each segment's centre of mass, at rest."""
        return .5*(self.heads+self.tails)

    def segment_inertia(self, i):
        """A segment's inertia about its own middle: a solid cylinder along its bone."""
        r, span, m = self.bones[i].radius, self.tails[i]-self.heads[i], self.masses[i]
        length = np.linalg.norm(span)
        if length < 1e-9 or m <= 0:
            return np.zeros((3, 3))
        u = span/length
        across = m*(3*r*r + length*length)/12
        return across*np.eye(3) + (.5*m*r*r - across)*np.outer(u, u)
