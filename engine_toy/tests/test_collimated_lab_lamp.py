"""The bench's incandescent lamp: coil at the mirror's focus, stop at both lenses' foci, prism at minimum deviation."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import light_table_parts as ltp
import optical_bench_parts as obp
from dark_studio_bench import dark_studio_bench_placements


@pytest.fixture(scope="module")
def lamp():
    return {p.identity.rsplit(".", 1)[1]: p for p in obp.collimated_lab_lamp().parts}


def test_mirror_is_a_paraboloid_with_the_coil_at_its_focus(lamp):
    mirror, coil = lamp["mirror"], lamp["filament"]
    focal = mirror.attributes["reflector"]["focal_length_m"]
    profile = np.asarray(mirror.attributes["lathe_profile_m"])[:33]
    np.testing.assert_allclose(profile[:, 1] ** 2, 4 * focal * profile[:, 0], rtol=1e-12)
    emitter = coil.attributes["emitter"]
    assert emitter["faces"] == "all" and emitter["coherent"] is False
    assert emitter["face_center_m"][2] == pytest.approx(mirror.position[2] + focal, abs=1e-12)


def _to_axis(optic, height):
    """Where a ray parallel to the axis, entering the flat, meets the axis: metres past the vertex."""
    n, r, k = ltp.kit("nbk7_nd"), optic["radius_of_curvature_m"], optic["conic_constant"]
    root = math.sqrt(1 - (1 + k) * (height / r) ** 2)
    sag, slope = height ** 2 / (r * (1 + root)), height / (r * root)
    inside = math.atan(slope)
    return height / math.tan(math.asin(n * math.sin(inside)) - inside) - sag


@pytest.mark.parametrize("name", ("condenser", "collimator"))
def test_every_height_of_each_lens_focuses_on_the_stop(lamp, name):
    optic = lamp[name].attributes["optic"]
    gap = abs(optic["vertex_m"][2] - lamp["stop"].position[2])
    for height in np.linspace(.1, .99, 8) * .5 * optic["diameter_m"]:
        assert _to_axis(optic, height) == pytest.approx(gap, abs=1e-9)


def test_lamp_beam_meets_the_prism_at_minimum_deviation():
    placed = {p.name: p for p in dark_studio_bench_placements()[0]}
    prism = placed["equilateral_prism"]
    optic = next(p.attributes["optic"] for p in prism.machine.parts if p.part_role == "optic")
    normal = np.asarray(prism.rotation) @ (0., 0., 1.)
    assert math.sin(math.acos(-normal[0])) == pytest.approx(.5 * ltp.kit("sf5_nd"), abs=1e-12)
    face = np.asarray(prism.at_m) + normal * optic["side_m"] / (2 * math.sqrt(3))
    assert face[2] == pytest.approx(placed["lab_lamp"].at_m[2], abs=1e-12)


def test_the_spectrum_runs_down_the_lens_axis_to_the_card():
    placed = {p.name: p for p in dark_studio_bench_placements()[0]}
    prism, lens, card = (placed[name] for name in ("equilateral_prism", "spectrum_lens", "sensor_card"))
    optic = next(p.attributes["optic"] for p in prism.machine.parts if p.part_role == "optic")
    turn = np.asarray(prism.rotation)
    corners = np.asarray(optic["vertices_m"]) @ turn.T + prism.at_m
    centre = corners.mean(0)
    faces = []
    for i in range(3):
        middle = .5 * (corners[i] + corners[(i + 1) % 3])
        faces.append((middle, (middle - centre) / np.linalg.norm(middle - centre)))
    n = ltp.kit("sf5_nd")

    def refract(d, normal, ratio):
        cos = -d @ normal
        return ratio * d + (ratio * cos - math.sqrt(1 - ratio ** 2 * (1 - cos ** 2))) * normal

    # trace the lamp's axis through the glass by Snell's law alone
    ray = np.array([1., 0., 0.])
    enter, normal = min(faces, key=lambda f: f[1] @ ray)
    inside = refract(ray, normal, 1 / n)
    ahead = [((m - enter) @ k / (inside @ k), k) for m, k in faces if inside @ k > 1e-9]
    reach, out = min(ahead, key=lambda a: a[0])
    leave, away = enter + reach * inside, refract(inside, -out, n)
    for part, distance in ((lens, .080), (card, .180)):
        at = np.array([part.at_m[0], leave[1], part.at_m[2]])
        np.testing.assert_allclose(at, leave + distance * away, atol=1e-9)
        np.testing.assert_allclose(np.asarray(part.rotation) @ (0., 0., 1.), away, atol=1e-9)
