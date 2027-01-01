"""Two AbstractTensor laws that Turing compiles to Nodus rows: the portal hub's ring, and `walker_hold`, what holds who swims or climbs.

Each of the ring's MOST bays belongs to one service for as long as that service is there. The doors that are out stand round the
wall in the order of their bays, each at one of MOST places that are all clear of the four hallways, as evenly as those allow. When a service comes, the others go round to make room while its door is still inside the
wall, and then it comes out. When one goes, its door sinks into the wall first, and only then do the others close up. They all go the
same share of their way in a step, so none ever passes another, and a door never moves round with its way open. A bay whose
door is in the wall is out of the level altogether: its torch would be one of the few lamps a picture is drawn with.
"""
import numpy as np

from hot_light_rows import write_row_request
from hub_room import CLEAR, MOST, SPREAD

SLOWLY = 0.35                      # of the way still to go, a second
DEEP = 0.95                        # m: how far into the wall a door is when it is not there
COMES = 0.40                       # of that way, a second
STILL = 0.03                       # radians left among them all: they stand

RING_SOURCE = f"""
def hub_ring_row(present, angle, out, elapsed, before, count, cosine, sine, one, away_x, away_z, middle, sunk):
    dt = elapsed.clamp(min=0.0, max=0.1)
    # a bay has its place on the ring while its service is there, and until its door is in the wall
    hidden = 1.0 - (out * 1e9).clamp(min=0.0, max=1.0)
    has = (present + 1.0 - hidden).clamp(min=0.0, max=1.0)
    number = (has @ count).clamp(min=1.0)
    quarter = ((has @ before) * ({float(MOST)!r} / number) + 1e-9).floor() * {4.0 / MOST!r} + 1e-9
    aim = (quarter.floor() + {CLEAR!r} + (quarter - quarter.floor()) * {SPREAD!r}) * 1.5707963267948966
    left = (aim - angle) * (1.0 - hidden)
    share = (dt * {SLOWLY!r}).clamp(max=1.0)
    # one still in the wall goes straight to its place; the rest wait for a door that has been told to go
    leaving = ((has * (1.0 - present)) @ count).clamp(min=0.0, max=1.0)
    turned = angle + left * share * (1.0 - leaving) + (aim - angle) * hidden
    still = (({STILL!r} - (left.abs() @ count) * (1.0 - leaving)) * 1e9).clamp(min=0.0, max=1.0)
    moved = (out + dt * {COMES!r} * (present * still - (1.0 - present))).clamp(min=0.0, max=1.0)
    c = turned.cos().swapaxes(0, 1)
    s = turned.sin().swapaxes(0, 1)
    into = ({DEEP!r} * (1.0 - moved * moved * (3.0 - 2.0 * moved))).swapaxes(0, 1)
    poses = c @ cosine + s @ sine + one + (s * into) @ away_x + (c * into) @ away_z + middle + hidden.swapaxes(0, 1) @ sunk
    # a door lets somebody through when it is all the way out and stands
    return turned, moved, poses, ((moved - 1.0 + 1e-9) * 1e12).clamp(min=0.0, max=1.0) * still * present
"""

#: What holds somebody who is not on the ground: water, a ladder, a rope. Each of HOLDS spaces is a row of eleven numbers: 1 if it is water,
#: 1 if it is climbed, its low corner, its high corner, the way into a ladder along x and z (none for a rope, which is climbed the way they
#: look), and how high their feet may come in it: under a ceiling, or over a ladder's top. Its low side is the ground in it, its high side the water's top or where a climber's feet can leave it.
#: The law claims the space they are in from the walker (confine_claim.h) and is the ground there: in water it carries them to where their
#: eyes are AFLOAT above its top, slower the faster they go, and looking down and going on is diving; on a ladder they go the way they push,
#: down if they look down, and backing off the lowest rung or a jump lets go. A rope
#: is taken only by looking up it, so nobody is caught who walks by.
HOLDS = 6
EYES, AFLOAT = 1.65, 0.12          # m: the eyes above the feet, and above the water
WADES = 1.38                       # m of water that still can be walked in
CLIMBS, SWIMS, DIVES = 0.40, 0.55, 0.9     # of the speed they walk at: how fast they climb, and what the water takes of it; m/s: how fast they go under

HOLD_SOURCE = f"""
def walker_hold_row(spaces, occupant, elapsed, held, level, speed, foot_last, let, machine, before, slots):
    dt = elapsed.clamp(min=1e-4, max=0.1)
    water = spaces[:, 0:1]
    climb = spaces[:, 1:2]
    x = occupant[:, 0:1]
    z = occupant[:, 2:3]
    foot = occupant[:, 7:8]
    go_x = occupant[:, 5:6]
    go_z = occupant[:, 6:7]
    here_x = ((x - spaces[:, 2:3]) * 1e9).clamp(min=0.0, max=1.0) * ((spaces[:, 5:6] - x) * 1e9).clamp(min=0.0, max=1.0)
    here_z = ((z - spaces[:, 4:5]) * 1e9).clamp(min=0.0, max=1.0) * ((spaces[:, 7:8] - z) * 1e9).clamp(min=0.0, max=1.0)
    here = (water + climb).clamp(max=1.0) * here_x * here_z
    low = spaces[:, 3:4]
    high = spaces[:, 6:7]
    # the way they push: into the ladder, or ahead on a rope
    look_x = occupant[:, 3:4].cos()
    look_z = occupant[:, 3:4].sin()
    rope = climb * (1.0 - (spaces[:, 8:9] * spaces[:, 8:9] + spaces[:, 9:10] * spaces[:, 9:10]).clamp(max=1.0))
    push = spaces[:, 8:9] * go_x + spaces[:, 9:10] * go_z + rope * (look_x * go_x + look_z * go_z)
    # a jump takes the feet off what they stood on, and nothing is caught again for a moment
    off = held.sum(dim=1, keepdim=True) * ((foot - level - 0.13) * 1e9).clamp(min=0.0, max=1.0)
    let1 = (let - dt).clamp(min=0.0).maximum(off * 0.45)
    free = (let1 * 1e9).clamp(min=0.0, max=1.0)
    was = held.swapaxes(0, 1)
    takes = ((foot - low + 0.25) * 1e9).clamp(min=0.0, max=1.0) * ((high - 0.3 - foot) * 1e9).clamp(min=0.0, max=1.0) * ((push - 0.3) * 1e9).clamp(min=0.0, max=1.0)
    # a rope is taken by looking up it, and at its foot nobody who looks ahead is held
    up = ((occupant[:, 4:5] - 0.25) * 1e9).clamp(min=0.0, max=1.0)
    takes = takes * (1.0 - rope * (1.0 - up))
    backs = ((low + 0.03 - foot) * 1e9).clamp(min=0.0, max=1.0) * ((-0.3 - push) * 1e9).clamp(min=0.0, max=1.0).maximum(rope * (1.0 - up))
    keeps = was * ((high - foot - 1e-6) * 1e9).clamp(min=0.0, max=1.0) * (1.0 - backs)
    climbing = climb * here * takes.maximum(keeps) * (1.0 - free)
    deep = ((high - low - {WADES!r}) * 1e9).clamp(min=0.0, max=1.0)
    swimming = water * here * deep * (((high - {EYES - AFLOAT + 0.10!r} - foot) * 1e9).clamp(min=0.0, max=1.0)).maximum(was * ((high - {EYES - AFLOAT - 0.15!r} - foot) * 1e9).clamp(min=0.0, max=1.0)) * (1.0 - off)
    want = climbing.maximum(swimming)
    # a ladder out of the water is first, and of two the first
    rank = want * (1.0 + climb)
    top = want * (1.0 - ((rank.max(dim=0, keepdim=True) - rank) * 1e9).clamp(min=0.0, max=1.0))
    one = top * (1.0 - ((before @ top) * 1e9).clamp(min=0.0, max=1.0))
    has = one.sum(dim=0, keepdim=True)
    had = held.sum(dim=1, keepdim=True)
    at = level * had + foot * (1.0 - had)
    falls = ((foot - foot_last) / dt).clamp(min=-7.0, max=0.0)
    moves = speed * had + falls * (1.0 - had)
    wet = (one * water).sum(dim=0, keepdim=True)
    bottom = (one * low).sum(dim=0, keepdim=True)
    surface = (one * high).sum(dim=0, keepdim=True)
    pushes = (one * push).sum(dim=0, keepdim=True)
    down = ((-0.45 - occupant[:, 4:5]) * 1e9).clamp(min=0.0, max=1.0)
    ahead = look_x * go_x + look_z * go_z
    dives = down * ((ahead - 0.4) * 1e9).clamp(min=0.0, max=1.0)
    floats = ((surface - {EYES - AFLOAT!r} - at) * 2.5).clamp(min=-0.9, max=0.9) * (1.0 - dives) - {DIVES!r} * dives
    drags = moves + (floats - moves) * (4.0 * dt).clamp(max=1.0)
    rungs = {CLIMBS!r} * pushes * (1.0 - 2.0 * down * ((pushes) * 1e9).clamp(min=0.0, max=1.0))
    rate = wet * drags + (1.0 - wet) * rungs
    level1 = (at + rate * dt).maximum(bottom).minimum((one * spaces[:, 10:11]).sum(dim=0, keepdim=True)) * has + foot * (1.0 - has)
    # the ground runs back under them: a ladder holds them before it, the water slows them
    mid_x = (one * (spaces[:, 2:3] + spaces[:, 5:6])).sum(dim=0, keepdim=True) * 0.5
    mid_z = (one * (spaces[:, 4:5] + spaces[:, 7:8])).sum(dim=0, keepdim=True) * 0.5
    belt_x = has * (wet * {-SWIMS!r} * go_x + (1.0 - wet) * ((mid_x - x) * 3.0 - go_x))
    belt_z = has * (wet * {-SWIMS!r} * go_z + (1.0 - wet) * ((mid_z - z) * 3.0 - go_z))
    claim = (machine * slots[0:1, 0:11] + has * slots[1:2, 0:11]
             + (one * spaces[:, 2:3]).sum(dim=0, keepdim=True) * slots[3:4, 0:11] + (bottom - 0.6 * has) * slots[4:5, 0:11]
             + (one * spaces[:, 4:5]).sum(dim=0, keepdim=True) * slots[5:6, 0:11] + (one * spaces[:, 5:6]).sum(dim=0, keepdim=True) * slots[6:7, 0:11]
             + (surface + 2.4 * has) * slots[7:8, 0:11] + (one * spaces[:, 7:8]).sum(dim=0, keepdim=True) * slots[8:9, 0:11])
    contact = (machine * slots[0:1, :] + x * slots[1:2, :] + z * slots[2:3, :] + level1 * slots[3:4, :] + belt_x * slots[6:7, :] + belt_z * slots[7:8, :]
               + 9.0 * (slots[8:9, :] + slots[9:10, :] + slots[10:11, :] + slots[11:12, :]) + occupant[:, 8:9] * slots[12:13, :] + occupant[:, 9:10] * slots[13:14, :])
    return one.swapaxes(0, 1), level1, rate * has, foot, let1, claim, contact, wet, has * (1.0 - wet)
"""

ONE, BAYS = (1, 1), (1, MOST)
LAWS = {"walker_hold": (HOLD_SOURCE,
                        {"spaces": (HOLDS, 11), "occupant": (1, 10), "elapsed": ONE, "held": (1, HOLDS), "level": ONE, "speed": ONE, "foot_last": ONE, "let": ONE,
                         "machine": ONE, "before": (HOLDS, HOLDS), "slots": (14, 14)},
                        {"held_next": (1, HOLDS), "level_next": ONE, "speed_next": ONE, "foot_last_next": ONE, "let_next": ONE, "claim": (1, 11), "contact": (1, 14), "swims": ONE, "climbs": ONE}),
        "hub_ring": (RING_SOURCE,
                     {"present": BAYS, "angle": BAYS, "out": BAYS, "elapsed": ONE, "before": (MOST, MOST), "count": (MOST, 1), "cosine": (1, 16), "sine": (1, 16),
                      "one": (1, 16), "away_x": (1, 16), "away_z": (1, 16), "middle": (1, 16), "sunk": (1, 16)},
                     {"angle_next": BAYS, "out_next": BAYS, "poses": (MOST, 16), "open": BAYS})}


def constants(middle=(0.0, 0.0, 0.0)):
    """The law's ROM for a ring round `middle`. A pose is a body's turn and place, a row to an axis, its place last."""
    at, (x, _, z) = np.eye(16), middle
    return {"before": np.triu(np.ones((MOST, MOST)), 1), "count": np.ones((MOST, 1)),
            "cosine": [at[0] + at[10] - x * at[12] - z * at[14]], "sine": [at[8] - at[2] - z * at[12] + x * at[14]],
            "one": [at[5] + at[15]], "away_x": [at[12]], "away_z": [at[14]], "middle": [x * at[12] + z * at[14]], "sunk": [-400.0 * at[13]]}


def hold_constants(machine):
    """`walker_hold`'s ROM: the number it claims by, which space is before which, and what puts a number in its place."""
    return {"machine": [[float(machine)]], "before": np.tril(np.ones((HOLDS, HOLDS)), -1), "slots": np.eye(14)}


def row_request(name, directory, *, turing_root=None):
    source, inputs, outputs = LAWS[name]
    return write_row_request(f"{name}_row", source, tuple(inputs), tuple(outputs), 1, directory, turing_root=turing_root, shapes={**inputs, **outputs})
