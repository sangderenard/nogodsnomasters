"""End-to-end verification of the Sealed Robofluid Holodeck Composite Room:
  1. SymPy/AbstractTensor -> LLVM laws & treadmill escape lockout physics
     (trapped when treadmill ON + high slew; reaches wall when OFF or low slew).
  2. Exact constant-length 4-bar automatic car-trunk wall lift kinematics &
     real Machine Sim ``hydraulics.HydraulicCircuit`` simulation.
  3. Custom-cased external 5-machine rack: PCB schematic (``pcb.plan``),
     memory bus check, zero orphaned front-panel controls, valid Studio
     materials, 3D meshing, and real House Fabricator board builds.
  4. Sealed composite room assembly + baked poses + Nodus ``CANVAS V4`` export
     via ``nodus_headless.dll`` + live ``frontend_shell.exe`` smoke test +
     ``compound_archetype.save_compound`` / ``load_compound`` / ``load_runtime``.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import sys

os.environ.setdefault("CABLE_DRAPE_TARGET", "python")
os.environ.setdefault("CABLE_DRAPE_REQUIRE_PREBUILT", "1")

import numpy as np

_ENGINE_TOY = Path(__file__).resolve().parents[1]
_REPO_ROOT = _ENGINE_TOY.parent
_TURING = _REPO_ROOT / "turing"
for _p in (_ENGINE_TOY, _TURING, _TURING / "examples", _TURING / "examples" / "meowdoku"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import engine_mesh  # noqa: E402
import light_table_scene as lts  # noqa: E402
import pcb  # noqa: E402
import robofluid_holodeck_laws as laws  # noqa: E402
import robofluid_holodeck_rack as rack_mod  # noqa: E402
import robofluid_holodeck_room as room_mod  # noqa: E402
import studio_materials  # noqa: E402


def test_trunk_wall_4bar_kinematics_preserve_arm_lengths_and_clear_aperture():
    sealed = laws.trunk_wall_kinematics("sealed")
    cracked = laws.trunk_wall_kinematics("cracked")
    lifted = laws.trunk_wall_kinematics("lifted")

    # Constant 4-bar linkage lengths across the entire lift sweep (sealed -> lifted)
    for u in np.linspace(0.0, 1.0, 21):
        p = laws.trunk_wall_kinematics(float(u))
        len_u = math.hypot(p.wall_pin_upper_xy[0] - p.pivot_upper_xy[0],
                           p.wall_pin_upper_xy[1] - p.pivot_upper_xy[1])
        len_l = math.hypot(p.wall_pin_lower_xy[0] - p.pivot_lower_xy[0],
                           p.wall_pin_lower_xy[1] - p.pivot_lower_xy[1])
        coupler = math.hypot(p.wall_pin_upper_xy[0] - p.wall_pin_lower_xy[0],
                             p.wall_pin_upper_xy[1] - p.wall_pin_lower_xy[1])
        assert abs(len_u - sealed.arm_upper_len_m) < 1e-9
        assert abs(len_l - sealed.arm_lower_len_m) < 1e-9
        assert abs(coupler - 0.82) < 1e-9

    assert abs(sealed.wall_angle_rad) < 1e-9
    assert cracked.wall_angle_rad > 0.15
    assert lifted.wall_angle_rad > 1.10
    # Lifted wall rises substantially above sealed midpoint and extends hydraulic cylinders
    assert lifted.wall_center_xy[1] > sealed.wall_center_xy[1] + 1.0
    assert lifted.cyl_stroke_m > 0.25


def test_real_hydraulic_circuit_drives_trunk_lift():
    hyd = laws.simulate_hydraulic_trunk_lift(frames=33, lift_seconds=3.5, pump_rpm=1450.0)
    assert hyd["pilot_available"] is True
    assert 50.0 < hyd["peak_pressure_bar"] <= 185.0
    assert hyd["max_stroke_m"] > 0.25
    assert np.all(np.isfinite(hyd["pressure_bar"]))
    assert np.all(np.isfinite(hyd["viscosity_cst"]))
    assert hyd["oil_temp_c"][-1] >= hyd["oil_temp_c"][0]


def test_rack_bench_plan_materials_controls_and_shader_file():
    assert rack_mod.SHADER_FRAG_PATH.is_file()
    shader_txt = rack_mod.SHADER_FRAG_PATH.read_text(encoding="utf-8")
    assert "#version 430 core" in shader_txt
    assert "uBackfaceAlpha" in shader_txt
    assert "uFresnelScale" in shader_txt

    bench = rack_mod.holodeck_pcb_bench()
    plan = pcb.plan(bench)
    assert len(plan.schedules) == 5
    assert len(plan.fifos) == 7

    for name, builder, expected_pins in (
        ("bezier", rack_mod.bezier_programmer_unit, {"gain", "damping", "slew_vmax", "c1_weight", "retract_behind"}),
        ("treadmill", rack_mod.treadmill_controller_unit, {"treadmill_en", "belt_slew", "mu_grip", "mu_slide"}),
        ("shader", rack_mod.shader_driver_unit, {"view_mode", "backface_alpha", "fresnel_refl", "corner_seam", "shadow_pass"}),
        ("hpu", rack_mod.hydraulic_hpu_unit, {"wall_release", "pump_run", "door_pose"}),
    ):
        unit = builder()
        u_doc = lts.compose([lts.Placement(name, unit, (0.0, 0.0, 0.0))])
        orphaned = []
        controls = pcb.placed_panel_controls(u_doc["nodes"], orphaned=orphaned)
        assert orphaned == [], f"{name} has orphaned controls: {orphaned}"
        assert {spec["pin"] for spec in controls.values()} == expected_pins

    # Full composite room builds clean geometry & all materials resolve in studio_materials
    for pose in ("sealed", "lifted"):
        room = room_mod.robofluid_holodeck_room(door_pose=pose)
        doc = room.document
        for node in doc["nodes"]:
            assert studio_materials.entry(node["material"]) is not None, f"Bad material {node['material']}"
        s_m, m_m = engine_mesh.build_engine_mesh(doc)
        merged = engine_mesh.merge_engine_meshes([s_m, m_m])
        assert merged.n_triangles > 2000


def test_treadmill_escape_lockout_and_fabricator_and_compound_export(tmp_path):
    shared_llvm = _REPO_ROOT / "studio-game/artifacts/robofluid-holodeck-room/llvm_build"
    summary = room_mod.export_holodeck_compound_archetype(
        output_dir=tmp_path / "holodeck_export",
        fabricate_boards=True,
        smoke_test_shell=True,
        llvm_build_dir=shared_llvm if shared_llvm.is_dir() else None,
    )
    assert summary["fabricator_board_count"] == 6
    assert summary["escape"]["trapped"]["reached_wall"] is False
    assert summary["escape"]["low_slew"]["reached_wall"] is True
    assert summary["escape"]["disabled"]["reached_wall"] is True
    assert summary["smoke"]["stayed_alive"] is True
    assert summary["smoke"]["has_missing_tool"] is False
    assert Path(summary["canvas"]).is_file()
    assert Path(summary["runtime_canvas"]).is_file()
    assert summary["mount_record"].startswith('map_mount_canvas "Sealed Robofluid Holodeck Room"')
    assert Path(summary["proof_png"]).is_file()
    assert "holodeck-trunk-poses.npz" in summary["runtime_files"]
    assert "holodeck-floor-poses.npz" in summary["runtime_files"]
