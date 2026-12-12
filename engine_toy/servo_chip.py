"""The servo chip: a control's setting as state, driven by its automation port.

A servo'd control's setting is the state of the chip it sits on: each step
it holds, unless a lane on the machine's automation port addresses the
control's channel; then it moves toward that lane's value at the servo's
rate (a motorised pot or fader's travel a second), and the chip that reads
the setting reads where the control has got to. The automation port's lanes
are in-row ports of the chip: `lane_<l>_value` (0..1 of the travel) and
`lane_<l>_channel` (the channel it drives, 0 none), sample columns the
automation cable lands on; `chan_<setting>` is the control's channel, a
parameter the machine's automation fit writes.

    servo(law, setting, lo, hi)   adds <setting>_next: <setting> becomes state
"""
import sympy as sp

from crt_law_kit import s

#: lanes on an automation port (automator_law.LANES)
LANES = 8
#: a motorised control's speed: travels a second
SERVO_RATE = 1.5
#: a control's override line (cv_override): 0 .. CV_SPAN volts over its travel, below CV_SENSE_V unplugged
CV_SPAN, CV_SENSE_V, CV_UNPLUGGED = 10.0, -1.0, -12.0


def lane_ports():
    """The automation port's in-row ports: [(name, flow)]."""
    return [(f"lane_{l}_{x}", "in") for l in range(1, LANES + 1) for x in ("value", "channel")]


def servo(law, setting, lo, hi):
    """`setting` (lo .. hi over its control's travel) as state: each step it
    follows the lanes addressed to its channel, at `servo_rate` travels a
    second; held when none is. Returns its `_next` column's name."""
    chan = s(f"chan_{setting}")
    # channels are whole numbers: a lane addresses this control when its channel
    # equals the control's (1 - |difference|, floored at 0, is 1 then and 0 else)
    hits = [sp.Max(0, 1 - sp.Abs(s(f"lane_{l}_channel") - chan)) for l in range(1, LANES + 1)]
    count = sp.Add(*hits)
    travel = sp.Add(*[h * s(f"lane_{l}_value") for l, h in zip(range(1, LANES + 1), hits)]) / sp.Max(count, 1)
    target = lo + (hi - lo) * travel
    step = (hi - lo) * s("servo_rate") * s("dt")
    here = s(setting)
    driven = sp.Min(count, 1) * sp.Min(chan, 1)       # 1 when a lane addresses an assigned channel
    followed = here + driven * sp.Min(sp.Max(target - here, -step), step)
    # a CV on the control's override line (cv_override: 0 .. 10 V over the travel, below -1 V nothing
    # plugged) is the setting at once: the card switches the chip to the line, and the knob's servo
    # turns it to follow, where automation only ever moves it at the servo's rate
    cv = s(f"cv_{setting}")
    by_cv = lo + (hi - lo) * sp.Min(sp.Max(cv / CV_SPAN, 0), 1)
    name = f"{setting}_next"
    law.let(name, sp.Piecewise((by_cv, cv >= CV_SENSE_V), (followed, True)))
    return name


def params(settings):
    """The chip's own defaults: no channel assigned (0), lanes idle."""
    return {"servo_rate": SERVO_RATE,
            **{f"chan_{x}": 0.0 for x in settings},
            **{f"cv_{x}": CV_UNPLUGGED for x in settings},
            **{f"lane_{l}_{x}": 0.0 for l in range(1, LANES + 1) for x in ("value", "channel")}}
