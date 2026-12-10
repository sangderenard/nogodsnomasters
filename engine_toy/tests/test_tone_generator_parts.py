"""The tone generator: its own lab instrument, the panel of the scope page's tone."""
import re
from pathlib import Path

import pytest

import lab_instrument as lab
import tone_generator_parts as tone

PAGE = Path(__file__).resolve().parents[1] / "crt_scope_web" / "index.html"


def _doc():
    return tone.tone_generator().build_graph()


def test_one_row_readout_wave_coarse_fine_output():
    nodes = _doc()["nodes"]
    (readout,) = [n for n in nodes if n.get("part_role") == "readout"]
    assert readout["readout"]["setting"] == "frequency"
    assert (readout["readout"]["integer_digits"], readout["readout"]["decimal_digits"],
            readout["readout"]["unit"]) == (5, 2, "Hz")
    knobs = {n["control_role"]: n for n in nodes if n.get("part_role") == "control-knob"}
    assert set(knobs) == {"wave", "coarse", "fine", "am_depth", "fm_deviation"}
    assert knobs["wave"]["setting"] == "waveform"
    assert knobs["coarse"]["setting"] == knobs["fine"]["setting"] == "frequency"
    assert (knobs["coarse"]["control_step"], knobs["fine"]["control_step"]) == (1.0, 0.01)
    assert (knobs["coarse"]["control_carry"], knobs["fine"]["control_carry"]) == ("fine", "coarse")
    assert knobs["wave"]["pointer_angle_deg"] == pytest.approx(-0.5 * tone.WAVE_SWEEP_DEG)
    sockets = {n["control_label"]: n for n in nodes if n.get("connector")}
    assert {k: (v["connector"], v.get("carries"), v.get("connector_flow")) for k, v in sockets.items()} == {
        "OUTPUT": ("BNC", "output", "out"), "SYNC": ("BNC", "sync", "out"),
        "AM IN": ("BNC", "am_input", "in"), "FM IN": ("BNC", "fm_input", "in"),
        "GND": ("binding-post", "ground", None), "REF IN 10 MHz": ("BNC", "ref", "in"),
        "REF OUT 10 MHz": ("BNC", "ref", "out"), "MAINS": ("IEC-60320-C14", None, None)}
    for back in ("REF IN 10 MHz", "REF OUT 10 MHz", "MAINS"):
        assert sockets[back]["reference_position"][2] < -tone.DEPTH
    # one row, left to right: readout, wave, coarse, fine, AM, FM, AM IN, FM IN,
    # output, sync, ground; one centre line
    row = [readout, knobs["wave"], knobs["coarse"], knobs["fine"], knobs["am_depth"],
           knobs["fm_deviation"], sockets["AM IN"], sockets["FM IN"], sockets["OUTPUT"],
           sockets["SYNC"], sockets["GND"]]
    xs = [n["reference_position"][0] for n in row]
    assert xs == sorted(xs)
    assert {round(n["reference_position"][1], 9) for n in row} == {round(tone.ROW_Y, 9)}


def test_the_wave_switch_offers_the_pages_waveforms_in_order():
    """The switch's positions are the page's WAVES, by the page's own names."""
    page = PAGE.read_text(encoding="utf-8")
    listed = re.findall(r'\["(\w+)", "[^"]+"\]', page[page.index("const WAVES"):].split(";", 1)[0])
    assert tuple(listed) == tone.WAVES


def test_it_is_a_lab_instrument_hull_with_one_margin_round_its_row():
    nodes = _doc()["nodes"]
    hull = {n["hull"] for n in nodes if "hull" in n}
    assert {"bottom-pan", "front-panel", "wrapper", "back-panel", "control-bevel"} <= hull
    front = next(n for n in nodes if n.get("hull") == "front-panel")
    fascia = next(n for n in nodes if n["identity"].endswith(".fascia"))
    inner = [h - lab.BORDER for h in front["loft_half_m"]]
    (fx, fy, _), (cx, cy) = fascia["reference_position"], (0.0, front["reference_position"][1])
    hx, hy = tone.FASCIA_HALF
    gaps = [(fx - hx) - (cx - inner[0]), (cx + inner[0]) - (fx + hx),
            (cy + inner[1]) - (fy + hy), (fy - hy) - (cy - inner[1])]
    assert gaps == pytest.approx([tone.PANEL_MARGIN] * 4)


def test_every_control_and_output_keeps_its_label_region_clear():
    nodes = _doc()["nodes"]
    labelled = [n for n in nodes if n.get("label_region")]
    assert len(labelled) == 10
    solid = [n for n in nodes if n.get("part_role") in ("control-knob", "bnc-jack", "ground-post",
                                                         "readout")]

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
