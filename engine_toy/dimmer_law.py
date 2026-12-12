"""A phase-control (forward-phase triac) dimmer channel feeding tungsten.

Each half cycle the triac waits a firing angle `alpha` after the zero
crossing, then conducts to the next crossing. A resistive lamp sees the
chopped sine; what heats its filament is that waveform's RMS:

    V_rms / V_line = sqrt(1 - alpha/pi + sin(2 alpha) / (2 pi))

The law steps at a few milliseconds, longer than a half cycle, so it
carries the half cycle's RMS, not the chopped waveform: a filament's
thermal time (a tenth of a second and more) averages the cycles away. The
waveform itself, for whoever studies the triac, is a separate transient
law at a microsecond step.

The channel's level (its fader, or DMX) goes through the dimmer curve to a
target RMS fraction; the firing angle is solved from the formula above by
a few Newton steps from a good start (it is monotone in alpha), so the
curve is exactly what the lamp gets.

    mode       0 off, 1 dim, 2 switch (non-dim: full on above half level)
    breaker    a thermal breaker per channel: its heat integrates
               (I^2 - I_rated^2) and trips past I_rated^2 * BREAKER_S,
               latched until `breaker_reset` (the button pushed back in)
"""
import math

import sympy as sp

from crt_law_kit import s

LINE_V, LINE_HZ = 120.0, 60.0
CHANNELS = 4
BREAKER_A = 10.0
#: at twice rated current the breaker opens after BREAKER_S / 3 seconds
BREAKER_S = 30.0
#: the dimmer curve, by what follows the fader: the RMS voltage (0), the
#: lamp's power (1, the usual default: the fader's travel spreads evenly over
#: what the eye sees of a tungsten lamp) or, non-dim, on above half level (2)
CURVES = ("voltage", "power", "switch")


def _ch(k, name):
    return f"ch_{k}_{name}"


def params(channels=CHANNELS):
    out = dict(line_v=LINE_V, breaker_rated_a=BREAKER_A, breaker_s=BREAKER_S, dt=0.004)
    for k in range(1, channels + 1):
        out.update({_ch(k, "level"): 0.0, _ch(k, "mode"): 1.0, _ch(k, "curve"): 1.0,
                    _ch(k, "load_ohm"): 1e6, _ch(k, "breaker_heat"): 0.0,
                    _ch(k, "tripped"): 0.0, _ch(k, "breaker_reset"): 0.0})
    return out


PARAMS = params()


def rms_fraction(alpha):
    """The RMS of a sine cut at `alpha` each half cycle, over the line's."""
    return sp.sqrt(sp.Max(0, 1 - alpha / sp.pi + sp.sin(2 * alpha) / (2 * sp.pi)))


def target(level, curve):
    """The dimmer curve: the fader's 0..1 to the RMS fraction asked for."""
    lv = sp.Min(1, sp.Max(0, level))
    return sp.Piecewise((lv, sp.Lt(curve, 0.5)),
                        (sp.sqrt(lv), sp.Lt(curve, 1.5)),       # power ~ V^2 ~ level
                        (sp.Piecewise((1, lv > 0.5), (0, True)), True))


def firing_angle(goal, newton=4):
    """The angle whose cut sine has RMS fraction `goal` (0..1)."""
    g = sp.Min(sp.Rational(9999, 10000), sp.Max(sp.Rational(1, 10000), goal))
    # the squared fraction is cubic at both ends: 1 - (2/3pi) a^3 near 0,
    # (2/3pi)(pi - a)^3 near pi; start from whichever end the goal is nearer
    a = sp.Piecewise((sp.pi - sp.cbrt(sp.Rational(3, 2) * sp.pi * g**2), g**2 < sp.Rational(1, 2)),
                     (sp.cbrt(sp.Rational(3, 2) * sp.pi * (1 - g**2)), True))
    for _ in range(newton):
        f = 1 - a / sp.pi + sp.sin(2 * a) / (2 * sp.pi) - g**2
        df = (-1 + sp.cos(2 * a)) / sp.pi          # d/d alpha of the squared fraction
        a = sp.Min(sp.pi, sp.Max(0, a - f / sp.Min(-1e-6, df)))
    return a


def stage_laws(channels=CHANNELS):
    out = []
    for k in range(1, channels + 1):
        level, mode = s(_ch(k, "level")), s(_ch(k, "mode"))
        live = sp.Piecewise((0, sp.Lt(mode, 0.5)), (0, s(_ch(k, "tripped")) > 0.5), (1, True))
        curve = sp.Piecewise((2, mode > 1.5), (s(_ch(k, "curve")), True))
        goal = target(level, curve)
        alpha = firing_angle(goal)
        v = live * s("line_v") * rms_fraction(alpha)
        amps = v / s(_ch(k, "load_ohm"))
        rated = s("breaker_rated_a")
        heat = sp.Max(0, s(_ch(k, "breaker_heat")) + s("dt") * (amps**2 - rated**2))
        trip_at = rated**2 * s("breaker_s")
        out += [sp.Eq(s(_ch(k, "firing_angle")), alpha, evaluate=False),
                sp.Eq(s(_ch(k, "output_v")), v, evaluate=False),
                sp.Eq(s(_ch(k, "output_a")), amps, evaluate=False),
                sp.Eq(s(_ch(k, "breaker_heat_next")),
                      sp.Piecewise((0, s(_ch(k, "breaker_reset")) > 0.5), (heat, True)), evaluate=False),
                sp.Eq(s(_ch(k, "tripped_next")),
                      sp.Piecewise((0, s(_ch(k, "breaker_reset")) > 0.5), (1, heat > trip_at),
                                   (s(_ch(k, "tripped")), True)), evaluate=False)]
    return {"pack": out}


def reference_rms(alpha):
    """Plain-float twin of rms_fraction, for tests and plots."""
    return math.sqrt(max(0.0, 1 - alpha / math.pi + math.sin(2 * alpha) / (2 * math.pi)))
