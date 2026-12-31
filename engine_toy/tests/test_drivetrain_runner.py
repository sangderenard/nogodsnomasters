import ctypes
import os
from pathlib import Path
import runpy
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine_toy"))

from drivetrain_runner import DrivetrainRunner, export_drivetrain_card


def rig():
    return {"nodes": [
        {"identity": "input", "kind": "rotating-mass", "inertia_kg_m2": 2.0},
        {"identity": "input-hub", "kind": "rotating-mass", "inertia_kg_m2": 1.0},
        {"identity": "output", "kind": "rotating-mass", "inertia_kg_m2": 2.0},
        {"identity": "brake", "kind": "rotating-mass", "inertia_kg_m2": 1.0},
    ], "edges": [
        {"identity": "key", "a": "input", "b": "input-hub", "constraint": "rigid-keyed-hub"},
        {"identity": "mesh", "a": "input-hub", "b": "output", "constraint": "geared-timing-drive",
         "ratio": .5, "max_torque_nm": 1000.0},
        {"identity": "brake-coupler", "a": "output", "b": "brake", "constraint": "direct-torque-shaft"},
    ]}


def test_rigid_mates_share_inertia_and_carry_the_brake_reaction():
    runner = DrivetrainRunner(rig(), "input", "brake")
    state = bytes(8 * runner.state_size)
    reaction = 0
    for _ in range(5):
        speed, reaction, state = runner.step(.1, 100., -20., reaction, state)
    assert speed == pytest.approx(50., abs=1)
    assert reaction == pytest.approx(10.)
    values = np.frombuffer(state, dtype="<f8")
    assert (values[0], values[1]) == (100., 100.)
    assert values[2] == values[3] == speed
    restored = DrivetrainRunner(rig(), "input", "brake")
    assert restored.step(.1, 100., -30., reaction, state) == runner.step(.1, 100., -30., reaction, state)


def test_runner_rejects_a_dangling_torque_contact():
    graph = rig()
    graph["nodes"].pop()
    with pytest.raises(ValueError, match="brake-coupler"):
        DrivetrainRunner(graph, "input", "brake")


def test_the_exported_row_keeps_the_fitted_graph_and_state_span(tmp_path):
    graph = rig()
    reference = DrivetrainRunner(graph, "input", "brake")
    descriptor = export_drivetrain_card(graph, "input", "brake", "shaft-coupler-test", tmp_path)
    entry = runpy.run_path(str(descriptor.parent / "drivetrain_shaft_coupler_test.py"))["step"]
    state = bytes(8 * reference.state_size)
    reaction = 0.0
    for _ in range(5):
        expected = reference.step(.1, 100., -20., reaction, state)
        actual = entry(.1, 100., -20., reaction, state)
        assert actual == expected
        _, reaction, state = actual


@pytest.mark.skipif(not os.environ.get("NODUS_HEADLESS_DLL"), reason="Set NODUS_HEADLESS_DLL for deployment")
def test_deployed_rigid_graph_runs_in_a_reopened_canvas(tmp_path, monkeypatch):
    from machine_sim_card import deploy_card, open_library
    sys.path.insert(0, str(ROOT / "nodus"))
    from nodus_graph import Graph

    path = Path(os.environ["NODUS_HEADLESS_DLL"]).resolve()
    monkeypatch.setenv("NODUS_HEADLESS_LIB", str(path))
    descriptor = export_drivetrain_card(rig(), "input", "brake", "shaft-coupler-test", tmp_path)
    canvas = deploy_card(descriptor)
    native = open_library(path)
    with Graph(native._name) as graph:
        graph.load(canvas)
        lib, handle = graph.lib, graph._handle
        lib.nodus_headless_module_object_field.argtypes = (
            ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p,
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_char_p))
        lib.nodus_headless_module_object_field.restype = ctypes.c_void_p

        def field(name):
            extent, storage = ctypes.c_uint64(), ctypes.c_char_p()
            pointer = lib.nodus_headless_module_object_field(handle, 0, name, ctypes.byref(extent),
                                                              ctypes.byref(storage))
            assert extent.value == 1 and storage.value == b"float64"
            return ctypes.c_double.from_address(pointer)

        period, drive, load, speed, reaction = [field(name) for name in (
            b"period_s", b"drive_omega_rad_s", b"load_torque_nm", b"load_omega_rad_s", b"reaction_nm")]
        period.value, drive.value, load.value = .1, 100., -20.
        for _ in range(5):
            graph.step(.1)
        assert speed.value == pytest.approx(50., abs=1)
        assert reaction.value == pytest.approx(10.)
