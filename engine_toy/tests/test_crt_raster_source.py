"""The raster source scans its frame store into X, Y and Z."""
import pytest
import sympy as sp

import crt_raster_source as raster
from crt_law_kit import s

LAW = raster.stage_laws()["raster_scan"]


def _step(**over):
    values = {**raster.PARAMS, "dt": 1.0 / raster.PARAMS["raster_pixel_rate"], **over}
    subs = {s(k): v for k, v in values.items()}
    return {str(eq.lhs): float(eq.rhs.subs(subs)) for eq in LAW}


def test_a_line_ramps_left_to_right_and_the_frame_top_to_bottom():
    first, last = _step(raster_pixel=0.0, raster_line=0.0), _step(raster_pixel=63.0, raster_line=47.0)
    a, b = raster.PARAMS["raster_x_amplitude"], raster.PARAMS["raster_y_amplitude"]
    assert first["raster_x_next"] == pytest.approx(-a)
    assert first["raster_y_next"] == pytest.approx(b)
    assert last["raster_x_next"] > 0.9 * a and last["raster_y_next"] < -0.9 * b


def test_z_is_the_picture_in_the_trace_and_blank_in_retrace():
    p = raster.PARAMS
    assert _step(raster_video=0.0)["raster_z_next"] == pytest.approx(p["raster_z_black"])
    assert _step(raster_video=1.0)["raster_z_next"] == pytest.approx(p["raster_z_white"])
    assert _step(raster_pixel=66.0)["raster_z_next"] == pytest.approx(p["raster_z_blank"])
    assert _step(raster_line=49.0)["raster_z_next"] == pytest.approx(p["raster_z_blank"])
    assert _step(raster_pixel=66.0)["raster_sync_next"] == pytest.approx(p["raster_sync_level"])


def test_the_scan_wraps_lines_and_frames():
    end = raster.PARAMS["raster_pixels"] + raster.PARAMS["raster_h_retrace"] - 1
    frame = raster.PARAMS["raster_lines"] + raster.PARAMS["raster_v_retrace"] - 1
    out = _step(raster_pixel=end, raster_line=3.0)
    assert (out["raster_pixel_next"], out["raster_line_next"]) == (0.0, 4.0)
    assert _step(raster_pixel=end, raster_line=frame)["raster_line_next"] == 0.0


def test_scan_off_passes_the_inputs_through():
    out = _step(raster_scan=0.0, raster_x_input=0.3, raster_y_input=-0.2, raster_video=1.0)
    assert (out["raster_x_next"], out["raster_y_next"], out["raster_z_next"]) == pytest.approx((0.3, -0.2, 0.0))


def test_scan_run_adds_the_inputs_to_the_ramps():
    a = raster.PARAMS["raster_x_amplitude"]
    assert _step(raster_x_input=0.1)["raster_x_next"] == pytest.approx(-a + 0.1)
