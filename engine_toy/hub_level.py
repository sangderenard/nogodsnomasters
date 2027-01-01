"""The nexus as a level: the round cellar of `hub_room` on Blank Union Template, with a door for every running service.

    python blank_map.py OUT --union-template --room hub_level X 0 Z --products CHIPS

X and Z are where the template has its visitor stand at first, which is then the ring's middle: -6.7 and 9.38. (Not its camera, at -5 and 7:
the walker starts 0.34 of the way to the camera's target behind that.) Nothing of the template is seen
(`veils`), and the nexus's own rack stands outside the wall, out of sight too. The rack has one machine, the NEXUS unit, whose programs
are the ring's law (hub_rows) and the doorman (hub_doorman). Under it is the LABYRINTH unit (labyrinth.py): it sets the stones of the labyrinth
behind the four hallways down about whoever walks there, and does what the labyrinth does to them. The QUARRY unit (wounds.py) takes what leaves
a muzzle to what it hits. The pistols and their bench are the house's (game_reloader), and so is the board that answers their triggers. The NEXUS hears which services run from the level's own graph ("graph.services") and
who is in the room from the walker, turns each bay with its pose, and tells the window which service to join next ("window.service").
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

import board_from_pcb  # noqa: F401  the rack builder's own
import chip_products
import holodeck_machines as machines
import holodeck_rows as laws
import hub_doorman as doorman
import hub_room as room
import hub_rows
import labyrinth
import labyrinth_stone
import projectile_machine
import wounds
from holodeck_machines import If, In, Law, Message, Out, Packet, Python, Row, Unit
from light_table_scene import Placement, compose

IDENTITY, NEXUS, BOARD = "Nexus", "portal-nexus", "Portal nexus"
MAZE, MAZE_BOARD = "nexus-labyrinth", "Nexus labyrinth"
HUNT, HUNT_BOARD = "nexus-quarry", "Nexus quarry"
BENCH, BENCH_AT, TRIGGER, ROUNDS = "Gun bench", (-2.0, 0.0, -2.55), "Nexus projectile trigger", 3     # the house's, with what reloads three pistols
RACK, RACK_AT, RACK_UNITS = "Nexus rack", (-room.RADIUS - 1.2, 0.0, -room.RADIUS - 1.2), 10    # in the rock between two hallways
B, SLICE = room.MOST, 0.15         # m: the round wall is as solid as boxes along slices of it
GLOWS = {"hub-flame": 60.0, "lab-flame": 130.0, "lab-eye": 1.6, "lab-sky": 1.2, "portal-in": 0.2, "portal-out": 0.2, "portal-lamp": 3.0}
MADE_OF = {"portal-wire": "steel-plate", "portal-steel": "steel-plate", "portal-brass": "brass", "portal-timber": "studio-oak", "portal-paint": "studio-oak"}

NEXUS_UNIT = Unit(NEXUS, "NEXUS", "WHICH SERVICES RUN, AND THE WAY TO EACH", 3, 40.0, (
    In(("services", "occupant")),
    Python("hub_doorman:admit", ("services", "services_came", "directory", "elapsed", "out"), ("bays", "silent"), ("present", "leads")),
    Law("hub_ring", {"angle_next": "angle", "out_next": "out"}), Row("field_poses", ("poses",), outs=("poses_out",)),
    Python("hub_doorman:through", ("occupant", "occupant_came", "angle", "open", "leads", "elapsed"), ("home", "rested"), ("gone", "service", "back")),
    If("gone", (Packet("service", 1, 4), Packet("back", 18, 8)))))
MAZE_UNIT = Unit(MAZE, "LABYRINTH", "WHAT STANDS ABOUT WHOEVER IS IN IT", 2, 30.0, (
    In(("occupant", "life")),
    Python("labyrinth:mind", ("occupant", "occupant_came", "elapsed", "high", "nexus", "life"), ("ways", "mood", "home"), ("taken", "back", "quarry")),
    Python("labyrinth:hold", ("occupant", "ways", "high", "nexus", "mood"), (), ("spaces",)),
    Law("walker_hold", {f"{n}_next": n for n in ("held", "level", "speed", "foot_last", "let")}), Out(("claim", "contact")),
    Python("labyrinth:lay", ("occupant", "ways", "high", "lure", "nexus", "mood", "bear_joints"), ("set_down", "stones"), ()),
    Row("field_poses", ("stones",), outs=("poses_out",)),
    Out(("stones", "quarry")), If("taken", (Packet("back", 18, 8),))))
HUNT_UNIT = Unit(HUNT, "QUARRY", "WHAT A BULLET DOES ON ITS WAY, AND WHAT BECOMES OF THE ANIMAL", 2, 30.0, (
    In(("stones", "quarry")), Message("launch", 208),
    Python("wounds:take", ("stones", "quarry", "launch", "launch_came", "elapsed", "flesh", "shapes", "joints", "walls", "rim", "beast"), ("vitals", "spots", "record"), ("life",)),
    Out(("life",)), Row("field_poses", ("spots",), outs=("poses_out",))), own_thread=True)
CABLES = (("graph.services", f"{NEXUS}.services", "newest"), ("walker.occupant", f"{NEXUS}.occupant", "newest"),
          (f"{NEXUS}.poses_out", "walker.edits", "poses"), (f"{NEXUS}.back_packet", "walker.edits", "queue:144"),
          (f"{NEXUS}.service_packet", "window.service", "queue:4"), ("walker.occupant", f"{MAZE}.occupant", "newest"),
          (f"{MAZE}.poses_out", "walker.edits", "poses"), (f"{MAZE}.back_packet", "walker.edits", "queue:144"),
          (f"{MAZE}.claim", "walker.confine claim", "newest"), (f"{MAZE}.contact", "walker.confine contact", "newest"),
          (f"{MAZE}.stones", f"{HUNT}.stones", "newest"), (f"{MAZE}.quarry", f"{HUNT}.quarry", "newest"), ("trigger.actor shot launch", f"{HUNT}.launch", "queue:208"),
          (f"{HUNT}.life", f"{MAZE}.life", "newest"), (f"{HUNT}.poses_out", "walker.edits", "poses"))

laws.LAWS.update(hub_rows.LAWS)
laws.LAWS_FROM["hub_ring"], laws.LAWS_FROM["walker_hold"] = "hub_rows:RING_SOURCE", "hub_rows:HOLD_SOURCE"
machines.ROMS["hub_ring"], machines.ROMS["walker_hold"] = lambda site: hub_rows.constants(site.origin), lambda site: hub_rows.hold_constants(1)
machines.STARTS[MAZE] = lambda site: labyrinth.constants(site.origin, labyrinth_stone.bear_joints())
machines.STARTS[HUNT] = lambda site: hunt_constants(site.origin)
machines.STARTS[NEXUS] = lambda site: {"directory": np.frombuffer(doorman.directory()), "silent": np.zeros(B)}
NAME = doorman.LETTERS // 8
machines.SHAPES.update(services=(doorman.NAMES, NAME), occupant=(1, 10), directory=(len(doorman.DOORS), NAME + 1), bays=(B, NAME), silent=(1, B),
                       high=(labyrinth.SIDE,) * 2, lure=(labyrinth.SIDE,) * 2, nexus=(1, 3), ways=(labyrinth.SIDE, 2 * labyrinth.SIDE),
                       mood=(1, labyrinth.MOODS), bear_joints=(14, 3), set_down=(labyrinth.COUNT + 1, 4), stones=(labyrinth.COUNT, 16), leads=(1, B), present=(1, B), angle=(1, B), out=(1, B), open=(1, B), home=(1, 6), service=(1, 1), back=(1, 18))


def still():
    """What is solid of the room and of its four hallways, which never move: boxes about the middle of its floor."""
    r, out, half = room.RADIUS, labyrinth_stone.MOUTH, room.HALL / 2
    rim = r + 0.4
    yield (-rim, -0.3, -rim), (rim, 0.0, rim)
    yield (-rim, room.HEIGHT, -rim), (rim, room.HEIGHT + 0.3, rim)
    edges = np.unique(np.concatenate([np.linspace(-r, r, int(np.ceil(2 * r / SLICE)) + 1), [-half, half]]).round(6))
    for a, b in zip(edges, edges[1:]):
        near = 0.0 if a < 0 < b else min(abs(a), abs(b))
        wide = float(np.sqrt(r * r - near * near))
        if a >= half - 1e-6 or b <= -half + 1e-6:                            # the hallways along x are open
            yield (-rim, 0.0, a), (-wide, room.HEIGHT, b)
            yield (wide, 0.0, a), (rim, room.HEIGHT, b)
    for z0, z1 in ((-rim, -r), (r, rim)):                                    # and those along z
        yield (-rim, 0.0, z0), (-half, room.HEIGHT, z1)
        yield (half, 0.0, z0), (rim, room.HEIGHT, z1)
    for way in labyrinth.WAYS:                                               # each hallway from the round wall to the first cell
        for (x0, x1), (y0, y1) in (((-half - 0.35, -half), (-0.3, 3.0)), ((half, half + 0.35), (-0.3, 3.0)), ((-half, half), (-0.3, 0.0)), ((-half, half), (labyrinth_stone.LOW, 3.0))):
            ends = np.array([(x * way[1] + z * way[0], z * way[1] - x * way[0]) for x in (x0, x1) for z in (r, out)])
            yield (ends[:, 0].min(), y0, ends[:, 1].min()), (ends[:, 0].max(), y1, ends[:, 1].max())


def bench():
    """The house's reload bench, its pistols and what they take. Only its trigger board is in it: what a bullet does is worked out in the rack."""
    import game_reloader

    return game_reloader.reloader_station(boards=("trigger",), rounds=ROUNDS)


BENCH_BOX = tuple(a + b for a, b in zip(BENCH_AT, (-0.42, 0.0, -0.24))), tuple(a + b for a, b in zip(BENCH_AT, (0.42, 0.91, 0.24)))


def loose(placement):
    """What of the bench goes in an inventory: a part to take each by, and the box about it."""
    parts = {}
    for node in compose([placement])["nodes"]:
        parts.setdefault(node["identity"].rpartition("/")[0], []).append(node)
    for nodes in parts.values():
        for n in nodes:
            if "game_item" in n:
                ends = np.array([(np.subtract(p["reference_position"], p["body_half_extent_m"]), np.add(p["reference_position"], p["body_half_extent_m"])) for p in nodes])
                yield {"part": n["identity"], "label": n["portable_label"], "position": list(n["reference_position"]), "radius": 0.07 if n["game_item"]["kind"] == "pistol" else 0.03,
                       "low": ends[:, 0].min(0).tolist(), "high": ends[:, 1].max(0).tolist(), "kind": n.get("interaction_tool", ""), "game_item": n["game_item"]}


@lru_cache(maxsize=1)
def quarry():
    """The bear's insides, carried by the bodies it is drawn in: (flesh, shapes, joints, (kg, brain m3, spacing))."""
    from creature import anatomy, anybody

    body = anybody.load(Path(anybody.__file__).parent / "stock/animals/black-bear.glb")
    inside = anatomy.lay_out(body)
    carried = {bone: k for k, bones in enumerate(labyrinth_stone.BEAR) for bone in bones}
    flesh, shapes = inside.onto([carried[b.name] for b in body.skeleton.bones])
    return flesh, shapes, labyrinth_stone.bear_joints(), (inside.kg, inside.brain_m3, inside.spacing)


def hunt_constants(origin):
    """The quarry machine's ROM and how its fields start. What stops a bullet is what stops a walker."""
    flesh, shapes, joints, beast = quarry()
    stones = [(number, *low, *high) for number, (kind, _) in enumerate((kind, k) for kind, count in labyrinth.PIECES for k in range(count)) for low, high in labyrinth_stone.solids(kind)]
    return {"flesh": flesh, "shapes": shapes, "joints": joints, "beast": np.array([beast]), "rim": np.array([(origin[0], origin[2], room.RADIUS)]), **wounds.start(),
            "walls": np.array([(-1, *(np.array(low) + origin), *(np.array(high) + origin)) for low, high in still()] + stones, float)}


machines.SHAPES.update(launch=(1, 26), life=(1, 8), quarry=(1, 6), flesh=quarry()[0].shape, shapes=quarry()[1].shape, joints=(14, 3), beast=(1, 3), rim=(1, 3), vitals=(1, wounds.VITALS),
                       spots=(wounds.SPOTS + wounds.MARKS, 16), record=(1, 5), walls=hunt_constants((0.0, 0.0, 0.0))["walls"].shape)


FINISHES = {**room.FINISHES, **labyrinth_stone.FINISHES}


def finish(name):
    """How a finish of the room or of a door is drawn; the torches' flames and a door's own light shine."""
    from engine_mesh import Material

    import portal_bodies

    @dataclass(frozen=True)
    class Shining(Material):
        shine: float = 0.0

        def pbr_record(self):
            record = super().pbr_record()
            record[8:11] = [self.shine * c for c in self.albedo]
            return record

    colour, roughness, metal = (FINISHES[name][:3] if name in FINISHES else portal_bodies.FINISHES[name])
    return Shining(name.replace("-", "_"), name.replace("-", " "), colour, roughness=roughness, metallic=metal, spec_strength=0.65 * (1 - roughness) + 0.3 * metal,
                   shininess=float(np.clip(2 / roughness ** 4 - 2, 4, 160)), shine=GLOWS.get(name, 0.0))


def _made_of(name):
    return FINISHES[name][3] if name in FINISHES else MADE_OF.get(name, "elastomer")


@lru_cache(maxsize=1)
def rack():
    """The one machine the room has, in a rack of its own."""
    import crt_bench

    return crt_bench.racked_bench("nexus-rack", "Nexus rack", "What turns the doors of the nexus, outside its wall.", RACK_UNITS,
                                  [[(NEXUS, machines.machine(NEXUS_UNIT))], [(MAZE, machines.machine(MAZE_UNIT))], [(HUNT, machines.machine(HUNT_UNIT))]], [], rack_style="open", keep_order=True, mau=True, binder=False, remote_wall=True)


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    veils = sunless = True
    players = ()

    def __init__(self, at, products):
        self.at, self.products = np.asarray(at, float), products
        self.placements = (Placement(RACK, rack(), tuple(self.at + RACK_AT)), Placement(BENCH, bench(), tuple(self.at + BENCH_AT)))
        self.loose = tuple(loose(self.placements[1]))

    def seat(self, first_pose):
        self.rack_pose, self.bays = first_pose, tuple(range(first_pose + 1, first_pose + 1 + B))
        self.stones = tuple(range(first_pose + 1 + B, first_pose + 1 + B + labyrinth.COUNT))
        first = first_pose + 1 + B + labyrinth.COUNT
        self.spots = tuple(range(first, first + len(wounds.start()["spots"])))
        self.held = {item["part"].rpartition("/")[0] + "/": self.spots[-1] + 1 + k for k, item in enumerate(self.loose)}
        return self.spots[-1] + 1 + len(self.held)

    def items(self):
        """The pistols, and what reloads them."""
        for item in self.loose:
            yield {**item, "pose": self.pose_of(item["part"])}

    def pose_of(self, identity):
        if identity.startswith(RACK + "/"):
            return self.rack_pose
        if identity.startswith(BENCH + "/"):
            return self.held.get(identity.rpartition("/")[0] + "/", 0)
        place, _, rest = identity.partition("/")
        kind, _, number = rest.split("/")[0].partition(" ")
        return {"bay": self.bays, "piece": self.stones, "spot": self.spots}[kind][int(number)] if place == IDENTITY and number else 0

    def meshes(self):
        """The stones, and each bay as it stands at angle 0: its pose turns it to its place."""
        for part, rows in (("stone", room.stone()), ("hallways", labyrinth_stone.hallways()), ("rock", labyrinth_stone.rock_about()), *((f"bay {k}", room.bay(k)) for k in range(B))):
            for name, (corners, normals) in rows.items():
                yield f"{IDENTITY}/{part}/{name}", corners, normals, self.at, _made_of(name), finish(name)
        # a piece of the labyrinth stands as if in a cell at the level's 0: its pose is where it is
        for number, (kind, k) in enumerate((kind, k) for kind, count in labyrinth.PIECES for k in range(count)):
            for name, (corners, normals) in labyrinth_stone.meshes(kind, k).items():
                yield f"{IDENTITY}/piece {number}/{name}", corners, normals, np.zeros(3), _made_of(name), finish(name)

        for number in range(len(self.spots)):
            for name, (corners, normals) in labyrinth_stone.spot(number < wounds.SPOTS, number).items():
                yield f"{IDENTITY}/spot {number}/{name}", corners, normals, np.zeros(3), _made_of(name), finish(name)

    def screens(self):
        return []

    def shown(self, identity, first_panel=0):
        return None

    @property
    def bounds(self):
        """Where anybody may go at all: the labyrinth is far wider and deeper than the template's floor."""
        wide = (labyrinth.EDGE + 1) * labyrinth.CELL
        return self.at - (wide, 12.0, wide), self.at + (wide, 12.0, wide)

    def solids(self):
        for low, high in (*still(), BENCH_BOX):
            yield 0, low, high
        # what is solid of the labyrinth, as each piece stands in a cell at the level's 0
        for number, (kind, _) in enumerate((kind, k) for kind, count in labyrinth.PIECES for k in range(count)):
            for low, high in labyrinth_stone.solids(kind):
                yield self.stones[number], low - self.at, high - self.at

    def records(self, folder, graph, drawn, controls, boxes=()):
        receipts = {name: chip_products.install(self.products, Path(folder), name) for name in hub_rows.LAWS}
        site = machines.Site(origin=tuple(self.at), door_poses=self.bays, stones=self.stones, spots=self.spots, membrane=(), pictures=(), picture_size=())
        owners = {n["pcb_machine"]["name"]: n["identity"].rpartition("/")[0] for n in graph["nodes"] if n.get("pcb_machine") and n["identity"].startswith(RACK + "/")}
        yield "map_running_services"
        settings = Path(folder) / "projectile" / "trigger.settings"
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_bytes(projectile_machine._trigger_settings())
        yield f'map_projectile_trigger_board "{TRIGGER}" "projectile/trigger.settings"'
        yield from machines.unit_records((NEXUS_UNIT, MAZE_UNIT, HUNT_UNIT), owners, {NEXUS: BOARD, MAZE: MAZE_BOARD, HUNT: HUNT_BOARD}, site, receipts, Path(folder),
                                         [("Nexus rack strip", (NEXUS, MAZE, HUNT))], CABLES)
        yield f"map_hidden_pose {self.rack_pose}"
