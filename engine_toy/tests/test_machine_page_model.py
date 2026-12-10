import crt_bench
import machine_page_model
import tone_generator_parts


def test_full_bench_model_names_instances_settings_and_cables():
    model = machine_page_model.bench_page_model(crt_bench.full_bench())
    assert model["instances"] == {"scope": {"kind": "crt-oscilloscope"}, "raster": {"kind": "raster-source"},
                                  "tone_ch1": {"kind": "tone-generator"}, "tone_ch2": {"kind": "tone-generator"}}
    assert model["settings"]["tone_ch1/frequency"] == 440.0 and "tone_ch2/waveform" in model["settings"]
    assert model["settings"]["raster/frame_store"] is None and "scope/x_gain" in model["settings"]
    ends = {(c["from"], c["to"]) for c in model["cables"]}
    assert ("tone_ch1/tone-generator.output", "raster/raster-source.x_input") in ends
    assert len(model["cables"]) == len(crt_bench.FULL_PATCHES)


def test_every_control_names_a_setting_the_model_has():
    model = machine_page_model.bench_page_model(crt_bench.full_bench())
    for doc in (tone_generator_parts.tone_generator().build_graph(),):
        for n in doc["nodes"]:
            name = n.get("setting") or n.get("law_column")
            if n.get("control_role") and name:
                assert f"tone_ch1/{name}" in model["settings"], name


def test_uncabled_bench_is_the_stack_alone():
    graph = crt_bench.full_bench(cabled=False).build_graph()
    assert not [e for e in graph["edges"] if e.get("connects")]
    assert {n.get("placement") for n in graph["nodes"] if n.get("hull") == "front-panel"} == {"scope", "raster", "tone_ch1", "tone_ch2"}
