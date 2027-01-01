"""What keeps the second body going: the battery it carries, the socket at the base of its skull, and the wall end of its cord.

The battery is the level's own UPS's expansion pack (`battery_pack.battery_pack("pack-51-lfp")`), as it is made for the rack: its
DC breaker is its power switch and its charge lamps are its gauge. It is an item. The body starts with it in its inventory and
wears it on a frame; the yellow latch lets it go to its stand, where any hand can take it. The frame has a small box between the
pack and the back: the board that watches the pack and the cord (`holodeck_machines.PACKED`). A harness joins that to the socket,
a machined ring with a locking collar: pressing the collar lets the cord's plug go, or takes it again. It faces backward, where the
body's own hands and eyes never reach.

    wear(body)      the body with the frame, its board and the socket on it, for a card that `wears` them (avatar_card)
    battery()       the pack itself, with its breaker, latch and lamps made ready to press and to show
    stand()         where it stands when nobody has it
    harness()       the post the cord comes from: a breakout box, its wiring harness and a military power plug
"""
from dataclasses import asdict

import numpy as np

import avatar_battery
import avatar_body
import avatar_cord
import battery_pack
import board_layout
import cable_factory
import connector_bin as cbin
import holodeck_machines as machines
import led_parts
import print_labels
from light_table_parts import _contact, _machine

X, Y, Z = np.eye(3)
SOCKET = np.array((0.0, avatar_body.EYES + avatar_cord.SOCKET_UP, -avatar_cord.SOCKET_BACK))       # its mouth, behind the head
BOX = np.array((0.0, 1.20, -avatar_body.BACK - 0.018))       # the middle of the board's box, against the back
BOX_HALF = np.array((0.095, 0.042, 0.016))
#: the pack as it is worn: its back panel up, its bottom to the body, its face down. Its own axes as rows, and its origin
WORN = np.array(((-1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, -1.0, 0.0)))
WORN_AT = np.array((0.0, 1.13, BOX[2] - BOX_HALF[2] - 0.008))
COLLAR = "button_socket_press"
BY_HAND = {"actuator": "hand"}             # nothing but a hand works them: no servo behind them (automation.py)
PACK, BREAKER, LATCH = avatar_battery.MODEL, f"{avatar_battery.MODEL}.dc_breaker", f"{avatar_battery.MODEL}.latch"
HANDLE, LIT = f"{BREAKER}.handle", tuple(f"{PACK}.lit_soc_{k}" for k in range(4))
#: the stand: where it is from the room's middle. The pack stands in it as it is worn, its top to whoever comes for it
STAND, SHELF = np.array((-2.55, 0.0, 3.30)), 0.56
STOOD = WORN @ np.diag((-1.0, 1.0, -1.0))
STOOD_AT = STAND + (0.0, SHELF + 0.284, 0.030)
#: the post: where it stands from the room's middle, and how high the plug is on it
POST, PLUG_HEIGHT = (-1.75, 0.0, 3.35), 0.95


def _rounded(points, radius):
    return cable_factory._fillet([np.asarray(p, float) for p in points], radius)


def wear(body):
    """`body` with its carrying frame on and the socket in the back of its head."""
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
                    role="control-button", setting="socket_press", law_column="socket_press", control_label="UNPLUG", control_role="momentary", button_spec=dict(BY_HAND),
                    led={"form": "button", "colour": "blue"}, light_group=part(COLLAR),
                    box_axes=[[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, -1.0]]),          # it is pressed from behind the head
    ]
    # the board's box: a tray with its two boards on it; the pack it hangs behind is its lid
    face = BOX[2] + BOX_HALF[2]
    body.parts += [
        cbin._box(part("box_tray"), (BOX[0], BOX[1], face - 0.0015), (BOX_HALF[0], BOX_HALF[1], 0.0015), np.eye(3), "black_anodize", role="avatar-pack"),
        *(cbin._box(part(f"box_{side}"), BOX + s * BOX_HALF * axis, np.where(axis, 0.0015, BOX_HALF), np.eye(3), "black_anodize", role="avatar-pack")
          for side, s, axis in (("left", -1.0, X), ("right", 1.0, X), ("bottom", -1.0, Y), ("top", 1.0, Y))),
    ]
    design, loose = machines.loose_boards(machines.PACKED)
    (routed, *_), (timed, *_) = loose
    wide = 0.001 * (routed.design.width + timed.design.width) + 0.006
    if wide > 2 * BOX_HALF[0] - 0.006 or 0.001 * max(routed.design.height, timed.design.height) > 2 * BOX_HALF[1] - 0.006:
        raise ValueError(f"The avatar's boards are {wide:.3f} m wide and do not go in their box")
    at = np.array((wide / 2, 0.0, face - 0.006))
    boards = []
    for board, title, machine in loose:
        mesh = board_layout.board_mesh(board, title, tuple(at + (0.0, BOX[1] - 0.0005 * board.design.height, 0.0)), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        mesh[0].attributes.update(pcb_machine=asdict(machine))
        boards.append(mesh)
        at[0] -= 0.001 * board.design.width + 0.006
    boards[0][0].attributes.update(role="circuit-board", fab_revision=board_layout.fabrication_key(board_layout.fabrication_files(routed)))
    body.parts += [*boards[0], *boards[1]]
    # what its radio messages go by: where the body is, what its legs are given, what the pack's lamps show
    body.parts.append(cbin._lathe(part("aerial"), (-BOX_HALF[0] + 0.012, BOX[1] + BOX_HALF[1], BOX[2]), Y, [(0.0, 0.006), (0.012, 0.006), (0.014, 0.0028), (0.150, 0.0022), (0.152, 0.0)],
                                  "elastomer", role="aerial", segments=12))
    ends = {"socket_press": part(COLLAR), "supply_a": part("socket_barrel"), "charger_v": part("socket_barrel"), "asks": part("socket_barrel"), "breaker_press": part("mate")}
    for c in design.connectors:
        c.part = ends.get(c.name, part("aerial"))
    boards[0][0].attributes["pcb_machine"] = asdict(design)
    # the frame the pack hangs in: two rails and a shelf under its face, on two straps; and the lead that mates with its TO UPS housing
    rail = WORN_AT[2] + 0.003
    port = next(p for p in battery_pack.battery_pack(PACK).parts if p.identity == f"{PACK}.sb50_0")
    mate = np.asarray(port.position, float)
    mate = np.array((mate[0], mate[1], -0.275)) @ WORN + WORN_AT
    body.parts += [
        *(cbin._box(part(f"rail_{side}"), (s * 0.150, 1.130, rail), (0.010, 0.300, 0.003), np.eye(3), "black_anodize", role="avatar-pack") for side, s in (("left", -1.0), ("right", 1.0))),
        *(cbin._box(part(f"cross_{k}"), (0.0, y, rail), (0.140, 0.010, 0.003), np.eye(3), "black_anodize", role="avatar-pack") for k, y in enumerate((0.90, 1.36))),
        cbin._box(part("shelf"), (0.0, 0.843, rail - 0.026), (0.160, 0.003, 0.026), np.eye(3), "black_anodize", role="avatar-pack"),
        *(cbin._tube(part(f"strap_{side}"), _rounded([(s * 0.105, 1.41, rail), (s * 0.115, 1.445, -0.07), (s * 0.120, 1.435, 0.04), (s * 0.115, 1.33, 0.135),
                                             (s * 0.130, 1.12, 0.150), (s * 0.185, 0.98, 0.04), (s * 0.155, 0.93, rail)], 0.08), 0.010, "black-nylon", role="avatar-strap", sides=8)
          for side, s in (("left", -1.0), ("right", 1.0))),
        *cbin.anderson_sb50(part("mate"), mate, (0.0, 1.0, 0.0), up=(0.0, 0.0, -1.0), colour="grey", cable=False),
        *(cbin._tube(part(f"lead_{k + 1}"), [mate + (0.006 * (2 * k - 1), 0.044, 0.0), mate + (0.006 * (2 * k - 1), 0.075, 0.010), (0.008 * (2 * k - 1) - 0.03, 1.50, -0.150),
                                             root + (0.010 * (2 * k - 1), -0.020, 0.004)], 0.0042, colour, role="avatar-harness", sides=8)
          for k, colour in enumerate(("cable-band-red", "elastomer"))),
        *(cbin._tube(part(f"sense_{k + 1}"), [root + (0.010 * (2 * k - 1), -0.024, 0.004), (0.010 * (2 * k - 1), 1.42, -0.140), (0.010 * (2 * k - 1), BOX[1] + BOX_HALF[1], BOX[2])],
                     0.0025, colour, role="avatar-harness", sides=8) for k, colour in enumerate(("cable-band-blue", "elastomer"))),
    ]
    body.lines += [_contact(part(f"wears_{k}"), body.parts[0].identity, p.identity) for k, p in enumerate(body.parts[first:])]
    return body


def battery():
    """The UPS's expansion pack. Its breaker is pressed as a switch, its lamps show what is in it, and a latch lets it go."""
    m = battery_pack.battery_pack(PACK, charge=0.0)
    parts = {p.identity: p for p in m.parts}
    outward = [[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, -1.0]]          # its back panel's
    breaker = parts[BREAKER]
    breaker.part_role = "control-button"
    breaker.attributes.update(setting="breaker_press", law_column="breaker_press", control_label="BATTERY", control_role="momentary", button_spec=dict(BY_HAND), box_axes=outward)
    for k, lit in enumerate(LIT):                 # each lamp's lens alight, over the dark one: its pose shows it or hides it
        lens = parts[f"{PACK}.led_soc_{k}"]
        lens.material = led_parts.DARK[led_parts.LENS["green"]]
        m.parts.append(cbin._lathe(lit, np.asarray(lens.position, float) - (0, 0, 0.5 * led_parts.LED_PROUD), Z,
                                   [(0.0, led_parts.HOLDER_R * 1.03), (led_parts.LED_PROUD * 1.03, led_parts.HOLDER_R * 1.03), (led_parts.LED_PROUD * 1.03, 0.0)],
                                   led_parts.LENS["green"], role="avatar-lamp", segments=16))
    parts[f"{PACK}.led_fault"].material = led_parts.DARK[led_parts.LENS["red"]]
    # the latch is on the cover, by the edge that is up when the pack is worn: whoever stands behind the body has it before them
    at = np.array((-0.10, 0.044, -0.255))
    m.parts += [
        cbin._box(f"{PACK}.latch_plate", at + (0, 0.001, 0), (0.044, 0.001, 0.024), np.eye(3), "steel-plate", role="structure"),
        print_labels.decal(f"{PACK}.latch_words", "RELEASE", at + (0, 0.0001, 0.034), X, Y, 0.009),
        cbin._box(LATCH, at + (0, 0.008, 0), (0.038, 0.018, 0.006), np.array([X, -Z, Y]), "cable-band-yellow", role="control-button", setting="release_pack",
                  law_column="release_pack", own_face=True, control_label="RELEASE", control_role="momentary", button_spec=dict(BY_HAND)),
    ]
    m.lines += [_contact(f"{PACK}.holds_{p.identity.rpartition('.')[2]}", m.parts[0].identity, p.identity) for p in m.parts[-3 - len(LIT):]]
    return m


def stand():
    """A post with a shelf and two arms, at the height of a hand."""
    m = _machine("avatar-battery-stand", "Battery stand", "Where the avatar's battery stands when nobody carries it.")
    part = lambda n: f"{m.identity}.{n}"          # noqa: E731
    m.parts = [
        cbin._box(part("plate"), (0.0, 0.006, 0.0), (0.20, 0.006, 0.16), np.eye(3), "steel-plate", role="structure"),
        *(cbin._box(part(f"upright_{side}"), (s * 0.150, 0.56, 0.015), (0.015, 0.548, 0.010), np.eye(3), "steel-plate", role="structure") for side, s in (("left", -1.0), ("right", 1.0))),
        *(cbin._box(part(f"cross_{k}"), (0.0, y, 0.012), (0.135, 0.015, 0.006), np.eye(3), "steel-plate", role="structure") for k, y in enumerate((0.40, 0.90))),
        cbin._box(part("shelf"), (0.0, SHELF - 0.004, 0.055), (0.20, 0.004, 0.035), np.eye(3), "steel-plate", role="structure"),
        cbin._box(part("lip"), (0.0, SHELF + 0.010, 0.088), (0.20, 0.014, 0.002), np.eye(3), "steel-plate", role="structure"),
        print_labels.decal(part("words"), "AVATAR BATTERY  51.2 V  18 AH", (-0.095, SHELF + 0.006, 0.0905), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0075, ink="pad-white"),
    ]
    m.lines += [_contact(part(f"holds_{p.identity.rpartition('.')[2]}"), m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return m


def as_worn(room):
    """What takes the pack from its stand, in the level, to the back it is worn on, in the body's own frame (rows, 4 x 4); and what
    turns its breaker's handle over where it stands."""
    room, turned = np.asarray(room, float), np.diag((-1.0, 1.0, -1.0, 1.0))
    worn, off = turned.copy(), turned.copy()
    worn[3, :3] = WORN_AT - (room + STOOD_AT) @ turned[:3, :3]
    breaker = next(p for p in battery_pack.battery_pack(PACK).parts if p.identity == BREAKER)
    pin = np.asarray(breaker.position, float) @ STOOD + STOOD_AT + room
    off[3, :3] = pin - pin @ turned[:3, :3]
    return worn, off


def worn_box():
    """The battery as it is worn, as a box in the body's own frame: its middle and its half size."""
    return WORN_AT + (0.0, 0.005, -0.023), np.array((0.218, 0.275, 0.022))


def post_boxes(room):
    """The post as two boxes of the level: its breakout, and its column."""
    at = np.asarray(room, float) + POST
    return (at + (0.0, PLUG_HEIGHT, -0.005), np.array((0.075, 0.100, 0.045))), (at + (0.0, 0.42, 0.0), np.array((0.030, 0.42, 0.030)))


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
