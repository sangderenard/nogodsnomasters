"""The generic DC supply: its panel on the machine-page contract, nothing on it overlapping, and a channel
as the light table's bench supply (the drive law takes its volts and output switch)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import dc_supply_parts as dc  # noqa: E402

FRONT_ROLES = ("control-knob", "control-scale", "binding-post", "button-bezel", "indicator", "display-digit",
               "display-window")


def _overlap(a, b):
    ca, cb = np.asarray(a["reference_position"]), np.asarray(b["reference_position"])
    ha, hb = np.asarray(a["body_half_extent_m"]), np.asarray(b["body_half_extent_m"])
    return bool(np.all(np.abs(ca[:2] - cb[:2]) < ha[:2] + hb[:2] - 1e-4))


def test_every_form_builds_and_its_controls_are_on_the_page_contract():
    import machine_obj
    for key, build in dc.DC_SUPPLY_PARTS.items():
        machine = build()
        import studio_parts
        doc = machine.build_graph()
        regions = machine_obj.part_regions(studio_parts.studio_part(key, machine))
        controls = [r for r in regions if r["role"] == "control"]
        k = doc.get("dc_channels") or machine.attributes["dc_channels"]
        channel_controls = [r for r in controls if r["id"].split(".", 1)[1].split("_", 1)[-1].startswith("ch")
                            or ".button_ch" in r["id"] or ".knob_ch" in r["id"]]
        assert len(channel_controls) == 3 * k and all(r.get("setting") for r in channel_controls), key
        front = [n for n in doc["nodes"] if n.get("part_role") in FRONT_ROLES
                 and n.get("part_role") not in ("display-window",)]
        groups = {}
        for n in front:   # a knob sits in its own scale ring; a digit sits in its window: compare across groups
            g = n["identity"].replace("scale_", "knob_").replace("pointer_", "knob_").replace("bezel_", "button_")\
                .replace("lamp_", "button_")
            groups[n["identity"]] = g.rsplit("_digit_", 1)[0]
        clash = [(a["identity"], b["identity"]) for i, a in enumerate(front) for b in front[i + 1:]
                 if groups[a["identity"]] != groups[b["identity"]] and _overlap(a, b)
                 and not ({a["part_role"], b["part_role"]} <= {"display-digit"})]
        assert not clash, (key, clash[:4])


def test_a_channel_feeds_the_light_table_drive():
    import light_table_drive_law as drive
    import light_table_parts as ltp
    import light_table_scene as lts
    supply = dc.dc_supply(channels=2, volts=(5.0, 12.0), rack=False, feed=1)
    doc = lts.compose_programmed_lasers([lts.Placement("supply", supply, (-0.5, 1, 0)),
                                         lts.Placement("programmer", ltp.stage_programmer(), (0.5, 1, 0)),
                                         lts.Placement("green", ltp.laser_module(), (0, 1, 1))],
                                        {0: "green"}, floor_y_m=0)
    params = lts.wire_drive(doc, {0: 1.0})["law"]["parameters"]
    assert params["supply_v"] == 5.0 and params["output_enabled"] == 1.0
    _currents, gains = lts.programmed_steady_gains(doc, {0: 1.0})
    assert 0.9 < gains[0] <= 1.0
    assert drive.CHANNELS >= 1


def test_a_bench_with_the_fft_analyser_places_its_nodus_row():
    """The analyser's board is a Nodus row (nodus.fftfree), not a SymPy law: the bench takes it as that row."""
    import bench_laws
    import crt_bench
    import lcd_display
    rack = crt_bench.racked_bench("fft-test", "FFT test", "x", 4, [[("fft", lcd_display.fft_analyser())]], [],
                                  cabled=False)
    laws = bench_laws.bench_laws(rack)
    (row,) = laws["nodus_rows"]
    assert row["row"] == "nodus.fftfree" and row["parameters"]["fft_size"] == 2048.0
    assert not [s for s in laws["stages"] if s[1] == "fft_spectrogram"]
