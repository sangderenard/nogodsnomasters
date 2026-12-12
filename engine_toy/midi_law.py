"""The MIDI interface's output law: the DAC counts its MCU (midi_card.interface_chip, a Python chip) writes, turned
into the voltages on its front jacks by the card's analogue stage, with the GLIDE the pitch output slews through.

  pitch_code .. run_code   the chip's DAC counts (0 .. 4095 on 0 .. 10 V), held between its byte slots
  pitch_v                  the pitch output's capacitor: it slews toward its count's voltage with time constant
                           GLIDE (an RC portamento, as a CV keyboard's: 0 is no glide)
  pitch_out                1 V an octave, C1 at 0 V; gate_out, velocity_out, bend_out (5 V centre), cc_out
  clock_out, run_out       5 V levels (the master clock's own CLOCK and RUN levels)
  send_1_value             the CC as an automation lane (0 .. 1), send_1_channel its CH switch
"""
import sympy as sp

from crt_law_kit import LawSystem, s

FULL, VOLTS, HIGH = 4095, 10.0, 5.0
GLIDE_RANGE = (0.0, 2.0)                # s


def stage_laws():
    law = LawSystem()

    def volts(name):
        return sp.Min(sp.Max(s(name), 0), FULL) * VOLTS / FULL

    glide = sp.Min(sp.Max(s("glide"), GLIDE_RANGE[0]), GLIDE_RANGE[1])
    # an RC's exact step over dt, so a long dt never overshoots: 0 glide is a jump
    k = sp.Piecewise((1, glide <= 0), (1 - sp.exp(-s("dt") / sp.Max(glide, sp.Float(1e-6))), True))
    law.let("pitch_v_next", s("pitch_v") + k * (volts("pitch_code") - s("pitch_v")))
    law.let("pitch_out", s("pitch_v_next"))
    law.let("gate_out", volts("gate_code"))
    law.let("velocity_out", volts("velocity_code"))
    law.let("bend_out", volts("bend_code"))
    law.let("cc_out", volts("cc_code"))
    law.let("clock_out", HIGH * sp.Piecewise((1, s("clock_code") > FULL / 2), (0, True)))
    law.let("run_out", HIGH * sp.Piecewise((1, s("run_code") > FULL / 2), (0, True)))
    law.let("send_1_value", sp.Min(sp.Max(s("cc_code"), 0), FULL) / FULL)
    law.let("send_1_channel", s("lane_1_channel_setting"))
    return law.stage_laws((("outputs", ["pitch_v_next", "pitch_out", "gate_out", "velocity_out", "bend_out",
                                        "cc_out", "clock_out", "run_out", "send_1_value", "send_1_channel"]),))


PARAMS = {"glide": 0.0, "pitch_v": 0.0, "lane_1_channel_setting": 0.0,
          "pitch_code": 0.0, "gate_code": 0.0, "velocity_code": 0.0, "bend_code": 2048.0, "cc_code": 0.0,
          "clock_code": 0.0, "run_code": 0.0}
