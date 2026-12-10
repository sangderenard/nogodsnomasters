"""The lab scope's drive board: the triggered timebase and the two plate
deflection amplifiers, with the X-Y switch that hands the X amplifier to CH2.

Writes the plate deflector's drive (`x_deflection_voltage`,
`y_deflection_voltage`) and the timebase's `blank` to the emitter's grid.
Moved from crt_scope_law (2026-12-09); see crt_law_kit.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

LAW = LawSystem()
let = LAW.let


# ---- timebase (triggered sweep): mode 0 armed, 1 sweeping, 2 flyback
mode, phase = s("mode"), s("phase")
# trigger: this sample at/after the level on the chosen slope, the previous one before it,
# on the source the INT/EXT switch picks: CH1 or the EXT TRIG jack
ext = s("trigger_source") > 0
trig = sp.Piecewise((s("ext_trigger"), ext), (s("signal"), True))
trig_previous = sp.Piecewise((s("ext_trigger_previous"), ext), (s("signal_previous"), True))
armed_hit = sp.Piecewise((sp.Piecewise((1, s("trigger_slope")*(trig_previous - s("trigger_level")) < 0),
                                       (0, True)),
                          s("trigger_slope")*(trig - s("trigger_level")) >= 0), (0, True))
sw = let("sweep_phase", phase + s("dt")/s("sweep_time"))
fb = let("flyback_phase", phase + s("dt")/s("flyback_time"))
let("mode_next", sp.Piecewise((armed_hit, sp.Eq(mode, 0)),
                              (sp.Piecewise((2, sw >= 1), (1, True)), sp.Eq(mode, 1)),
                              (sp.Piecewise((0, fb >= 1), (2, True)), True)))
let("phase_next", sp.Piecewise((0, sp.Eq(mode, 0)),
                               (sp.Piecewise((0, sw >= 1), (sw, True)), sp.Eq(mode, 1)),
                               (sp.Piecewise((0, fb >= 1), (fb, True)), True)))
sweep = let("sweep_drive", sp.Piecewise((-s("sweep_amplitude"), sp.Eq(mode, 0)),
                                        (s("sweep_amplitude")*(2*phase - 1), sp.Eq(mode, 1)),
                                        (s("sweep_amplitude")*(1 - 2*phase), True)))
# X-Y (the front-panel switch): CH2 drives the X plates in place of the
# sweep, and the timebase no longer blanks the beam
xy = s("xy_mode") > 0
blank = let("blank", sp.Piecewise((0, xy), (0, sp.Eq(mode, 1)), (1, True)))


# ---- deflection amplifiers: y'' + 2 sigma y' + (sigma^2+omega^2)(y - g u) = 0, or slewing at S
def amplifier(axis, drive):
    y, v, g = s(f"{axis}_plate"), s(f"{axis}_plate_rate"), s(f"{axis}_gain")
    sig, om, t, S = s("decay_rate"), s("ringing_frequency"), s("dt"), s("slew_limit")
    e0 = y - g*drive
    lin = let(f"{axis}_linear", g*drive + sp.exp(-sig*t)*(e0*sp.cos(om*t) + (v + sig*e0)/om*sp.sin(om*t)))
    lin_rate = sp.exp(-sig*t)*(v*sp.cos(om*t) - (sig*v + (sig**2 + om**2)*e0)/om*sp.sin(om*t))
    step = lin - y
    slewing = sp.Abs(step) > S*t
    direction = sp.Piecewise((1, step >= 0), (-1, True))
    let(f"{axis}_plate_next", sp.Piecewise((y + direction*S*t, slewing), (lin, True)))
    let(f"{axis}_plate_rate_next", sp.Piecewise((direction*S, slewing), (lin_rate, True)))
    return y + s(f"{axis}_position_voltage")


vy = let("y_deflection_voltage", amplifier("y", s("signal")))
x_drive = sp.Piecewise((s("x_signal"), xy), (sweep, True))
vx = let("x_deflection_voltage", amplifier("x", x_drive))
# the rear X OUT and Y OUT: each axis's drive at the preamplifier, before the
# deflection amplifier, `preamp_gain` volts per volt (a line level to patch on)
let("x_preamp_out", s("preamp_gain")*x_drive)
let("y_preamp_out", s("preamp_gain")*s("signal"))

STAGES = (
    ("crt_timebase", ["mode_next", "phase_next", "sweep_drive", "blank"]),
    ("crt_amplifiers", ["x_plate_next", "x_plate_rate_next", "y_plate_next", "y_plate_rate_next",
                        "x_deflection_voltage", "y_deflection_voltage",
                        "x_preamp_out", "y_preamp_out"]),
)


def stage_laws():
    return LAW.stage_laws(STAGES)


#: columns the caller fills with another column's value at the previous
#: sample (the trigger comparator's edge: this sample against the last)
PREVIOUS = {"signal_previous": "signal", "ext_trigger_previous": "ext_trigger"}
