"""The installed mark geometry and its detector-only readout."""
import numpy as np
import pytest

pytest.importorskip("camera_designer.volume_march")
pytest.importorskip("_spectral_kernels")

from drone_coincidence import PITCH, conjugate
from drone_mark_bench import _pair, image_centre
from drone_mirror_block import build
from light_table_scene import Placement, compose


def test_fitted_qr_pair_transmits_both_850_nm_exposures():
    machine = build((0., 0.), ("open", "open"), True, True, cap="flat")
    doc = compose([Placement("front", machine, (0., 0., 0.))])
    doc["calibration_origin_m"] = np.zeros(3)
    masks = [node for node in doc["nodes"] if node.get("part_role") == "projector-scrim"]
    assert [(mask["selected"], mask["symbol"]) for mask in masks] == [("qr", "S1")] * 2
    assert all(np.isclose(mask["clear_width_m"] / (PITCH * 1.e-3), 29.) for mask in masks)
    near_x, near_side, near_stroke = conjugate(250.)
    far_x, far_side, far_stroke = conjugate(500.)
    assert near_x < far_x and near_side > far_side and near_stroke > far_stroke
    packets = list(_pair(doc, 9))
    assert [packet[-1]["side"] for packet in packets] == [-1, 1]
    for start, direction, weights, counts in packets:
        assert counts["sampled"] > counts["clear_print"] > counts["through_cover"] > 0
        assert counts["wavelength_nm"] == pytest.approx(850.)
        assert len(start) == len(direction) == len(weights) == counts["through_cover"]
        assert (weights > 0.).all()


def test_mark_readout_only_accepts_pixel_power():
    film = np.zeros((16, 16))
    assert image_centre(film) is None
    film[5, 3] = 1.
    film[5, 7] = 3.
    assert image_centre(film) == [6.5, 5.5]
