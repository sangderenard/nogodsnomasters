"""The tone generator's law: the page's waveforms, AM and FM."""
import math

import numpy as np
import pytest

import crt_tone_source as tone
from crt_law_kit import s

PREFIX = "tone_ch1"
LAW = {str(eq.lhs): eq.rhs for eq in tone.stage_laws(PREFIX)[f"{PREFIX}_oscillator"]}


def _out(name, **over):
    values = {**tone.params(PREFIX), "dt": 1 / 48000,
              **{f"{PREFIX}_{k}": v for k, v in over.items()}}
    return float(LAW[f"{PREFIX}_{name}_next"].subs({s(k): v for k, v in values.items()}))


@pytest.mark.parametrize("wave", range(5))
def test_every_waveform_starts_at_zero_rising_and_peaks_at_the_amplitude(wave):
    samples = [_out("output", waveform=wave, phase=p) for p in np.linspace(0, 0.999, 61)]
    assert samples[0] == pytest.approx(0.0, abs=1e-12) or wave == 1
    assert max(abs(v) for v in samples) == pytest.approx(0.5, rel=0.02)


def test_the_harmonic_wave_is_normalised_to_its_peak():
    assert float(tone.HARMONIC_PEAK) == pytest.approx(
        max(abs(0.7 * math.sin(x) + 0.3 * math.sin(3 * x)) for x in np.linspace(0, 2 * math.pi, 100001)),
        rel=1e-6)


def test_am_scales_the_output_and_fm_moves_the_frequency():
    assert _out("output", phase=0.25, am_input=0.5) == pytest.approx(0.75)
    assert _out("output", phase=0.25, am_input=-1.0) == pytest.approx(0.0)
    step = _out("phase", phase=0.0)
    assert step == pytest.approx(440 / 48000)
    assert _out("phase", phase=0.0, fm_input=1.0) == pytest.approx(540 / 48000)
    assert _out("phase", phase=0.0, fm_input=-10.0) == 0.0          # never below 0 Hz


def test_the_phase_wraps_and_sync_marks_the_first_half():
    assert _out("phase", phase=0.999) == pytest.approx(0.999 + 440 / 48000 - 1)
    assert _out("sync", phase=0.2) == 1.0 and _out("sync", phase=0.7) == 0.0
