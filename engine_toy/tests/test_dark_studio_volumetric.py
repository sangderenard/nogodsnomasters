"""Tests for the expanded lab optical bench, Dark Studio laboratory, and
SymPy -> AbstractTensor adaptive grid volumetric light machine."""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("CABLE_DRAPE_TARGET", "python")
os.environ.setdefault("CABLE_DRAPE_REQUIRE_PREBUILT", "1")

import numpy as np
import pytest

_ENGINE_TOY = Path(__file__).resolve().parents[1]
_TURING = _ENGINE_TOY.parent / "turing"
for path in (_ENGINE_TOY, _TURING):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import dark_studio_bench as dsb  # noqa: E402
import engine_mesh  # noqa: E402
import light_table_scene as lts  # noqa: E402
import optical_bench_parts as obp  # noqa: E402
import part_motion  # noqa: E402
import studio_materials  # noqa: E402
import volumetric_light_law as vll  # noqa: E402
import volumetric_light_runtime as vlr  # noqa: E402


def _mesh(machine):
    graph = machine.build_graph()
    static, moving = engine_mesh.build_engine_mesh(graph)
    return graph, engine_mesh.merge_engine_meshes([static, moving])


@pytest.mark.parametrize("key", sorted(obp.OPTICAL_BENCH_PARTS))
def test_lab_optical_bench_part_stands_on_origin_with_bridged_materials(key):
    machine = obp.OPTICAL_BENCH_PARTS[key]()
    assert machine.identity == key
    graph, mesh = _mesh(machine)
    v = mesh.tri_vertices().reshape(-1, 3)
    assert mesh.n_triangles > 0
    assert abs(v[:, 1].min()) < 1e-9
    contacts = [p for n in graph["nodes"] for p in n.get("ports", ())
                if p["port_role"] == "ground-anchor"]
    assert contacts and all(abs(p["position"][1]) < 1e-9 and p["direction"] == [0.0, -1.0, 0.0]
                            for p in contacts)
    for node in graph["nodes"]:
        assert studio_materials.entry(node["material"]) is not None


def test_kinematic_chains_articulate_and_pose_cleanly():
    stage = obp.xyz_translation_stage()
    doc = lts.compose([lts.Placement("xyz", stage, (0.0, 0.0, 0.0))])
    art = part_motion.articulation(doc)
    joints = {j["name"]: j for j in art["joints"]}
    assert joints["xyz/xyz-translation-stage.x_stage.z_stage"]["parent"] == joints["xyz/xyz-translation-stage.x_stage"]["child"]
    assert joints["xyz/xyz-translation-stage.x_stage.z_stage.y_stage"]["parent"] == joints["xyz/xyz-translation-stage.x_stage.z_stage"]["child"]

    # Pose X by +5 mm and confirm the child Z and Y stages ride rigidly with it.
    before = {n["identity"]: np.asarray(n["reference_position"], float) for n in doc["nodes"]}
    obp.pose_bench_joint(doc, "xyz/xyz-translation-stage.x_stage", 0.005)
    after = {n["identity"]: np.asarray(n["reference_position"], float) for n in doc["nodes"]}
    for suffix in ("x_stage", "x_stage.z_stage", "x_stage.z_stage.y_stage"):
        delta = after[f"xyz/xyz-translation-stage.{suffix}"] - before[f"xyz/xyz-translation-stage.{suffix}"]
        assert np.allclose(delta, [0.005, 0.0, 0.0], atol=1e-12)

    # Mirror kinematic mount nested pitch -> yaw chain + URDF/glTF export.
    mirror_doc = lts.compose([lts.Placement("m1", obp.kinematic_mirror_mount(), (0.0, 0.0, 0.0))])
    mirror_art = part_motion.articulation(mirror_doc)
    mjoints = {j["name"]: j for j in mirror_art["joints"]}
    assert mjoints["m1/kinematic-mirror-mount.pitch_plate.yaw_cell"]["parent"] == mjoints["m1/kinematic-mirror-mount.pitch_plate"]["child"]
    assert "<robot" in part_motion.urdf(mirror_doc, "mirror_mount")
    assert part_motion.gltf(mirror_doc, "mirror_mount")["asset"]["version"] == "2.0"

    # Iris diaphragm linkage monotonically opens clear diameter and declares T4 wave context.
    narrow = obp.iris_diaphragm(0.1).build_graph()
    wide = obp.iris_diaphragm(0.9).build_graph()
    d_narrow = next(n["iris"]["clear_diameter_m"] for n in narrow["nodes"] if "iris" in n)
    d_wide = next(n["iris"]["clear_diameter_m"] for n in wide["nodes"] if "iris" in n)
    assert obp.lab_kit("iris_min_d") < d_narrow < d_wide < obp.lab_kit("iris_max_d")
    assert any(c["kind"] == "wave" for n in narrow["nodes"] for c in n.get("context_spheres", ()))


def test_dark_studio_laboratory_has_bench_tripod_camera_rack_and_t4_photo_config():
    room = dsb.dark_studio_laboratory()
    doc = room.document
    nodes = {n["identity"]: n for n in doc["nodes"]}

    # Framed tripod camera sits with pan axis under its entrance pupil.
    pupil, = (n for k, n in nodes.items()
              if k.startswith("dark_studio_camera/") and n.get("part_role") == "camera-pupil")
    eye = np.asarray(pupil["reference_position"], float)
    for part in ("dark_camera_panorama/panoramic-mount.turn",
                 "dark_camera_geared_head/geared-head.pan",
                 "dark_camera_tripod/light_table.tripod.mast_top"):
        assert np.allclose(np.asarray(nodes[part]["reference_position"])[[0, 2]], eye[[0, 2]], atol=1e-9)

    # Integrated rack carries the Adaptive Volumetric Light Processor card.
    vol_cards = [n for n in doc["nodes"] if n.get("volumetric_processor")]
    assert len(vol_cards) == 1
    assert vol_cards[0]["pcb_machine"]["boards"][0]["chips"][0]["source"] == dsb.VOLUMETRIC_ROW_SOURCE

    # Programmed laser & pot Machine cables are routed into the bench graph edges.
    cable_prefixes = {
        "optics_bench/bench-feed/",
        "optics_bench/laser-0-lead/",
        "optics_bench/laser-1-lead/",
        "optics_bench/laser-2-lead/",
        "optics_bench/pot-0-lead/",
        "optics_bench/pot-1-lead/",
        "optics_bench/pot-2-lead/",
    }
    for prefix in cable_prefixes:
        assert any(e["identity"].startswith(prefix) for e in doc["edges"]), f"missing cable {prefix}"


def test_sympy_volumetric_laws_conserve_phase_and_slab_energy():
    from src.common.tensors import AbstractTensor

    stages, _ = vll.volumetric_stages()
    with AbstractTensor.use_backend("numpy"):
        # 1. Henyey-Greenstein integrates to 1 over the sphere: 2*pi * int_{-1}^1 p(mu, g) dmu = 1.
        mu = np.linspace(-1.0, 1.0, 4096)
        for g_val in (0.0, 0.35, -0.45, 0.72):
            p = np.asarray(vll.apply_volumetric_stage(
                stages, "hg_phase",
                cos_theta=AbstractTensor.tensor(mu),
                g=AbstractTensor.tensor(np.full_like(mu, g_val)),
            ).data)
            integral = 2.0 * math.pi * float(np.trapezoid(p, mu))
            assert integral == pytest.approx(1.0, rel=1e-3)

        # 2. Hillaire slab integral matches exact analytical (1 - exp(-sigma*ds))/sigma and
        #    smoothly converges to S*ds as sigma -> 0 with zero NaN.
        for sigma_val, ds_val in ((0.0, 0.05), (1e-6, 0.05), (0.4, 0.1), (3.0, 0.25)):
            s_val = 2.5
            rad = float(np.asarray(vll.apply_volumetric_stage(
                stages, "slab_rad_next",
                accum_rad=AbstractTensor.tensor([0.0]),
                accum_trans=AbstractTensor.tensor([1.0]),
                inscatter=AbstractTensor.tensor([s_val]),
                sigma_t=AbstractTensor.tensor([sigma_val]),
                ds=AbstractTensor.tensor([ds_val]),
            ).data)[0])
            expected = s_val * (ds_val if sigma_val == 0.0 else (1.0 - math.exp(-sigma_val * ds_val)) / sigma_val)
            assert math.isfinite(rad) and rad == pytest.approx(expected, rel=1e-4, abs=1e-7)


def test_adaptive_grid_classifies_morton_sorts_greedily_packs_and_renders():
    bounds = [[1.6, 1.15, 1.2], [3.2, 1.65, 2.3]]
    beams = [
        vlr.VolumetricBeam((1.90, 1.38, 1.75), (1.0, 0.0, 0.0), 1.0, 0.008, (0.05, 1.8, 0.15), 532.0, "green"),
        vlr.VolumetricBeam((2.14, 1.38, 1.50), (0.0, 0.0, 1.0), 0.55, 0.008, (1.6, 0.08, 0.04), 633.0, "red"),
        vlr.VolumetricBeam((2.30, 1.38, 1.48), (0.2, 0.0, 0.98), 0.55, 0.008, (0.05, 0.9, 1.5), 488.0, "cyan"),
    ]
    focus = [vlr.FocusRegion((2.58, 1.38, 1.75), 0.05, "iris-t4")]
    grid = vlr.AdaptiveVolumetricGrid(bounds, (12, 4, 8), sigma_t_m_inv=0.45, scatter_albedo=0.85, asymmetry_g=0.25)
    receipt = grid.evaluate(beams, camera_eye_m=(2.5, 1.52, 2.9), focus_regions=focus)

    assert receipt["active_bricks"] > 0
    assert receipt["empty_cells_skipped"] > 0
    assert receipt["compression_ratio"] > 1.5
    # Verify Morton sorting inside each resolution bin.
    for bidx in set(b.bin_index for b in grid.bricks):
        mortons = [b.morton for b in grid.bricks if b.bin_index == bidx]
        assert mortons == sorted(mortons)
    # Verify greedy waves cover every active brick without dropping any.
    assert sum(w["used_slots"] for w in receipt["waves"]) == receipt["active_bricks"]


def test_compiled_opengl_volumetric_kernel_matches_sympy_oracle():
    bounds = [[1.73, 1.22, 1.30], [3.07, 1.58, 2.22]]
    beams = [
        vlr.VolumetricBeam((1.90, 1.384, 1.75), (1.0, 0.0, 0.0), 1.02, 0.006, (0.04, 2.20, 0.14), 532.0, "green"),
        vlr.VolumetricBeam((2.14, 1.384, 1.48), (0.0, 0.0, 1.0), 0.55, 0.006, (2.10, 0.07, 0.03), 633.0, "red"),
    ]
    focus = [vlr.FocusRegion((2.58, 1.384, 1.75), 0.045, "iris-t4")]
    eye = (2.56, 1.72, 2.68)

    g_oracle = vlr.AdaptiveVolumetricGrid(bounds, (12, 4, 8), sigma_t_m_inv=0.42, scatter_albedo=0.85, asymmetry_g=0.28)
    g_oracle.evaluate(beams, eye, focus)

    kernel = vlr.CompiledVolumetricKernel(backend="opengl")
    g_gl = vlr.AdaptiveVolumetricGrid(bounds, (12, 4, 8), sigma_t_m_inv=0.42, scatter_albedo=0.85, asymmetry_g=0.28)
    rec = g_gl.evaluate(beams, eye, focus, compiled_kernel=kernel)
    assert all(w["mode"] == "opengl" for w in rec["waves"])

    a = np.concatenate([b.ravel() for b in g_gl.brick_radiance])
    b = np.concatenate([b.ravel() for b in g_oracle.brick_radiance])
    rel_l2 = float(np.linalg.norm(a - b) / max(1e-12, float(np.linalg.norm(b))))
    assert rel_l2 < 1e-4

    # If the full OpenGL/LLVM/CUDA parity receipt exists, verify all three backends converged.
    receipt_path = Path("F:/scratch/dark-studio-volumetric/three-backend-parity/parity_receipt.json")
    if receipt_path.is_file():
        import json
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        assert receipt["voxel_parity"]["cuda_vs_llvm"]["rel_l2"] < 1e-6
        assert receipt["voxel_parity"]["cuda_vs_opengl"]["rel_l2"] < 1e-6
        assert receipt["voxel_parity"]["llvm_vs_opengl"]["rel_l2"] < 1e-6
