import numpy as np
import pytest

from building_parts import yard_ground
from house_config import HousePlan, customize_room
from house_parts import domestic_room
from house_terrain import thermal_erosion
from house_walk import _collision_boxes, _surface
from light_table_scene import Placement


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


def test_garden_turf_belongs_to_the_authored_room_without_crossing_its_boundary():
    rooms={"private_garden":{"bounds_xz_m":(-2,6,-2,-.8)},
           "east_courtyard":{"bounds_xz_m":(4,6,-.8,4)}}
    yard=yard_ground((0,4,0,4),(-2,6,-2,6),None,(50,50),garden_rooms=rooms)
    nodes=yard.build_graph()["nodes"]
    for room,bounds in ((name,record["bounds_xz_m"]) for name,record in rooms.items()):
        pieces=[node for node in nodes if node.get("garden_zone")==room]
        assert pieces
        for piece in pieces:
            polygon=np.asarray(_surface(piece)["polygon_m"])
            assert np.min(polygon[:,0])>=bounds[0]-1e-8 and np.max(polygon[:,0])<=bounds[1]+1e-8
            assert np.min(polygon[:,2])>=bounds[2]-1e-8 and np.max(polygon[:,2])<=bounds[3]+1e-8
