import ctypes
import os
from pathlib import Path
import runpy
import struct
import time

import numpy as np
import pytest

from blueprint_structure import SERVICE_BAY, _key, analysis_key, service_bay_primary_frame
from frame_solver import GRAVITY
from structural_analysis import StructuralAnalysis, export_structural_card
from turret_production import ProductionGraph


def two_rooms(*, fixed=True):
    graph = ProductionGraph("two-room-load-path")
    graph.node("foundation", (0., 0., 0.), "load-bearing-structure", room_id="lower", mass_kg=20.,
               fixed_to="world" if fixed else None)
    graph.node("floor", (0., 1., 0.), "load-bearing-structure", room_id="lower", mass_kg=100.)
    graph.node("roof", (0., 2., 0.), "load-bearing-structure", room_id="upper", mass_kg=50.)
    graph.edge("lower-column", "foundation", "floor", "rigid-distance", radius=.05, wall_m=.005)
    graph.edge("upper-column", "floor", "roof", "rigid-distance", radius=.05, wall_m=.005)
    return graph.as_document()


def test_room_settles_through_the_whole_structural_load_path():
    structure = StructuralAnalysis(two_rooms())
    whole = structure.inspect()
    upper = structure.inspect(_key("upper"))
    lower = structure.inspect(_key("lower"))
    assert upper["node_identities"] == ["roof"]
    assert whole["support_identities"] == ["foundation"]
    assert upper["displacement"][0] == pytest.approx(whole["displacement"][2])
    assert upper["reaction"] == pytest.approx(whole["reaction"])
    assert lower["reaction"][:6] == pytest.approx(whole["reaction"][:6])
    assert 0 < lower["reaction"][6] < upper["reaction"][6]
    assert whole["mechanism_count"] == 0 and whole["frequencies_hz"][0] > 0
    assert whole["declared_mass_kg"] == 170.
    assert whole["reaction"][1] >= 170. * GRAVITY
    assert whole["displacement"][2, 1] < whole["displacement"][1, 1] < 0.

    loaded = structure.request(structure.edition, _key("roof"), (250., 1., 0., 0., 2., 100., 10.))
    assert loaded["reaction"][:3] - whole["reaction"][:3] == pytest.approx([-500., 100., 0.])
    assert loaded["reaction"][5] == pytest.approx(1000.)


def test_unrestrained_structure_reports_mechanisms_and_preserves_last_settled_state():
    structure = StructuralAnalysis(two_rooms(fixed=False))
    result = structure.inspect()
    assert result["mechanism_count"] == 6
    assert "settled_displacement" not in result
    old_movement, old_reaction = bytes(18 * 8), bytes(7 * 8)
    key, loads = np.array([structure.edition, 0], dtype="<i8").tobytes(), bytes(7 * 8)
    assert structure.step(1, key, loads, 0, 0, old_reaction, old_movement) == (1, 6, old_reaction, old_movement)
    assert structure.step(1, key, loads, 1, 6, old_reaction, old_movement) == (1, 6, old_reaction, old_movement)
    assert structure.step(2, bytes(16), loads, 1, 6, old_reaction, old_movement) == (2, -1, old_reaction, old_movement)


def test_the_authored_service_bay_keeps_its_outside_bearings_in_the_solve():
    from building_parts import GRADE
    from house_config import HousePlan
    from house_lab import BAY_BACK, BAY_FRONT, pit_bounds
    from house_parts import garage

    width = HousePlan().garage_width
    room = garage(width, service_pit=pit_bounds(width), service_bay=(BAY_BACK, BAY_FRONT, GRADE))
    analysis = StructuralAnalysis(service_bay_primary_frame(room.build_graph()))
    whole = analysis.inspect()
    reviewed = analysis.inspect(_key(SERVICE_BAY))
    assert reviewed["mechanism_count"] == 0
    assert len(reviewed["support_identities"]) == 6
    assert not set(reviewed["support_identities"]) & set(reviewed["node_identities"])
    assert reviewed["reaction"] == pytest.approx(whole["reaction"])
    assert reviewed["reaction"][1] == pytest.approx(7816.046, rel=1e-4)
    assert reviewed["reaction"][6] == pytest.approx(.000124252, rel=1e-4)


def test_the_exported_row_replies_to_the_fitted_edition(tmp_path):
    frame = two_rooms()
    reference = StructuralAnalysis(frame)
    descriptor = export_structural_card(frame, "blueprint-fixture", tmp_path)
    entry = runpy.run_path(str(descriptor.parent / "structure_blueprint_fixture.py"))["step"]
    member = struct.pack("<2q", *analysis_key(reference.edition, "upper"))
    load = struct.pack("<7d", 0., 0., 0., 0., 0., 5., .1)
    pending = (1, member, load, 0, 0, bytes(7 * 8), bytes(len(reference.node_order) * 6 * 8))
    result = entry(*pending)
    assert result[:2] == (1, 0)
    assert result == reference.step(*pending)


@pytest.mark.skipif(not os.environ.get("NODUS_HEADLESS_DLL"), reason="Set NODUS_HEADLESS_DLL for deployment")
def test_blueprint_tensor_ports_reply_on_the_free_clock(tmp_path, monkeypatch):
    from machine_sim_card import deploy_card, open_library

    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root / "nodus"))
    from nodus_graph import Graph

    path = Path(os.environ["NODUS_HEADLESS_DLL"]).resolve()
    monkeypatch.setenv("NODUS_HEADLESS_LIB", str(path))
    fixture = two_rooms()
    edition = StructuralAnalysis(fixture).edition
    descriptor = export_structural_card(fixture, "blueprint-fixture", tmp_path, period_s=.1)
    canvas = deploy_card(descriptor)
    native = open_library(path)
    with Graph(native._name) as host:
        host.load(canvas)
        pointer, integer, string, size = ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p, ctypes.c_size_t

        def bind(name, *args):
            function = getattr(host.lib, f"nodus_headless_{name}")
            function.argtypes, function.restype = args, integer
            return function

        publish = bind("canvas_port_publish", pointer, string, pointer, size)
        consume = bind("canvas_port_consume", pointer, string, pointer, size, ctypes.POINTER(size))
        start = bind("run_start", pointer, ctypes.c_double)
        stop = bind("run_stop", pointer)

        def send(name, dtype, columns, layout):
            token = ctypes.c_uint64(host.create_tensor(dtype, (len(columns),), struct.pack(layout, *columns)))
            if not publish(host._handle, name, ctypes.byref(token), 8):
                host.destroy_tensor(token.value)
                pytest.fail(f"Could not publish {name}")

        def request(key):
            send(b"member_key", 6, key, "<2q")
            send(b"load", 2, (0., 0., 0., 0., 0., 0., .1), "<7d")

        def reaction():
            token, written = ctypes.c_uint64(), size()
            deadline = time.monotonic() + 5.
            while time.monotonic() < deadline:
                if consume(host._handle, b"reaction", ctypes.byref(token), 8, ctypes.byref(written)):
                    try:
                        return struct.unpack("<7d", host.read_tensor(token.value))
                    finally:
                        host.destroy_tensor(token.value)
                time.sleep(.02)
            pytest.fail("The structural card did not return a reaction")

        assert start(host._handle, 60.) == 1
        try:
            request(analysis_key(edition - 1))
            request(analysis_key(edition))
            whole = reaction()
            request(analysis_key(edition, "upper"))
            assert reaction() == pytest.approx(whole)
            request(analysis_key(edition, "lower"))
            lower = reaction()
            assert lower[:6] == pytest.approx(whole[:6]) and 0 < lower[6] < whole[6]
            assert whole[1] > 170. * GRAVITY
        finally:
            stop(host._handle)
