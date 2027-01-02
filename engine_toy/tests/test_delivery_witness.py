"""Verify finite-card reflection and independent absorbed energy."""
import numpy as np
import pytest

pytest.importorskip("camera_designer.studio_conductor_surface")

from delivery_witness import measure, metal_card


def test_five_line_milliwatt_exposure_conserves_power_and_deposits_heat():
    wavelengths = np.array([365., 450., 532., 632.8, 850.]) * 1.e-9
    exit_power = np.full(5, .001)
    front = np.array([.50, 0., 0.])
    direction = np.tile([1., 0., 0.], (5, 1))
    card = metal_card(front, half_size_m=.021)
    result = measure(card, wave_m=wavelengths, origin_m=front - .25 * direction,
                     direction=direction, power_w=exit_power, exposure_s=.08, cool_s=.25,
                     channel=np.arange(5), grid_shape=(3, 7, 7))
    assert result["hit"].all()
    np.testing.assert_array_equal(result["reflected"]["direction"], -direction)
    heat = result["thermal"]
    for lane in result["per_channel"]:
        assert lane["missed_w"] == lane["unresolved_w"] == 0.
        assert lane["reflected_w"] > lane["absorbed_w"] > 0.
        assert lane["reflected_w"] + lane["absorbed_w"] == pytest.approx(lane["incident_w"])
    assert heat["stored_j"] == pytest.approx(heat["absorbed_j"], rel=5.e-7)
    assert 0. < heat["final_peak_k"] < heat["peak_k"] < .01


def test_rotated_card_accepts_only_front_hits_and_keeps_unknown_energy():
    card = metal_card((0., 0., .5), normal=(0., 0., -1.), half_size_m=.01, material="copper")
    result = measure(card, wave_m=np.full(4, 850.e-9),
                     origin_m=[[0., 0., 0.], [.02, 0., 0.], [0., 0., 1.], [0., 0., 0.]],
                     direction=[[0., 0., 1.], [0., 0., 1.], [0., 0., -1.], [1., 0., 0.]],
                     power_w=np.full(4, .001), exposure_s=.01, grid_shape=(3, 5, 5))
    np.testing.assert_array_equal(result["hit"], [True, False, False, False])
    lane, = result["per_channel"]
    assert lane["incident_w"] == lane["unresolved_w"] == pytest.approx(.001)
    assert lane["reflected_w"] == lane["absorbed_w"] == 0.
    assert lane["missed_w"] == pytest.approx(.003)
    assert result["thermal"]["peak_k"] == 0.
    assert result["reflected"]["direction"].shape == (0, 3)


def test_oblique_reflection_has_the_correct_mirror_direction():
    card = metal_card((.5, 0., 0.), half_size_m=.01)
    direction = np.array([[.8, .6, 0.]])
    result = measure(card, wave_m=[532.e-9], origin_m=[.5, 0., 0.] - .125 * direction,
                     direction=direction, power_w=[.0002], exposure_s=.01, grid_shape=(3, 5, 5))
    np.testing.assert_allclose(result["reflected"]["direction"], [[-.8, .6, 0.]])
    np.testing.assert_allclose(result["hit_m"], [[.5, 0., 0.]], atol=1.e-15)
