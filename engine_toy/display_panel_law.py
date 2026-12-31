"""What the two-sided display panel's core does with its lamps and its glass: the law every panel of any size is driven by.

The film in the core is milky of itself and clears while its supply holds it: 60 ms to clear, 200 ms to cloud over. The lamps
shine in at the four edges. A metre of core scatters `takes` of that light: a clear core stays dark, a milky one glows, most
of all at its edges, and held half way it glows evenly. The screens over it only let that glow through, so a panel whose core
has died shows no picture: it is a sheet of milky glass, and `dull` is what that sends back of the room's own light.
"""

from __future__ import annotations

import numpy as np

CLEAR, MILKY = 0.02, 1.10          # 1/m: what a metre of core scatters, held clear and let go milky
DULL = 0.70                        # the milky film's reflectance
CARRIES, COMES = 0.40, 0.15        # s: a supply's capacitors carry it so long, and it comes up in so long
HALF = 0.5                         # the drive that lights a core evenly
ONE = (1, 1)

#: from `held` (the film's supply times its drive) and `fed` (the lamps' supply times theirs), a panel a row
CORE = f"""
    aim = 1.0 - held
    cloud = ((aim - haze) * 1e9).clamp(min=0.0, max=1.0)
    haze_now = haze + (aim - haze) * (dt / 0.06 * (1.0 - cloud) + dt / 0.20 * cloud).clamp(max=1.0)
    lamps_now = lamps + (fed - lamps) * (dt / 0.03).clamp(max=1.0)
    takes = {CLEAR!r} + {MILKY - CLEAR!r} * haze_now * haze_now
    bright = lamps_now * takes * gain
    wide_middle = 2.0 * (takes * wide * -0.5).exp()
    high_middle = 2.0 * (takes * high * -0.5).exp()
    wide_edge = 1.0 + (takes * wide * -1.0).exp()
    high_edge = 1.0 + (takes * high * -1.0).exp()
    middle = bright * (wide_middle + high_middle)
    edge = bright * (wide_edge + high_edge + wide_middle + high_middle) * 0.5
    dull = haze_now * {DULL!r}
"""

#: a panel a row, from what its three supplies give and what its `drive` fibre asks: its front, its back, its lamps and its
#: glass. `glow` is what it reports: its core in the middle and at the rim, its glass's own white, its front and its back.
PANEL_SOURCE = f"""
def display_panel_row(screen_supply, lamp_supply, glass_supply, drive, haze, lamps, elapsed, wide, high, gain, report):
    dt = elapsed.clamp(min=0.0, max=0.1)
    held = glass_supply * drive[:, 3:4]
    fed = lamp_supply * drive[:, 2:3]
{CORE}
    shown = drive[:, 0:2] * screen_supply
    glow = middle * report[0:1, :] + edge * report[1:2, :] + dull * report[2:3, :] + shown @ report[3:5, :]
    return haze_now, lamps_now, glow
"""

#: What a panel's three ways in do with their branch's volts, a panel a row: which rockers are in, what each supply has of
#: mains, and what the panel draws. The two switching supplies hold their output down to 85 V and are out at 60; the wound
#: one gives the glass whatever share of 120 V there is. A supply whose capacitors are empty draws for them as well.
FULL, OUT = 85.0, 60.0
FEED_SOURCE = f"""
def display_feed_row(branch_v, rockers, drive, screen_supply, lamp_supply, glass_supply, rated, uses, idle, wound, ways):
    volts = branch_v * rockers
    held = ((volts - {OUT!r}) / {FULL - OUT!r}).clamp(min=0.0, max=1.0)
    mains = held * (1.0 - wound) + (volts / 120.0).clamp(min=0.0, max=1.0) * wound
    has = screen_supply * ways[0:1, :] + lamp_supply * ways[1:2, :] + glass_supply * ways[2:3, :]
    watts = rated * mains * (idle + drive @ uses + (mains - has).clamp(min=0.0, max=1.0))
    amps = watts / volts.clamp(min={OUT!r})
    load = amps[:, 0:1] + amps[:, 1:2] + amps[:, 2:3]
    return mains[:, 0:1], mains[:, 1:2], mains[:, 2:3], load
"""
#: how much of its rating each supply gives for the front, the back, the lamps and the glass; and with none of them asked
USES = np.array([[0.35, 0.0, 0.0], [0.35, 0.0, 0.0], [0.0, 0.98, 0.0], [0.0, 0.0, 0.95]])
IDLE = np.array([[0.30, 0.02, 0.05]])

SUPPLY = f"""
    rising = ((mains - supply) * 1e9).clamp(min=0.0, max=1.0)
    supply_now = supply + (mains - supply) * (dt * (rising / {COMES!r} + (1.0 - rising) / {CARRIES!r})).clamp(max=1.0)
"""
SUPPLY_SOURCE = f"""
def display_supply_row(mains, supply, elapsed):
    dt = elapsed.clamp(min=0.0, max=0.1)
{SUPPLY}
    return supply_now
"""


def batch(n):
    """The laws of `n` panels at once: the chips' own programs, a panel a row."""
    one = (n, 1)
    return {
        "display_feed": (FEED_SOURCE, {
            "branch_v": one, "rockers": (n, 3), "drive": (n, 4), "screen_supply": one, "lamp_supply": one, "glass_supply": one,
            "rated": (n, 3), "uses": (4, 3), "idle": (1, 3), "wound": (1, 3), "ways": (3, 3)},
            {"screen_mains": one, "lamp_mains": one, "glass_mains": one, "load_a": one}),
        "display_supply": (SUPPLY_SOURCE, {"mains": one, "supply": one, "elapsed": ONE}, {"supply_next": one}),
        "display_panel": (PANEL_SOURCE, {
            "screen_supply": one, "lamp_supply": one, "glass_supply": one, "drive": (n, 4), "haze": one, "lamps": one, "elapsed": ONE,
            "wide": one, "high": one, "gain": one, "report": (5, 5)},
            {"haze_next": one, "lamps_next": one, "glow": (n, 5)}),
    }


LAWS = batch(1)


def gain(width, height):
    """What makes a core of this size, driven half way, glow at 1 in its middle."""
    takes = CLEAR + (MILKY - CLEAR) * (1.0 - HALF) ** 2
    return 1.0 / (takes * 2.0 * (np.exp(-takes * width / 2) + np.exp(-takes * height / 2)))


def constants(width, height):
    return {"wide": width, "high": height, "gain": gain(width, height), "report": np.eye(5)}


def feed_constants(rated):
    """`rated`: a row a panel, the watts its screens, lamps and glass take from the line at full work."""
    return {"rated": rated, "uses": USES, "idle": IDLE, "wound": np.array([[0.0, 0.0, 1.0]]), "ways": np.eye(3)}
