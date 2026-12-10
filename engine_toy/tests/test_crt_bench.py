"""The CRT bench: two generators stacked flush on the scope, patched in."""
import pytest

import crt_bench
import lab_instrument as lab
import machine_obj
from studio_parts import studio_part


@pytest.fixture(scope="module")
def doc():
    return crt_bench.crt_bench().build_graph()


def _fronts(doc):
    return {n["placement"]: n for n in doc["nodes"] if n.get("hull") == "front-panel"}


def test_each_generator_stands_on_the_one_below_flush_at_the_front(doc):
    fronts = _fronts(doc)
    assert set(fronts) == {"scope", "tone_ch1", "tone_ch2"}
    z = {k: v["reference_position"][2] for k, v in fronts.items()}
    assert z["tone_ch1"] == pytest.approx(z["scope"]) and z["tone_ch2"] == pytest.approx(z["scope"])
    seats = {p["identity"].split("/")[0]: p["position"][1] for n in doc["nodes"]
             for p in n.get("ports", ()) if p.get("port_role") == "instrument-seat"}
    stands = {p["identity"].split("/")[0]: p["position"][1] for n in doc["nodes"]
              for p in n.get("ports", ()) if p.get("port_role") == "ground-anchor"
              and n.get("hull") == "bottom-pan"}
    assert stands["tone_ch1"] == pytest.approx(seats["scope"])
    assert stands["tone_ch2"] == pytest.approx(seats["tone_ch1"])
    assert stands["scope"] == pytest.approx(0.0)


def test_the_patches_land_on_their_sockets(doc):
    ports = {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}
    runs = {e["identity"].split("/")[0]: e for e in doc["edges"] if e.get("connects")}
    assert set(runs) == {name for name, *_ in crt_bench.PATCHES}
    for name, a, b, _slack in crt_bench.PATCHES:
        assert runs[name]["connects"] == [a, b]
        assert ports[a]["port_role"] == ports[b]["port_role"] == "bnc-centre"
        assert min(p[1] for p in runs[name]["waypoints"]) >= 0.0


def test_a_page_tells_the_two_generators_apart_by_placement():
    entry = studio_part("crt-bench", crt_bench.crt_bench())
    readouts = [r for r in machine_obj.part_regions(entry) if r["role"] == "readout"]
    assert sorted(r["id"].split("/")[0] for r in readouts) == ["tone_ch1", "tone_ch2"]
    assert {r["setting"] for r in readouts} == {"frequency"}


def test_the_full_bench_chains_the_tones_through_the_raster_source_into_the_scope():
    doc = crt_bench.full_bench().build_graph()
    assert {n["placement"] for n in doc["nodes"] if n.get("hull") == "front-panel"} == {
        "scope", "raster", "tone_ch1", "tone_ch2"}
    ports = {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}
    runs = {e["identity"].split("/")[0]: e["connects"] for e in doc["edges"] if e.get("connects")}
    assert runs == {name: [a, b] for name, a, b, _s in crt_bench.FULL_PATCHES}
    flows = {n["identity"]: n.get("connector_flow") for n in doc["nodes"]}
    for a, b in runs.values():          # every cable runs from an output to an input
        assert (flows[ports[a]["part"]], flows[ports[b]["part"]]) in (("out", "in"),)
