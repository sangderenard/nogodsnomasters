"""The portal hub's ring, an AbstractTensor law that Turing compiles to a Nodus row.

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

ONE, BAYS = (1, 1), (1, MOST)
LAWS = {"hub_ring": (RING_SOURCE,
                     {"present": BAYS, "angle": BAYS, "out": BAYS, "elapsed": ONE, "before": (MOST, MOST), "count": (MOST, 1), "cosine": (1, 16), "sine": (1, 16),
                      "one": (1, 16), "away_x": (1, 16), "away_z": (1, 16), "middle": (1, 16), "sunk": (1, 16)},
                     {"angle_next": BAYS, "out_next": BAYS, "poses": (MOST, 16), "open": BAYS})}


def constants(middle=(0.0, 0.0, 0.0)):
    """The law's ROM for a ring round `middle`. A pose is a body's turn and place, a row to an axis, its place last."""
    at, (x, _, z) = np.eye(16), middle
    return {"before": np.triu(np.ones((MOST, MOST)), 1), "count": np.ones((MOST, 1)),
            "cosine": [at[0] + at[10] - x * at[12] - z * at[14]], "sine": [at[8] - at[2] - z * at[12] + x * at[14]],
            "one": [at[5] + at[15]], "away_x": [at[12]], "away_z": [at[14]], "middle": [x * at[12] + z * at[14]], "sunk": [-400.0 * at[13]]}


def row_request(name, directory, *, turing_root=None):
    source, inputs, outputs = LAWS[name]
    return write_row_request(f"{name}_row", source, tuple(inputs), tuple(outputs), 1, directory, turing_root=turing_root, shapes={**inputs, **outputs})
