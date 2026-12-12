"""The band-limited tone kernel: its waveforms, its band limit, its batch."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.environ.get("TURING_ROOT", "/home/user/Turing"))
abstraction = pytest.importorskip("src.common.tensors.abstraction")
from src.common.tensors.numpy_backend import NumPyTensorOperations  # noqa: E402

import tone_kernel as tk  # noqa: E402

AT = abstraction.AbstractTensor


def T(v):
    return AT.get_tensor(np.asarray(v, np.float64), cls=NumPyTensorOperations)


def _np(t):
    return np.asarray(t.data if hasattr(t, "data") else t)


def run(freqs, waves, seconds=0.25, rate=48000.0):
    b = len(freqs)
    col = lambda v: T(np.asarray(v, float).reshape(b, 1))  # noqa: E731
    k = T(np.arange(1, tk.HARMONICS + 1, dtype=float).reshape(1, -1))
    phase = col([0.0] * b)
    zeros, ones = col([0.0] * b), col([1.0] * b)
    out = []
    for _ in range(int(seconds * rate)):
        o, _s, phase = tk.tone_step(AT, phase, col(freqs), col(waves), col([0.5] * b), ones, zeros, zeros,
                                    zeros, ones, 1.0 / rate, k)
        out.append(_np(o)[:, 0])
    return np.array(out)                    # [samples, B]


def _spectrum(x, rate=48000.0):
    w = np.hanning(len(x))
    m = np.abs(np.fft.rfft(x * w)) * 2 / w.sum()
    return np.fft.rfftfreq(len(x), 1 / rate), m


def test_a_batch_of_three_runs_three_oscillators_at_once():
    out = run([1000.0, 1500.0, 440.0], [0, 1, 3], seconds=0.05)
    assert out.shape[1] == 3
    for j, f in enumerate([1000.0, 1500.0, 440.0]):
        hz, m = _spectrum(out[:, j])
        assert abs(hz[np.argmax(m)] - f) < 30.0


def test_a_square_has_its_odd_harmonics_and_nothing_folds_back_below_it():
    f = 3100.0                               # its 8th odd harmonic (49.6 kHz) would fold to 1.6 kHz naively
    out = run([f], [1], seconds=0.2)[:, 0]
    hz, m = _spectrum(out)
    peak = m.max()
    third = m[np.argmin(abs(hz - 3 * f))]
    assert 0.25 < third / peak < 0.42        # 1/3 of the fundamental
    # below the fundamental there is nothing but the window's skirt
    assert m[(hz > 100) & (hz < f - 300)].max() < 1e-4 * peak
    # and between the harmonics, no folded image
    between = (hz > 3 * f + 300) & (hz < 5 * f - 300)
    assert m[between].max() < 1e-3 * peak


def test_its_shapes_match_the_page_waveforms_at_low_frequency():
    rate = 48000.0
    out = run([50.0, 50.0], [1, 2], seconds=0.02, rate=rate)
    n = np.arange(len(out))
    phase = (50.0 * n / rate) % 1.0
    square = np.where(phase < 0.5, 0.5, -0.5)
    tri = 0.5 * np.where(phase < 0.25, 4 * phase, np.where(phase < 0.75, 2 - 4 * phase, 4 * phase - 4))
    keep = np.abs(phase - 0.5) > 0.02        # away from the square's edges (a band-limited edge rings)
    keep &= np.minimum(phase, 1 - phase) > 0.02   # and the edge at the cycle's turn
    assert np.abs(out[keep, 0] - square[keep]).max() < 0.06
    assert np.abs(out[:, 1] - tri).max() < 0.01
