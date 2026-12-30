"""The holodeck: a sealed room whose walls, ceiling and floor are screens, and whose whole -x wall is its door.

Everything it does is done by the seven machines in the rack outside it (holodeck_machines). This is the room round them: the
pit under the floor, the shell, a screen on both faces of every wall, the four wide cameras behind the walls, the wall that
hydraulics lift away, and the two buttons inside. `level` stands it in a map (blank_map.py --room holodeck_room X Y Z): its
parts, the poses its wall moves in, what is solid of it, and the programs its machines run there.

Room coordinates: the middle of the room is x = z = 0 and y = 0 is the ground outside. The floor at rest is `PIT` above it.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import cable_factory
import connector_bin as cbin
import display_panel
import holodeck_machines as machines
import holodeck_rows as laws
import led_parts
import print_labels
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from house_resident import human_form
from room_parts import _box

IDENTITY = "holodeck"
PIT, HALF, HEIGHT, WALL = 0.42, laws.ROOM / 2, laws.HEIGHT, 0.14
OUT, TOP = HALF + WALL, PIT + HEIGHT
EYE = 1.48                              # the wall cameras' height over the floor at rest
ARM_Z, ROD_Z = OUT + 0.10, OUT + 0.19   # the lifting arms and the cylinders, either side of the room
STEPS, TREAD = 3, 0.30
TRAY = PIT - 0.13                       # the cable tray's floor
RACK_AT = (-0.15, 0.0, OUT + 0.74)
STATION = (-0.80, PIT + 1.50, HALF)     # the buttons inside, on the +z wall, clear of the wall that closes
# While the ground moves it holds whoever walks at the room's middle, and an arm is 1.65 m long: nobody reaches the buttons
# from there, and that is meant. Their walking also walks the body outside (BODY), which can press the rack's.
BODY = (-3.6, 0.0, 2.6)
SCREEN = "electroreactive-film"
MIDDLE = HALF + WALL / 2                # half way through a wall: its panel's middle, and the cable tray's under it
BODIES = ("wall", "upper_arms", "lower_arms", "barrels", "rods")       # holodeck_door's poses, in its order

X, Y, Z = np.eye(3)
#: each screen's face: its middle in the room, right and up as who looks at it sees them, half its width and height
FACES = {
    "wall +x": ((HALF, PIT + HEIGHT / 2, 0), Z, Y, HALF, HEIGHT / 2), "wall -x": ((-HALF, PIT + HEIGHT / 2, 0), -Z, Y, HALF, HEIGHT / 2),
    "wall +z": ((0, PIT + HEIGHT / 2, HALF), -X, Y, HALF, HEIGHT / 2), "wall -z": ((0, PIT + HEIGHT / 2, -HALF), X, Y, HALF, HEIGHT / 2),
    "ceiling": ((0, TOP, 0), X, Z, HALF, HALF), "ground": ((0, PIT, 0), X, -Z, HALF, HALF),
    "out +x": ((OUT, PIT + HEIGHT / 2, 0), -Z, Y, HALF, HEIGHT / 2), "out -x": ((-OUT, PIT + HEIGHT / 2, 0), Z, Y, HALF, HEIGHT / 2),
    "out +z": ((0, PIT + HEIGHT / 2, OUT), X, Y, HALF, HEIGHT / 2), "out -z": ((0, PIT + HEIGHT / 2, -OUT), -X, Y, HALF, HEIGHT / 2),
}
#: where each lies in the projector's one picture, in pixels: x, y, width, height
PICTURE = (2560, 1248)
REGIONS = {
    "wall +x": (0, 0, 640, 480), "wall -x": (640, 0, 640, 480), "wall +z": (1280, 0, 640, 480), "wall -z": (1920, 0, 640, 480),
    "ground": (0, 480, 768, 768), "ceiling": (768, 480, 640, 640),
    "out +x": (1408, 480, 512, 384), "out -x": (1920, 480, 512, 384), "out +z": (1408, 864, 512, 384), "out -z": (1920, 864, 512, 384),
}
SURFACES = {"ground": 0, "wall -x": 1, "wall +x": 2, "wall -z": 3, "wall +z": 4, "ceiling": 5}      # the shader's numbers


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


BUTTONS = {"interior_press": ("INTERIOR", "green"), "door_press": ("WALL", "red")}


def station():
    """The two buttons on the wall inside: the supervisor's own, wired to it."""
    m = _machine("holodeck-station", "Holodeck station", "The interior and the wall, from inside.")
    m.parts.append(_box(f"{m.identity}.plate", (-0.11, -0.075, 0.0), (0.11, 0.075, 0.012), "steel-plate", role="structure"))
    for k, (field, (label, colour)) in enumerate(BUTTONS.items()):
        x, cap = -0.05 + 0.10 * k, 0.026            # as large as a hand's heel: they are found in the dark
        m.parts += [
            _box(f"{m.identity}.bezel_{field}", (x - cap - 0.004, 0.015 - cap - 0.004, 0.012), (x + cap + 0.004, 0.015 + cap + 0.004, 0.016), "black_anodize",
                 role="button-bezel"),
            _box(f"{m.identity}.button_{field}", (x - cap, 0.015 - cap, 0.016), (x + cap, 0.015 + cap, 0.026), led_parts.LENS[colour], role="control-button",
                 setting=field, law_column=field, control_label=label, control_role="momentary", led={"form": "button", "colour": colour},
                 light_group=f"{m.identity}.button_{field}"),
            print_labels.decal(f"{m.identity}.{field}_label", label, (x - 0.026, -0.045, 0.013), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0075, ink="pad-white")]
    return _held(m)


def cords(document):
    """What the panels are plugged into: a DVI cord from the projector to each screen, and from each mains inlet a cord to the
    trunk in the tray. A cord leaves its panel downward and runs in the tray, each in a lane of its own."""
    m = _machine("holodeck-cords", "Holodeck cords", "Ten DVI cords and fifteen mains cords, in the tray under the walls.")
    at = lambda name: f"{m.identity}.{name}"          # noqa: E731
    outlets = {n["screen_outlet"]: n for n in document["nodes"] if n.get("screen_outlet")}
    inputs = {(n["identity"].split("/")[0], n["dvi_input"]): n for n in document["nodes"] if n.get("dvi_input") and n["identity"].split("/")[0] in PANELS}
    corner = lambda x, z, off, y: (x * (MIDDLE - 0.035 + off), y, z * (MIDDLE - 0.035 + off))         # noqa: E731
    sockets = {}
    for place, (_, right, up, _, front, back) in PANELS.items():
        sockets |= {front: (place, "front", up), **({back: (place, "back", up)} if back else {})}
    for lane, (name, outlet) in enumerate(outlets.items()):
        off, y = 0.009 * (lane % 5) + 0.015, TRAY + 0.010 + 0.010 * (lane // 5)
        start = np.asarray(outlet["reference_position"], float) - (0, 0, 0.013)
        m.parts.append(cbin._box(at(f"outlet_plug_{lane + 1}"), start, (0.018, 0.007, 0.013), (X, Y, Z), "black_matte_paint", role="dvi-plug",
                                 connected_to=outlet["identity"]))
        run = [start - (0, 0, 0.013), start - (0, 0, 0.055 + 0.006 * lane), (start[0], y, start[2] - 0.055 - 0.006 * lane)]
        line = lambda x, z: corner(x, z, off, y)      # noqa: E731
        run.append((start[0], y, line(0, 1)[2]))
        place, side, up = sockets.get(name, ("floor", "", Y))
        if place == "floor":              # the membrane's own cord goes in through the skirt
            end = np.array((1.2, y, HALF - 0.10))
            run += [(1.2, y, line(0, 1)[2]), tuple(end)]
        else:
            socket = inputs[place, side]
            end = np.asarray(socket["reference_position"], float) - 0.013 * up
            axes = (np.cross(up, X), up, X) if abs(up[1]) and place in ("panel_px", "wall_panel") else (X, up, np.cross(X, up))
            m.parts.append(cbin._box(at(f"panel_plug_{lane + 1}"), end, (0.018, 0.013, 0.007), axes, "black_matte_paint", role="dvi-plug",
                                     connected_to=socket["identity"]))
            leave = end - 0.030 * up
            if place == "panel_pz":
                run.append((end[0], y, line(0, 1)[2]))
            elif place == "wall_panel":   # as far as the dock: the wall carries the rest away with it
                m.parts.pop()
                end = np.array((-MIDDLE, PIT - 0.035, 1.62 + 0.05 * (side == "back")))
                run += [line(-1, 1), (-MIDDLE, y, end[2])]
            elif place == "panel_top":    # along the hollow of the ring to the post, and down it
                run += [line(1, 1), (line(1, 1)[0], leave[1], line(1, 1)[2]), (end[0], leave[1], leave[2])]
            else:
                run += [line(1, 1)] + ([(line(1, 0)[0], y, end[2])] if place == "panel_px" else [line(1, -1), (end[0], y, line(0, -1)[2])])
            run.append(tuple(end - 0.013 * up) if place != "wall_panel" else tuple(end))
        m.parts.append(cbin._tube(at(f"dvi_{lane + 1}"), cable_factory._fillet([np.asarray(p, float) for p in run], 0.02), 0.004, "black_matte_paint",
                                  role="dvi-cable", screen=name))
    # the mains trunk under each panel's inlets, and a cord up to each
    for n in [n for n in document["nodes"] if n.get("part_role") == "power-inlet" and n["identity"].split("/")[0] in PANELS]:
        place, name = n["identity"].split("/")[0], n["identity"].split("/")[1]
        if place in ("wall_panel", "panel_top"):
            continue                      # fed from the dock and from the ring
        _, right, up, *_ = PANELS[place]
        end = np.asarray(n["reference_position"], float) - 0.004 * up
        m.parts += cbin.iec_c13(at(f"{place}_{name}"), end, -up, np.cross(right, up))
        m.parts.append(cbin._tube(at(f"{place}_{name}_cord"), [end - 0.030 * up, (end[0], TRAY + 0.035, end[2])], 0.0045, "black-nylon", role="mains-cord"))
    for name, low, high in (("px", (MIDDLE + 0.02, TRAY, -HALF), (OUT - 0.005, TRAY + 0.035, HALF)), ("pz", (-HALF, TRAY, MIDDLE + 0.02), (HALF, TRAY + 0.035, OUT - 0.005)),
                            ("nz", (-HALF, TRAY, -OUT + 0.005), (HALF, TRAY + 0.035, -MIDDLE - 0.02))):
        m.parts.append(_box(at(f"trunk_{name}"), low, high, "aluminium", role="mains-trunk"))
    return Placement("cords", _held(m), (0, 0, 0))


def room():
    """The room, its rack and its hydraulic unit as one machine."""
    import rack_parts

    bay = tuple(np.add(RACK_AT, (rack_parts.OUTSIDE_HALF + 0.02, 0.0, -0.35)))
    parts = [Placement("shell", shell(), (0, 0, 0)), *_panels(), *exhibit(), *(Placement(body, lifting(body), (0, 0, 0)) for body in BODIES),
                        Placement("station", station(), STATION, yaw(np.pi)),
                        Placement("rack", machines.rack_of_units(), RACK_AT),
                        Placement("hydraulics", machines.hydraulic_bay(), bay)]
    document = compose(parts)
    document = compose([*parts, cords(document)])
    return AssembledMachine(IDENTITY, "Holodeck", "A room whose every wall is a screen, on a floor that is the ground it shows.", document)


#: what a walker meets of it, low and high corners; the wall's own goes with its pose
SOLID = (
    ("pit", (-OUT, 0, -OUT), (OUT, PIT, OUT)), ("wall +x", (HALF, PIT, -OUT), (OUT, TOP, OUT)),
    ("wall -z", (-HALF, PIT, -OUT - 0.06), (HALF, TOP, -HALF)), ("wall +z", (-HALF, PIT, HALF), (HALF, TOP, OUT + 0.06)),
    ("ceiling", (-HALF, TOP, -HALF), (HALF, TOP + WALL, HALF)),
    *((f"step {k + 1}", (-OUT - TREAD * (STEPS - k), 0, -0.9), (-OUT - TREAD * (STEPS - k - 1), PIT / STEPS * (k + 1), 0.9)) for k in range(STEPS)),
    ("reference", (REFERENCE[0] - 1.05, 0, REFERENCE[2] - 0.45), (REFERENCE[0] + 1.05, 1.9, REFERENCE[2] + 0.45)),
    ("rack", (RACK_AT[0] - 0.32, 0, OUT + 0.06), (RACK_AT[0] + 0.72, 1.60, RACK_AT[2])),        # no further than its panels, or a hand meets it first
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


def compiled(products, folder):
    """Each law's Turing product, copied into the level's package under a name that says which build it is -> its receipt there."""
    receipts = {}
    for law in laws.LAWS:
        product = Path(products) / law / "product"
        manifest = (product / "nodus-row-tool-product.json").read_bytes()
        target = folder / "chips" / f"{law}-{hashlib.sha256(manifest).hexdigest()[:12]}"
        if not target.exists():
            shutil.copytree(product, target, ignore=shutil.ignore_patterns("compiler-work", "module_library"))
        receipts[law] = (target / "nodus-row-tool-product.receipt").relative_to(folder).as_posix()
    return receipts


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    """The room stood in a map at `at`, its moving bodies in the poses from `first_pose`."""

    def __init__(self, at, first_pose, products):
        self.at, self.products = np.asarray(at, float), products
        self.poses = {body: first_pose + k for k, body in enumerate(BODIES)}
        self.poses["wall_panel"] = self.poses["wall"]
        self.poses["body"] = first_pose + len(BODIES)
        self.placements = [Placement(IDENTITY, room(), tuple(at)), Placement("body", human_form(), (0, 0, 0))]
        self.floor_part = f"{IDENTITY}/floor/membrane"

    def pose_of(self, identity):
        if identity.startswith("body/"):
            return self.poses["body"]
        return self.poses.get(identity.split("/")[1], 0) if identity.startswith(IDENTITY + "/") else 0

    def meshes(self):
        """Parts drawn from a mesh of their own: identity, vertices and normals about their place, the place, the material."""
        points, normals = membrane()
        yield self.floor_part, points, normals, self.at + (0, PIT, 0), SCREEN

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
                name = ("wall -z", "out -z")[side] if place == "reference" else PANELS[place][4 + side]
        if name is None:
            return None
        x, y, w, h = REGIONS[name]
        centre, right, up, half_w, half_h = FACES[name]
        if identity.startswith(f"{IDENTITY}/reference/"):       # it shows what the -z wall shows
            facing = 1.0 if name.startswith("wall") else -1.0
            centre, right = np.add(REFERENCE, (0, 0, facing * (WALL / 2 + APART))), facing * X
            half_w, half_h = np.array(REFERENCE_SIZE) / 2
        numbers = (x / PICTURE[0], y / PICTURE[1], w / PICTURE[0], h / PICTURE[1], *(self.at + centre), *right, *up, half_w, half_h)
        return f"panel_surface {first_panel} " + " ".join(f"{v:.9g}" for v in numbers)

    def pictures(self):
        for name, (x, y, w, h) in REGIONS.items():
            centre, right, up, half_w, half_h = (np.asarray(v, float) for v in FACES[name])
            middle = centre - (0, PIT, 0)
            into = np.cross(right, up) * (-1 if name.startswith("out") else 1)
            yield (name, 1 if name.startswith("out") else 2, SURFACES.get(name, 0), x, y, w, h,
                   middle - right * half_w + up * half_h, 2 * half_w * right, -2 * half_h * up, into)

    def records(self, folder, graph, first_vertex, controls):
        """The level's records of the room, and in the package what they name. `controls` is every face_control line."""
        import json

        import pcb
        import timing_card

        q = json.dumps
        chips = folder / "chips"
        chips.mkdir(parents=True, exist_ok=True)
        shaders = Path(__file__).resolve().parent / "shaders"
        for name, source in (("world.vert", "robofluid_holodeck_world.vert"), ("world.frag", "robofluid_holodeck_world.frag"),
                             ("screens.frag", "robofluid_holodeck.frag")):
            shutil.copyfile(shaders / source, chips / name)
        from src.compiler.machine_studio_property_target import _stage_law_table

        with TemporaryDirectory(dir=folder) as staging:
            product, _ = timing_card.build(timing_card.machine(crystal_hz=machines.CRYSTAL_HZ, boot=True), staging, installed=True)
            card = _stage_law_table(Path(product["table"]), chips / "timing")
        yield f"map_chip_timing {q(card.relative_to(folder).as_posix())}"

        receipts = compiled(self.products, folder)
        site = machines.Site(origin=tuple(self.at + (0, PIT, 0)), door_poses=tuple(self.poses[b] for b in BODIES),
                             membrane=(first_vertex, len(membrane()[0])), pictures=tuple(self.pictures()), picture_size=PICTURE, body=tuple(self.at * (1, 0, 1) + BODY))
        owners = {n["pcb_machine"]["name"]: n["identity"].rpartition("/")[0] for n in graph["nodes"] if n.get("pcb_machine")}
        board = {unit.name: unit.name.replace("holodeck-", "Holodeck ").replace("-", " ") for unit in machines.UNITS}
        for unit in machines.UNITS:
            for chip in machines.circuit(unit).chips().values():
                if chip.kind == "python":        # its program goes with the level, and runs from there
                    module = chip.source.partition(":")[0] + ".py"
                    shutil.copyfile(Path(__file__).resolve().with_name(module), chips / module)
                    (chips / f"chip.{unit.name}.{chip.name}.pyrow").write_text(pcb.python_row_descriptor(chip, unit.name, str(chips / module)))
            yield f"map_chip_machine {q(owners[unit.name])} {q(board[unit.name])} {q(machines.program_file(unit, site, receipts, folder))}"
            yield f'timing_crystal {q(board[unit.name])} "Y1" "{machines.CRYSTAL_HZ // 1_000_000} MHz"'
        for writer, reader, kind in machines.CABLES:
            ends = [(board.get(m, m), port) for m, _, port in (writer.partition("."), reader.partition("."))]
            yield "map_chip_cable " + " ".join(q(word) for end in ends for word in end) + f" {kind}"

        # the body outside: the level's walker walks it as the Resident, on the orders the Game I/O's receiver hands on
        walk, projector = "Service cabinet/Walk and Collide", f"{IDENTITY}/rack/avatar_projector/avatar_projector.main"
        yield f"resident {self.poses['body']}"
        yield f'map_resident_rack "" {q(projector)} "" 0 0'
        yield f'map_walk_ai {q(walk)} "Service cabinet/Game I/O"'
        yield f'map_cable "@{walk}.walk_collide:avatar_pose > @{projector}.*:pose" "bytes 64 slots 4 empty skip"'
        yield f'map_cable "@Avatar Projector board.avatar_projector:avatar pose > @{walk}.walk_collide:avatar pose" "bytes 144 slots 4 empty skip"'

        # what a press does: a knob goes one step on and round again, a button is pressed for one turn of its board
        presses = {}
        for unit in machines.UNITS:
            for c in unit.panel:
                if isinstance(c, machines.Knob):
                    presses[f"{owners[unit.name]}/{unit.name}.{c.field}"] = (unit.name, c.field, 2, c.step, 0.0, c.high + c.step)
                elif isinstance(c, machines.Button):
                    presses[f"{owners[unit.name]}/{unit.name}.button_{c.field}"] = (unit.name, c.field, 3, 1.0, 0.0, 0.0)
        for field in BUTTONS:
            presses[f"{IDENTITY}/station/holodeck-station.button_{field}"] = (machines.SUPERVISOR, field, 3, 1.0, 0.0, 0.0)
        pressed = {line.split('"')[3]: line for line in controls}
        for identity, (name, field, op, value, low, high) in presses.items():
            found = [i for i in pressed if i == identity or i.startswith(identity.rpartition(".")[0] + ".") and i.endswith(field)]
            if len(found) != 1:
                raise ValueError(f"{identity} has {len(found)} faces to press: {found}")
            yield pressed[found[0]]
            yield f"map_chip_control {q(found[0])} {q(board[name])} {q(field)} {op} {value:.9g} {low:.9g} {high:.9g}"
