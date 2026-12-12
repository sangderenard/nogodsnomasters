"""The matrix mixer chip: the mix, and its settings as servo'd state."""
import sympy as sp

import matrix_mixer_3x3 as mx


def _step(values):
    eqs = mx.stage_laws()["mix"]
    sub = {sp.Symbol(k, real=True): v for k, v in values.items()}
    return {str(e.lhs): float(e.rhs.xreplace(sub)) for e in eqs}


def _state(**over):
    v = dict(mx.PARAMS, dt=1.0 / 48000.0)
    v.update(over)
    return v


def test_it_mixes_with_its_gains_and_masters():
    out = _step(_state(input_1=1.0, input_2=0.5, input_3=-1.0, gain_1_1=0.5, gain_2_1=1.0, gain_3_1=0.25,
                       level_1=2.0))
    assert abs(out["output_1"] - 2.0 * (0.5 + 0.5 - 0.25)) < 1e-12
    assert abs(out["output_2"] - 0.5) < 1e-12              # the identity default: input 2 to output 2


def test_a_setting_holds_unless_a_lane_addresses_its_channel():
    held = _step(_state(gain_1_2=0.3, chan_gain_1_2=4.0, lane_1_value=1.0, lane_1_channel=5.0))
    assert held["gain_1_2_next"] == 0.3
    driven = _step(_state(gain_1_2=0.3, chan_gain_1_2=4.0, lane_3_value=1.0, lane_3_channel=4.0))
    step = mx.PARAMS["servo_rate"] / 48000.0
    assert abs(driven["gain_1_2_next"] - (0.3 + step)) < 1e-12   # toward 1, at the servo's rate
    near = _step(_state(gain_1_2=0.3, chan_gain_1_2=4.0, lane_3_value=0.3 + step / 4, lane_3_channel=4.0))
    assert abs(near["gain_1_2_next"] - (0.3 + step / 4)) < 1e-12  # arrives, does not overshoot


def test_an_unassigned_control_ignores_lanes_set_to_off():
    out = _step(_state(level_2=1.0, chan_level_2=0.0, lane_1_value=0.0, lane_1_channel=0.0))
    assert out["level_2_next"] == 1.0
