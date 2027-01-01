"""The nexus as a level: the round cellar of `hub_room` on Blank Union Template, with a door for every running service.

    python blank_map.py OUT --union-template --room hub_level X 0 Z --products CHIPS

X and Z are where the template has its visitor stand at first, which is then the ring's middle: -6.7 and 9.38. (Not its camera, at -5 and 7:
the walker starts 0.34 of the way to the camera's target behind that.) Nothing of the template is seen
(`veils`), and the nexus's own rack stands outside the wall, out of sight too. The rack has one machine, the NEXUS unit, whose programs
are the ring's law (hub_rows) and the doorman (hub_doorman). It hears which services run from the level's own graph ("graph.services") and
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
from holodeck_machines import If, In, Law, Packet, Python, Row, Unit
from light_table_scene import Placement

IDENTITY, NEXUS, BOARD = "Nexus", "portal-nexus", "Portal nexus"
RACK, RACK_AT, RACK_UNITS = "Nexus rack", (0.0, 0.0, -room.RADIUS - 1.6), 8
B, SLICE = room.MOST, 0.15         # m: the round wall is as solid as boxes along slices of it
GLOWS = {"hub-flame": 60.0, "portal-in": 0.2, "portal-out": 0.2, "portal-lamp": 3.0}
MADE_OF = {"portal-wire": "steel-plate", "portal-steel": "steel-plate", "portal-brass": "brass", "portal-timber": "studio-oak", "portal-paint": "studio-oak"}

NEXUS_UNIT = Unit(NEXUS, "NEXUS", "WHICH SERVICES RUN, AND THE WAY TO EACH", 3, 40.0, (
    In(("services", "occupant")),
    Python("hub_doorman:admit", ("services", "services_came", "directory", "elapsed", "out"), ("bays", "silent"), ("present", "leads")),
    Law("hub_ring", {"angle_next": "angle", "out_next": "out"}), Row("field_poses", ("poses",), outs=("poses_out",)),
    Python("hub_doorman:through", ("occupant", "occupant_came", "angle", "open", "leads", "elapsed"), ("home", "rested"), ("gone", "service", "back")),
    If("gone", (Packet("service", 1, 4), Packet("back", 18, 8)))))
CABLES = (("graph.services", f"{NEXUS}.services", "newest"), ("walker.occupant", f"{NEXUS}.occupant", "newest"),
          (f"{NEXUS}.poses_out", "walker.edits", "poses"), (f"{NEXUS}.back_packet", "walker.edits", "queue:144"),
          (f"{NEXUS}.service_packet", "window.service", "queue:4"))

laws.LAWS.update(hub_rows.LAWS)
laws.LAWS_FROM["hub_ring"] = "hub_rows:RING_SOURCE"
machines.ROMS["hub_ring"] = lambda site: hub_rows.constants(site.origin)
machines.STARTS[NEXUS] = lambda site: {"directory": np.frombuffer(doorman.directory()), "silent": np.zeros(B)}
NAME = doorman.LETTERS // 8
machines.SHAPES.update(services=(doorman.NAMES, NAME), occupant=(1, 10), directory=(len(doorman.DOORS), NAME + 1), bays=(B, NAME), silent=(1, B),
                       leads=(1, B), present=(1, B), angle=(1, B), out=(1, B), open=(1, B), home=(1, 6), service=(1, 1), back=(1, 18))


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

    colour, roughness, metal = (room.FINISHES[name][:3] if name in room.FINISHES else portal_bodies.FINISHES[name])
    return Shining(name.replace("-", "_"), name.replace("-", " "), colour, roughness=roughness, metallic=metal, spec_strength=0.65 * (1 - roughness) + 0.3 * metal,
                   shininess=float(np.clip(2 / roughness ** 4 - 2, 4, 160)), shine=GLOWS.get(name, 0.0))


def _made_of(name):
    return room.FINISHES[name][3] if name in room.FINISHES else MADE_OF.get(name, "elastomer")


@lru_cache(maxsize=1)
def rack():
    """The one machine the room has, in a rack of its own."""
    import crt_bench

    return crt_bench.racked_bench("nexus-rack", "Nexus rack", "What turns the doors of the nexus, outside its wall.", RACK_UNITS,
                                  [[(NEXUS, machines.machine(NEXUS_UNIT))]], [], rack_style="open", keep_order=True, mau=True, binder=False, remote_wall=True)


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    veils = True
    players = ()

    def __init__(self, at, products):
        self.at, self.products = np.asarray(at, float), products
        self.placements = (Placement(RACK, rack(), tuple(self.at + RACK_AT)),)

    def seat(self, first_pose):
        self.rack_pose, self.bays = first_pose, tuple(range(first_pose + 1, first_pose + 1 + B))
        return first_pose + 1 + B

    def items(self):
        return iter(())

    def pose_of(self, identity):
        if identity.startswith(RACK + "/"):
            return self.rack_pose
        place, _, rest = identity.partition("/")
        return self.bays[int(rest.split("/")[0][4:])] if place == IDENTITY and rest.startswith("bay ") else 0

    def meshes(self):
        """The stones, and each bay as it stands at angle 0: its pose turns it to its place."""
        for part, rows in (("stone", room.stone()), *((f"bay {k}", room.bay(k)) for k in range(B))):
            for name, (corners, normals) in rows.items():
                yield f"{IDENTITY}/{part}/{name}", corners, normals, self.at, _made_of(name), finish(name)

    def screens(self):
        return []

    def shown(self, identity, first_panel=0):
        return None

    def solids(self):
        r, out = room.RADIUS, room.RADIUS + 0.4
        yield 0, (-out, -0.3, -out), (out, 0.0, out)
        yield 0, (-out, room.HEIGHT, -out), (out, room.HEIGHT + 0.3, out)
        edges = np.linspace(-r, r, int(np.ceil(2 * r / SLICE)) + 1)
        for a, b in zip(edges, edges[1:]):
            near = 0.0 if a < 0 < b else min(abs(a), abs(b))
            wide = float(np.sqrt(r * r - near * near))
            yield 0, (-out, 0.0, a), (-wide, room.HEIGHT, b)
            yield 0, (wide, 0.0, a), (out, room.HEIGHT, b)
        yield 0, (-out, 0.0, -out), (out, room.HEIGHT, -r)
        yield 0, (-out, 0.0, r), (out, room.HEIGHT, out)

    def records(self, folder, graph, drawn, controls, boxes=()):
        receipts = {"hub_ring": chip_products.install(self.products, Path(folder), "hub_ring")}
        site = machines.Site(origin=tuple(self.at), door_poses=self.bays, membrane=(), pictures=(), picture_size=())
        owners = {n["pcb_machine"]["name"]: n["identity"].rpartition("/")[0] for n in graph["nodes"] if n.get("pcb_machine") and n["identity"].startswith(RACK + "/")}
        yield "map_running_services"
        yield from machines.unit_records((NEXUS_UNIT,), owners, {NEXUS: BOARD}, site, receipts, Path(folder), [("Nexus rack strip", (NEXUS,))], CABLES)
        yield f"map_hidden_pose {self.rack_pose}"
