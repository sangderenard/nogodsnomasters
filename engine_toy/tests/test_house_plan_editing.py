import json

import numpy as np
import pytest

from building_parts import yard_ground
from house_config import HousePlan, customize_room
from house_parts import domestic_room
from house_terrain import thermal_erosion
from house_walk import _collision_boxes, _surface
from light_table_scene import Placement


def test_wall_edits_expand_only_when_requested_and_survive_save(tmp_path):
    original = HousePlan()
    with pytest.raises(ValueError, match="space beyond"):
        original.move_wall("vestibule", "front", .75)
    with pytest.raises(ValueError, match="no movable dimension"):
        original.move_wall("living_room", "west", .75, expand_lot=True)
    with pytest.raises(ValueError, match="garage_width"):
        original.move_wall("garage", "east", -3)
    edited = original.move_wall("vestibule", "front", .75, expand_lot=True)
    edited = edited.place_furniture("living_room", "table", "dining-table", [2., 0., 0.], 45.)
    first, second = tmp_path / "map.json", tmp_path / "restored.json"
    edited.save(first)
    restored = HousePlan.load(first)
    restored.save(second)
    assert json.loads(first.read_text()) == json.loads(second.read_text())
    assert restored.setbacks_m[3] == pytest.approx(restored.vestibule_depth + .3)
    assert original.items == {}


def test_placed_furniture_uses_rotated_bounds_and_rejects_penetration():
    room = Placement("living_room", domestic_room("living-room", 5., back=-3., front=3.), (0, 0, 0))
    plan = HousePlan().place_furniture("living_room", "table", "dining-table", [.5, 0., 0.], 90.)
    document = customize_room(room, plan).machine.document
    assert "table" in document["room"]["contents"]
    for position, yaw in [([.5, 0, 0], 0), ([2, -.01, 0], 0), ([2, 2.2, 0], 0)]:
        changed = plan.place_furniture("living_room", "table", "dining-table", position, yaw)
        assert len(changed.items["living_room"]) == 1
        with pytest.raises(ValueError, match="crosses a wall, floor or ceiling"):
            customize_room(room, changed)
    expanded = plan.place_furniture("living_room", "table", "dining-table", [5.3, 0., 0.], 0.,
                                    expand_room=True)
    assert expanded.living_width == pytest.approx(6.1)
    wider_room = Placement("living_room", domestic_room("living-room", expanded.living_width), (0, 0, 0))
    assert "table" in customize_room(wider_room, expanded).machine.document["room"]["contents"]


def test_thermal_erosion_conserves_material_and_edited_turf_has_collision():
    before = [[0., 0., 0.], [0., .75, 0.], [0., 0., 0.]]
    after = thermal_erosion(before, 4, (.5, .5))
    assert after.sum() == pytest.approx(np.sum(before))
    assert after[1, 1] < .75
    yard = yard_ground((0, 4, 0, 4), (-2, 6, -2, 6), None, (50, 50),
                       terrain_brushes=((-1, 2, .9, .24),), erosion_passes=4)
    nodes = {node["identity"]: node for node in yard.build_graph()["nodes"]}
    edited = {name: node for name, node in nodes.items() if node.get("edited_terrain")}
    assert edited
    colliders = {collider["part"]: collider for collider in _collision_boxes(nodes)}
    assert edited.keys() <= colliders.keys()
    assert any(_surface(node)["polygon_m"][0][1] > .02 for node in edited.values())
