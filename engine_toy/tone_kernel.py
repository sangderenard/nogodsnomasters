"""The tone cell's chip as one batched kernel: band-limited by construction.

`tone_step` runs one sample for a batch of B oscillators (the triple
oscillator's three cells are one kernel, B = 3). Every waveform is its
exact Fourier series, summed over the harmonics `k` (a [1, K] row) whose
frequency is below Nyquist, each faded out by a raised cosine over the last
TAPER of the band before Nyquist so a harmonic crossing it during a sweep
enters and leaves without a click. Nothing above Nyquist is ever made, so
nothing folds back (the naive law's square and saw alias: their jumps hold
every harmonic).

  sine      k = 1
  square    4/(pi k), odd k                          (+1 the first half cycle)
  triangle  8/(pi^2 k^2) (-1)^((k-1)/2), odd k       (0 rising, as Web Audio's)
  sawtooth  2/(pi k) (-1)^(k+1)                      (0 rising to the half cycle)
  harmonic  0.7 at k = 1, 0.3 at k = 3, over 32/45   (the page's "sine + 3rd")

Per instance ([B, 1] columns): phase (state), frequency, waveform (0..4),
amplitude, am_depth, am_input, fm_deviation, fm_input, sync_level; dt a
scalar. Returns (output, sync, phase_next), each [B, 1]. Written in
AbstractTensor operations only, for Turing to compile to a Nodus row whose
batch is B (one call a sample, the phase carried as the law rows carry state).
"""
import math

#: the fraction of the band below Nyquist over which a harmonic fades out
TAPER = 0.1
#: harmonics carried (55 Hz at 48 kHz needs 436; a [1, K] row of 1 .. K)
HARMONICS = 512
HARMONIC_PEAK = 32.0 / 45.0


def tone_step(AT, phase, frequency, waveform, amplitude, am_depth, am_input, fm_deviation, fm_input,
              sync_level, dt, k):
    f = (frequency + fm_deviation * fm_input).clamp(min=0.0)
    nyquist = 0.5 / dt
    # the waveforms' harmonic weights, [B, K]: chosen per oscillator by its waveform index
    odd = (k % 2.0 - 1.0).abs() < 0.5
    zero = k * 0.0
    sine = AT.where((k - 1.0).abs() < 0.5, zero + 1.0, zero)
    square = AT.where(odd, 4.0 / (math.pi * k), zero)
    saw = (2.0 / (math.pi * k)) * (1.0 - 2.0 * ((k + 1.0) % 2.0))
    tri_sign = 1.0 - 2.0 * (((k - 1.0) * 0.5) % 2.0).floor()
    triangle = AT.where(odd, tri_sign * 8.0 / (math.pi * math.pi * k * k), zero)
    harmonic = (AT.where((k - 1.0).abs() < 0.5, zero + 0.7, zero)
                + AT.where((k - 3.0).abs() < 0.5, zero + 0.3, zero)) / HARMONIC_PEAK
    is_ = lambda n: (waveform - n).abs() < 0.5   # noqa: E731
    weights = AT.where(is_(0.0), sine + zero * waveform,
              AT.where(is_(1.0), square + zero * waveform,
              AT.where(is_(2.0), triangle + zero * waveform,
              AT.where(is_(3.0), saw + zero * waveform, harmonic + zero * waveform))))
    # the band limit: a raised-cosine fade over the last TAPER of the band
    hz = k * f
    t = ((hz - (1.0 - TAPER) * nyquist) / (TAPER * nyquist)).clamp(min=0.0, max=1.0)
    gain = AT.where(hz < nyquist, 0.5 + 0.5 * (math.pi * t).cos(), zero * hz)
    wave = (weights * gain * (2.0 * math.pi * k * phase).sin()).sum(dim=1, keepdim=True)
    output = amplitude * (1.0 + am_depth * am_input) * wave
    sync = AT.where(phase < 0.5, sync_level, sync_level * 0.0)
    advanced = phase + f * dt
    return output, sync, advanced - advanced.floor()


ROW_SOURCE = '''
def tone_row(phase, frequency, waveform, amplitude, am_depth, am_input, fm_deviation, fm_input, sync_level, dt, k):
    f = (frequency + fm_deviation * fm_input).clamp(min=0.0)
    nyquist = 0.5 / dt
    odd = k % 2.0
    sine = (1.0 - (k - 1.0).abs()).clamp(min=0.0)
    square = odd * (1.2732395447351628 / k)
    saw = (0.6366197723675814 / k) * (1.0 - 2.0 * ((k + 1.0) % 2.0))
    triangle = odd * (1.0 - 2.0 * (((k - 1.0) * 0.5) % 2.0).floor()) * (0.8105694691387022 / (k * k))
    harmonic = ((1.0 - (k - 1.0).abs()).clamp(min=0.0) * 0.7 + (1.0 - (k - 3.0).abs()).clamp(min=0.0) * 0.3) * 1.40625
    pick0 = (1.0 - waveform.abs()).clamp(min=0.0)
    pick1 = (1.0 - (waveform - 1.0).abs()).clamp(min=0.0)
    pick2 = (1.0 - (waveform - 2.0).abs()).clamp(min=0.0)
    pick3 = (1.0 - (waveform - 3.0).abs()).clamp(min=0.0)
    pick4 = (1.0 - (waveform - 4.0).abs()).clamp(min=0.0)
    weights = pick0 * sine + pick1 * square + pick2 * triangle + pick3 * saw + pick4 * harmonic
    hz = k * f
    t = ((hz - 0.9 * nyquist) / (0.1 * nyquist)).clamp(min=0.0, max=1.0)
    gain = 0.5 + 0.5 * (3.141592653589793 * t).cos()
    wave = (weights * gain * (6.283185307179586 * k * phase).sin()).sum(dim=1)
    output = amplitude[:, 0] * (1.0 + am_depth[:, 0] * am_input[:, 0]) * wave
    sync = sync_level[:, 0] * (1.0 - (2.0 * phase[:, 0]).floor())
    advanced = phase[:, 0] + f[:, 0] * dt[:, 0]
    return output, sync, advanced - advanced.floor()
'''


#: the row's input columns, in the entry's order; each a [batch, 1] column but `k`, the [1, K] harmonic row
ROW_INPUTS = ("phase", "frequency", "waveform", "amplitude", "am_depth", "am_input", "fm_deviation", "fm_input",
              "sync_level", "dt", "k")
#: its outputs, each [batch]: the voltage, the sync square, and the phase carried to the next sample
ROW_OUTPUTS = ("output", "sync", "phase_next")
TENSOR_TYPE = "src.common.tensors.abstraction.AbstractTensor"


def row_request(batch, output_dir, *, harmonics=HARMONICS, turing_root=None, backend="llvm"):
    """Write the Nodus row-tool request for a `batch`-wide tone row -> the request's path.

    Shapes are fixed in the per-request contract (`program_abi` values), as the compiled nodal solver declares
    them: the batch is the machine's oscillator count, known when the machine is built. Compile with
    nodus/tools/turing_row_tool_compiler.py --request <path>."""
    import json
    from pathlib import Path

    import os

    import yaml
    turing_root = turing_root or os.environ.get("TURING_ROOT") or Path(__file__).resolve().parents[1] / "turing"
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    shapes = {name: ([1, harmonics] if name == "k" else [batch, 1]) for name in ROW_INPUTS}
    contract = yaml.safe_load((Path(turing_root) / "extraction_contracts" / "program_extraction.yaml").read_text())
    contract["program_abi"] = {"records": {}, "bindings": [], "values": [
        {"function": "tone_row", "parameter": n, "storage": "span", "dtype": "float64", "rank": 2,
         "shape": shapes[n], "python_type": TENSOR_TYPE} for n in ROW_INPUTS]}
    (out / "tone_row.contract.yaml").write_text(yaml.safe_dump(contract))
    columns = [{"name": n, "role": "input", "dtype": "f64", "shape": shapes[n]} for n in ROW_INPUTS]
    columns += [{"name": n, "role": "output", "dtype": "f64", "shape": [batch]} for n in ROW_OUTPUTS]
    request = {"source_text": ROW_SOURCE, "row_entry": "tone_row", "columns": columns, "backend": backend,
               "output_dir": str(out / "product"), "turing_root": str(turing_root),
               "extraction_contract": str(out / "tone_row.contract.yaml"), "allow_uncompiled": False}
    path = out / "tone_row.request.json"
    path.write_text(json.dumps(request, indent=1))
    return path
