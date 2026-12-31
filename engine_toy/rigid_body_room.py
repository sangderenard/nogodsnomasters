"""Composite Rigid-Body & Creature Simulation Arena for Blank Union Template
(`blank_map.py --union-template --room rigid_body_room X Y Z --products ...`).

Stands a complete Machine Sim composite object on the Blank Union Template:
  - Raised 4.0 m x 4.0 m steel/plaster Arena Platform (`y = 0..0.24 m`) with access steps
  - Machine Sim 4-Bar + Hydraulic Shove Linkage (`boom`, `upper_arm`, `lower_arm`, `barrel`, `rod`)
    driven live by the compiled Turing LLVM `rig_linkage` chip (`field_poses`)
  - Live Articulated Person Creature (`avatar_body.person()`, all 12 body regions seated on
    individual `pose_id`s) driven live by `rig-dt-system` (DT System LLVM handler) in closed loop
    with `rig-local-geometry` and `rig-nn-policy` over LC-simplex optical fibers!
  - Live Deformable Tendon/Tether Mesh (`field_mesh` -> `phong_raster` port 28)
  - Walk-up Arena Control Pedestal (`SHOVE`, `RESET`, `AUTO` illuminated buttons wired to `rig-supervisor`)
  - External 22U Fabricator-Built Machine Rack (`rigid-body-rack`) plugged into real floor mains (`map_rack_strip`)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

import avatar_body
import cable_factory
import chip_products
import connector_bin as cbin
import led_parts
import pcb
import print_labels
import rack_power
import rigid_body_dt as dt_mod
import rigid_body_laws as laws
import rigid_body_machines as machines
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from room_parts import _box

IDENTITY = "rigid_body_arena"
HALF = laws.STAGE_HALF
STAGE_H = laws.STAGE_H
RACK_AT = (0.0, 0.0, HALF + 1.15)
PEDESTAL_AT = (-HALF - 0.55, 0.0, 0.85)
LINK_Z = -0.55


def _bar(identity, p0, p1, hw, hd, material, **attrs):
    a, b = np.asarray(p0, float), np.asarray(p1, float)
    vec = b - a
    length = float(np.linalg.norm(vec))
    u = vec / max(length, 1e-9)
    ref = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    v = np.cross(ref, u)
    v /= np.linalg.norm(v)
    w = np.cross(u, v)
    return cbin._box(identity, tuple(0.5 * (a + b)), (0.5 * length, hw, hd), np.stack([u, v, w]), material, **attrs)


def _held(m):
    m.lines += [_contact(f"{m.identity}.holds_{p.identity.rpartition('.')[2]}", m.parts[0].identity, p.identity)
                for p in m.parts[1:]]
    return m


def platform():
    """Raised 4x4m test platform, access steps, linkage stanchion, and cable tray."""
    m = _machine("rig-platform", "Rigid-Body Arena Platform", "Steel & plaster 4m test platform with linkage stanchion.")
    at = lambda n: f"{m.identity}.{n}"  # noqa: E731
    # Main steel base + plaster test surface
    m.parts.append(_box(at("base"), (-HALF, 0.0, -HALF), (HALF, STAGE_H - 0.04, HALF), "steel-plate", role="platform-base"))
    m.parts.append(_box(at("deck"), (-HALF, STAGE_H - 0.04, -HALF), (HALF, STAGE_H, HALF), "black_anodize", role="platform-deck"))
    # Access steps on +x side
    for k in range(2):
        x0 = HALF + 0.30 * (1 - k)
        x1 = x0 + 0.30
        m.parts.append(_box(at(f"step_{k + 1}"), (x0, 0.0, -0.65), (x1, STAGE_H * (k + 1) / 2.0, 0.65), "steel-plate", role="step"))
    # Fixed linkage stanchion frame at -z edge supporting upper/lower/base pivots
    m.parts.append(_box(at("stanchion_base"), (-0.95, STAGE_H, LINK_Z - 0.22), (-0.30, STAGE_H + 0.10, LINK_Z + 0.22), "cast-iron", role="linkage-stanchion"))
    m.parts.append(_box(at("stanchion_post"), (-0.50, STAGE_H + 0.10, LINK_Z - 0.12), (-0.34, STAGE_H + 1.32, LINK_Z + 0.12), "steel-plate", role="linkage-stanchion"))
    m.parts.append(_box(at("stanchion_brace"), (-0.88, STAGE_H + 0.10, LINK_Z - 0.10), (-0.50, STAGE_H + 0.56, LINK_Z + 0.10), "steel-plate", role="linkage-stanchion"))
    # Hinge pins at fixed pivots
    for name, xy in (("upper", laws.PIVOT_UPPER), ("lower", laws.PIVOT_LOWER), ("base", laws.PIVOT_BASE)):
        m.parts.append(cbin._lathe(at(f"pivot_{name}"), (xy[0], xy[1], LINK_Z - 0.16), (0, 0, 1),
                                   [(0.0, 0.022), (0.32, 0.022)], "nickel-plate", role="hinge-pin", segments=16))
    return _held(m)


def linkage_part(body: str):
    """One of the 5 rigid bodies of the Machine Sim 4-bar + hydraulic shove linkage."""
    m = _machine(f"rig-link-{body.replace('_', '-')}", f"Linkage {body}", "Rigid body driven by compiled LLVM linkage law.")
    at = lambda n: f"{m.identity}.{n}"  # noqa: E731
    u0, l0, b0 = laws.PIVOT_UPPER, laws.PIVOT_LOWER, laws.PIVOT_BASE
    hu, hl = laws.HEAD_UPPER, laws.HEAD_LOWER
    lug = (u0[0] + laws.CYL_LUG * (hu[0] - u0[0]), u0[1] + laws.CYL_LUG * (hu[1] - u0[1]))
    b_arr, l_arr = np.array(b0), np.array(lug)
    end = b_arr + 0.78 * (l_arr - b_arr)
    if body == "boom":
        m.parts.append(_box(at("head"), (hu[0] - 0.05, hl[1] - 0.06, LINK_Z - 0.10), (hu[0] + 0.07, hu[1] + 0.06, LINK_Z + 0.10), "steel-plate", role="shove-boom"))
        m.parts.append(_box(at("bumper"), (hu[0] + 0.07, hl[1] + 0.04, LINK_Z - 0.09), (hu[0] + 0.13, hu[1] - 0.04, LINK_Z + 0.09), "black-nylon", role="shove-bumper"))
    elif body == "upper_arm":
        for s in (-1.0, 1.0):
            m.parts.append(_bar(at(f"bar_{'p' if s > 0 else 'n'}"), (u0[0], u0[1], LINK_Z + s * 0.12), (hu[0], hu[1], LINK_Z + s * 0.12), 0.032, 0.018, "steel-plate", role="linkage-arm"))
    elif body == "lower_arm":
        for s in (-1.0, 1.0):
            m.parts.append(_bar(at(f"bar_{'p' if s > 0 else 'n'}"), (l0[0], l0[1], LINK_Z + s * 0.12), (hl[0], hl[1], LINK_Z + s * 0.12), 0.028, 0.018, "steel-plate", role="linkage-arm"))
    elif body == "barrel":
        m.parts.append(_bar(at("cyl"), (b0[0], b0[1], LINK_Z), (float(end[0]), float(end[1]), LINK_Z), 0.042, 0.042, "black_anodize", role="hydraulic-cylinder"))
    else:
        rod_s = b_arr + 0.15 * (l_arr - b_arr)
        m.parts.append(_bar(at("rod"), (float(rod_s[0]), float(rod_s[1]), LINK_Z), (lug[0], lug[1], LINK_Z), 0.022, 0.022, "nickel-plate", role="hydraulic-rod"))
    return _held(m)


def pedestal():
    """Walk-up operator pedestal with SHOVE, RESET & AUTO buttons wired to rig-supervisor."""
    m = _machine("rig-pedestal", "Arena Control Pedestal", "Walk-up SHOVE / RESET / AUTO buttons wired to supervisor.")
    at = lambda n: f"{m.identity}.{n}"  # noqa: E731
    m.parts.append(_box(at("post"), (-0.06, 0.0, -0.06), (0.06, 1.05, 0.06), "steel-plate", role="pedestal-post"))
    m.parts.append(_box(at("head"), (-0.16, 0.96, -0.06), (0.16, 1.18, 0.08), "black_matte_paint", role="pedestal-head"))
    for k, (field, label, colour, _) in enumerate(machines.PEDESTAL_BUTTONS):
        x = -0.095 + 0.095 * k
        cap = 0.024
        m.parts += [
            _box(at(f"bezel_{field}"), (x - cap - 0.004, 1.08 - cap - 0.004, 0.080), (x + cap + 0.004, 1.08 + cap + 0.004, 0.084), "black_anodize", role="button-bezel"),
            _box(at(f"button_{field}"), (x - cap, 1.08 - cap, 0.084), (x + cap, 1.08 + cap, 0.094),
                 led_parts.DARK[led_parts.LENS[colour]], role="control-button",
                 setting=field, law_column=field, control_label=label, control_role="momentary",
                 led={"form": "button", "colour": colour}, light_group=at(f"button_{field}")),
            _box(at(f"lamp_{field}"), (x - 0.011, 1.069, 0.094), (x + 0.011, 1.091, 0.0943),
                 led_parts.LENS[colour], role="indicator",
                 led={"form": "window", "colour": colour}, light_group=at(f"button_{field}")),
            print_labels.decal(at(f"{field}_label"), label, (x - 0.022, 1.02, 0.082), (1, 0, 0), (0, 0, 1), 0.006, ink="pad-white"),
        ]
    return _held(m)


def cords(document):
    """Floor mains box, rack power strip cord, and pedestal signal conduit."""
    m = _machine("rig-cords", "Rigid-Body Cords", "Mains feeder box, rack power strip cord & pedestal control loom.")
    at = lambda n: f"{m.identity}.{n}"  # noqa: E731
    middle = lambda n: np.asarray(n["reference_position"], float)  # noqa: E731

    # Floor mains box behind the rack
    line_node = next(n for n in document["nodes"] if n.get("terminal") == "line_v")
    p = middle(line_node) - (0.0, 0.0, 0.012)
    box = np.array((p[0], 0.0, p[2] - 0.12))
    m.parts.append(_box(at("mains_floor_box"), box - (0.05, 0.0, 0.04), box + (0.05, 0.07, 0.04), "steel-plate", role="floor-box"))
    m.parts.append(cbin._tube(at("line_v_conduit"), cable_factory._fillet([p, p - (0, 0, 0.12), box + (0, 0.07, 0)], 0.03), 0.012, "black-nylon", role="mains-cord"))

    # Plug the rack's power strip into the floor mains box
    strip_body = next(n for n in document["nodes"] if n["identity"].startswith("rack/") and n["identity"].endswith("power-strip.body"))
    c, h = middle(strip_body), np.asarray(strip_body.get("body_half_extent_m") or strip_body.get("half_extent_m"), float)
    face, into = box + (-0.05, 0.035, 0.0), np.array((1.0, 0.0, 0.0))
    m.parts += cbin.nema_receptacle(at("strip_receptacle"), face, -into, amps=15)
    plug = face - 0.008 * into
    m.parts += cbin.nema_plug(at("strip_plug"), plug, -into, amps=15)
    foot = np.array((c[0], c[1] - h[1] - 0.004, c[2]))
    cord = rack_power._route_cord(at("strip_cord"), foot, plug - 0.064 * into)
    cord.attributes.update(plug="NEMA-5-15P", amps=15, fed_from=at("strip_receptacle"))
    m.parts.append(cord)

    # Pedestal control conduit to supervisor rear terminals
    for k, (field, *_) in enumerate(machines.PEDESTAL_BUTTONS):
        blk = middle(next(n for n in document["nodes"] if n.get("terminal") == field)) - (0.0, 0.0, 0.012)
        run = [
            np.array((PEDESTAL_AT[0], 0.02 + 0.01 * k, PEDESTAL_AT[2])),
            np.array((PEDESTAL_AT[0], 0.02 + 0.01 * k, RACK_AT[2] - 0.42 - 0.01 * k)),
            np.array((blk[0], 0.02 + 0.01 * k, RACK_AT[2] - 0.42 - 0.01 * k)),
            np.array((blk[0], blk[1], blk[2] - 0.04)),
            blk,
        ]
        m.parts.append(cbin._tube(at(f"{field}_cable"), cable_factory._fillet(run, 0.025), 0.003, "black_matte_paint", role="signal-pair", carries=field))
    return Placement("cords", _held(m), (0, 0, 0))


def room():
    """Assemble the complete composite Rigid-Body & Creature Simulation Arena."""
    parts = [
        Placement("platform", platform(), (0.0, 0.0, 0.0)),
        *(Placement(f"link_{body}", linkage_part(body), (0.0, 0.0, 0.0)) for body in laws.LINK_BODIES),
        Placement("creature", avatar_body.person(), (0.0, STAGE_H, 0.0)),
        Placement("pedestal", pedestal(), PEDESTAL_AT),
        Placement("rack", machines.rack_of_units(), RACK_AT),
    ]
    document = compose(parts)
    document = compose([*parts, cords(document)])
    return AssembledMachine(
        IDENTITY, "Rigid-Body & Creature Arena",
        "Machine Sim linkage + DT System LLVM creature physics + certified NN policy rack.",
        document,
    )


SOLID = (
    ("platform", (-HALF, 0.0, -HALF), (HALF, STAGE_H, HALF)),
    ("stanchion", (-0.95, STAGE_H, LINK_Z - 0.24), (-0.30, STAGE_H + 1.35, LINK_Z + 0.24)),
    ("pedestal", (PEDESTAL_AT[0] - 0.18, 0.0, PEDESTAL_AT[2] - 0.10), (PEDESTAL_AT[0] + 0.18, 1.20, PEDESTAL_AT[2] + 0.12)),
    ("rack", (RACK_AT[0] - 0.32, 0.0, RACK_AT[2] - 0.65), (RACK_AT[0] + 0.32, 1.35, RACK_AT[2] + 0.05)),
)


class level:  # noqa: N801  blank_map.py --room rigid_body_room X Y Z
    """Composite object interface consumed by `blank_map.py --union-template --room`."""

    def __init__(self, at, products):
        self.at = np.asarray(at, float)
        self.products = products
        self.players = []
        self.placements = [Placement(IDENTITY, room(), tuple(at))]
        self.tether_part = f"{IDENTITY}/linkage/tether"

    def seat(self, first_pose: int) -> int:
        self.link_poses = {body: first_pose + k for k, body in enumerate(laws.LINK_BODIES)}
        first_pose += len(laws.LINK_BODIES)
        self.body_poses = {region: first_pose + k for k, region in enumerate(laws.BODY_REGIONS)}
        first_pose += len(laws.BODY_REGIONS)
        glass = (*machines.GLASS, *machines.POINTERS)
        self.glass = {part: first_pose + k for k, part in enumerate(glass)}
        first_pose += len(glass)
        return first_pose

    def pose_of(self, identity: str) -> int:
        if not identity.startswith(IDENTITY + "/"):
            return 0
        leaf = identity.rpartition("/")[2]
        if leaf in self.glass:
            return self.glass[leaf]
        sub = identity.split("/")[1]
        if sub.startswith("link_"):
            return self.link_poses.get(sub.removeprefix("link_"), 0)
        if sub == "creature" and leaf.startswith("resident-avatar."):
            return self.body_poses.get(leaf.removeprefix("resident-avatar."), 0)
        return 0

    def meshes(self):
        anchor = np.array([0.22, STAGE_H + 1.18, LINK_Z], dtype=float)
        tip = np.array([0.0, STAGE_H + 1.25, 0.0], dtype=float)
        skin = dt_mod._tether_ribbon(anchor, tip).reshape(dt_mod.TETHER_VERTS, 6)
        yield self.tether_part, skin[:, :3], skin[:, 3:], self.at, "elastomer"

    def screens(self):
        return []

    def items(self):
        return ()

    def solids(self):
        for _, low, high in SOLID:
            yield 0, low, high

    def shown(self, identity, first_panel=0):
        return None

    def rack_photograph(self, graph, owners, board):
        import rack_photo_regions as photo

        q, unit_of = json.dumps, machines.BY_NAME
        yield f'map_face_photo {q(owners[machines.SUPERVISOR])} "front" ""'
        yield " ".join(["map_rack_photo", q(f"{IDENTITY}/rack"), *(q(owners[name]) for name in unit_of)])
        parts = {n["identity"].rpartition("/")[2]: n for n in graph["nodes"] if n["identity"].startswith(IDENTITY + "/")}
        routes = [
            f"map_bench_scalar {q(board[name])} {q(parts[f'{name}.knob_{c.field}']['identity'])} {q(c.field)} {c.step:g} add"
            for name, unit in unit_of.items()
            for c in unit.panel
            if isinstance(c, machines.Knob)
        ]
        yield from routes
        pointers = {}
        records, _ = photo.records(graph, routes, f"{IDENTITY}/rack", None, pointers, self.glass[machines.POINTERS[0]])
        if {k.rpartition("/")[2]: v for k, v in pointers.items()} != {p: self.glass[p] for p in machines.POINTERS}:
            raise ValueError("The photograph's knob pointers are not in the poses they were drawn with")
        yield from records

    def records(self, folder, graph, drawn, controls):
        folder = Path(folder)
        chips = folder / "chips"
        chips.mkdir(parents=True, exist_ok=True)
        q = json.dumps

        receipts = {name: chip_products.install(self.products, folder, name) for name in laws.LAWS}
        site = machines.Site(
            origin=tuple(self.at),
            link_poses=tuple(self.link_poses[b] for b in laws.LINK_BODIES),
            body_poses=tuple(self.body_poses[r] for r in laws.BODY_REGIONS),
            tether=(drawn[self.tether_part], dt_mod.TETHER_VERTS),
            glass=tuple(self.glass[p] for p in machines.GLASS),
        )

        if idle := machines.unrun([
            n | {"identity": n["identity"].removeprefix(IDENTITY + "/")}
            for n in graph["nodes"]
            if n.get("pcb_machine") and n["identity"].startswith(IDENTITY + "/")
        ]):
            raise ValueError("The rigid-body arena has chips that nothing runs: " + "; ".join(idle))

        owners = {n["pcb_machine"]["name"]: n["identity"].rpartition("/")[0] for n in graph["nodes"] if n.get("pcb_machine")}
        board = {unit.name: unit.name.replace("rig-", "Rig ").replace("-", " ") for unit in machines.UNITS}
        owners[machines.DISPLAYS], board[machines.DISPLAYS] = owners[machines.SUPERVISOR], "Rig displays"

        for unit in (*machines.UNITS, machines.FACES):
            for chip in () if unit.passive else machines.circuit(unit).chips().values():
                if chip.kind == "python":
                    module = chip.source.partition(":")[0] + ".py"
                    shutil.copyfile(Path(__file__).resolve().with_name(module), chips / module)
                    (chips / f"chip.{unit.name}.{chip.name}.pyrow").write_text(
                        pcb.python_row_descriptor(chip, unit.name, str(chips / module)),
                        encoding="utf-8",
                    )
            yield f"map_chip_machine {q(owners[unit.name])} {q(board[unit.name])} {q(machines.program_file(unit, site, receipts, folder))}"
            if not unit.passive:
                yield f'timing_crystal {q(board[unit.name])} "Y1" "{machines.CRYSTAL_HZ // 1_000_000} MHz"'

        yield "map_rack_strip " + " ".join(q(w) for w in ("Rig rack strip", *(board[unit.name] for unit in machines.UNITS)))
        for writer, reader, kind in (*machines.CABLES, *machines.FACE_CABLES):
            ends = [(board.get(m, m), port) for m, _, port in (writer.partition("."), reader.partition("."))]
            yield "map_chip_cable " + " ".join(q(w) for end in ends for w in end) + f" {kind}"

        yield from self.rack_photograph(graph, owners, board)

        # Register every rack & pedestal button/knob control face
        presses = {}
        for unit in machines.UNITS:
            for c in unit.panel:
                if isinstance(c, machines.Knob):
                    presses[f"{owners[unit.name]}/{unit.name}.{c.field}"] = None
                elif isinstance(c, machines.Button):
                    presses[f"{owners[unit.name]}/{unit.name}.button_{c.field}"] = (unit.name, c.field, 3, 1.0, 0.0, 0.0)
        for field, *_ in machines.PEDESTAL_BUTTONS:
            presses[f"{IDENTITY}/pedestal/rig-pedestal.button_{field}"] = (machines.SUPERVISOR, field, 3, 1.0, 0.0, 0.0)

        pressed = {line.split('"')[3]: line for line in controls}
        for identity, press in presses.items():
            found = [
                i for i in pressed
                if i == identity or (i.startswith(identity.rpartition(".")[0] + ".") and i.endswith(identity.rpartition(".")[2].removeprefix("button_")))
            ]
            if len(found) != 1:
                raise ValueError(f"{identity} has {len(found)} faces to press: {found}")
            yield pressed[found[0]]
            if press is None:
                continue
            name, field, op, value, low, high = press
            yield f"map_chip_control {q(found[0])} {q(board[name])} {q(field)} {op} {value:.9g} {low:.9g} {high:.9g}"
