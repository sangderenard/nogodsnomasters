"""Avatars on memory cards: a player's body is what the card in the Player machine's bay says it is.

A card names a seat of the map's register, the body its owner wears and how it is worn. The Player machine's avatar chip reads
the card beside what the walker says of that seat, and poses the body where the seat stands. Its seat chip walks the seat with
the first player's own controls for as long as another machine holds the receivers swapped (`SWAP`), and only then.

    records(...)   what the level's builder lays the machine from (Nodus tools/house_build/build_chips.cpp)
"""
from dataclasses import asdict, dataclass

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


def _drone():
    import avatar_drone

    return avatar_drone.drone()


def _pack(body):
    import avatar_pack

    return avatar_pack.wear(body)


BODIES = {"human": _human, "person": _person, "drone": _drone}
GEAR = {"": lambda body: body, "pack": _pack}


def body(card):
    """The body a card says, with what it wears."""
    return GEAR[card.wears](BODIES[card.body]())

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

GEAR_POSES = 7                     # what the gear law gives: the body, its battery, the battery's breaker, its four charge lamps
#: What it carries. `held` is the inventory's word on the battery: 0 where nobody has it, or who has. It hangs on this body's back,
#: stands where it was made to stand, or is out of sight in another's bag; its breaker's handle and its lamps go with it.
GEAR_SOURCE = """
def avatar_gear_row(pose, held, closed, soc, who, worn_at, off, same, hidden, steps, to_body, to_battery, to_handle, to_lamps):
    carried = (1.0 - (held - who).abs()).clamp(min=0.0, max=1.0)
    stood = (1.0 - held.abs()).clamp(min=0.0, max=1.0)
    battery = carried * (worn_at @ pose.reshape(4, 4)) + stood * same + (1.0 - carried - stood) * hidden
    handle = (closed * same + (1.0 - closed) * off) @ battery
    lit = ((soc - steps) * 1000000000.0).clamp(min=0.0, max=1.0)
    lamps = lit @ battery.reshape(1, 16) + (1.0 - lit) @ hidden.reshape(1, 16)
    return to_body @ pose + to_battery @ battery.reshape(1, 16) + to_handle @ handle.reshape(1, 16) + to_lamps @ lamps, carried
"""


def gear_constants(who, worn, off):
    """The gear law's ROM: the number the inventory knows this seat by, what takes the battery from its stand to its back, and what
    turns the breaker's handle over."""
    rows, hidden = np.eye(GEAR_POSES), np.zeros((4, 4))
    hidden[3, 3] = 1.0
    return {"who": [[float(who)]], "worn_at": worn, "off": off, "same": np.eye(4), "hidden": hidden,
            "steps": [[0.25 * k + 0.125] for k in range(4)],              # as battery_pack lights them
            "to_body": rows[:, :1], "to_battery": rows[:, 1:2], "to_handle": rows[:, 2:3], "to_lamps": rows[:, 3:]}


def constants():
    """The chip's ROM: which of a pose's 16 numbers each part of it goes to."""
    at, seat = np.eye(16), np.eye(6)
    return {"level": [[0.0, 1.0, 0.0]], "turned": [at[0] + at[10]], "across": [at[2] - at[8]], "tall": [at[5]], "moved": at[12:15],
            "one": [at[15]], "eye_at": seat[:3], **{f"{axis}_at": [seat[3 + k]] for k, axis in enumerate("xyz")}}


ROW = (1, 16)
LAWS = {"avatar_card": (SOURCE, {"card": (1, 2), "observation": (1, 8), "level": (1, 3), "turned": ROW, "across": ROW, "tall": ROW,
                                 "moved": (3, 16), "one": ROW, "eye_at": (3, 6), "x_at": (1, 6), "y_at": (1, 6), "z_at": (1, 6)},
                        {"pose": ROW, "seat": (1, 6)}),
        "avatar_gear": (GEAR_SOURCE, {"pose": ROW, "held": (1, 1), "closed": (1, 1), "soc": (1, 1), "who": (1, 1), "worn_at": (4, 4), "off": (4, 4),
                                      "same": (4, 4), "hidden": (4, 4), "steps": (4, 1), "to_body": (GEAR_POSES, 1), "to_battery": (GEAR_POSES, 1),
                                      "to_handle": (GEAR_POSES, 1), "to_lamps": (GEAR_POSES, 4)},
                        {"poses": (GEAR_POSES, 16), "carried": (1, 1)})}


def chips():
    """The avatar's two chips as the Player machine's board carries them, and the trace between them."""
    import pcb

    def signal(count, meaning):
        return pcb.Signal("f64", frame=count, rate_hz=60.0 * count, meaning=meaning)

    avatar = pcb.Chip("avatar", "sympy", (pcb.Pin("card", "in", signal(2, "avatar card")), pcb.Pin("observation", "in", signal(8, "seat observation")),
                                        pcb.Pin("pose", "out", signal(16, "body pose")), pcb.Pin("seat", "out", signal(6, "eye and where it looks"))), source="avatar_card:SOURCE")
    gear = pcb.Chip("gear", "sympy", (pcb.Pin("pose", "in", signal(16, "body pose")), pcb.Pin("held", "in", signal(1, "who has the battery")),
                                      pcb.Pin("closed", "in", signal(1, "battery breaker")), pcb.Pin("soc", "in", signal(1, "battery charge")),
                                      pcb.Pin("poses", "out", signal(16 * GEAR_POSES, "gear poses")), pcb.Pin("carried", "out", signal(1, "battery on the back"))),
                    source="avatar_card:GEAR_SOURCE")
    return [avatar, gear], [pcb.Trace("avatar.pose", ("gear.pose",))]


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
        values |= gear.values | {"closed": [[1.0]], "soc": [[gear.soc]]}
    values["bays"] = [float(bool(name)) for name in fitted]          # who is plugged in, for whatever asks
    fields = {"observation": 8, "observation_came": 1, "lead": 5, "pose": 16, "seat": 6, **{n: int(np.size(v)) for n, v in values.items()}}
    if gear:                       # both of these before the inventory and the pack have said anything
        fields |= {"held": 1, "poses": 16 * GEAR_POSES, "carried": 1, "elapsed": 1}
    lines, numbers = [], []
    for name, count in fields.items():
        lines.append(f"field {name} {count}")
        if name in values:
            lines.append(f"value {name} {sum(map(len, numbers))} {count}")
            numbers.append(np.asarray(values[name], np.float64).ravel())
    columns = " ".join(f"{n} {n}" for n in (*LAWS["avatar_card"][1], "pose", "seat"))
    lines += ["seat", "in lead", "out bays", "message observation 88 3", "if observation_came", f'law "{receipt}" {columns}', "out pose", "out seat", "end"]
    if gear:
        law = chip_products.install(products, folder, "avatar_gear")
        lines += [f"window held {3 + gear.item}", "in closed soc", f'law "{law}" ' + " ".join(f"{n} {n}" for n in (*LAWS["avatar_gear"][1], "poses", "carried")),
                  "out carried", " ".join(("poses poses", str(pose), *map(str, gear.poses)))]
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
