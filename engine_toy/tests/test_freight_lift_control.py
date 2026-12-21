"""Freight lift's timed hydraulic controller and station interlocks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from freight_access import TRAVEL
from freight_lift_control import IDLE, UP, DOWN, STOP, RAIL_LOCK, step, write_controller


def cycle(state, command=IDLE, keyed=True, occupied=False, dt=0.1):
    result = step(dt, command, occupied, keyed, *state)
    return result, result[-7:]


def test_keyed_controls_and_momentary_stop():
    state = (0.0,) * 7
    result, state = cycle(state, UP, keyed=False)
    assert result[0] == 0
    result, state = cycle(state)
    result, state = cycle(state, RAIL_LOCK)
    assert result[2] == 1
    result, state = cycle(state, RAIL_LOCK)
    assert result[2] == 1
    result, state = cycle(state, UP)
    assert result[0] > 0 and result[2] == 1
    result, state = cycle(state, keyed=False)
    assert result[1] == 1
    result, state = cycle(state, STOP)
    stopped = result[0]
    assert result[1] == 0 and result[4] == 0
    result, state = cycle(state)
    assert result[0] == stopped
    result, state = cycle(state, UP)
    assert result[0] > stopped


def test_up_and_down_with_payload():
    state = (0.0,) * 7
    result, state = cycle(state, UP, occupied=True)
    assert 0 < result[4] < 22_000
    assert result[5] > 900_000 and result[6] > 0
    positions = [result[0]]
    for _ in range(600):
        result, state = cycle(state, occupied=True)
        positions.append(result[0])
        if result[8]:
            break
    assert positions == sorted(positions)
    assert result[0] == TRAVEL and result[1] == 0
    assert result[3] == 1.0 and result[8]
    result, state = cycle(state, DOWN, occupied=True)
    assert result[1] == -1 and result[9] == 1
    assert result[4] == 0 and result[5] > 0 and result[6] > 0
    positions = [result[0]]
    for _ in range(600):
        result, state = cycle(state, occupied=True)
        positions.append(result[0])
        if result[7]:
            break
    assert positions == sorted(positions, reverse=True)
    assert result[0] == 0.0 and result[1] == 0 and result[7]
    assert result[3] == 0.0 and result[2] == 0
    assert result[-3] > 293.15


def test_controller_export(tmp_path):
    descriptor, schema = write_controller(tmp_path)
    text = descriptor.read_text()
    assert 'INPUT "dt_s" float64' in text
    assert 'OUTPUT "position_out_m" float64' in text
    assert 'OUTPUT "position_m" float64' in text
    assert "class FreightLiftController" in schema.read_text()
