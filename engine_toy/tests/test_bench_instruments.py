"""The A/B switch, the stereo sampler, the powered speaker and the scope's
preamp outputs: their laws, their panels, and the whole bench they make."""
import pytest

import bench_laws
import crt_ab_switch
import crt_bench
import crt_sampler
import crt_scope_board
import crt_speaker
import half_width_parts as half
import lab_instrument as lab
import speaker_parts as speaker
import tone_generator_parts as tone
from crt_law_kit import s


def _value(module, stage, column, **values):
    law = {str(eq.lhs): eq.rhs for eq in module.stage_laws()[stage]}
    return float(law[column].subs({s(k): v for k, v in values.items()}))


def test_ab_switch_passes_a_or_b():
    assert _value(crt_ab_switch, "ab_switch", "out_1", in_a_1=0.3, in_b_1=-0.7, select_1=0) == 0.3
    assert _value(crt_ab_switch, "ab_switch", "out_1", in_a_1=0.3, in_b_1=-0.7, select_1=1) == -0.7


def test_sampler_plays_loops_and_stops():
    v = dict(crt_sampler.PARAMS, dt=0.01, length=1.0, left_sample=0.8, position_left=0.995)
    assert _value(crt_sampler, "sampler", "left_next", **v) == 0.0
    v["play"] = 1.0
    assert _value(crt_sampler, "sampler", "left_next", **v) == pytest.approx(0.4)
    assert _value(crt_sampler, "sampler", "position_left_next", **v) == pytest.approx(0.005)
    assert _value(crt_sampler, "sampler", "position_left_next", **{**v, "length": 0.0}) == 0.0


def test_sampler_am_scales_and_fm_bends_each_channel():
    v = dict(crt_sampler.PARAMS, dt=0.01, length=10.0, play=1.0, right_sample=0.8)
    assert _value(crt_sampler, "sampler", "right_next", **{**v, "am_right": 0.5}) == pytest.approx(0.6)
    assert _value(crt_sampler, "sampler", "position_right_next", **{**v, "fm_right": 1.0}) == pytest.approx(0.015)
    assert _value(crt_sampler, "sampler", "position_right_next", **{**v, "fm_right": -4.0}) == 0.0


def test_sampler_right_inputs_are_normalled_to_left():
    import light_table_scene as lts
    import tone_generator_parts as tg
    graph = half.stereo_sampler().build_graph()
    closures = {n["carries"]: n["closure"] for n in graph["nodes"] if n.get("closure")}
    assert closures == {"am_right": "am_left", "fm_right": "fm_left"}
    # unpatched, R reads L; with L cabled, R reads the cable
    b = bench_laws.bench_laws(crt_bench.whole_bench(cabled=False))
    law = next(eqs for key, eqs in b["laws"].items() if key[0] == "sampler")
    free = {str(f) for eq in law for f in eq.rhs.free_symbols}
    assert "sampler__am_left" in free and "sampler__am_right" not in free
    patched = crt_bench.stacked_bench(
        "t", "t", "t", [("tone", tg.tone_generator()), ("sampler", half.stereo_sampler())],
        [("p", "tone/tone-generator.output.centre", "sampler/stereo-sampler.am_left_input.centre", 0.4)])
    law = next(eqs for key, eqs in bench_laws.bench_laws(patched)["laws"].items() if key[0] == "sampler")
    out = next(eq for eq in law if str(eq.lhs) == "sampler__right_next")
    assert "tone__output" in {str(f) for f in out.rhs.free_symbols}


def test_speaker_band_detectors_follow_their_bands():
    v = dict(crt_speaker.PARAMS, dt=1 / 48000, input=1.0)
    low = _value(crt_speaker, "speaker", "low_next", **v)
    assert 0 < low < 0.2
    assert _value(crt_speaker, "speaker", "tweeter_next", **v) == pytest.approx(1 - low)
    # the envelope holds a peak and decays with the release
    decayed = _value(crt_speaker, "speaker", "woofer_next", **{**v, "input": 0.0, "woofer": 1.0})
    assert decayed == pytest.approx(pytest.approx(2.718281828 ** (-v["dt"] / v["release"])))


def test_scope_preamp_outputs_follow_the_axes():
    common = dict(preamp_gain=0.05, signal=2.0, x_signal=-4.0, mode=1.0)
    assert _value(crt_scope_board, "crt_amplifiers", "y_preamp_out", **common, xy_mode=0) == pytest.approx(0.1)
    assert _value(crt_scope_board, "crt_amplifiers", "x_preamp_out", **common, xy_mode=1) == pytest.approx(-0.2)


def test_the_pair_fills_a_tone_generators_width():
    # each half a tone generator's front less 1 mm, 2 mm apart
    assert 2 * (2 * half.FRONT_HALF[0]) + 0.002 == pytest.approx(2 * tone.FRONT_HALF[0])
    for build in (half.ab_switch, half.stereo_sampler):
        graph = build().build_graph()
        assert any(n.get("law") for n in graph["nodes"])


def test_ab_switch_sockets_are_all_on_the_back():
    graph = half.ab_switch().build_graph()
    sockets = [n for n in graph["nodes"] if n.get("connector") == "BNC"]
    assert len(sockets) == 6 and all(n["reference_position"][2] < 0 for n in sockets)


def test_whole_bench_composes_every_instrument():
    b = bench_laws.bench_laws(crt_bench.whole_bench())
    assert set(b["instances"]) == {"receiver", "scope", "raster", "tone_ch1", "tone_ch2", "ab", "sampler",
                                   "speaker_left", "speaker_right", "power_strip"}
    assert b["missing"] == []
    joins = {(c["from"], c["to"]) for c in b["cables"]}
    assert ("sampler__left", "receiver__audio_1_left") in joins and ("receiver__rec_left", "ab__in_b_1") in joins
    for w in ("r", "g", "b", "key"):
        assert (f"sampler__video_{w}", f"receiver__video_1_{w}") in joins
    for c in ("r", "g", "b"):
        assert (f"receiver__video_output_{c}", f"raster__raster_video_{c}") in joins
    delayed = {(c["from"], c["to"]): c.get("delay_frames") for c in b["cables"]}
    assert delayed[("scope__x_preamp_out", "receiver__monitor_in_left")] == 1
    assert delayed[("scope__y_preamp_out", "receiver__monitor_in_right")] == 1
    assert ("ab__out_2", "raster__raster_y_input") in joins and ("receiver__speaker_left", "speaker_left__input") in joins
    order = b["stages"]
    assert ("receiver", "incandescent_law", "lamp") in order
    signal = [placement for placement, module, _stage in order
              if module not in ("incandescent_law", "mains_inlet_law", "power_strip_law")]
    assert signal.index("sampler") < signal.index("receiver") < signal.index("ab") < signal.index("raster")
    assert signal.index("raster") < signal.index("scope")


def test_the_whole_bench_is_racked_with_a_bookshelf_speaker_each_side():
    doc = crt_bench.whole_bench(cabled=False).build_graph()
    fronts = {n["placement"]: (n["reference_position"][1] - n["body_half_extent_m"][1],
                               n["reference_position"][1] + n["body_half_extent_m"][1],
                               n["reference_position"][0])
              for n in doc["nodes"] if n.get("hull") == "front-panel"}
    racked = [n for n in doc["nodes"] if n.get("hull") == "front-panel" and n.get("rack")]
    assert {n["placement"] for n in racked} == {"receiver", "scope", "raster", "tone_ch1", "tone_ch2", "ab", "sampler"}
    least = speaker.speaker_cabinet("left").build_graph()
    least_front = next(n for n in least["nodes"] if n.get("hull") == "front-panel")
    for side, sign in (("speaker_left", -1), ("speaker_right", 1)):
        lo, hi, x = fronts[side]
        assert hi - lo == pytest.approx(2 * least_front["body_half_extent_m"][1])
        assert hi < max(h for p, (_l, h, _x) in fronts.items() if not p.startswith("speaker"))
        assert sign * x > abs(fronts["scope"][2]) + 0.2


def test_a_speaker_is_as_tall_as_its_baffle_needs_or_taller():
    def front(m):
        return next(n for n in m.build_graph()["nodes"] if n.get("hull") == "front-panel")

    def driver_y(m, band):
        return next(n for n in m.build_graph()["nodes"] if n["identity"].endswith(f".{band}"))["reference_position"][1]

    least = speaker.speaker_cabinet("left")
    height = lab.FOOT_HEIGHT + 2 * front(least)["body_half_extent_m"][1]
    taller = speaker.speaker_cabinet("left", height + 0.1)
    assert 2 * front(taller)["body_half_extent_m"][1] == pytest.approx(height + 0.1 - lab.FOOT_HEIGHT)
    assert driver_y(least, "woofer") < driver_y(least, "tweeter")
    assert driver_y(taller, "tweeter") > driver_y(least, "tweeter")
    with pytest.raises(ValueError):
        speaker.speaker_cabinet("left", height - 0.05)


def test_the_av_sampler_drive_loads_sound_picture_and_video():
    import half_width_parts
    import machine_obj
    from studio_parts import studio_part
    regions = machine_obj.part_regions(studio_part("stereo-sampler", half_width_parts.stereo_sampler()))
    (drive,) = [r for r in regions if r["role"] == "media"]
    assert drive["setting"] == "sample" and drive["picture"] == "frame_store"
    assert set(drive["accepts"]) == {"audio", "image", "video"}
    outs = {r["carries"] for r in regions if r["role"] == "connector" and r["flow"] == "out"}
    assert {"video_r", "video_g", "video_b", "video_key", "left", "right"} <= outs
