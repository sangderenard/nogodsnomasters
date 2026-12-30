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

import connector_bin as cbin
import holodeck_machines as machines
import holodeck_rows as laws
import led_parts
import print_labels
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
RACK_AT = (-0.15, 0.0, OUT + 0.74)
STATION = (-0.80, PIT + 1.50, HALF)     # the buttons inside, on the +z wall, clear of the wall that closes
SCREEN = "black_anodize"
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


def _screen(identity, name, thick):
    """The panel whose face shows picture `name`: its face where FACES says, `thick` deep behind it."""
    centre, right, up, half_w, half_h = FACES[name]
    normal = np.cross(right, up)
    return cbin._box(identity, np.asarray(centre) - normal * thick / 2 * (1 if not name.startswith("out") else -1),
                     (half_w, half_h, thick / 2), (right, up, normal), SCREEN, role="holodeck-screen", screen_face=name)


def _held(m):
    m.lines += [_contact(f"{m.identity}.holds_{p.identity.rpartition('.')[2]}", m.parts[0].identity, p.identity) for p in m.parts[1:]]
    return m


def shell():
    """All that stands still: the pit, three walls, the ceiling, their screens and cameras, the steps, what the arms hang on."""
    m = _machine("holodeck-shell", "Holodeck shell", "The pit, three walls and the ceiling, each a screen on both faces.")
    at = lambda name: f"{m.identity}.{name}"          # noqa: E731
    box = lambda name, low, high, material, role: m.parts.append(_box(at(name), low, high, material, role=role))   # noqa: E731
    box("pit_base", (-OUT, 0, -OUT), (OUT, 0.06, OUT), "steel-plate", "pit-base")
    for name, low, high in (("north", (-OUT, 0.06, -OUT), (OUT, PIT, -HALF)), ("south", (-OUT, 0.06, HALF), (OUT, PIT, OUT)),
                            ("east", (HALF, 0.06, -HALF), (OUT, PIT, HALF)), ("west", (-OUT, 0.06, -HALF), (-HALF, PIT, HALF))):
        box(f"pit_skirt_{name}", low, high, "black_matte_paint", "pit-skirt")
    # an actuator under every fourth patch corner; the membrane on them is the level's (`level`), bent by the floor machine
    grid = np.arange(-1.75, 2.0, 0.5)
    for i, x in enumerate(grid):
        for k, z in enumerate(grid):
            m.parts.append(cbin._lathe(at(f"actuator_{i}_{k}"), (x, 0.06, z), (0, 1, 0), [(0, 0.05), (0.20, 0.05), (0.20, 0.03), (0.33, 0.03)],
                                       "steel-plate", role="floor-actuator", segments=12))
    skin = 0.02
    box("wall_px_armor", (HALF + skin, PIT, -OUT), (OUT, TOP + WALL, OUT), "black_matte_paint", "exterior-armor")
    box("wall_nz_armor", (-HALF, PIT, -OUT), (HALF, TOP + WALL, -HALF - skin), "black_matte_paint", "exterior-armor")
    box("wall_pz_armor", (-HALF, PIT, HALF + skin), (HALF, TOP + WALL, OUT), "black_matte_paint", "exterior-armor")
    box("ceiling_armor", (-HALF, TOP + skin, -HALF), (HALF, TOP + WALL, HALF), "black_matte_paint", "exterior-armor")
    for name in ("wall +x", "wall +z", "wall -z", "ceiling", "out +x", "out +z", "out -z"):
        m.parts.append(_screen(at("screen_" + name.replace(" ", "_").replace("+", "p").replace("-", "n")), name, skin if not name.startswith("out") else 0.012))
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
        m.parts += [_box(at("slab"), (-OUT, PIT, -OUT), (-HALF - 0.02, TOP + WALL, OUT), "black_matte_paint", role="trunk-wall"),
                    _screen(at("screen_in"), "wall -x", 0.02), _screen(at("screen_out"), "out -x", 0.012),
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
    """The two buttons inside: the supervisor's own, wired to it."""
    m = _machine("holodeck-station", "Holodeck wall station", "The interior and the wall, from inside.")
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


def room():
    """The room, its rack and its hydraulic unit as one machine."""
    import rack_parts

    bay = tuple(np.add(RACK_AT, (rack_parts.OUTSIDE_HALF + 0.02, 0.0, -0.35)))
    document = compose([Placement("shell", shell(), (0, 0, 0)), *(Placement(body, lifting(body), (0, 0, 0)) for body in BODIES),
                        Placement("station", station(), STATION, yaw(np.pi)), Placement("rack", machines.rack_of_units(), RACK_AT),
                        Placement("hydraulics", machines.hydraulic_bay(), bay)])
    return AssembledMachine(IDENTITY, "Holodeck", "A room whose every wall is a screen, on a floor that is the ground it shows.", document)


#: what a walker meets of it, low and high corners; the wall's own goes with its pose
SOLID = (
    ("pit", (-OUT, 0, -OUT), (OUT, PIT, OUT)), ("wall +x", (HALF, PIT, -OUT), (OUT, TOP, OUT)),
    ("wall -z", (-HALF, PIT, -OUT - 0.06), (HALF, TOP, -HALF)), ("wall +z", (-HALF, PIT, HALF), (HALF, TOP, OUT + 0.06)),
    ("ceiling", (-HALF, TOP, -HALF), (HALF, TOP + WALL, HALF)),
    *((f"step {k + 1}", (-OUT - TREAD * (STEPS - k), 0, -0.9), (-OUT - TREAD * (STEPS - k - 1), PIT / STEPS * (k + 1), 0.9)) for k in range(STEPS)),
    ("rack", (RACK_AT[0] - 0.32, 0, OUT + 0.06), (RACK_AT[0] + 0.72, 1.45, RACK_AT[2] + 0.06)),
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
        self.placements = [Placement(IDENTITY, room(), tuple(at))]
        self.floor_part = f"{IDENTITY}/floor/membrane"

    def pose_of(self, identity):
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
        name = {self.floor_part: "ground", f"{IDENTITY}/wall/holodeck-wall.screen_in": "wall -x",
                f"{IDENTITY}/wall/holodeck-wall.screen_out": "out -x"}.get(identity)
        if name is None and ".screen_" in identity:
            name = identity.partition(".screen_")[2].replace("_", " ").replace("p", "+").replace("n", "-") if "ceiling" not in identity else "ceiling"
        if name is None:
            return None
        x, y, w, h = REGIONS[name]
        centre, right, up, half_w, half_h = FACES[name]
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
                             membrane=(first_vertex, len(membrane()[0])), pictures=tuple(self.pictures()), picture_size=PICTURE)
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
