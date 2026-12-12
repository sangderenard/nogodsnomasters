"""The synth rack's band and FFT units as Nodus rows (synth_rack_parts: band_split, band_combine, fft_split,
fft_combine): AbstractTensor row functions compiled to Nodus row tools, as the tone and hot-light rows are
(hot_light_rows.write_row_request).

Three kinds of split, three machines:

  band splitter   CLEAN SEPARATION, NOT PERFECT RECONSTRUCTION. band_split_row, a lane a band (BANDS, ten octaves):
                  the input through a Butterworth band pass
                  between the band's edges, its order from the SLOPE switch (12, 24, 48 dB/oct: one, two or four
                  second-order sections a side, the rest passed through), at INPUT and the band's fader. One sample
                  a tick; each section's two transposed direct-form states are columns carried tick to tick.
  linear-phase    PERFECT RECONSTRUCTION AND CLEAN SEPARATION, a fixed delay late. fir_split_row: crossover.py's
  splitter        balanced tree sample by sample, each node's low pass a linear-phase FIR on crossover.py's own
                  zero-phase Linkwitz-Riley curve (frequency-sampled, Hann-windowed, its length scaled to its
                  crossover), the high side the node's input DELAYED to the FIR's centre less the low pass. Linear
                  phase keeps the high side a true high pass (no band louder than its input); the subtraction keeps
                  each node's sides summing to its delayed input exactly; each band is padded to the longest path's
                  delay, so the ten bands at unity faders are the input `fir_latency()` samples late, to rounding.
  band combiner   band_combine_row: the ten band inputs at their faders' levels, summed, at LEVEL, inverted by
                  PHASE 180.
  FFT splitter    PERFECT RECONSTRUCTION. nodus.fftfree forward (fft_spectrogram.fftfree_config, complex half
                  spectrum), then
                  fft_split_row: the spectrum through each octave's bin weights at its fader's level, ten spectra
                  a frame, then nodus.fftfree inverse over ten lanes, resynthesised by overlap-add.
  FFT combiner    nodus.fftfree forward over the ten band inputs as lanes, fft_combine_row summing their spectra
                  at the faders' levels and LEVEL, nodus.fftfree inverse by overlap-add.

The band splitter's band passes separate cleanly (each band's skirts fall at the SLOPE switch's rate), but band
passes do not sum back to their input: their skirts overlap and their phases differ. The FFT splitter is
spectral-analyzer's perfectly reconstructing Linkwitz-Riley crossover (crossover.py) applied in the spectrum: an
octave band's bin weight is crossover.py's own zero-phase tree response at that bin, every bin's ten weights sum
to one by construction (each node's high side is its input less its low pass), and fftfree's overlap-add with its
window normalised to constant overlap-add puts the input back exactly, a frame late.
"""
import math

import numpy as np

#: the bands' centres (Hz): octaves from 31.25 Hz, as the faders are marked (synth_rack_parts.BANDS)
CENTRES = tuple(31.25 * 2 ** k for k in range(10))
SECTIONS = 4                                     # the most second-order sections a side (48 dB/oct)
SLOPE_DB = (12, 24, 48)                          # the SLOPE switch's positions


def _band_split_source():
    args = ["x", "input_level", "level", "slope", "k_lo", "k_hi"]
    args += [f"{side}{k}_{z}" for side in ("hp", "lp") for k in range(SECTIONS) for z in ("z1", "z2")]
    lines = [f"def band_split_row({', '.join(args)}):",
             "    pi = 3.141592653589793",
             "    sections = ((slope - 0.5) * 1000000.0).clamp(min=0.0, max=1.0) + ((slope - 1.5) * 1000000.0).clamp(min=0.0, max=1.0) * 2.0 + 1.0",
             "    order = 2.0 * sections",
             "    y = x * input_level"]
    outs = []
    for side, kc in (("hp", "k_lo"), ("lp", "k_hi")):
        for k in range(SECTIONS):
            p = f"{side}{k}"
            lines += [
                f"    on_{p} = ((sections - {k + 0.5}) * 1000000.0).clamp(min=0.0, max=1.0)",
                f"    q_{p} = 0.5 / ({(2 * k + 1) * 0.5} * pi / order).sin().clamp(min=0.000001)",
                f"    n_{p} = 1.0 / (1.0 + {kc} / q_{p} + {kc} * {kc})",
                f"    a1_{p} = 2.0 * ({kc} * {kc} - 1.0) * n_{p}",
                f"    a2_{p} = (1.0 - {kc} / q_{p} + {kc} * {kc}) * n_{p}",
            ]
            if side == "hp":
                lines += [f"    b0_{p} = n_{p}", f"    b1_{p} = -2.0 * n_{p}"]
            else:
                lines += [f"    b0_{p} = {kc} * {kc} * n_{p}", f"    b1_{p} = 2.0 * b0_{p}"]
            lines += [
                f"    f_{p} = b0_{p} * y + {p}_z1",
                f"    {p}_z1n = (b1_{p} * y - a1_{p} * f_{p} + {p}_z2) * on_{p}",
                f"    {p}_z2n = (b0_{p} * y - a2_{p} * f_{p}) * on_{p}",
                f"    y = on_{p} * f_{p} + (1.0 - on_{p}) * y",
            ]
            outs += [f"{p}_z1n", f"{p}_z2n"]
    lines.append(f"    return y * level, {', '.join(outs)}")
    return "\n".join(lines) + "\n", tuple(args), ("out",) + tuple(o.replace("_z1n", "_z1_next").replace("_z2n", "_z2_next")
                                                          for o in outs)


BAND_SPLIT_SOURCE, BAND_SPLIT_INPUTS, BAND_SPLIT_OUTPUTS = _band_split_source()

BAND_COMBINE_SOURCE = '''
def band_combine_row(x, level, master, phase):
    sign = 1.0 - 2.0 * ((phase - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    return (x * level).sum(dim=0, keepdim=True) * master * sign
'''
BAND_COMBINE_INPUTS = ("x", "level", "master", "phase")
BAND_COMBINE_OUTPUTS = ("out",)

FFT_SPLIT_SOURCE = '''
def fft_split_row(re, im, weight, level):
    g = weight * level
    return g * re, g * im
'''
FFT_SPLIT_INPUTS = ("re", "im", "weight", "level")
FFT_SPLIT_OUTPUTS = ("band_re", "band_im")

FFT_COMBINE_SOURCE = '''
def fft_combine_row(re, im, weight, level, master):
    g = weight * level
    return (g * re).sum(dim=0) * master, (g * im).sum(dim=0) * master
'''
FFT_COMBINE_INPUTS = ("re", "im", "weight", "level", "master")
FFT_COMBINE_OUTPUTS = ("out_re", "out_im")


def edges(centre):
    """A band's lower and upper edge (Hz): half an octave either side of its centre."""
    return centre / math.sqrt(2.0), centre * math.sqrt(2.0)


def prewarp(rate_hz):
    """The band splitter's per-lane constants at `rate_hz`: each band's edges as bilinear tan(pi f / rate),
    the upper edge held under Nyquist."""
    lo = [math.tan(math.pi * edges(c)[0] / rate_hz) for c in CENTRES]
    hi = [math.tan(math.pi * min(edges(c)[1], 0.45 * rate_hz) / rate_hz) for c in CENTRES]
    return {"k_lo": lo, "k_hi": hi}


#: the FFT splitter's Linkwitz-Riley order (crossover.py's `order`: 8, 48 dB/oct)
FFT_ORDER = 8


#: past this many bands a splitter has no jack a band: its bands leave by its serial port and its network port
MAX_JACKED_BANDS = 16


def centres(bands_per_octave=1):
    """The FFT splitter's band centres (Hz): `bands_per_octave` to the octave over the ten octaves from 31.25 Hz."""
    return tuple(31.25 * 2 ** (k / bands_per_octave) for k in range(10 * bands_per_octave))


def crossovers(bands_per_octave=1):
    """The crossover frequencies (Hz) between neighbouring centres: each band's upper edge, half a band up."""
    return [c * 2 ** (0.5 / bands_per_octave) for c in centres(bands_per_octave)[:-1]]


def band_label(centre):
    """A band's legend: its centre in Hz, or in kHz from 1 kHz."""
    return f"{centre / 1000:.3g}k" if centre >= 1000 else f"{centre:.3g}"


def bin_weights(size, rate_hz, order=FFT_ORDER, bands_per_octave=1):
    """[bands, size/2 + 1]: each band's weight on each bin of a `size`-point half spectrum, from
    spectral-analyzer's crossover.py (its balanced tree of zero-phase Linkwitz-Riley splits, `_tree_response`)
    at the bins' frequencies; every bin's weights sum to one."""
    import os
    import sys
    from pathlib import Path
    import torch
    root = os.environ.get("SPECTRAL_ANALYZER_ROOT", str(Path(__file__).resolve().parents[3] / "spectral-analyzer"))
    if root not in sys.path:
        sys.path.insert(0, root)
    import crossover
    freqs = torch.arange(size // 2 + 1, dtype=torch.float64) * rate_hz / size
    nyquist = 0.5 * rate_hz
    xo = [f for f in crossovers(bands_per_octave) if 0.0 < f < nyquist]
    w = crossover._tree_response(torch.ones_like(freqs), freqs, xo, order)
    w += [torch.zeros_like(freqs)] * (10 * bands_per_octave - len(w))   # bands above Nyquist at a low rate: silent
    return torch.stack(w).numpy()


#: the linear-phase splitter's FIR length in cycles of its crossover (a node's taps: FIR_CYCLES * rate / fc, odd)
FIR_CYCLES = 8.0


def fir_taps(rate_hz=48000.0, order=FFT_ORDER):
    """Each crossover's linear-phase low pass, [taps] per crossover (index = crossover): crossover.py's zero-phase
    Linkwitz-Riley magnitude 1/(1 + (f/fc)^order) sampled on the FIR's own grid, made real and symmetric, centred,
    Hann-windowed and scaled to unity gain at DC. Odd lengths, so the centre is a whole sample."""
    out = []
    for fc in crossovers():
        n = int(round(FIR_CYCLES * rate_hz / fc)) | 1
        f = np.fft.rfftfreq(n, 1.0 / rate_hz)
        h = np.fft.irfft(1.0 / (1.0 + (f / fc) ** order), n)
        h = np.roll(h, n // 2) * np.hanning(n + 2)[1:-1]
        out.append(h / h.sum())
    return out


def _fir_plan(rate_hz=48000.0):
    """crossover.py's tree over the nine crossovers: each node (crossover index, its input expression), each
    leaf (band index, its expression, its path delay in samples)."""
    taps = fir_taps(rate_hz)
    nodes, leaves = [], []

    def walk(signal, xo, delay):
        if not xo:
            leaves.append((signal, delay))
            return
        mid = len(xo) // 2
        j = xo[mid]
        nodes.append((j, signal))
        centre = len(taps[j]) // 2
        walk(f"lp_{j}", xo[:mid], delay + centre)
        walk(f"hp_{j}", xo[mid + 1:], delay + centre)

    walk("x", list(range(len(CENTRES) - 1)), 0)
    return taps, nodes, leaves


def fir_latency(rate_hz=48000.0):
    """The linear-phase splitter's delay (samples): its longest path's FIR centres."""
    return max(d for _s, d in _fir_plan(rate_hz)[2])


def _fir_split_source(rate_hz=48000.0):
    taps, nodes, leaves = _fir_plan(rate_hz)
    n = len(CENTRES)
    latency = max(d for _s, d in leaves)
    levels = [f"band_{k + 1}_level" for k in range(n)]
    body = ["    x = input * input_level"]
    states, outs = [], []
    for j, signal in nodes:
        centre = len(taps[j]) // 2
        body += [f"    d_{j}n = AbstractTensor.cat([{signal}, d_{j}[:-1]], dim=0)",
                 f"    lp_{j} = (d_{j}n * h_{j}).sum(dim=0, keepdim=True)",
                 f"    hp_{j} = d_{j}n[{centre}:{centre + 1}] - lp_{j}"]
        states.append((f"d_{j}", len(taps[j])))
    for k, (signal, delay) in enumerate(leaves):
        pad = latency - delay
        if pad:
            body += [f"    e_{k}n = AbstractTensor.cat([{signal}, e_{k}[:-1]], dim=0)"]
            states.append((f"e_{k}", pad + 1))
            outs.append(f"e_{k}n[{pad}:{pad + 1}] * {levels[k]}")
        else:
            outs.append(f"{signal} * {levels[k]}")
    args = ["input", "input_level", *levels, *(f"h_{j}" for j, _s in nodes), *(name for name, _l in states)]
    lines = [f"def fir_split_row({', '.join(args)}):", *body,
             f"    return {', '.join(outs + [f'{name}n' for name, _l in states])}"]
    shapes = {**{f"h_{j}": [len(taps[j])] for j, _s in nodes}, **{name: [length] for name, length in states},
              **{f"{name}_next": [length] for name, length in states}}
    outputs = tuple(f"band_{k + 1}" for k in range(n)) + tuple(f"{name}_next" for name, _l in states)
    return "\n".join(lines) + "\n", tuple(args), outputs, shapes


def fir_constants(rate_hz=48000.0):
    """The linear-phase splitter's tap columns h_<crossover> at `rate_hz`."""
    taps, nodes, _leaves = _fir_plan(rate_hz)
    return {f"h_{j}": taps[j] for j, _s in nodes}


# ---------------------------------------------------------------------------------------------------------------
#  PYTHON CHIPS: the coefficients these rows read, computed in Python, so each sits on its machine's board as a
#  python chip (pcb "python": nodus's Python row, its arguments its pins) and can be replaced by a compiled chip
#  without touching the board. Each takes its settings (scalar ports) and returns its coefficient pins packed
#  (pcb.pack), as a Python row's Bytes ports carry them.
# ---------------------------------------------------------------------------------------------------------------
def iir_coefficients_chip(rate_hz):
    """The band splitter's band passes' edges at `rate_hz`: k_lo, k_hi (prewarp)."""
    import pcb
    k = prewarp(rate_hz)
    return pcb.pack(k["k_lo"], "f64"), pcb.pack(k["k_hi"], "f64")


def crossover_weights_chip(size, rate_hz, bands_per_octave):
    """The FFT splitter's bin weights (crossover.py's tree at each bin), [bands x (size/2 + 1)] row-major."""
    import pcb
    w = bin_weights(int(size), rate_hz, bands_per_octave=int(bands_per_octave))
    return (pcb.pack(w.ravel().tolist(), "f64"),)


#: the musical mode's analysis window, in FFT frames: the python chip transforms the last MUSICAL_WINDOW frames
#: and puts out the frame at the window's centre, so its bands are MUSICAL_WINDOW / 2 frames late
MUSICAL_WINDOW = 4


def _spectral_analyzer():
    import os
    import sys
    from pathlib import Path
    root = os.environ.get("SPECTRAL_ANALYZER_ROOT", str(Path(__file__).resolve().parents[3] / "spectral-analyzer"))
    if root not in sys.path:
        sys.path.insert(0, root)


_NSGT = {}


def _nsgt(length, rate_hz, bands_per_octave):
    """spectral-analyzer's invertible constant-Q transform (torch_nsgt.CQ_NSGT) over `length` samples, its bands
    centres(bands_per_octave), built once per configuration."""
    key = (length, rate_hz, bands_per_octave)
    if key not in _NSGT:
        _spectral_analyzer()
        import torch
        import torch_nsgt
        c = centres(bands_per_octave)
        _NSGT[key] = torch_nsgt.CQ_NSGT(fmin=c[0], fmax=c[-1], bpo=int(bands_per_octave), sr=int(rate_hz),
                                        Ls=int(length), device=torch.device("cpu"), dtype=torch.float64)
    return _NSGT[key]


def musical_split(window, rate_hz, bands_per_octave):
    """[bands, len(window)]: `window` split into its musical bands by the CQ-NSGT: each band is the inverse of
    that band's coefficients alone (the DC band's added to the lowest, the band above the top centre's to the
    highest), the last band the window less the others (crossover.py's discipline), so the bands sum to the window
    exactly."""
    import numpy as np
    import torch
    x = np.asarray(window, np.float64)
    ns = _nsgt(len(x), rate_hz, bands_per_octave)
    c = ns.forward(torch.from_numpy(x))
    n = 10 * int(bands_per_octave)
    groups = [[0, 1]] + [[k + 1] for k in range(1, n - 1)]                # DC with the lowest band
    out = []
    for g in groups:
        out.append(ns.backward([b if j in g else torch.zeros_like(b) for j, b in enumerate(c)]).numpy())
    out.append(x - np.sum(out, axis=0))                                  # the top band and above: the rest
    return np.array(out)


def musical_split_chip(input, history, size, rate_hz, bands_per_octave):
    """The FFT splitter's MUSICAL mode as a python chip: `input` the newest frame of `size` samples, `history`
    the last MUSICAL_WINDOW frames (its state); the window is split by musical_split and the frame at its centre
    put out, a band a lane ([bands x size], band-major). Its bands are MUSICAL_WINDOW / 2 frames late and sum to
    the input of that frame exactly."""
    import numpy as np
    import pcb
    size = int(size)
    h = np.concatenate([np.asarray(pcb.unpack(history, "f64"))[size:], np.asarray(pcb.unpack(input, "f64"))])
    bands = musical_split(h, rate_hz, int(bands_per_octave))
    mid = (MUSICAL_WINDOW // 2) * size
    return pcb.pack(bands[:, mid - size:mid].ravel().tolist(), "f64"), pcb.pack(h.tolist(), "f64")


BUFFER_SOURCE = '''
def buffer_row(input):
    return input * 1.0
'''
BUFFER_INPUTS, BUFFER_OUTPUTS = ("input",), ("output",)

MODE_SELECT_SOURCE = '''
def mode_select_row(linear, musical, mode):
    m = ((mode - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    return linear * (1.0 - m) + musical * m
'''
MODE_SELECT_INPUTS = ("linear", "musical", "mode")
MODE_SELECT_OUTPUTS = ("bands",)


def fir_taps_chip(rate_hz):
    """The linear-phase splitter's nine low passes' taps, h_0 ... h_8 (fir_taps)."""
    import pcb
    return tuple(pcb.pack(h.tolist(), "f64") for h in fir_taps(rate_hz))


def row_request(entry, output_dir, *, size=1024, rate_hz=48000.0, bands_per_octave=1, turing_root=None,
                backend="llvm"):
    """Write the Nodus row-tool request for one of this module's rows -> its path."""
    import hot_light_rows
    bands, bins = len(CENTRES), size // 2 + 1
    if entry in ("fft_split_row", "fft_combine_row"):
        bands = 10 * bands_per_octave
    table = {
        "band_split_row": (BAND_SPLIT_SOURCE, BAND_SPLIT_INPUTS, BAND_SPLIT_OUTPUTS, bands, {}),
        "band_combine_row": (BAND_COMBINE_SOURCE, BAND_COMBINE_INPUTS, BAND_COMBINE_OUTPUTS, bands,
                             {"master": [1], "phase": [1], "out": [1]}),
        "fft_split_row": (FFT_SPLIT_SOURCE, FFT_SPLIT_INPUTS, FFT_SPLIT_OUTPUTS, bins,
                          {"weight": [bands, bins], "level": [bands, 1], "band_re": [bands, bins],
                           "band_im": [bands, bins]}),
        "fft_combine_row": (FFT_COMBINE_SOURCE, FFT_COMBINE_INPUTS, FFT_COMBINE_OUTPUTS, bins,
                            {"re": [bands, bins], "im": [bands, bins], "weight": [bands, bins],
                             "level": [bands, 1], "master": [1]}),
    }
    if entry == "buffer_row":
        table[entry] = (BUFFER_SOURCE, BUFFER_INPUTS, BUFFER_OUTPUTS, size, {})
    if entry == "mode_select_row":
        table[entry] = (MODE_SELECT_SOURCE, MODE_SELECT_INPUTS, MODE_SELECT_OUTPUTS, bands * size,
                        {"mode": [1]})
    if entry == "fir_split_row":
        source, inputs, outputs, shapes = _fir_split_source(rate_hz)
        table[entry] = (source, inputs, outputs, 1, shapes)
    source, inputs, outputs, batch, shapes = table[entry]
    return hot_light_rows.write_row_request(entry, source, inputs, outputs, batch, output_dir,
                                            turing_root=turing_root, backend=backend, shapes=shapes)
