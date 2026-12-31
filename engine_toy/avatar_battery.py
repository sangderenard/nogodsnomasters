"""The battery pack the second body carries, and what the body draws from it.

The pack is fourteen of the workshop's lithium iron phosphate cells in series (`battery_cells`, the same cell law every battery
here uses). The body draws a little to stand, more with every metre a second it walks and with the square of a run. While the
cord is in the back of its head the charger at the rack carries the body and fills the pack with what is left; the charger is on
the room's own mains, so a room without power charges nothing. With the cord out the pack carries it alone, and an empty one
leaves the body standing.

    avatar_battery     a turn of the pack's own management chip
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
def avatar_battery_row(soc, last, seat, plugged, mains_v, charge_a, elapsed, capacity_ah, r_ohm, peukert, charge_eff, knot_lo, span, slope, v0, flat, one):
    dt = elapsed.clamp(min=1e-4, max=0.1)
    moved = (seat[:, 0:3] - last) * flat
    speed = (((moved * moved) @ one + 1e-18).sqrt() / dt).clamp(max=6.0)
    # a body set down elsewhere has not run there
    speed = speed * ((5.9 - speed) * 1e9).clamp(min=0.0, max=1.0)
    asks = {STAND_W!r} + {WALK_W!r} * speed + {RUN_W!r} * speed * speed
    passed = (soc - knot_lo).clamp(min=0.0)
    passed = passed - (passed - span).clamp(min=0.0)
    rest_v = v0 + (slope * passed).sum(dim=1, keepdim=True)
    drain = asks / (rest_v * {float(SERIES)!r})
    # the charger holds the body up first, and tapers as the pack fills
    feeds = plugged * ((mains_v - 60.0) / 40.0).clamp(min=0.0, max=1.0)
    fill = charge_a.clamp(min=0.0, max=30.0) * ((1.0 - soc) * 20.0).clamp(min=0.0, max=1.0)
    current = drain * (1.0 - feeds) - fill * feeds
    ratio = (current / (capacity_ah / 20.0)).clamp(min=1.0)
    out = (current * 1000000.0).clamp(min=0.0, max=1.0)
    drawn = out * current * ((peukert - 1.0) * ratio.log()).exp() + (1.0 - out) * charge_eff * current
    soc_next = (soc - drawn * dt / (3600.0 * capacity_ah)).clamp(min=0.0, max=1.0)
    volts = (rest_v - current * r_ohm) * {float(SERIES)!r}
    mains_a = feeds * (drain + fill) * volts / ({CHARGER!r} * mains_v.clamp(min=60.0))
    power = feeds + (1.0 - feeds) * ((soc_next - {EMPTY!r}) / {WEAK - EMPTY!r}).clamp(min=0.0, max=1.0)
    return soc_next, seat[:, 0:3], power, mains_a, volts, soc_next * 100.0, asks
"""


def constants():
    return {**battery_cells.row_constants(CELL), "flat": [[1.0, 0.0, 1.0]], "one": np.ones((3, 1))}


ONE, V3, SEGMENTS = (1, 1), (1, 3), (1, battery_cells.KNOTS - 1)
LAWS = {"avatar_battery": (SOURCE, {"soc": ONE, "last": V3, "seat": (1, 6), "plugged": ONE, "mains_v": ONE, "charge_a": ONE, "elapsed": ONE,
                                    **{n: ONE for n in ("capacity_ah", "r_ohm", "peukert", "charge_eff")}, **{n: SEGMENTS for n in ("knot_lo", "span", "slope")},
                                    "v0": ONE, "flat": V3, "one": (3, 1)},
                           {"soc_next": ONE, "last_next": V3, "power": ONE, "mains_a": ONE, "pack_volts": ONE, "charge_pct": ONE, "asks_w": ONE})}
