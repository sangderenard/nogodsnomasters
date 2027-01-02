"""The common physical QR sleeve and its visible-channel optical registration."""
import numpy as np
import pytest

pytest.importorskip("camera_designer.volume_march")

from drone_rgb_registration import LENGTH_M, RADIUS_M, TARGET_M, capture, placement, projector


def test_one_qr_train_fits_at_the_common_face_and_axis():
    machine = projector()
    parts = [p for p in machine.parts if p.part_role in ("rgb-objective", "rgb-scrim")]
    assert [p.part_role for p in parts] == ["rgb-scrim", "rgb-objective"]
    assert parts[0].attributes["symbol"] == "S1"
    assert LENGTH_M == pytest.approx(.012) and RADIUS_M < .006
    mouth, = (p for p in machine.parts if p.part_role == "rgb-projector-sleeve")
    assert mouth.ports[0].position[2] == 0.
    assert mouth.ports[-1].position[2] == LENGTH_M
    pen, frame = placement()
    np.testing.assert_allclose(frame.T @ frame, np.eye(3), atol=1.e-14)
    np.testing.assert_allclose(pen + (.150+LENGTH_M)*frame[:,2], TARGET_M, atol=1.e-14)
    assert pen[0] == pytest.approx(.015)


def test_same_physical_mask_transmits_three_registered_footprints():
    pytest.importorskip("_spectral_kernels")
    packets = list(capture(side=56))
    assert [p["color"] for p in packets] == ["red", "green", "blue"]
    np.testing.assert_allclose([p["wavelength_nm"] for p in packets], [632.8, 532., 450.], atol=.3)
    centres = []
    for packet in packets:
        p, w = packet["hits_m"], packet["fraction"]
        assert len(w) > 200
        assert np.ptp(p, axis=0).min() >= .020
        centres.append(np.average(p, axis=0, weights=w))
    assert np.ptp(centres, axis=0).max() < .00045
