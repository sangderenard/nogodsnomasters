"""The bench's KPN as a Nodus CANVAS V4 document (bench_canvas)."""
import pytest

import bench_canvas
import bench_package
import crt_bench
import machine_page_model
from src.compiler.nodus_canvas_kpn import ORIGIN_PLUGIN, ROW_TOOL, parse_canvas, serialize_canvas


@pytest.fixture(scope="module")
def bench():
    m = crt_bench.crt_bench()
    pkg = bench_package.bench_package(m)
    cables = machine_page_model.bench_page_model(m)["cables"]
    text, contacts, modules = bench_canvas.bench_canvas(pkg, cables)
    assert modules == list(pkg["instances"])
    return pkg, cables, text, contacts


def test_canvas_round_trips_through_the_bridge(bench):
    _pkg, _cables, text, _contacts = bench
    assert serialize_canvas(parse_canvas(text)) == text


def test_a_module_per_instrument_its_rows_its_laws_in_order(bench):
    pkg, _cables, text, _contacts = bench
    doc = parse_canvas(text)
    assert len(doc.modules) == len(pkg["instances"])
    for module, placement in zip(doc.modules, pkg["instances"]):
        tools = [r for r in module.rows if r.kind == ROW_TOOL]
        # the signal laws only: the rack's power runs on a canvas of its own
        laws = [s["key"] for s in pkg["steps"] if s["placement"] == placement and s["canvas"] == "bench"]
        assert [(r.tool_origin, r.plugin_id) for r in tools] == [
            (ORIGIN_PLUGIN, f"{bench_canvas.LAW_ROW}{key}") for key in laws]
        assert len(module.rows) == module.in_count + len(laws) + module.out_count


def test_an_edge_per_law_cable_from_an_output_contact_to_an_input(bench):
    pkg, cables, text, contacts = bench
    doc = parse_canvas(text)
    ported = [c for c in cables if c["from"] in contacts and c["to"] in contacts]
    assert ported and len(doc.edges) == len(ported)
    # every cable on the bench but a ground lead is an edge, port to port
    assert {(c["from"], c["to"]) for c in cables} - {(c["from"], c["to"]) for c in ported} \
        == {(c["from"], c["to"]) for c in cables
            if c["from"] not in pkg["sockets"] or c["to"] not in pkg["sockets"]}
    for e in doc.edges:
        assert e.a_contact >= doc.modules[e.a_module].in_count
        assert e.b_contact < doc.modules[e.b_module].in_count
    typed = {(e.a_module, e.a_contact): e.type_id for e in doc.edges}
    for ident, (m, c) in contacts.items():
        if (m, c) in typed:
            assert typed[(m, c)] == (2 if pkg["sockets"][ident]["column"] else 0)
    assert any(e.type_id == 0 for e in doc.edges)   # the reference cables, untyped
    for ident, (m, c) in contacts.items():
        flow = pkg["sockets"][ident]["flow"]
        assert (c >= doc.modules[m].in_count) == (flow == "out")


def test_a_cable_joining_two_inputs_is_refused(bench):
    pkg, _cables, _text, contacts = bench
    ins = [i for i in contacts if pkg["sockets"][i]["flow"] == "in"]
    with pytest.raises(ValueError, match="joins two in"):
        bench_canvas.bench_canvas(pkg, [{"from": ins[0], "to": ins[1]}])
