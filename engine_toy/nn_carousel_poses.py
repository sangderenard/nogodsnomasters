"""The NN carousel's positions, baked for a map: a pose for every body of it that moves, for every card, and the shape of its cables.

How it stands is a State: where its lever, its ring and its door are, in degrees, and for every network card which of the ring's 48
holders it is in. A holder's place goes round with the ring, and it may be empty. A card that is in no holder is put away, and not
seen, or somebody has it in hand: then its pose is theirs, and the carousel says nothing about it (`field_poses` passes over a pose
whose last number is not 1).

Every pose is baked from the joints the machine declares (part_motion). Each of its sixteen numbers is a sum of the sines and cosines
of the three angles, so a pose is one row of a table, `BODY` for the bodies and `HOLDER` for the holders, and `carousel_poses` is that
sum. What hangs between the turning ring and the lifted machine bends. Its shapes are baked at every bay the ring stops at and at
LIFTS heights, kept as the RANK shapes they are all made of, and `carousel_cables` is the one between the nearest four.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import os
from pathlib import Path

import numpy as np

import nn_carousel as carousel
import nn_carousel_lift as gear
from slot_ring import BAYS, SEATS

ROOT = "nn-carousel"
BODIES = ("lift", "turn", "lever", "follower", "tie", "door")
DOOR_DEG = 110.
CARDS, HOLDERS = len(carousel.NETWORKS), BAYS * SEATS
AWAY, IN_HAND = -1, 0                       # what a card's holder is when it is in none
LIFTS, RANK = 5, 24
STEP_DEG = 360. / BAYS
TURNS = 2 * round(gear.TURN_DEG / STEP_DEG) + 1
CABLES = ("lines", "supply_bus", "supply_machine")
BAKES = Path(os.environ.get("POSE_BAKE_DIR", Path(__file__).with_name("pose_bakes")))


@dataclass(frozen=True)
class State:
    """Where the carousel stands. `seats`: the holder of each network's card, 1 to 48, or AWAY, or IN_HAND."""
    lever: float = 0.
    turn: float = 0.
    door: float = 0.
    seats: dict = field(default_factory=lambda: {key: place for place, key in enumerate(carousel.NETWORKS, 1)})

    def __post_init__(self):
        if not (0. <= self.lever <= gear.LEVER_DEG and abs(self.turn) <= gear.TURN_DEG and 0. <= self.door <= DOOR_DEG):
            raise ValueError("The lever, the ring or the door is past its stop")
        if self.lever < gear.LEVER_DEG and abs(self.turn / STEP_DEG - round(self.turn / STEP_DEG)) > 1e-9:
            raise ValueError("The ring cannot stand between two bays with the machine down on its cards")
        if unknown := self.seats.keys() - carousel.NETWORKS.keys():
            raise ValueError(f"The carousel has no card {sorted(unknown)}")
        full = [place for place in self.seats.values() if place > 0]
        if len(set(full)) != len(full):
            raise ValueError("Two cards are in one holder")
        for card, place in enumerate(self.numbers(), 1):
            if place > HOLDERS or place < AWAY or place > 0 and not fits()[int(place) - 1, card - 1]:
                raise ValueError(f"Card {card} does not go in holder {place:.0f}")

    def numbers(self):
        return np.array([float(self.seats.get(key, AWAY)) for key in carousel.NETWORKS])

    def fields(self):
        """As the law's inputs."""
        return {"lever": [[self.lever]], "turn": [[self.turn]], "door": [[self.door]], "seat": [self.numbers()]}

    def machine(self, **how):
        """The carousel built standing like this."""
        return carousel.nn_carousel(lever=self.lever, turn=self.turn, door=self.door,
                                    seats={key: place if place > 0 else None for key, place in self.seats.items()}, **how)


@lru_cache(maxsize=1)
def fits():
    """Which holder takes which card: a card is laid out for one side of a bay, its neighbour stands with its back to it."""
    return np.array([[float(holder % SEATS == card % SEATS) for card in range(CARDS)] for holder in range(HOLDERS)])


def about(origin, axis, radians):
    k = np.asarray(axis, float)
    cross = np.array(((0., -k[2], k[1]), (k[2], 0., -k[0]), (-k[1], k[0], 0.)))
    m = np.eye(4)
    m[:3, :3] = np.eye(3) + np.sin(radians) * cross + (1. - np.cos(radians)) * cross @ cross
    m[:3, 3] = origin - m[:3, :3] @ origin
    return m


def _flat(m):
    """A pose's sixteen numbers, column by column."""
    return np.swapaxes(m, -1, -2).reshape(*m.shape[:-2], 16)


def features(lever, turn, door):
    a = np.radians((lever, turn, door))
    return np.array((1., np.cos(a[0]), np.sin(a[0]), np.cos(a[1]), np.sin(a[1]), np.cos(a[2]), np.sin(a[2])))


@lru_cache(maxsize=1)
def _closed():
    """The machine shut, its joints by their short names, and the frame of a card in each holder."""
    import part_motion

    graph = State().machine().build_graph()
    joints = {j["name"].split(f"{ROOT}.")[-1]: j for j in part_motion.articulation(graph)["joints"]}
    disc = next(n for n in graph["nodes"] if n["identity"] == f"{ROOT}.turn")
    frames = np.tile(np.eye(4), (HOLDERS, 1, 1))
    for frame, numbers in zip(frames, np.asarray(disc["card_holders"], float), strict=True):
        frame[:3, 0], frame[:3, 1], frame[:3, 2] = numbers[3:], (0., 1., 0.), np.cross(numbers[3:], (0., 1., 0.))
        frame[:3, 3] = numbers[:3] + disc["reference_position"]
    return graph, joints, frames


def bodies_at(lever, turn, door):
    """Each body's motion from where it stands when the machine is shut, through the joints it declares."""
    joints = _closed()[1]
    turned = lambda name, degrees: about(np.array(joints[name]["origin"]), joints[name]["axis"], np.radians(degrees))  # noqa: E731
    up = np.eye(4)
    up[:3, 3] = gear.raised(lever) * np.array(joints["lift"]["axis"])
    swung = turned("lever", lever)
    return np.array((up, turned("turn", turn), swung, turned("follower", lever), swung @ turned("tie", lever), turned("door", door)))


def standing(placed=None):
    """Where the machine stands in a composed graph, as a matrix: `placed` is its nodes there, by their names in the machine."""
    if placed is None:
        return np.eye(4)
    here = {n["identity"]: np.asarray(n["reference_position"], float) for n in _closed()[0]["nodes"]}
    names = sorted(here.keys() & placed.keys())
    a, b = (np.array([of[n] for n in names]) for of in (here, {n: np.asarray(placed[n]["reference_position"], float) for n in names}))
    u, _, v = np.linalg.svd((a - a.mean(0)).T @ (b - b.mean(0)))
    m = np.eye(4)
    m[:3, :3] = (u @ np.diag((1., 1., np.linalg.det(u @ v))) @ v).T
    m[np.abs(m) < 1e-12] = 0.
    m[:3, 3] = b.mean(0) - m[:3, :3] @ a.mean(0)
    if np.abs(a @ m[:3, :3].T + m[:3, 3] - b).max() > 1e-6:
        raise ValueError("The placed carousel is not the one that was baked")
    return m


def _table(poses_of, count, world, back):
    """The table that gives `count` poses from the features, found at scattered positions and held to them. Each is taken to where
    the carousel stands, `world`; `back` is what it is given first, which for a part drawn there is the way from there."""
    rng = np.random.default_rng(1)
    states = rng.uniform((0., -gear.TURN_DEG, 0.), (gear.LEVER_DEG, gear.TURN_DEG, DOOR_DEG), (40, 3))
    want = np.array([_flat(world @ poses_of(*s) @ back).ravel() for s in states])
    given = np.array([features(*s) for s in states])
    table = np.linalg.lstsq(given, want, rcond=None)[0]
    table[np.abs(table) < 1e-12] = 0.
    for k in (3, 7, 11, 15):                                # what is not rounded: a pose's last row is 0 0 0 1
        table[:, k::16] = 0.
    table[0, 15::16] = 1.
    if np.abs(given @ table - want).max() > 1e-9:
        raise ValueError("The carousel's poses are not a sum of its angles' sines and cosines")
    return table.reshape(7, count * 16)


def pose_constants(world=None):
    """`carousel_poses`' ROM, for a carousel that stands at `world`."""
    world = np.eye(4) if world is None else world
    frames, back = _closed()[2], np.linalg.inv(world)
    # a holder's pose is the corner and the sides of a card in it; a card goes there from the holder it is drawn in
    holders = _table(lambda *s: bodies_at(*s)[1] @ frames, HOLDERS, world, np.eye(4))
    carry = np.zeros((4 * CARDS, 4 * CARDS))
    for card in range(CARDS):
        home = np.linalg.inv(frames[card]) @ back
        home[3] = 0., 0., 0., 1.
        carry[4 * card:4 * card + 4, 4 * card:4 * card + 4] = home.T
    at, slots = np.eye(len(BODIES) + CARDS), np.eye(7)
    return {"slots": slots, "body": _table(bodies_at, len(BODIES), world, back), "holder": holders, "place": np.arange(1., HOLDERS + 1.)[:, None], "fits": fits(),
            "carry": carry, "body_at": at[:, :len(BODIES)], "card_at": at[:, len(BODIES):], "last": np.eye(16)[15:], "ones": np.ones((1, CARDS))}


POSES_SOURCE = f"""
def carousel_poses_row(lever, turn, door, seat, hung_lever, hung_turn, slots, body, holder, place, fits, carry, body_at, card_at, last, ones):
    a = lever.clamp(min=0.0, max={gear.LEVER_DEG!r}) * {np.pi / 180.!r}
    b = turn.clamp(min={-gear.TURN_DEG!r}, max={gear.TURN_DEG!r}) * {np.pi / 180.!r}
    c = door.clamp(min=0.0, max={DOOR_DEG!r}) * {np.pi / 180.!r}
    stands = (slots[0:1, :] + a.cos() @ slots[1:2, :] + a.sin() @ slots[2:3, :] + b.cos() @ slots[3:4, :] + b.sin() @ slots[4:5, :]
              + c.cos() @ slots[5:6, :] + c.sin() @ slots[6:7, :])
    bodies = (stands @ body).reshape({len(BODIES)}, 16)
    holders = stands @ holder
    # which holder each card is in: 1 in its row, and none for a holder that does not take it or has two
    at = (seat + 0.5).floor()
    inside = (1.0 - (place @ ones - at).abs()).clamp(min=0.0) * fits
    full = inside @ ones.swapaxes(0, 1)
    held = inside * ((2.0 - full).clamp(min=0.0, max=1.0) @ ones)
    frames = (held.swapaxes(0, 1) @ holders.reshape({HOLDERS}, 16)).reshape({4 * CARDS}, 4)
    cards = (carry @ frames).reshape({CARDS}, 16)
    away = (0.0 - at).clamp(min=0.0, max=1.0).swapaxes(0, 1)
    # what hangs is only drawn again when the lever or the ring has moved since
    moved = (lever - hung_lever).abs() + (turn - hung_turn).abs()
    return body_at @ bodies + card_at @ (cards + away @ last), holders, full, moved, lever + 0.0, turn + 0.0
"""


# ------------------------------------------------------------------------------------- what hangs
def _hanging(state):
    """Every cable's triangles, a place and a normal to a corner, with the machine standing at (lever, turn)."""
    from vehicle_mesh import _node_solid_geometry

    found = []
    for node in carousel.nn_carousel(lever=state[0], turn=state[1], seats={}).build_graph()["nodes"]:
        if is_cable(node["identity"]):
            corners, normals = (np.asarray(a, float).reshape(-1, 3) for a in _node_solid_geometry(node)[:2])
            found.append((node["material"], np.concatenate((corners, normals), 1)))
    return [material for material, _ in found], [len(rows) // 3 for _, rows in found], np.concatenate([rows for _, rows in found])


def is_cable(identity):
    return identity.split(f"{ROOT}.")[-1].startswith(CABLES)


def grid():
    return [(float(np.degrees(np.arcsin(u))), float(t)) for u in np.linspace(0., 1., LIFTS) for t in STEP_DEG * (np.arange(TURNS) - TURNS // 2)]


@lru_cache(maxsize=1)
def cables(workers=6):
    """The cables, baked: {"bent": {material: (corners there, first corner)}, "mix", "shape", "rigid": {(body, material): corners and
    normals}}. A triangle that only goes up with the machine or only round with the ring is drawn on that body; the rest bend."""
    key = hashlib.sha256(b"".join(Path(__file__).with_name(n).read_bytes() for n in ("nn_carousel.py", "nn_carousel_lift.py", "slot_ring.py",
                                                                                   "connector_bin.py", "vehicle_mesh.py"))
                         + repr((grid(), CABLES)).encode()).hexdigest()[:16]
    path = BAKES / f"nn-carousel-cables-{key}.npz"
    if not path.exists():
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(workers) as pool:
            made = list(pool.map(_hanging, grid(), chunksize=3))
        if any(m[:2] != made[0][:2] for m in made):
            raise ValueError("A cable has other parts in another place")
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, materials=np.repeat(made[0][0], made[0][1]), shapes=np.stack([m[2] for m in made]).astype(np.float32))
    with np.load(path) as kept:
        materials, shapes = kept["materials"], kept["shapes"].astype(float)
    corners = shapes.shape[1]
    home = shapes[grid().index((0., 0.))].reshape(-1, 3, 6)
    off = np.full((3, len(materials)), 0.)
    for (lever, turn), shape in zip(grid(), shapes):
        motion = bodies_at(lever, turn, 0.)
        for k, m in enumerate((np.eye(4), motion[0], motion[1])):
            np.maximum(off[k], np.abs(home[..., :3] @ m[:3, :3].T + m[:3, 3] - shape.reshape(-1, 3, 6)[..., :3]).max((1, 2)), out=off[k])
    body, bends = off.argmin(0), off.min(0) > 2e-5
    rigid = {(("", "lift", "turn")[k], str(material)): home[mine].reshape(-1, 6) for k in range(3) for material in np.unique(materials)
             if (mine := ~bends & (body == k) & (materials == material)).any()}
    order, bent, first = [], {}, 0
    for material in np.unique(materials[bends]):
        rows = np.flatnonzero(bends & (materials == material))
        order.append(rows)
        bent[str(material)] = first, 3 * len(rows)
        first += 3 * len(rows)
    which = np.concatenate(order)
    table = shapes.reshape(len(shapes), corners // 3, 3, 6)[:, which].reshape(len(shapes), -1)
    scale = np.tile((1., 1., 1., .01, .01, .01), first)     # a place to a tenth of a millimetre, a normal to a hundredth
    u = np.linalg.svd((table * scale) @ (table * scale).T)[0][:, :RANK]
    return {"bent": bent, "mix": u, "shape": u.T @ table, "rigid": rigid, "corners": first}


def cable_constants(world=None):
    """`carousel_cables`' ROM, for a carousel that stands at `world`."""
    world = np.eye(4) if world is None else world
    baked = cables()
    shape = baked["shape"].reshape(RANK, -1, 6)
    # a place is turned and moved, and how much of `moved` a shape takes is the sum of what it gives to the one that is drawn
    whole = np.linalg.lstsq(baked["mix"], np.ones(len(baked["mix"])), rcond=None)[0]
    if np.abs(baked["mix"] @ whole - 1.).max() > 1e-4:
        raise ValueError("The baked shapes cannot be moved together")
    shape = np.concatenate((shape[..., :3] @ world[:3, :3].T + whole[:, None, None] * world[:3, 3], shape[..., 3:] @ world[:3, :3].T), -1)
    return {"lifts": np.arange(float(LIFTS))[None], "turns": np.arange(float(TURNS))[None], "mix": baked["mix"], "shape": shape.reshape(RANK, -1)}


CORNERS = 9828                      # of triangles that bend; `cables` is held to it, for a law is compiled for one size
CABLES_SOURCE = f"""
def carousel_cables_row(lever, turn, lifts, turns, mix, shape):
    up = (lever.clamp(min=0.0, max={gear.LEVER_DEG!r}) * {np.pi / 180.!r}).sin() * {LIFTS - 1.!r}
    bay = turn.clamp(min={-gear.TURN_DEG!r}, max={gear.TURN_DEG!r}) * {1. / STEP_DEG!r} + {float(TURNS // 2)!r}
    near_up = (1.0 - (lifts - up).abs()).clamp(min=0.0)
    near_bay = (1.0 - (turns - bay).abs()).clamp(min=0.0)
    near = (near_up.swapaxes(0, 1) @ near_bay).reshape(1, {LIFTS * TURNS})
    return (near @ mix) @ shape
"""

ONE = (1, 1)
LAWS = {"carousel_poses": (POSES_SOURCE,
                           {"lever": ONE, "turn": ONE, "door": ONE, "seat": (1, CARDS), "hung_lever": ONE, "hung_turn": ONE, "slots": (7, 7), "body": (7, 16 * len(BODIES)), "holder": (7, 16 * HOLDERS),
                            "place": (HOLDERS, 1), "fits": (HOLDERS, CARDS), "carry": (4 * CARDS, 4 * CARDS), "body_at": (len(BODIES) + CARDS, len(BODIES)),
                            "card_at": (len(BODIES) + CARDS, CARDS), "last": (1, 16), "ones": (1, CARDS)},
                           {"poses": (len(BODIES) + CARDS, 16), "holders": (1, 16 * HOLDERS), "full": (HOLDERS, 1), "moved": ONE, "hung_lever_next": ONE, "hung_turn_next": ONE}),
        "carousel_cables": (CABLES_SOURCE, {"lever": ONE, "turn": ONE, "lifts": (1, LIFTS), "turns": (1, TURNS), "mix": (LIFTS * TURNS, RANK), "shape": (RANK, 6 * CORNERS)},
                            {"mesh": (1, 6 * CORNERS)})}


def row_request(name, directory, *, turing_root=None):
    import chip_products

    return chip_products.request(LAWS, name, directory, turing_root=turing_root)
