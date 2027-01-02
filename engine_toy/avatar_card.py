"""Avatars on memory cards: a player's body is what the card in the Player machine's bay says it is.

A card names a seat of the map's register, the body its owner wears and how it is worn. The Player machine's avatar chip reads
the card beside what the walker says of that seat, and poses the body where the seat stands. Its seat chip walks the seat with
the first player's own controls for as long as another machine holds the receivers swapped (`SWAP`), and only then.

    records(...)   what the level's builder lays the machine from (Nodus tools/house_build/build_chips.cpp)
"""
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

import chip_products

SEAT_EYE = 1.65                    # m: how high a walker's eye stands (WalkActor::eye_height)
BOARD = "Player machine"           # the machine's table in the level
SWAP = f"{BOARD}.receivers swapped"        # a byte: 1 while the first player's controls also walk the seat
CRYSTAL = "16 MHz"


@dataclass(frozen=True)
class Card:
    """What is written on a memory card."""
    seat: str                      # whose body it is, in the map's register
    body: str = "human"            # BODIES
    eye_m: float = SEAT_EYE        # how high the eyes of the body as it is modelled are
    build: float = 1.0             # its width and depth beside the model's
    wears: str = ""                # GEAR

    def numbers(self):
        return [self.eye_m, self.build]


def _human():
    from house_resident import human_form

    return human_form()


def _person():
    import avatar_body

    return avatar_body.person()


def _walker():
    import avatar_body

    return avatar_body.walker()


def _drone():
    import avatar_drone

    return avatar_drone.drone()


def _pack(body):
    import avatar_pack

    return avatar_pack.wear(body)


BODIES = {"human": _human, "person": _person, "walker": _walker, "drone": _drone}
GEAR = {"": lambda body: body, "pack": _pack}


def body(card):
    """The body a card says, with what it wears."""
    return GEAR[card.wears](BODIES[card.body]())

def limbs(card):
    """The parts of a card's body that have poses of their own, in the order they come after the body's."""
    import avatar_body

    return avatar_body.LIMBS if card.body == "walker" else ()


def pose_of(card, identity, first):
    """Which pose a part of the body has: a limb its own, and everything else the body's, the `first` of them."""
    return next((first + 1 + k for k, limb in enumerate(limbs(card)) if identity.endswith(f".{limb}")), first)


# observation: the eye, yaw, pitch, eye level, look and walking speed (ActorWalkObservation after its receipt and room)
SOURCE = """
def avatar_card_row(card, observation, level, turned, across, tall, moved, one, eye_at, x_at, y_at, z_at):
    c = observation[:, 3:4].sin() * card[:, 1:2]
    s = observation[:, 3:4].cos() * card[:, 1:2] * -1.0
    feet = observation[:, 0:3] - observation[:, 5:6] @ level
    flat = observation[:, 4:5].cos()
    seat = (observation[:, 0:3] @ eye_at + (observation[:, 3:4].cos() * flat) @ x_at + observation[:, 4:5].sin() @ y_at
            + (observation[:, 3:4].sin() * flat) @ z_at)
    return c @ turned + s @ across + (observation[:, 5:6] / card[:, 0:1]) @ tall + feet @ moved + one, seat
"""

GAIT_KEYS, GAIT_POSES = 24, 14      # moments in a round of the walk; the chest and the thirteen limbs (avatar_body.LIMBS)
PACE = 0.98                        # m/s: how fast the walk goes as it was made
LONGEST, SHORTEST = 1.25, 0.35     # its steps beside those it was made with, at a run and at a creep
#: It walks. The round goes on by as much as the body has moved over the ground, so a foot that stands stays where it stands, and the
#: poses are mixed from the two moments beside it. The slower it goes the shorter its steps, and standing still it stands. What its
#: chest does, its eyes and the socket in its head do too.
GAIT_SOURCE = f"""
def avatar_gait_row(body, seat_card, stood, going, phase, gain, elapsed, keys, moment, stride, same, here, flat, one, eye_at, look_at, eye):
    dt = elapsed.clamp(min=1e-4, max=0.1)
    now = body.reshape(4, 4) @ here
    now = now[3:4, :]
    moved = (now - stood) * flat
    far = ((moved * moved) @ one + 1e-18).sqrt()
    # a body set down elsewhere has not walked there
    far = far * ((0.6 - far) * 1e9).clamp(min=0.0, max=1.0)
    going_next = going + (far / dt - going) * (10.0 * dt).clamp(max=1.0)
    steps = ((going_next - 0.06) * 1e9).clamp(min=0.0, max=1.0) * ({SHORTEST!r} + {1.0 - SHORTEST!r} / {PACE!r} * going_next).clamp(max={LONGEST!r})
    gain_next = gain + (steps - gain) * (8.0 * dt).clamp(max=1.0)
    ahead = ((moved * seat_card[:, 3:6]) @ one + 0.3 * far) * 1e9
    way = ahead.clamp(min=-1.0, max=1.0)
    phase_next = phase + way * far / (stride * gain_next.clamp(min={SHORTEST!r}))
    phase_next = phase_next - ((phase_next - 1.0) * 1e15 + 1.0).clamp(min=0.0, max=1.0) + (phase_next * -1e15).clamp(min=0.0, max=1.0)
    d = phase_next * {float(GAIT_KEYS)!r} - moment
    mixed = (1.0 - d.abs()).clamp(min=0.0) + (1.0 - (d - {float(GAIT_KEYS)!r}).abs()).clamp(min=0.0)
    taken = (mixed @ keys) * gain_next + same * (1.0 - gain_next)
    figure_poses = (taken.reshape({4 * GAIT_POSES}, 4) @ body.reshape(4, 4)).reshape({GAIT_POSES}, 16) * 1.0
    pose = figure_poses[0:1, :]
    seat = (eye @ pose.reshape(4, 4) @ here) @ eye_at + seat_card @ look_at
    return now, going_next, phase_next, gain_next, figure_poses, pose, seat
"""


def gait_constants():
    """The gait law's ROM: the walk made for this body by the creature workshop (creature/stock/person-walk.npz)."""
    import avatar_body

    made = np.load(Path(__file__).resolve().parent / "creature" / "stock" / "person-walk.npz")
    keys, stride = avatar_body.gait(made, made["goes"][2])
    seat = np.eye(6)
    return {"keys": keys.reshape(GAIT_KEYS, 16 * GAIT_POSES), "moment": np.arange(GAIT_KEYS)[None], "stride": [[stride]],
            "same": np.tile(np.eye(4).ravel(), GAIT_POSES)[None], "here": np.eye(4)[:, :3], "flat": [[1.0, 0.0, 1.0]], "one": np.ones((3, 1)),
            "eye_at": seat[:3], "look_at": seat @ np.diag((0.0, 0.0, 0.0, 1.0, 1.0, 1.0)), "eye": [[0.0, SEAT_EYE, 0.0, 1.0]]}


GEAR_POSES = 7 + GAIT_POSES - 1    # what the gear law gives: the body, its battery, the battery's breaker, its four charge lamps, and its limbs
#: What it carries. `held` is the inventory's word on the battery: 0 where nobody has it, or who has. It hangs on this body's back,
#: stands where it was made to stand, or is out of sight in another's bag; its breaker's handle and its lamps go with it.
GEAR_SOURCE = """
def avatar_gear_row(pose, figure_poses, held, closed, soc, who, worn_at, off, same, hidden, steps, to_body, to_battery, to_handle, to_lamps, to_limbs):
    carried = (1.0 - (held - who).abs()).clamp(min=0.0, max=1.0)
    stood = (1.0 - held.abs()).clamp(min=0.0, max=1.0)
    battery = carried * (worn_at @ pose.reshape(4, 4)) + stood * same + (1.0 - carried - stood) * hidden
    handle = (closed * same + (1.0 - closed) * off) @ battery
    lit = ((soc - steps) * 1000000000.0).clamp(min=0.0, max=1.0)
    lamps = lit @ battery.reshape(1, 16) + (1.0 - lit) @ hidden.reshape(1, 16)
    return to_body @ pose + to_battery @ battery.reshape(1, 16) + to_handle @ handle.reshape(1, 16) + to_lamps @ lamps + to_limbs @ figure_poses, carried
"""


def gear_constants(who, worn, off):
    """The gear law's ROM: the number the inventory knows this seat by, what takes the battery from its stand to its back, and what
    turns the breaker's handle over."""
    rows, hidden = np.eye(GEAR_POSES), np.zeros((4, 4))
    hidden[3, 3] = 1.0
    return {"who": [[float(who)]], "worn_at": worn, "off": off, "same": np.eye(4), "hidden": hidden,
            "steps": [[0.25 * k + 0.125] for k in range(4)],              # as battery_pack lights them
            "to_body": rows[:, :1], "to_battery": rows[:, 1:2], "to_handle": rows[:, 2:3], "to_lamps": rows[:, 3:7],
            "to_limbs": np.concatenate([np.zeros((GEAR_POSES, 1)), rows[:, 7:]], axis=1)}


def constants():
    """The chip's ROM: which of a pose's 16 numbers each part of it goes to."""
    at, seat = np.eye(16), np.eye(6)
    return {"level": [[0.0, 1.0, 0.0]], "turned": [at[0] + at[10]], "across": [at[2] - at[8]], "tall": [at[5]], "moved": at[12:15],
            "one": [at[15]], "eye_at": seat[:3], **{f"{axis}_at": [seat[3 + k]] for k, axis in enumerate("xyz")}}


ROW = (1, 16)
LAWS = {"avatar_card": (SOURCE, {"card": (1, 2), "observation": (1, 8), "level": (1, 3), "turned": ROW, "across": ROW, "tall": ROW,
                                 "moved": (3, 16), "one": ROW, "eye_at": (3, 6), "x_at": (1, 6), "y_at": (1, 6), "z_at": (1, 6)},
                        {"pose": ROW, "seat": (1, 6)}),
        "avatar_gait": (GAIT_SOURCE, {"body": ROW, "seat_card": (1, 6), "stood": (1, 3), **{n: (1, 1) for n in ("going", "phase", "gain", "elapsed")},
                                      "keys": (GAIT_KEYS, 16 * GAIT_POSES), "moment": (1, GAIT_KEYS), "stride": (1, 1), "same": (1, 16 * GAIT_POSES), "here": (4, 3),
                                      "flat": (1, 3), "one": (3, 1), "eye_at": (3, 6), "look_at": (6, 6), "eye": (1, 4)},
                        {"stood_next": (1, 3), **{f"{n}_next": (1, 1) for n in ("going", "phase", "gain")}, "figure_poses": (GAIT_POSES, 16), "pose": ROW, "seat": (1, 6)}),
        "avatar_gear": (GEAR_SOURCE, {"pose": ROW, "figure_poses": (GAIT_POSES, 16), "held": (1, 1), "closed": (1, 1), "soc": (1, 1), "who": (1, 1), "worn_at": (4, 4), "off": (4, 4),
                                      "same": (4, 4), "hidden": (4, 4), "steps": (4, 1), "to_body": (GEAR_POSES, 1), "to_battery": (GEAR_POSES, 1),
                                      "to_handle": (GEAR_POSES, 1), "to_lamps": (GEAR_POSES, 4), "to_limbs": (GEAR_POSES, GAIT_POSES)},
                        {"poses": (GEAR_POSES, 16), "carried": (1, 1)})}


def chips():
    """The avatar's three chips as the Player machine's board carries them, and the trace between them."""
    import pcb

    def signal(count, meaning):
        return pcb.Signal("f64", frame=count, rate_hz=60.0 * count, meaning=meaning)

    avatar = pcb.Chip("avatar", "sympy", (pcb.Pin("card", "in", signal(2, "avatar card")), pcb.Pin("observation", "in", signal(8, "seat observation")),
                                        pcb.Pin("pose", "out", signal(16, "body pose")), pcb.Pin("seat", "out", signal(6, "eye and where it looks"))), source="avatar_card:SOURCE")
    gait = pcb.Chip("gait", "sympy", (pcb.Pin("body", "in", signal(16, "body pose")), pcb.Pin("seat_card", "in", signal(6, "eye and where it looks")),
                                      pcb.Pin("pose", "out", signal(16, "chest pose")), pcb.Pin("figure_poses", "out", signal(16 * GAIT_POSES, "limb poses")),
                                      pcb.Pin("seat", "out", signal(6, "walking eye and where it looks"))), source="avatar_card:GAIT_SOURCE")
    gear = pcb.Chip("gear", "sympy", (pcb.Pin("pose", "in", signal(16, "chest pose")), pcb.Pin("figure_poses", "in", signal(16 * GAIT_POSES, "limb poses")), pcb.Pin("held", "in", signal(1, "who has the battery")),
                                      pcb.Pin("closed", "in", signal(1, "battery breaker")), pcb.Pin("soc", "in", signal(1, "battery charge")),
                                      pcb.Pin("poses", "out", signal(16 * GEAR_POSES, "gear poses")), pcb.Pin("carried", "out", signal(1, "battery on the back"))),
                    source="avatar_card:GEAR_SOURCE")
    return [avatar, gait, gear], [pcb.Trace("avatar.pose", ("gait.body",)), pcb.Trace("avatar.seat", ("gait.seat_card",)), pcb.Trace("gait.pose", ("gear.pose",)),
                                  pcb.Trace("gait.figure_poses", ("gear.figure_poses",))]


def write(machine, cards):
    """Write `cards` on the memory cards in the machine's bays, the first in bay 1."""
    bays = sorted((p for p in machine.parts if p.attributes.get("memory_bay")), key=lambda p: p.attributes["memory_bay"])
    if len(cards) > len(bays):
        raise ValueError(f"{machine.identity} has {len(bays)} memory card bays")
    for bay, card in zip(bays, cards):
        bay.attributes["avatar_card"] = asdict(card)
    return machine


def read(graph):
    """The avatars on the memory cards in place in a level: the bay's part and its card, in bay order."""
    found = [(n["memory_bay"], n["identity"], Card(**n["avatar_card"])) for n in graph["nodes"] if n.get("avatar_card")]
    return [(identity, card) for _, identity, card in sorted(found, key=lambda f: f[:2])]


def bays(graph, count=4):
    """What each memory card bay of the Player machine says: the name of the seat on its card, "" where it has none."""
    cards = {n["memory_bay"]: n["avatar_card"]["seat"] for n in graph["nodes"] if n.get("avatar_card")}
    return [cards.get(k + 1, "") for k in range(count)]


@dataclass(frozen=True)
class Gear:
    """The battery a seat carries: its item in the inventory, the poses the gear law gives it after the body's, and that law's ROM."""
    item: int
    poses: tuple
    values: dict
    soc: float


def records(folder, products, unit, card, pose, gear=None, fitted=("",) * 4):
    """The Player machine's lines: `unit` as it is placed, the card in its bay, the pose of the body that wears it and its gear."""
    receipt = chip_products.install(products, folder, "avatar_card")
    values = {"card": card.numbers(), **constants()}
    if gear:
        if not limbs(card):
            raise ValueError(f"{card.seat} carries a pack and has the body {card.body}, which does not walk")
        made = gait_constants()
        clash = {n: f"gait_{n}" for n in made}            # the two laws before it have columns of the same names
        values |= gear.values | {clash[n]: v for n, v in made.items()} | {"closed": [[1.0]], "soc": [[gear.soc]]}
    values["bays"] = [float(bool(name)) for name in fitted]          # who is plugged in, for whatever asks
    fields = {"observation": 8, "observation_came": 1, "lead": 5, "pose": 16, "seat": 6, **{n: int(np.size(v)) for n, v in values.items()}}
    if gear:                       # both of these before the inventory and the pack have said anything
        fields |= {"held": 1, "poses": 16 * GEAR_POSES, "carried": 1, "elapsed": 1, "body": 16, "seat_card": 6, "figure_poses": 16 * GAIT_POSES, "stood": 3, "going": 1, "phase": 1,
                   "gain": 1}
    lines, numbers = [], []
    for name, count in fields.items():
        lines.append(f"field {name} {count}")
        if name in values:
            lines.append(f"value {name} {sum(map(len, numbers))} {count}")
            numbers.append(np.asarray(values[name], np.float64).ravel())
    stands = {"pose": "body", "seat": "seat_card"} if gear else {}            # of one that walks, the card says where it is and not yet how
    columns = " ".join(f"{n} {stands.get(n, n)}" for n in (*LAWS["avatar_card"][1], "pose", "seat"))
    lines += ["seat", "in lead", "out bays", "message observation 88 3", "if observation_came", f'law "{receipt}" {columns}']
    if gear:
        takes, gives = LAWS["avatar_gait"][1:]
        bound = {n: clash.get(n, n) for n in takes} | {n: n.removesuffix("_next") for n in gives}
        lines += [f'law "{chip_products.install(products, folder, "avatar_gait")}" ' + " ".join(f"{n} {f}" for n, f in bound.items()), "out figure_poses"]
    lines += ["out pose", "out seat", "end"]
    if gear:
        law = chip_products.install(products, folder, "avatar_gear")
        lines += [f"window held {3 + gear.item}", "in closed soc", f'law "{law}" ' + " ".join(f"{n} {n}" for n in (*LAWS["avatar_gear"][1], "poses", "carried")),
                  "out carried", " ".join(("poses poses", str(pose), *map(str, gear.poses), *(str(pose + 1 + k) for k in range(GAIT_POSES - 1))))]
        yield f'map_chip_cable "inventory" "state for installed sockets" "{BOARD}" "held" newest'
    else:
        lines.append(f"poses pose {pose}")
    (folder / "chips").mkdir(parents=True, exist_ok=True)
    program = folder / "chips" / "player-machine.program.txt"
    program.write_text("\n".join(lines) + "\n", encoding="utf-8")
    np.concatenate(numbers).astype("<f8").tofile(program.with_suffix(".f64"))
    yield f'map_chip_machine "{unit}" "{BOARD}" "{program.relative_to(folder).as_posix()}"'
    yield f'timing_crystal "{BOARD}" "Y1" "{CRYSTAL}"'
    yield f'map_chip_cable "walker" "player commands" "{BOARD}" "commands" queue:48'
    yield f'map_chip_cable "{BOARD}" "orders" "walker" "{card.seat} order" queue:48'
    yield f'map_chip_cable "walker" "{card.seat} receipt" "{BOARD}" "receipts" queue:16'
    yield f'map_chip_cable "walker" "{card.seat} observation" "{BOARD}" "observation" packet:88'
    yield f'map_chip_cable "{BOARD}" "poses_out" "walker" "edits" poses'
