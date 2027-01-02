"""The agility drone's game plant, between the fitted pilot and the level's poses."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

import avatar_drone
import drone_autopilot
from src.common.dt_system.dt_controller import STController, Targets, step_with_dt_control_used
from src.common.dt_system.dt_scaler import Metrics


# Game flight settings. Tank contents and consumption are fractions in the course.
GRAVITY = 2.8
THRUST_PER_ACTUATOR = 3.4
NOZZLE_LIMIT = .25
NOZZLE_RATE = 1.8
VALVE_OPEN_RATE = 3.8
VALVE_CLOSE_RATE = 6.0
MAX_SPEED = 3.0
MAX_STEP = 1 / 90
MAX_TICK = 1 / 15
GATE_LEAD = 0.68
ARRIVAL_RADIUS = 0.18
INITIAL_CHARGE = 0.8
FUEL_TUNING = [(1.00, .008), (1.15, .010), (.84, .006), (.93, .007)]
UP = np.array((0., 1., 0.))


def row_inputs(gate_count):
    """The authored course fixes the width of the row's gate record field."""
    return {
        "branch_v": 1, "elapsed": 1, "origin": 3, "course": 8 * gate_count,
        "run": 1, "hold": 1, "reset": 1, "hatch": 1, "legs": 1, "collect": 1, "fuel": 1,
        "pilot_demand": 3, "pilot_raw": 3, "pilot_integrated": 3, "stored_charge": 1,
    }


def _output_widths():
    thrusters, servos = drone_autopilot.equipment()
    outlets = len(thrusters)
    return {
        "position": 3, "velocity": 3, "target": 3, "interval": 1, "armed": 1,
        "poses": 16 * (2 + drone_autopilot.STRUTS + len(servos)),
        "throttle": outlets, "flow": outlets, "load": outlets, "vector_x": outlets,
        "vector_z": outlets, "ignition": outlets, "fuel_source": outlets,
        "tank_level": drone_autopilot.TANKS, "camera_feed": drone_autopilot.CAMERAS,
        "landing_strut": drone_autopilot.STRUTS, "arm_servo": len(servos),
        "voltage": 1, "current": 1, "hose_motor": 1, "raw": 3, "integrated": 3,
        "gate": 1, "passed": 1, "elapsed_run": 1, "finished": 1, "battery_charge": 1, "mains_current": 1,
    }


ROW_OUTPUTS = _output_widths()


def pose_groups():
    """Exact mesh suffixes, in the order of the published pose packet.

    An empty first group denotes the remaining hull mesh. A joint's passive
    companions ride the same pose, which keeps the rails and jaws together.
    """
    from drone_course_parts import HATCH_PARTS, LANDING_PARTS

    companions = {
        "upper_outer": ("upper_inner", "elbow_pin"),
        "forearm": ("tendon", "wrist"),
        "jaw_upper_base": ("jaw_upper_tip",),
        "jaw_lower_base": ("jaw_lower_tip",),
    }
    _, servos = drone_autopilot.equipment()
    joints = []
    for name in servos:
        _, side, part = name.split("_", 2)
        joints.append((name, *(f"grasper_{side}_{p}" for p in companions[part])))
    return ((), tuple(HATCH_PARTS), *map(tuple, LANDING_PARTS), *joints)


@lru_cache(maxsize=1)
def _actuators():
    thrusters, servos = drone_autopilot.equipment()
    if len(FUEL_TUNING) != len(drone_autopilot.FUEL_MODES):
        raise ValueError("Each declared game fuel mode needs volume and thrust settings")
    parts = {p.identity.rsplit(".", 1)[-1]: p for p in avatar_drone.drone(hover_y=0.).parts}
    axes = np.asarray([axis for _, axis in thrusters], dtype=np.float64).T
    joints = {}
    for name in servos:
        p = parts[name]
        joint = p.attributes["joint"]
        pivot = np.asarray(p.position) + joint["origin_offset"]
        joints[name] = (pivot, joint["axis"], joint["limit_deg"])
    clearance = avatar_drone.RADIUS
    for p in parts.values():
        if p.part_role.startswith("grasper") and "box_axes" in p.attributes:
            axes_y = np.abs(np.asarray(p.attributes["box_axes"])[:, 1])
            clearance = max(clearance, float(axes_y @ p.half_extent_m - p.position[1]))
    return axes, joints, clearance


def _rotation(axis, angle):
    x, y, z = axis
    cross = np.array(((0., -z, y), (z, 0., -x), (-y, x, 0.)))
    cosine, sine = math.cos(angle), math.sin(angle)
    return cosine * np.eye(3) + sine * cross + (1. - cosine) * np.outer(axis, axis)


def _matrix(rotation, at):
    matrix = np.eye(4)
    matrix[:3, :3], matrix[:3, 3] = rotation, at
    return matrix


def _hinge(pivot, axis, degrees):
    rotation = _rotation(axis, math.radians(degrees))
    return _matrix(rotation, pivot - rotation @ pivot)


def _approach(value, target, amount):
    return value + np.clip(target - value, -amount, amount)


def _unit_limit(vec, limit):
    length = np.linalg.norm(vec)
    if length > limit:
        return vec * (limit / length)
    return vec


def _array(value):
    if isinstance(value, (bytes, bytearray, memoryview)):
        return np.frombuffer(value, dtype="<f8")
    return np.asarray(value, dtype=np.float64).ravel()


def _vector(value, count):
    array = _array(value)
    if array.size != count or not np.isfinite(array).all():
        raise ValueError(f"A flight vector needs {count} finite values")
    return array


def _scalar(value):
    return float(_vector(value, 1)[0])


def _packet(values):
    return np.ascontiguousarray(values, dtype="<f8").tobytes()


class _Flight:
    def __init__(self, origin, course):
        from drone_course_parts import FINISH, LAUNCH_PAD_Y, START

        widths = course[:, 6:]
        if not len(course) or np.any(widths <= avatar_drone.RADIUS):
            raise ValueError("The course needs a clear opening for each gate")
        self.normal = course[:, 3:6].copy()
        length = np.linalg.norm(self.normal, axis=1)
        if np.any(length <= 0.) or np.any(abs(self.normal[:, 1]) > 1.e-6):
            raise ValueError("Each upright gate needs a horizontal approach normal")
        self.normal /= length[:, None]
        self.right = np.cross(np.broadcast_to(UP, self.normal.shape), self.normal)
        self.centres, self.widths = course[:, :3].copy(), widths.copy()
        self.origin = origin.copy()
        self.room = origin - np.asarray(START)
        self.finish = self.room + FINISH
        self.launch = self.room + (START[0], LAUNCH_PAD_Y, START[2])
        self.axes, self.joints, self.neutral_clearance = _actuators()
        self.targets = Targets(cfl=.5, div_max=1., mass_max=1.)
        self.previous = np.zeros(7, dtype=bool)
        self.reset()

    def reset(self):
        self.position = self.origin.copy()
        self.velocity = np.zeros(3)
        self.target = self.origin.copy()
        self.yaw = self.pitch = self.roll = 0.
        self.gate = 0
        self.crossing = self.running = self.finished = False
        self.elapsed_run = 0.
        self.hatch = self.legs = self.collect = False
        self.hatch_amount = self.leg_amount = self.grip_amount = 0.
        self.fuel_mode = 0
        self.tanks = np.ones(drone_autopilot.TANKS)
        self.nozzle_angles = np.zeros((2, self.axes.shape[1]))
        self.valves = np.zeros(self.axes.shape[1])
        self.feed = (-1, 0)
        self.flow = np.zeros(self.axes.shape[1])
        self.ignition = np.zeros(self.axes.shape[1])
        self.fuel_source = np.zeros(self.axes.shape[1])
        self.controller = STController()
        self.next_step = MAX_STEP

    def _controls(self, commands, powered):
        levels = commands > .5
        pulses = levels & ~self.previous
        self.previous = levels
        if not powered:
            self.running = False
            self.target = self.position.copy()
            return
        run, hold, reset, hatch, legs, collect, fuel = pulses
        if reset:
            self.reset()
            return True
        if hold:
            self.running = False
            self.target = self.position.copy()
        elif run and not self.finished:
            self.running = True
        if hatch:
            self.hatch = not self.hatch
        if legs:
            self.legs = not self.legs
        if collect:
            self.collect = not self.collect
        if fuel:
            self.fuel_mode = (self.fuel_mode + 1) % len(drone_autopilot.FUEL_MODES)
        return False

    def _plan(self):
        if not self.running:
            if self.legs and not self.finished and self._over(self.launch):
                self.target = self.launch + UP * self._ride_height()
            return
        if self.gate == len(self.centres):
            self.legs = True
            descent = np.linalg.norm((self.finish - self.position)[[0, 2]]) < .24
            self.target = self.finish + UP * (self._ride_height() if descent else self.origin[1] - self.room[1])
            if descent and self.leg_amount >= .95 and np.linalg.norm(self.target - self.position) < .055:
                self.finished, self.running = True, False
            return
        centre, normal = self.centres[self.gate], self.normal[self.gate]
        if not self.crossing:
            self.target = centre - GATE_LEAD * normal
            self.crossing = np.linalg.norm(self.target - self.position) <= ARRIVAL_RADIUS
        if self.crossing:
            self.target = centre + GATE_LEAD * normal

    def _cross(self, before):
        if not (self.running and self.crossing):
            return
        centre, normal = self.centres[self.gate], self.normal[self.gate]
        start, final = (before - centre) @ normal, (self.position - centre) @ normal
        if not start < 0. <= final:
            return
        hit = before + (self.position - before) * (-start / (final - start)) - centre
        if np.any(np.abs((hit @ self.right[self.gate], hit[1])) > self.widths[self.gate] - avatar_drone.RADIUS):
            self.crossing = False
            return
        self.gate += 1
        self.crossing = False

    def _over(self, pad):
        return np.linalg.norm((pad - self.position)[[0, 2]]) < .48

    def _ride_height(self):
        from drone_course_parts import LANDING_AXES, LANDING_RETRACTED_BOTTOM, LANDING_STROKE

        # Below the center is the original forearm/jaw envelope. Each extended
        # pad's bottom adds its installed stroke along a negative Y component.
        return max(self.neutral_clearance,
                   -LANDING_RETRACTED_BOTTOM + abs(LANDING_AXES[0][1]) * LANDING_STROKE * self.leg_amount)

    def _ground(self):
        deck = self.launch[1] if self._over(self.launch) else self.room[1]
        if self._over(self.finish):
            deck = self.finish[1]
        return deck + self._ride_height()

    def _orientation(self):
        return (_rotation(UP, self.yaw) @ _rotation((1., 0., 0.), self.pitch)
                @ _rotation((0., 0., 1.), self.roll))

    def _nozzle_axes(self):
        """Rotate the fitted rest directions about each local gimbal axis."""
        x, y, z = self.axes
        cx, cz = np.cos(self.nozzle_angles)
        sx, sz = np.sin(self.nozzle_angles)
        tilted_y = cx * y - sx * z
        return np.array((cz * x - sz * tilted_y, sz * x + cz * tilted_y, sx * y + cx * z))

    def _propulsion(self, desired, orientation, powered, armed, duration):
        if powered:
            aim = np.zeros_like(self.nozzle_angles)
            length = np.linalg.norm(desired)
            if armed and length > 0.:
                turn = np.cross(self.axes.T, desired / length)
                aim = np.clip(.35 * turn[:, (0, 2)].T, -NOZZLE_LIMIT, NOZZLE_LIMIT)
            self.nozzle_angles = _approach(self.nozzle_angles, aim, NOZZLE_RATE * duration)
        axes = self._nozzle_axes()

        ready = np.flatnonzero(self.tanks > 0.)
        wanted = (int(ready[0]) if ready.size else -1, self.fuel_mode)
        # Isolate the old line as the cartridge selector changes. A source
        # cannot come into circuit until the old metering valves close.
        tank, mode = self.feed
        if not self.valves.any():
            self.feed = tank, mode = wanted
        pressure, consumption = FUEL_TUNING[mode]
        thrust = pressure * THRUST_PER_ACTUATOR
        requested = np.zeros_like(self.valves)
        if armed and tank >= 0 and self.feed == wanted:
            rate = .92 / np.linalg.norm(axes, ord=2) ** 2
            aim = desired / thrust
            requested = self.valves.copy()
            for _ in range(24):
                requested = np.clip(requested + rate * (axes.T @ (aim - axes @ requested)), 0., 1.)
        travel = np.clip(requested - self.valves, -VALVE_CLOSE_RATE * duration, VALVE_OPEN_RATE * duration)
        metered = self.valves + .5 * travel
        self.valves += travel
        self.flow.fill(0.)
        self.ignition.fill(0.)
        self.fuel_source.fill(0.)
        applied = -GRAVITY * UP
        if powered and tank >= 0:
            flow = consumption * metered
            using = float(np.sum(flow)) * duration
            if using > 0.:
                supply = min(self.tanks[tank], using)
                self.tanks[tank] -= supply
                fraction = supply / using
                self.flow = flow * fraction
                self.ignition = (self.flow > 0.).astype(np.float64)
                self.fuel_source = self.ignition * float(1 + mode + len(drone_autopilot.FUEL_MODES) * tank)
                applied = orientation @ (thrust * (axes @ (metered * fraction))) - GRAVITY * UP
        return applied

    def _poses(self):
        from drone_course_parts import HATCH_AXIS, HATCH_HINGE, HATCH_OPEN_DEG, LANDING_AXES, LANDING_STROKE

        flight = _matrix(self._orientation(), self.position)
        built = _matrix(np.eye(3), -self.origin)
        local = [np.eye(4), _hinge(np.asarray(HATCH_HINGE), HATCH_AXIS, HATCH_OPEN_DEG * self.hatch_amount)]
        local.extend(_matrix(np.eye(3), np.asarray(axis) * (LANDING_STROKE * self.leg_amount)) for axis in LANDING_AXES)
        transforms, angles = {}, []
        for name, (pivot, axis, limits) in self.joints.items():
            _, side, part = name.split("_", 2)
            grip = self.grip_amount
            if part == "upper_outer":
                angle, upstream = limits[0] * .42 * grip, np.eye(4)
            elif part == "forearm":
                angle = limits[1] * .43 * grip
                upstream = transforms[f"grasper_{side}_upper_outer"]
            else:
                angle = (limits[1] if part == "jaw_upper_base" else limits[0]) * grip
                upstream = transforms[f"grasper_{side}_forearm"]
            transforms[name] = upstream @ _hinge(pivot, axis, angle)
            local.append(transforms[name])
            angles.append(angle)
        return np.asarray([(flight @ pose @ built).T.ravel() for pose in local]), angles

    def _power(self, spec, mains, plugged, stored, duration, work_w):
        capacity_wh, nominal_v, max_charge_a = spec
        bus = nominal_v if plugged or stored > 0. else 0.
        charging_w = 0.
        if plugged and duration > 0.:
            charging_w = min(nominal_v * max_charge_a, (1. - stored) * capacity_wh * 3600 / duration)
        battery_w = charging_w if plugged else -work_w if bus else 0.
        next_charge = float(np.clip(stored + battery_w * duration / (3600 * capacity_wh), 0., 1.))
        return bus, work_w / bus if bus else 0., next_charge, (work_w + charging_w) / mains if plugged else 0.

    def step(self, mains, elapsed, commands, demand, raw, integrated, charge):
        from drone_course_parts import battery_spec

        spec = battery_spec()
        _, nominal_v, _ = spec
        docked = (self.leg_amount >= .8 and self._over(self.launch)
                  and abs(self.position[1] - self._ground()) < .07 and np.linalg.norm(self.velocity) < .25)
        plugged = docked and mains >= nominal_v * .9
        powered = plugged or charge > 0.
        if self._controls(commands, powered):
            demand = np.zeros(3)
        self._plan()
        step = min(elapsed, MAX_TICK)
        local = self._orientation()
        fuel_live = bool(np.any(self.tanks > 0.))
        ground = self._ground()
        taking_off = self.running or max(self.position[1], self.target[1]) > ground + .04
        armed = bool(powered and fuel_live and taking_off)
        desired = local.T @ (_unit_limit(demand, 4.4) + GRAVITY * UP)
        acceleration = -GRAVITY * UP
        nozzle_before = self.nozzle_angles.copy()
        valves_before = self.valves.copy()
        delivered = np.zeros_like(self.flow)
        interval = 0.
        if step > 0.:
            before = self.position.copy()

            def advance(_state, duration):
                nonlocal acceleration
                parts = max(1, math.ceil(duration / self.next_step))
                span = duration / parts
                for _ in range(parts):
                    acceleration = self._propulsion(desired, local, powered, armed, span)
                    delivered[:] += self.flow * span
                    self.velocity = _unit_limit(self.velocity + span * (acceleration - .45 * self.velocity), MAX_SPEED)
                    self.position += span * self.velocity
                    floor = self._ground()
                    if self.position[1] < floor:
                        self.position[1] = floor
                        self.velocity[1] = max(0., self.velocity[1])
                return True, Metrics(max_vel=float(np.linalg.norm(self.velocity)), max_flux=float(np.sum(delivered)) / duration,
                                     div_inf=0., mass_err=0., dt_limit=MAX_STEP, advanced_dt=duration)

            _, suggested, interval = step_with_dt_control_used(
                None, step, avatar_drone.RADIUS, self.targets, self.controller, advance, rollback=False)
            self.next_step = float(np.clip(suggested, MAX_STEP / 4, MAX_STEP))
            if self.running and armed:
                self.elapsed_run += interval
                self._cross(before)
        self._plan()
        if powered:
            turn = self.target - self.position
            if np.linalg.norm(turn[[0, 2]]) > .14:
                heading = math.atan2(turn[0], turn[2])
                change = (heading - self.yaw + math.pi) % math.tau - math.pi
                self.yaw += float(np.clip(change, -2.4 * interval, 2.4 * interval))
            lean = local.T @ acceleration
            self.pitch = float(_approach(self.pitch, np.clip(lean[2] * .04, -.18, .18), interval))
            self.roll = float(_approach(self.roll, np.clip(-lean[0] * .04, -.18, .18), interval))
            self.hatch_amount = float(_approach(self.hatch_amount, float(self.hatch), 1.4 * interval))
            self.leg_amount = float(_approach(self.leg_amount, float(self.legs), 1.6 * interval))
            self.grip_amount = float(_approach(self.grip_amount, float(self.collect), 2.2 * interval))
        poses, servos = self._poses()
        hose = float(powered and self.collect and self.hatch_amount > .85)
        motion = 0.
        if interval > 0.:
            motion = (np.mean(abs(self.nozzle_angles - nozzle_before)) + np.mean(abs(self.valves - valves_before))) / interval
        work = (7.5 + 2.4 * np.sum(self.valves) + motion + 3.0 * hose + 4.0 * self.grip_amount
                + 2.0 * abs(float(self.hatch) - self.hatch_amount) + 2.0 * abs(float(self.legs) - self.leg_amount))
        bus, current, next_charge, mains_current = self._power(spec, mains, plugged, charge, interval, work)
        # The physical socket exposes these six contacts for cameras. The
        # course carrier has no camera capture wired to the current row.
        camera = np.zeros(drone_autopilot.CAMERAS)
        flow = delivered / interval if interval > 0. else self.flow
        return (_packet(self.position), _packet(self.velocity), _packet(self.target), float(interval), float(armed),
                _packet(poses), _packet(self.valves), _packet(flow), _packet(self.valves * bus),
                _packet(self.nozzle_angles[0]), _packet(self.nozzle_angles[1]),
                _packet(self.ignition), _packet(self.fuel_source), _packet(self.tanks), _packet(camera),
                _packet(np.full(drone_autopilot.STRUTS, self.leg_amount)), _packet(servos),
                bus, current, hose, _packet(raw), _packet(integrated), float(self.gate + 1 if self.gate < len(self.centres) else 0),
                float(self.gate), self.elapsed_run, float(self.finished), next_charge, mains_current)


_FLIGHTS = {}


def dt_step(branch_v, elapsed, origin, course, run, hold, reset, hatch, legs, collect, fuel,
            pilot_demand, pilot_raw, pilot_integrated, stored_charge):
    """Row entry point. Keep charge in the supplied graph field between turns."""
    start = _vector(origin, 3)
    gates = _array(course).reshape(-1, 8)
    if not np.isfinite(gates).all():
        raise ValueError("Each authored gate needs finite geometry")
    key = (tuple(start), gates.tobytes())
    flight = _FLIGHTS.get(key)
    if flight is None:
        flight = _FLIGHTS[key] = _Flight(start, gates)
    commands = np.array([_scalar(v) for v in (run, hold, reset, hatch, legs, collect, fuel)])
    return flight.step(_scalar(branch_v), max(0., _scalar(elapsed)), commands, _vector(pilot_demand, 3),
                       _vector(pilot_raw, 3), _vector(pilot_integrated, 3),
                       float(np.clip(_scalar(stored_charge), 0., 1.)))
