from collections import Counter
from math import pi

import pytest

from construction_sheet import project_wall, stock_inventory, stock_rack
from house_config import HousePlan, _occupied_bounds, customize_room
from house_parts import garage
from house_walk import _collision_boxes
from light_table_scene import Placement, yaw
from room_parts import stud_wall_sheet


def work_order():
    controls=[{"room":"garage","footprint":[6.44,14.48,-3.48,2.],
               "low":[6.44,3.,-3.48],"high":[14.48,5.76,2.]}]
    request={"site":"wall-01","at_m":[8.8,3.,1.],"yaw_deg":90,"tool":"screwdriver",
             "escrow":stud_wall_sheet()["materials"]}
    shell=Placement("garage",garage(5.48),(10.,3.,2.),yaw(pi/2))
    return controls,request,shell


def test_wall_work_order_requires_exact_escrow_and_a_screwdriver():
    controls,request,_=work_order()
    with pytest.raises(ValueError,match="exact build sheet materials"):
        project_wall(HousePlan(),controls,{**request,"escrow":{"pine-framing":18}})
    with pytest.raises(ValueError,match="Equip a screwdriver"):
        project_wall(HousePlan(),controls,{**request,"tool":"hammer"})
    with pytest.raises(ValueError,match="enough floor area"):
        project_wall(HousePlan(),controls,{**request,"at_m":[30.,3.,30.]})


def test_assembled_world_pose_round_trips_as_solid_room_geometry(tmp_path):
    controls,request,shell=work_order()
    start=HousePlan()
    plan=project_wall(start,controls,request)
    path=tmp_path/"house-plan.json"
    plan.save(path)
    finished=HousePlan.load(path)
    room=customize_room(shell,finished).machine.build_graph()
    nodes={node["identity"]:node for node in room["nodes"]}
    built=[node for node in nodes.values() if node.get("house_item")=="wall-01"]
    assert len(built)==len(stud_wall_sheet()["parts"])
    assert max(node["reference_position"][1]+node["body_half_extent_m"][1] for node in built)==pytest.approx(2.64)
    assert all(box["moves"] is False and box["item"]=="wall-01"
               for box in _collision_boxes({node["identity"]:node for node in built}))
    assert len(list(_collision_boxes({node["identity"]:node for node in built})))==len(built)
    with pytest.raises(ValueError,match="already assembled"):
        project_wall(finished,controls,request)
    overlapping=project_wall(finished,controls,{**request,"site":"wall-02"})
    with pytest.raises(ValueError,match="overlaps"):
        customize_room(shell,overlapping)
    assert not start.items


def test_garage_rack_supplies_two_exact_wall_recipes():
    stock=stock_inventory({node["identity"]:node for node in stock_rack().build_graph()["nodes"]})
    totals=Counter()
    for bundle in stock:
        totals[bundle["construction_material"]]+=bundle["construction_quantity"]
    assert totals=={name:2*count for name,count in stud_wall_sheet()["materials"].items()}


def test_axis_aligned_room_equipment_can_block_construction_without_an_axes_record():
    lower_upper,=list(_occupied_bounds([{"reference_position":[1.,2.,3.],"body_half_extent_m":[.1,.2,.3]}]))
    low,high=lower_upper
    assert low==pytest.approx([.9,1.8,2.7])
    assert high==pytest.approx([1.1,2.2,3.3])
