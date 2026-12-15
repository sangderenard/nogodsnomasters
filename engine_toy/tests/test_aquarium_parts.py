from math import pi

import numpy as np
import pytest

from aquarium_parts import (
    AquariumSection, POND_SECTION_ID, append_aquarium_walk, aquarium_section,
    install_pond_aquarium, porthole_hatch, pond_aquarium_survey,
)
from house_config import HousePlan
from house_walk import _collision_boxes, _supported
from light_table_scene import Placement, compose, yaw


def test_pressure_hatch_has_real_glazing_and_one_hinged_collision_leaf():
    state=porthole_hatch(locked=True).build_graph()
    nodes={node["identity"]:node for node in state["nodes"]}
    leaf=nodes["leaf"]
    assert leaf["door_lock"]["locked"]
    assert leaf["joint"]["limit_deg"]==[0.,106.]
    assert nodes["leaf.porthole"]["material"]=="laminated-glass"
    assert nodes["leaf.bronze_retainer"]["material"]=="brass"
    collision=[box for box in _collision_boxes(nodes) if box["moves"]]
    assert [box["part"] for box in collision]==["leaf"]
    pivot=np.asarray(leaf["reference_position"])+leaf["joint"]["origin_offset"]
    center=np.asarray(leaf["reference_position"])
    opened=np.asarray(yaw(106.*pi/180.))
    moved_center=pivot+opened@(center-pivot)
    moved_half=np.asarray(leaf["body_half_extent_m"])@np.abs(opened.T)
    assert moved_center[0]+moved_half[0]<-.25  # clear after swing, plus passage margin


def test_placed_aquarium_slopes_to_a_supported_viewing_chamber():
    spec=AquariumSection(radius_m=2.15,height_m=2.52,drop_m=3.20)
    origin=np.array([11.,-.20,9.])
    machine=aquarium_section(spec)
    graph=compose([Placement("aquarium_first",machine,origin,yaw(pi/2))])
    required=spec.excavation()
    nodes=graph["nodes"]
    lower=next(p for n in nodes for p in n.get("ports",[]) if p.get("port_role")=="aquarium-collar-bottom")
    assert lower["position"]==pytest.approx(origin+[0.,required["collar_bottom_y_m"],0.])
    assert sum(node.get("aquarium_view_window",False) for node in nodes)>=spec.arc_segments
    assert any(node.get("aquarium_extension_blank") for node in nodes)
    deck_height=origin[1]+spec.drop_m
    walk={"floor_surfaces":{"pond_path":[{"part":"path","polygon_m":[
                [-10.,deck_height,4.],[11.,deck_height,4.],[11.,deck_height,12.],[-10.,deck_height,12.],
            ]}]},
          "connections":[],"collision_boxes":[],"room_contracts":{"pond_path":{"floor_parts":["path"],"interfaces":[]}}}
    append_aquarium_walk(graph,walk,"aquarium_first",approach_zone="pond_path")
    stairs,hatch=walk["connections"]
    assert stairs["kind"]=="stair"
    assert len(stairs["treads"])==spec.steps
    rise=-np.diff(np.asarray(stairs["path_m"])[:,1])
    assert (rise>=0).all() and rise.max()<=.17 and sum(rise)==pytest.approx(spec.drop_m)
    assert hatch["kind"]=="door" and hatch["to"]=="aquarium_first_chamber"
    assert hatch["threshold_m"]==pytest.approx(origin+[-spec.portal_plane,0.,0.])
    assert any(part["part"]==hatch["door"]["part"] and part["moves"] for part in walk["collision_boxes"])
    assert _supported(walk["floor_surfaces"][hatch["to"]],origin)==pytest.approx(origin[1])


def test_chamber_rejects_an_unreachable_hatch_or_insufficient_headroom():
    with pytest.raises(ValueError,match="walkable hatch"):
        AquariumSection(height_m=2.10)
    with pytest.raises(ValueError,match="walkable hatch"):
        AquariumSection(door_width_m=2.05)


def test_surveyed_plan_keeps_the_chamber_in_the_lattice_and_connects_the_yard(tmp_path):
    graph={"site":{"grade_y_m":3.},"edges":[],"nodes":[
        {"identity":"estate_garden/pond-floor","part_role":"pond-floor",
         "reference_position":[43.18,2.715,.95],"lathe_axis":[0,1,0],"lathe_profile_m":[[.028,1.69]]},
        {"identity":"estate_garden/garden.east_middle_walk","reference_position":[38.46,2.97,4.],
         "body_half_extent_m":[.68,.03,7.],"box_axes":np.eye(3).tolist()},
        {"identity":"site/soil","part_role":"yard-soil",
         "reference_position":[43.,1.,5.],"body_half_extent_m":[2.,2.,5.],"box_axes":np.eye(3).tolist()},
    ]}
    proposal=pond_aquarium_survey(graph)
    low,high=proposal["chamber_clearance_m"]
    assert np.all(np.array(low)>[40.78,-2.057,-1.45])
    assert np.all(np.array(high)<[45.58,2.743,3.35])
    assert proposal["entrance_clearance_m"][1][2]==pytest.approx(3.35)
    assert proposal["yard_stair_cut_m"][1][2]>3.35
    assert proposal["shell_allowable_pa"]==80000.
    assert pond_aquarium_survey(graph,{"site":1,"shell_allowable_pa":60000.})["shell_allowable_pa"]==60000.
    plan=HousePlan().install_pond_aquarium({"site":1})
    path=tmp_path/"house-plan.json"
    plan.save(path)
    loaded=HousePlan.load(path)
    with pytest.raises(ValueError,match="already installed"):
        loaded.install_pond_aquarium({"site":1})
    assert install_pond_aquarium(graph,loaded.pond_aquarium)==proposal
    from house_walk import _surface

    ground=[_surface(node) for node in graph["nodes"] if node["identity"].endswith("/walk")
            or node["identity"]=="estate_garden/garden.east_middle_walk"]
    walk={"floor_surfaces":{"east_courtyard":ground},"connections":[],"collision_boxes":[],
          "room_contracts":{"east_courtyard":{"floor_parts":[],"interfaces":[]}}}
    append_aquarium_walk(graph,walk,POND_SECTION_ID,approach_zone="east_courtyard")
    assert [link["kind"] for link in walk["connections"]]==["stair","door"]
