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


NODUS_COMPILER = os.path.join(os.environ.get("NODUS_ROOT", "/home/user/nodus"), "tools", "turing_row_tool_compiler.py")


@pytest.mark.skipif(not os.path.exists(NODUS_COMPILER), reason="needs nodus's row-tool compiler")
def test_the_compiled_3x_row_matches_the_kernel(tmp_path):
    import ctypes
    import json
    import subprocess
    request = tk.row_request(3, tmp_path)
    subprocess.run([sys.executable, NODUS_COMPILER, "--request", str(request)], check=True, capture_output=True)
    product = json.loads((tmp_path / "product" / "nodus-row-tool-product.json").read_text())
    assert product["loadable"]
    lib = ctypes.CDLL(str(tmp_path / "product" / "backend" / "tone_row.dll"))
    rng = np.random.default_rng(2)
    cols = {"phase": rng.random((3, 1)), "frequency": np.array([[110.0], [3100.0], [55.0]]),
            "waveform": np.array([[1.0], [3.0], [4.0]]), "amplitude": np.full((3, 1), 0.5),
            "am_depth": np.array([[0.0], [0.3], [0.0]]), "am_input": np.array([[0.0], [0.5], [0.0]]),
            "fm_deviation": np.full((3, 1), 20.0), "fm_input": np.array([[0.1], [0.0], [-0.2]]),
            "dt": np.full((3, 1), 1 / 48000.0), "k": np.arange(1, tk.HARMONICS + 1, dtype=float).reshape(1, -1)}
    cols["sync_level"] = np.full((3, 1), 5.0)
    abi = product["buffer_abi"]["buffers"]
    names = [b["column"] for b in abi]
    phase_np = cols["phase"].copy()
    for _ in range(64):                      # the table carries phase_next back to phase each sample
        bufs = [np.ascontiguousarray(cols[b["column"]]) if b["role"] == "input" else np.zeros(b["shape"]) for b in abi]
        lib.tone_row((ctypes.c_void_p * len(bufs))(*[b.ctypes.data for b in bufs]), (ctypes.c_int32 * 1)(0))
        got = {n: bufs[names.index(n)] for n in tk.ROW_OUTPUTS}
        ref, sync, nxt = tk.tone_step(AT, T(phase_np), *[T(cols[n]) for n in ("frequency", "waveform", "amplitude",
                                      "am_depth", "am_input", "fm_deviation", "fm_input", "sync_level")],
                                      1 / 48000.0, T(cols["k"]))
        assert np.abs(got["output"] - _np(ref)[:, 0]).max() < 1e-12
        assert np.abs(got["sync"] - _np(sync)[:, 0]).max() < 1e-12
        assert np.abs(got["phase_next"] - _np(nxt)[:, 0]).max() < 1e-12
        cols["phase"] = got["phase_next"].reshape(3, 1).copy()
        phase_np = _np(nxt)
