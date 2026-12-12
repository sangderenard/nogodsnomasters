"""The step sequencer's law: sixteen steps of pitch and gate, stepped by the master clock, with spectral-analyzer's
NoteStream transforms (sequence_engine.SequenceProbabilities) applied at each step.

Clocking: CLOCK IN takes the master clock's 24 PPQN; DIV (pulses a step: 24 a quarter, 12 an eighth, 6 a
sixteenth, 3 a thirty-second) counts them, and a step happens on the rising pulse that brings the count round to 0.
RESET IN (rising) sends the sequence to step 1, forward, its count to 0.

At each step, as NoteStream.next_hz does, in its order, each draw from the sequencer's own generator:
  double-back  with DOUBLE-BACK's probability the direction reverses (never below step 1: there it bounces)
  subversion   with SUBVERT's probability this step plays the mirror step (LENGTH - 1 - step) instead
  chromatic    with CHROMATIC's probability a +-1 semitone accidental (its sign a draw of its own)
  modal        with MODAL's probability a +-3 semitone accidental
then the position advances in its direction. Where NoteStream's progression runs out at its end, a sequencer loops:
past LENGTH it is back at step 1.

A step's knob picks its degree: its travel over the scale's degrees across OCTAVES (SCALE from MODAL_SCALES, ROOT a
semitone 0 .. 11). PITCH OUT is 1 V an octave from C (0 V); GATE OUT 5 V for GATE of the step when that step's
gate button is in. The two automation lanes (the back's DE-9, controller side, as the automator's): lane 1 the
played step's knob travel, lane 2 its gate (0 or 1), each to the channel its CH switch picks.

The generator: Park and Miller's minimal standard, x <- 16807 x mod (2^31 - 1), its products exact in f64. Six
draws a step (two for the accidentals' signs); its state only moves on a step.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

STEPS = 16
SCALES = ("ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "locrian", "harmonic_minor",
          "melodic_minor", "pentatonic_major", "pentatonic_minor", "blues", "whole_tone", "chromatic")
#: sequence_engine.MODAL_SCALES, for SCALES (copied so this law needs nothing from that module at run time)
INTERVALS = {"ionian": [0, 2, 4, 5, 7, 9, 11], "dorian": [0, 2, 3, 5, 7, 9, 10], "phrygian": [0, 1, 3, 5, 7, 8, 10],
             "lydian": [0, 2, 4, 6, 7, 9, 11], "mixolydian": [0, 2, 4, 5, 7, 9, 10],
             "aeolian": [0, 2, 3, 5, 7, 8, 10], "locrian": [0, 1, 3, 5, 6, 8, 10],
             "harmonic_minor": [0, 2, 3, 5, 7, 8, 11], "melodic_minor": [0, 2, 3, 5, 7, 9, 11],
             "pentatonic_major": [0, 2, 4, 7, 9], "pentatonic_minor": [0, 3, 5, 7, 10], "blues": [0, 3, 5, 6, 7, 10],
             "whole_tone": [0, 2, 4, 6, 8, 10], "chromatic": list(range(12))}
DIVS = (24, 12, 6, 3)
NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
M, A = 2147483647, 16807
HIGH, THRESHOLD = 5.0, 2.5


def _mod(x, n):
    return x - n * sp.floor(x / n)


def _pick(index, values):
    """values[index] for a whole-number index (the first value past the ends)."""
    return sp.Piecewise(*[(v, sp.Eq(index, k)) for k, v in enumerate(values[1:], start=1)], (values[0], True))


def _chance(u, p):
    return sp.Piecewise((1, u < p), (0, True))


def stage_laws():
    law = LawSystem()
    rising = sp.Piecewise((1, sp.And(s("clock_in") >= THRESHOLD, s("clock_prev") < THRESHOLD)), (0, True))
    reset = sp.Piecewise((1, sp.And(s("reset_in") >= THRESHOLD, s("reset_prev") < THRESHOLD)), (0, True))
    div = _pick(s("div"), [sp.Integer(d) for d in DIVS])
    length = sp.Min(sp.Max(s("length"), 0), STEPS - 1) + 1          # LENGTH's position 0 .. 15 is 1 .. 16 steps
    stepping = rising * sp.Piecewise((1, sp.Eq(s("pulse_count"), 0)), (0, True)) * (1 - reset)
    law.let("stepping", stepping)

    # six draws
    x, draws = s("rng"), []
    for _ in range(6):
        x = _mod(A * x, M)
        draws.append(x)
    u = [d / M for d in draws]

    # NoteStream.next_hz's transforms, in its order
    d = s("direction")
    flipped = d * (1 - 2 * _chance(u[0], s("p_double_back")))
    flipped = sp.Piecewise((1, sp.And(sp.Eq(flipped, -1), s("pos") <= 0)), (flipped, True))
    eff = sp.Piecewise((length - 1 - s("pos"), u[1] < s("p_subversion")), (s("pos"), True))
    accidental = (_chance(u[2], s("p_chromatic")) * (2 * _chance(u[4], sp.Rational(1, 2)) - 1)
                  + 3 * _chance(u[3], s("p_modal")) * (2 * _chance(u[5], sp.Rational(1, 2)) - 1))
    moved = s("pos") + flipped
    pos_after = sp.Piecewise((0, moved < 0), (0, moved >= length), (moved, True))
    dir_after = sp.Piecewise((1, moved < 0), (flipped, True))

    law.let("pos_next", sp.Piecewise((0, sp.Eq(reset, 1)), (pos_after, sp.Eq(stepping, 1)), (s("pos"), True)))
    law.let("direction_next", sp.Piecewise((1, sp.Eq(reset, 1)), (dir_after, sp.Eq(stepping, 1)),
                                           (s("direction"), True)))
    law.let("played_next", sp.Piecewise((0, sp.Eq(reset, 1)), (eff, sp.Eq(stepping, 1)), (s("played"), True)))
    law.let("accidental_next", sp.Piecewise((0, sp.Eq(reset, 1)), (accidental, sp.Eq(stepping, 1)),
                                            (s("accidental"), True)))
    law.let("rng_next", sp.Piecewise((draws[-1], sp.Eq(stepping, 1)), (s("rng"), True)))
    law.let("pulse_count_next", (1 - reset) * _mod(s("pulse_count") + rising, div))
    law.let("clock_prev_next", s("clock_in"))
    law.let("reset_prev_next", s("reset_in"))

    # the played step's degree, pitch and gate (from this step's state: the step chosen at the last clock)
    played = s("played")
    travel = _pick(played, [s(f"step_{k + 1}_pitch") for k in range(STEPS)])
    gate_in = _pick(played, [s(f"step_{k + 1}_gate") for k in range(STEPS)])
    octaves = sp.Min(sp.Max(s("octaves"), 0), 2) + 1
    per_scale = []
    for name in SCALES:
        iv = INTERVALS[name]
        n = len(iv) * octaves
        deg = sp.Min(sp.floor(sp.Min(sp.Max(travel, 0), 1) * n), n - 1)
        within = _mod(deg, len(iv))
        per_scale.append(_pick(within, [sp.Integer(v) for v in iv]) + 12 * sp.floor(deg / len(iv)))
    semis = _pick(s("scale"), per_scale)
    law.let("semitones", s("root") + semis + s("accidental"))
    law.let("pitch_out", s("semitones") / 12)
    length_pulses = div * sp.Min(sp.Max(s("gate_length"), sp.Float(0.05)), 1)
    law.let("gate_out", HIGH * sp.Piecewise((1, sp.And(gate_in >= sp.Rational(1, 2),
                                                        s("pulse_count") < length_pulses)), (0, True)))
    law.let("lane_1_value", sp.Min(sp.Max(travel, 0), 1))
    law.let("lane_1_channel", s("lane_1_channel_setting"))
    law.let("lane_2_value", sp.Piecewise((1, gate_in >= sp.Rational(1, 2)), (0, True)))
    law.let("lane_2_channel", s("lane_2_channel_setting"))
    return law.stage_laws((("sequence", ["pos_next", "direction_next", "played_next", "accidental_next", "rng_next",
                                         "pulse_count_next", "clock_prev_next", "reset_prev_next"]),
                           ("voice", ["semitones", "pitch_out", "gate_out", "lane_1_value", "lane_1_channel",
                                      "lane_2_value", "lane_2_channel"])))


PARAMS = {"clock_in": 0.0, "reset_in": 0.0, "clock_prev": 0.0, "reset_prev": 0.0, "pulse_count": 0.0,
          "div": 2.0, "length": 15.0, "pos": 0.0, "direction": 1.0, "played": 0.0, "accidental": 0.0,
          "rng": 20250101.0, "p_double_back": 0.0, "p_subversion": 0.0, "p_chromatic": 0.0, "p_modal": 0.0,
          "root": 0.0, "scale": 0.0, "octaves": 1.0, "gate_length": 0.5,
          "lane_1_channel_setting": 0.0, "lane_2_channel_setting": 0.0,
          **{f"step_{k + 1}_pitch": 0.0 for k in range(STEPS)}, **{f"step_{k + 1}_gate": 1.0 for k in range(STEPS)}}
