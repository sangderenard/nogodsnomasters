"""The Studio's optics station places exactly engine_toy's light-table machines."""
import sys
from pathlib import Path

import pytest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import light_table_parts as ltp  # noqa: E402
import optical_bench_parts  # noqa: E402
import studio_materials  # noqa: E402
import studio_parts  # noqa: E402


@pytest.fixture(scope="module")
def catalog():
    return studio_parts.studio_part_catalog()


def test_catalog_lists_every_part_and_variant(catalog):
    keys = [p["key"] for p in catalog["parts"]]
    assert catalog["schema"] == studio_parts.SCHEMA and catalog["unit"] == "m"
    assert keys == [*ltp.LIGHT_TABLE_PARTS, *optical_bench_parts.OPTICAL_BENCH_PARTS, *studio_parts.VARIANTS]


def test_fixed_programmer_exposes_machine_terminals_outside_optics_pile(catalog):
    programmer = catalog["programmer"]
    assert programmer["key"] == "stage-programmer"
    assert programmer["key"] not in {part["key"] for part in catalog["parts"]}
    roles = {port["port_role"] for port in programmer["ports"]}
    assert {"supply-input-positive", "supply-input-negative",
            "laser-0-positive", "laser-0-negative",
            "pot-0-reference", "pot-0-wiper", "pot-0-return"} <= roles
    assert programmer["triangles"]["body"]
    knobs = {body["control_role"]: index for index, body in enumerate(programmer["bodies"])
             if body["role"] == "control-knob"}
    assert set(knobs) == {"gimbal-yaw", "gimbal-pitch", "post-height"}
    assert set(knobs.values()) <= set(programmer["triangles"]["body"])


def test_every_triangle_belongs_to_a_bridged_body(catalog):
    for part in catalog["parts"]:
        t = part["triangles"]
        n = len(t["body"])
        assert len(t["vertices_m"]) == len(t["normals"]) == 9 * n, part["key"]
        drawn = set(t["body"])
        assert drawn <= set(range(len(part["bodies"]))), part["key"]
        for i, body in enumerate(part["bodies"]):
            if i in drawn:
                # the Studio draws it in the catalogue record the bridge declares
                assert body["studio_material"] == studio_materials.entry(body["material"])["studio"]
                assert body["studio_material"] is not None, (part["key"], body["identity"])
        if n == 0:
            # a bare optic: only its declared prescription
            assert all(b.get("drawn_by") == "studio-optic" for b in part["bodies"]), part["key"]


def test_lasers_carry_their_profile_on_a_drawn_emitting_body(catalog):
    by_key = {p["key"]: p for p in catalog["parts"]}
    for profile in ("laser_633nm_HeNe", "laser_532nm_green", "laser_405nm_violet",
                    "laser_450nm_blue", "laser_488nm_cyan", "laser_594nm_amber",
                    "laser_650nm_red"):
        part = by_key[f"laser-module/{profile}"]
        (index, body), = [(i, b) for i, b in enumerate(part["bodies"]) if "emitter" in b]
        assert body["emitter"]["profile"] == profile and body["emitter"]["coherent"]
        assert index in part["triangles"]["body"]


def test_adjustable_posts_align_the_lens_and_pinhole_with_the_laser(catalog):
    by_key = {part["key"]: part for part in catalog["parts"]}
    laser = by_key["laser-module/laser_633nm_HeNe"]
    laser_axis = next(body["emitter"]["face_center_m"][1]
                      for body in laser["bodies"] if "emitter" in body)
    regular = by_key["post-mount"]
    regular_top = next(port["position"][1] for port in regular["ports"]
                       if port["port_role"] == "fixture-mount")
    reference = regular_top + laser_axis
    targets = (
        ("post-mount/housing-at-laser-axis", "optical-housing/plano-convex-f100", "optic"),
        ("post-mount/pinhole-at-laser-axis", "mounted-pinhole", "apertures"),
    )
    for post_key, optic_key, kind in targets:
        post = by_key[post_key]
        top = next(port["position"][1] for port in post["ports"]
                   if port["port_role"] == "fixture-mount")
        optic = by_key[optic_key]
        body = next(body for body in optic["bodies"] if kind in body)
        local_axis = (body["optic"]["vertex_m"][1] if kind == "optic"
                      else body["apertures"][0]["center_m"][1])
        assert top + local_axis == pytest.approx(reference, abs=1e-9)


def test_declared_prism_center_meets_laser_axis_on_its_block(catalog):
    by_key = {part["key"]: part for part in catalog["parts"]}
    post = by_key["post-mount"]
    post_top = next(port["position"][1] for port in post["ports"]
                    if port["port_role"] == "fixture-mount")
    laser = by_key["laser-module/laser_633nm_HeNe"]
    laser_axis = next(body["emitter"]["face_center_m"][1]
                      for body in laser["bodies"] if "emitter" in body)
    prism = by_key["equilateral-prism"]
    sphere = next(sphere for body in prism["bodies"]
                  for sphere in body.get("context_spheres", ())
                  if sphere["role"] == "prism")
    block = by_key["optical-block/prism-at-laser-axis"]
    deck = next(port["position"][1] for port in block["ports"]
                if port["port_role"] == "deck")
    assert deck + sphere["center_m"][1] == pytest.approx(post_top + laser_axis, abs=1e-9)


def test_every_part_stands_on_one_ground_anchor_and_mounts_by_one_port(catalog):
    for part in catalog["parts"]:
        roles = [p["port_role"] for p in part["ports"]]
        assert roles.count("ground-anchor") >= 1, part["key"]
        # the station lands a part on its support's single mount port
        assert roles.count("fixture-mount") + roles.count("deck") <= 1, part["key"]


def test_machine_graph_preserves_joint_axes_and_mesh_owners(catalog):
    gimbal = next(part for part in catalog["parts"] if part["key"] == "gimbal-mount")
    graph = gimbal["graph"]
    assert graph["identity"] == gimbal["identity"] + "/machine"
    nodes = {node["identity"]: node for node in graph["nodes"]}
    assert {body["identity"] for body in gimbal["bodies"] if body["kind"] == "node"} == set(nodes)
    assert {node["motion_group"] for node in nodes.values()} == {
        "frame", "yaw", "pitch", *(f"screw-{index}" for index in range(4))}
    seat = next(port for port in gimbal["ports"] if port["port_role"] == "payload-seat")
    for index in range(4):
        screw = next(node for node in nodes.values() if node["motion_group"] == f"screw-{index}")
        axis = next(port for port in screw["ports"]
                    if port["port_role"] == f"set-screw-{index}-axis")
        radial = np.asarray(screw["reference_position"]) - np.asarray(seat["position"])
        inward = np.asarray(axis["joint_axis"])
        assert np.dot(radial, inward) < 0
        tip_radius = np.linalg.norm(radial) - 0.5 * screw["drum_length_m"]
        assert tip_radius < seat["radius_m"]
        ring = next(node for node in nodes.values() if node["identity"].endswith(".ring"))
        assert tip_radius + screw["drum_length_m"] > ring["outer_radius_m"] + .008
        assert tip_radius - screw["travel_m"][1] <= .002
    axes = {port["port_role"]: port["joint_axis"]
            for node in nodes.values() for port in node.get("ports", ())
            if port["port_role"] in {"yaw-axis", "pitch-axis"}}
    assert axes == {"yaw-axis": [0.0, 1.0, 0.0], "pitch-axis": [1.0, 0.0, 0.0]}


def test_post_height_is_a_declared_machine_slider(catalog):
    post = next(part for part in catalog["parts"] if part["key"] == "post-mount")
    nodes = {node["identity"]: node for node in post["graph"]["nodes"]}
    rod = next(node for node in nodes.values() if node.get("motion_group") == "height")
    low, high = rod["travel_m"]
    assert low < 0 < high
    port = next(port for port in rod["ports"] if port.get("port_role") == "height-axis")
    assert port["joint"] == "single-axis-slider"
    assert port["joint_axis"] == [0.0, 1.0, 0.0]
    assert any(p.get("port_role") == "height-guide" for n in nodes.values()
               for p in n.get("ports", ()))
