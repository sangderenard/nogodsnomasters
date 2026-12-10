import crt_bench
import machine_page_model
import tone_generator_parts


def test_full_bench_model_names_instances_settings_and_cables():
    model = machine_page_model.bench_page_model(crt_bench.full_bench())
    assert model["instances"] == {"scope": {"kind": "crt-oscilloscope"}, "raster": {"kind": "raster-source"},
                                  "tone_ch1": {"kind": "tone-generator"}, "tone_ch2": {"kind": "tone-generator"}}
    assert model["settings"]["tone_ch1/frequency"] == 440.0 and "tone_ch2/waveform" in model["settings"]
    assert model["settings"]["raster/frame_store"] is None and "scope/x_gain" in model["settings"]
    assert model["laws"]["missing"] == [] and len(model["laws"]["joins"]) == 6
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


def test_full_bench_laws_compose_through_its_cables():
    import bench_laws
    b = bench_laws.bench_laws(crt_bench.full_bench())
    assert b["missing"] == []
    joins = {(c["from"], c["to"]) for c in b["cables"]}
    assert ("tone_ch1__output", "raster__raster_x_input") in joins
    assert ("raster__raster_z", "scope__z_axis") in joins and ("raster__raster_sync", "scope__ext_trigger") in joins
    assert sorted(u["carries"][0] for u in b["unmodelled"]) == ["ref", "ref"]
    order = [s[0] for s in b["stages"]]
    assert order.index("tone_ch1") < order.index("raster") < order.index("scope")
    # the reader reads the writer's column: the raster's X input is the generator's output
    scan = next(eqs for key, eqs in b["laws"].items() if key[0] == "raster")
    free = {str(f) for eq in scan for f in eq.rhs.free_symbols}
    assert "tone_ch1__output" in free and "raster__raster_x_input" not in free
    assert b["rows"][("scope", "crt_screen", "crt_texel")] == "texel"


def test_two_generators_are_independent():
    import bench_laws
    b = bench_laws.bench_laws(crt_bench.full_bench())
    lhs = {str(eq.lhs) for key, eqs in b["laws"].items() if key[1] == "crt_tone_source" for eq in eqs}
    assert {"tone_ch1__output_next", "tone_ch2__output_next"} <= lhs
