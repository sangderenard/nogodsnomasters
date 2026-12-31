"""One in-game vectoring pack with two rotary servos and rigid pushrods."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import isfinite

import numpy as np
from scipy.spatial.transform import Rotation

from automation import POT_GEARBOX, POT_MOTOR
from avatar_drone import _nozzle
from connector_bin import _box, _lathe, _tube
from light_table_parts import _contact, _machine, _port, gimbal_mount
from machines import MachineLine


IDENTITY = "drone-thruster-pack"
X, Y, Z = np.eye(3)
FRAME = np.eye(3)
TRAVEL_DEG = 18.0
SEAT = .019
YOKE_RADIUS = .029
OUTER_PIN = .037
INNER_PIN = .031
LEVER = .012
ROD_SPAN = .028


@dataclass(frozen=True)
class Axis:
    name: str
    rotation: np.ndarray
    output: np.ndarray
    motor: np.ndarray


AXES = (
    Axis("pitch", X, OUTER_PIN * X, OUTER_PIN * X - ROD_SPAN * Y),
    Axis("yaw", Y, INNER_PIN * Y, INNER_PIN * Y - ROD_SPAN * X),
)


def _motor(name):
    """Use the rotary actuator already defined for the Machine Sim gimbal."""
    reference = next(part.actuator for part in gimbal_mount().parts if part.actuator is not None)
    return replace(reference, identity=name)


def _turn(axis, degrees):
    return Rotation.from_rotvec(np.radians(degrees) * axis).as_matrix()


def _pose(pitch, yaw):
    for value in (pitch, yaw):
        if not isfinite(value) or abs(value) > TRAVEL_DEG:
            raise ValueError(f"Vectoring travel is ±{TRAVEL_DEG:g} degrees on each axis")
    return _turn(X, pitch), _turn(Y, yaw)


def linkage(pitch=0., yaw=0.):
    """World-space pin centers for the two parallelogram links."""
    pitch_turn, yaw_turn = _pose(pitch, yaw)
    pairs = ((FRAME, pitch_turn), (pitch_turn, yaw_turn))
    return {
        axis.name: (carrier @ (axis.motor + turn @ (LEVER * Z)),
                    carrier @ (axis.output + turn @ (LEVER * Z)))
        for axis, (carrier, turn) in zip(AXES, pairs, strict=True)
    }


def thrust_direction(pitch=0., yaw=0.):
    """The in-game force direction defined by the moving nozzle's axis."""
    outer, inner = _pose(pitch, yaw)
    return -(outer @ inner @ Z)


def _joint(part, pivot, axis, action, parent=None):
    joint = {"type": "revolute", "axis": list(axis),
             "origin_offset": (pivot - part.position).tolist(),
             "limit_deg": [-TRAVEL_DEG, TRAVEL_DEG], "action": action}
    if parent is not None:
        joint["parent"] = parent
    part.attributes["joint"] = joint


def pack(identity=IDENTITY, *, pitch=0., yaw=0.):
    """Build the same Machine Sim assembly at neutral or at a checked service pose."""
    outer, inner = _pose(pitch, yaw)
    nozzle_frame = outer @ inner
    m = _machine(identity, "Two-servo vectoring pack",
                 "A fixed cradle, two intersecting trunnions and two parallel push-pull linkages.")
    m.medium = "electric"
    name = lambda leaf: f"{identity}.{leaf}"  # noqa: E731

    def mount(part, host=None):
        m.parts.append(part)
        if host is not None:
            m.lines.append(_contact(f"{part.identity}_seat", host.identity, part.identity))
        return part

    def pivot(host, driven, center, axis):
        m.lines.append(MachineLine(f"{driven.identity}_pivot", host.identity, driven.identity,
                                   constraint="pinned-clevis", radius=.003, circuit_identity="linkage",
                                   attributes={"in_view": False, "joint_axis": list(axis),
                                               "joint_origin_m": list(center)}))

    frame = mount(_lathe(name("cradle"), -.022 * Z, Z,
                         [(0., .039), (.005, .039), (.005, .025), (0., .025), (0., .039)],
                         "black_anodize", role="thruster-cradle", mass_kg=.026))
    _port(frame, "mount", "structural-mount", -.022 * Z, -Z, .035, role="pack-mount")
    for side in (-1., 1.):
        x = side * OUTER_PIN
        cheek = mount(_box(name(f"support_{int(side)}"), (x, 0., -.010),
                           (.004, .007, .011), FRAME, "black_anodize",
                           role="trunnion-support", mass_kg=.010), frame)
        _port(cheek, "pivot", "structural-mount", np.array((x, 0., 0.)), -side * X,
              .003, joint="pinned-clevis", joint_axis=X, role="pitch-bearing")

    yoke = mount(_lathe(name("yoke"), outer @ (-.004 * Z), outer @ Z,
                        [(0., YOKE_RADIUS), (.008, YOKE_RADIUS), (.008, .022),
                         (0., .022), (0., YOKE_RADIUS)],
                        "aluminium", role="outer-gimbal-ring", mass_kg=.024))
    _joint(yoke, np.zeros(3), X, "pitch")
    pivot(frame, yoke, np.zeros(3), X)
    nozzle = mount(_nozzle(name("yoke.nozzle"), nozzle_frame @ (-.006 * Z),
                           nozzle_frame @ Z, thruster_id=identity, center_y=0.))
    _joint(nozzle, np.zeros(3), outer @ Y, "yaw", yoke.identity)
    pivot(yoke, nozzle, np.zeros(3), outer @ Y)

    for orient, axis, host, stem, radius, length in (
        (outer, X, yoke, "yoke.pitch_pin", YOKE_RADIUS, .013),
        (nozzle_frame, Y, nozzle, "yoke.nozzle.yaw_pin", SEAT, .014),
    ):
        for side in (-1., 1.):
            at = orient @ (side * radius * axis)
            mount(_lathe(name(f"{stem}_{int(side)}"), at, orient @ (side * axis),
                         [(0., .003), (length, .003)], "stainless-steel",
                         role="gimbal-trunnion", mass_kg=.003), host)

    pairs = ((FRAME, outer, frame, yoke, ""), (outer, inner, yoke, nozzle, "yoke."))
    for axis, (carrier, turn, motor_host, output_host, prefix) in zip(AXES, pairs, strict=True):
        shaft = carrier @ axis.rotation
        motor_pivot = carrier @ axis.motor
        crank_pivot = carrier @ axis.output
        lever = carrier @ turn @ (LEVER * Z)
        motor_id = name(f"{prefix}{axis.name}_servo")
        gearbox = mount(_box(motor_id, motor_pivot + .004 * shaft, POT_GEARBOX,
                             carrier.T, "black_matte_paint", role="servo-gearbox",
                             mass_kg=.008), motor_host)
        radius, length = POT_MOTOR
        can = mount(_lathe(f"{motor_id}_motor", motor_pivot + .008 * shaft, shaft,
                          [(0., radius), (length, radius)], "stainless-steel",
                          role="servo-motor", mass_kg=.020), gearbox)
        can.actuator = _motor(f"{axis.name}-motor")
        for sign, terminal in ((1., "drive-plus"), (-1., "drive-return")):
            _port(can, terminal, "electrical-contact",
                  motor_pivot + (.008 + length) * shaft + sign * .002 * (carrier @ Z),
                  shaft, .001, mating=False, role=terminal)
        horn = mount(_tube(name(f"{prefix}{axis.name}_horn"), (motor_pivot, motor_pivot + lever), .0019,
                           "aluminium", role="servo-horn", mass_kg=.001))
        _joint(horn, motor_pivot, shaft, axis.name, yoke.identity if prefix else None)
        pivot(gearbox, horn, motor_pivot, shaft)
        crank = mount(_tube(f"{output_host.identity}_{axis.name}_lever",
                            (crank_pivot, crank_pivot + lever), .0019,
                            "aluminium", role="gimbal-lever", mass_kg=.001), output_host)
        rod = mount(_tube(name(f"{prefix}{axis.name}_pushrod"), (motor_pivot + lever, crank_pivot + lever),
                          .0013, "stainless-steel", role="servo-pushrod", mass_kg=.002))
        rod.attributes["pin_centers_m"] = [list(motor_pivot + lever), list(crank_pivot + lever)]
        for tip, host, point in (("servo", horn, motor_pivot + lever), ("gimbal", crank, crank_pivot + lever)):
            stud = mount(_lathe(f"{host.identity}_{tip}_pin", point - .0025 * shaft, shaft,
                               [(0., .0024), (.005, .0024)], "nickel-plate",
                               role="pushrod-clevis-pin", mass_kg=.001), host)
            m.lines.append(MachineLine(f"{rod.identity}_{tip}_joint", rod.identity, stud.identity,
                                       constraint="pinned-clevis", radius=.0013, circuit_identity="linkage",
                                       attributes={"in_view": False}))
    return m


def winding_loads(machine, drive_v, shaft_speed_rad_s, *, rate_hz):
    """Use the fitted motor windings at the supplied drive and gearbox output speed."""
    from pcb_sim.pcb_sim import L, PCB, R, VSource

    if len(drive_v) != len(AXES) or len(shaft_speed_rad_s) != len(AXES):
        raise ValueError("The pack has exactly two motor drives")
    if not all(isfinite(value) for value in (*drive_v, *shaft_speed_rad_s, rate_hz)) or rate_hz <= 0:
        raise ValueError("Motor drive, speed and sample rate must be finite, with a positive rate")
    board = PCB()
    ground = board.ground()
    fitted = {part.actuator.identity: part.actuator for part in machine.parts
              if part.part_role == "servo-motor" and part.actuator is not None}
    if set(fitted) != {f"{axis.name}-motor" for axis in AXES}:
        raise ValueError("The pack needs both of its fitted servo motors")
    windings = []
    for axis, voltage, speed in zip(AXES, drive_v, shaft_speed_rad_s, strict=True):
        motor = fitted[f"{axis.name}-motor"]
        high, winding, emf = (board.net(f"{axis.name}-{label}") for label in ("drive", "winding", "emf"))
        drive = VSource(board, high, ground, Vdc=voltage, name=f"{axis.name}-drive")
        R(board, high, winding, motor.winding_ohm, name=f"{axis.name}-resistance")
        L(board, winding, emf, motor.inductance_h, name=f"{axis.name}-inductance")
        back_emf = VSource(board, emf, ground, Vdc=motor.back_emf_v_s_rad * motor.gear_ratio * speed,
                           name=f"{axis.name}-back-emf")
        windings.append((axis, motor, high, winding, drive, back_emf))
    return board.build_sim(rate_hz), windings
