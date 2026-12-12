"""The arpeggiator's law: spectral-analyzer's ArpeggioRule (sequence_engine) played live off the master clock.

ArpeggioRule.generate walks `pattern` (scale-degree indices into the scale's degrees over `octave_span` octaves,
wrapping) one step a rhythm step, each note `legato_fraction` of its step and at the velocity curve's value for
the step. Here the pattern and the velocity curve are eight-step presets on switches (PATTERN, ACCENT), the
rhythm step is DIV pulses of the 24 PPQN clock (as the step sequencer's), and the root is ROOT plus ROOT IN
(1 V an octave, rounded to the semitone), so the step sequencer's PITCH OUT can lead the arpeggio's key.

Out: PITCH (1 V an octave from C), GATE (5 V for LEGATO of the step), VELOCITY (0 .. 5 V). The two automation
lanes (the back's DE-9, controller side): lane 1 the step's degree as a travel 0 .. 1 over the degrees, lane 2
its velocity.
"""
import sympy as sp

from crt_law_kit import LawSystem, s
from sequencer_law import DIVS, HIGH, INTERVALS, SCALES, THRESHOLD, _mod, _pick

import scale_rom

STEPS = 8
#: the patterns and accent curves, from the scale ROM's image (scale_rom)
PATTERNS = {k: scale_rom.table(f"patterns/{k}") for k in scale_rom.PATTERNS}
ACCENTS = {k: scale_rom.table(f"accents/{k}") for k in scale_rom.ACCENTS}


def _degree_table(name, octaves):
    """ArpeggioRule's degrees for a pattern index 0 .. 7: (semitones above the root, travel 0 .. 1)."""
    iv = INTERVALS[name]
    n = len(iv) * octaves
    out = []
    for index in range(STEPS):
        deg = index % n                                        # ArpeggioRule: pattern index mod the degrees
        out.append((iv[deg % len(iv)] + 12 * (deg // len(iv)), deg / max(n - 1, 1)))
    return out


def stage_laws():
    law = LawSystem()
    # the inputs' comparators, latched each step (1 above THRESHOLD): an edge is high now, low before
    rising = sp.Piecewise((1, sp.And(s("clock_in") >= THRESHOLD, s("clock_prev") < sp.Rational(1, 2))), (0, True))
    reset = sp.Piecewise((1, sp.And(s("reset_in") >= THRESHOLD, s("reset_prev") < sp.Rational(1, 2))), (0, True))
    div = _pick(s("div"), [sp.Integer(d) for d in DIVS])
    stepping = rising * sp.Piecewise((1, sp.Eq(s("pulse_count"), 0)), (0, True)) * (1 - reset)
    pos = sp.Piecewise((0, sp.Eq(reset, 1)), (s("pos"), True))
    # at a step, the pattern's index and the accent's velocity for it are latched (they hold for the step)
    index = _pick(s("pattern"), [_pick(pos, [sp.Integer(v) for v in p]) for p in PATTERNS.values()])
    velocity = _pick(s("accent"), [_pick(pos, [sp.Float(v) for v in a]) for a in ACCENTS.values()])
    law.let("played_next", sp.Piecewise((pos, sp.Eq(stepping, 1)), (0, sp.Eq(reset, 1)), (s("played"), True)))
    law.let("index_next", sp.Piecewise((index, sp.Eq(stepping, 1)), (0, sp.Eq(reset, 1)), (s("index"), True)))
    law.let("velocity_next", sp.Piecewise((velocity, sp.Eq(stepping, 1)), (s("velocity"), True)))
    law.let("pos_next", sp.Piecewise((_mod(pos + 1, STEPS), sp.Eq(stepping, 1)), (0, sp.Eq(reset, 1)),
                                     (s("pos"), True)))
    law.let("pulse_count_next", (1 - reset) * _mod(s("pulse_count") + rising, div))
    law.let("clock_prev_next", sp.Piecewise((1, s("clock_in") >= THRESHOLD), (0, True)))
    law.let("reset_prev_next", sp.Piecewise((1, s("reset_in") >= THRESHOLD), (0, True)))

    # the degree's semitones and travel: a table a scale and an octave span, picked by the latched index
    semis, travels = [], []
    for name in SCALES:
        by_oct = [_degree_table(name, o) for o in (1, 2, 3)]
        semis.append(_pick(s("octaves"), [_pick(s("index"), [sp.Integer(v) for v, _ in t]) for t in by_oct]))
        travels.append(_pick(s("octaves"), [_pick(s("index"), [sp.Float(w) for _, w in t]) for t in by_oct]))
    root = s("root") + sp.floor(12 * s("root_in") + sp.Rational(1, 2))
    law.let("semitones", root + _pick(s("scale"), semis))
    law.let("pitch_out", s("semitones") / 12 + s("base_octave"))   # 1 V an octave from C0: OCTAVE's C
    law.let("velocity_out", HIGH * s("velocity"))
    length_pulses = div * sp.Min(sp.Max(s("legato"), sp.Float(0.05)), 1)
    law.let("gate_out", HIGH * sp.Piecewise((1, s("pulse_count") < length_pulses), (0, True)))
    law.let("lane_1_value", _pick(s("scale"), travels))
    law.let("lane_1_channel", s("lane_1_channel_setting"))
    law.let("lane_2_value", s("velocity"))
    law.let("lane_2_channel", s("lane_2_channel_setting"))
    return law.stage_laws((("arpeggio", ["played_next", "index_next", "velocity_next", "pos_next",
                                         "pulse_count_next", "clock_prev_next", "reset_prev_next"]),
                           ("voice", ["semitones", "pitch_out", "velocity_out", "gate_out", "lane_1_value",
                                      "lane_1_channel", "lane_2_value", "lane_2_channel"])))


PARAMS = {"base_octave": 3.0, "clock_in": 0.0, "reset_in": 0.0, "root_in": 0.0, "clock_prev": 0.0, "reset_prev": 0.0,
          "pulse_count": 0.0, "pos": 0.0, "played": 0.0, "index": 0.0, "velocity": 1.0, "div": 1.0, "root": 9.0,
          "scale": float(SCALES.index("pentatonic_minor")), "pattern": float(list(PATTERNS).index("UP-DOWN")),
          "octaves": 1.0, "accent": 0.0, "legato": 0.85,
          "lane_1_channel_setting": 0.0, "lane_2_channel_setting": 0.0}
