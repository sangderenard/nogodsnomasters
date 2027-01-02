"""A door between two levels, as the board beside it decides it: has the body walked through?

Nodus's `seat_door` row (house/seat_door.h) holds the body's three cables to the walker and can join them to the walker of the level
on the other side. It asks that level first, and crosses on its yes. This law is what tells it to.

A door stands in each level at the same place of the crossing. Whoever goes through the one is put down before the other, looking away
from it. It is shut to a body that hangs on a cord, whose other end is a thing of the level it would leave.

    portal_door     a turn of it. `asks` are the row's seven numbers: the side the body is to be on, where it is put down there, where
                    the one it leaves is put away
"""
import numpy as np

BEFORE = 0.9                       # m: how far before the other door it is put down
NEAR = 1.0                         # m: it goes through a door from no farther than this in one turn: who is put down behind one has not

SOURCE = f"""
def portal_door_row(eye, side, cord, before, last, wanted, middles, outs, rights, half, arrivals, parked, first, second, to_side, to_place, to_park):
    here = first * (1.0 - side) + second * side
    there = first * side + second * (1.0 - side)
    gap = eye - here @ middles
    along = (gap * (here @ outs)).sum(dim=1, keepdim=True)
    across = (gap * (here @ rights)).sum(dim=1, keepdim=True)
    within = ((here @ half - across.maximum(across * -1.0)) * 1e9).clamp(min=0.0, max=1.0)
    behind = 1.0 - (along * 1e9).clamp(min=0.0, max=1.0)          # on the threshold is through
    was_before = (before * 1e9).clamp(min=0.0, max=1.0)
    near = (({NEAR!r} - before + along) * 1e9).clamp(min=0.0, max=1.0)
    same = 1.0 - (side - last) * (side - last)
    loose = 1.0 - (cord * 1e9).clamp(min=0.0, max=1.0)
    asked = (wanted - side) * (wanted - side)
    goes = (was_before * behind * near * within).maximum(asked * behind) * loose * same
    wanted_next = side + goes * (1.0 - 2.0 * side)
    asks = wanted_next @ to_side + (there @ arrivals) @ to_place + (here @ parked) @ to_park
    return along * same, side * 1.0, wanted_next, asks
"""

ONE = (1, 1)
LAWS = {"portal_door": (SOURCE, {"eye": (1, 3), **{n: ONE for n in ("side", "cord", "before", "last", "wanted")},
                                 **{n: (2, 3) for n in ("middles", "outs", "rights")}, "half": (2, 1), "arrivals": (2, 3), "parked": (2, 3),
                                 "first": (1, 2), "second": (1, 2), "to_side": (1, 7), "to_place": (3, 7), "to_park": (3, 7)},
                        {"before_next": ONE, "last_next": ONE, "wanted_next": ONE, "asks": (1, 7)})}


def constants(here, there, eye=1.65, away=-50.0):
    """`here` and `there`: each level's door, (middle of its threshold x z, the way out of it x z, half its width)."""
    middles, outs, rights, half, arrivals, parked = [], [], [], [], [], []
    for x, z, ox, oz, wide in (here, there):
        out = np.array((ox, 0.0, oz)) / np.hypot(ox, oz)
        middles.append((x, 0.0, z))
        outs.append(out)
        rights.append((-out[2], 0.0, out[0]))
        half.append((wide,))
        arrivals.append((x + out[0] * BEFORE, eye, z + out[2] * BEFORE))
        parked.append((x, away, z))
    slots = np.eye(7)
    return {n: np.asarray(v, float) for n, v in dict(middles=middles, outs=outs, rights=rights, half=half, arrivals=arrivals, parked=parked,
            first=[[1, 0]], second=[[0, 1]], to_side=slots[:1], to_place=slots[1:4], to_park=slots[4:]).items()}
