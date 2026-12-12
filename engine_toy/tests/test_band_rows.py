"""The synth rack's band and FFT rows: the band splitter's band passes separate; the FFT pair, crossover.py's
perfectly reconstructing weights, puts its input back."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, os.environ.get("TURING_ROOT", str(Path(__file__).resolve().parents[3] / "turing")))
abstraction = pytest.importorskip("src.common.tensors.abstraction")
from src.common.tensors.numpy_backend import NumPyTensorOperations  # noqa: E402

import band_rows as br  # noqa: E402

AT = abstraction.AbstractTensor
RATE = 48000.0


def T(v):
    return AT.get_tensor(np.asarray(v, np.float64), cls=NumPyTensorOperations)


def _np(t):
    return np.asarray(t.data if hasattr(t, "data") else t, float)


def _row(source, name):
    ns = {}
    exec(source, ns)
    return ns[name]


def split(signal, slope):
    row = _row(br.BAND_SPLIT_SOURCE, "band_split_row")
    b = len(br.CENTRES)
    col = lambda v: T(np.broadcast_to(np.asarray(v, float), (b,)).copy())  # noqa: E731
    k = br.prewarp(RATE)
    z = [col(0.0) for _ in br.BAND_SPLIT_INPUTS[6:]]
    out = []
    for x in signal:
        res = row(col(x), col(1.0), col(1.0), col(slope), T(k["k_lo"]), T(k["k_hi"]), *z)
        out.append(_np(res[0]))
        z = list(res[1:])
    return np.array(out)                     # [samples, bands]


def _rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


@pytest.mark.parametrize("slope", [0, 1, 2])
def test_a_tone_lands_in_its_own_band(slope):
    n = 9600
    t = np.arange(n) / RATE
    tone = np.sin(2 * np.pi * 1000.0 * t)                  # the 1k band (index 5)
    bands = split(tone, slope)[n // 2:]
    levels = np.array([_rms(bands[:, k]) for k in range(len(br.CENTRES))])
    assert np.argmax(levels) == 5
    assert levels[5] > 0.5 / np.sqrt(2)                    # passed near unity
    # steeper slopes reject the band two octaves away harder
    assert levels[3] < 0.2 * levels[5]


def test_steeper_slope_rejects_more():
    n = 9600
    tone = np.sin(2 * np.pi * 250.0 * np.arange(n) / RATE)  # two octaves under 1k
    at = [_rms(split(tone, s)[n // 2:, 5]) for s in (0, 1, 2)]
    assert at[0] > at[1] > at[2]


def test_the_combiner_sums_at_the_faders_and_inverts():
    row = _row(br.BAND_COMBINE_SOURCE, "band_combine_row")
    x = np.arange(10, dtype=float)
    lv = np.linspace(0.1, 1.0, 10)
    assert _np(row(T(x), T(lv), T([2.0]), T([0.0]))) == pytest.approx([2.0 * float(x @ lv)])
    assert _np(row(T(x), T(lv), T([2.0]), T([1.0]))) == pytest.approx([-2.0 * float(x @ lv)])


def test_bin_weights_sum_to_one_and_the_fft_pair_puts_a_spectrum_back():
    w = br.bin_weights(1024, RATE)
    assert w.shape == (10, 513) and np.max(np.abs(w.sum(axis=0) - 1.0)) < 1e-12
    assert np.argmax(w[:, round(1000.0 * 1024 / RATE)]) == 5          # 1 kHz is the 1k band's
    assert (w >= 0.0).all() and (w <= 1.0).all()                       # zero-phase: no band louder than the input
    rng = np.random.default_rng(1)
    re, im = rng.normal(size=513), rng.normal(size=513)
    level = np.ones((10, 1))
    split_row = _row(br.FFT_SPLIT_SOURCE, "fft_split_row")
    combine_row = _row(br.FFT_COMBINE_SOURCE, "fft_combine_row")
    band_re, band_im = split_row(T(re), T(im), T(w), T(level))
    assert _np(band_re).shape == (10, 513)
    out_re, out_im = combine_row(band_re, band_im, T(np.ones((10, 513))), T(level), T([1.0]))
    assert np.allclose(_np(out_re), re) and np.allclose(_np(out_im), im)


def test_the_fftfree_configs_ask_for_complex_forward_and_overlap_add_inverse():
    import fft_spectrogram as fs
    fwd = fs.fftfree_config(1024, magnitudes=False)
    inv = fs.fftfree_config(1024, lanes=10, inverse=True, magnitudes=False, overlap_add=True)
    assert fwd[21] == 0 and fwd[30] == 0 and fwd[4] == 0
    assert inv[3] == 10 and inv[4] == 1 and inv[30] == 1 and inv[34] == inv[31] and inv[38] == 1
    assert fs.fftfree_config(1024) == fs.fftfree_config(1024, magnitudes=True)   # the analyser's unchanged


def fir_split(signal, levels=None):
    """The linear-phase splitter run sample by sample -> [samples, bands]."""
    src, inputs, outputs, shapes = br._fir_split_source(RATE)
    ns = {"AbstractTensor": AT}
    exec(src, ns)
    row = ns["fir_split_row"]
    n = len(br.CENTRES)
    levels = np.ones(n) if levels is None else np.asarray(levels, float)
    const = {k: T(v) for k, v in br.fir_constants(RATE).items()}
    states = [a for a in inputs if a.startswith(("d_", "e_"))]
    z = {a: T(np.zeros(shapes[a][0])) for a in states}
    out = []
    for x in signal:
        args = {"input": T([x]), "input_level": T([1.0]),
                **{f"band_{j + 1}_level": T([levels[j]]) for j in range(n)}, **const, **z}
        res = row(*(args[a] for a in inputs))
        out.append([float(_np(r)[0]) for r in res[:n]])
        z = dict(zip(states, res[n:]))
    return np.array(out)


def test_the_linear_phase_splitter_reconstructs_exactly_a_fixed_delay_late():
    lat = br.fir_latency(RATE)
    x = np.random.default_rng(5).normal(size=lat + 1500)
    bands = fir_split(x)
    assert np.max(np.abs(bands.sum(axis=1)[lat:] - x[:-lat])) < 1e-9
    assert np.max(np.abs(bands.sum(axis=1)[:lat])) < 1e-9          # nothing before its delay


def test_the_linear_phase_splitter_separates_cleanly():
    lat = br.fir_latency(RATE)
    n = lat + 4800
    tone = np.sin(2 * np.pi * 1000.0 * np.arange(n) / RATE)
    bands = fir_split(tone)[lat + 2400:]
    levels = np.array([_rms(bands[:, k]) for k in range(len(br.CENTRES))])
    assert np.argmax(levels) == 5
    assert levels[5] > 0.8 / np.sqrt(2)          # its own band carries it (LR8 at half an octave from each crossover)
    assert levels.max() < 1.01 / np.sqrt(2)                          # no band louder than the input
    assert levels[3] < 2e-3 * levels[5] and levels[7] < 2e-3 * levels[5]   # two octaves off: rejected
