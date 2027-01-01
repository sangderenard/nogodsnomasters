"""Hostile-environment spherical hover drone with thin metal graspers and avatar port.

Designed as a drop-in Machine Sim avatar body (`avatar_card.BODIES["drone"]`) and standalone
composite machine ready for 6-DOF hover / combat flight (`W/S` surge, `A/D` strafe, `E/Space` up,
`Q/C` down, mouse pitch/yaw) driven by the upcoming `Alpha` thruster board:

  - **Armored spherical hull** (`R = 0.21 m`, centered at `EYES = 1.45 m`, front = `+Z`) with
    equatorial armor band, roll-cage ribs, and recessed forward wide-optic sensor dome.
  - **Avatar umbilical port** centered under the belly, matching `avatar_pack.py`'s 8-contact
    socket and locking collar (`button_socket_press`, facing `-Y`) plus rear thruster-board bay.
  - **Twin thin metal graspers** mounted ventrally: slender titanium/steel upper & forearm struts,
    micro-clevis pivots, rotary wrists, and thin opposing pincer jaws with `part_motion` revolute joints.
  - **6-DOF thruster pods** (4 canted diagonal RCS pods + ventral hover / dorsal retro nozzles)
    stamped with `thruster_axis` & `thruster_arm_m` for direct allocation by the thruster board.
"""
from __future__ import annotations

import math

import numpy as np

import connector_bin as cbin
import led_parts
import manufacture
from light_table_parts import _contact, _machine
from room_parts import _box

IDENTITY = "hostile-drone"
RADIUS = 0.210                         # m: outer armored sphere radius
EYES = 1.450                           # m: hover eye height (front optic centerline)
SOCKET_Y = -RADIUS + .006              # m: socket root in the body frame
DOCK_Y = SOCKET_Y - .028               # socket mouth and cargo ring seating plane
COLLAR = "button_socket_press"

# Standard 3D hover flight bindings (also supports Space/C vertical alias alongside Q/E)
FLIGHT_CONTROLS = {
    "surge_fwd": "W",
    "surge_back": "S",
    "strafe_left": "A",
    "strafe_right": "D",
    "heave_up": ("E", "SPACE"),
    "heave_down": ("Q", "C"),
    "roll_left": "Z",
    "roll_right": "X",
    "grasp_toggle": "F",
}

X, Y, Z = np.eye(3)


def _sphere_profile(radius: float, z0: float, z1: float, steps: int = 16, inset: float = 0.0) -> list[list[float]]:
    """Lathe (axial, radial) profile of a spherical cap/band from angle `z0` to `z1` (radians from -Y)."""
    pts = []
    for k in range(steps + 1):
        a = z0 + (z1 - z0) * (k / steps)
        pts.append([float(-radius * math.cos(a)), float(max(0.0, radius * math.sin(a) - inset))])
    return pts


def _bar(identity: str, p0, p1, half_w: float, half_d: float, material: str, **attrs):
    a, b = np.asarray(p0, float), np.asarray(p1, float)
    vec = b - a
    length = float(np.linalg.norm(vec))
    u = vec / max(length, 1e-9)
    ref = np.array((0.0, 0.0, 1.0)) if abs(u[2]) < 0.9 else np.array((0.0, 1.0, 0.0))
    v = np.cross(ref, u)
    v /= np.linalg.norm(v)
    w = np.cross(u, v)
    return cbin._box(identity, tuple(0.5 * (a + b)), (0.5 * length, half_w, half_d), np.stack([u, v, w]), material, **attrs)


def _nozzle(identity: str, at, axis, *, r_throat: float = 0.011, r_exit: float = 0.018, length: float = 0.036,
            thruster_id: str, center_y: float):
    """Conical metallic thruster bell oriented along exhaust `axis`, stamped with force/torque metadata."""
    ax = np.asarray(axis, float)
    ax = ax / max(np.linalg.norm(ax), 1e-9)
    pos = np.asarray(at, float)
    arm = pos - np.array((0.0, center_y, 0.0))
    profile = [
        [0.0, r_throat * 1.25],
        [length * 0.28, r_throat],
        [length, r_exit],
        [length, r_exit - 0.0022],
        [length * 0.30, r_throat - 0.002],
        [0.0, 0.0],
    ]
    return cbin._lathe(
        identity, tuple(pos), tuple(ax), profile, "stainless-steel",
        role="thruster-nozzle", segments=16,
        thruster_id=thruster_id,
        thruster_axis=(-ax).tolist(),          # thrust acts opposite exhaust
        thruster_arm_m=arm.tolist(),
        game_hit_zone="limb", game_damage_weight=0.5,
    )


def _grasper(name: str, side: str, sign: float, cy: float) -> list:
    """One thin articulated metal manipulator arm + opposing pincer jaws on the ventral hull."""
    p = lambda suffix: f"{name}.grasper_{side}_{suffix}"  # noqa: E731
    sh = np.array((sign * 0.108, cy - 0.172, 0.068))
    elbow = sh + np.array((sign * 0.042, -0.098, 0.088))
    wrist = elbow + np.array((-sign * 0.024, -0.032, 0.132))
    jaw_mid = wrist + np.array((0.0, 0.0, 0.032))

    # Thin metal upper & lower tines (2.5 mm thick stainless-steel fingers meeting cleanly at the grip point)
    jaw_u_knuckle = jaw_mid + np.array((0.0, 0.018, 0.026))
    jaw_u_tip = jaw_mid + np.array((0.0, 0.005, 0.068))
    jaw_l_knuckle = jaw_mid + np.array((0.0, -0.018, 0.026))
    jaw_l_tip = jaw_mid + np.array((0.0, -0.005, 0.068))

    common = {"physical_material": "stainless-steel", "game_hit_zone": "limb", "game_damage_weight": 0.35}
    parts = [
        # Shoulder clevis turret
        cbin._lathe(p("turret"), tuple(sh + (0.0, 0.022, 0.0)), (0.0, -1.0, 0.0),
                    [(0.0, 0.020), (0.024, 0.017), (0.030, 0.012)], "black_anodize",
                    role="grasper-mount", segments=14, **common),
        cbin._lathe(p("shoulder_pin"), tuple(sh - (0.014, 0.0, 0.0)), (1.0, 0.0, 0.0),
                    [(0.0, 0.0045), (0.028, 0.0045)], "nickel-plate", role="hinge-pin", segments=12, **common),
        # Twin thin parallel upper arm rails (4 mm x 2.5 mm slim steel bars)
        _bar(p("upper_outer"), sh + (sign * 0.007, 0.0, 0.0), elbow + (sign * 0.007, 0.0, 0.0),
             0.0038, 0.0022, "stainless-steel", role="grasper-upper",
             joint={"type": "revolute", "axis": [1.0, 0.0, 0.0], "origin_offset": (sh - 0.5 * (sh + elbow)).tolist(),
                    "limit_deg": [-45.0, 55.0], "value_deg": 0.0, "action": "reach"}, **common),
        _bar(p("upper_inner"), sh - (sign * 0.007, 0.0, 0.0), elbow - (sign * 0.007, 0.0, 0.0),
             0.0038, 0.0022, "stainless-steel", role="grasper-upper", **common),
        # Elbow pivot drum
        cbin._lathe(p("elbow_pin"), tuple(elbow - (0.013, 0.0, 0.0)), (1.0, 0.0, 0.0),
                    [(0.0, 0.0055), (0.026, 0.0055)], "nickel-plate", role="hinge-pin", segments=12, **common),
        # Thin forearm strut (3.5 mm slim steel bar) + hydraulic micro-tendon rod
        _bar(p("forearm"), elbow, wrist, 0.0034, 0.0022, "stainless-steel", role="grasper-forearm",
             joint={"type": "revolute", "axis": [1.0, 0.0, 0.0], "origin_offset": (elbow - 0.5 * (elbow + wrist)).tolist(),
                    "limit_deg": [-60.0, 60.0], "value_deg": 0.0, "action": "reach"}, **common),
        _bar(p("tendon"), elbow + (0.0, 0.010, -0.004), wrist + (0.0, 0.008, -0.006),
             0.0018, 0.0018, "nickel-plate", role="grasper-tendon", **common),
        # Slim rotary wrist housing
        cbin._lathe(p("wrist"), tuple(wrist), (0.0, 0.0, 1.0),
                    [(0.0, 0.009), (0.024, 0.009), (0.032, 0.0075)], "black_anodize",
                    role="grasper-wrist", segments=14, **common),
        # Thin upper metal jaw (proximal + angled distal claw tip)
        _bar(p("jaw_upper_base"), jaw_mid + (0.0, 0.005, 0.0), jaw_u_knuckle, 0.0024, 0.0038, "stainless-steel",
             role="grasper-jaw",
             joint={"type": "revolute", "axis": [1.0, 0.0, 0.0], "origin_offset": (jaw_mid - 0.5 * (jaw_mid + jaw_u_knuckle)).tolist(),
                    "limit_deg": [0.0, 38.0], "value_deg": 0.0, "action": "grasp"}, **common),
        _bar(p("jaw_upper_tip"), jaw_u_knuckle, jaw_u_tip, 0.0018, 0.0030, "stainless-steel",
             role="grasper-jaw", **common),
        # Thin lower metal jaw (proximal + angled distal claw tip)
        _bar(p("jaw_lower_base"), jaw_mid + (0.0, -0.005, 0.0), jaw_l_knuckle, 0.0024, 0.0038, "stainless-steel",
             role="grasper-jaw",
             joint={"type": "revolute", "axis": [1.0, 0.0, 0.0], "origin_offset": (jaw_mid - 0.5 * (jaw_mid + jaw_l_knuckle)).tolist(),
                    "limit_deg": [-38.0, 0.0], "value_deg": 0.0, "action": "grasp"}, **common),
        _bar(p("jaw_lower_tip"), jaw_l_knuckle, jaw_l_tip, 0.0018, 0.0030, "stainless-steel",
             role="grasper-jaw", **common),
    ]
    return parts


def drone(identity: str = IDENTITY, *, hover_y: float = EYES):
    """Build the spherical hostile-environment drone with thin metal graspers,
    6-DOF thruster pods, rear thruster-board bay, and avatar umbilical port."""
    m = _machine(
        identity,
        "Hostile-Environment Hover Drone",
        "Armored spherical 6-DOF hover drone with thin metal graspers and avatar port.",
    )
    p = lambda suffix: f"{identity}.{suffix}"  # noqa: E731
    core = {"physical_material": "stainless-steel", "game_hit_zone": "core", "game_damage_weight": 1.0}

    # 1. Armored spherical hull (upper + lower lathed shells around equatorial structural ring)
    m.parts += [
        cbin._lathe(p("hull_lower"), (0.0, hover_y, 0.0), Y,
                    _sphere_profile(RADIUS, 0.08, math.pi * 0.47, steps=20),
                    "black_matte_paint", role="drone-hull", segments=48, **core),
        cbin._lathe(p("hull_upper"), (0.0, hover_y, 0.0), Y,
                    _sphere_profile(RADIUS, math.pi * 0.53, math.pi - 0.08, steps=20),
                    "stainless-steel", role="drone-hull", segments=48, **core),
        # Equatorial armored collar band + forward/aft structural ribs
        cbin._lathe(p("equator_ring"), (0.0, hover_y - 0.022, 0.0), Y,
                    [(0.0, RADIUS + 0.006), (0.008, RADIUS + 0.012), (0.036, RADIUS + 0.012), (0.044, RADIUS + 0.006)],
                    "black_anodize", role="drone-armor", segments=48, **core),
        # Ventral and dorsal armored pole caps
        cbin._lathe(p("cap_top"), (0.0, hover_y + RADIUS - 0.012, 0.0), Y,
                    [(0.0, 0.056), (0.014, 0.052), (0.020, 0.038)], "black_anodize",
                    role="drone-armor", segments=32, **core),
        cbin._lathe(p("cap_bottom"), (0.0, hover_y - RADIUS + 0.012, 0.0), -Y,
                    [(0.0, 0.068), (0.014, 0.064), (0.020, 0.046)], "black_anodize",
                    role="drone-armor", segments=32, **core),
    ]

    # 2. Forward recessed wide-optic sensor dome (+Z eye centerline) + twin laser rangefinder ports
    m.parts += [
        cbin._lathe(p("optic_bezel"), (0.0, hover_y, RADIUS - 0.010), Z,
                    [(0.0, 0.066), (0.024, 0.066), (0.030, 0.056), (0.030, 0.046), (0.014, 0.046)],
                    "black_anodize", role="camera-bezel", segments=32, **core),
        cbin._lathe(p("optic_lens"), (0.0, hover_y, RADIUS + 0.004), Z,
                    [(0.0, 0.046), (0.014, 0.040), (0.022, 0.022), (0.025, 0.0)],
                    "clear-glass", role="camera-lens", segments=32, **core),
        *(cbin._lathe(p(f"sensor_led_{side}"), (s * 0.078, hover_y + 0.038, RADIUS - 0.016), Z,
                      [(0.0, 0.010), (0.014, 0.008)], led_parts.LENS["red"], role="indicator", segments=16, **core)
          for side, s in (("left", -1.0), ("right", 1.0))),
    ]

    # 3. Rotate the entire eight-way avatar coupling, including the release actuator.
    back = -Y
    sock_root = np.array((0.0, hover_y + SOCKET_Y, 0.0))
    m.parts += [
        cbin._lathe(p("socket_flange"), tuple(sock_root), tuple(back),
                    [(0.0, 0.034), (0.005, 0.034), (0.009, 0.026)], "stainless-steel",
                    role="avatar-socket", segments=20, **core),
        cbin._lathe(p("socket_barrel"), tuple(sock_root), tuple(back),
                    [(0.005, 0.019), (0.028, 0.019), (0.028, 0.015), (0.009, 0.015)], "black_anodize",
                    role="avatar-socket", segments=20, **core),
        cbin._lathe(p("socket_guide"), tuple(sock_root), tuple(back),
                    [(0.005, 0.0035), (0.023, 0.0035), (0.025, 0.0)], "gold-plate",
                    role="avatar-socket", segments=14, **core),
        *(cbin._lathe(p(f"socket_contact_{k + 1}"),
                      tuple(sock_root + 0.0095 * (math.cos(a) * X - math.sin(a) * Z)),
                      tuple(back), [(0.005, 0.0016), (0.019, 0.0016), (0.020, 0.0)], "gold-plate",
                      role="avatar-socket", segments=10, **core)
          for k, a in enumerate(np.arange(8) * math.pi / 4.0)),
        cbin._lathe(p(COLLAR), tuple(sock_root), tuple(back),
                    [(0.011, 0.020), (0.011, 0.027), (0.025, 0.027), (0.025, 0.020)],
                    led_parts.DARK[led_parts.LENS["blue"]],
                    role="control-button", setting="socket_press", law_column="socket_press",
                    control_label="UNPLUG", control_role="momentary",
                    button_spec={"actuator": "hand"},
                    led={"form": "button", "colour": "blue"}, light_group=p(COLLAR),
                    box_axes=[(-X).tolist(), (-Z).tolist(), back.tolist()], **core),
        # Rear avionics / Alpha thruster-board mounting bay (below avatar socket)
        _box(p("thruster_board_bay"), (-0.068, hover_y - 0.112, -RADIUS - 0.018),
             (0.068, hover_y - 0.044, -RADIUS + 0.010), "black_anodize",
             role="thruster-board-bay", flight_controls=FLIGHT_CONTROLS, **core),
    ]

    # 4. 6-DOF Hover & Hostile-Environment Combat Thruster Pods
    #    - 4 canted equatorial RCS thruster pods (45 deg diagonals) for surge/strafe/yaw
    #    - 4 canted ventral hover thrusters + 2 dorsal retro thrusters for E/Q (Space/C) heave & pitch/roll
    for tag, sx, sz in (("fl", -1.0, 1.0), ("fr", 1.0, 1.0), ("rl", -1.0, -1.0), ("rr", 1.0, -1.0)):
        rad = np.array((sx, 0.0, sz)) / math.sqrt(2.0)
        pod_at = np.array((0.0, hover_y, 0.0)) + rad * (RADIUS + 0.016)
        m.parts.append(cbin._box(
            p(f"rcs_pod_{tag}"), tuple(pod_at), (0.022, 0.026, 0.026),
            np.stack([rad, Y, np.cross(rad, Y)]), "black_anodize", role="thruster-pod",
            game_hit_zone="limb", game_damage_weight=0.5,
        ))
        # Lateral/diagonal translation nozzle
        m.parts.append(_nozzle(p(f"nozzle_lat_{tag}"), pod_at + rad * 0.014, rad,
                               r_throat=0.0085, r_exit=0.014, length=0.028,
                               thruster_id=f"rcs_{tag}", center_y=hover_y))
        # Ventral lift/hover nozzle (angled slightly outward for roll/pitch authority)
        v_dir = np.array((sx * 0.18, -0.96, sz * 0.18))
        m.parts.append(_nozzle(p(f"nozzle_lift_{tag}"), pod_at + np.array((0.0, -0.022, 0.0)), v_dir,
                               r_throat=0.010, r_exit=0.017, length=0.036,
                               thruster_id=f"lift_{tag}", center_y=hover_y))

    # Twin dorsal retro/descend nozzles (Q/C downward thrust + pitch/roll damping)
    for side, s in (("left", -1.0), ("right", 1.0)):
        d_at = np.array((s * 0.115, hover_y + 0.168, -0.025))
        d_dir = np.array((s * 0.22, 0.97, 0.0))
        m.parts.append(_nozzle(p(f"nozzle_retro_{side}"), d_at, d_dir,
                               r_throat=0.009, r_exit=0.015, length=0.030,
                               thruster_id=f"retro_{side}", center_y=hover_y))

    # 5. Twin Thin Metal Graspers (left & right articulated under-slung manipulators)
    m.parts += _grasper(identity, "left", -1.0, hover_y)
    m.parts += _grasper(identity, "right", 1.0, hover_y)

    # Structural contact edges tying all subparts to the main spherical hull
    root_id = m.parts[0].identity
    m.lines += [_contact(f"{identity}.holds_{part.identity.rpartition('.')[2]}", root_id, part.identity)
                for part in m.parts[1:]]
    from drone_cargo import fit_receiver
    fit_receiver(m, np.array((0., hover_y + DOCK_Y, 0.)), m.parts[0], identity)
    return m


manufacture.declare_catalogue(
    "hostile-drone", (IDENTITY,),
    make="Studio", version="1", lot="drone-hull-1", batch="0",
    made_by=manufacture.FABRICATOR["assembler"],
)
