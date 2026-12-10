"""The stereo power amplifier's law: a level control on each channel and a
VU meter on each, its needle a moving-coil movement on its rectified drive.

  drive_<c>     `level_<c>` times the input: the amplifier's output on
                channel c (what the page plays out of the computer's speaker
                on that side);
  needle_<c>    the needle's deflection, a share of full scale. The coil
                carries the rectified drive; the needle answers it as a
                damped second-order movement (`vu_omega`, `vu_damping`), so
                it reads the drive's average, as a VU meter does. 0 VU, a
                sine of `vu_reference` volts RMS, stands at VU_ZERO of full
                scale (the scale runs to +3 VU); the needle rests on its
                stops at 0 and VU_PIN.

The movement's constants meet the VU meter's ballistics (IEC 60268-17): a
0 VU sine applied brings the needle to 99 % of its reading in 0.3 s, with
1.4 % overshoot (vu_omega 13.2 rad/s, damping 0.8: checked by stepping this
law with a 1 kHz sine, 2026-12-10).
"""
import sympy as sp

from crt_law_kit import LawSystem, s

#: 0 VU on a scale whose full deflection is +3 VU
VU_ZERO = sp.Integer(10)**sp.Rational(-3, 20)
#: a sine's mean rectified value over its RMS
SINE_MEAN = 2*sp.sqrt(2)/sp.pi
#: the needle's stop past full scale
VU_PIN = sp.Rational(21, 20)

LAW = LawSystem()
outs = []
for c in ("left", "right"):
    drive = LAW.let(f"drive_{c}", s(f"level_{c}")*s(f"{c}_input"))
    coil = sp.Abs(drive)*VU_ZERO/(SINE_MEAN*s("vu_reference"))
    w, z = s("vu_omega"), s("vu_damping")
    velocity = LAW.let(f"needle_{c}_velocity_next",
                       s(f"needle_{c}_velocity") + s("dt")*(w**2*(coil - s(f"needle_{c}"))
                                                         - 2*z*w*s(f"needle_{c}_velocity")))
    LAW.let(f"needle_{c}_next",
            sp.Min(VU_PIN, sp.Max(0, s(f"needle_{c}") + s("dt")*velocity)))
    outs += [f"drive_{c}", f"needle_{c}_velocity_next", f"needle_{c}_next"]

STAGES = (("amplifier", outs),)

PARAMS = dict(left_input=0.0, right_input=0.0, level_left=1.0, level_right=1.0,
              vu_reference=0.5, vu_omega=13.2, vu_damping=0.8,
              needle_left=0.0, needle_left_velocity=0.0,
              needle_right=0.0, needle_right_velocity=0.0)


def stage_laws():
    return LAW.stage_laws(STAGES)
