"""The synth bench: the automator, the triple oscillator and the FFT
analyser stacked on a bench (no rack), the oscillators' mix patched into the
analyser, the automator cabled to the oscillator's automation port.

`run()` plays it: the three tone cells stepped by their own law
(crt_tone_source, sample by sample), oscillator 3's COARSE knob driven by
the automator (lane 1 on that knob's channel, its CV a slow up-and-down
ramp) through the knob's motorised pot, which slews at SERVO_RATE; the
matrix's mix 1 into the analyser's spectrogram (fft_spectrogram: the
fftfree row's reference), one screen column per analysis frame.

What is this run's own, not yet a law of the machines:
  * the matrix mix is a plain weighted sum (its gains and level below);
  * a servo'd COARSE knob reads its travel 0..1 as 2^(6 v) times 55 Hz
    (55 Hz .. 3.52 kHz), the channel's span for this demo;
  * the servo is a slew, SERVO_RATE of its travel a second, after the
    automator lane's own slew (its law; the rear SLEW trimmer, `slew`).
"""
import numpy as np
import sympy as sp

import automator_law
import crt_tone_source as tone_law
import fft_spectrogram as fs
from crt_bench import stacked_bench

SERVO_RATE = 1.5                      # travel per second, a motorised pot's
COARSE_SPAN = (55.0, 6.0)             # 55 Hz times 2^(6 v)
PATCHES = [("mix_to_fft", "osc/matrix/matrix-cell.output_1.centre",
            "fft/fft-analyser.input.centre", 0.35)]


def bench(cabled=True, analyser=True):
    import automator_parts
    import lcd_display
    import synth_rack_parts
    osc = synth_rack_parts.triple_oscillator(frequencies=(110.0, 165.0, 55.0), rack=False)
    lane = next(c for c in osc.document["automation_channels"] if c["control"] == "osc_3/knob_coarse")
    auto = automator_parts.automator(channels=[lane["channel"]] + [0] * (automator_law.LANES - 1), rack=False)
    b = stacked_bench(
        "synth-bench", "Synth bench",
        "The automator, the triple oscillator and the FFT analyser on a bench: the mix into "
        "the analyser, automator lane 1 sweeping oscillator 3's COARSE knob.",
        [("automator", auto), ("osc", osc)] + ([("fft", lcd_display.fft_analyser(rack=False))] if analyser else []),
        PATCHES if analyser else [], cabled=cabled)
    b.document["automation_link"] = {"from": "automator/automator.automation_out",
                                     "to": "osc (triple oscillator automation port)",
                                     "lane_1_channel": lane["channel"], "drives": lane["control"]}
    return b


def _oscillators():
    """The three tone laws, lambdified over arrays (one entry per oscillator)."""
    law, stages = tone_law.tone_law()
    eqs = law.stage_laws(stages)["oscillator"]
    names = ["phase", "frequency", "waveform", "amplitude", "sync_level", "am_input", "am_depth",
             "fm_input", "fm_deviation", "dt"]
    syms = [sp.Symbol(n) for n in names]
    out = {str(e.lhs): sp.lambdify(syms, e.rhs, "numpy") for e in eqs}
    return names, out


def run(seconds=8.0, rate=16000.0, size=1024, overlap=0.75, cols=64, rows=64,
        waves=(1, 4, 3), freqs=(110.0, 165.0, None), gains=(0.30, 0.30, 0.40), level=1.0,
        slew=0.75):
    """Play the bench: (the mix signal, every analysis frame's magnitudes,
    the knob's travel and frequency per sample, the 64x64 screen)."""
    names, f = _oscillators()
    n = int(seconds * rate)
    t = np.arange(n) / rate
    # automator lane 1: CV a triangle, -5 V .. +5 V and back over the run
    cv = 5.0 * (1.0 - 2.0 * np.abs(2.0 * (t / seconds) - 1.0))
    # the lane's law: target from the CV, value slewed by the rear SLEW trimmer
    eqs = {str(e.lhs): e.rhs for e in automator_law.stage_laws()["lanes"]}
    syms = [sp.Symbol(f"lane_1_{x}") for x in ("offset", "depth", "cv", "value", "slew_setting")] + [sp.Symbol("dt")]
    step_lane = sp.lambdify(syms, eqs["lane_1_value_next"], "math")
    value = 0.5 + 0.5 * cv[0] / 5.0
    lane_value = np.empty(n)
    for k in range(n):
        value = step_lane(0.5, 1.0, cv[k], value, slew, 1.0 / rate)
        lane_value[k] = value
    travel = np.empty(n)
    v = lane_value[0]
    step = SERVO_RATE / rate
    for k in range(n):                          # the motorised pot follows the lane's value
        v += min(max(lane_value[k] - v, -step), step)
        travel[k] = v
    coarse = COARSE_SPAN[0] * 2.0 ** (COARSE_SPAN[1] * travel)
    phase = np.zeros(3)
    wave = np.asarray(waves, float)
    amp, zeros, ones = np.full(3, 0.5), np.zeros(3), np.ones(3)
    out = np.empty((n, 3))
    for k in range(n):
        freq = np.array([freqs[0], freqs[1], coarse[k]])
        args = dict(phase=phase, frequency=freq, waveform=wave, amplitude=amp, sync_level=ones,
                    am_input=zeros, am_depth=ones, fm_input=zeros, fm_deviation=zeros, dt=1.0 / rate)
        a = [args[x] for x in names]
        out[k] = f["output_next"](*a)
        phase = f["phase_next"](*a)
    mix = level * out @ np.asarray(gains)
    spectra = [fs.analyse(fr, "hann") for fr in fs.frames(mix, size, overlap)]
    screen = fs.SpectrogramScreen(cols, rows, rate)
    pick = np.linspace(0, len(spectra) - 1, cols).round().astype(int)
    for k in pick:
        screen.push(spectra[k])
    return mix, spectra, travel, coarse, screen


SYNTH_BENCH_PARTS = {"synth-bench": bench, "synth-bench/uncabled": lambda: bench(cabled=False)}
