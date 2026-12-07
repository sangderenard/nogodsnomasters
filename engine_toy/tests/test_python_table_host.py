"""Real Nodus table and scene-dt worker integration."""

import threading
from pathlib import Path

import pytest

from engine_toy.python_table_host import LiveTableHost, NativeError, TableDtEngine, _library_path
from src.common.dt_system.threaded_system import ThreadedSystemEngine


def test_post_table_renders_and_ticks_on_scene_worker(monkeypatch):
    try:
        library = _library_path()
    except NativeError:
        pytest.skip("Nodus canvas_tables native library has not been built")
    engine_dir = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(engine_dir))
    host = LiveTableHost(engine_dir / "electric_post_table.py",
                         "ElectricPostMountTable", library=library)
    assert not host.error
    worker = ThreadedSystemEngine(TableDtEngine(host))
    try:
        before = host.instance.scene_time_s
        ok, metrics, state = worker.step(0.05, None, host.state_table)
        rgba, model = host.snapshot()
        assert ok and metrics.advanced_dt == pytest.approx(0.05)
        assert state is host.state_table
        assert host.instance.scene_time_s == pytest.approx(before + 0.05)
        assert worker._engine.last_worker_ident != threading.get_ident()
        assert len(rgba) == model["width"] * model["height"] * 4
        assert any(row["label"] == "Scene time" for row in model["rows"])
    finally:
        worker.stop()
        host.table.close()
