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

#: one panel by itself, from what its three supplies give and what its drive fibre asks
PANEL_SOURCE = f"""
def display_panel_row(screen_supply, lamp_supply, glass_supply, screen_drive, lamp_drive, glass_drive, haze, lamps, elapsed, wide, high, gain):
    dt = elapsed.clamp(min=0.0, max=0.1)
    held = glass_supply * glass_drive
    fed = lamp_supply * lamp_drive
{CORE}
    return haze_now, lamps_now, middle, edge, dull, screen_drive * screen_supply
"""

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

LAWS = {
    "display_panel": (PANEL_SOURCE, {
        "screen_supply": ONE, "lamp_supply": ONE, "glass_supply": ONE, "screen_drive": (1, 2), "lamp_drive": ONE, "glass_drive": ONE,
        "haze": ONE, "lamps": ONE, "elapsed": ONE, "wide": ONE, "high": ONE, "gain": ONE},
        {"haze_next": ONE, "lamps_next": ONE, "middle": ONE, "edge": ONE, "dull": ONE, "shown": (1, 2)}),
    "display_supply": (SUPPLY_SOURCE, {"mains": ONE, "supply": ONE, "elapsed": ONE}, {"supply_next": ONE}),
}


def gain(width, height):
    """What makes a core of this size, driven half way, glow at 1 in its middle."""
    takes = CLEAR + (MILKY - CLEAR) * (1.0 - HALF) ** 2
    return 1.0 / (takes * 2.0 * (np.exp(-takes * width / 2) + np.exp(-takes * height / 2)))


def constants(width, height):
    return {"wide": width, "high": height, "gain": gain(width, height)}
