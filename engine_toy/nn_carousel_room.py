"""The NN carousel in a map: a rack with the machine in it, a pose for everything of it that moves, and the table that sets them.

    python blank_map.py OUT --union-template --room nn_carousel_room X 0 Z --products LAWS

LAWS holds the two rows of nn_carousel_poses, a folder each. The map numbers the poses: one for each of the machine's moving bodies,
then one for each network card, then one that is never seen, for the parts of the cables that are drawn bending instead. The table
CAROUSEL takes how the machine stands on its four inputs, `lever`, `turn`, `door` and `seat` (which holder each card is in, see
nn_carousel_poses.State), and gives the walker the poses and the picture the cables. It starts at `level.state`. On `holders` it says
where a card in each of the 48 holders would be, with a card there or not, and on `full` how many cards each one has.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

import chip_products
import holodeck_machines as machines
import holodeck_rows as laws
import nn_carousel
import nn_carousel_poses as baked
from holodeck_machines import If, In, Law, Out, Row, Unit
from light_table_scene import Placement, compose

IDENTITY, RACK, CAROUSEL = "NN carousel", "NN carousel rack", "nn-carousel-positions"
BOARD, RACK_UNITS = "NN carousel positions", 8
POSITIONS = Unit(CAROUSEL, "POSITIONS", "", 0, 0., (
    In(("lever", "turn", "door", "seat")), Law("carousel_poses", {"hung_lever_next": "hung_lever", "hung_turn_next": "hung_turn"}), Out(("holders", "full")), Row("field_poses", ("poses",), outs=("poses_out",)),
    If("moved", (Law("carousel_cables"),)),
    Row("field_mesh", ("mesh",), outs=("mesh_update",))), passive=True)      # always: what a full cable would not take, it sends on a later turn
CABLES = ((f"{CAROUSEL}.poses_out", f"{machines.WALKER}.edits", "poses"), (f"{CAROUSEL}.mesh_update", f"{machines.RASTER}.mesh", "newest"))

laws.LAWS.update(baked.LAWS)
for name, text in (("carousel_poses", "POSES"), ("carousel_cables", "CABLES")):
    laws.LAWS_FROM[name] = f"nn_carousel_poses:{text}_SOURCE"


@lru_cache(maxsize=1)
def rack():
    import crt_bench

    return crt_bench.racked_bench("nn-carousel-rack", "NN carousel rack", "One NN machine over a ring of network cards.", RACK_UNITS,
                                  [[("carousel", nn_carousel.nn_carousel())]], [], rack_style="open", keep_order=True, mau=False, binder=False, remote_wall=True)


def short(identity):
    """A part's name in the carousel, or nothing for a part of something else."""
    return identity.partition(f"/{baked.ROOT}.")[2] if identity.startswith(RACK + "/") else ""


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    players = ()
    state = baked.State()

    def __init__(self, at, products):
        self.at, self.products = np.asarray(at, float), products
        self.placements = (Placement(RACK, rack(), tuple(self.at)),)
        nodes = compose(self.placements)["nodes"]
        self.world = baked.standing({baked.ROOT + "." + name: n for n in nodes if (name := short(n["identity"]))})
        ends = np.array([(np.subtract(n["reference_position"], n["body_half_extent_m"]), np.add(n["reference_position"], n["body_half_extent_m"]))
                         for n in nodes if n.get("body_half_extent_m") is not None and baked.BODIES[-1] not in short(n["identity"])])
        self.box = ends[:, 0].min(0) - self.at, ends[:, 1].max(0) - self.at

    def seat(self, first_pose):
        self.bodies = {name: first_pose + k for k, name in enumerate(baked.BODIES)}
        self.cards = tuple(range(first_pose + len(baked.BODIES), first_pose + len(baked.BODIES) + baked.CARDS))
        self.unseen = self.cards[-1] + 1
        return self.unseen + 1

    def pose_of(self, identity):
        if identity.startswith(IDENTITY + "/"):
            return self.bodies.get(identity.split("/")[1], 0)
        name = short(identity)
        if name and baked.is_cable(name):
            return self.unseen
        if name.startswith("turn.card"):
            return self.cards[int(name[len("turn.card"):].split(".")[0].split("_")[0]) - 1]
        return next((pose for body, pose in self.bodies.items() if name == body or name.startswith((body + ".", body + "_"))), 0)

    def _bent(self):
        return [(f"{IDENTITY}/bent/{material}", first, count, material) for material, (first, count) in baked.cables()["bent"].items()]

    def _skin(self, state):
        """The cables' corners as the row gives them for a state, near enough to start from: its first turn draws them exactly."""
        made = baked.cables()
        near = min(range(len(baked.grid())), key=lambda k: abs(baked.grid()[k][0] - state.lever) + 90. * abs(baked.grid()[k][1] - state.turn))
        rows = (made["mix"][near] @ made["shape"]).reshape(-1, 6)
        return self._placed(rows)

    def _placed(self, rows):
        turn = self.world[:3, :3].T
        return np.concatenate((rows[:, :3] @ turn + self.world[:3, 3], rows[:, 3:] @ turn), 1)

    def meshes(self):
        """The cables: first what bends, one after another as the row sends it, then what goes along with a body."""
        skin = self._skin(self.state)
        for identity, first, count, material in self._bent():
            yield identity, skin[first:first + count, :3], skin[first:first + count, 3:], np.zeros(3), material
        for (body, material), rows in baked.cables()["rigid"].items():
            rows = self._placed(rows)
            yield f"{IDENTITY}/{body or 'still'}/{material}", rows[:, :3], rows[:, 3:], np.zeros(3), material

    def screens(self):
        return []

    def items(self):
        return ()

    def shown(self, identity, first_panel=0):
        return None

    def solids(self):
        yield 0, *self.box

    def records(self, folder, graph, drawn, controls, boxes=()):
        parts = self._bent()
        starts = [drawn[identity] for identity, *_ in parts]
        if starts != [starts[0] + first for _, first, *_ in parts]:
            raise ValueError("The cables that bend are not drawn one after another")
        receipts = {name: chip_products.install(self.products, Path(folder), name) for name in baked.LAWS}
        machines.ROMS["carousel_poses"] = lambda site: baked.pose_constants(self.world)
        machines.ROMS["carousel_cables"] = lambda site: baked.cable_constants(self.world)
        machines.STARTS[CAROUSEL] = lambda site: {**self.state.fields(), "hung_lever": -1., "hung_turn": 0.}      # not hung yet: the first turn draws them
        site = machines.Site(origin=tuple(self.at), door_poses=(*self.bodies.values(), *self.cards), membrane=(), pictures=(), picture_size=(),
                             jacket=(starts[0], baked.CORNERS))
        yield from machines.unit_records((POSITIONS,), {CAROUSEL: f"{RACK}/carousel/{baked.ROOT}"}, {CAROUSEL: BOARD}, site, receipts, Path(folder), (), CABLES)
        yield f"map_hidden_pose {self.unseen}"
        # a card nobody has put in a holder is not seen until somebody says where it is
        yield from (f"map_hidden_pose {pose}" for pose, place in zip(self.cards, self.state.numbers()) if place <= 0)
