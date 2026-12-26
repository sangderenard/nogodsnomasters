"""Compiled Nodus electrical rows drive the Machine gimbal's two rotary joints."""

from pathlib import Path
import math
import os
import sys

import pytest


def test_post_and_gimbal_share_a_native_device_canvas(tmp_path, monkeypatch):
    engine_dir = Path(__file__).resolve().parents[1]
    nodus_root = Path("C:/dev/Powershell/nodus")
    turing_root = Path("C:/dev/Powershell/turing")
    if not (nodus_root / "build/Release/nodus_headless.dll").is_file():
        pytest.skip("Nodus headless native library is not built")
    for path in (engine_dir, nodus_root, turing_root):
        monkeypatch.syspath_prepend(str(path))
    from light_table_parts import gimbal_mount, post_mount
    from nodus_graph import Graph
    from post_nodus_canvas import (StudioActuatorCanvas, compile_actuator_circuit,
                                   load_actuator_circuit)

    graph = Graph()
    loaded_ids = ()
    try:
        prebuilt = os.environ.get("ACTUATOR_CIRCUIT_PREBUILT_ROOT")
        definitions, loaded_ids = (
            load_actuator_circuit(graph, Path(prebuilt), nodus_root=nodus_root)
            if prebuilt else compile_actuator_circuit(
                graph, tmp_path, nodus_root=nodus_root, turing_root=turing_root))
        canvas = StudioActuatorCanvas(definitions, graph=graph)
        post_machine = post_mount()
        gimbal_machine = gimbal_mount()
        post = canvas.add_post("height", machine=post_machine)
        gimbal = canvas.add_gimbal("holder", machine=gimbal_machine)
        assert post.actuator is next(p.actuator for p in post_machine.parts if p.actuator)
        assert gimbal.yaw.actuator is next(p.actuator for p in gimbal_machine.parts
                                           if p.identity.endswith("turntable"))
        assert gimbal.pitch.actuator is next(p.actuator for p in gimbal_machine.parts
                                             if p.identity.endswith("ring"))
        canvas.set_target("height", post.height_m + 0.005)
        canvas.set_gimbal_target("holder", yaw_deg=30.0, pitch_deg=-20.0)
        first = canvas.step(0.005)
        assert set(first) == {"height", "holder.yaw", "holder.pitch"}
        assert first["holder.yaw"]["error_deg"] > 0
        assert first["holder.pitch"]["error_deg"] < 0
        readings = first
        for _ in range(799):
            readings = canvas.step(0.005)
        assert readings["height"]["height_m"] > post.origin_m
        assert math.isfinite(readings["holder.yaw"]["current_a"])
        assert math.isfinite(readings["holder.pitch"]["current_a"])
        assert readings["holder.yaw"]["angle_deg"] > 0
        assert readings["holder.pitch"]["angle_deg"] < 0
        assert abs(readings["holder.yaw"]["error_deg"]) < 5
        assert abs(readings["holder.pitch"]["error_deg"]) < 5
        assert gimbal.yaw.actuator.angle_deg == pytest.approx(
            readings["holder.yaw"]["jointYaw"])
        assert gimbal.pitch.actuator.angle_deg == pytest.approx(
            readings["holder.pitch"]["jointPitch"])
        assert gimbal.yaw.low <= gimbal.yaw.angle_rad <= gimbal.yaw.high
        assert gimbal.pitch.low <= gimbal.pitch.angle_rad <= gimbal.pitch.high
    finally:
        graph.close()
        for tool_id in loaded_ids:
            graph.unload_plugin(tool_id)
