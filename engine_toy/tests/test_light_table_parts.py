"""Light-table parts build ordinary machine graphs that engine_mesh draws."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import engine_mesh  # noqa: E402
import light_table_parts as ltp  # noqa: E402


def _mesh(machine):
    graph = machine.build_graph()
    static, moving = engine_mesh.build_engine_mesh(graph)
    return graph, engine_mesh.merge_engine_meshes([static, moving])


def _ports(graph):
    return {p["port_role"]: p for n in graph["nodes"] for p in n.get("ports", ())}


@pytest.mark.parametrize("key", sorted(ltp.LIGHT_TABLE_PARTS))
def test_part_stands_on_its_origin(key):
    machine = ltp.LIGHT_TABLE_PARTS[key]()
    assert machine.identity == key
    graph, mesh = _mesh(machine)
    if mesh.n_triangles == 0:
        # a bare optic: no body, only its declared prescription
        assert all(n.get("drawn_by") == "studio-optic" for n in graph["nodes"])
        v = np.concatenate([np.asarray(n["optic"]["vertices_m"], float) for n in graph["nodes"]])
    else:
        v = mesh.tri_vertices().reshape(-1, 3)
    assert abs(v[:, 1].min()) < 1e-12              # the contact face is Y = 0
    contacts = [p for n in graph["nodes"] for p in n.get("ports", ())
                 if p["port_role"] == "ground-anchor"]
    assert contacts and all(abs(p["position"][1]) < 1e-12 and p["direction"] == [0.0, -1.0, 0.0]
                            for p in contacts)
    # contact joints draw nothing of their own: only declared members do
    drawn = set(mesh.part_names)
    assert not any(e.get("in_view") is False and "edge_" + e["identity"].replace(".", "_") in drawn
                   for e in graph["edges"])


def test_table_stand_is_the_studio_stand():
    u = ltp.STUDIO_UNIT_M
    graph, _ = _mesh(ltp.table_light_stand())
    post = next(n for n in graph["nodes"] if n["identity"].endswith(".post"))
    # marble_table_lights.js: base 0.27 and post 0.14 below the fixture centre
    assert math.isclose(post["fixture_centre_m"][1], 0.28 * u)
    assert math.isclose(post["reference_position"][1], 0.14 * u)
    assert math.isclose(_ports(graph)["fixture-mount"]["position"][1], 0.26 * u)


def test_gimbal_pitch_axis_passes_through_the_seat():
    graph, mesh = _mesh(ltp.gimbal_mount())
    ports = [p for n in graph["nodes"] for p in n.get("ports", ())]
    seat = next(p for p in ports if p["port_role"] == "payload-seat")
    pitch = [p for p in ports if p["port_role"] == "pitch-axis"]
    assert len(pitch) == 2
    for p in pitch:
        assert p["joint"] == "pinned-clevis" and p["joint_axis"] == (1.0, 0.0, 0.0)
        assert math.isclose(p["position"][1], seat["position"][1])
        assert p["position"][2] == seat["position"][2] == 0.0
    # the beam passes the ring bore: no triangle crosses the axis inside the seat radius
    v = mesh.tri_vertices().reshape(-1, 3)
    near_axis = np.hypot(v[:, 0], v[:, 1] - seat["position"][1]) < seat["radius_m"] - 1e-9
    assert not near_axis.any()


def test_housing_is_an_sm1_tube_with_its_rings_clipping_the_beam():
    graph, mesh = _mesh(ltp.optical_housing("SM1L10"))
    cell = next(n for n in graph["nodes"] if n["identity"].endswith(".cell"))
    assert cell["thickness_m"] == pytest.approx(26.2e-3)              # SM1L10 L
    assert cell["inner_radius_m"] == pytest.approx(0.5 * 1.035 * 0.0254)  # SM1 bore
    seat = cell["optic_seat"]
    assert seat["radius_m"] == pytest.approx(0.0127)
    ports = _ports(graph)
    for end in ("beam-back", "beam-front"):
        assert ports[end]["kind"] == "optical-aperture" and not ports[end]["mating"]
        assert ports[end]["radius_m"] == pytest.approx(seat["clear_radius_m"])
    v = mesh.tri_vertices().reshape(-1, 3)
    cy = seat["centre_m"][1]
    assert not (np.hypot(v[:, 0], v[:, 1] - cy) < seat["clear_radius_m"] - 1e-9).any()
    rows = ltp.scale_context_rows(graph)
    assert rows.shape == (2, 8) and (rows[:, 7] == 1.0).all()           # two wave contexts
    assert np.allclose(rows[:, 1], cy) and rows[0, 2] < 0.0 < rows[1, 2]
    with pytest.raises(ValueError):
        ltp.optical_housing("SM1L03", optic_thickness_m=6e-3)            # 8.4 mm: no room


def test_laser_module_emits_coherently_through_its_bezel():
    graph, mesh = _mesh(ltp.laser_module())
    (identity, emitter), = ltp.emitters(graph)
    assert emitter["profile"] == "laser_532nm_green" and emitter["coherent"]
    assert emitter["beam_diameter_m"] == pytest.approx(3.5e-3)
    can = next(n for n in graph["nodes"] if n["identity"].endswith(".can"))
    assert 2 * can["outer_radius_m"] == pytest.approx(11e-3)
    assert can["thickness_m"] == pytest.approx(72.8e-3)
    bezel = next(n for n in graph["nodes"] if n["identity"].endswith(".bezel"))
    (ap,) = bezel["apertures"]
    assert ap["radius_m"] > 0.5 * emitter["beam_diameter_m"]
    # the emitting face is inside the can, behind the bezel
    assert emitter["face_center_m"][2] <= ap["center_m"][2] - 0.5 * ap["depth_m"] + 1e-12
    assert any(n == "node_" + identity.replace(".", "_") for n in mesh.part_names)
    assert ltp.scale_context_rows(graph).shape == (1, 8)


def test_post_mount_is_the_ba1_ph2_stack():
    graph, _ = _mesh(ltp.post_mount(post_top_m=0.0762))
    base = next(n for n in graph["nodes"] if n["identity"].endswith(".base"))
    assert 2 * base["body_half_extent_m"][1] == pytest.approx(0.375 * 0.0254)
    assert _ports(graph)["fixture-mount"]["position"][1] == pytest.approx(0.0762)
    with pytest.raises(ValueError):
        ltp.post_mount(post_top_m=0.05)                                  # below the PH2 top
