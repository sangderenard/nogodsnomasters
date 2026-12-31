import math

import numpy as np
import pytest

from light_table_scene import Placement, compose, port_landing, yaw
from part_motion import articulation
from room_parts import CORE, ROUGH_HEIGHT, ROUGH_WIDTH, hung_door, stud_wall


def test_wall_has_a_clear_framed_opening():
    wall = stud_wall()
    x0 = wall.document["rough_opening"]["at_m"][0]
    for part in wall.parts:
        x, y, z = part.position
        hw, hh, hd = part.half_extent_m
        assert not (x+hw > x0+1e-9 and x-hw < x0+ROUGH_WIDTH-1e-9
                    and y-hh < ROUGH_HEIGHT-1e-9 and abs(z)-hd < CORE/2-1e-9)


@pytest.mark.parametrize("swing", (-1, 1))
def test_placed_door_uses_one_fixed_pin_for_closed_and_open_poses(swing):
    rotation = yaw(-math.pi/2)
    seat = (2.43, 0.0, 1.26)
    pivots = []
    for angle in (0, 78):
        door = hung_door(open_deg=angle, swing=swing)
        at = port_landing(door, "door-frame-seat", seat, rotation)
        posed = compose([Placement("portal", door, at, rotation)])
        joints = articulation(posed)["joints"]
        joint = next(j for j in joints if j["name"] == "portal/hung-door.leaf")
        assert math.isclose(math.degrees(joint["value"]), angle, abs_tol=1e-9)
        assert "portal/hung-door.leaf.latch" in joint["parts"]
        assert "portal/hung-door.strike" not in joint["parts"]
        pivots.append(joint["origin"])
        if angle:
            leaf = next(n for n in posed["nodes"] if n["identity"] == joint["name"])
            assert swing*(leaf["reference_position"][0]-seat[0]) < -.40
    assert np.allclose(pivots[0], pivots[1])


def test_room_placement_carries_its_contents_and_leaves_other_rooms_out():
    from building_parts import assemble_rooms, photo_studio

    machine = photo_studio()
    local = next(n for n in machine.document["nodes"] if n["identity"] == "product_stage/product-stage.top")
    offset = (5.0, 3.0, 4.0)
    rotation = yaw(math.pi/2)
    actual = assemble_rooms([Placement("upper", machine, offset, rotation)]).build_graph()
    stage = next(n for n in actual["nodes"] if n["identity"] == f"upper/{local['identity']}")
    assert stage["room_id"] == "upper"
    assert np.allclose(stage["reference_position"], np.asarray(rotation) @ local["reference_position"] + offset)
    assert set(actual["rooms"]) == {"upper"}
    ids = {n["identity"] for n in actual["nodes"]}
    assert all(edge["a"] in ids and edge["b"] in ids for edge in actual["edges"])
    barn_doors = [n for n in actual["nodes"] if n.get("part_role") == "barn-door"]
    assert sum("/key_" in n["identity"] for n in barn_doors) == 8
    assert sum("/background/" in n["identity"] for n in barn_doors) == 4


def test_in_wall_branch_has_a_flat_route_mated_to_both_boxes():
    from in_wall_parts import CONDUCTORS, in_wall_branch
    from cable_bake import cable_mesh

    branch = in_wall_branch().build_graph()
    ports = {p["port_role"]: p for n in branch["nodes"] for p in n.get("ports", ())}
    assert np.allclose(ports["nm-entry"]["position"], ports["nm-entry-top"]["position"])
    assert np.allclose(ports["nm-exit"]["position"], ports["nm-entry-bottom"]["position"])
    assert np.allclose(ports["nm-entry"]["direction"], -np.asarray(ports["nm-entry-top"]["direction"]))
    assert np.allclose(ports["nm-exit"]["direction"], -np.asarray(ports["nm-entry-bottom"]["direction"]))
    jacket = next(n for n in branch["nodes"] if n.get("part_role") == "nm-b-jacket")
    section = jacket["sweep_section_ratio"]
    radius = jacket["sweep_radius_m"]
    points = np.asarray(jacket["sweep_points_m"]) + jacket["reference_position"]
    vertices, normals = cable_mesh(points, radius, 20, section_normal=(0,0,1), section_ratio=section)
    assert np.isclose(np.ptp(vertices[:, 2]), 2*radius*section)
    assert np.allclose(np.linalg.norm(normals, axis=1), 1)
    runs = [e for e in branch["edges"] if e.get("transport_domain") == "electrical"]
    assert {e["circuit_identity"] for e in runs} == set(CONDUCTORS)
    assert {e["jacket"] for e in runs} == {jacket["identity"]}


def test_house_makes_every_room_it_has_and_mates_every_service():
    from building_parts import studio_cutaway
    from studio_service_parts import FLASH_CONTROLS

    doc = studio_cutaway().document
    nodes = {n["identity"]:n for n in doc["nodes"]}
    rooms = doc["rooms"]
    assert rooms
    # Whatever rooms the house has, each is placed with a real size, and nothing is built into a room it lacks.
    for name, room in rooms.items():
        assert np.isfinite(room["at_m"]).all() and np.isfinite(room["size_m"]).all(), name
        assert (np.asarray(room["size_m"]) > 0).all(), name
    assert {n["room_id"] for n in doc["nodes"] if n.get("room_id")} <= set(rooms)
    assert np.isfinite([n["reference_position"] for n in doc["nodes"]]).all()
    # Every stair the house has is one a person can climb (IRC R311.7: width, headroom, landing, rise, going).
    for name, room in rooms.items():
        if stairs := room.get("stairs"):
            assert stairs["bottom_landing_depth_m"] >= .914 and stairs["top_landing_depth_m"] >= .914, name
            assert stairs["width_m"] >= .914 and stairs["clear_headroom_m"] >= 2.032, name
            assert stairs["riser_m"] <= .19685 and stairs["going_m"] >= .254, name
    assert all(edge["a"] in nodes and edge["b"] in nodes for edge in doc["edges"])
    routes = [edge for edge in doc["edges"] if edge.get("raceway")]
    assert all(nodes[edge["raceway"]]["pipe_run"]["material"]=="PVC" and edge["length_m"]>0 for edge in routes)
    sync = [edge for edge in routes if edge["circuit_identity"]=="sync"]
    # the sync runs start at the photo cabinet, which the stripped house leaves out
    cabinet = any(name.startswith("equipment/contents/photo_cabinet/") for name in nodes)
    assert len(sync) == (len(FLASH_CONTROLS) if cabinet else 0)
    power = [edge for edge in routes if edge["circuit_identity"] in ("dimmed_power","flash_power")]
    assert not ({e["raceway"] for e in sync} & {e["raceway"] for e in power})


@pytest.mark.parametrize("cabinet", (False, True))
def test_the_photo_sleeve_is_cut_in_both_slabs_only_for_the_cabinets_cords(monkeypatch, cabinet):
    """The hole's middle, in plan, is slab in the bright studio's floor and in the equipment room's ceiling unless the
    photo cabinet is placed to send cords up through it."""
    import power_room_parts
    from building_parts import CUTAWAY_DIVIDER, CUTAWAY_HEIGHT, GRADE, PHOTO_SLEEVE, studio_cutaway
    from photo_cabinet import photo_cabinet

    if cabinet:
        racks = power_room_parts._room_racks
        monkeypatch.setattr(power_room_parts, "_room_racks",
                            lambda **options: [*racks(**options), ("photo_cabinet", photo_cabinet())])
    nodes = studio_cutaway().document["nodes"]
    a, b, c, d = PHOTO_SLEEVE
    x, z = CUTAWAY_DIVIDER + (a+b)/2, (c+d)/2

    def slab_at(y, prefixes):
        """The slab's parts, and how many of them stand at the sleeve's middle."""
        parts = [n for n in nodes if n["identity"].startswith(prefixes) and n.get("body_half_extent_m")]
        return len(parts), sum(all(abs(p-q) < h for p, q, h in zip((x, y, z), n["reference_position"],
                                                                   n["body_half_extent_m"])) for n in parts)
    floor, over = slab_at(GRADE-.08, ("photo_studio/shell/photo-studio-shell.deck_left",
                                      "photo_studio/shell/photo-studio-shell.deck_right",
                                      "photo_studio/shell/photo-studio-shell.deck_rear",
                                      "photo_studio/shell/photo-studio-shell.deck_front") if cabinet
                          else "photo_studio/shell/photo-studio-shell.deck")
    ceiling, above = slab_at(CUTAWAY_HEIGHT+.05, "equipment/ceiling/" if cabinet else
                             "equipment/contents/shell/cutaway-shell.studio_ceiling")
    assert (ceiling, above) == ((4, 0) if cabinet else (1, 1))
    assert floor >= (4 if cabinet else 1) and over == (0 if cabinet else 1)
    assert any(n["identity"].startswith("studio_services/") for n in nodes) or not cabinet


def test_pvc_bore_and_atmospheric_vent_use_the_engine_fluid_circuits():
    from drivetrain_graph import DrivetrainSolver, FluidCircuitInputs
    from pvc_parts import drain_and_vent

    graph = drain_and_vent().document
    solver = DrivetrainSolver(graph)
    circuits = {c.circuit_identity:c for c in solver.fluid_circuits}
    assert set(circuits) == {"utility-waste","utility-vent"}
    for circuit in circuits.values():
        edge, = circuit.edges
        expected = 1000 * math.pi * edge["radius"]**2 * edge["route_length_m"]
        assert circuit.pipe_volume_l == pytest.approx(expected)
    vent = circuits["utility-vent"]
    assert vent.supply_pressure_pa == 101325
    vent.pressure_pa = 101825
    solver.fluid_system.advance(.1, FluidCircuitInputs())
    assert 101325 < vent.pressure_pa < 101825


def test_garage_poses_preserve_panel_lengths_and_move_the_open_door_above_the_aperture():
    from house_parts import GARAGE_APERTURE, GARAGE_POSES, garage_hinges

    for pose in (*GARAGE_POSES.values(),.33,.61):
        hinges=np.asarray(garage_hinges(pose))
        assert np.allclose(np.linalg.norm(np.diff(hinges,axis=0),axis=1),GARAGE_APERTURE/5)
    assert np.allclose(np.asarray(garage_hinges(0))[:,0],-.055)
    assert all(y>GARAGE_APERTURE for _,y in garage_hinges(1))


def test_house_walk_uses_room_floors_thresholds_and_both_actual_flights():
    from building_parts import studio_cutaway
    from house_blueprint import blueprint
    from house_walk import house_cameras, house_walk

    graph=studio_cutaway().document
    walk=house_walk(graph)
    bay="clinical_service_bay"
    assert graph["rooms"][bay]["parent"]=="clinical_lab"
    assert walk["room_contracts"][bay]["parent"]=="clinical_lab"
    assert all(n["room_id"]==bay for n in graph["nodes"] if n["identity"].startswith(bay+"/"))
    assert len(walk["floor_surfaces"][bay])>=1
    assert list(walk["floor_surfaces"])[-1]==bay
    rear=next(c for c in walk["connections"] if c["id"]=="bay_hall_entry")
    front=next(c for c in walk["connections"] if c["id"]=="bay_lab_entry")
    assert (rear["from"],rear["to"])==("cellar",bay) and rear["door"]
    assert (front["from"],front["to"])==(bay,"clinical_lab") and front["door"]
    assert walk["connections"][-2]==front
    lab=walk["connections"][-1]
    assert (lab["id"],lab["from"],lab["to"])==("lab_entry","rumpus_room","clinical_lab") and lab["door"]
    office=next(c for c in walk["connections"] if c["id"]=="clinical_entry")
    assert (office["from"],office["to"])==("rumpus_room",bay)
    apron=next(entry for entry in walk["connections"] if entry["id"]=="freight_apron_path")
    x=apron["threshold_m"][0]
    walls=[box for box in walk["collision_boxes"] if "divider_center" in box["part"] and box["role"]=="garden-wall"]
    assert len(walls)==2
    for wall in walls:
        center=np.asarray(wall["center_m"])
        half=np.asarray(wall["half_extent_m"])@np.abs(wall["axes"])
        assert center[0]+half[0]<=x-apron["clear_width_m"]/2+1e-6 or center[0]-half[0]>=x+apron["clear_width_m"]/2-1e-6
    assert walk["spawn"]["floor"]=="rear_path"
    assert {"bathroom","garage","bedroom_west","bedroom_east"} <= set(walk["floor_surfaces"])
    assert {entry["id"] for entry in walk["connections"] if entry["kind"]=="stair"} == {
        "basement_stair","bedroom_stair","plant_stair_lower","plant_stair_upper"}
    garage=next(entry["door"] for entry in walk["connections"] if entry["id"]=="garage_yard")
    assert garage["current_pose"]=="open" and set(garage["hinges_xy_m"])=={"closed","vent","open"}
    assert any("garage_separation/frame/" in box["part"] for box in walk["collision_boxes"])
    assert any(box["part"]=="bedroom_partition/bedroom-partition.core" for box in walk["collision_boxes"])
    for stair in ("stairwell","bedroom_stairwell"):
        assert all(any(n["identity"].startswith(f"{stair}/{fixture}/")
                       and n.get("studio_exposure",{}).get("power",0)>0 for n in graph["nodes"])
                   for fixture in ("flight_light","lower_light"))
    assert np.linalg.norm(walk["outdoor_sun"]["direction"])==pytest.approx(1)
    plan=blueprint(walk)
    assert "bedroom_partition/bedroom-partition.core" in plan
    assert "bedroom-east-shell.floor" in plan and "bathroom-shell.floor" in plan
    cameras=house_cameras(walk,overhead_azimuth=70,first_person_yaw=90)
    assert cameras["overhead"]["eye_m"]!=walk["camera"]["overhead"]["eye_m"]
    player=cameras["first_person"]
    assert np.subtract(player["target_m"],player["eye_m"])==pytest.approx([1,0,0])


def test_plant_stair_opening_and_service_hall_clearance():
    from building_parts import studio_cutaway
    from house_walk import house_walk

    graph=studio_cutaway().document
    walk=house_walk(graph)
    nodes={node["identity"]:node for node in graph["nodes"]}
    opening=next(connection for connection in walk["connections"] if connection["id"]=="plant_stair_door")
    assert opening["kind"]=="opening" and opening["door"] is None
    assert opening["clear_width_m"]==pytest.approx(1.04-.058)
    assert not any(node.get("part_role")=="door-leaf" for name,node in nodes.items()
                   if name.startswith("cellar/entry/"))
    threshold=next(surface for surface in walk["floor_surfaces"]["plant_room"]
                   if surface["part"].endswith(".floor_rear"))
    hall=walk["floor_surfaces"]["freight_hall"][0]
    assert min(point[2] for point in threshold["polygon_m"])==pytest.approx(max(point[2] for point in hall["polygon_m"]))
    assert "plant_room/shell/plant-room-shell.ceiling" in nodes
    stack=nodes[graph["cat_plant"]["exhaust_stack"]]
    points=np.asarray(stack["sweep_points_m"])+stack["reference_position"]
    cellar=graph["rooms"]["cellar"]
    front=cellar["at_m"][2]+cellar["back_m"]+cellar["size_m"][2]
    expected=front-stack["sweep_radius_m"]-.03
    riser=next((a,b) for a,b in zip(points[:-1],points[1:])
               if a[1]<cellar["at_m"][1] and b[1]>cellar["at_m"][1]+cellar["size_m"][1] and a[0]==pytest.approx(b[0]))
    assert riser[0][2]==pytest.approx(expected)
    assert riser[1][2]==pytest.approx(expected)
    assert stack["insulation"]=="calcium silicate lagging"


def test_house_recipe_builds_a_matching_walk_map_and_site():
    from building_parts import GRADE, STUDIO_HEIGHT, studio_cutaway
    from house_blueprint import blueprint
    from house_config import HousePlan
    from house_walk import house_walk

    plan=HousePlan(name="Wide house",living_width=6.1,roof_overhang=.62,
                   windows={"bedroom_west_side":"clerestory","garage_rear":"solid"},
                   finishes={"living_room":{"floor":"studio-carpet"}},
                   items={"living_room":[{"name":"shelves","machine":"bookcase","at_m":[1.1,0,-2.1],
                                          "material":"white-stucco"}]},
                   omit_beds=["bedroom_east"])
    graph=studio_cutaway(plan=plan).document
    nodes={node["identity"]:node for node in graph["nodes"]}
    for name in ("photo_studio","dark_studio","bathroom","kitchen","living_room","garage"):
        room=graph["rooms"][name]
        assert room["size_m"][1]==STUDIO_HEIGHT and room["at_m"][1]==GRADE
    ground=nodes["living_room/shell/dining-room-shell.floor"]
    assert ground["material"]=="studio-carpet"
    assert ground["body_half_extent_m"][0]==pytest.approx(3.05)
    roof=nodes["bedrooms_roof/gable-roof.rear_deck"]
    assert roof["body_half_extent_m"][0]==pytest.approx((6.1+plan.stair_width+plan.master_width)/2+.62)
    glass=[n for n in nodes.values() if n["placement"]=="bedroom_west_exterior"
           and n.get("part_role")=="window-glazing"]
    assert len(glass)==2 and all(n["reference_position"][1]>GRADE+STUDIO_HEIGHT+1.72 for n in glass)
    assert any(n.startswith("garage/shell/garage-shell.rear") for n in nodes)
    assert not any(n.startswith(("bedroom_east/bed/","garage/shell/garage-shell.rear_glazing")) for n in nodes)
    extension=nodes["photo_studio/shell/photo-studio-shell.deck_extension"]
    center=np.asarray(extension["reference_position"])[[0,2]]
    radius=np.asarray(extension["body_half_extent_m"])[[0,2]]
    turf=[n for n in nodes.values() if n.get("part_role")=="yard-grade"]
    assert turf
    for tile in turf:
        offset=np.abs(np.asarray(tile["reference_position"])[[0,2]]-center)
        extent=np.asarray(tile["body_half_extent_m"])[[0,2]]
        assert np.any(offset+1e-6>=radius+extent)
    walk=house_walk(graph)
    assert walk["home_name"]==plan.name and len(walk["site"]["lot_m"])==4
    lot=walk["site"]["lot_m"]
    assert lot[2][1]-lot[0][1]==pytest.approx(3*(4.48+plan.setbacks_m[3]+7.30))
    garden=walk["site"]["garden"]
    assert lot[1][0]-lot[0][0]>=2*plan.courtyard_width_m+41.
    trees=garden["rear_trees_xz_m"]
    left,right,back,front=garden["private_wall_bounds_xz_m"]
    assert len(trees)>=4 and all(left<x<right and back<z<front for x,z in trees)
    trunks=[box for box in walk["collision_boxes"] if box["role"]=="tree-trunk"]
    assert len(trunks)==len(trees)+1
    for x,z in trees:
        assert any(np.allclose(np.asarray(box["center_m"])[[0,2]],(x,z)) for box in trunks)
    courts=garden["courtyards"]
    assert courts["west_courtyard"]["bounds_xz_m"][1] < graph["rooms"]["generator"]["at_m"][0]
    assert courts["east_courtyard"]["bounds_xz_m"][0] > (
        graph["rooms"]["garage"]["at_m"][0]+plan.garage_width)
    assert all(court["street_wall_height_m"]<1<court["rear_wall_height_m"] for court in courts.values())
    assert garden["lab_deck_xz_m"][3]-garden["lab_deck_xz_m"][2]==pytest.approx(plan.lab_extension_m)
    assert sum(n.get("part_role")=="arbor-post" for n in nodes.values())==6
    assert all(n["material"]=="pine-framing" for n in nodes.values()
               if n.get("part_role","").startswith("arbor-"))
    assert {c["id"] for c in walk["connections"] if c["to"]=="private_garden"}=={
        "west_garden_gate","east_garden_gate","freight_lift"}
    gates={c["id"]:c["door"] for c in walk["connections"] if c.get("door") and "_court_entry" in c["id"]}
    assert len(gates)==2 and all(gate["current_deg"]>=90 for gate in gates.values())
    assert sum(n.get("home_module")=="master-bath-vanity" for n in nodes.values())==2
    assert any(n.get("home_module")=="walk-in-tub" for n in nodes.values())
    optics=graph["rooms"]["dark_studio"]
    assert optics["at_m"][0]+optics["size_m"][0]-graph["rooms"]["master_bath"]["at_m"][0]>1.0
    assert any(box["item"]=="shelves" and box["material"]=="white-stucco" for box in walk["collision_boxes"])
    assert "shelves" in blueprint(walk)


def test_enclosed_house_keeps_every_cutaway_wall_as_geometry_and_collision():
    from building_parts import studio_cutaway, studio_house
    from house_walk import house_walk

    full=studio_house().document
    section=studio_cutaway().document
    assert full["view"]=="enclosed" and section["view"]=="cutaway"
    full_nodes={n["identity"]:n for n in full["nodes"]}
    section_nodes={n["identity"]:n for n in section["nodes"]}
    walls=("generator/facade/basement-facade.front","equipment/facade/basement-facade.front",
           "photo_studio/shell/photo-studio-shell.front_sill_wall","stairwell/structure/stair-and-landing.front",
           "kitchen/shell/kitchen-shell.front_window","living_room/shell/dining-room-shell.front_window",
           "garage/shell/garage-shell.front_window")
    full_walk=house_walk(full)
    cut_walk=house_walk(section)
    cut_colliders={box["part"] for box in cut_walk["collision_boxes"]}
    assert full_walk["floor_surfaces"]==cut_walk["floor_surfaces"]
    assert {"master_bedroom","master_bath","front_path","vestibule","office",
            "clinical_lab","rumpus_room","cellar"} <= set(full_walk["room_contracts"])
    office_studio=next(link for link in full_walk["connections"] if link["id"]=="office_studio_entry")
    assert (office_studio["from"],office_studio["to"])==("office","bright_studio")
    assert office_studio["door"]["current_deg"]==0
    bay_glass={name for name,node in full_nodes.items() if name.startswith(
               "photo_studio/shell/photo-studio-shell.front_") and node.get("part_role")=="window-glazing"}
    assert len(bay_glass)==5 and bay_glass <= cut_colliders
    assert full_walk["room_contracts"]["master_bedroom"]["interfaces"]==["master_entry","master_bath"]
    for wall in walls:
        assert full_nodes[wall].get("render_primitive") is not False
        assert section_nodes[wall]["render_primitive"] is False
        assert section_nodes[wall]["reference_position"]==full_nodes[wall]["reference_position"]
        assert wall in cut_colliders
    for prefix in ("bedroom_west/shell/bedroom-west-shell","bedroom_east/shell/bedroom-east-shell"):
        for suffix in ("front_window_sill","front_window_lintel","front_window_left",
                       "front_window_right","front_window_glazing_0","ceiling"):
            part=f"{prefix}.{suffix}"
            assert full_nodes[part].get("render_primitive") is not False
            assert part in cut_colliders
            assert (section_nodes[part].get("render_primitive") is False)==suffix.startswith("front_window")
    assert "bedroom_stairwell/shell/house-stair-bay.upper_exterior" in cut_colliders
    assert "bedroom_gallery/bedroom-gallery.ceiling" in cut_colliders
    assert sum(n.get("part_role")=="gable-wall" for n in full_nodes.values())==12
    garage=next(link for link in full_walk["connections"] if link["id"]=="garage_yard")
    assert garage["door"]["current_pose"]=="closed"


def test_standalone_room_shell_has_four_walls_and_both_horizontal_faces():
    from house_parts import domestic_room

    room=domestic_room("standalone",3.8,rear_window="solid").document
    parts={node["identity"] for node in room["nodes"]}
    assert {f"shell/standalone-shell.{face}" for face in
            ("rear","front_window","east","west","floor","ceiling")} <= parts


def test_rack_routes_choose_the_nearest_lane_and_share_the_spine_only_between_rows():
    from house_trenches import rack_route

    def lane(name,level,medium,height):
        return {"id":name,"level":level,"medium":medium,"height_m":height,
                "bounds_xz_m":[0,8,0,10],"spine_x_m":1,"span_z_m":[1,8],
                "rows_xxz_m":[(1,7,3),(1,5,8)]}
    doc={"trench_contract":{"rack_paths":[lane("power","ceiling","power",2.7),
          lane("top","ceiling","data",2.8),lane("low","floor","data",-.25)]}}
    name,path=rack_route(doc,(2,.2,3.1),(6,.1,2.7))
    assert name=="low"
    np.testing.assert_allclose(path,[(2,.2,3.1),(2,-.25,3.1),(2,-.25,3),(6,-.25,3),(6,-.25,2.7),(6,.1,2.7)])
    name,path=rack_route(doc,(2,2.7,3.1),(6,2.7,8))
    assert name=="top"
    np.testing.assert_allclose(path[2:-2],[(2,2.8,3),(1,2.8,3),(1,2.8,8),(5,2.8,8)])
    assert rack_route(doc,(1,.1,2),(8.5,.1,2))==(None,None)
    assert rack_route(doc,(1,.1,2),(2,.1,2),medium="power",level="floor")==(None,None)


def test_home_utilities_keep_water_networks_separate_and_feed_solar_into_the_bank():
    from building_parts import studio_house
    from crt_law_kit import s
    from drivetrain_graph import DrivetrainSolver
    from home_services import available_solar_inputs
    from house_inventory import house_inventory
    from house_walk import house_cameras, house_walk
    from power_chain_law import PARAMS, stage_laws

    doc=studio_house().document
    nodes={n["identity"]:n for n in doc["nodes"]}
    edges={e["identity"]:e for e in doc["edges"]}
    assert not any("/exhaust/exhaust-extractor." in name for name in nodes)
    assert not any("/wash_drain/" in name for name in nodes)
    assert nodes["generator/contents/generator/generator.engine"]["reference_position"]==pytest.approx(
        [-1.02,.21,1.10])
    assert nodes["outdoor_meter/utility-meter.base"]["reference_position"][1]>3.
    assert doc["home_utilities"]["power_frame_input"]=="pv_available_a"
    screen=nodes["yard/garden.generator_screen.core"]
    assert screen["reference_position"][2]==pytest.approx(.47)
    assert all(f"yard/utility-court.bin_{i}" in nodes for i in (0,1))
    walk=house_walk(doc)
    eye=np.asarray(house_cameras(walk,overhead_azimuth=-16,overhead_elevation=61,
                                 overhead_distance=108)["overhead"]["eye_m"])
    center=np.asarray(screen["reference_position"])
    half=np.asarray(screen["body_half_extent_m"])
    for terminal in ("engine_exhaust_outlet","floor_extract_outlet"):
        at=np.asarray(nodes[f"extract/generator-extract.{terminal}"]["reference_position"])
        for offset in ((-.05,.04,-.05),(.05,.04,-.05),(-.05,.04,.05),(.05,.04,.05)):
            rim=at+offset
            hit=rim+(eye-rim)*((center[2]-rim[2])/(eye[2]-rim[2]))
            assert np.all(np.abs(hit[:2]-center[:2]) < half[:2])
    assert edges["home-service/battery_charge_positive"]["b"].endswith(".plus")
    assert edges["home-service/battery_charge_negative"]["b"].endswith(".minus")
    assert nodes["extract/generator-extract.floor_pickup"]["reference_position"][1]<.02
    assert nodes["extract/generator-extract.engine_coupling"]["connected_engine"]==(
        "generator/contents/generator/generator.engine")
    assert {edges["air/floor_extract"]["a"],edges["air/floor_extract"]["b"]}.isdisjoint(
        {edges["air/engine_exhaust"]["a"],edges["air/engine_exhaust"]["b"],
         edges["water/sanitary_vent"]["a"],edges["water/sanitary_vent"]["b"]})
    assert nodes["water/laundry-sink.body"]["reference_position"][0]>8.65
    assert edges["water/laundry_waste"]["circuit_identity"]=="floor_waste"
    trench=doc["trench_contract"]
    assert trench["covers_installed"]
    assert {"power","audio","data"}==set(trench["lanes"]["floor"])
    x0,x1,z0,z1=trench["floor_bounds_xz_m"]
    bundles=[n for n in nodes.values() if n.get("service_raceway")=="floor-trench.data"]
    paths={p["id"]:p for p in trench["rack_paths"]}
    assert {p["level"]+"."+p["medium"] for p in paths.values()}=={"floor.data","ceiling.data","ceiling.power"}
    for drop in trench["rack_drops"]:
        assert drop["circuit"]=="clinical_lab-receptacles"
        assert paths[drop["path"]]["medium"]=="power"
        assert nodes[drop["jacket"]]["service_raceway"]==drop["path"]
        legs=[edge for edge in edges.values() if drop["outlet"] in (edge["a"],edge["b"])]
        assert len(legs)==6
        assert {edge["conductor"] for edge in legs}=={"line","neutral","protective-earth"}
        assert {edge["b"] for edge in legs}=={drop["outlet"],drop["inlet"]}
        assert all(edge["jacket"] in nodes for edge in legs)
    for name in ("house_fiber/blueprint_strand","house_fiber/phong_view","house_fiber/phong_studio_view",
                 "house_fiber/phong_importance", "house_fiber/camera_status", "house_fiber/frame_orders",
                 "map_console_dvi/dvi","projection_cable/dvi","live_projection_cable/dvi"):
        part=nodes[name]
        path=paths[part["service_raceway"]]
        assert path["medium"]=="data"
        points=np.asarray(part["sweep_points_m"])+part["reference_position"]
        assert np.isclose(points[:,1],path["height_m"]).any()
        assert points[:,2].min()>z1
    for name in ("house_fiber/camera_status", "house_fiber/frame_orders"):
        line = nodes[name]["optical_fiber"]
        assert nodes[name + ".tx"]["connected_to"] == line["from"]
        assert nodes[name + ".rx"]["connected_to"] == line["to"]
        assert (edges[name + ".link"]["a"], edges[name + ".link"]["b"]) == (line["from"], line["to"])
    stem = next(name for name, node in nodes.items() if node.get("render_timing_card")).removesuffix(".render_timing")
    ribbon = stem + ".frame_ribbon"
    assert nodes[ribbon + ".socket_a"]["connected_to"] == stem + ".render_timing.J_IO"
    assert nodes[ribbon + ".socket_b"]["connected_to"] == stem + ".frame_header"
    assert edges[ribbon + ".link"]["jacket"] == ribbon + ".run_0"
    for name in ("projection_cable", "live_projection_cable"):
        link = edges[f"{name}/dvi.link"]
        assert nodes[f"{name}/desk_dvi_shell"]["connected_to"] == link["a"]
        assert nodes[f"{name}/ceiling_dvi_shell"]["connected_to"] == link["b"]
    assert not nodes["lab_vcr_dvi/dvi"].get("service_raceway")
    assert not nodes["house_fiber/camera_plan"].get("service_raceway")
    assert any(n["identity"].startswith("house_fiber/trunk_") for n in bundles)
    for cable in bundles:
        points=np.asarray(cable["sweep_points_m"])+cable["reference_position"]
        tray=(np.isclose(points[:,1],-.249) & (points[:,2]>z0) & (points[:,2]<z1))
        assert np.count_nonzero(tray)>=2
        assert np.all((points[tray,0]>=x0) & (points[tray,0]<=x1))
    room_contracts=walk["room_contracts"]
    for room in ("generator","equipment","laundry","rumpus_room","clinical_lab"):
        assert any("_trench_cover" in part for part in room_contracts[room]["floor_parts"])
    sump=edges["water/trench_sump"]
    assert nodes[sump["b"]]["reference_position"][1]<trench["drain_m"][1]
    assert all(edges[f"home-service/{edge}"]["circuit_identity"]==medium for edge,medium in (
        ("den_lab_audio","balanced-audio"),("coax_drop","utility-coax"),
        ("clinical_lab_data","ethernet"),("lab_backed_bus","isolated-lab-ac")))
    water=[e for e in edges.values() if e["identity"].startswith("water/")]
    terminals={node for e in water for node in (e["a"],e["b"])}
    solver=DrivetrainSolver({"nodes":[nodes[n] for n in terminals],"edges":water})
    circuits={c.circuit_identity:c for c in solver.fluid_circuits}
    assert set(circuits)=={"floor_waste","sanitary_vent","potable_supply","rainwater","garden-irrigation",
                           "pond-city-water","pond-irrigation-reuse"}
    assert circuits["sanitary_vent"].supply_pressure_pa==101325.
    assert len(circuits["rainwater"].edges)==2
    assert not circuits["potable_supply"].nodes & circuits["rainwater"].nodes
    assert not circuits["pond-city-water"].nodes & circuits["garden-irrigation"].nodes
    reuse=circuits["pond-irrigation-reuse"].edges
    assert {edge["identity"] for edge in reuse}=={"water/pond_reuse_pickup","water/pond_reuse_riser"}
    assert all(edge["radius"]==pytest.approx(.0254) for edge in reuse)
    assert nodes[edges["water/pond_reuse_riser"]["b"]]["capped"]
    daylight=available_solar_inputs(doc,sun_elevation_deg=67,sun_azimuth_deg=155.)
    night=available_solar_inputs(doc,sun_elevation_deg=-4,sun_azimuth_deg=155.)
    assert daylight["pv_available_a"]>0 and night["pv_available_a"]==0
    law=next(eq.rhs for eq in stage_laws()["supply"] if str(eq.lhs)=="bank_a")
    evaluate=lambda inputs:float(law.xreplace({s(k):v for k,v in (PARAMS|inputs).items()}))
    assert evaluate(daylight)<evaluate(night)
    assert evaluate(daylight|{"bank_ocv":PARAMS["cv_v"]})==pytest.approx(0.)
    assert evaluate({"pv_available_a":1000.})==pytest.approx(-PARAMS["bank_charge_limit_a"])
    inventory=house_inventory(doc)
    assert all(not edge["identity"].startswith("home-service/rest/") for edge in inventory["utility_connections"])
    assert inventory["module_stock"]["roof-pv-panel"]==8
    panels=[n for n in nodes.values() if n.get("role")=="pv-module" or n.get("part_role")=="pv-module"]
    assert {p["pv_tracker"]["slope"] for p in panels}=={"front","rear"}
    assert all(p["reference_position"][1]>9. for p in panels)
    assert inventory["room_hierarchy"]["laundry"]["water"]["rainwater-cistern"]["part_count"]==1
    service=doc["house_electrical"]
    room_branches={row["room"]:row for row in service["branches"] if row["room"]}
    assert {panel["id"] for panel in service["panels"] if not panel["service_only"]}=={
        f["panel"] for f in service["feeders"] if f["panel"]}
    clinical=edges["home-service/clinical_feed"]
    assert (clinical["a"],clinical["b"])==("electrical/service-disconnect.body","electrical/clinical-panel.body")
    assert [p["id"] for p in service["panels"] if p["service_only"]]==["clinical-panel"]
    estate=doc["mv_backbone"]
    serving={t["part"]:t for t in estate["transformers"]}
    for f in service["feeders"]:
        line=edges["home-service/feeder/"+f["id"]]
        # switched lines leave the house transfer switch; service panels leave their own transformer
        assert line["a"]==(f["selector"] if f["feed"]!="service" else f["transformer"])
        assert line["b"]=="electrical/"+f["panel"]+".body"
        if f["feed"]=="service":
            assert serving[f["transformer"]]["serves"]==f["id"]
            assert line["rating_a"]<=line["ampacity_a"] and line["in_conduit"] and line["wet_location"]
    # every transformer on the backbone is placed and fed from the backbone
    fed={e["b"] for e in doc["edges"] if e["identity"].startswith("home-service/estate/")}
    for part,t in serving.items():
        assert part in nodes and nodes[part]["transformer"]["kva"]==t["kva"]
        assert part in fed or any(e["b"]==part for e in doc["edges"])
    # the grotto's reserve is a capped three-phase stub, not a house feeder
    stub=estate["chip_lab_stub"]
    assert stub in nodes and nodes[stub]["ground_box"]
    assert all(nodes[n]["terminated"] for n in nodes if n.startswith("mv_backbone/chip-lab-vault.cap_"))
    # truck fuel: every drum is filled from the ground box and drawn by its own pump
    fuel=doc["fuel_service"]
    fuel_edges=[e for e in doc["edges"] if e["identity"].startswith("fuel-service/")]
    for name,f in fuel["fuels"].items():
        assert f["capacity_l"]>0 and all(nodes[d]["fluid"]==name for d in f["drums"])
        for drum,pump in zip(f["drums"],f["pumps"]):
            assert any(e["a"]==drum and e["b"]==pump for e in fuel_edges)
            assert any(e["a"]==pump and e.get("check_valve") for e in fuel_edges)
            assert any(e["b"]==drum and e["fluid"]==name for e in fuel_edges)
        assert any(e["a"].startswith(fuel["fill_box"].rsplit(".",1)[0]) and e["fluid"]==name for e in fuel_edges)
    assert any(e["b"].endswith("generator.cap") for e in fuel_edges)
    # the diesel line waits capped for a plant room, or fills the plant's day tank
    plant=doc.get("cat_plant")
    if plant is None or "planned" in plant:   # nothing joins a set that is not built yet
        assert nodes[fuel["plant_stub"]]["terminated"]
    else:
        assert any(e["a"]==fuel["plant_stub"] and e["b"]==plant["day_tank"] for e in doc["edges"])
        assert nodes[plant["day_tank"]]["fuel"]["litres"]>0
        # the plant's head feeds the step-up transformer, and its stack leaves above the roof it rises through
        step_up=next(t["part"] for t in doc["mv_backbone"]["transformers"] if t.get("step_up"))
        assert any(e["a"]==plant["head"] and e["b"]==step_up for e in doc["edges"])
        from cat_plant import roof_top
        x,y,z=plant["stack_top_m"]
        assert y>roof_top(doc,"garage_roof/",x,z)
        # its heat goes to the brine pool, and the pool's thermostat switches the pond loop
        cooling=plant["cooling"]
        assert not any(n.get("part_role")=="radiator" for n in doc["nodes"] if n["identity"].startswith("cat_plant/"))
        assert any(e["a"]==cooling["exchanger"] and e["b"]==cooling["pool"] for e in doc["edges"])
        assert nodes[cooling["thermostat"]]["thermostat"]["on_above_c"]>nodes[cooling["thermostat"]]["thermostat"]["off_below_c"]
        assert cooling["freezes_c"]<0. and cooling["storage_mj"]>0.
    assert edges["home-service/fuel-control-unit"]["b"]==fuel["control_unit"]
    # the energy controller reaches every critical point it names, and the network
    controller=doc["energy_controller"]
    def flat(v):
        return [x for w in v.values() for x in flat(w)] if isinstance(v,dict) else \
               [x for w in v for x in flat(w)] if isinstance(v,list) else [v] if v else []
    assert all(point in nodes for point in flat(controller["critical_points"]))
    assert any(e["a"]==controller["server"] and e["b"]=="network_wiring/network-patch.body" for e in doc["edges"])
    assert room_branches["kitchen"]["gfci"]=="outlet"
    assert room_branches["garage"]["gfci"]=="breaker"
    for control in service["controls"]:
        assert control["part"] in nodes

    for name,supply in (("photo_studio","studio-panel"),("master_bedroom","studio-panel")):
        branch=room_branches[name]
        feed=edges[f"home-service/breaker/{branch['id']}"]
        assert feed["a"]==f"electrical/{supply}.body"
        assert feed["b"]==branch["part"]==edges[f"home-service/{name}/line"]["a"]
    equipment=room_branches["equipment"]
    equipment_feed=edges[f"home-service/breaker/{equipment['id']}"]
    assert (equipment_feed["a"],equipment_feed["b"])==("electrical/house-branch-panel.body",equipment["part"])
    assert inventory["module_stock"]["rainwater-cistern"]==1
    assert inventory["module_stock"]["industrial-laundry-sink"]==1


def test_dark_studio_can_switch_ceiling_modes_without_removing_the_laser():
    from studio_room_parts import dark_studio

    for mode in ("laser","utility"):
        room=dark_studio(3.14,(1.47,1.69,.035,.24),lighting=mode).document
        light=[(n["identity"],n["studio_exposure"]) for n in room["nodes"] if n.get("studio_exposure",{}).get("power",0)>0]
        assert all(name.startswith("amber_ceiling/" if mode=="laser" else "utility_ceiling/") for name,_ in light)
        assert any(n["identity"].startswith("optics_bench/supply/") for n in room["nodes"])
        assert any(n.get("emitter",{}).get("coherent") for n in room["nodes"])
        if mode=="laser":
            assert light[0][1]["wavelength_nm"]==594
