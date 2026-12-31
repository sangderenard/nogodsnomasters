"""The skeleton in motion: rigid segments on pinned joints, driven by their servos, standing on real contacts.

law.py holds the equations; this holds the state, the drives' setpoints and the layout. A drive is asked for
an angle and answers with a torque, never more than its motor makes at that speed: a pose is REQUESTED here,
and never assigned.
"""
from __future__ import annotations

import math

import numpy as np

from . import law, native
from .skeleton import axis_rotation

GRAVITY = np.array([0., -9.81, 0.])
FRICTION = .9
#: a drive's stiffness and damping, per newton metre of its peak: full torque at about 10 degrees of error
STIFFNESS_PER_NM = 6.
DAMPING_PER_NM = .45
STOP_STIFFNESS_PER_NM = 60.
#: how often the drives' setpoints are corrected, and how: load trim (1/s, rad) and ankles against sway
CONTROL_HZ = 120
TRIM_RATE, TRIM_MOST = 3., .25
SWAY_GAIN, SWAY_LEAD_S, SWAY_MOST = 2.2, .30, .30
#: what the body's own effort answers: the lever its weight has on its centre (m/m, s), the trunk's bearing and
#: the head's (rad/rad, s), and the most a setpoint is moved for it (rad)
LEVER_GAIN, LEVER_LEAD_S = 4.0, .30
UPRIGHT_GAIN, HEAD_GAIN, UPRIGHT_LEAD_S = 1.5, 2.5, .10
EFFORT_MOST = .7
#: with slow nerves, the share of the righting the solve itself may use, and the share it teaches the reflex to foresee
LATE, PROMPT = .2, .5
#: a body at ease spends nothing on it: how much lever (m) and turn (rad) go unanswered, and how long it takes to feel them (s)
EASE_M, EASE_RAD, FEEL_S = .015, .015, .06
#: the segments that are the body's centre, and the pins that bear it and the head
TRUNK, WAIST, NECK = ("Hips", "Spine", "Chest", "UpperChest"), ("Spine", "Chest"), ("Neck", "Head")


def turned(rotation):
    """A rotation as one vector: its axis, as long as its angle."""
    w = .5*np.array([rotation[2, 1]-rotation[1, 2], rotation[0, 2]-rotation[2, 0], rotation[1, 0]-rotation[0, 1]])
    size = np.linalg.norm(w)
    return w if size < 1e-9 else w/size*math.atan2(size, .5*(np.trace(rotation)-1))


def beyond(error, ease):
    """An error with what is let be taken off it, smoothly: nothing at rest, all of it when it is large."""
    size = np.linalg.norm(error)
    return error*size/(size+ease) if size > 0 else error


class Surface:
    """A horizontal rectangle something can rest on; the floor is one without edges."""

    def __init__(self, height, x=(-math.inf, math.inf), z=(-math.inf, math.inf)):
        self.height, self.x, self.z = float(height), x, z


def contact_points(skeleton):
    """Where the body can touch: the soles' corners and a sphere at each big joint."""
    k = skeleton.height / 1.70
    rows = []
    for side, s in (("L", 1), ("R", -1)):
        foot = skeleton.heads[skeleton.index[f"Foot.{side}"]]
        for dx, z in ((-.03, -.055), (.03, -.055), (-.038, .125), (.038, .125)):
            rows.append((f"Foot.{side}", (foot[0]+dx*k, skeleton.floor, foot[2]+z*k), 0.))
        rows.append((f"Toes.{side}", (foot[0], skeleton.floor, foot[2]+.19*k), 0.))
        for name in ("Hand", "LowerArm", "UpperArm", "LowerLeg"):
            rows.append((f"{name}.{side}", None, None))
        rows.append((f"UpperLeg.{side}", skeleton.heads[skeleton.index[f"UpperLeg.{side}"]] + np.array([0, -.02*k, -.045*k]), .07*k))
    rows += [("Chest", skeleton.heads[skeleton.index["Chest"]], .10*k), ("UpperChest", None, .10*k),
             ("Head", skeleton.tails[skeleton.index["Head"]] + np.array([0, -.08*k, 0]), .095*k)]
    bones, points, radii = [], [], []
    for name, at, radius in rows:
        i = skeleton.index[name]
        bones.append(i)
        points.append(skeleton.heads[i] if at is None else at)
        radii.append(skeleton.bones[i].radius if radius is None else radius)
    return np.array(bones), np.array(points, float), np.array(radii, float)


class Dynamics:
    def __init__(self, skeleton, surfaces=None, *, tensors="compiled"):
        """`tensors`: "compiled" is Turing's native code; "numpy" and "abstract" run the reference law uncompiled."""
        self.xp = law.NumPy if tensors == "compiled" else law.tensors(tensors)
        self.skeleton = s = skeleton
        self.surfaces = list(surfaces or [Surface(s.floor)])
        # every length, time and force below is an adult's; a body that was measured has them at its own size:
        # `tall` its weight's height, `beat` the time a fall from there takes, `felt` the least push that counts (N)
        heavy, self.tall = getattr(s, "build", (1., 1.))
        self.heavy, self.beat, self.felt = heavy, math.sqrt(self.tall), heavy
        self.sample = self.beat/CONTROL_HZ
        self.pins = [k for k, p in enumerate(s.pins) if p.stage.simulated]
        self.angles = np.zeros(len(s.pins))
        self.setpoint = np.zeros(len(s.pins))
        self.target = np.zeros(len(s.pins))
        self.root = s.heads[0].copy()
        self.turn = np.eye(3)
        self.velocity = np.zeros(6 + len(self.pins))      # hips linear, hips angular, then the pins
        self.powered = True

        # segments without pins of their own ride their parent: fold their mass onto it
        carrier = list(range(len(s.bones)))
        for i, p in enumerate(s.parent):
            if p >= 0 and not any(k in set(self.pins) for k in s.pins_of[i]):
                carrier[i] = carrier[p]
        self.carrier = np.array(carrier)
        bodies = sorted(set(carrier))
        self.bodies = np.array(bodies)
        mass, first, tensor = np.zeros(len(bodies)), np.zeros((len(bodies), 3)), []
        middle = s.middles
        for b, i in enumerate(bodies):
            members = [j for j in range(len(s.bones)) if carrier[j] == i]
            mass[b] = s.masses[members].sum()
            if mass[b] <= 0:
                raise ValueError(f"{s.bones[i].name} turns on a pin and has no mass")
            first[b] = (s.masses[members, None]*middle[members]).sum(0) / mass[b]
            total = np.zeros((3, 3))
            for j in members:
                d = middle[j]-first[b]
                total += s.segment_inertia(j) + s.masses[j]*(d@d*np.eye(3) - np.outer(d, d))
            tensor.append(total)
        self.mass, self.com, self.tensor = mass, first - s.heads[bodies], np.array(tensor)
        body_of = {i: b for b, i in enumerate(bodies)}

        # which pins carry which body
        n = len(self.pins)
        pin_bone = [s.pins[k].bone for k in self.pins]
        self.carries = np.zeros((len(bodies), n))
        for b, i in enumerate(bodies):
            while i >= 0:
                self.carries[b, [c for c, bone in enumerate(pin_bone) if bone == i]] = 1.
                i = s.parent[i]
        self.pin_bone = np.array(pin_bone)
        parts = getattr(s, "parts", None)                 # a body that was measured says what its segments are for
        bone, at, self.contact_radius = parts.contacts if parts else contact_points(s)
        self.contact_body = np.array([body_of[carrier[i]] for i in bone])
        self.contact_at = at - s.heads[bodies][self.contact_body]

        self.feet = parts.feet if parts else [(s.index[f"Foot.{side}"], *(s.pin_index[f"Foot.{side}/{a}"] for a in "xz"), [i for i, b in enumerate(bone) if s.bones[b].name.endswith(f".{side}") and at[i][1] < s.floor+1e-9])
                     for side in "LR"]
        self._sole = [np.mean([at[i] for i in row], 0) for *_, row in self.feet]
        # the body's two points are its centre of mass and its own centre, the trunk's; it steers by both
        self.trunk = np.array([b for b, i in enumerate(bodies) if (i in {carrier[j] for j in parts.trunk} if parts else s.bones[i].name in TRUNK)])
        self.chest, self.head = (parts.chest, parts.head) if parts else (s.index["UpperChest"], s.index["Head"])
        self.waist, self.neck = (parts.waist, parts.neck) if parts else ([k for name in names for k in s.pins_of[s.index[name]]] for names in (WAIST, NECK))
        self.hips = parts.hips if parts else [s.pins_of[s.index[f"UpperLeg.{side}"]] for side in "LR"]
        self.balance = "whole"                            # "ankles": no effort from the trunk and head; "intent": righting.py's solve; "reflex": the network taught by it
        self.unasked = 0.                                           # effort nobody meant, for practice
        self.nerve, self.reflex, self.diary = 0, None, None     # samples from feeling to acting; the network; what it felt and was taught
        self.held = [k for k in range(len(s.pins)) if not s.pins[k].stage.simulated]
        self.contact_n = np.zeros(len(bone))
        self.contacts, self.support_n = 0, 0.
        self.torque = np.zeros(n)
        self._lay_out()
        self.skeleton_body = [body_of[carrier[i]] for i in self.pin_bone]     # the body each pin turns
        self.tick = (native.Tick(self.plan, self.constants, len(self.bodies), len(bone)) if tensors == "compiled"
                     else lambda *a: law.tick(self.xp, self.plan, self.constants, *a))

    def _lay_out(self):
        """The law's fixed arrays: pins sorted into levels, each after the pin that carries it."""
        s, xp, n = self.skeleton, self.xp, len(self.pins)
        column = {k: c for c, k in enumerate(self.pins)}
        last = []                                  # each bone's last simulated pin at or above it, -1 the hips
        before, offset, depth = np.full(n, -1), np.zeros((n, 3)), np.zeros(n, int)
        for i, p in enumerate(s.parent):
            carried = -1 if p < 0 else last[p]
            for k in s.pins_of[i]:
                if k in column:
                    c = column[k]
                    start = s.heads[0] if carried < 0 else s.heads[self.pin_bone[carried]]
                    before[c], offset[c], depth[c] = carried, s.heads[i]-start, 0 if carried < 0 else depth[carried]+1
                    carried = c
            last.append(carried)
        # the law reads pins in level order, so the solver keeps them in that order too
        order = sorted(range(n), key=lambda c: depth[c])
        place = np.argsort(order)
        self.pins = [self.pins[c] for c in order]
        self.pin_bone, self.carries = self.pin_bone[order], self.carries[:, order]
        before = np.array([-1 if before[c] < 0 else place[before[c]] for c in order])
        offset, depth = offset[order], depth[order]
        levels = [(xp.index(np.flatnonzero(depth == d)), xp.index(before[depth == d]+1)) for d in range(depth.max()+1)]
        on = np.array([0 if last[i] < 0 else place[last[i]]+1 for i in self.bodies])
        self.plan = {"pins": n, "before": before+1, "levels": levels, "body": xp.index(on), "contact": xp.index(on[self.contact_body])}
        stages, drives = [s.pins[k].stage for k in self.pins], [s.pins[k].drive for k in self.pins]
        peak = np.array([d.output_peak_torque_nm for d in drives])
        self.constants = {name: xp.array(value) for name, value in {
            "axis": [stage.axis for stage in stages], "offset": offset, "com": self.com, "tensor": self.tensor,
            "mass": self.mass, "carries": self.carries, "touch": self.contact_at, "touch_radius": self.contact_radius,
            "touch_carries": self.carries[self.contact_body], "lower": s.lower[self.pins], "upper": s.upper[self.pins],
            "peak": peak, "top_speed": np.radians([d.output_rate_deg_s for d in drives]),
            "rotor": [d.reflected_inertia_kg_m2 for d in drives], "drag": [d.bearing_drag_nm_s_rad for d in drives],
            "stiffness": STIFFNESS_PER_NM*peak, "damping": DAMPING_PER_NM*self.beat*peak, "stop": STOP_STIFFNESS_PER_NM*peak,
            "eye": np.eye(3), "identity": np.eye(6+n), "zero": np.zeros(3), "up": [0., 1., 0.], "friction": FRICTION, "heavy": self.heavy, "tall": self.tall}.items()}

    def place(self, angles, root=None, turn=None):
        """Set down at rest in a pose: the start of a run, never a step of one."""
        s = self.skeleton
        self.angles = np.clip(np.asarray(angles, float), s.lower, s.upper)
        self.setpoint, self.target = self.angles.copy(), self.angles.copy()
        self.root = s.heads[0].copy() if root is None else np.array(root, float)
        self.turn = np.eye(3) if turn is None else np.array(turn, float)
        self.velocity[:] = 0
        self.trim, self.sway, self._due, self._com = np.zeros(len(s.pins)), np.zeros(len(s.pins)), 0., None
        self._lean, self._drift, self._intent, self._senses, self._nerves = {}, np.zeros(3), None, None, []
        self._landed = np.zeros(len(self.pins))                     # the effort now in the drives
        self._plan_stance()

    def request(self, angles):
        """Ask the drives for a pose. They slew to it at the rate their motors have."""
        self.target = np.clip(np.asarray(angles, float), self.skeleton.lower, self.skeleton.upper)
        self._plan_stance()

    def _soles(self, rotations, positions):
        return [positions[i] + rotations[i] @ (sole-self.skeleton.heads[i]) for (i, *_), sole in zip(self.feet, self._sole)]

    def _plan_stance(self):
        """Which feet the asked pose stands on, and where its weight belongs from them, in the hips' heading."""
        s = self.skeleton
        rotations, positions = s.forward(self.target, self.root, self.turn)
        soles = self._soles(rotations, positions)
        self.standing = [k for k, at in enumerate(soles) if at[1] < min(x[1] for x in soles)+.03*self.tall]
        weight = self._weight(rotations, positions)
        away = weight-np.mean([soles[k] for k in self.standing], 0)
        level = self._heading(self.turn).T
        self.stance = level @ away
        # what the asked pose itself looks like: its own lever and how trunk and head are borne are no error
        self.lever_asked = level @ (weight-self._center(rotations, positions))
        self.bearing = {i: level @ rotations[i] for i in (self.chest, self.head)}

    def goal(self, rotations, positions):
        """Where the asked pose wants its weight, from the feet it stands on (m)."""
        soles = self._soles(rotations, positions)
        return np.mean([soles[k] for k in self.standing], 0) + self._heading(self.turn) @ self.stance

    @staticmethod
    def _heading(turn):
        yaw = math.atan2(turn[0, 2], turn[2, 2])
        return axis_rotation((0, 1, 0), yaw)

    def _steer(self, dt):
        """Correct the setpoints: trim out the drives' sag under load, and lean on the ankles against sway."""
        s, pins = self.skeleton, self.pins
        slack = self.setpoint-self.angles
        self.trim[pins] = np.clip(self.trim[pins]+TRIM_RATE/self.beat*dt*slack[pins], -TRIM_MOST, TRIM_MOST)
        rotations, positions = s.forward(self.angles, self.root, self.turn)
        weight = self._weight(rotations, positions)
        drift = np.zeros(3) if self._com is None else (weight-self._com)/dt
        self._com = weight
        self.sway[:] = 0
        carried = [self.contact_n[row].sum() for *_, row in self.feet]
        if not self.powered or sum(carried) < .6*self.contact_n.sum() or sum(carried) < self.felt:
            return
        if self.balance in ("intent", "reflex"):
            self._intend(rotations, positions, weight, drift, dt)
            return
        if self.balance == "whole":
            self._bear(rotations, positions, weight, drift, dt)
        soles = self._soles(rotations, positions)
        goal = self.goal(rotations, positions)
        off = (weight-goal+SWAY_LEAD_S*self.beat*drift)/max(weight[1]-min(x[1] for x in soles), .3*self.tall)
        for k in self.standing:
            i, x, z, _ = self.feet[k]
            if x is None:
                continue
            self.sway[x] = np.clip(SWAY_GAIN*off@rotations[i][:, 2], -SWAY_MOST, SWAY_MOST)
            self.sway[z] = np.clip(-SWAY_GAIN*off@rotations[i][:, 0], -SWAY_MOST, SWAY_MOST)

    def _intend(self, rotations, positions, weight, drift, dt):
        """The intentional controller: every pin's debt to the weight and its lever solved, the head and trunk
        righted, and what the joints shake with cancelled."""
        from . import reflex, resonance, righting
        if self._intent is None:
            self._intent = righting.Righting(self), (resonance.Canceller if self.balance == "reflex" else resonance.Settler)(self, 1/dt)
            self.reflex = self.reflex or (reflex.Reflex(self) if self.balance == "reflex" else None)
        solve, cancel = self._intent
        self.trim[:] = 0                                            # the solve owes the load; nothing is left to creep
        self._bear(rotations, positions, weight, drift, dt)
        cancel.lead = 1+self.nerve
        shake = cancel.watch(rotations, positions)
        learned = self.balance == "reflex"
        if not learned or self.diary is not None:
            upright, held = self.sway[self.pins].copy(), solve.effort(rotations, positions, weight, self._drift)
            effort = np.clip((PROMPT if self.nerve else 1.)*upright+held, -EFFORT_MOST, EFFORT_MOST)
            allow = np.array([0. if i == 0 else cancel.rms[i-1]/(cancel.rms[i-1]+resonance.LEAST) for i in self.skeleton_body])
        if learned or self.diary is not None:
            if self._senses is None:
                self._senses = reflex.Senses(self)
            felt = self._senses.feel(rotations, positions, weight, shake, self._nerves[-self.nerve:] if self.nerve else [], self._landed)
        if self.diary is not None:
            self.diary.append((felt, np.stack([effort/reflex.UNIT, allow], 1)))
        if learned:
            effort, allow = self.reflex(felt)
        elif self.nerve:                                            # felt late, a strong righting only rings
            effort = np.clip(LATE*upright+held, -EFFORT_MOST, EFFORT_MOST)
        self._nerves.append(np.clip(effort+(allow*shake if learned else shake)+self.unasked, -EFFORT_MOST, EFFORT_MOST))
        if len(self._nerves) > self.nerve:                          # what was felt `nerve` samples ago is acted on now
            self._landed = self._nerves.pop(0)
            self.sway[self.pins] = self._landed

    def _bear(self, rotations, positions, weight, drift, dt):
        """The effort of orientation: trunk and head righted to the world, and the weight's lever answered.

        The centre of mass hangs off the body's centre by a lever. Hips and waist make the couple that lever
        would need, so the weight bears on the feet as if it were elsewhere: at `illusory`.
        """
        s = self.skeleton
        axes = s.pin_axes(self.angles, rotations)
        level = self._heading(self.turn)
        off = {}
        for i, asked in self.bearing.items():
            now = turned(level @ asked @ rotations[i].T)            # the turn that would right it
            before, rate = self._lean.get(i, (now, np.zeros(3)))
            rate = rate+min(1., dt/FEEL_S/self.beat)*((now-before)/dt-rate)
            self._lean[i] = now, rate
            off[i] = beyond(now+UPRIGHT_LEAD_S*self.beat*rate, EASE_RAD)
        lever = weight-self._center(rotations, positions)-level @ self.lever_asked
        self._drift = self._drift*(1-min(1., dt/FEEL_S/self.beat))+min(1., dt/FEEL_S/self.beat)*drift
        lever = beyond((lever+LEVER_LEAD_S*self.beat*self._drift)*[1., 0., 1.], EASE_M*self.tall)
        height = max(weight[1]-min(x[1] for x in positions), .3*self.tall)
        # leaning the trunk after the falling weight pushes the ground the other way: the hips' share of balance
        answer = UPRIGHT_GAIN*off[self.chest]+LEVER_GAIN*np.cross([0., 1., 0.], lever)/height
        for k in self.waist:
            self.sway[k] = .5*axes[k] @ answer
        for foot in self.standing:                                  # the leg stands, so its hip turns the trunk back to front
            for k in self.hips[foot]:
                self.sway[k] = -.5*axes[k] @ answer
        for k in self.neck:
            self.sway[k] = HEAD_GAIN*axes[k] @ off[self.head]/2
        self.sway[:] = np.clip(self.sway, -EFFORT_MOST, EFFORT_MOST)

    def center(self):
        """The body's own centre, the trunk's: what the person turns and rights themself about."""
        return self._center(*self.skeleton.forward(self.angles, self.root, self.turn))

    def _center(self, r, x):
        b = self.trunk
        at = x[self.bodies[b]]+np.einsum("bij,bj->bi", r[self.bodies[b]], self.com[b])
        return (self.mass[b, None]*at).sum(0)/self.mass[b].sum()

    def lever(self):
        """From the body's centre to its centre of mass (m)."""
        return self.center_of_mass()-self.center()

    def illusory(self):
        """Where the weight acts as if it were: over the centre of what the ground bears, at the weight's own height.

        At rest it is the centre of mass. Effort moves it off, and the difference is what steers the body.
        """
        if self.support_n < self.felt:
            return self.center_of_mass()
        rotations, positions = self.skeleton.forward(self.angles, self.root, self.turn)
        i = self.bodies[self.contact_body]
        at = positions[i]+np.einsum("cij,cj->ci", rotations[i], self.contact_at)
        point = (self.contact_n[:, None]*at).sum(0)/self.contact_n.sum()
        return np.array([point[0], self._weight(rotations, positions)[1], point[2]])

    def center_of_mass(self):
        return self._weight(*self.skeleton.forward(self.angles, self.root, self.turn))

    def _weight(self, r, x):
        at = x[self.bodies] + np.einsum("bij,bj->bi", r[self.bodies], self.com)
        return (self.mass[:, None]*at).sum(0)/self.mass.sum()

    def step(self, dt, substeps=1):
        """`dt` seconds, in steps no longer than one sample of the controller."""
        substeps = max(int(substeps), math.ceil(dt/self.sample-1e-9))
        for _ in range(int(substeps)):
            self._substep(dt/substeps)

    def _substep(self, dt):
        s, xp = self.skeleton, self.xp
        self._due -= dt
        if self._due <= 1e-12:
            self._steer(self.sample)
            self._due += max(self.sample, dt)
        slew = s.rate * dt * .8
        self.setpoint += np.clip(self.target-self.setpoint, -slew, slew)
        out = self.tick(xp.array(self.angles[self.pins]), xp.array(self.root), xp.array(self.turn), xp.array(self.velocity), xp.array((self.setpoint+self.trim+self.sway)[self.pins]),
                       1. if self.powered else 0., self._surfaces(), dt)
        self.velocity, self.root = xp.host(out["velocity"]).copy(), xp.host(out["hips"]).copy()
        self.angles[self.pins], self.torque = xp.host(out["q"]), xp.host(out["torque"])
        self.contact_n = xp.host(out["contact_n"])
        self.support_n, self.contacts = float(self.contact_n.sum()), int((self.contact_n > self.felt).sum())
        speed = np.linalg.norm(self.velocity[3:6])
        if speed > 1e-12:
            u, _, vt = np.linalg.svd(axis_rotation(self.velocity[3:6]/speed, speed*dt) @ self.turn)
            self.turn = u @ vt
        # drives outside the simulation (fingers, eyes) track their setpoint
        self.angles[self.held] = self.setpoint[self.held]

    def _surfaces(self):
        rows = np.clip([[f.height, *f.x, *f.z] for f in self.surfaces], -1e6, 1e6)
        return {name: self.xp.array(rows[:, c]) for c, name in enumerate(("height", "x0", "x1", "z0", "z1"))}

    def energy(self):
        """Kinetic and potential energy of the segments (J)."""
        s = self.skeleton
        rotations, positions = s.forward(self.angles, self.root, self.turn)
        axes = s.pin_axes(self.angles, rotations)[self.pins]
        total = 0.
        for b, i in enumerate(self.bodies):
            com = positions[i] + rotations[i] @ self.com[b]
            w, v = self.velocity[3:6].copy(), self.velocity[:3] + np.cross(self.velocity[3:6], com-self.root)
            for k in np.flatnonzero(self.carries[b]):
                turned = axes[k]*self.velocity[6+k]
                w, v = w+turned, v + np.cross(turned, com-positions[self.pin_bone[k]])
            inertia = rotations[i] @ self.tensor[b] @ rotations[i].T
            total += .5*self.mass[b]*v@v + .5*w@inertia@w - self.mass[b]*(GRAVITY@com)
        return float(total)
