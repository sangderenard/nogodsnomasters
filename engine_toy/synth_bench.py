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
        PATCHES if analyser else [], cabled=cabled, extras=automation_cable)
    b.document["automation_link"] = {"from": "automator/automator.automation_out",
                                     "to": "osc (triple oscillator automation port)",
                                     "lane_1_channel": lane["channel"], "drives": lane["control"]}
    return b


def _dsub_mouth(doc, placement):
    """(mouth, outward axis, the panel connector's gender) of the automation port placed as `placement`."""
    node = next(n for n in doc["nodes"] if n.get("part_role") == "automation-port"
                and n["identity"].startswith(f"{placement}/"))
    return _panel_mouth(node)


def _panel_mouth(node):
    import numpy as np

    a = np.asarray(node["sheet_axis"], float)                 # from the mouth into the machine
    mouth = np.asarray(node["reference_position"], float) - a * float(node["sheet_half_length_m"])
    return mouth, -a, node["connector_gender"]


def automation_cable(doc):
    """The automator's AUTOMATION OUT to the oscillator's automation port: a DE-9 cable (cable_factory), its
    plugs the panels' opposite genders, run down behind the stack."""
    a, b = (next(n for n in doc["nodes"] if n.get("part_role") == "automation-port"
                 and n["identity"].startswith(f"{placement}/")) for placement in ("automator", "osc"))
    return [automation_link("automation_link", a, b, source="automator.automation_out", destination="osc.automation")]


def automation_link(name, sender, receiver, *, source=None, destination=None):
    """Mate a cable to the two fitted DE-9 sockets in their placed coordinates."""
    import numpy as np
    import cable_factory as cf
    from light_table_scene import Placement

    a_at, a_out, a_gender = _panel_mouth(sender)
    b_at, b_out, b_gender = _panel_mouth(receiver)
    other = {"male": "female", "female": "male"}
    behind = min(a_at[2], b_at[2]) - 0.08
    route = [a_at + a_out * 0.05, (a_at[0], a_at[1], behind), (b_at[0], b_at[1], behind), b_at + b_out * 0.05]
    cable = cf.build(cf.CableSpec(
        name, cf.Conductor(name, 24, "grey"),
        (cf.End("de9-plug", tuple(a_at), tuple(a_out), source or sender["identity"], gender=other[a_gender]),
         cf.End("de9-plug", tuple(b_at), tuple(b_out), destination or receiver["identity"], gender=other[b_gender])),
        route=[np.asarray(p, float) for p in route]))
    return Placement(name, cf.Harness(name, [cable]).machine("Automation link"), (0., 0., 0.))


SYNTH_BENCH_PARTS = {"synth-bench": bench, "synth-bench/uncabled": lambda: bench(cabled=False)}
