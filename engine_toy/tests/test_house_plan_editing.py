import json
from dataclasses import replace

import numpy as np
import pytest

from building_parts import GRADE, basement_footprints, dwelling_footprint, yard_ground
from house_config import HousePlan, customize_room
from house_parts import domestic_room
from house_terrain import rectangle_area, surface_heave, thermal_erosion
from house_walk import _collision_boxes, _surface
from light_table_scene import Placement


def test_wall_edits_expand_open_ground_and_survive_save(tmp_path):
    original = HousePlan()
    assert original.move_wall("vestibule", "front", .75, expand_lot=False).vestibule_depth == original.vestibule_depth
    with pytest.raises(ValueError, match="no movable dimension"):
        original.move_wall("living_room", "west", .75, expand_lot=True)
    assert original.move_wall("garage", "east", -3).garage_width == 3.8
    edited = original.move_wall("vestibule", "front", .75)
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
    with pytest.raises(ValueError,match="meets another room"):
        plan.place_furniture("living_room","table","dining-table",[5.3,0.,0.],0.,expand_room=True)
    expanded = plan.place_furniture("garage","table","dining-table",[5.3,0.,0.],0.,expand_room=True)
    assert expanded.garage_width == pytest.approx(6.1)
    wider_room = Placement("garage", domestic_room("garage", expanded.garage_width), (0, 0, 0))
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


def test_shared_partitions_stop_before_neighbor_and_keep_other_boundaries():
    base = HousePlan()
    for room in ("kitchen","living_room"):
        assert base.move_wall(room,"east",3.) is base
        inward = base.move_wall(room,"east",-.2)
        np.testing.assert_allclose(basement_footprints(inward),basement_footprints(base),atol=1e-8)
        assert not inward.basement_cuts


def test_regional_press_fills_cavities_and_conserves_soil_and_stone(tmp_path):
    base = replace(HousePlan(),subsurface_regions={"lab-front":{"profile":"clay","cavity_m3":1.}})
    pressed = base.move_wall("clinical_lab","front",1.,elapsed_s=10.)
    assert pressed.lab_extension_m-base.lab_extension_m == pytest.approx(.18)
    cut, = pressed.basement_cuts
    volume = rectangle_area(cut["footprint_m"])*GRADE
    assert cut["soil_m3"]+cut["stone_m3"] == pytest.approx(volume)
    assert cut["cavity_m3"] == 1.
    (left,right,_,_),_,_,front = dwelling_footprint(pressed)
    receiver = (left,right,front,front+3.)
    mound = dict(surface_heave(pressed.basement_cuts,{"lab-front":receiver},(receiver,)))
    assert sum(rectangle_area(rect)*rise for rect,rise in mound.items()) == pytest.approx(volume-1.)
    stepped = base
    for _ in range(10):
        stepped = stepped.move_wall("clinical_lab","front",1.,elapsed_s=1.)
    assert stepped.lab_extension_m == pytest.approx(pressed.lab_extension_m)
    assert stepped.subsurface_map({"lab-front":receiver})["lab-front"]["surface_heave_m3"] == pytest.approx(volume-1.)

    path = tmp_path/"house-plan.json"
    pressed.save(path)
    restored = HousePlan.load(path)
    pulled = restored.move_wall("clinical_lab","front",-.10)
    returned = pulled.move_wall("clinical_lab","front",.10)
    assert returned.basement_cuts == tuple(restored.basement_cuts)
    next_press = returned.move_wall("clinical_lab","front",.10)
    assert len(next_press.basement_cuts) == 2
    assert next_press.basement_cuts[-1]["cavity_m3"] == 0.

    # Retreating an existing room exposes a void even before the first new cut.
    void = base.move_wall("clinical_lab","front",-.25)
    assert not void.move_wall("clinical_lab","front",.25).basement_cuts


def test_mound_reaches_the_walkable_yard_only_after_cavities_fill():
    base = replace(HousePlan(),subsurface_regions={"lab-front":{"cavity_m3":5.}})
    first = base.move_wall("clinical_lab","front",.1)
    assert not list(surface_heave(first.basement_cuts,{"lab-front":(0,4,5,8)},((0,4,5,8),)))
    after = first.move_wall("clinical_lab","front",.5)
    yard = yard_ground((0,4,0,4),(-2,10,-4,10),(0,4,4,5),(80,80),
                       basement_cuts=after.basement_cuts,heave_receivers={"lab-front":(0,4,5,8)})
    nodes = {node["identity"]: node for node in yard.build_graph()["nodes"]}
    raised = {name for name,node in nodes.items() if node.get("edited_terrain") and _surface(node)["polygon_m"][0][1]>.01}
    assert raised
    assert raised <= {box["part"] for box in _collision_boxes(nodes)}


def test_garage_wall_pushes_earth_where_its_basement_grows():
    base = HousePlan()
    edited = base.move_wall("garage","east",.5)
    assert edited.garage_width == pytest.approx(base.garage_width+.5)
    assert dwelling_footprint(edited)[1][1] == pytest.approx(dwelling_footprint(base)[1][1])
    footprint_depth = sum(front-back for _,_,back,front in basement_footprints(base))
    displaced = sum(cut["soil_m3"]+cut["stone_m3"] for cut in edited.basement_cuts)
    assert displaced == pytest.approx(.5*footprint_depth*GRADE)
    assert {cut["region"] for cut in edited.basement_cuts} == {"garage-east"}


def test_basement_press_stops_at_fixed_lot_or_extends_open_ground():
    base = HousePlan()
    lot_limit = dwelling_footprint(base)[1][3]
    stopped = base.move_wall("clinical_lab","front",30.,expand_lot=False)
    expanded = base.move_wall("clinical_lab","front",30.)
    assert dwelling_footprint(stopped)[3] == pytest.approx(lot_limit-3.)
    assert dwelling_footprint(expanded)[3] == pytest.approx(dwelling_footprint(base)[3]+30.)
    assert dwelling_footprint(expanded)[1][3] > lot_limit
