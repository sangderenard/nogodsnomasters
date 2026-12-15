from dataclasses import asdict

import numpy as np
import pytest

from chip_programmer import export_programmer, programmer_machine
from house_config import HousePlan
from house_openings import apply_openings, edit_opening
from house_terrain import rectangle_area
from house_wall_geometry import apply_wall_edits, bounds, press_wall, preview_tiles, wall_controls


def room_graph(*, neighbor=None):
    def room(at):
        return {"size_m":[3.,2.8,4.],"at_m":at,"rotation":np.eye(3).tolist()}

    rooms={"workshop":room([0.,0.,0.])}
    if neighbor is not None:
        rooms["store"]=room([neighbor,0.,0.])
    wall={"identity":"wall","room_id":"workshop","room_finish":"walls",
          "reference_position":[3.,1.4,2.],"body_half_extent_m":[.06,1.4,2.],
          "box_axes":np.eye(3).tolist()}
    return {"rooms":rooms,"nodes":[wall],"site":{"lot_m":[[-5.,-5.],[12.,10.]],
            "grade_y_m":2.8,"lawn_bounds_m":[(3.,12.,0.,4.)],"subsurface":{
                "earth":{"underground_bounds_m":[3.,12.,0.,4.],"profile":"clay","cavity_capacity_m3":1.}
            }}}


def test_held_wall_press_stops_at_the_next_room_and_raises_displaced_soil(tmp_path):
    original=HousePlan()
    blocked=next(wall for wall in wall_controls(room_graph(neighbor=3.)) if wall["key"]=="workshop/east")
    assert press_wall(original,blocked,1.,elapsed_s=20.)==(original,0.)

    clear=next(wall for wall in wall_controls(room_graph(neighbor=3.6)) if wall["key"]=="workshop/east")
    first,distance=press_wall(original,clear,1.,elapsed_s=10.)
    assert distance==pytest.approx(.18)
    cut,=first.wall_excavation[clear["key"]]
    assert cut["cavity_m3"]==pytest.approx(1.)
    displaced=cut["soil_m3"]+cut["stone_m3"]-cut["cavity_m3"]
    assert sum(rectangle_area(rect)*(top-2.794) for rect,top in preview_tiles(first,clear))==pytest.approx(displaced)
    pressed,distance=press_wall(first,clear,1.,elapsed_s=60.)
    assert distance==pytest.approx(.42)
    assert press_wall(pressed,clear,1.)==(pressed,0.)

    path=tmp_path/"map.json"
    pressed.save(path)
    restored=HousePlan.load(path)
    assert restored.wall_edits[0]["distance_m"]==pytest.approx(.6)
    assert restored.wall_excavation[clear["key"]][0]["cavity_m3"]==1.


def test_pulled_wall_and_open_floor_follow_the_saved_geometry_without_double_excavation():
    original=HousePlan()
    graph=room_graph()
    floor={"identity":"floor","room_id":"workshop","room_finish":"floor",
           "reference_position":[1.5,-.05,2.],"body_half_extent_m":[1.5,.05,2.]}
    graph["nodes"].append(floor)
    face=next(wall for wall in wall_controls(graph) if wall["key"]=="workshop/east")
    contracted,distance=press_wall(original,face,-.2)
    assert distance==pytest.approx(-.2)
    apply_wall_edits(graph,contracted)
    assert graph["nodes"][0]["reference_position"][0]==pytest.approx(2.8)
    assert floor["reference_position"][0]+floor["body_half_extent_m"][0]==pytest.approx(2.8)
    assert graph["rooms"]["workshop"]["size_m"][0]==pytest.approx(2.8)
    reloaded=next(wall for wall in wall_controls(graph,contracted) if wall["key"]==face["key"])
    returned,distance=press_wall(contracted,reloaded,.2)
    assert distance==pytest.approx(.2)
    assert not returned.wall_excavation[face["key"]]


def test_door_cut_movement_and_removal_preserve_native_geometry_inputs(tmp_path):
    key="workshop/east"
    plan=edit_opening(HousePlan(),key,center=1.5,style="cavity")
    graph=room_graph(neighbor=3.6)
    graph["edges"]=[]
    apply_openings(graph,plan)
    opening,=graph["room_openings"]
    assert opening["leaf"] is None
    assert opening["threshold"]==[3.3,0.,1.5]
    assert sum(node.get("room_finish")=="walls" for node in graph["nodes"])==3
    sill,=tuple(node for node in graph["nodes"] if node.get("opening_floor"))
    assert bounds(sill)[1][0]==pytest.approx(3.6)
    moved=edit_opening(plan,key,center=2.6,style="door",material="aluminium",stud=(.051,.102))
    path=tmp_path/"rooms.json"
    moved.save(path)
    graph=room_graph(neighbor=3.6)
    graph["edges"]=[]
    apply_openings(graph,HousePlan.load(path))
    assert graph["room_openings"][0]["threshold"][2]==pytest.approx(2.6)
    assert any(node.get("part_role")=="door-leaf" for node in graph["nodes"])
    assert sum(node["material"]=="aluminium" for node in graph["nodes"] if "material" in node)==3
    assert not edit_opening(moved,key).door_openings

    shared=room_graph(neighbor=3.)
    shared["edges"]=[]
    apply_openings(shared,plan)
    faces={wall["key"] for wall in wall_controls(shared) if wall["has_opening"]}
    assert {key,"store/west"}<=faces


def test_rebuilding_a_live_property_reuses_only_its_matching_programmer_canvas(tmp_path, monkeypatch):
    def cannot_bind(*args, **kwargs):
        pytest.fail("Rebuilding would try to bind the live programmer's occupied LINK port")

    monkeypatch.setattr("subprocess.run",cannot_bind)
    board = programmer_machine()
    nodes = [{"identity":"placed/programmer", "pcb_machine":asdict(board)}]
    controller = board.chips()["controller"]
    port, loan = (controller.settings[key] for key in ("link_port","loan_ticks"))
    canvas = tmp_path/"running.nodus.txt"
    canvas.write_text(f"CANVAS V4\nCONTRACT_PORT chipprog 4 0 20000 1 20000 {port} {loan}\n",encoding="utf-8")
    packaged = export_programmer(nodes,tmp_path,tmp_path,existing_canvas=canvas)
    assert (tmp_path/packaged["canvas"]).read_bytes() == canvas.read_bytes()
    canvas.write_text(canvas.read_text().replace(f" {port} ",f" {port+1} "),encoding="utf-8")
    with pytest.raises(ValueError,match="disagrees with the installed LINK board"):
        export_programmer(nodes,tmp_path,tmp_path,existing_canvas=canvas)
