import json
import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cylinder_ports import cylinder_port_layout, deserialize_layout
from drivetrain_graph import build_drivetrain_graph
from engine_builder import build_custom_engine, build_from_block
from engine_cycle_sim import EngineCycleSim
from engine_geometry import block_half_yz_m, cylinder_sites
from engine_mesh import significant_crank_angles
from engines import CAM_PROFILE_PRESETS, CamLobe, CamProfile, get
from valve_state import ValveState
from valvetrain_parts import valve_assemblies


def test_donor_block_keeps_its_bore_and_deck_when_destroked():
    donor = get("genset-420cc-ohv-single")
    arch = donor.architecture
    build = build_from_block("test-build", "Short stroke", donor,
                             stroke_mm=arch.stroke_m * 920, cam_profile=CAM_PROFILE_PRESETS["street"])
    result = build.architecture
    assert result.bore_m == arch.bore_m
    assert result.stroke_m == pytest.approx(arch.stroke_m * 0.92)
    assert result.rod_length_m + result.crank_radius_m == pytest.approx(arch.rod_length_m + arch.crank_radius_m)
    assert build.displacement_l == pytest.approx(math.pi * result.bore_m**2 / 4 * result.stroke_m * 1000)
    assert cylinder_sites(build) == cylinder_sites(donor)
    assert block_half_yz_m(build) == block_half_yz_m(donor)
    base, base_ports = cylinder_port_layout(donor)[0]
    cylinder, ports = cylinder_port_layout(build)[0]
    assert cylinder.base == pytest.approx(base.base)
    assert cylinder.length_m == pytest.approx(base.length_m)
    for fitted, original in zip(ports, base_ports):
        assert fitted.position == pytest.approx(original.position)
    with pytest.raises(ValueError, match="bored to"):
        build_from_block("wrong-bore", "Wrong bore", donor, bore_mm=arch.bore_m * 1010)
    with pytest.raises(ValueError, match="piston travel"):
        build_from_block("long-stroke", "Excess stroke", donor, stroke_mm=arch.stroke_m * 1010)
    with pytest.raises(ValueError, match="spring binds"):
        lobe = CamLobe(50, 220, 460)
        build_from_block("oversize-cam", "Coil bind", donor, cam_profile=CamProfile(lobe, lobe))


def test_selected_cam_survives_graph_roundtrip_and_changes_running_flows():
    donor = get("genset-420cc-ohv-single")
    mild = build_from_block("test-mild", "Mild", donor, cam_profile=CAM_PROFILE_PRESETS["mild"])
    race = build_from_block("test-race", "Race", donor, cam_profile=CAM_PROFILE_PRESETS["race"])
    graph = build_drivetrain_graph(race)
    layout = deserialize_layout(json.loads(json.dumps(graph["cylinder_layout"])))
    assert layout[0][0].cam_profile == CAM_PROFILE_PRESETS["race"]
    cam = race.architecture.cam_profile
    at_peak = valve_assemblies(layout, crank_angle_deg=cam.intake.center_deg)
    assert next(a.lift_now_m for a in at_peak if a.role == "intake") == pytest.approx(cam.intake.lift_mm / 1000)
    closed = valve_assemblies(layout, crank_angle_deg=cam.intake.opening_deg - 1)
    assert next(a.lift_now_m for a in closed if a.role == "intake") == 0
    state = ValveState.from_engine(race)
    assert state.lift[state.is_intake] == pytest.approx([cam.intake.lift_mm / 1000])
    assert cam.intake.opening_deg in significant_crank_angles(graph)

    results = []
    for engine in (mild, race):
        sim = EngineCycleSim(engine)
        sim.start()
        for _ in range(8):
            sim.step(0.01)
        assert sim.state.rpm > 0
        results.append((sim._drivetrain_out["intake_flow_capacity_kg_s"],
                        sim._drivetrain_out["exhaust_flow_capacity_kg_s"]))
    assert results[1][0] > results[0][0] > 0
    assert results[1][1] > results[0][1] > 0


def test_new_engine_dimensions_drive_displacement_and_full_cycle_cam_phase():
    engine = build_custom_engine("test-new", "New", cylinders=2, banks=1, bank_angle_degrees=0,
                                 bore_mm=91, stroke_mm=78, redline_rpm=6500,
                                 cam_profile=CAM_PROFILE_PRESETS["mild"])
    assert engine.displacement_l == pytest.approx(math.pi * 0.091**2 / 4 * 0.078 * 2 * 1000)
    layout = cylinder_port_layout(engine)
    cam = engine.architecture.cam_profile
    for geometry, _ in layout:
        when = geometry.firing_angle_deg + cam.intake.center_deg
        valves = {a.cylinder: a.lift_now_m for a in valve_assemblies(layout, crank_angle_deg=when)
                  if a.role == "intake"}
        assert valves[geometry.number] == pytest.approx(cam.intake.lift_mm / 1000)
        assert list(valves.values()).count(0) == 1


def test_custom_build_uses_the_shared_catalogue_and_engine_mesh(tmp_path):
    from blank_map_render import catalogue_meshes
    from examples.meowdoku.machine_catalogue import Catalogue
    from machine_object_export import write_engine_definition

    donor = get("genset-420cc-ohv-single")
    custom = build_from_block("short-stroke-genset", "Short-stroke genset", donor,
                              stroke_mm=donor.architecture.stroke_m * 940,
                              cam_profile=CAM_PROFILE_PRESETS["street"])
    revision = write_engine_definition(tmp_path, custom)
    catalogue = Catalogue(tmp_path)
    assert catalogue.entries({"member"}) == []
    definition, = catalogue.documents({"dev"})
    assert definition["revision"] == revision
    assert definition["id"] == custom.identity
    parts = catalogue_meshes(definition["graph"], custom.identity)
    assert any("cyl1_piston" in part.name for part, _ in parts)
    assert all(row["engine_finish"] for _, row in parts)
