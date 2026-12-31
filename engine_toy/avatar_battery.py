"""The battery pack the second body carries, and what the body draws from it.

The pack is fourteen of the workshop's lithium iron phosphate cells in series (`battery_cells`, the same cell law every battery
here uses). The body draws a little to stand, more with every metre a second it walks and with the square of a run. While the
cord is in the back of its head the charger at the rack carries the body and fills the pack with what is left; the charger is on
the room's own mains, so a room without power charges nothing. The two talk through the cord: the pack's `asks` go down it
(whether it is in, the amps the body draws, how much of a full charge it takes now, its volts, its charge) and `supply_a` comes up. With the cord out the pack carries it alone, and an empty one
leaves the body standing.

    avatar_battery     a turn of the pack's own management chip
    avatar_charger     a turn of the charger in the rack
"""
import numpy as np

import battery_cells

CELL = battery_cells.CELLS["lfp-32700"]
SERIES = 14
START = 0.15                       # how full the pack is when the level starts
STAND_W, WALK_W, RUN_W = 45.0, 160.0, 60.0        # standing; for each m/s; for each (m/s)^2
CHARGER = 0.92                     # its efficiency, mains to pack
EMPTY, WEAK = 0.01, 0.06           # of its charge: where the body stops, and where its steps begin to shorten

SOURCE = f"""
def avatar_battery_row(soc, last, seat, feed, elapsed, capacity_ah, r_ohm, peukert, charge_eff, knot_lo, span, slope, v0, flat, one, slots, places):
    plugged = feed[:, 0:1]
    supply_a = feed[:, 1:2]
    dt = elapsed.clamp(min=1e-4, max=0.1)
    moved = (seat[:, 0:3] - last) * flat
    speed = (((moved * moved) @ one + 1e-18).sqrt() / dt).clamp(max=6.0)
    # a body set down elsewhere has not run there
    speed = speed * ((5.9 - speed) * 1e9).clamp(min=0.0, max=1.0)
    wants = {STAND_W!r} + {WALK_W!r} * speed + {RUN_W!r} * speed * speed
    passed = (soc - knot_lo).clamp(min=0.0)
    passed = passed - (passed - span).clamp(min=0.0)
    rest_v = v0 + (slope * passed).sum(dim=1, keepdim=True)
    drain = wants / (rest_v * {float(SERIES)!r})
    feeds = (supply_a / drain).clamp(min=0.0, max=1.0)
    current = drain - supply_a
    ratio = (current / (capacity_ah / 20.0)).clamp(min=1.0)
    out = (current * 1000000.0).clamp(min=0.0, max=1.0)
    drawn = out * current * ((peukert - 1.0) * ratio.log()).exp() + (1.0 - out) * charge_eff * current
    soc_next = (soc - drawn * dt / (3600.0 * capacity_ah)).clamp(min=0.0, max=1.0)
    volts = (rest_v - current * r_ohm) * {float(SERIES)!r}
    power = feeds + (1.0 - feeds) * ((soc_next - {EMPTY!r}) / {WEAK - EMPTY!r}).clamp(min=0.0, max=1.0)
    # what the body's legs are told: what they have to walk with, how taut the cord is and which way, and which way the body faces
    reins = (power * slots[0:1, :] + feed[:, 2:3] * slots[1:2, :] + feed[:, 3:4] * slots[2:3, :] + feed[:, 4:5] * slots[3:4, :]
             + seat[:, 3:4] * slots[4:5, :] + seat[:, 5:6] * slots[5:6, :])
    # a pack nearly full takes less
    asks = (plugged * places[0:1, :] + drain * places[1:2, :] + ((1.0 - soc) * 20.0).clamp(min=0.0, max=1.0) * places[2:3, :]
            + volts * places[3:4, :] + soc_next * 100.0 * places[4:5, :])
    return soc_next, seat[:, 0:3], reins, asks
"""

CHARGER_SOURCE = f"""
def avatar_charger_row(leg_volts, charge_a, asks):
    # it holds the body up first and fills the pack with the rest; without a plug in it there is nothing to feed and nothing to read
    live = asks[:, 0:1] * ((leg_volts - 60.0) / 40.0).clamp(min=0.0, max=1.0)
    supply_a = live * (asks[:, 1:2] + charge_a.clamp(min=0.0, max=30.0) * asks[:, 2:3])
    mains_a = supply_a * asks[:, 3:4] / ({CHARGER!r} * leg_volts.clamp(min=60.0))
    return supply_a, mains_a, asks[:, 0:1] * asks[:, 4:5]
"""


def constants():
    return {**battery_cells.row_constants(CELL), "flat": [[1.0, 0.0, 1.0]], "one": np.ones((3, 1)), "slots": np.eye(6), "places": np.eye(5)}


ONE, V3, SEGMENTS = (1, 1), (1, 3), (1, battery_cells.KNOTS - 1)
LAWS = {"avatar_battery": (SOURCE, {"soc": ONE, "last": V3, "seat": (1, 6), "feed": (1, 5), "elapsed": ONE,
                                    **{n: ONE for n in ("capacity_ah", "r_ohm", "peukert", "charge_eff")}, **{n: SEGMENTS for n in ("knot_lo", "span", "slope")},
                                    "v0": ONE, "flat": V3, "one": (3, 1), "slots": (6, 6), "places": (5, 5)},
                           {"soc_next": ONE, "last_next": V3, "reins": (1, 6), "asks": (1, 5)}),
        "avatar_charger": (CHARGER_SOURCE, {"leg_volts": ONE, "charge_a": ONE, "asks": (1, 5)}, {"supply_a": ONE, "mains_a": ONE, "charge_pct": ONE})}
