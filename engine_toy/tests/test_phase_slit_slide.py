"""The phase slide is one connected machine whose film really is half a wave of glass."""
import pytest

import optical_bench_parts as obp


def test_the_film_delays_one_slit_of_the_lower_pair_by_half_a_wave():
    slide = obp.phase_slit_slide()
    optic, = (p.attributes["optic"] for p in slide.parts if "optic" in p.attributes)
    delay = optic["film_thickness_m"] * (obp.lab_kit("bk7_n_488") - 1.)
    assert delay == pytest.approx(.5 * optic["design_wavelength_m"], rel=1e-12)
    plain, film = optic["pairs"]
    assert (plain["film_on"], film["film_on"]) == (None, "+x")
    # the two wave windows stay clear of each other, and each holds its own slits
    assert plain["offset_y_m"] - film["offset_y_m"] > 2. * optic["wave_window_m"]
    assert optic["wave_window_m"] > .5 * max(optic["slit_height_m"], optic["slit_spacing_m"] + optic["slit_width_m"])


def test_the_slide_is_in_the_catalogue():
    assert "phase-slit-slide" in obp.OPTICAL_BENCH_PARTS
