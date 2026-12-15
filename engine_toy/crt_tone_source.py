"""The tone generator's law: a phase-accumulating oscillator with the page's
five waveforms, amplitude modulation and frequency modulation.

The generator's own columns are bare (`frequency`, `output`, ...): a bench
gives each placement its own (crt_bench_laws). `tone_law(prefix)` names them
`<prefix>_<column>` for a caller that composes generators by hand.

  phase       0 .. 1 through a cycle; it advances by the instantaneous
              frequency times dt and wraps once (the frequency stays below
              the sample rate: one wrap a step at most);
  frequency   the panel's setting plus `fm_deviation` hertz per volt at
              FM IN, never below 0 Hz. With a CV on COARSE's override line
              (`cv_frequency`, the CV OVERRIDE port's pin: 0 .. 10 V over
              COARSE's logarithmic travel, C0 to C10) the setting is
              C0 x 2^volts, one volt an octave; an unplugged line reads
              -12 V (cv_override's pull) and leaves the panel's setting;
  output      `amplitude` volts peak times (1 + `am_depth` per volt at
              AM IN), times the waveform at this step's phase;
  sync        +`sync_level` through the cycle's first half, 0 through its
              second (in step with the output's rising zero crossing).

The waveforms are the page's (crt_scope_web: Web Audio's oscillator types
and its "sine + 3rd" periodic wave, 0.7 and 0.3 of the first and third
harmonics normalised to a peak of 1), indexed in tone_generator_parts.WAVES
order: 0 sine, 1 square, 2 triangle, 3 sawtooth, 4 harmonic. Each starts at
0 rising, as Web Audio's do.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

#: COARSE's travel, logarithmic: C0 at its start, ten octaves over 0 .. 10 V of override CV
C0_HZ = 16.351597831287414
#: an override line below this reads as nothing plugged (cv_override.SENSE_BELOW)
CV_SENSE_V = -1.0

#: the peak of 0.7 sin x + 0.3 sin 3x (Web Audio normalises a periodic wave to 1)
HARMONIC_PEAK = sp.Rational(32, 45)


def _wrap(q):
    """q in [0, 2): its fraction."""
    return q - sp.Piecewise((1, q >= 1), (0, True))


def waveform(index, phase):
    """The waveform `index` (tone_generator_parts.WAVES order) at `phase`."""
    two_pi = 2*sp.pi
    sine = sp.sin(two_pi*phase)
    square = sp.Piecewise((1, phase < sp.Rational(1, 2)), (-1, True))
    triangle = 1 - 4*sp.Abs(_wrap(phase + sp.Rational(1, 4)) - sp.Rational(1, 2))
    saw = 2*_wrap(phase + sp.Rational(1, 2)) - 1
    harmonic = (sp.Rational(7, 10)*sine + sp.Rational(3, 10)*sp.sin(3*two_pi*phase))/HARMONIC_PEAK
    return sp.Piecewise((sine, sp.Eq(index, 0)), (square, sp.Eq(index, 1)),
                        (triangle, sp.Eq(index, 2)), (saw, sp.Eq(index, 3)), (harmonic, True))


def tone_law(prefix=None, *, waveform_socket=False):
    """The generator's law, its columns bare or named `<prefix>_<column>`:
    (LawSystem, STAGES)."""
    law = LawSystem()
    pre = f"{prefix}_" if prefix else ""
    c = lambda name: s(f"{pre}{name}")  # noqa: E731
    phase = c("phase")
    cv = c("cv_frequency")
    setting = sp.Piecewise((C0_HZ*2**sp.Min(sp.Max(cv, 0), 10), cv >= CV_SENSE_V), (c("frequency"), True))
    f = sp.Max(setting + c("fm_deviation")*c("fm_input"), 0)
    sample = c("wave_sample") if waveform_socket else waveform(c("waveform"),phase)
    law.let(f"{pre}output_next",
            c("amplitude")*(1 + c("am_depth")*c("am_input"))*sample)
    law.let(f"{pre}sync_next", sp.Piecewise((c("sync_level"), phase < sp.Rational(1, 2)), (0, True)))
    law.let(f"{pre}phase_next", _wrap(phase + f*s("dt")))
    stages = ((f"{pre}oscillator", [f"{pre}output_next", f"{pre}sync_next", f"{pre}phase_next"]),)
    return law, stages


def params(prefix=None):
    """The generator's defaults: 440 Hz sine, 0.5 V peak, no modulation
    patched (the inputs read 0 V); AM 100 % per volt, FM 100 Hz per volt."""
    pre = f"{prefix}_" if prefix else ""
    return {f"{pre}{k}": v for k, v in dict(
        phase=0.0, frequency=440.0, waveform=0.0, amplitude=0.5, sync_level=1.0,
        am_input=0.0, am_depth=1.0, fm_input=0.0, fm_deviation=100.0, cv_frequency=-12.0).items()}


def stage_laws(prefix=None, *, waveform_socket=False):
    law, stages = tone_law(prefix,waveform_socket=waveform_socket)
    return law.stage_laws(stages)


def prefixed(prefix):
    """(stage_laws, PARAMS) with every column `<prefix>_<column>` (law_prefix)."""
    def laws():   # its stages keep their own names; their columns carry the prefix
        return {k.removeprefix(f"{prefix}_"): v for k, v in stage_laws(prefix).items()}
    return laws, params(prefix)
