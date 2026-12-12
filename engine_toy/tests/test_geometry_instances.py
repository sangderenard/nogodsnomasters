import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine_mesh import build_engine_mesh, build_engine_mesh_instances


def _node(identity, position, **shape):
    return {"identity": identity, "reference_position": position, "kind": "structural-member",
            "in_view": True, "material": "steel-plate", **shape}


def test_shared_geometry_keeps_each_knobs_pose_and_finish():
    knob = {"shape": "lathe", "lathe_axis": [0, 0, 1], "lathe_u": [1, 0, 0],
            "lathe_segments": 12, "lathe_flat_m": .008,
            "lathe_profile_m": [[0, 0], [0, .01], [.02, .01], [.02, 0]]}
    turned = {**knob, "lathe_axis": [1, 0, 0], "lathe_u": [0, 1, 0],
              "material": "aluminium", "thermal_group": "heatsink"}
    wider = {**knob, "lathe_profile_m": [[0, 0], [0, .012], [.02, .012], [.02, 0]]}
    graph = {"nodes": [_node("knob-a", [0, 0, 0], **knob),
                       _node("knob-b", [2, 3, 4], **turned),
                       _node("knob-c", [3, 3, 4], **wider)], "edges": []}

    first, second, third = build_engine_mesh_instances(graph)
    assert first.geometry is second.geometry
    assert first.geometry is not third.geometry
    assert second.name == "node_knob-b"
    assert second.declared_material == "aluminium"
    assert second.thermal_group == "heatsink"
    assert tuple(second.translation) == (2, 3, 4)
    assert not first.geometry[0].flags.writeable
    assert not first.frame.flags.writeable
    assert not second.translation.flags.writeable
    np.testing.assert_array_equal(second.normals, first.normals[:, [2, 0, 1]])
    flat, _ = build_engine_mesh(graph)
    for part, (a, b) in zip((first, second, third), flat.part_ranges, strict=True):
        np.testing.assert_allclose(part.vertices.reshape(-1, 3, 3), flat.tri_vertices()[a:b], rtol=0, atol=2e-14)
        # Flat-cut facet normals were formed from world-space vertex
        # differences. Subtracting the translated coordinates loses a few
        # ulps before normalizing the small facets.
        np.testing.assert_allclose(part.normals.reshape(-1, 3, 3), flat.tri_normals()[a:b], rtol=0, atol=1e-12)


def test_boxes_and_rings_share_local_geometry_across_rotations():
    turned = [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]
    ring = {"shape": "ring", "ring_outer_radius_m": .04, "ring_inner_radius_m": .03}
    graph = {"nodes": [_node("box-a", [0, 0, 0], body_half_extent_m=[.1, .3, .2]),
                       _node("box-b", [1, 0, 0], body_half_extent_m=[.1, .3, .2], box_axes=turned),
                       _node("ring-a", [0, 0, 0], **ring),
                       _node("ring-b", [1, 0, 0], ring_axis=[1, 0, 0], **ring)], "edges": []}
    parts = build_engine_mesh_instances(graph)
    assert parts[0].geometry is parts[1].geometry
    assert parts[2].geometry is parts[3].geometry
    expected, _ = build_engine_mesh(graph)
    np.testing.assert_allclose(np.concatenate([p.vertices for p in parts]), expected.vertices, rtol=0, atol=1e-14)
    np.testing.assert_allclose(np.concatenate([p.normals for p in parts]), expected.normals, rtol=0, atol=1e-14)
