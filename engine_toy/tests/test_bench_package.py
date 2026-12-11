"""The bench package: how a host runs every instrument's laws on a bench."""
import pytest

import bench_package
import crt_bench


@pytest.fixture(scope="module")
def package():
    return bench_package.bench_package(crt_bench.whole_bench(cabled=False))


def test_every_stage_runs_one_way_and_each_kind_compiles_once(package):
    runs = {(s["placement"], s["stage"]): s["run"] for s in package["steps"]}
    # state, or what reaches a socket, runs a sample at a time
    for key in [("scope", "crt_timebase"), ("scope", "crt_amplifiers"), ("raster", "raster_scan"),
                ("tone_ch1", "oscillator"), ("ab", "ab_switch"), ("sampler", "sampler"),
                ("speaker_left", "speaker")]:
        assert runs[key] == "sample", key
    # the beam's path only feeds the draw: once a frame
    assert runs[("scope", "crt_flight")] == "frame" and runs[("scope", "crt_spot")] == "frame"
    assert runs[("scope", "crt_texel")] == "texel"
    keys = [s["key"] for s in package["steps"]]
    assert keys.count("crt_tone_source.oscillator") == 2 and keys.count("crt_speaker.speaker") == 2


def test_sockets_carry_law_columns(package):
    sockets = package["sockets"]
    assert sockets["tone_ch1/tone-generator.output"] == {"placement": "tone_ch1", "column": "output", "flow": "out",
                                                          "canvas": "bench"}
    assert sockets["sampler/stereo-sampler.am_right_input"]["closure"] == "am_left"
    # the reference clock is no law's yet
    assert sockets["raster/raster-source.ref_output"]["column"] is None


def test_media_lookups_audio_and_screen(package):
    lookups = {(l["placement"], l["column"]): l for l in package["lookups"]}
    for k, w in enumerate(("r", "g", "b", "key")):
        assert lookups[("sampler", f"video_picture_{w}")]["media"] == "frame_store"
        assert lookups[("sampler", f"video_picture_{w}")]["channel"] == k
    assert not [l for l in package["lookups"] if l["placement"] == "raster"]
    assert lookups[("sampler", "left_sample")]["at"] == ["position_left"]
    assert package["media"]["sampler/sample"]["sets"] == {"length": "duration"}
    assert {a["channel"] for a in package["audio"]} == {"left", "right"}
    assert {"placement": "scope", "column": "signal_previous", "of": "signal"} in package["previous"]
    (screen,) = package["screens"]
    assert screen["placement"] == "scope" and package["frame"] == screen["samples"]
