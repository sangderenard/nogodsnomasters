"""Real SymPy -> Turing -> Nodus post component and demand table proof."""

import math
import os
from pathlib import Path
import struct
import sys

import pytest


def test_pot_law_and_two_placed_post_tables(tmp_path, monkeypatch):
    engine_dir = Path(__file__).resolve().parents[1]
    workspace = engine_dir.parent
    nodus_root = Path("C:/dev/Powershell/nodus")
    turing_root = Path("C:/dev/Powershell/turing")
    if not (nodus_root / "build/Release/nodus_headless.dll").is_file():
        pytest.skip("Nodus headless native library is not built")
    monkeypatch.syspath_prepend(str(engine_dir))
    monkeypatch.syspath_prepend(str(nodus_root))
    monkeypatch.syspath_prepend(str(turing_root))
    from nodus_graph import Graph, pack_tensor_handle, unpack_tensor_handle
    from post_electrical_laws import component_laws
    from post_nodus_canvas import StudioPostCanvas, compile_pot_row
    from src.compiler.symbolic_equation_compiler import compile_sympy_equations

    law = component_laws()[0]
    compiled = compile_sympy_equations([law.equation], name="post_pot_law")
    assert compiled.function is not None
    graph = Graph()
    loaded = ""
    handles = []
    try:
        definition, loaded, _report = compile_pot_row(
            graph, tmp_path, nodus_root=nodus_root, turing_root=turing_root)
        canvas = StudioPostCanvas(definition, graph=graph)
        first = canvas.add_post("post-a")
        second = canvas.add_post("post-b")
        assert first.index != second.index
        assert canvas.add_post("post-a") is first
        assert first.stable_id != second.stable_id
        inputs = dict(zip(law.inputs, (5.0, 0.5, 10_000.0, 1_000_000.0, 0.1)))
        inputs_b = {**inputs, "pot_fraction": 0.8}
        for name, values in (("post-a", inputs), ("post-b", inputs_b)):
            for key, value in values.items():
                handle = graph.create_tensor(2, (1,), struct.pack("=d", value))
                handles.append(handle)
                assert graph.push_bytes(f"{name}/{key}", pack_tensor_handle(handle)).accepted
        canvas.step(0.01)
        readings = []
        for name in ("post-a", "post-b"):
            packet = graph.pull_bytes(f"{name}/{law.output}", 8)
            assert packet is not None
            output = unpack_tensor_handle(packet)
            handles.append(output)
            readings.append(struct.unpack("=d", graph.read_tensor(output))[0])
        expected = [float(law.equation.rhs.subs(dict(zip(
            [next(s for s in law.equation.rhs.free_symbols if str(s) == key)
             for key in law.inputs], values.values()))))
                    for values in (inputs, inputs_b)]
        assert all(math.isclose(a, b, rel_tol=1e-10) for a, b in zip(readings, expected))
        assert readings[0] < readings[1]
    finally:
        for handle in reversed(handles):
            graph.destroy_tensor(handle)
        graph.close()
        if loaded:
            graph.unload_plugin(loaded)


def test_assignable_post_tracks_and_reports_error(tmp_path, monkeypatch):
    engine_dir = Path(__file__).resolve().parents[1]
    nodus_root = Path("C:/dev/Powershell/nodus")
    turing_root = Path("C:/dev/Powershell/turing")
    if not (nodus_root / "build/Release/nodus_headless.dll").is_file():
        pytest.skip("Nodus headless native library is not built")
    for path in (engine_dir, nodus_root, turing_root):
        monkeypatch.syspath_prepend(str(path))
    # MachineSim loads Turing's tensor runtime; do it before native row builds.
    from light_table_parts import post_mount
    assert post_mount().identity == "post-mount"
    from nodus_graph import Graph
    from post_nodus_canvas import (StudioPostCircuitCanvas, compile_post_circuit,
                                   load_post_circuit)

    graph = Graph()
    loaded_ids = ()
    try:
        prebuilt = os.environ.get("POST_CIRCUIT_PREBUILT_ROOT")
        definitions, loaded_ids = (
            load_post_circuit(graph, Path(prebuilt), nodus_root=nodus_root)
            if prebuilt else compile_post_circuit(
                graph, tmp_path, nodus_root=nodus_root, turing_root=turing_root))
        canvas = StudioPostCircuitCanvas(definitions, graph=graph)
        post = canvas.add_post("post-a")
        second = canvas.add_post("post-b")
        start = post.height_m
        target = min(post.high_m - 0.002, start + 0.010)
        canvas.set_target("post-a", target)
        canvas.set_target("post-b", second.height_m)
        off = canvas.step(0.005, supply_v=0.0)
        assert off["post-a"]["height_m"] == pytest.approx(start)
        assert off["post-a"]["current_a"] == pytest.approx(0.0, abs=1e-12)
        first = canvas.step(0.005)
        assert first["post-a"]["time_s"] == pytest.approx(0.010)
        assert first["post-a"]["error_m"] > 0
        assert first["post-a"]["target_pot_fraction"] > first["post-a"]["sense_pot_fraction"]
        assert math.isfinite(first["post-a"]["current_a"])
        last = first
        for _ in range(599):
            last = canvas.step(0.005)
        assert last["post-a"]["height_m"] > start
        assert abs(last["post-a"]["error_m"]) < 0.001
        lower_target = max(post.low_m + 0.002, start - 0.005)
        canvas.set_target("post-a", lower_target)
        reversed_step = canvas.step(0.005)
        assert reversed_step["post-a"]["error_m"] < 0
        for _ in range(599):
            last = canvas.step(0.005)
        assert last["post-a"]["height_m"] < start
        assert abs(last["post-a"]["error_m"]) < 0.001
        assert last["post-b"]["height_m"] == pytest.approx(second.origin_m, abs=0.001)
        assert last["post-a"]["jointHeightM"] == pytest.approx(
            last["post-a"]["height_m"] - post.origin_m)
    finally:
        graph.close()
        for loaded in loaded_ids:
            graph.unload_plugin(loaded)
