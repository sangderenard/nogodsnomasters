"""The synth bench: the automator, the triple oscillator and the FFT
analyser stacked on a bench (no rack), the oscillators' mix patched into the
analyser, the automator cabled to the oscillator's automation port.

This is the bench's assembly only (meshes, placements, cables). It runs as
Nodus tables (pcb_synth's boards and plan), never in Python.
"""
import automator_law
from crt_bench import stacked_bench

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


SYNTH_BENCH_PARTS = {"synth-bench": bench, "synth-bench/uncabled": lambda: bench(cabled=False)}
