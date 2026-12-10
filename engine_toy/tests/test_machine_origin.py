"""A machine's origin (machine_origin.write_origin, turing machine_product):
written from the machine alone; the web runtime manifest the origin gives is
the one bench_package gives from the machine."""
import io
import json

from PIL import Image

import bench_package
import crt_bench
import machine_origin
from src.compiler.machine_product import canvas_processes, law_equations, load_machine_origin
from src.compiler.machine_web_target import runtime_package


def _views():
    buf = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buf, "JPEG")
    return [{"name": "front", "width": 8, "height": 8, "image": buf.getvalue(), "regions": []}]


def test_whole_bench_origin(tmp_path):
    machine = crt_bench.whole_bench()
    machine_origin.write_origin(machine, tmp_path, _views())
    record = load_machine_origin(tmp_path)
    expected = bench_package.bench_package(machine)
    got = runtime_package(record)
    for key in ("instances", "frame", "columns", "sockets", "lookups", "previous", "audio", "displays",
                "shared_values"):
        assert got[key] == expected[key], key
    # which laws each process runs, in order, is the canvas's
    processes = canvas_processes(tmp_path, record)
    assert processes == {p: [s["key"] for s in expected["steps"] if s["placement"] == p]
                         for p in expected["instances"]}
    assert "steps" not in got
    strip = lambda media: {n: {k: v for k, v in m.items() if k != "start"} for n, m in media.items()}
    assert strip(got["media"]) == strip(expected["media"])
    assert [s["placement"] for s in got["screens"]] == [s["placement"] for s in expected["screens"]]
    # every stage's law reads back as the module's own equations
    import importlib
    for kind, contract in record["kinds"].items():
        for stage in contract["stages"]:
            module, name = stage["stage"].rsplit(".", 1)
            assert law_equations(tmp_path, record, kind, stage["stage"]) == tuple(
                importlib.import_module(module).stage_laws()[name]), stage["stage"]
    # texel stages carry their batch rows; the screen carries its web draw
    scope = record["kinds"]["crt-oscilloscope"]
    assert {s["stage"]: s.get("batch") for s in scope["stages"] if s["run"] == "texel"}
    assert "web" in scope["screen"]["draw"]
