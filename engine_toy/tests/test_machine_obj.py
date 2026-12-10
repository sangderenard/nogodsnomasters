"""A Studio part exported as an OBJ scene archive reads back through the Spectral OBJ loader Studio uses."""
import io
import os
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import machine_obj  # noqa: E402
import studio_parts  # noqa: E402

SPECTRAL = Path(os.environ.get("SPECTRAL_ANALYZER_ROOT", Path(__file__).resolve().parents[2] / "spectral-analyzer"))


@pytest.fixture(scope="module")
def scope():
    catalog = studio_parts.studio_part_catalog()
    return next(entry for entry in catalog["instruments"] if entry["key"] == "crt-oscilloscope")


def _archive(scope, yaw=0.0):
    with zipfile.ZipFile(io.BytesIO(machine_obj.part_scene_archive(scope, yaw))) as archive:
        return (archive.read("crt-oscilloscope/crt-oscilloscope.obj").decode(),
                archive.read("crt-oscilloscope/crt-oscilloscope.mtl").decode())


def test_every_triangle_keeps_its_body_material(scope):
    sys.path.insert(0, str(SPECTRAL))
    from camera_designer.obj_loader import load_obj
    obj, mtl = _archive(scope)
    vertices, ids, pbr, names, _ = load_obj(obj, mtl, with_mtl_terms=True)
    body, bodies = scope["triangles"]["body"], scope["bodies"]
    assert len(vertices) == len(body)
    # faces are written body by body; the loader keeps that order
    expected = [bodies[body[t]]["studio_material"] for t in sorted(range(len(body)), key=lambda t: (body[t], t))]
    assert [names[i] for i in ids] == expected


def test_mtl_roughness_is_the_loader_inverse(scope):
    from material_catalog import MATERIAL_CATALOG
    _, mtl = _archive(scope)
    block = mtl.split("newmtl metal_aluminum\n")[1].split("newmtl")[0]
    ns = float(next(line.split()[1] for line in block.splitlines() if line.startswith("Ns ")))
    assert np.isclose(((1000 - ns) / 1000) ** 0.5, MATERIAL_CATALOG["metal_aluminum"]["roughness"])


def test_half_turn_shows_the_front(scope):
    straight, _ = _archive(scope)
    turned, _ = _archive(scope, 180.0)
    first = lambda text: np.array([float(x) for x in next(l for l in text.splitlines() if l.startswith("v ")).split()[1:]])
    a, b = first(straight), first(turned)
    assert np.allclose([b[0], b[1], b[2]], [-a[0], a[1], -a[2]], atol=1e-6)
