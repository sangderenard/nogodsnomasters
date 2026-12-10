"""The tone generator: its own lab instrument, the panel of the scope page's tone."""
import re
from pathlib import Path

import pytest

import lab_instrument as lab
import tone_generator_parts as tone

PAGE = Path(__file__).resolve().parents[1] / "crt_scope_web" / "index.html"


def _doc():
    return tone.tone_generator().build_graph()


def test_each_channel_has_a_readout_wave_switch_coarse_fine_and_output():
    nodes = _doc()["nodes"]
    readouts = {n["readout"]["setting"]: n["readout"] for n in nodes if n.get("part_role") == "readout"}
    assert set(readouts) == {"freq0", "freq1"}
    assert all((r["integer_digits"], r["decimal_digits"], r["unit"]) == (5, 2, "Hz")
               for r in readouts.values())
    knobs = {n["control_role"]: n for n in nodes if n.get("part_role") == "control-knob"}
    assert set(knobs) == {f"{ch}_{r}" for ch in ("ch1", "ch2") for r in ("wave", "coarse", "fine")}
    for ch, freq, wave in (("ch1", "freq0", "wave0"), ("ch2", "freq1", "wave1")):
        assert knobs[f"{ch}_wave"]["setting"] == wave
        assert (knobs[f"{ch}_coarse"]["setting"], knobs[f"{ch}_fine"]["setting"]) == (freq, freq)
        assert (knobs[f"{ch}_coarse"]["control_step"], knobs[f"{ch}_fine"]["control_step"]) == (1.0, 0.01)
        assert knobs[f"{ch}_coarse"]["control_carry"] == "fine"
        assert knobs[f"{ch}_wave"]["pointer_angle_deg"] == pytest.approx(-0.5 * tone.WAVE_SWEEP_DEG)
    outputs = sorted(n["output_of"] for n in nodes if n.get("part_role") == "signal-output")
    assert outputs == ["ch1", "ch2"]


def test_the_wave_switch_offers_the_pages_waveforms_in_order():
    """The switch's positions are the page's WAVES, by the page's own names."""
    page = PAGE.read_text(encoding="utf-8")
    listed = re.findall(r'\["(\w+)", "[^"]+"\]', page[page.index("const WAVES"):].split(";", 1)[0])
    assert tuple(listed) == tone.WAVES


def test_it_is_a_lab_instrument_hull_with_one_margin_round_both_channels():
    nodes = _doc()["nodes"]
    hull = {n["hull"] for n in nodes if "hull" in n}
    assert {"bottom-pan", "front-panel", "wrapper", "back-panel", "control-bevel"} <= hull
    front = next(n for n in nodes if n.get("hull") == "front-panel")
    fasciae = sorted((n for n in nodes if n["identity"].endswith("_fascia")),
                     key=lambda n: n["reference_position"][0])
    inner = [h - lab.BORDER for h in front["loft_half_m"]]
    (ax, _, _), (bx, _, _) = (f["reference_position"] for f in fasciae)
    hx, hy = tone.FASCIA_HALF
    gaps = [(ax - hx) + inner[0], (bx - hx) - (ax + hx), inner[0] - (bx + hx),
            inner[1] - hy, inner[1] - hy]
    assert gaps == pytest.approx([tone.PANEL_MARGIN] * 5)


def test_every_control_and_output_keeps_its_label_region_clear():
    nodes = _doc()["nodes"]
    labelled = [n for n in nodes if n.get("label_region")]
    assert len(labelled) == 8
    solid = [n for n in nodes if n.get("part_role") in ("control-knob", "signal-output", "readout")]

    def rect(n):
        if n.get("part_role") == "control-knob":
            (x, y, _), r = n["reference_position"], lab.SCALE_RING[1]
            return x - r, y - r, x + r, y + r
        (x, y, _), (hx, hy, _) = n["reference_position"], n["body_half_extent_m"]
        return x - hx, y - hy, x + hx, y + hy

    for n in labelled:
        (cx, cy, _), (hx, hy) = n["label_region"]["center_m"], n["label_region"]["half_extent_m"]
        for other in solid:
            x0, y0, x1, y1 = rect(other)
            assert x1 <= cx - hx or x0 >= cx + hx or y1 <= cy - hy or y0 >= cy + hy, \
                (n["identity"], other["identity"])
