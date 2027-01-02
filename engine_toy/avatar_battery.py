"""The battery the second body carries, and what the body draws from it.

The battery is the expansion pack of the level's own UPS (`battery_pack`, pack-51-lfp): sixteen lithium iron phosphate cells in
series, three wide, by the same cell law every battery here uses. It feeds the body while it is on the body's back and its breaker
is in. While the cord is in the back of the head the charger at the rack carries the body and fills the pack with what is left; the
charger is on the room's own mains, so a room without power charges nothing. The two talk through the cord: `asks` go down it
(whether it is in, the amps the body draws, how much of a full charge the pack takes now, its volts, its charge) and `supply_a`
comes up. With the cord out the pack carries it alone. An empty one, one switched off and none at all leave the body standing.

What the body draws is what a robot of a person's size is said to draw. Tesla gave Optimus's 2022 prototype as a 52 V, 2.3 kWh
pack, about 100 W sitting and about 500 W at a brisk walk. `STAND_W` is the first of those; the other two make a brisk walk (1.4 m/s)
the second. How the part between divides over the speed is this file's own choice: no maker has published a curve.

The same board gives the legs the cord's pull, for it has the cord's word on how taut it is. A body that runs to the end of its cord is
jerked back by it, the harder the faster it came (`JERK`), and the cord has to go slack before it can do that again.

    avatar_battery     a turn of the board that watches the pack
    avatar_charger     a turn of the charger in the rack
"""
import numpy as np

import battery_cells
import battery_pack

MODEL = "pack-51-lfp"
CELL_NAME, SERIES, PARALLEL = battery_pack.PACKS[MODEL]["battery"]
BREAKER_A = battery_pack.PACKS[MODEL]["breaker"]
CELL = battery_cells.CELLS[CELL_NAME]
START = 0.15                       # how full the pack is when the level starts
STAND_W, WALK_W, RUN_W = 100.0, 250.0, 26.0       # standing; for each m/s; for each (m/s)^2
CHARGER = 0.92                     # its efficiency, mains to pack
CHARGE_A, CHARGE_MOST = 5.0, 18.0  # what the charger's knob is set to, 0.3 of its capacity in an hour as the UPS charges it, and all of it
JERK, JERK_MOST, JERK_S = 1.1, 2.2, 0.30        # of its step back for each m/s it came with, at most, and the seconds it dies away in
CAUGHT, LET_GO = 0.35, 0.05        # how taut the cord is when it catches the body, and when it has let it go
EMPTY, WEAK = 0.01, 0.06           # of its charge: where the body stops, and where its steps begin to shorten

SOURCE = f"""
def avatar_battery_row(soc, last, closed, caught, jerk, seat, feed, carried, breaker_press, elapsed, capacity_ah, r_ohm, peukert, charge_eff, knot_lo, span, slope, v0, flat, one, slots, places):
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
    # the pack is in the circuit while it is on the back and its breaker is in; each string carries its share
    joined = carried * closed
    pack_a = joined * (drain - supply_a)
    current = pack_a / {float(PARALLEL)!r}
    ratio = (current / (capacity_ah / 20.0)).clamp(min=1.0)
    out = (current * 1000000.0).clamp(min=0.0, max=1.0)
    drawn = out * current * ((peukert - 1.0) * ratio.log()).exp() + (1.0 - out) * charge_eff * current
    soc_next = (soc - drawn * dt / (3600.0 * capacity_ah)).clamp(min=0.0, max=1.0)
    volts = (rest_v - current * r_ohm) * {float(SERIES)!r}
    power = feeds + (1.0 - feeds) * joined * ((soc_next - {EMPTY!r}) / {WEAK - EMPTY!r}).clamp(min=0.0, max=1.0)
    # the cord catches whoever runs to its end
    taut = feed[:, 2:3]
    away = ((moved[:, 0:1] * feed[:, 3:4] + moved[:, 2:3] * feed[:, 4:5]) / dt).clamp(min=0.0, max=6.0) * ((5.9 - speed) * 1e9).clamp(min=0.0, max=1.0)
    end = ((taut - {CAUGHT!r}) * 1e9).clamp(min=0.0, max=1.0)
    caught_next = end + (1.0 - end) * caught * ((taut - {LET_GO!r}) * 1e9).clamp(min=0.0, max=1.0)
    now = end * (1.0 - caught)
    jerk_next = now * (away * {JERK!r}).clamp(max={JERK_MOST!r}) + (1.0 - now) * jerk * (1.0 - dt / {JERK_S!r}) * plugged
    # what the body's legs are told: what they have to walk with, how taut the cord is and which way, and which way the body faces
    reins = (power * slots[0:1, :] + (taut + jerk_next) * slots[1:2, :] + feed[:, 3:4] * slots[2:3, :] + feed[:, 4:5] * slots[3:4, :]
             + seat[:, 3:4] * slots[4:5, :] + seat[:, 5:6] * slots[5:6, :])
    # a pack nearly full takes less
    asks = (plugged * places[0:1, :] + drain * places[1:2, :] + joined * ((1.0 - soc) * 20.0).clamp(min=0.0, max=1.0) * places[2:3, :]
            + volts * places[3:4, :] + carried * soc_next * 100.0 * places[4:5, :])
    # its breaker: a press turns it over, and more than it is rated for throws it out
    pressed = (breaker_press * 1000000000.0).clamp(min=0.0, max=1.0)
    over = ((pack_a.abs() - {float(BREAKER_A)!r}) * 1000000000.0).clamp(min=0.0, max=1.0)
    closed_next = (closed * (1.0 - pressed) + (1.0 - closed) * pressed) * (1.0 - over)
    return soc_next, seat[:, 0:3], closed_next, caught_next, jerk_next, reins, asks
"""

CHARGER_SOURCE = f"""
def avatar_charger_row(leg_volts, charge_a, asks):
    # it holds the body up first and fills the pack with the rest; without a plug in it there is nothing to feed and nothing to read
    live = asks[:, 0:1] * ((leg_volts - 60.0) / 40.0).clamp(min=0.0, max=1.0)
    supply_a = live * (asks[:, 1:2] + charge_a.clamp(min=0.0, max={CHARGE_MOST!r}) * asks[:, 2:3])
    mains_a = supply_a * asks[:, 3:4] / ({CHARGER!r} * leg_volts.clamp(min=60.0))
    return supply_a, mains_a, asks[:, 0:1] * asks[:, 4:5]
"""


def constants():
    return {**battery_cells.row_constants(CELL), "flat": [[1.0, 0.0, 1.0]], "one": np.ones((3, 1)), "slots": np.eye(6), "places": np.eye(5)}


ONE, V3, SEGMENTS = (1, 1), (1, 3), (1, battery_cells.KNOTS - 1)
LAWS = {"avatar_battery": (SOURCE, {"soc": ONE, "last": V3, "closed": ONE, "caught": ONE, "jerk": ONE, "seat": (1, 6), "feed": (1, 5), "carried": ONE, "breaker_press": ONE, "elapsed": ONE,
                                    **{n: ONE for n in ("capacity_ah", "r_ohm", "peukert", "charge_eff")}, **{n: SEGMENTS for n in ("knot_lo", "span", "slope")},
                                    "v0": ONE, "flat": V3, "one": (3, 1), "slots": (6, 6), "places": (5, 5)},
                           {"soc_next": ONE, "last_next": V3, "closed_next": ONE, "caught_next": ONE, "jerk_next": ONE, "reins": (1, 6), "asks": (1, 5)}),
        "avatar_charger": (CHARGER_SOURCE, {"leg_volts": ONE, "charge_a": ONE, "asks": (1, 5)}, {"supply_a": ONE, "mains_a": ONE, "charge_pct": ONE})}
