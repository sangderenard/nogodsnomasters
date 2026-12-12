"""The sync distributor's row: an edge from the wire, the radio on its channel or TEST, fanned out on time."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, os.environ.get("TURING_ROOT", "/home/user/Turing"))
abstraction = pytest.importorskip("src.common.tensors.abstraction")
from src.common.tensors.numpy_backend import NumPyTensorOperations  # noqa: E402

import sync_rows as sr  # noqa: E402

AT = abstraction.AbstractTensor
DT = 5e-5                        # the distributor board's step (pcb_studio.STEP_HZ)
namespace = {}
exec(sr.SYNC_SOURCE, namespace)
ROW = namespace["sync_row"]


def T(v):
    return AT.get_tensor(np.asarray(v, np.float64), cls=NumPyTensorOperations)


def _np(t):
    return np.asarray(t.data if hasattr(t, "data") else t, float)


def run(lanes, seconds, inputs, in_channel=1.0):
    """Tick the row `seconds`; `lanes`: {enabled, delay_ms, flashes} lists; `inputs(t)`: the shared inputs."""
    b = len(lanes["enabled"])
    col = lambda v: T(np.broadcast_to(np.asarray(v, float), (b,)).copy())  # noqa: E731
    since, last, trace = col(sr.IDLE), col(0.0), []
    for k in range(int(round(seconds / DT))):
        i = {"sync_in": 0.0, "radio_sync": 0.0, "radio_channel": 0.0, "test": 0.0, **inputs(k * DT)}
        out, pre, fired, armed, since, last = ROW(col(i["sync_in"]), col(i["radio_sync"]), col(i["radio_channel"]),
                                                  col(in_channel), col(i["test"]), col(lanes["enabled"]),
                                                  col(lanes["delay_ms"]), col(lanes["flashes"]), since, last, col(DT))
        trace.append((k * DT, _np(out), _np(pre), _np(fired), _np(armed)))
    return trace


def starts(trace, lane, which=1):
    on = [t for t, *cols in trace if cols[which - 1][lane] > 0.5]
    return [t for k, t in enumerate(on) if k == 0 or t - on[k - 1] > 1.5 * DT]


def test_a_wired_edge_fires_each_enabled_output_after_its_delay():
    lanes = {"enabled": [1, 1, 0], "delay_ms": [0.0, 25.0, 0.0], "flashes": [1, 1, 1]}
    trace = run(lanes, 0.15, lambda t: {"sync_in": 1.0 if t >= 0.01 else 0.0})
    assert starts(trace, 0) == pytest.approx([0.01], abs=1.5 * DT)
    assert starts(trace, 1) == pytest.approx([0.035], abs=1.5 * DT)
    assert not starts(trace, 2)
    width = sum(1 for _t, out, *_ in trace if out[0] > 0.5) * DT
    assert width == pytest.approx(sr.PULSE_S, abs=1.5 * DT)          # one closure: a held IN does not refire
    assert any(a[0] < 0.5 for *_, a in trace) and trace[-1][4][0] == 1.0


def test_the_radio_is_heard_only_on_the_rx_channel():
    lanes = {"enabled": [1], "delay_ms": [0.0], "flashes": [1]}
    for channel, heard in ((4.0, False), (5.0, True)):
        trace = run(lanes, 0.03, lambda t: {"radio_sync": 1.0 if t >= 0.01 else 0.0, "radio_channel": channel},
                    in_channel=5.0)
        assert bool(starts(trace, 0)) is heard


def test_pre_flashes_lead_the_main_flash():
    lanes = {"enabled": [1], "delay_ms": [0.0], "flashes": [3]}
    trace = run(lanes, 0.25, lambda t: {"test": 1.0 if 0.01 <= t < 0.02 else 0.0})
    main = 0.01 + sr.PRE_LEAD_S + sr.PRE_SPACING_S
    assert starts(trace, 0) == pytest.approx([main - sr.PRE_LEAD_S - sr.PRE_SPACING_S, main - sr.PRE_LEAD_S, main],
                                             abs=1.5 * DT)
    assert starts(trace, 0, which=2) == pytest.approx([main - sr.PRE_LEAD_S - sr.PRE_SPACING_S, main - sr.PRE_LEAD_S],
                                                      abs=1.5 * DT)
    fired = [t for t, _o, _p, f, _a in trace if f[0] > 0.5]
    assert fired[0] == pytest.approx(main, abs=1.5 * DT)
