"""The A/V receiver's law: two audio sources and two video sources, a selector
for each, a tape monitor loop, a level control on each audio channel and a VU
meter on each, its needle a moving-coil movement on its rectified drive.

  audio         `select_audio` 0 picks AUDIO 1 (`audio_1_<c>`), 1 AUDIO 2:
                the SOURCE;
  rec_<c>       the source itself, at its own level: REC OUT. It never
                carries MONITOR IN, so a recorder on REC OUT and MONITOR IN
                cannot feed itself;
  drive_<c>     `level_<c>` times what the speakers hear on channel c: the
                source, or with `monitor` on, MONITOR IN (`monitor_in_<c>`,
                the recorder's return); PRE OUT, the line level a powered
                speaker takes;
  speaker_<c>   the power amplifier: `amp_gain` times the drive, on the
                SPEAKER terminals a passive speaker's wire clips into;
  video_output_<w>  `select_video` 0 passes VIDEO 1 (`video_1_<w>`), 1
                VIDEO 2, every wire of the RGB signal and its key together
                (crt_video.WIRES): VIDEO OUT, for a screen or a keyer;
  video_y       the selected signal's luma, with its sync (crt_video.luma):
                Y OUT, the monochrome signal a mono monitor takes;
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
import crt_video
import incandescent_law

#: 0 VU on a scale whose full deflection is +3 VU
VU_ZERO = sp.Integer(10)**sp.Rational(-3, 20)
#: a sine's mean rectified value over its RMS
SINE_MEAN = 2*sp.sqrt(2)/sp.pi
#: the needle's stop past full scale
VU_PIN = sp.Rational(21, 20)

LAW = LawSystem()
second = s("select_audio") > sp.Rational(1, 2)
outs = []
for c in ("left", "right"):
    chosen = LAW.let(f"rec_{c}", sp.Piecewise((s(f"audio_2_{c}"), second), (s(f"audio_1_{c}"), True)))
    heard = sp.Piecewise((s(f"monitor_in_{c}"), s("monitor") > sp.Rational(1, 2)), (chosen, True))
    drive = LAW.let(f"drive_{c}", s(f"level_{c}")*heard)
    LAW.let(f"speaker_{c}", s("amp_gain")*drive)
    coil = sp.Abs(drive)*VU_ZERO/(SINE_MEAN*s("vu_reference"))
    w, z = s("vu_omega"), s("vu_damping")
    velocity = LAW.let(f"needle_{c}_velocity_next",
                       s(f"needle_{c}_velocity") + s("dt")*(w**2*(coil - s(f"needle_{c}"))
                                                         - 2*z*w*s(f"needle_{c}_velocity")))
    LAW.let(f"needle_{c}_next",
            sp.Min(VU_PIN, sp.Max(0, s(f"needle_{c}") + s("dt")*velocity)))
    outs += [f"rec_{c}", f"drive_{c}", f"speaker_{c}", f"needle_{c}_velocity_next", f"needle_{c}_next"]
picked = {}
for w in crt_video.WIRES:
    picked[w] = LAW.let(f"video_output_{w}", sp.Piecewise(
        (s(f"video_2_{w}"), s("select_video") > sp.Rational(1, 2)), (s(f"video_1_{w}"), True)))
    outs.append(f"video_output_{w}")
LAW.let("video_y", crt_video.luma(picked["r"], picked["g"], picked["b"]))
outs.append("video_y")

STAGES = (("receiver", outs),)

PARAMS = dict(audio_1_left=0.0, audio_1_right=0.0, audio_2_left=0.0, audio_2_right=0.0,
              monitor_in_left=0.0, monitor_in_right=0.0, monitor=0.0,
              **{f"video_{k}_{w}": 0.0 for k in (1, 2) for w in crt_video.WIRES},
              select_audio=0.0, select_video=0.0,
              level_left=1.0, level_right=1.0, amp_gain=10.0,
              vu_reference=0.5, vu_omega=13.2, vu_damping=0.8,
              needle_left=0.0, needle_left_velocity=0.0,
              needle_right=0.0, needle_right_velocity=0.0)
PARAMS.update(incandescent_law.PARAMS)


def stage_laws():
    return LAW.stage_laws(STAGES)
