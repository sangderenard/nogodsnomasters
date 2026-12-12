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


def test_regions_name_every_control_jack_label_and_raster(scope):
    regions = machine_obj.part_regions(scope, 180.0)
    roles = {}
    for r in regions:
        roles.setdefault(r["role"], []).append(r)
    knobs = [b for b in scope["bodies"] if b["role"] == "control-knob"]
    # every knob, and the power rocker on the back
    assert sorted(r["control"] for r in roles["control"]) == sorted([b["control_role"] for b in knobs] + ["power"])
    assert sorted(r["input"] for r in roles["jack"]) == ["ext_trigger", "signal", "x_signal"]
    assert {(r["connector"], r["carries"], r["flow"]) for r in roles["connector"]} == {
        ("BNC", "z_axis", "in"),
        ("BNC", "x_preamp_out", "out"), ("BNC", "y_preamp_out", "out"),
        ("IEC-60320-C14", None, None)}
    assert sorted(r["of"] for r in roles["pointer"]) == sorted(r["id"] for r in roles["control"] if r["control"] != "power")
    # (no front ground post: the ground terminal block on the back took its place)
    assert len(roles["label"]) == len(knobs) + len(roles["jack"])
    (raster,) = roles["screen"]
    xs = [p[0] for p in raster["points_m"]]
    # the screen spans the whole phosphor coat
    assert max(xs) - min(xs) == pytest.approx(2 * 0.073) and raster["shape"] == "round"
    # the regions turn with the OBJ: a half turn puts the front at -Z
    obj, _ = machine_obj.part_obj(scope, 180.0)
    zs = [float(line.split()[3]) for line in obj.splitlines() if line.startswith("v ")]
    assert all(p[2] == pytest.approx(min(zs), abs=0.03) for r in roles["label"] for p in r["points_m"])


def test_every_region_says_which_way_it_faces_turned_with_the_machine():
    import crt_bench
    from studio_parts import studio_part
    entry = studio_part("crt-full-bench", crt_bench.full_bench())
    front = machine_obj.part_regions(entry)
    back = machine_obj.part_regions(entry, 180.0)
    assert all(len(r["normal_m"]) == 3 for r in front)
    rear = {r["id"] for r in back if r["normal_m"][2] > 0.5}
    # the back carries sockets and, by each mains inlet, the power rocker
    assert rear and all(r["role"] == "connector" or (r["role"] == "control" and r["control"] == "power")
                        for r in back if r["id"] in rear)
    assert {r["label"] for r in back if r["id"] in rear} >= {"Z-AXIS IN", "REF IN 10 MHz",
                                                            "REF OUT 10 MHz", "MAINS"}
    assert not rear & {r["id"] for r in front if r["normal_m"][2] > 0.5}
