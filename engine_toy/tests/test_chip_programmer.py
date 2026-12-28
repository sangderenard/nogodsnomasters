import sys
import time
from types import SimpleNamespace

import pytest

import chip_programmer as programmer


def test_projection_pin_checks_distinguish_a_tensor_handle_from_a_fixed_packet():
    import inspect
    import pcb
    from cable_bake import cable_projection

    names = ["delta", "rest", "enabled", "mobility", "axes", "correction"]
    def contract(handle):
        pins = tuple(pcb.Pin(name, "out" if name == "correction" else "in",
                             pcb.Signal("f64", 3) if name == "axes" else handle)
                     for name in names)
        return programmer.from_chip(pcb.Chip("cable_projection", "python", pins,
                                              source="cable_bake:cable_projection"))

    columns = [dict(name=name, role="output" if name == "correction" else "input",
                    dtype="f64", rank=2, shape=[3, 1] if name == "axes" else None)
               for name in names]
    request = dict(row_entry="cable_projection", source_text=inspect.getsource(cable_projection),
                   backend="llvm", columns=columns)
    columns[-1]["shape_from"] = "delta"
    source = contract(pcb.TENSOR_HANDLE)
    programmer._check_request(source, request)
    for fixed in (pcb.Signal("i64"), pcb.Signal("f64", 471)):
        with pytest.raises(ValueError, match="differs from the board pin"):
            programmer._check_request(contract(fixed), request)
    for wrong in (None, "axes", "correction", "missing"):
        columns[-1]["shape_from"] = wrong
        with pytest.raises(ValueError, match="extent source"):
            programmer._check_request(source, request)
    columns[-1]["shape_from"] = "delta"
    columns[0]["rank"] = 0
    with pytest.raises(ValueError, match="handle contract"):
        programmer._check_request(source, request)


@pytest.mark.parametrize("receipt_at, disconnect_at, expected", [
    (3 * 3600, None, "adopted"),
    (None, None, "timeout"),
    (None, 2 * 3600, "disconnected"),
])
def test_programmer_waits_for_long_compile_outcomes(tmp_path, monkeypatch, receipt_at, disconnect_at, expected):
    clock = [0.0]
    submissions = []
    closes = []

    class Peer:
        error = None
        closed = False

        def __init__(self, connection, producer):
            self.producer = producer

        def submit(self, contract):
            submissions.append(contract)
            return True

        def poll(self):
            if clock[0] == receipt_at:
                assert self.producer.route((42, programmer.ENGINE_ID, 1, 0, 1, 1, 1, 1)) == 1
            if clock[0] == disconnect_at:
                self.closed = True

        def close(self):
            closes.append(clock[0])

    monkeypatch.setitem(sys.modules, "contract_service_peer", SimpleNamespace(
        EnginePeer=Peer, ROLE_ENGINE=2, connect_loopback=lambda *args: None,
    ))
    with monkeypatch.context() as simulated:
        simulated.setattr(time, "monotonic", lambda: clock[0])

        def advance_clock(_seconds):
            clock[0] += 60

        simulated.setattr(time, "sleep", advance_clock)
        if expected == "adopted":
            assert programmer.submit(42, tmp_path)["status"] == "adopted"
        elif expected == "timeout":
            with pytest.raises(TimeoutError, match="client wait expired after 28800 s"):
                programmer.submit(42, tmp_path)
        else:
            with pytest.raises(RuntimeError, match="connection closed before the result"):
                programmer.submit(42, tmp_path)

    assert submissions == [(42, programmer.ENGINE_ID, 1, 0)]
    assert closes == [receipt_at or disconnect_at or 8 * 3600]


@pytest.mark.parametrize("loan_ticks", [36_000, 2_592_000])
def test_programmer_launch_uses_the_saved_canvas_loan(tmp_path, loan_ticks):
    assert programmer.programmer_machine().chips()["controller"].settings["loan_ticks"] == 2_592_000
    canvas = tmp_path / "programmer.nodus.txt"
    canvas.write_text(f"CONTRACT_PORT chipprog 4 0 20000 1 20000 47711 {loan_ticks}\n", encoding="utf-8")
    argv = programmer.run_argv(canvas)
    assert argv[argv.index("--acquire") + 1] == f"chipprog:4:{loan_ticks}"
