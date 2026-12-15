from math import pi

import pytest

import pcb
from fittings import ATM_PA
from garden_shed import (
    IrrigationCard, garden_shed, irrigation_card_row, irrigation_card_step, place_supported,
    sprinkler_programmer,
)
from house_config import HousePlan
from house_terrain import yard_tiles
from light_table_parts import _port
from light_table_scene import yaw
from room_parts import _box
from studio_property import _inventory_parts


@pytest.mark.parametrize("wall", [False, True])
def test_one_case_holds_twenty_slots_and_shovel_is_a_portable_item(wall):
    graph = garden_shed(wall_programmer=wall, slots=20, populated=(3, 17)).build_graph()
    nodes = {node["identity"]: node for node in graph["nodes"]}
    sockets = [node["irrigation_slot"]["number"] for node in nodes.values() if "irrigation_slot" in node]
    assert sorted(sockets) == list(range(1, 21))
    assert sorted(node["irrigation_card_slot"] for node in nodes.values() if node.get("irrigation_installed")) == [3, 17]
    electrical = nodes["programmer/sprinkler-programmer.back"]["pcb_machine"]
    assert [board["name"] for board in electrical["boards"]] == ["slot_3", "slot_17"]
    machine = pcb.machine_from_record(electrical)
    pcb.check_python_chips(machine)
    assert set(machine.chips()) == {"watering_3","watering_17"}
    inputs = {f"watering_{slot}.{name}": value for slot,start in ((3,0.),(17,60.))
              for name,value in {"area_m2":10.,"start_s":start,"duration_s":30.,
                                 "elapsed_s":0.,"dt":2.,"flow_kg_s":.5,
                                 "pressure_pa":ATM_PA+80_000}.items()}
    fields = pcb.tick(machine,{},inputs,{})
    assert fields["watering_3.applied_l"] == pytest.approx(1.)
    assert fields["watering_17.applied_l"] == 0
    docks = [edge for edge in graph["edges"] if edge["identity"].startswith("programmer.mount_")]
    assert len(docks) == (1 if wall else 4)
    assert sum(node.get("part_role") == "machine-foot" for node in nodes.values()) == 4
    shovel, = [part for part in _inventory_parts(nodes) if part["label"] == "Garden shovel"]
    meter, = [part for part in _inventory_parts(nodes) if part.get("interaction_tool")=="multimeter"]
    assert meter["workpiece"]
    sensor, = [pcb.machine_from_record(nodes[key]["pcb_machine"]) for key in meter["members"]
               if "pcb_machine" in nodes[key]]
    assert sensor.chips()["pickup"].source=="gaussian_current.law"
    assert shovel["workpiece"]
    assert len(shovel["members"]) == 2
    assert shovel["rest_origin"][1] == pytest.approx(.20)


def test_card_mount_and_shelf_requirements():
    with pytest.raises(ValueError, match="numbered slot"):
        sprinkler_programmer(4, populated=(2, 2))
    plan = HousePlan(garden_programmer="shelf", garden_slots=20)
    edited = plan.seat_garden_card(20,installed=True).seat_garden_card(1,installed=False)
    assert plan.garden_cards == (1,)
    assert edited.garden_cards == (20,)
    shelf = _box("shelf",(-.2,.95,-.2),(.2,1.,.2),"galvanized-steel")
    _port(shelf,"seat","machine-support",(0.,1.,0.),(0,1,0),.02)
    with pytest.raises(ValueError, match="overhangs"):
        place_supported("programmer",sprinkler_programmer(4),shelf.ports[0],"shelf-footprint",extent=(.05,.05))
    wall = _box("wall",(-.2,.6,-.2),(.2,1.4,0.),"galvanized-steel")
    _port(wall,"seat","machine-support",(0.,1.,0.),(0,0,1),.02)
    with pytest.raises(ValueError, match="does not face"):
        place_supported("programmer",sprinkler_programmer(4),wall.ports[0],"wall-mount",
                        rotation=yaw(pi))


def test_irrigation_cards_keep_independent_totals_and_split_at_midnight():
    late = IrrigationCard(20, 86395, 12)
    later = IrrigationCard(10, 10, 8)
    pressure = ATM_PA + 80_000
    first, depth = irrigation_card_step(late, 86398, 7, .5, pressure, 3.)
    second, _ = irrigation_card_step(later, 86398, 7, .5, pressure, 11.)
    assert (first, depth, second) == pytest.approx((6.5,.325,11.))
    assert irrigation_card_row(20, 86395, 12, 86398, 7, .5, pressure, 3.) == pytest.approx((depth,first))
    assert irrigation_card_step(late, 86398, 7, .5, ATM_PA, 3.)[0] == 3.


def test_block_brush_changes_one_quantized_tile():
    tiles = list(yard_tiles(-1.2, 1.2, -1.2, 1.2, ((.25,-.25,.25,-.125,"block"),), 0))
    assert [tile for tile in tiles if tile[-1]] == [(0.,.5,-.5,0.,-.125)]
