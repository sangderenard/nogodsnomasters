"""The laser pistol for the holodeck's games: a thing that hangs on the wall inside, by the remote, and goes in a hand like any other item.

It has a board and a timing card of its own in its body, and two cells in the grip. `fire` is the program of the board's chip: a pull of
the trigger of whoever has it in hand is one shot, told to the game card as how many there have been and the line it goes along. The
pistol shoots nothing outside a game, and nothing in the room is harmed by it.
"""

from dataclasses import asdict
from struct import pack, unpack

import numpy as np

PLACE, NAME = "Laser pistol", "laser-pistol"
SIZE = np.array((0.30, 0.20, 0.052))               # its box as it hangs, barrel along +x and grip down
HOOK = np.array((0.30, 0.04, 0.0145))              # where it hangs, from the middle of the plate inside (holodeck_room.station)


def fire(trigger, trigger_came, bag, crowd, item, shot):
    """`trigger` is the trigger pulled last: whose, their eye and the way they look. `bag`: see holodeck_remote.send. `shot`: how many there have
    been, the eye, and the way."""
    if not trigger_came:
        return 0.0, bytes(shot)
    people = int(crowd)
    slots = memoryview(bag).cast("d")
    who, guest, *line = unpack("2I6d", trigger)
    wide = len(slots) // people - 1
    if guest or who >= people:
        return 0.0, bytes(shot)
    chosen = int(slots[who])
    if not 1 <= chosen <= wide or slots[people + who * wide + chosen - 1] != item:
        return 0.0, bytes(shot)
    return 1.0, pack("7d", unpack("d", shot[:8])[0] + 1.0, *line)


def pistol():
    """It as a machine: a cast body with its boards, a finned barrel with a red lens in its mouth, a grip with two cells, a trigger, sights."""
    import board_layout
    import connector_bin as cbin
    import holodeck_machines as machines
    import led_parts
    import print_labels
    from holodeck_room import _box, _held, _machine

    m = _machine(NAME, "Laser pistol", "For the holodeck's games.")
    part = lambda n: f"{m.identity}.{n}"          # noqa: E731
    X, Y, Z = np.eye(3)
    d, wall = SIZE[2], 0.002
    x0, x1, y0, y1 = -0.140, -0.020, 0.0, 0.088            # the body
    m.parts.append(_box(part("case"), (x0, y0, 0.001), (x1, y1, 0.001 + wall), "cast-iron", role="enclosure"))
    m.parts += [_box(part(f"case_{name}"), low, high, "cast-iron", role="enclosure") for name, low, high in (
        ("front", (x0, y0, d - wall), (x1, y1, d)), ("back", (x0, y0, 0.001), (x0 + wall, y1, d)), ("nose", (x1 - wall, y0, 0.001), (x1, y1, d)),
        ("under", (x0, y0, 0.001), (x1, y0 + wall, d)), ("top", (x0, y1 - wall, 0.001), (x1, y1, d)))]
    mid = (y0 + y1) / 2 + 0.012
    lathe = lambda name, at, outline, material, **more: cbin._lathe(part(name), at, X, outline, material, **more)          # noqa: E731
    m.parts += [
        lathe("barrel", (x1, mid, d / 2), [(0.0, 0.017), (0.118, 0.012), (0.120, 0.0)], "nickel-plate", role="barrel"),
        *(lathe(f"fin_{k + 1}", (x1 + 0.014 + 0.017 * k, mid, d / 2), [(0.0, 0.0245 - 0.002 * k), (0.004, 0.0245 - 0.002 * k), (0.0041, 0.0)], "copper", role="cooling-fin") for k in range(5)),
        lathe("lens_ring", (x1 + 0.118, mid, d / 2), [(0.0, 0.018), (0.012, 0.022), (0.013, 0.0)], "black_anodize", role="lens-ring"),
        lathe("lens", (x1 + 0.1305, mid, d / 2), [(0.0, 0.013), (0.004, 0.010), (0.006, 0.0)], led_parts.DARK[led_parts.LENS["red"]], role="laser-aperture"),
        _box(part("grip"), (x0 + 0.004, -0.105, 0.008), (x0 + 0.050, y0, d - 0.008), "elastomer", role="grip"),
        _box(part("guard"), (x0 + 0.050, -0.040, d / 2 - 0.005), (x0 + 0.098, -0.035, d / 2 + 0.005), "black_anodize", role="trigger-guard"),
        _box(part("guard_front"), (x0 + 0.093, -0.036, d / 2 - 0.005), (x0 + 0.098, y0, d / 2 + 0.005), "black_anodize", role="trigger-guard"),
        _box(part("trigger"), (x0 + 0.058, -0.030, d / 2 - 0.004), (x0 + 0.064, y0, d / 2 + 0.004), "black-nylon", role="trigger"),
        _box(part("rear_sight"), (x0 + 0.006, y1, d / 2 - 0.009), (x0 + 0.014, y1 + 0.009, d / 2 + 0.009), "black_anodize", role="sight"),
        _box(part("front_sight"), (x1 - 0.010, y1, d / 2 - 0.0015), (x1 - 0.004, y1 + 0.010, d / 2 + 0.0015), "black_anodize", role="sight"),
        _box(part("hooks"), (x0 + 0.008, y0 + 0.008, 0.0), (x1 - 0.008, y1 - 0.008, 0.001), "black-nylon", role="hook-and-loop"),
        print_labels.decal(part("maker"), "HOLODECK", (x0 + 0.010, y0 + 0.012, d + 0.0005), X, Z, 0.0065, ink="pad-yellow", align="left"),
        print_labels.decal(part("model"), "RAY 1", (x0 + 0.010, y0 + 0.066, d + 0.0005), X, Z, 0.0090, ink="pad-white", align="left"),
        *(cbin._lathe(part(f"cell_{k + 1}"), (x0 + 0.0215 + 0.0115 * k, -0.100, d / 2), Y, [(0.0, 0.0), (0.0, 0.00525), (0.0435, 0.00525), (0.0436, 0.0019), (0.0445, 0.0019), (0.0445, 0.0)],
                      "cable-band-yellow", role="cell") for k in range(2))]
    design, ((routed, title, machine), (timed, timing, clock)) = machines.loose_boards(machines.SIDEARM)
    boards = []
    for board, name, made, z in ((routed, title, machine, 0.032), (timed, timing, clock, 0.012)):
        wide, tall = 0.001 * board.design.width, 0.001 * board.design.height
        if wide > x1 - x0 - 2 * wall or tall > y1 - y0 - 2 * wall:
            raise ValueError(f"{name} is {wide:.3f} x {tall:.3f} m and does not go in the pistol")
        mesh = board_layout.board_mesh(board, name, (x0 + wall + 0.001, y0 + wall + 0.001, z), X, Y)
        mesh[0].attributes.update(pcb_machine=asdict(made))
        boards.append(mesh)
    ends = {"fire": "trigger", "bag": "trigger", "shot": "lens"}
    for c in design.connectors:
        c.part = part(ends[c.name])
    boards[0][0].attributes.update(role="circuit-board", fab_revision=board_layout.fabrication_key(board_layout.fabrication_files(routed)), pcb_machine=asdict(design))
    m.parts += [*boards[0], *boards[1]]
    return _held(m)
