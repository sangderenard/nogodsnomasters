"""What keeps the second body going: the pack on its back, the socket at the base of its skull, and the wall end of its cord.

The pack is fourteen cells and the board that manages them (`holodeck_machines.PACKED`: the chip that runs `avatar_battery`). Two
straps hold it and a harness joins it to the socket. The socket is a machined ring with a locking collar: pressing the collar lets
the cord's plug go, or takes it again. It faces backward, where the body's own hands and eyes never reach.

    wear(body)      the body with the pack and the socket on it, for a card that `wears` them (avatar_card)
    harness()       the post the cord comes from: a breakout box, its wiring harness and a military power plug
"""
from dataclasses import asdict

import numpy as np

import avatar_battery
import avatar_cord
import board_from_pcb
import board_layout
import connector_bin as cbin
import holodeck_machines as machines
import led_parts
import print_labels
import timing_card
from light_table_parts import _contact, _machine

X, Y, Z = np.eye(3)
EYES = 1.65                                 # m: how high the body's eyes are as it is modelled
SOCKET = np.array((0.0, EYES + avatar_cord.SOCKET_UP, -avatar_cord.SOCKET_BACK))       # its mouth, behind the head
PACK = np.array((0.0, 1.13, -0.245))        # the pack's middle, on the back
PACK_HALF = np.array((0.135, 0.185, 0.055))
COLLAR = f"button_{'socket_press'}"
#: the post: where it stands from the room's middle, and how high the plug is on it
POST, PLUG_HEIGHT = (-1.75, 0.0, 3.35), 0.95


def wear(body):
    """`body` with its pack on and the socket in the back of its head."""
    name = body.identity
    part = lambda n: f"{name}.{n}"          # noqa: E731
    first = len(body.parts)
    # the socket: a flange on the skull, a barrel, eight contacts round a guide pin, and the collar that locks the plug
    back = -Z
    root = SOCKET - 0.030 * back
    body.parts += [
        cbin._lathe(part("socket_flange"), root, back, [(0.0, 0.030), (0.004, 0.030), (0.007, 0.024)], "stainless-steel", role="avatar-socket"),
        cbin._lathe(part("socket_barrel"), root, back, [(0.004, 0.019), (0.026, 0.019), (0.026, 0.015), (0.008, 0.015)], "black_anodize", role="avatar-socket"),
        cbin._lathe(part("socket_guide"), root, back, [(0.004, 0.0035), (0.022, 0.0035), (0.024, 0.0)], "gold-plate", role="avatar-socket"),
        *(cbin._lathe(part(f"socket_contact_{k + 1}"), root + 0.0095 * (np.cos(a) * X + np.sin(a) * Y), back, [(0.004, 0.0016), (0.018, 0.0016), (0.019, 0.0)], "gold-plate",
                      role="avatar-socket", segments=10) for k, a in enumerate(np.arange(8) * np.pi / 4)),
        cbin._lathe(part(COLLAR), root, back, [(0.010, 0.020), (0.010, 0.026), (0.024, 0.026), (0.024, 0.020)], led_parts.DARK[led_parts.LENS["blue"]],
                    role="control-button", setting="socket_press", law_column="socket_press", control_label="UNPLUG", control_role="momentary",
                    led={"form": "button", "colour": "blue"}, light_group=part(COLLAR),
                    box_axes=[[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, -1.0]]),          # it is pressed from behind the head
    ]
    # the pack: a frame, its cells in two rows, its board outside them under a clear lid
    low, high = PACK - PACK_HALF, PACK + PACK_HALF
    body.parts += [
        cbin._box(part("pack_frame"), PACK, PACK_HALF * (1.0, 1.0, 0.0) + (0, 0, 0.004), np.eye(3), "black_anodize", role="avatar-pack"),
        *(cbin._box(part(f"pack_{side}"), PACK + s * PACK_HALF * (1, 0, 0), (0.004, PACK_HALF[1], PACK_HALF[2]), np.eye(3), "black_anodize", role="avatar-pack")
          for side, s in (("left", -1.0), ("right", 1.0))),
        *(cbin._box(part(f"pack_{side}"), PACK + s * PACK_HALF * (0, 1, 0), (PACK_HALF[0], 0.004, PACK_HALF[2]), np.eye(3), "black_anodize", role="avatar-pack")
          for side, s in (("bottom", -1.0), ("top", 1.0))),
    ]
    for k in range(avatar_battery.SERIES):
        x, y = low[0] + 0.024 + 0.037 * (k % 7), low[1] + 0.020 + 0.080 * (k // 7)
        body.parts.append(cbin._lathe(part(f"cell_{k + 1}"), (x, y, PACK[2] + 0.024), Y, [(0.0, 0.016), (0.070, 0.016), (0.0705, 0.006), (0.072, 0.006)], "box-blue-pvc",
                                      role="battery-cell", cell=avatar_battery.CELL.name, segments=20))
    design = machines.circuit(machines.PACKED)
    routed = board_from_pcb.lay_out(design, "main")
    if routed.unrouted:
        raise ValueError(f"The avatar's pack has unrouted copper: {routed.unrouted}")
    wide, tall = routed.design.width * 0.001, routed.design.height * 0.001
    if wide > 2 * PACK_HALF[0] - 0.010 or tall > 2 * PACK_HALF[1] - 0.010:
        raise ValueError(f"The pack's board is {wide:.3f} by {tall:.3f} m and does not go in it")
    board = board_layout.board_mesh(routed, f"{machines.PACK}.main", (0.5 * wide, PACK[1] - 0.5 * tall, PACK[2] - 0.018), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    board[0].attributes.update(role="circuit-board", pcb_machine=asdict(design), fab_revision=board_layout.fabrication_key(board_layout.fabrication_files(routed)))
    body.parts += board
    clock = timing_card.machine(crystal_hz=machines.CRYSTAL_HZ, boot=True)
    card = board_layout.board_mesh(timing_card.layout(clock), f"{machines.PACK}.timing", (0.110, low[1] + 0.012, PACK[2] - 0.034), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    card[0].attributes.update(pcb_machine=asdict(clock))
    body.parts += card
    # what its two radio messages go by: where the body is, and what its legs are given
    body.parts.append(cbin._lathe(part("aerial"), (-0.115, high[1], PACK[2]), Y, [(0.0, 0.006), (0.012, 0.006), (0.014, 0.0028), (0.150, 0.0022), (0.152, 0.0)], "elastomer",
                                  role="aerial", segments=12))
    ends = {"socket_press": part(COLLAR), "supply_a": part("socket_barrel"), "charger_v": part("socket_barrel"), "asks": part("socket_barrel")}
    for c in design.connectors:
        c.part = ends.get(c.name, part("aerial"))
    board[0].attributes["pcb_machine"] = asdict(design)
    body.parts += [
        *(cbin._tube(part(f"strap_{side}"), [(s * 0.075, high[1] - 0.02, PACK[2] + 0.05), (s * 0.095, 1.395, -0.10), (s * 0.105, 1.41, 0.02), (s * 0.110, 1.30, 0.185),
                                             (s * 0.125, 1.08, 0.180), (s * 0.170, 0.98, 0.03), (s * 0.115, 0.97, PACK[2] + 0.05)], 0.011, "black-nylon", role="avatar-strap", sides=8)
          for side, s in (("left", -1.0), ("right", 1.0))),
        *(cbin._tube(part(f"lead_{k + 1}"), [root + (0.012 * (k - 1.5), -0.020, 0.004), (0.014 * (k - 1.5), 1.47, -0.135), (0.018 * (k - 1.5), 1.38, -0.20), (0.022 * (k - 1.5), high[1], PACK[2])],
                     0.0042, colour, role="avatar-harness", sides=8) for k, colour in enumerate(("cable-band-red", "elastomer", "cable-band-red", "elastomer"))),
    ]
    body.lines += [_contact(part(f"wears_{k}"), body.parts[0].identity, p.identity) for k, p in enumerate(body.parts[first:])]
    return body


def plug_at(room):
    """Where the cord leaves the post's plug in the level, and which way."""
    return np.asarray(room, float) + POST + (0.0, PLUG_HEIGHT, 0.150), Z.copy()


def harness():
    """The post: a floor plate and a column, the breakout box on it, the power receptacle in its face with the cord's own plug locked
    in it, and the bundle that comes to it from the charger."""
    m = _machine("avatar-harness", "Avatar umbilical", "Where the second body's cord comes from: 48 V, sixty amps, four cores, a locking plug.")
    part = lambda n: f"{m.identity}.{n}"          # noqa: E731
    at = np.array((0.0, PLUG_HEIGHT, 0.0))
    m.parts = [
        cbin._box(part("plate"), (0.0, 0.006, 0.0), (0.16, 0.006, 0.16), np.eye(3), "steel-plate", role="structure"),
        cbin._lathe(part("column"), (0.0, 0.012, 0.0), Y, [(0.0, 0.030), (PLUG_HEIGHT - 0.11, 0.030)], "steel-plate", role="structure"),
        cbin._box(part("breakout"), at - (0, 0, 0.005), (0.075, 0.100, 0.045), np.eye(3), "olive-drab-anodise", role="enclosure"),
        # a square-flange receptacle and the plug on it: shell, knurled coupling ring, backshell with its clamp
        cbin._box(part("flange"), at + (0, 0, 0.043), (0.034, 0.034, 0.003), np.eye(3), "black_anodize", role="power-receptacle", connector="MIL-DTL-5015 32-17"),
        *(cbin._lathe(part(f"screw_{k + 1}"), at + (sx * 0.028, sy * 0.028, 0.046), Z, [(0.0, 0.0035), (0.002, 0.0035), (0.0028, 0.0)], "stainless-steel", role="fastener", segments=12)
          for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1)))),
        cbin._lathe(part("shell"), at + (0, 0, 0.046), Z, [(0.0, 0.025), (0.018, 0.025)], "olive-drab-anodise", role="power-receptacle"),
        cbin._lathe(part("coupling_ring"), at + (0, 0, 0.054), Z, [(0.0, 0.028), (0.002, 0.031), (0.026, 0.031), (0.028, 0.028)], "olive-drab-anodise", role="power-plug", segments=24),
        *(cbin._box(part(f"knurl_{k + 1}"), at + (0.0315 * np.cos(a), 0.0315 * np.sin(a), 0.068), (0.0012, 0.0022, 0.011), np.column_stack([(np.cos(a), np.sin(a), 0), (-np.sin(a), np.cos(a), 0), Z]).T,
                    "olive-drab-anodise", role="power-plug") for k, a in enumerate(np.arange(16) * np.pi / 8)),
        cbin._lathe(part("backshell"), at + (0, 0, 0.082), Z, [(0.0, 0.026), (0.020, 0.026), (0.042, 0.019), (0.070, 0.019)], "black_anodize", role="power-plug"),
        cbin._box(part("clamp"), at + (0, 0, 0.143), (0.024, 0.009, 0.007), np.eye(3), "stainless-steel", role="power-plug"),
        print_labels.decal(part("words"), "AVATAR  48 V DC  60 A", at + (-0.066, 0.078, 0.0405), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0085, ink="pad-white"),
        print_labels.decal(part("warning"), "DO NOT UNCOUPLE UNDER LOAD", at + (-0.066, -0.086, 0.0405), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0060, ink="pad-white"),
    ]
    m.lines += [_contact(part(f"holds_{p.identity.rpartition('.')[2]}"), m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return m
