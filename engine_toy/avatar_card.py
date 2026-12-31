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
HEAD = 0                           # its Player Camera head: the number the view rack knows it by
FACE_M = 0.16                      # m: how far before the eyes the camera stands, clear of the face


@dataclass(frozen=True)
class Card:
    """What is written on a memory card."""
    seat: str                      # whose body it is, in the map's register
    body: str = "human"            # BODIES
    eye_m: float = SEAT_EYE        # how high the eyes of the body as it is modelled are
    build: float = 1.0             # its width and depth beside the model's

    def numbers(self):
        return [self.eye_m, self.build]


def _human():
    from house_resident import human_form

    return human_form()


BODIES = {"human": _human}

# observation: the eye, yaw, pitch, eye level, look and walking speed (ActorWalkObservation after its receipt and room)
SOURCE = """
def avatar_card_row(card, observation, level, turned, across, tall, moved, one, eye_at, x_at, y_at, z_at, head_one):
    c = observation[:, 3:4].sin() * card[:, 1:2]
    s = observation[:, 3:4].cos() * card[:, 1:2] * -1.0
    feet = observation[:, 0:3] - observation[:, 5:6] @ level
    flat = observation[:, 4:5].cos()
    head = (observation[:, 0:3] @ eye_at + (observation[:, 3:4].cos() * flat) @ x_at + observation[:, 4:5].sin() @ y_at
            + (observation[:, 3:4].sin() * flat) @ z_at + head_one)
    return c @ turned + s @ across + (observation[:, 5:6] / card[:, 0:1]) @ tall + feet @ moved + one, head
"""


def constants():
    """The chip's ROM: which of a pose's 16 numbers each part of it goes to."""
    at, head = np.eye(16), np.eye(7)
    return {"level": [[0.0, 1.0, 0.0]], "turned": [at[0] + at[10]], "across": [at[2] - at[8]], "tall": [at[5]], "moved": at[12:15],
            "one": [at[15]], "eye_at": head[:3], **{f"{axis}_at": [head[3 + k] + FACE_M * head[k]] for k, axis in enumerate("xyz")},
            "head_one": [HEAD * head[6]]}


ROW = (1, 16)
LAWS = {"avatar_card": (SOURCE, {"card": (1, 2), "observation": (1, 8), "level": (1, 3), "turned": ROW, "across": ROW, "tall": ROW,
                                 "moved": (3, 16), "one": ROW, "eye_at": (3, 7), "x_at": (1, 7), "y_at": (1, 7), "z_at": (1, 7),
                                 "head_one": (1, 7)}, {"pose": ROW, "head": (1, 7)})}


def chip():
    """The avatar chip as the Player machine's board carries it."""
    import pcb

    def signal(count, meaning):
        return pcb.Signal("f64", frame=count, rate_hz=60.0 * count, meaning=meaning)

    return pcb.Chip("avatar", "sympy", (pcb.Pin("card", "in", signal(2, "avatar card")), pcb.Pin("observation", "in", signal(8, "seat observation")),
                                        pcb.Pin("pose", "out", signal(16, "body pose")), pcb.Pin("head", "out", signal(7, "camera head pose"))), source="avatar_card:SOURCE")


def camera_head(player_machine, eye):
    """The camera at the body's eyes, as the package names it: until the chip has read the seat it looks from where the body stands."""
    return {"owner": player_machine, "board": BOARD, "eye": list(map(float, eye)), "direction": [1.0, 0.0, 0.0],
            "circuit": {"boards": [{"chips": [{"source": "nodus.studio.camera.head"}]}]}}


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


def records(folder, products, unit, card, pose):
    """The Player machine's lines: `unit` as it is placed, the card in its bay and the pose of the body that wears it."""
    receipt = chip_products.install(products, folder, "avatar_card")
    values = {"card": card.numbers(), **constants()}
    fields = {"observation": 8, "observation_came": 1, "pose": 16, "head": 7, **{n: int(np.size(v)) for n, v in values.items()}}
    lines, numbers = [], []
    for name, count in fields.items():
        lines.append(f"field {name} {count}")
        if name in values:
            lines.append(f"value {name} {sum(map(len, numbers))} {count}")
            numbers.append(np.asarray(values[name], np.float64).ravel())
    columns = " ".join(f"{n} {n}" for n in (*LAWS["avatar_card"][1], "pose", "head"))
    lines += ["seat", "message observation 88 3", "if observation_came", f'law "{receipt}" {columns}', "out pose", "out head", "end", f"poses pose {pose}"]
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
