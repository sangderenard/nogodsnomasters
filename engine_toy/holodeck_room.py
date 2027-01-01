"""The holodeck: a sealed room whose walls, ceiling and floor are screens, and whose whole -x wall is its door.

Everything it does is done by the machines in the rack outside it (holodeck_machines). This is the room round them: the
pit under the floor, the shell, a screen on both faces of every wall, the four wide cameras behind the walls, the wall that
hydraulics lift away, and the button and the remote inside. `level` stands it in a map (blank_map.py --room holodeck_room X Y Z): its
parts, the poses its wall moves in, what is solid of it, and the programs its machines run there.

Room coordinates: the middle of the room is x = z = 0 and y = 0 is the ground outside. The floor at rest is `PIT` above it.
"""

from __future__ import annotations

import shutil
from dataclasses import asdict
from pathlib import Path

import numpy as np

import avatar_battery
import avatar_card
import avatar_cord
import avatar_pack
import board_layout
import cable_factory
import chip_products
import connector_bin as cbin
import display_panel
import holodeck_machines as machines
import holodeck_rows as laws
import laser_pistol
import led_parts
import print_labels
import rack_power
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from room_parts import _box

IDENTITY = "holodeck"
PIT, HALF, HEIGHT, WALL = 0.42, laws.ROOM / 2, laws.HEIGHT, 0.14
OUT, TOP = HALF + WALL, PIT + HEIGHT
EYE = 1.48                              # the wall cameras' height over the floor at rest
ARM_Z, ROD_Z = OUT + 0.10, OUT + 0.19   # the lifting arms and the cylinders, either side of the room
STEPS, TREAD = 3, 0.30
TRAY = PIT - 0.13                       # the cable tray's floor
RACK_AT = (-0.15, 0.0, OUT + 1.10)      # its links hang behind it, each a lane further back: the last 1.066 m from its panels
STATION = (-0.80, PIT + 1.50, HALF)     # the buttons inside, on the +z wall, clear of the wall that closes
# While the ground moves it holds whoever walks at the room's middle, and an arm is 1.65 m long: nobody reaches the buttons
# from there, and that is meant. Their walking also walks the body outside (BODY), which can press the rack's.
BODY = (-3.6, 0.0, 2.6)
BATTERY_PLACE, STAND_PLACE = "Avatar battery", "Avatar battery stand"
BODY_PLACE, FACING = "Player two body", (0.581, 0.0, -0.814)      # its placement in the level, and where it looks at first (the map's first look)
CORD_ROUND = ("rack", "step 1")  # what its cord lies round
SCREEN = "electroreactive-film"
MIDDLE = HALF + WALL / 2                # half way through a wall: its panel's middle, and the cable tray's under it
BODIES = ("wall", "upper_arms", "lower_arms", "barrels", "rods")       # holodeck_door's poses, in its order

X, Y, Z = np.eye(3)
BAY_AT, BAY_FACES = (0.0, 0.10, HALF - 0.45), np.column_stack([X, -Z, Y])      # the membrane's electronics, their sockets to the +z tray
#: each screen's face: its middle in the room, right and up as who looks at it sees them, half its width and height
FACES = {
    "wall +x": ((HALF, PIT + HEIGHT / 2, 0), Z, Y, HALF, HEIGHT / 2), "wall -x": ((-HALF, PIT + HEIGHT / 2, 0), -Z, Y, HALF, HEIGHT / 2),
    "wall +z": ((0, PIT + HEIGHT / 2, HALF), -X, Y, HALF, HEIGHT / 2), "wall -z": ((0, PIT + HEIGHT / 2, -HALF), X, Y, HALF, HEIGHT / 2),
    "ceiling": ((0, TOP, 0), X, Z, HALF, HALF), "ground": ((0, PIT, 0), X, -Z, HALF, HALF),
    "out +x": ((OUT, PIT + HEIGHT / 2, 0), -Z, Y, HALF, HEIGHT / 2), "out -x": ((-OUT, PIT + HEIGHT / 2, 0), Z, Y, HALF, HEIGHT / 2),
    "out +z": ((0, PIT + HEIGHT / 2, OUT), X, Y, HALF, HEIGHT / 2), "out -z": ((0, PIT + HEIGHT / 2, -OUT), -X, Y, HALF, HEIGHT / 2),
}
#: where each lies in the projector's one picture, in pixels: x, y, width, height
PICTURE = (2560, 1488)
REGIONS = {
    "wall +x": (0, 0, 640, 480), "wall -x": (640, 0, 640, 480), "wall +z": (1280, 0, 640, 480), "wall -z": (1920, 0, 640, 480),
    "ground": (0, 480, 768, 768), "ceiling": (768, 480, 640, 640),
    "out +x": (1408, 480, 512, 384), "out -x": (1920, 480, 512, 384), "out +z": (1408, 864, 512, 384), "out -z": (1920, 864, 512, 384),
    "stand front": (0, 1248, 320, 240), "stand back": (320, 1248, 320, 240),
}
FACES |= {"stand front": FACES["wall -z"], "stand back": FACES["out -z"]}         # the copy on the stand is shown what that wall is
OUTER = tuple(name for name in REGIONS if name.startswith("out")) + ("stand back",)
SURFACES = {"ground": 0, "wall -x": 1, "wall +x": 2, "wall -z": 3, "wall +z": 4, "ceiling": 5, "stand front": 3}      # the shader's numbers


def _place(xy, z):
    """A point of the wall's linkage (holodeck_rows), which is measured from the floor at rest."""
    return float(xy[0]), float(xy[1]) + PIT, float(z)


def _bar(identity, p0, p1, half_width, half_depth, material, **attributes):
    a, b = np.asarray(p0, float), np.asarray(p1, float)
    along = (b - a) / np.linalg.norm(b - a)
    across = np.cross(Z if abs(along[2]) < 0.9 else Y, along)
    across /= np.linalg.norm(across)
    return cbin._box(identity, (a + b) / 2, (np.linalg.norm(b - a) / 2, half_width, half_depth),
                     (along, across, np.cross(along, across)), material, **attributes)


#: the room's five panels (display_panel): where each hangs, its middle, right and up, its size, and the pictures on its faces
PANELS = {
    "panel_px": ((MIDDLE, PIT + HEIGHT / 2, 0), Z, Y, (2 * HALF, HEIGHT), "wall +x", "out +x"),
    "panel_pz": ((0, PIT + HEIGHT / 2, MIDDLE), -X, Y, (2 * HALF, HEIGHT), "wall +z", "out +z"),
    "panel_nz": ((0, PIT + HEIGHT / 2, -MIDDLE), X, Y, (2 * HALF, HEIGHT), "wall -z", "out -z"),
    "panel_top": ((0, TOP + WALL / 2, 0), -X, -Z, (2 * HALF, 2 * HALF), "ceiling", None),
    "wall_panel": ((-MIDDLE, PIT + HEIGHT / 2, 0), -Z, Y, (2 * HALF, HEIGHT), "wall -x", "out -x"),
}


#: the reference copy the five are made from, on a stand well clear of the room, with its screens stood off it: its middle, its size, how far off
REFERENCE, REFERENCE_SIZE, APART = (-4.5, 1.10, -7.0), (2.0, 1.5), 0.30


def exhibit():
    """The reference copy and its stand."""
    m = _machine("display-panel-stand", "Display panel stand", "Holds the reference copy at eye height, open to look into.")
    w, h = REFERENCE_SIZE[0] / 2, REFERENCE_SIZE[1] / 2
    low = -REFERENCE[1]
    for side, s in (("left", -1.0), ("right", 1.0)):
        x = sorted((s * (w + 0.004), s * (w + 0.044)))
        m.parts += [_box(f"{m.identity}.post_{side}", (x[0], low + 0.03, -0.02), (x[1], h * 0.6, 0.02), "steel-plate", role="stand-post"),
                    _box(f"{m.identity}.foot_{side}", (x[0], low, -0.45), (x[1], low + 0.03, 0.45), "steel-plate", role="stand-foot")]
        for face, f in (("front", 1.0), ("back", -1.0)):          # the arms the screens hang on, off the frame
            z = sorted((f * 0.02, f * (WALL / 2 + APART)))
            m.parts.append(_box(f"{m.identity}.arm_{face}_{side}", (x[0], h * 0.6 - 0.02, z[0]), (x[1], h * 0.6, z[1]), "steel-plate", role="stand-arm"))
    return [Placement("reference", display_panel.reference(*REFERENCE_SIZE, apart=APART), REFERENCE), Placement("reference_stand", _held(m), REFERENCE)]


def _panels():
    for place, (middle, right, up, size, *_) in PANELS.items():
        yield Placement(place, display_panel.reference(*size, f"holodeck-{place.replace('_', '-')}", sealed=True), tuple(middle),
                        np.column_stack([right, up, np.cross(right, up)]))


def _held(m):
    m.lines += [_contact(f"{m.identity}.holds_{p.identity.rpartition('.')[2]}", m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return m


def shell():
    """All that stands still: the pit, three walls, the ceiling, their screens and cameras, the steps, what the arms hang on."""
    m = _machine("holodeck-shell", "Holodeck shell", "The pit, and the frame three walls and the ceiling hang in.")
    at = lambda name: f"{m.identity}.{name}"          # noqa: E731
    box = lambda name, low, high, material, role: m.parts.append(_box(at(name), low, high, material, role=role))   # noqa: E731
    box("pit_base", (-OUT, 0, -OUT), (OUT, 0.06, OUT), "steel-plate", "pit-base")
    # behind each skirt a tray, open to the outside: what the panels' undersides are plugged into runs in it
    thin = HALF + 0.02
    for name, low, high in (("north", (-OUT, 0.06, -thin), (OUT, PIT, -HALF)), ("south", (-OUT, 0.06, HALF), (OUT, PIT, thin)),
                            ("east", (HALF, 0.06, -HALF), (thin, PIT, HALF)), ("west", (-OUT, 0.06, -HALF), (-HALF, PIT, HALF)),
                            ("north_tray", (-OUT, TRAY - 0.01, -OUT), (OUT, TRAY, -thin)), ("south_tray", (-OUT, TRAY - 0.01, thin), (OUT, TRAY, OUT)),
                            ("east_tray", (thin, TRAY - 0.01, -HALF), (OUT, TRAY, HALF))):
        box(f"pit_skirt_{name}", low, high, "black_matte_paint", "pit-skirt")
    # an actuator under every fourth patch corner; the membrane on them is the level's (`level`), bent by the floor machine
    grid = np.arange(-1.75, 2.0, 0.5)
    for i, x in enumerate(grid):
        for k, z in enumerate(grid):
            m.parts.append(cbin._lathe(at(f"actuator_{i}_{k}"), (x, 0.06, z), (0, 1, 0), [(0, 0.05), (0.20, 0.05), (0.20, 0.03), (0.33, 0.03)],
                                       "steel-plate", role="floor-actuator", segments=12))
    # the posts the walls stand between, and the ring round the ceiling, hollow over the +z wall for the ceiling's cords
    for name, s in (("n", -1.0), ("p", 1.0)):
        z = sorted((s * HALF, s * OUT))
        box(f"post_{name}", (HALF, 0.06, z[0]), (OUT, TOP + WALL, z[1]), "black_matte_paint", "corner-post")
    box("ring_nz", (-HALF, TOP, -OUT), (HALF, TOP + WALL, -HALF), "black_matte_paint", "roof-ring")
    box("ring_px", (HALF, TOP, -HALF), (OUT, TOP + WALL, HALF), "black_matte_paint", "roof-ring")
    box("ring_pz", (-HALF, TOP, OUT - 0.01), (HALF, TOP + WALL, OUT), "black_matte_paint", "roof-ring")
    box("ring_pz_lid", (-HALF, TOP + WALL - 0.01, HALF), (HALF, TOP + WALL, OUT - 0.01), "black_matte_paint", "roof-ring")
    # what the lifting wall's panel is fed through: it is joined up when the wall is down, and dead when it is not
    box("dock", (-OUT + 0.02, PIT - 0.035, 1.55), (-HALF - 0.02, PIT - 0.001, 1.95), "aluminium", "panel-dock")
    for name, centre, into in (("px", (HALF, PIT + EYE, 0), -X), ("pz", (0, PIT + EYE, HALF), -Z), ("nz", (0, PIT + EYE, -HALF), Z)):
        m.parts.append(cbin._lathe(at(f"camera_{name}"), centre, into, [(0, 0.016), (0.004, 0.013)], "clear-glass", role="camera-lens"))
    for k in range(STEPS):
        box(f"step_{k + 1}", (-OUT - TREAD * (STEPS - k), 0, -0.9), (-OUT - TREAD * (STEPS - k - 1), PIT / STEPS * (k + 1), 0.9), "steel-plate", "step")
    # either side: the plate the arms and the cylinder turn on, tied over the roof
    for side, s in (("n", -1.0), ("p", 1.0)):
        z = sorted((s * (OUT + 0.012), s * (OUT + 0.055)))
        box(f"buttress_{side}", (-1.62, PIT + 1.02, z[0]), (-1.02, TOP + WALL + 0.10, z[1]), "steel-plate", "trunk-buttress")
        roof = sorted((s * 1.70, s * (OUT + 0.055)))
        box(f"buttress_{side}_roof", (-1.62, TOP + WALL, roof[0]), (-1.02, TOP + WALL + 0.10, roof[1]), "steel-plate", "trunk-buttress")
        for name, xy, reach in (("upper", laws.UPPER, ARM_Z + 0.05), ("lower", laws.LOWER, ARM_Z + 0.05), ("base", laws.BASE, ROD_Z + 0.07)):
            m.parts.append(cbin._lathe(at(f"pivot_{name}_{side}"), _place(xy, s * (OUT + 0.05)), (0, 0, s), [(0, 0.024), (reach - OUT - 0.05, 0.024)],
                                       "nickel-plate", role="hinge-pin", segments=20))
        hose = [(0.55, 0.30, OUT + 0.16), (-1.18, 0.30, OUT + 0.16), (-1.18, PIT + laws.BASE[1] - 0.05, s * ROD_Z)] if s > 0 else [
            (0.55, 0.22, OUT + 0.20), (OUT + 0.10, 0.22, OUT + 0.20), (OUT + 0.10, 0.22, -OUT - 0.19), (-1.18, 0.22, -OUT - 0.19),
            (-1.18, PIT + laws.BASE[1] - 0.05, s * ROD_Z)]
        m.parts.append(cbin._tube(at(f"hose_{side}"), hose, 0.016, "black-nylon", role="hydraulic-hose"))
    return _held(m)


def lifting(body):
    """One of the bodies the door's linkage moves, as it hangs with the wall shut."""
    m = _machine(f"holodeck-{body.replace('_', '-')}", f"Holodeck {body.replace('_', ' ')}", "A part of the wall that hydraulics lift away.")
    at = lambda name: f"{m.identity}.{name}"          # noqa: E731
    lug = tuple(laws.UPPER[k] + laws.LUG * (laws.PIN_U[k] - laws.UPPER[k]) for k in (0, 1))
    base, tip = np.array(laws.BASE), np.array(lug)
    end = base + (tip - base) * 0.80                  # where the barrel ends with the rod drawn in
    if body == "wall":
        m.parts += [_box(at("post_n"), (-OUT, PIT, -OUT), (-HALF, TOP + WALL, -HALF), "black_matte_paint", role="trunk-wall"),
                    _box(at("post_p"), (-OUT, PIT, HALF), (-HALF, TOP + WALL, OUT), "black_matte_paint", role="trunk-wall"),
                    _box(at("lintel"), (-OUT, TOP, -HALF), (-HALF, TOP + WALL, HALF), "black_matte_paint", role="trunk-wall"),
                    cbin._lathe(at("camera_nx"), (-HALF, PIT + EYE, 0), (1, 0, 0), [(0, 0.016), (0.004, 0.013)], "clear-glass", role="camera-lens")]
    for side, s in (("n", -1.0), ("p", 1.0)):
        if body == "wall":
            for name, xy in (("upper", laws.PIN_U), ("lower", laws.PIN_L)):
                m.parts.append(_bar(at(f"clevis_{name}_{side}"), _place((xy[0] + 0.045, xy[1]), s * (OUT - 0.02)), _place((xy[0] + 0.045, xy[1]), s * (OUT + 0.045)),
                                    0.05, 0.05, "steel-plate", role="trunk-clevis"))
                m.parts.append(cbin._lathe(at(f"pin_{name}_{side}"), _place(xy, s * (OUT + 0.04)), (0, 0, s), [(0, 0.022), (0.11, 0.022)],
                                           "nickel-plate", role="hinge-pin", segments=20))
        elif body == "upper_arms":
            m.parts.append(_bar(at(f"arm_{side}"), _place(laws.UPPER, s * ARM_Z), _place(laws.PIN_U, s * ARM_Z), 0.042, 0.026, "steel-plate", role="trunk-arm"))
            m.parts.append(cbin._lathe(at(f"lug_{side}"), _place(lug, s * (ARM_Z + 0.02)), (0, 0, s), [(0, 0.020), (0.10, 0.020)],
                                       "nickel-plate", role="hinge-pin", segments=20))
        elif body == "lower_arms":
            m.parts.append(_bar(at(f"arm_{side}"), _place(laws.LOWER, s * ARM_Z), _place(laws.PIN_L, s * ARM_Z), 0.036, 0.024, "steel-plate", role="trunk-arm"))
        elif body == "barrels":
            m.parts.append(_bar(at(f"barrel_{side}"), _place(base, s * ROD_Z), _place(end, s * ROD_Z), 0.050, 0.050, "black_anodize", role="hydraulic-cylinder"))
        else:
            m.parts.append(_bar(at(f"rod_{side}"), _place(base + (tip - base) * 0.12, s * ROD_Z), _place(tip, s * ROD_Z), 0.026, 0.026, "nickel-plate",
                                role="hydraulic-rod"))
    return _held(m)


REMOTE_PLACE, REMOTE = "Holodeck remote", "holodeck-remote"
REMOTE_SIZE = np.array((0.076, 0.154, 0.044))
HOOK = np.array((-0.055, -0.008, 0.0145))        # where the remote hangs on the switch's plate, in the plate's own frame
ARMS = laser_pistol.HOOK                         # where the pistol hangs, on a plate of its own
PAIRS = ("dock", "flash", "station_door")       # the plate's wires to the supervisor's terminals
BY_HAND = {"actuator": "hand"}                   # nothing but a hand works them: no servo behind them (automation.py)


def _button(m, field, label, colour, at, cap, **more):
    """A square button on a face that looks along +z."""
    x, y, z = at
    m.parts += [
        _box(f"{m.identity}.bezel_{field}", (x - cap - 0.004, y - cap - 0.004, z), (x + cap + 0.004, y + cap + 0.004, z + 0.004), "black_anodize", role="button-bezel"),
        _box(f"{m.identity}.button_{field}", (x - cap, y - cap, z + 0.004), (x + cap, y + cap, z + 0.014), led_parts.DARK[led_parts.LENS[colour]], role="control-button",
             setting=field, law_column=field, control_label=label, control_role="momentary", led={"form": "button", "colour": colour},
             light_group=f"{m.identity}.button_{field}", **more)]


def station():
    """What is on the wall inside: the wall's own button, wired to the supervisor; the hook-and-loop pad the remote hangs on, with the
    contacts its presses go by; the eye that sees its light; and the pilot lamp of the interior. The pad's lower end stays bare: a
    remote pressed on it is back on the wall."""
    m = _machine("holodeck-station", "Holodeck station", "The interior and the wall, from inside.")
    part = lambda n: f"{m.identity}.{n}"          # noqa: E731
    words = lambda name, text, at, size: print_labels.decal(part(name), text, (*at, 0.013), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), size, ink="pad-white")          # noqa: E731
    m.parts.append(_box(part("plate"), (-0.11, -0.165, 0.0), (0.11, 0.085, 0.012), "steel-plate", role="structure"))
    _button(m, "door_press", "WALL", "red", (0.05, 0.015, 0.012), 0.026)          # as large as a hand's heel: it is found in the dark
    x, half = HOOK[0], REMOTE_SIZE[0] / 2
    m.parts += [
        _box(part("lamp_door_press"), (0.038, 0.003, 0.026), (0.062, 0.027, 0.0262), led_parts.LENS["red"], role="indicator",
             led={"form": "window", "colour": "red"}, light_group=part("button_door_press")),
        words("door_press_label", "WALL", (0.024, -0.045), 0.0075),
        _box(part("pilot"), (0.038, 0.060, 0.012), (0.062, 0.070, 0.0138), led_parts.DARK[led_parts.LENS["green"]], role="structure"),
        _box(part("lamp_interior_press"), (0.039, 0.061, 0.0138), (0.061, 0.069, 0.0141), led_parts.LENS["green"], role="indicator",
             led={"form": "window", "colour": "green"}, light_group=part("lamp_interior_press")),
        words("pilot_label", "INTERIOR", (0.068, 0.0615), 0.0045),
        _box(part("pad"), (x - half - 0.002, -0.088, 0.012), (x + half + 0.002, 0.072, 0.0145), "black-nylon", role="hook-and-loop"),
        *(cbin._lathe(part(f"contact_{k + 1}"), (x + 0.012 * (2 * k - 1), HOOK[1] - 0.05, 0.0135), Z, [(0.0, 0.004), (0.0012, 0.004), (0.0014, 0.0)], "gold-plate", role="dock-contact")
          for k in range(2)),
        cbin._lathe(part("infrared_eye"), (0.092, -0.080, 0.012), Z, [(0.0, 0.006), (0.004, 0.006), (0.008, 0.004), (0.0095, 0.0)], "elastomer", role="infrared-receiver"),
        _box(part("button_put_back"), (x - half - 0.002, -0.148, 0.012), (x + half + 0.002, -0.092, 0.0155), "black-nylon", role="control-button", setting="put_back",
             law_column="put_back", control_label="PUT REMOTE BACK", control_role="momentary", button_spec=dict(BY_HAND)),
        _box(part("arms_plate"), ARMS - (0.155, 0.125, 0.0145), ARMS + (0.155, 0.115, -0.0025), "steel-plate", role="structure"),
        _box(part("arms_pad"), ARMS + (-0.140, 0.008, -0.0025), ARMS + (-0.020, 0.088, 0.0), "black-nylon", role="hook-and-loop"),
        _box(part("button_put_pistol"), ARMS + (0.005, -0.090, -0.0025), ARMS + (0.105, -0.040, 0.001), "black-nylon", role="control-button", setting="put_pistol",
             law_column="put_pistol", control_label="PUT PISTOL BACK", control_role="momentary", button_spec=dict(BY_HAND)),
        words("put_pistol_label", "PISTOL GOES HERE", (ARMS[0] - 0.005, ARMS[1] - 0.106), 0.0050),
        words("put_back_label", "PLEASE RETURN REMOTE", (x - half, -0.160), 0.0042)]
    return _held(m)


def remote():
    """The interior's button, a thing of its own: a case that fits a hand, its board and its timing card behind the button, two cells
    in the grip, an infrared lamp in the nose, a trigger under a finger, and hook tape and contacts on its back."""
    m = _machine(REMOTE, "Holodeck remote", "The interior, from inside, wherever it is taken.")
    part = lambda n: f"{m.identity}.{n}"          # noqa: E731
    w, h, d = REMOTE_SIZE
    x, y, wall = w / 2, h / 2, 0.0015
    m.parts.append(_box(part("case"), (-x, -y, 0.001), (x, y, 0.001 + wall), "black_anodize", role="enclosure"))
    m.parts += [_box(part(f"case_{name}"), low, high, "black_anodize", role="enclosure") for name, low, high in (
        ("front", (-x, -y, d - wall), (x, y, d)), ("left", (-x, -y, 0.001), (-x + wall, y, d)), ("right", (x - wall, -y, 0.001), (x, y, d)),
        ("bottom", (-x, -y, 0.001), (x, -y + wall, d)), ("top", (-x, y - wall, 0.001), (x, y, d)))]
    _button(m, "interior_press", "INTERIOR", "green", (0.0, 0.034, d), 0.026, button_spec=dict(BY_HAND))
    m.parts += [
        print_labels.decal(part("name"), "INTERIOR", (-0.024, -0.014, d + 0.0005), X, Z, 0.0072, ink="pad-white", align="left"),
        print_labels.decal(part("maker"), "HOLODECK", (-0.024, -0.058, d + 0.0005), X, Z, 0.0046, ink="pad-yellow", align="left"),
        cbin._lathe(part("infrared_lamp"), (0.0, y, d / 2), Y, [(0.0, 0.005), (0.003, 0.005), (0.007, 0.003), (0.008, 0.0)], led_parts.DARK[led_parts.LENS["red"]], role="infrared-lamp"),
        _box(part("trigger"), (x, 0.0, 0.014), (x + 0.004, 0.026, 0.030), "elastomer", role="trigger"),
        _box(part("hooks"), (-x + 0.004, -y + 0.004, 0.0), (x - 0.004, y - 0.004, 0.001), "black-nylon", role="hook-and-loop"),
        *(cbin._lathe(part(f"contact_{k + 1}"), (0.012 * (2 * k - 1), -0.05, 0.0012), -Z, [(0.0, 0.004), (0.0014, 0.004), (0.0016, 0.0)], "gold-plate", role="dock-contact") for k in range(2)),
        *(cbin._lathe(part(f"cell_{k + 1}"), (0.013 * (2 * k - 1), -y + 0.006, 0.016), Y, [(0.0, 0.0), (0.0, 0.00525), (0.0435, 0.00525), (0.0436, 0.0019), (0.0445, 0.0019), (0.0445, 0.0)],
                      "cable-band-yellow", role="cell") for k in range(2))]
    design, ((routed, title, machine), (timed, timing, clock)) = machines.loose_boards(machines.HANDSET)
    boards = []
    for board, name, made, z in ((routed, title, machine, 0.024), (timed, timing, clock, 0.007)):
        wide, tall = 0.001 * board.design.height, 0.001 * board.design.width          # they stand on end
        if wide > w - 2 * wall or tall > h - 0.056:
            raise ValueError(f"{name} is {wide:.3f} x {tall:.3f} m and does not go in the remote")
        mesh = board_layout.board_mesh(board, name, (wide / 2, y - 0.003 - tall, z), Y, -X)
        mesh[0].attributes.update(pcb_machine=asdict(made))
        boards.append(mesh)
    ends = {"interior_press": "button_interior_press", "fire": "trigger", "bag": "trigger", "flash": "infrared_lamp", "dock": "contact_1"}
    for c in design.connectors:
        c.part = part(ends[c.name])
    boards[0][0].attributes.update(role="circuit-board", fab_revision=board_layout.fabrication_key(board_layout.fabrication_files(routed)), pcb_machine=asdict(design))
    m.parts += [*boards[0], *boards[1]]
    return _held(m)


def cords(document):
    """What the panels are plugged into: a DVI cord from the projector to each screen, a drive fibre and a report fibre between
    each panel and the Panel Driver, and from each mains inlet a cord to its branch of the trunk in the tray, which the rack's
    breakers feed. A cord leaves its panel downward and runs in the tray, each in a lane of its own."""
    m = _machine("holodeck-cords", "Holodeck cords", "The panels' DVI cords, fibres and mains cords, in the tray under the walls.")
    at = lambda name: f"{m.identity}.{name}"          # noqa: E731
    middle = lambda n: np.asarray(n["reference_position"], float)          # noqa: E731
    place_of = lambda n: n["identity"].split("/")[0]          # noqa: E731
    ups = {**{place: up for place, (_, _, up, *_) in PANELS.items()}, "floor_bay": BAY_FACES[:, 1], "reference": Y}
    corner = lambda x, z, off, y: (x * (MIDDLE - 0.035 + off), y, z * (MIDDLE - 0.035 + off))         # noqa: E731
    outlets, inputs = {}, {}
    for n in document["nodes"]:
        if n.get("screen_outlet"):
            outlets[n["screen_outlet"]] = n
        elif n.get("compute_fiber_owner") == machines.PANELS and n["compute_fiber_port"].partition("_")[0] in ("drive", "glow"):
            way, _, place = n["compute_fiber_port"].partition("_")
            outlets[{"drive": "drive", "glow": "report"}[way], place] = n
        elif place_of(n) in ups and (n.get("dvi_input") or n.get("panel_fibre")):
            inputs[place_of(n), n.get("dvi_input") or n["panel_fibre"]] = n
    runs = [(outlets[name], place, side, name) for place, names in laws.PANELS.items() for side, name in zip(("front", "back"), names) if name]
    runs += [(outlets[way, place], place, way, None) for way in ("drive", "report") for place in laws.PANELS]
    dock = 0
    for lane, (outlet, place, side, screen) in enumerate(runs):
        name, up = f"{place}_{side}", ups[place]
        off, y = 0.009 * (lane % 5) + 0.015, TRAY + 0.010 + 0.010 * (lane // 5)
        back = 0.013 if screen else 0.016
        start = middle(outlet) - (0, 0, back)
        end = middle(inputs[place, side]) - back * up
        if screen:
            axes = (np.cross(up, X), up, X) if abs(up[1]) and place in ("panel_px", "wall_panel") else (X, up, np.cross(X, up))
            m.parts.append(cbin._box(at(f"outlet_plug_{name}"), start, (0.018, 0.007, 0.013), (X, Y, Z), "black_matte_paint", role="dvi-plug",
                                     connected_to=outlet["identity"]))
            if place != "wall_panel":     # that one's plug goes with the wall
                m.parts.append(cbin._box(at(f"panel_plug_{name}"), end, (0.018, 0.013, 0.007), axes, "black_matte_paint", role="dvi-plug",
                                         connected_to=inputs[place, side]["identity"]))
        behind = 0.055 + 0.004 * lane
        line = lambda x, z: corner(x, z, off, y)      # noqa: E731
        run = [start - (0, 0, back), start - (0, 0, behind), (start[0], y, start[2] - behind), (start[0], y, line(0, 1)[2])]
        leave = end - 0.030 * up
        if place == "panel_pz":
            run.append((end[0], y, line(0, 1)[2]))
        elif place == "floor_bay":        # in through the skirt, and down to the bay
            run += [(end[0], y, line(0, 1)[2]), (end[0], y, leave[2] + 0.004 * (lane % 5)), (end[0], end[1], leave[2] + 0.004 * (lane % 5))]
        elif place == "wall_panel":       # as far as the dock: the wall carries the rest away with it
            end = np.array((-MIDDLE, PIT - 0.035, 1.62 + 0.04 * dock))
            dock += 1
            run += [line(-1, 1), (-MIDDLE, y, end[2])]
        elif place == "panel_top":        # along the hollow of the ring to the post, and down it
            run += [line(1, 1), (line(1, 1)[0], leave[1], line(1, 1)[2]), (end[0], leave[1], leave[2])]
        elif place == "reference":        # out of the tray's far end, and over the hall's floor to the stand
            low, out = 0.012 + 0.010 * (lane // 5), -OUT - 0.06 - 0.012 * (lane % 5)
            run += [line(1, 1), line(1, -1), (-1.9, y, line(0, -1)[2]), (-1.9, y, out), (-1.9, low, out), (end[0], low, end[2])]
        else:
            run += [line(1, 1)] + ([(line(1, 0)[0], y, end[2])] if place == "panel_px" else [line(1, -1), (end[0], y, line(0, -1)[2])])
        run.append(tuple(end - back * up) if place != "wall_panel" else tuple(end))
        path = [np.asarray(q, float) for q in run]
        path = [q for k, q in enumerate(path) if not k or np.linalg.norm(q - path[k - 1]) > 0.002]
        m.parts.append(cbin._tube(at(f"dvi_{name}" if screen else f"fibre_{name}"), cable_factory._fillet(path, 0.02), 0.004 if screen else 0.0015,
                                  "black_matte_paint" if screen else "fibre-aqua", role="dvi-cable" if screen else "fibre-cord",
                                  **({"screen": screen} if screen else {"panel": place, "carries": side})))
    # the station's three pairs: down the wall, in through the skirt, along the tray and over to the supervisor's terminals
    for k, field in enumerate(PAIRS):
        block = middle(next(n for n in document["nodes"] if n.get("terminal") == field)) - (0, 0, 0.012)
        x, y, wall = STATION[0] + 0.012 * k, TRAY + 0.034 + 0.006 * k, STATION[2] - 0.003
        lane = corner(0, 1, 0.012 + 0.006 * k, y)[2]
        run = [(x, STATION[1] - 0.160, wall), (x, y, wall), (x, y, lane), (block[0], y, lane), (block[0], y, block[2] - 0.045 - 0.006 * k),
               (block[0], block[1], block[2] - 0.045 - 0.006 * k), tuple(block)]
        m.parts.append(cbin._tube(at(f"{field}_pair"), cable_factory._fillet([np.asarray(q, float) for q in run], 0.012), 0.002, "black_matte_paint",
                                  role="signal-pair", carries=field))
    # the mains trunk under each panel's inlets, and a cord up to each
    for n in [n for n in document["nodes"] if n.get("part_role") == "power-inlet" and place_of(n) in ups]:
        place, name = n["identity"].split("/")[:2]
        up = ups[place]
        end = middle(n) - 0.004 * up
        k = ("screen_mains", "lamp_mains", "glass_mains").index(name)
        if place == "wall_panel":         # it lifts away with the wall: its feed ends in a contact block the wall comes down on
            dock_at = np.array((end[0], end[1] - 0.002, end[2]))
            m.parts.append(_box(at(f"mains_dock_{name}"), dock_at - (0.022, 0.030, 0.022), dock_at + (0.022, 0.0, 0.022), "black-nylon", role="mains-dock"))
            low = TRAY + 0.012 + 0.010 * k
            m.parts.append(cbin._tube(at(f"{place}_{name}_cord"), cable_factory._fillet([np.asarray(q, float) for q in (
                dock_at - (0, 0.030, 0), (dock_at[0], low, dock_at[2]), (dock_at[0], low, -MIDDLE - 0.03), (-HALF + 0.02, low, -MIDDLE - 0.03))], 0.02),
                0.0045, "black-nylon", role="mains-cord"))
            continue
        m.parts += cbin.iec_c13(at(f"{place}_{name}"), end, -up, Y if place == "floor_bay" else np.cross(PANELS[place][1], up) if place in PANELS else Z)
        leave = end - 0.030 * up
        post = MIDDLE - 0.055 - 0.012 * k          # the ceiling's come down the corner post, beside the pictures'
        to = {"panel_top": [(end[0], leave[1], post), (post, leave[1], post), (post, TRAY + 0.03, post), (post, TRAY + 0.03, MIDDLE + 0.03)], "floor_bay": [leave - 0.06 * up, (end[0], TRAY + 0.02, MIDDLE + 0.02)], "reference": [(end[0], 0.012, end[2]), (-1.7, 0.012, -OUT - 0.14), (-1.7, TRAY + 0.02, -OUT - 0.14), (-1.7, TRAY + 0.02, -OUT + 0.005)]}
        m.parts.append(cbin._tube(at(f"{place}_{name}_cord"), [leave, *to.get(place, [(end[0], TRAY + 0.035, end[2])])], 0.0045, "black-nylon", role="mains-cord"))
    for name, low, high in (("px", (MIDDLE + 0.02, TRAY, -HALF), (OUT - 0.005, TRAY + 0.035, HALF)), ("pz", (-HALF, TRAY, MIDDLE + 0.02), (HALF, TRAY + 0.035, OUT - 0.005)),
                            ("nz", (-HALF, TRAY, -OUT + 0.005), (HALF, TRAY + 0.035, -MIDDLE - 0.02))):
        m.parts.append(_box(at(f"trunk_{name}"), low, high, "aluminium", role="mains-trunk"))
    # the breakers' copper: the line in from a floor box behind the rack, and the branches out to the trunk
    for n in [n for n in document["nodes"] if n.get("terminal")]:
        p = middle(n) - (0, 0, 0.012)
        owner = n["identity"].rpartition("/")[2].rpartition(".")[0]
        if (owner, n["terminal"]) == (machines.CHARGER, "leg_volts"):
            continue                      # the other end of the breakers' own run to it
        if n["terminal"] == "leg_volts":
            to = middle(next(m for m in document["nodes"] if m["identity"].endswith(f"{machines.CHARGER}.leg_volts_block"))) - (0, 0, 0.012)
            run = [p, p - (0, 0, 0.09), (p[0], to[1], p[2] - 0.09), (to[0], to[1], p[2] - 0.09), to] if abs(p[0] - to[0]) > 0.01 else [p, p - (0, 0, 0.09), to - (0, 0, 0.09), to]
        elif owner == machines.CHARGER:   # down behind the rack, over the floor to the post, and up it into the breakout box
            k = ("asks", "supply_a").index(n["terminal"])
            post, back, low = np.asarray(avatar_pack.POST, float), p[2] - 0.15 - 0.03 * k, 0.014 + 0.026 * k
            side = -0.62 - 0.03 * k       # clear of the rack's side
            run = [p, (p[0], p[1], back), (side, p[1], back), (side, low, back), (side, low, post[2] - 0.20), (post[0] - 0.05 + 0.1 * k, low, post[2] - 0.20),
                   (post[0] - 0.05 + 0.1 * k, low, post[2] - 0.055), (post[0] - 0.05 + 0.1 * k, avatar_pack.PLUG_HEIGHT - 0.10, post[2] - 0.055)]
        elif n["terminal"] == "line_v":
            box = np.array((p[0], 0.0, p[2] - 0.10))
            m.parts.append(_box(at("mains_floor_box"), box - (0.05, 0.0, 0.04), box + (0.05, 0.07, 0.04), "steel-plate", role="floor-box"))
            run = [p, p - (0, 0, 0.10), box + (0, 0.07, 0)]
        else:
            run = [p, p - (0, 0, 0.13), (p[0], TRAY + 0.02, p[2] - 0.13), (p[0], TRAY + 0.02, OUT - 0.005)]
        m.parts.append(cbin._tube(at(f"{n['identity'].rpartition('/')[2].rpartition('.')[0]}_{n['terminal']}_conduit"), cable_factory._fillet([np.asarray(q, float) for q in run], 0.05), 0.012, "black-nylon", role="mains-cord"))
    # the two strips the machines of the rack are plugged into, each with its own cord to a receptacle in the mains box behind the rack
    for name, strip, face, into in (("strip", "power-strip.body", box + (-0.05, 0.035, 0.0), X), ("aux_strip", "aux-strip-0.body", box + (0.0, 0.035, -0.04), Z)):
        body = next(n for n in document["nodes"] if n["identity"].startswith("rack/") and n["identity"].endswith(strip))
        c, h = middle(body), np.asarray(body.get("body_half_extent_m") or body.get("half_extent_m"), float)
        m.parts += cbin.nema_receptacle(at(f"{name}_receptacle"), face, -into, amps=15)
        plug = face - 0.008 * into
        m.parts += cbin.nema_plug(at(f"{name}_plug"), plug, -into, amps=15)
        foot = np.array((c[0], c[1] - h[1] - 0.004, c[2]))
        cord = rack_power._route_cord(at(f"{name}_cord"), foot, plug - 0.064 * into)
        cord.attributes.update(plug="NEMA-5-15P", amps=15, fed_from=at(f"{name}_receptacle"))
        m.parts.append(cord)
    return Placement("cords", _held(m), (0, 0, 0))


#: the box behind the rack where the trunk from the service cabinet comes apart into its fibres, and how far out on the floor it comes along
FAN, LANE = np.array((-0.82, 0.16, OUT + 0.10)), 2.55


def _from_cabinet(document):
    """The fibres from that box to the sockets on the rack whose other end is in the service cabinet."""
    import connector_bin as cbin
    from light_table_parts import _machine
    from room_parts import _box

    m = _machine("holodeck-cabinet-links", "Cabinet links", "A trunk's breakout box, and a fibre from it to each machine that talks with the service cabinet.")
    sockets = {(n.get("compute_fiber_owner", n["placement"]).rpartition("/")[2], n["compute_fiber_port"]): n for n in document["nodes"] if n.get("compute_fiber_port")}
    m.parts.append(_box("fan_out", FAN - (0.05, 0.09, 0.03), FAN + (0.05, 0.09, 0.03), "black_anodize", role="fibre-breakout", fibres=len(machines.TO_CABINET)))
    for k, (writer, reader, _) in enumerate(machines.TO_CABINET):
        name, _, field = (writer if writer.partition(".")[0] in machines.BY_NAME else reader).partition(".")
        if name == writer.partition(".")[0]:
            field = machines.sockets(machines.BY_NAME[name], field)[[c[1] for c in machines.CABLES if c[0] == writer].index(reader)]
        end = sockets[name, field]
        at = np.asarray(end["reference_position"], float)
        plug = cbin.lc_plug(f"cabinet_{k + 1}", at, (0, 0, -1), (0, 1, 0))
        plug[0].attributes.update(connected_to=end["identity"], direction=[0, 0, -1], service_connector="lc-plug")
        m.parts += plug
        back, x, y = at[2] - 0.050 - 0.003 * k, -0.57 - 0.0045 * k, FAN[1] + 0.075 - 0.011 * k
        m.parts.append(cbin._tube(f"cabinet_fibre_{k + 1}", cable_factory._fillet([np.asarray(q, float) for q in (
            at - (0, 0, 0.027), (at[0], at[1], back), (x, at[1], back), (x, y, back), (FAN[0] + 0.05, y, back), (FAN[0] + 0.05, y, FAN[2]))], 0.012), 0.0023, "fibre-aqua",
            role="compute-optical-fiber", carries=f"{writer} > {reader}"))
    return Placement("cabinet_links", _held(m), (0, 0, 0))


def trunk(at):
    """The trunk itself, over the level's floor: from a gland in the cabinet's side to the box behind the rack that stands at `at`."""
    import connector_bin as cbin
    from light_table_parts import _machine
    from map_service_cabinet import HALF_WIDTH, MAP_POSITION

    gland = np.asarray(MAP_POSITION, float) + (HALF_WIDTH, 0.12, -0.40)
    fan, lane = np.asarray(at, float) + FAN, at[2] + LANE
    m = _machine("holodeck-trunk", "Cabinet trunk", "An armoured fibre trunk between the service cabinet and the holodeck's rack.")
    run = [gland + (0.030, 0, 0), gland + (0.16, 0, 0), gland + (0.16, 0.009 - gland[1], 0), (gland[0] + 0.16, 0.009, lane), (fan[0] - 0.10, 0.009, lane),
           (fan[0] - 0.10, 0.009, fan[2]), (fan[0] - 0.10, fan[1], fan[2]), (fan[0] - 0.05, fan[1], fan[2])]
    m.parts = [cbin._lathe("gland", gland, X, [(0.0, 0.020), (0.010, 0.020), (0.012, 0.014), (0.034, 0.012)], "black-nylon", role="cable-gland"),
               cbin._tube("trunk", cable_factory._fillet([np.asarray(q, float) for q in run], 0.07), 0.008, "black-nylon", role="fibre-trunk", fibres=len(machines.TO_CABINET))]
    return _held(m)


def room():
    """The room, its rack and its hydraulic unit as one machine."""
    import rack_parts

    bay = tuple(np.add(RACK_AT, (rack_parts.OUTSIDE_HALF + 0.02, 0.0, -0.35)))
    parts = [Placement("shell", shell(), (0, 0, 0)), *_panels(), *exhibit(), *(Placement(body, lifting(body), (0, 0, 0)) for body in BODIES),
                        Placement("station", station(), STATION, yaw(np.pi)),
                        Placement("floor_bay", display_panel.bay(laws.ROOM - 0.5, laws.ROOM, "holodeck-floor-bay"), BAY_AT, BAY_FACES),
                        Placement("rack", machines.rack_of_units(), RACK_AT),
                        Placement("hydraulics", machines.hydraulic_bay(), bay), Placement("umbilical", avatar_pack.harness(), avatar_pack.POST)]
    document = compose(parts)
    document = compose([*parts, cords(document), _from_cabinet(document)])
    for n in document["nodes"]:         # nothing that hangs behind the rack may come through the wall
        if n["identity"].startswith("rack/") and "sweep_points_m" in n:
            z = n["reference_position"][2] + min(p[2] for p in n["sweep_points_m"])
            if z < OUT:
                raise ValueError(f"{n['identity']} comes {OUT - z:.3f} m into the wall")
    return AssembledMachine(IDENTITY, "Holodeck", "A room whose every wall is a screen, on a floor that is the ground it shows.", document)


#: what a walker meets of it, low and high corners; the wall's own goes with its pose
SOLID = (
    ("pit", (-OUT, 0, -OUT), (OUT, PIT, OUT)), ("wall +x", (HALF, PIT, -OUT), (OUT, TOP, OUT)),
    ("wall -z", (-HALF, PIT, -OUT - 0.06), (HALF, TOP, -HALF)), ("wall +z", (-HALF, PIT, HALF), (HALF, TOP, OUT + 0.06)),
    ("ceiling", (-HALF, TOP, -HALF), (HALF, TOP + WALL, HALF)),
    *((f"step {k + 1}", (-OUT - TREAD * (STEPS - k), 0, -0.9), (-OUT - TREAD * (STEPS - k - 1), PIT / STEPS * (k + 1), 0.9)) for k in range(STEPS)),
    ("battery stand", tuple(np.add(avatar_pack.STAND, (-0.20, 0, -0.01))), tuple(np.add(avatar_pack.STAND, (0.20, avatar_pack.SHELF, 0.09)))),
    ("umbilical post", tuple(np.add(avatar_pack.POST, (-0.08, 0, -0.06))), tuple(np.add(avatar_pack.POST, (0.08, 1.06, 0.06)))),
    ("reference", (REFERENCE[0] - 1.05, 0, REFERENCE[2] - 0.45), (REFERENCE[0] + 1.05, 1.9, REFERENCE[2] + 0.45)),
    ("rack", (RACK_AT[0] - 0.32, 0, OUT + 0.06), (RACK_AT[0] + 0.72, 1.78, RACK_AT[2])),        # no further than its panels, or a hand meets it first
)
DOOR_SOLID = ((-OUT, PIT, -OUT), (-HALF, TOP + WALL, OUT))


def membrane():
    """The floor's drawn mesh as it lies before its machine has bent it: as many vertices as the machine's mesh has."""
    n = laws.CORNERS - 1
    at = np.linspace(-HALF, HALF, n + 1)
    corner = lambda i, k: (at[i], 0.0, at[k])         # noqa: E731
    points = [p for i in range(n) for k in range(n) for p in (corner(i, k), corner(i, k + 1), corner(i + 1, k), corner(i + 1, k), corner(i, k + 1), corner(i + 1, k + 1))]
    normals = [(0.0, 1.0, 0.0)] * len(points)
    for i in range(n):
        for a, b, normal in (((at[i + 1], -HALF), (at[i], -HALF), (0, 0, -1)), ((at[i], HALF), (at[i + 1], HALF), (0, 0, 1)),
                             ((-HALF, at[i]), (-HALF, at[i + 1]), (-1, 0, 0)), ((HALF, at[i + 1]), (HALF, at[i]), (1, 0, 0))):
            top, low = [(p[0], 0.0, p[1]) for p in (a, b)], [(p[0], -0.02, p[1]) for p in (a, b)]
            points += [top[0], low[0], top[1], top[1], low[0], low[1]]
            normals += [normal] * 6
    return np.array(points), np.array(normals, float)


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    """The room stood in a map at `at`, its moving bodies in the poses `seat` gives them."""

    def __init__(self, at, products):
        self.at, self.products = np.asarray(at, float), products
        # who walks outside while the player walks inside: the avatar on the card, and where its eye is at first
        self.players = [(avatar_card.Card("Player two", body="walker", wears="pack"), tuple(self.at + BODY + (0, avatar_card.SEAT_EYE, 0)))]
        self.placements = [Placement(IDENTITY, room(), tuple(at)), Placement(STAND_PLACE, avatar_pack.stand(), tuple(self.at + avatar_pack.STAND)),
                           Placement(BATTERY_PLACE, avatar_pack.battery(), tuple(self.at + avatar_pack.STOOD_AT), tuple(map(tuple, avatar_pack.STOOD.T))),
                           Placement(REMOTE_PLACE, remote(), tuple(self.at + STATION + HOOK * (-1, 1, -1)), yaw(np.pi)),
                           Placement(laser_pistol.PLACE, laser_pistol.pistol(), tuple(self.at + STATION + ARMS * (-1, 1, -1)), yaw(np.pi))]
        self.placements.append(Placement("Holodeck trunk", trunk(self.at), (0.0, 0.0, 0.0)))
        self.floor_part, self.cord_part = f"{IDENTITY}/floor/membrane", f"{IDENTITY}/umbilical/cord"
        self.first_seat = (*self.players[0][1], *FACING)
        self.plug = avatar_pack.plug_at(self.at)

    def seat(self, first_pose):
        """Give the moving bodies their poses -> the next free one."""
        self.poses = {body: first_pose + k for k, body in enumerate(BODIES)}
        self.poses["wall_panel"] = self.poses["wall"]
        first_pose += len(BODIES)
        glass = (*machines.GLASS, *machines.POINTERS)
        self.glass = {part: first_pose + k for k, part in enumerate(glass)}
        first_pose += len(glass)
        # its battery's, as the gear law gives them: the pack, its breaker's handle, its lamps
        self.battery = {name: first_pose + k for k, name in enumerate((avatar_pack.PACK, avatar_pack.HANDLE, *avatar_pack.LIT))}
        self.remote_pose = first_pose + len(self.battery)
        self.pistol_pose = self.remote_pose + 1
        self.body_pose = self.pistol_pose + 1       # the avatar's own comes next (blank_map_render)
        return self.body_pose

    def items(self):
        """What of the room's goes in an inventory. First the avatar's battery. The avatar has it at first, and its own machine shows it."""
        at = self.at + avatar_pack.STOOD_AT
        yield {"part": f"{BATTERY_PLACE}/{avatar_pack.PACK}.case", "label": "Avatar battery", "pose": self.battery[avatar_pack.PACK],
               "position": (at + (0.0, 0.10, 0.022)).tolist(), "radius": 0.24, "low": (at + (-0.24, -0.28, 0.0)).tolist(), "high": (at + (0.24, 0.29, 0.046)).tolist(),
               "kind": "avatar-battery", "worn_by": self.players[0][0].seat}
        # and the remote, which hangs on its wall: a hand takes it by the grip
        at, half = self.at + STATION + HOOK * (-1, 1, -1), REMOTE_SIZE / 2
        yield {"part": f"{REMOTE_PLACE}/{REMOTE}.case", "label": "Holodeck remote", "pose": self.remote_pose,
               "position": (at + (0.0, -0.045, -half[2])).tolist(), "radius": 0.042, "low": (at - (half[0], half[1], 2 * half[2])).tolist(), "high": (at + (half[0], half[1], 0.0)).tolist(),
               "kind": "holodeck-remote"}
        # and the pistol beside it, by its grip
        at = self.at + STATION + ARMS * (-1, 1, -1)
        yield {"part": f"{laser_pistol.PLACE}/{laser_pistol.NAME}.case", "label": "Laser pistol", "pose": self.pistol_pose,
               "position": (at + (0.113, -0.050, -0.026)).tolist(), "radius": 0.055, "low": (at + (-0.120, -0.106, -0.054)).tolist(), "high": (at + (0.141, 0.099, 0.0)).tolist(),
               "kind": "laser-pistol"}

    def gear(self, items, seats, crowd):
        """What the avatar's machine is told of its battery: `items` and `seats` are where the level's lists have each."""
        worn, off = avatar_pack.as_worn(self.at)
        if crowd != machines.CROWD:
            raise ValueError(f"The level's inventory counts {crowd} people, and the remote reads {machines.CROWD}")
        self.remote_item, self.pistol_item = items[f"{REMOTE_PLACE}/{REMOTE}.case"], items[f"{laser_pistol.PLACE}/{laser_pistol.NAME}.case"]
        self.battery_item, self.wearer = items[next(self.items())["part"]], seats.index(self.players[0][0].seat)
        return avatar_card.Gear(self.battery_item, tuple(self.battery.values()), avatar_card.gear_constants(self.wearer + 1, worn, off), avatar_battery.START)

    def pose_of(self, identity):
        if identity.startswith(BATTERY_PLACE + "/"):
            return self.battery.get(identity.rpartition("/")[2], self.battery[avatar_pack.PACK])
        if identity.startswith(REMOTE_PLACE + "/"):
            return self.remote_pose
        if identity.startswith(laser_pistol.PLACE + "/"):
            return self.pistol_pose
        if not identity.startswith(IDENTITY + "/"):
            return 0
        return self.glass.get(identity.rpartition("/")[2]) or self.poses.get(identity.split("/")[1], 0)

    def meshes(self):
        """Parts drawn from a mesh of their own: identity, vertices and normals about their place, the place, the material."""
        points, normals = membrane()
        yield self.floor_part, points, normals, self.at + (0, PIT, 0), SCREEN
        skin = avatar_cord.drawn(avatar_cord.rest(self.first_seat, *self.plug)[0], self.plug[0])
        yield self.cord_part, skin[:, :3], skin[:, 3:], self.plug[0], "cable-band-orange"

    def screens(self):
        """The one picture the projector sends; the room's parts show its regions."""
        return [{"identity": f"{IDENTITY}/projector", "center": (self.at + (0, 1, 0)).tolist(), "right": [1.0, 0.0, 0.0], "up": [0.0, 1.0, 0.0],
                 "half": [1.0, 0.5], "pixels": list(PICTURE), "shows": "holodeck"}]

    def solids(self):
        for name, low, high in SOLID:
            yield 0, low, high
        yield self.poses["wall"], *DOOR_SOLID

    def shown(self, identity, first_panel=0):
        """What follows a part's instance line where the part is one of the screens."""
        name = "ground" if identity == self.floor_part else None
        for side, end in enumerate((".front_screen", ".back_screen")):
            if identity.startswith(IDENTITY + "/") and identity.endswith(end):
                place = identity.split("/")[1]
                name = ("stand front", "stand back")[side] if place == "reference" else PANELS[place][4 + side]
        if name is None:
            return None
        x, y, w, h = REGIONS[name]
        centre, right, up, half_w, half_h = FACES[name]
        if identity.startswith(f"{IDENTITY}/reference/"):       # it shows what the -z wall shows
            facing = 1.0 if name == "stand front" else -1.0
            centre, right = np.add(REFERENCE, (0, 0, facing * (WALL / 2 + APART))), facing * X
            half_w, half_h = np.array(REFERENCE_SIZE) / 2
        numbers = (x / PICTURE[0], y / PICTURE[1], w / PICTURE[0], h / PICTURE[1], *(self.at + centre), *right, *up, half_w, half_h)
        return f"panel_surface {first_panel} " + " ".join(f"{v:.9g}" for v in numbers)

    def pictures(self):
        for name, (x, y, w, h) in REGIONS.items():
            centre, right, up, half_w, half_h = (np.asarray(v, float) for v in FACES[name])
            middle = centre - (0, PIT, 0)
            into = np.cross(right, up) * (-1 if name in OUTER else 1)
            yield (name, 1 if name in OUTER else 2, SURFACES.get(name, 0), x, y, w, h,
                   middle - right * half_w + up * half_h, 2 * half_w * right, -2 * half_h * up, into)

    def rack_photograph(self, graph, owners, board):
        """The rack as the diagnostic bench has its instruments: one photograph of its face, whose knobs, digits and lamps are
        layers that follow the boards' own fields, worked from it by the same controls as the rack's."""
        import json

        import rack_photo_regions as photo

        q, unit_of = json.dumps, machines.BY_NAME
        yield f'map_face_photo {q(owners[machines.SUPERVISOR])} "front" ""'
        yield " ".join(["map_rack_photo", q(f"{IDENTITY}/rack"), *(q(owners[name]) for name in unit_of)])
        parts = {n["identity"].rpartition("/")[2]: n for n in graph["nodes"] if n["identity"].startswith(IDENTITY + "/")}
        routes = [f"map_bench_scalar {q(board[name])} {q(parts[f'{name}.knob_{c.field}']['identity'])} {q(c.field)} {c.step:g} add"
                  for name, unit in unit_of.items() for c in unit.panel if isinstance(c, machines.Knob)]
        yield from routes
        pointers = {}
        records, _ = photo.records(graph, routes, f"{IDENTITY}/rack", None, pointers, self.glass[machines.POINTERS[0]])
        if {k.rpartition("/")[2]: v for k, v in pointers.items()} != {p: self.glass[p] for p in machines.POINTERS}:
            raise ValueError("The photograph's knob pointers are not in the poses they were drawn with")
        yield from records
        digits, gauges = [], [(name, field) for name, field, _, gauge in machines.SHOWN if gauge]
        for k, (name, field) in enumerate(gauges):
            for d in range(laws.DIGITS):
                carrier = parts[f"{name}.{field}_digit_{d}"]
                digits.append((carrier["identity"], f"shown{k}", laws.DIGITS - 1 - d, carrier["reference_position"], carrier["body_half_extent_m"][:2],
                               {letter: self.glass[f"{name}.{field}_digit_{d}_{letter}"] for letter in "abcdefg"}))
        lamps = [(parts[part]["identity"], f"lamp{k}", parts[part]["reference_position"], parts[part]["body_half_extent_m"][:2], self.glass[part])
                 for k, (part, *_) in enumerate(machines.LAMPS) if not part.startswith("holodeck-station")]
        yield from photo.led_records(board[machines.DISPLAYS], digits, lamps)
        yield from (f"map_hidden_pose {self.glass[part]}" for part in machines.GLASS)      # dark until their law says otherwise

    def knobs(self, graph):
        """Where each knob of the rack is, and how its pointer stands when it starts: at the nearest of the angles its photograph has."""
        parts = {n["identity"].rpartition("/")[2]: n for n in graph["nodes"] if n["identity"].startswith(IDENTITY + "/")}
        for name, field, value, step in machines.KNOBS:
            x, y, _ = parts[f"{name}.knob_{field}"]["reference_position"]
            angle = parts[f"{name}.pointer_{field}"]["pointer_angle_deg"]
            yield x, y, np.radians(45 * round(angle / 45) - angle), value, step

    def records(self, folder, graph, drawn, controls, boxes):
        """The level's records of the room, and in the package what they name. `controls` is every face_control line, `boxes` what else
        stops a walker: low and high corners."""
        import json

        q = json.dumps
        chips = folder / "chips"
        chips.mkdir(parents=True, exist_ok=True)
        shaders = Path(__file__).resolve().parent / "shaders"
        for name, source in (("world.vert", "robofluid_holodeck_world.vert"), ("world.frag", "robofluid_holodeck_world.frag"),
                             ("screens.frag", "robofluid_holodeck.frag")):
            shutil.copyfile(shaders / source, chips / name)
        receipts = {law: chip_products.install(self.products, folder, law) for law in laws.LAWS}
        site = machines.Site(glass=tuple(self.glass[part] for part in (*machines.GLASS, *machines.POINTERS)), knobs=tuple(self.knobs(graph)), origin=tuple(self.at + (0, PIT, 0)), stands=tuple(self.at), double=self.players[0][0].body, door_poses=tuple(self.poses[b] for b in BODIES),
                             level=machines.level_rom([n for n in graph["nodes"] if not n["identity"].startswith((BODY_PLACE + "/", BATTERY_PLACE + "/", REMOTE_PLACE + "/", laser_pistol.PLACE + "/"))]),
                             names=tuple(avatar_card.bays(graph)),
                             remote=(("crowd", machines.CROWD), ("item", self.remote_item + 1), ("room", (*(self.at + (-HALF, PIT, -HALF)), *(self.at + (HALF, TOP, HALF))))), pistol=(("crowd", machines.CROWD), ("item", self.pistol_item + 1)),
                             level_tiles=machines.level_ground([*boxes, *((self.at + low, self.at + high) for _, low, high in self.solids())]),
                             membrane=(drawn[self.floor_part], len(membrane()[0])),
                             seat=self.first_seat, plug=self.plug, jacket=(drawn[self.cord_part], avatar_cord.VERTICES),
                             cord_boxes=((self.at + (-OUT, 0, -OUT), self.at + (OUT, TOP + WALL, OUT), self.at[1] + PIT),       # the room itself, and its floor
                                         *((self.at + low, self.at + high) for name, low, high in SOLID if name in CORD_ROUND)), pictures=tuple(self.pictures()), picture_size=PICTURE)
        if idle := machines.unrun([n | {"identity": n["identity"].removeprefix(IDENTITY + "/")} for n in graph["nodes"]
                                   if n.get("pcb_machine") and n["identity"].startswith((IDENTITY + "/", BODY_PLACE + "/", REMOTE_PLACE + "/", laser_pistol.PLACE + "/"))]):
            raise ValueError("The room has chips that nothing runs: " + "; ".join(idle))
        if wrong := machines.cable_sizes():
            raise ValueError("Cables with ends of different sizes: " + "; ".join(wrong))
        owners = {n["pcb_machine"]["name"]: n["identity"].rpartition("/")[0] for n in graph["nodes"] if n.get("pcb_machine")}
        board = {unit.name: unit.name.replace("holodeck-", "Holodeck ").replace("-", " ") for unit in machines.UNITS}
        board[machines.PACK], board[machines.REMOTE], board[machines.PISTOL] = "Avatar pack", "Holodeck handset", "Pistol circuit"
        owners[machines.SCREENS], board[machines.SCREENS] = f"{IDENTITY}/panel_px", "Holodeck panels"
        owners[machines.DISPLAYS], board[machines.DISPLAYS] = owners[machines.SUPERVISOR], "Holodeck displays"
        if same := {p.name for p in self.placements} & set(board.values()):       # the builder would take the table for the body
            raise ValueError(f"A machine's table and its body need names of their own: {sorted(same)}")
        yield from machines.unit_records((*machines.UNITS, machines.PACKED, machines.HANDSET, machines.SIDEARM, machines.WALLS, machines.FACES), owners, board, site, receipts, folder,
                                         [("Holodeck rack strip" + " 2" * k, loads) for k, loads in enumerate(machines.STRIPS)], (*machines.CABLES, *machines.FACE_CABLES))
        yield from self.rack_photograph(graph, owners, board)
        # what a press does: a button is pressed for one turn of its board
        presses = {}
        for unit in machines.UNITS:
            for c in unit.panel:
                if isinstance(c, machines.Knob):       # turned by the bench's own record of it (map_bench_scalar)
                    presses[f"{owners[unit.name]}/{unit.name}.{c.field}"] = None
                elif isinstance(c, machines.Button):
                    presses[f"{owners[unit.name]}/{unit.name}.button_{c.field}"] = (unit.name, c.field, 3, 1.0, 0.0, 0.0)
        presses[f"{IDENTITY}/station/holodeck-station.button_door_press"] = (machines.SUPERVISOR, "station_door", 3, 1.0, 0.0, 0.0)
        presses[f"{REMOTE_PLACE}/{REMOTE}.button_interior_press"] = (machines.REMOTE, "interior_press", 3, 1.0, 0.0, 0.0)
        pad = f"{IDENTITY}/station/holodeck-station.button_put_back"
        presses[pad] = None
        yield f"map_item_release {q(pad)} {self.remote_item} -1"          # it takes the remote from whoever presses it there
        rest = f"{IDENTITY}/station/holodeck-station.button_put_pistol"
        presses[rest] = None
        yield f"map_item_release {q(rest)} {self.pistol_item} -1"
        presses[f"{BODY_PLACE}/resident-avatar.{avatar_pack.COLLAR}"] = (machines.PACK, "socket_press", 3, 1.0, 0.0, 0.0)
        presses[f"{BATTERY_PLACE}/{avatar_pack.BREAKER}"] = (machines.PACK, "breaker_press", 3, 1.0, 0.0, 0.0)
        latch = f"{BATTERY_PLACE}/{avatar_pack.LATCH}"
        presses[latch] = None
        yield f"map_item_release {q(latch)} {self.battery_item} {self.wearer}"          # it goes back to its stand
        pressed = {line.split('"')[3]: line for line in controls}
        collar = f"{BODY_PLACE}/resident-avatar.{avatar_pack.COLLAR}"
        carried = {collar: self.body_pose, latch: self.battery[avatar_pack.PACK], f"{BATTERY_PLACE}/{avatar_pack.BREAKER}": self.battery[avatar_pack.PACK]}
        for identity, pose in carried.items():         # each is pressed where the body has it now
            words = pressed[identity].split()
            words[-9] = str(pose)
            pressed[identity] = " ".join(words)
        for identity, press in presses.items():
            found = [i for i in pressed if i == identity or i.startswith(identity.rpartition(".")[0] + ".") and i.endswith(identity.rpartition(".")[2].removeprefix("button_"))]
            if len(found) != 1:
                raise ValueError(f"{identity} has {len(found)} faces to press: {found}")
            yield pressed[found[0]]
            if press is None:
                continue
            name, field, op, value, low, high = press
            yield f"map_chip_control {q(found[0])} {q(board[name])} {q(field)} {op} {value:.9g} {low:.9g} {high:.9g}"
