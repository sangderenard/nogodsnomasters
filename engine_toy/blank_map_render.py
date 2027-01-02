"""Author the flat map's package for the existing Studio Phong raster."""

import json
from collections import defaultdict
from itertools import chain
from pathlib import Path

import numpy as np

import avatar_card
import chip_products
import coop_life
import creature_view
from chicken_coop import (COOP_FLOOR, DEPTH, RUN_END, RUN_FLOOR, RUN_ROOF_HEIGHT, SERVICE_DOOR, SERVICE_FACE, SERVICE_LEAF,
                          SPAWNS, WIDTH, chicken_coop, service_door_records)
from chicken_ecology import MIN_STOCK, PLANT, STOCK_TARGET, layout, population_counts
from light_table_parts import _machine
from light_table_scene import Placement, compose
import plant_objects
from house_edit_tools import edit_tool, precision_tool_bag
from map_service_cabinet import (AUTOMATOR, FLOOR_OUTLET, FRONT, GAME_IO, HALF_WIDTH, JOYSTICK, MAP_POSITION, MAP_SERVER,
                                 MINIMUM_RACK_UNITS, OBJECT_LIBRARY, REAR, UNION_HEIGHT, UNION_RACK_UNITS, UPS, WIRED_HEIGHT,
                                 cabinet_shell, minimum_rack_placements, rack_automation, video_rack_link_records)
from material_physics import profile
from room_parts import _box
from studio_materials import entry
from machine_catalogue_mesh import MATERIAL_FINISHES, catalogue_meshes, developer_parts, engine_parts, mesh_parts


#: the hens' poses are 1 and on; the service door's leaf is the next one
DOOR_POSE = 1 + len(SPAWNS)
LIFE_POSE = DOOR_POSE + 1
PLANT_POSE = LIFE_POSE + sum(population_counts(len(SPAWNS))[1:])
#: each of the coop's plants is the clover's segments, modelled where its other body is: a stem's and a leaf's pose each
CLOVER = plant_objects.clover((0., RUN_FLOOR - coop_life.BURIED, 0.))
PLANTS = population_counts(len(SPAWNS))[PLANT]
COOP_POSES = PLANT_POSE + 2 * len(CLOVER) * PLANTS


def plant_pose(plant, segment, body):
    return PLANT_POSE + 2 * (plant * len(CLOVER) + segment) + (body == "leaf")


#: The renderer's mixer: each of its jobs, its priority (the least goes first), the milliseconds it is given at a time, and the
#: seconds the player's view must have stood still before its turn.
RENDER_JOBS = (("live picture", 0, 0, 0), ("player camera", 1, 25, 0), ("studio photographs", 2, 25, 0), ("rack photographs", 3, 100, 5))


def plant_records(product):
    agents, _ = layout(len(SPAWNS))
    first = len(SPAWNS)             # the plants are the agents after the hens
    return [plant_objects.law_record(product), *plant_objects.records(
        "Coop clover", [(first + p, CLOVER) for p in range(PLANTS)], plant_pose, interval=.5, days_per_second=.25,
        stock="chicken_coop/carrier/nn-training-carrier/flock controls.chicken_flock_out:world", world=7 * agents,
        grown=STOCK_TARGET[PLANT], least=MIN_STOCK[PLANT], buried=coop_life.BURIED, yard=(RUN_END, RUN_FLOOR), origin=(0., RUN_FLOOR, 0.))]


def package_rendering(folder, scene, law, defaults, assets, *, with_coop, plant_law=None,
                      object_catalogue=None, shared=False, cabinet_pose=1,
                      fabricator_play_set=False, card_diagnostic_bench=False, diagnostic_bench_table=None,
                      ups_chip_products=None, union_true_blank=False, ledger_path=None, map_product=None,
                      machines=(), rooms=(), products=None):
    from pcb import placed_panel_controls
    from src.compiler.machine_studio_property_target import lower_property
    from studio_property import _face_controls, _panel_role

    def numbers(key):
        return [float(value) for value in next(line.split()[1:] for line in scene if line.startswith(key + " "))]

    floor = numbers("surface")
    corners = np.array(floor[:9]).reshape(3, 3)
    corner, along_x, along_z = corners
    polygon = [corner, along_x, along_x + along_z - corner, along_z]
    low, high = np.min(polygon, axis=0), np.max(polygon, axis=0)
    plane = _machine("flat-plane", "Flat plane", "The map's support surface.")
    plane.parts.append(_box("flat-plane.surface", (low[0], low[1] - .04, low[2]), tuple(high),
                            "concrete", in_view=True, part_role="yard-grade"))
    rack_units = UNION_RACK_UNITS if union_true_blank and not with_coop else MINIMUM_RACK_UNITS
    cabinet_height = UNION_HEIGHT if union_true_blank and not with_coop else WIRED_HEIGHT
    placed = [Placement("plane", plane, (0., 0., 0.)),
              Placement("cabinet", cabinet_shell(hinged=True, units=rack_units), MAP_POSITION)]
    # Who else walks this level: each player's avatar is on a card in the Player machine.
    players = [player for room in rooms for player in room.players]
    if players and not union_true_blank or len(players) > 1:
        raise ValueError("A second player walks from the union template's Player machine, which drives one seat")
    equipment = list(minimum_rack_placements(union_true_blank=union_true_blank, ledger_path=ledger_path,
                                             avatars=[card for card, _ in players])) if not with_coop else []
    placed.extend(equipment)
    developer_records, catalogue_report = [], []
    bag_pose = cabinet_pose + 2
    bag_at = (MAP_POSITION[0], cabinet_height, MAP_POSITION[2] + .02)
    union_tools = {}
    if not with_coop:
        placed.append(Placement("Precision tool bag", precision_tool_bag(), bag_at))
        if union_true_blank:
            for offset_index, (kind, dx) in enumerate((("room", -.18), ("placement", .18)), start=1):
                tool = edit_tool(kind)
                pose = bag_pose + offset_index
                at = (MAP_POSITION[0] + dx, cabinet_height, MAP_POSITION[2] + .02)
                pl = Placement(f"Service cabinet/{tool.label}", tool, at)
                union_tools[pl.name] = (pl, pose)
                placed.append(pl)
    workshop = fabricator_placements() if fabricator_play_set else ()
    placed.extend(workshop)
    portable_probes = {}
    service_table = None
    if card_diagnostic_bench:
        from card_diagnostic_bench import (bnc_stock, cable_jackets, disassembly_table,
                                           placements as diagnostic_placements, probes, wire_factory_placements)

        bench = diagnostic_placements(folder / "front-panel", live_cabling=diagnostic_bench_table is not None)
        service_table = disassembly_table()
        placed.extend((*bench, service_table))
        workshop += (*bench[:1], service_table)
        tools = [*probes()]
        if diagnostic_bench_table is not None:
            rack, outlet, crimper = wire_factory_placements()
            placed.extend((rack, outlet, *cable_jackets()))
            tools.extend((bnc_stock(), crimper))
        for pose, probe in enumerate(tools, start=bag_pose + len(union_tools) + 1):
            portable_probes[probe.name] = (probe, pose)
            placed.append(probe)
    first_catalogue_pose = bag_pose + len(union_tools) + len(portable_probes) + 1
    low_limit, high_limit = numbers("minimum"), numbers("maximum")
    placed += [*machines, *(p for room in rooms for p in room.placements)]
    definitions = developer_parts(object_catalogue, shared, np.subtract(high_limit, low_limit),
                                  developer_records, catalogue_report,
                                  first_pose=first_catalogue_pose) if not with_coop and object_catalogue is not None else ()
    if rooms and diagnostic_bench_table is not None:
        raise ValueError("The diagnostic instruments and a room both number their poses last")
    if rooms or players:
        # The catalogue numbers its poses as it is made, so it is made before anything takes the numbers after it.
        definitions = [(list(parts), pose, finishes) for parts, pose, finishes in definitions]
    next_pose = int(next((line.split()[1] for line in developer_records if line.startswith("poses ")), first_catalogue_pose))
    taken = {int(line.split()[1]) for line in developer_records if line.startswith("map_hidden_pose ")}
    if taken and max(taken) >= next_pose:
        raise ValueError(f"The catalogue's pose {max(taken)} is not before the level's first, {next_pose}")
    for room in rooms:
        next_pose = room.seat(next_pose)
    player_poses = {}
    for card, _ in players:
        placed.append(Placement(f"{card.seat} body", avatar_card.body(card), (0., 0., 0.)))
        player_poses[card.seat] = next_pose
        next_pose += 1 + len(avatar_card.limbs(card))
    # A world of its own keeps the template's floor, cabinet and racks out of sight and out of the way: they stand on one pose, which starts
    # unseen and not solid. Everything in them runs, and whoever may have them gets them back with that pose.
    veil = next_pose if any(getattr(room, "veils", False) for room in rooms) else 0
    if veil:
        next_pose += 1
        own = {placement.name for room in rooms for placement in room.placements}
        for room in rooms:
            room.veil = veil
    if with_coop:
        placed.append(Placement("coop", chicken_coop(count=len(SPAWNS), free_roam=True), (0., 0., 0.)))
        x, y, z = MAP_POSITION
        placed += creature_view.placements((SERVICE_FACE, COOP_FLOOR, sum(SERVICE_DOOR[:2]) / 2), (x + .16, y + WIRED_HEIGHT + .001, z - .06),
                                           [coop_life.NAMES[kind] for kind in sorted(coop_life.NAMES)])
        placed += coop_life.placements(len(SPAWNS), LIFE_POSE)
        placed += [Placement(f"clover_{p}_{k}_{body}", getattr(segment, body), (0., 0., 0.))
                   for p in range(PLANTS) for k, segment in enumerate(CLOVER) for body in ("stem", "leaf")]
    graph = compose(placed)
    if card_diagnostic_bench:
        from card_diagnostic_bench import power_leads, probe_targets

        cables = compose(power_leads(graph))
        for key in ("nodes", "edges"):
            graph[key].extend(cables[key])
        (folder / "probe-targets.json").write_text(json.dumps(probe_targets(graph), indent=2) + "\n",
                                                  encoding="utf-8")
    if equipment:
        cables, automation_findings = rack_automation(graph, equipment)
        cable_graph = compose(cables)
        for key in ("nodes", "edges"):
            graph[key].extend(cable_graph[key])
    placements = []
    owners = {}
    photo_records = []
    if diagnostic_bench_table is not None:
        from card_diagnostic_bench import bnc_dress, fitted_scalar_controls
        from rack_photo_regions import records as rack_photo_records

        routes = list(fitted_scalar_controls("diagnostic-instruments", diagnostic_bench_table, graph))
        definitions = [(list(parts), pose, finishes) for parts, pose, finishes in definitions]
        catalogue_poses = [body.get("placement_pose", pose) for parts, pose, _ in definitions for _, body in parts]
        first_pose = 1 + max([bag_pose, *(pose for _, pose in portable_probes.values()), *catalogue_poses])
        photo_records, next_pose = rack_photo_records(graph, routes, "diagnostic-instruments",
                                                       diagnostic_bench_table, owners, first_pose)
        dressed = compose(list(bnc_dress(graph)))
        dress_poses = {}
        for node in dressed["nodes"]:
            index = int(node["placement"].rsplit("-", 1)[1])
            if index not in dress_poses:
                dress_poses[index] = next_pose
                photo_records.append(f"map_hidden_pose {next_pose}")
                next_pose += 1
            owners[node["identity"]] = dress_poses[index]
        for key in ("nodes", "edges"):
            graph[key].extend(dressed[key])
        photo_records.append(f"poses {next_pose}")
    lives = {scope: pose for scope, _, pose in coop_life.bodies(len(SPAWNS), LIFE_POSE)} if with_coop else {}
    if with_coop:
        lives.update({f"clover_{p}_{k}_{body}": plant_pose(p, k, body)
                      for p in range(PLANTS) for k in range(len(CLOVER)) for body in ("stem", "leaf")})
    controls = {}
    materials = {}
    engine_finishes = {}
    from fitted_cable_skin import settle
    from studio_property import _printed_geometry
    from vehicle_mesh import _GeometryPool

    prints = _GeometryPool()
    render_graph, cable_takeover = settle(graph, floor_y=float(low[1]))
    folder.mkdir(parents=True, exist_ok=True)
    document = folder / "studio-property.json"
    offset = 0
    with document.with_suffix(".f32").open("wb") as geometry:
        for parts, pose, finishes in chain(((mesh_parts(render_graph), None, {}),), definitions):
            shapes = {}
            for part, body in parts:
                identity = body["identity"]
                scope = identity.split("/")[1]
                if pose is not None:
                    owners[identity] = body.get("placement_pose", pose)
                elif identity.startswith("Precision tool bag/"):
                    owners[identity] = bag_pose
                elif (owner := next((name for name in union_tools if identity.startswith(name + "/")), None)) is not None:
                    owners[identity] = union_tools[owner][1]
                elif (owner := identity.split("/", 1)[0]) in portable_probes:
                    owners[identity] = portable_probes[owner][1]
                elif (owner := identity.split("/", 1)[0].removesuffix(" body")) in player_poses:
                    owners[identity] = avatar_card.pose_of(next(card for card, _ in players if card.seat == owner), identity, player_poses[owner])
                elif moved := next((p for room in rooms if (p := room.pose_of(identity))), 0):
                    owners[identity] = moved
                elif body.get("map_cabinet_door"):
                    owners[identity] = cabinet_pose + (body["map_cabinet_door"] == "rear")
                elif identity.startswith("coop/hen_"):
                    owners[identity] = 1 + int(scope.removeprefix("hen_"))
                elif identity.partition("/")[0] in lives:
                    owners[identity] = lives[identity.partition("/")[0]]
                elif with_coop and identity.rpartition(".")[2] in SERVICE_LEAF:
                    owners[identity] = DOOR_POSE
                elif veil and identity.partition("/")[0] not in own:
                    owners[identity] = veil
                if _panel_role(body) is not None:
                    controls[identity] = np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation
                shape = body.get("print") and _printed_geometry(prints, body) or part.geometry     # a label is its letters, not its plate
                key = id(shape)
                if key not in shapes:
                    vertices, normals = shape
                    count = int(np.size(vertices))
                    shapes[key] = offset, count
                    np.asarray(vertices, dtype="<f4").tofile(geometry)
                    np.asarray(normals, dtype="<f4").tofile(geometry)
                    offset += 2 * count
                first, count = shapes[key]
                bridge = body["material"]
                bridge = finishes.get(bridge, bridge)
                material = entry(bridge)["studio"]
                if bridge not in materials:
                    materials[bridge] = {**profile(bridge), "studio": material}
                if bridge == "avatar-hide":
                    import avatar_body

                    body = {**body, "engine_finish": avatar_body.finish()}
                if finish := body.get("engine_finish"):
                    material = f"engine_sim_{finish.name}"
                    engine_finishes[material] = {"pbr": finish.pbr_record(), "phong": finish.phong_record()}
                placements.append([first, count, material, identity, part.frame.tolist(), part.translation.tolist(),
                                   body.get("phong_segment", -1), 0, None, None, False, scope, [], None, identity, bridge])
        for room, (identity, vertices, normals, at, bridge, *finish) in ((room, mesh) for room in rooms for mesh in room.meshes()):
            if pose := room.pose_of(identity):
                owners[identity] = pose
            count = int(np.size(vertices))
            np.asarray(vertices, dtype="<f4").tofile(geometry)
            np.asarray(normals, dtype="<f4").tofile(geometry)
            material = entry(bridge)["studio"]
            materials.setdefault(bridge, {**profile(bridge), "studio": material})
            if finish:                                                          # a look of its own, over what it is made of
                material = f"engine_sim_{finish[0].name}"
                engine_finishes[material] = {"pbr": finish[0].pbr_record(), "phong": finish[0].phong_record()}
            placements.append([offset, count, material, identity, np.eye(3).tolist(), np.asarray(at, float).tolist(),
                               -1, 0, None, None, False, identity.split("/")[1], [], None, identity, bridge])
            offset += 2 * count

    eye = numbers("camera")
    boxes = [[float(value) for value in line.split()[1:]] for line in scene if line.startswith("box ")]
    walk = {
        "schema": "engine-toy.house-walk-v1",
        "camera": {"first_person": {"eye_m": eye[:3], "target_m": eye[3:6],
                                    "fov_degrees": eye[6], "eye_height_m": eye[7]}},
        "connections": [],
        "floor_surfaces": {"map": [{"part": "plane/flat-plane.surface", "polygon_m": [p.tolist() for p in polygon]}]},
        "collision_boxes": [
            {"part": "cabinet", "center_m": box[2:5], "half_extent_m": box[5:8],
             "axes": np.eye(3).tolist(), "walk_support": False}
            for box in boxes
        ],
        "site": {"lot_m": [[low_limit[0], low_limit[2]], [high_limit[0], high_limit[2]]]},
    }
    data = {
        "schema": "machine-sim.studio-property.v1", "float_count": offset, "placements": placements, "walk": walk,
        "material_physics": materials,
        "engine_finishes": engine_finishes,
        "cable_takeover": cable_takeover,
        "view_rack": {"camera": "Service cabinet/Player Camera", "geometry-filter": "Service cabinet/Geometry Filter"},
        "sun": {"direction": [.51, -.81, -.29], "color_linear": [1., .94, .81]},
        "native_physics": {"abi": "f64-input-output-arrays", "library": law.library_path.as_posix(),
                           "entry": law.name, "inputs": law.input_names, "outputs": law.output_names, "defaults": defaults},
    }
    # The UPS's other buttons are inputs of its simulation board's firmware (ups_firmware.py), by its own names for them.
    firmware = {"mode": "standby", "avr": "avr", "test": "test"}
    face_nodes = [dict(node, power_switch=True) if node.get("blank_ups_button") else
                  dict(node, ups_control=firmware[node["law_column"]])
                  if node.get("part_role") == "control-button" and node.get("law_column") in firmware and ".button_" in node["identity"]
                  and node["identity"].rpartition("/")[2].startswith("ups-") else node for node in graph["nodes"]]
    missing_bindings = []
    bindings = placed_panel_controls(face_nodes, orphaned=missing_bindings)
    data["faceplates"] = _face_controls(face_nodes, controls, board_controls=bindings)
    if missing_bindings:
        data["unbound_panel_controls"] = missing_bindings
    records = developer_records + control_records(data["faceplates"])
    records.extend(f'map_render_job "{name}" {priority} {part} {still}' for name, priority, part, still in RENDER_JOBS)
    records.extend(workshop_collision(graph, workshop))
    if service_table is not None:
        top = next(node for node in graph["nodes"]
                   if node["identity"] == f"{service_table.name}/utility-bench.top")
        x, y, z = top["reference_position"]
        mount_y = y + top["body_half_extent_m"][1]
        records.append(f"inventory_workbench {x:.9g} {mount_y:.9g} {z:.9g}")
    if diagnostic_bench_table is not None:
        from card_diagnostic_bench import FABRICATOR, instrument_records, scope_screen

        records.extend(instrument_records(folder, diagnostic_bench_table, routes))
        records.extend(photo_records)
        records.append(open_rack_collision(graph, FABRICATOR))
        data["panel_screens"] = [scope_screen(graph)]
    if not with_coop:
        records.extend(video_rack_link_records(graph))
        for node in graph["nodes"]:
            if kind := node.get("native_hand_lead"):
                link = node["ribbon_route"]
                records.append("map_wired_hand_lead " + " ".join(map(json.dumps, (kind, link["from"], link["to"]))))
        from blank_ups import export_board
        from rack_power import power_budget

        cx, cy, cz = MAP_POSITION
        cabinet = ((cx - HALF_WIDTH, cy, cz + REAR), (cx + HALF_WIDTH, cy + cabinet_height, cz + FRONT))
        bounds = defaultdict(list)
        for node in graph["nodes"]:
            if node.get("placement") and node.get("reference_position") is not None:
                center = np.asarray(node["reference_position"], dtype=float)
                half = np.asarray(node.get("body_half_extent_m", (0., 0., 0.)), dtype=float)
                extent = half @ np.abs(np.asarray(node.get("box_axes", np.eye(3))))
                bounds[node["placement"]].append((center - extent, center + extent))
        outlet, = (node for node in graph["nodes"]
                   if node["identity"].startswith(FLOOR_OUTLET + "/") and node.get("connector") == "NEMA-5-15R")
        bounds[FLOOR_OUTLET] = [(outlet["reference_position"], outlet["reference_position"])]
        bounds["Service cabinet"] = [cabinet]
        bounds["Service cabinet/Render rack"] = [cabinet]
        if union_true_blank:
            from map_service_cabinet import cabinet_faceplates, cabinet_object_details, fitted_object_library
            from safe_parts import fitted_cards
            from studio_property import _inventory_parts, living_map, player_seat_boards, rest_routes
            from src.compiler.machine_studio_property_target import _package_map_machine, write_faceplate_cache

            fitted_cards(graph)
            library_board, library_chip, _ = fitted_object_library(graph)
            nodes_by_id = {n["identity"]: n for n in graph["nodes"]}
            server_board, = (n for n in graph["nodes"] if n.get("pcb_machine", {}).get("name") == "house-map-server")
            pather_board, = (n for n in graph["nodes"] if n.get("pcb_machine", {}).get("name") == "pather")
            pather_chip, = (c for b in pather_board["pcb_machine"]["boards"] for c in b["chips"] if c["name"] == "pather")
            game_boards = player_seat_boards(nodes_by_id)
            if not game_boards:
                raise ValueError("Union template requires its fitted Player seat machine")
            portable_prefixes = ("Precision tool bag/", *(f"{name}/" for name in union_tools))
            portable_nodes = {k: n for k, n in nodes_by_id.items() if k.startswith(portable_prefixes)}
            edit_items = _inventory_parts(portable_nodes)
            walk_map = {"floor_surfaces": {"Plane": [{"polygon_m": [p.tolist() for p in polygon]}]},
                        "connections": [], "room_contracts": {"Plane": {"parent": None}}, "spawn": {"floor": "Plane"}}
            map_data = {
                "map_machine": {"board": server_board["identity"], "circuit": {**server_board["pcb_machine"], "name": "Blank"}},
                "map_occupants": [{"identity": "Player", "room": "Plane", "local_player": True, "eye_m": list(eye[:3])},
                                  *({"identity": card.seat, "room": "Plane", "local_player": False, "eye_m": list(at)} for card, at in players)],
                "rest_routes": rest_routes(graph), "walk": walk_map, "living_map": living_map(graph, walk_map),
                "map_display": {"levels": ["Plane"]}, "inventory_parts": edit_items,
                "player_seat_boards": game_boards,
            }
            def add_union(*values):
                if values[0] == "map_inventory_board":
                    return
                if values[0] == "map_place":
                    surfaces = walk_map["floor_surfaces"][json.loads(values[1])]
                    axes = tuple(zip(*(pt for sf in surfaces for pt in sf["polygon_m"]), strict=True))
                    values = (*values, *map(min, axes), *map(max, axes))
                records.append(" ".join(map(str, values)))
            _package_map_machine(map_data, folder, None, Path(map_product).resolve(strict=True), add_union, json.dumps)
            for name, boxes in bounds.items():
                lows, highs = zip(*boxes, strict=True)
                records.append(f"map_placement_bounds {json.dumps(name)} " +
                               " ".join(f"{v:.12g}" for v in (*np.min(lows, axis=0), *np.max(highs, axis=0))))
            records.append(f'map_object_store "{library_board["identity"]}" "{library_chip["source"]}" "objects"')
            records.append(f'map_chip {json.dumps(pather_chip["kind"])} {json.dumps(pather_chip["source"])}')
            for board in game_boards:
                records.append(f'map_player_seat_board {json.dumps(board["board"])} {board["reserved"]} {board["public"]}')
            rack_owners = {k.rsplit("/", 1)[0] for k, n in nodes_by_id.items() if "rack" in n}
            for owner in sorted(rack_owners):
                records.append(f"map_player_rack {json.dumps(owner)}")
            records.append("map_player_journeys")
            records.append("map_retain_player_inventory")
            # Emit narrator faceplates, object details, and cabinet machine graph beside both package & scene.
            faceplate_doc = {
                "faceplates": data["faceplates"],
                "machine_actions": [a for a in graph.get("actions", []) if a.get("source")],
                "walk": walk_map,
            }
            details = cabinet_object_details(graph, "Service cabinet", "Plane", edit_items,
                                             panels=data["faceplates"], bindings=bindings)
            for target_dir in (folder, folder.parent):
                write_faceplate_cache(faceplate_doc, target_dir / "faceplates.json")
                (target_dir / "object_details.tsv").write_bytes(details.encode("utf-8"))
                (target_dir / "service-cabinet.machine.json").write_text(json.dumps(graph), encoding="utf-8")
        else:
            records.extend(region_records(polygon, cabinet, bounds))
        ups_loads = ("Service cabinet/Render rack/", "diagnostic-instruments/") if card_diagnostic_bench else (
            "Service cabinet/Render rack/",)
        rated = power_budget({"nodes": [node for node in graph["nodes"]
                                       if node["identity"].startswith(ups_loads)]})["total_w"]
        item = sum(line.startswith("inventory_part ") for line in records)
        if not any(line.startswith("poses ") for line in records):
            records.append(f"poses {first_catalogue_pose}")
        x, y, z = bag_at
        descriptor = export_board(folder, ups_chip_products)
        actor_capacity = 1
        if union_true_blank:
            occ = next(line for line in records if line.startswith("map_occupancy "))
            actor_capacity = int(occ.split()[1])
            room_items = [carried for room in rooms for carried in room.items()]
            pose_map = {"Precision tool bag": bag_pose, **{name: pose for name, (_, pose) in union_tools.items()}}
            records.extend((
                f'map_blank_service_rack "{MAP_SERVER}" "{AUTOMATOR}"',
                "map_wired_head",
                f'map_joystick_reader "{JOYSTICK}/joystick-reader.board" "{GAME_IO}/game-io.board"',
                f'map_blank_power "{FLOOR_OUTLET}" "{UPS}" "{descriptor}" {rated:g}',
                f'map_inventory_board "{MAP_SERVER}/inventory_board" "nodus.studio.inventory" {item + len(edit_items) + len(room_items) + len(portable_probes)} 10 {actor_capacity}',
            ))
            for offset, inv_item in enumerate(edit_items):
                idx = item + offset
                owner_key = next(k for k in pose_map if inv_item["part"].startswith(k + "/"))
                pose = pose_map[owner_key]
                lo, hi = inv_item["portable_bounds"]
                records.extend((
                    f'inventory_part {json.dumps(inv_item["part"])} {json.dumps(inv_item["label"])} {pose} {int(inv_item["tool"])} '
                    + " ".join(f"{v:.12g}" for v in (*inv_item["position"], *inv_item["normal"], inv_item["radius"]))
                    + f' {int(inv_item["requires_tool"])} 0 ""',
                    f'inventory_portable {idx} ' + " ".join(f"{v:.12g}" for v in (*lo, *hi))
                    + f' {json.dumps(inv_item["interaction_tool"])}',
                ))
                mounted = any(inv_item["part"] == owner or inv_item["part"].startswith(owner + "/") for owner in rack_owners)
                allowed = 0 if mounted else 1
                for control in ("pickup", "hold"):
                    records.append(f"map_player_permission {json.dumps(inv_item['part'])} {json.dumps(control)} {allowed}")
            seats = ["Player", *(card.seat for card, _ in players)]
            items_at = {}
            for idx, carried in enumerate(room_items, start=item + len(edit_items)):
                items_at[carried["part"]] = idx
                numbers_of = lambda *keys: " ".join(f"{v:.12g}" for key in keys for v in carried[key])          # noqa: E731
                records.append(f'inventory_part {json.dumps(carried["part"])} {json.dumps(carried["label"])} {carried["pose"]} 0 '
                               f'{numbers_of("position")} 0 0 0 {carried["radius"]:g} 0 0 ""')
                records.append(f'inventory_portable {idx} {numbers_of("low", "high")} {json.dumps(carried["kind"])}')
                if game := carried.get("game_item"):
                    records.append(f'inventory_game_item {idx} {json.dumps(game["kind"])} {json.dumps(game["mode"])} {int(game["loaded"])}')
                if wearer := carried.get("worn_by"):
                    records.append(f"inventory_worn {idx} {seats.index(wearer)}")
            gear = next((room.gear(items_at, seats, actor_capacity) for room in rooms if room.players), None)
        else:
            records.extend((
                f'map_blank_service_rack "{MAP_SERVER}" "{AUTOMATOR}"',
                "map_wired_head",
                f'map_joystick_reader "{JOYSTICK}/joystick-reader.board" "{GAME_IO}/game-io.board"',
                f'map_blank_power "{FLOOR_OUTLET}" "{UPS}" "{descriptor}" {rated:g}',
                f'map_inventory_board "{MAP_SERVER}/inventory_board" "nodus.studio.inventory" {item + 1 + len(union_tools) + len(portable_probes)} 10 {actor_capacity}',
                f'inventory_part "Precision tool bag" "Precision tool bag" {bag_pose} 1 {x} {y} {z} 0 0 0 .13 0 0 ""',
                f'inventory_portable {item} {x-.105} {y} {z-.067} {x+.105} {y+.050} {z+.067} "machine-service"',
            ))
        for index, (probe, pose) in enumerate(portable_probes.values(), start=item + 1 + len(union_tools)):
            x, y, z = probe.at_m
            if probe.name == "bnc-patch-stock":
                from card_diagnostic_bench import bnc_records, cable_relax_descriptor, CRIMPER, FABRICATOR, FABRICATOR_OUTLET, FINISHED_LEAD_M

                crimper = item + 2 + len(union_tools) + list(portable_probes).index(CRIMPER)

                records.extend((
                    f'inventory_part "{probe.name}" "{probe.machine.label}" {pose} 1 {x} {y+.045} {z} 0 0 0 .10 0 0 ""',
                    f'inventory_portable {index} {x-.08} {y} {z-.068} {x+.08} {y+.057} {z+.068} "bnc-cable-stock"',
                    f'map_bnc_stock "diagnostic-instruments" {index + 1} 3 {FINISHED_LEAD_M:g} {crimper} 6 12 "{cable_relax_descriptor(folder).as_posix()}"',
                    f'map_bench_factory_power "{FABRICATOR_OUTLET}" "{FABRICATOR}/ups" "{FABRICATOR}/winder" 60',
                    *bnc_records(graph, dress_poses),
                ))
                continue
            if probe.name == "Coax crimper":
                records.extend((
                    f'inventory_part "{probe.name}" "{probe.machine.label}" {pose} 1 {x} {y+.018} {z} 0 0 0 .10 0 0 ""',
                    f'inventory_portable {index} {x-.09} {y} {z-.027} {x+.075} {y+.031} {z+.027} "coax-crimper"',
                ))
                continue
            from card_diagnostic_bench import probe_bounds

            limits = " ".join(f"{value:.12g}" for value in probe_bounds(graph, probe.name))
            records.extend((
                f'inventory_part "{probe.name}" "{probe.machine.label}" {pose} 1 {x} {y} {z} 0 0 0 .074 0 0 ""',
                f'inventory_portable {index} {limits} "scope-probe"',
            ))
    if with_coop:
        x, y, z = creature_view.HEN_EYE
        hens = [(f"hen {k + 1}", 0, 1 + k, (sx + x, RUN_FLOOR + y, sz + z), creature_view.HEN_LOOK, creature_view.HEN_FACE_M)
                for k, (sx, sz) in enumerate(SPAWNS)]
        living = [*hens, *coop_life.living(len(SPAWNS), LIFE_POSE)]
        records = [*service_door_records(DOOR_POSE), coop_life.record(len(SPAWNS), LIFE_POSE), *plant_records(plant_law), *creature_view.records(graph, living), *control_records(data["faceplates"])]
        owner = next(node["identity"] for node in graph["nodes"] if node.get("creature_view")).rpartition("/")[0]
        data["camera_heads"] = [creature_view.camera_head(owner, hens[0])]
    document.write_text(json.dumps(data), encoding="utf-8")
    if equipment:
        (folder / "automation-inspection.json").write_text(json.dumps(automation_findings, indent=2), encoding="utf-8")
    if object_catalogue is not None and not with_coop:
        (folder / "catalogue-layout.json").write_text(json.dumps(catalogue_report, indent=2), encoding="utf-8")
    scene_file = lower_property(document, assets, folder, standalone_walk=True, pose_owners=owners)
    for written in {Path(scene_file), folder / "render-scene.sdl.txt"}:
        carried_lamps(written, data["placements"], owners)
        if any(getattr(room, "sunless", False) for room in rooms):              # under the ground: what no lamp reaches is dark
            lines = written.read_text(encoding="utf-8").splitlines()
            written.write_text("\n".join(" ".join([*line.split()[:4], "0", "0", "0"]) if line.startswith("sun ") else line for line in lines) + "\n",
                               encoding="utf-8", newline="\n")
    if players:
        (bay, card), = avatar_card.read(graph)
        records.extend(avatar_card.records(folder, products, bay.rpartition("/")[0], card, player_poses[card.seat], gear, avatar_card.bays(graph)))
    if rooms:
        records.extend(line for room in rooms for line in room_collision_records(room))
        records.extend(room_records(folder, graph, control_records(data["faceplates"], every=True), rooms, [p[14] for p in placements], scene_file,
                                    [(np.subtract(b[2:5], b[5:8]), np.add(b[2:5], b[5:8])) for b in boxes if b[0] == 0]))
    if veil:
        records.extend(f"map_hidden_pose {pose}" for pose in (veil, cabinet_pose, cabinet_pose + 1, bag_pose, *(pose for _, pose in union_tools.values())))
    if rooms or players:
        records = [line for line in records if not line.startswith("poses ")] + [f"poses {next_pose}", chip_products.timing(folder)]
    return records, scene_file


def carried_lamps(scene, placements, owners):
    """Lamps on a body that moves go with it: a `light_pose` for each group of lamps whose every part has the one pose."""
    text = Path(scene).read_text(encoding="utf-8")
    lit = {json.loads('"' + line.rsplit('"', 2)[1] + '"') for line in text.splitlines() if line.startswith(("emissive_light ", "grouped_emissive_light "))}
    told = {line.split('"')[1] for line in text.splitlines() if line.startswith("light_pose ")}
    poses = {}
    for _, _, _, part, _, _, *details in placements:
        group = (details[5] if len(details) > 5 else None) or (details[3] if len(details) > 3 else None)
        if group in lit - told:
            poses.setdefault(group, set()).add(owners.get(part, 0))
    lines = [f"light_pose {json.dumps(group)} {pose}" for group, (pose, *more) in poses.items() if pose and not more]
    if lines:
        Path(scene).write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return lines


def fabricator_placements():
    """The real Fabricator models on Blank, with an open aisle facing the panels."""
    from fabricator import placeable_fabricator_rack
    from house_program import utility_workbench
    from sheet_metal_parts import brake_station, cutting_station, tone_cover_for_pickup

    return (
        Placement("fabricator_rack", placeable_fabricator_rack(), (.0, .0, 1.8)),
        Placement("sheet_cutter", cutting_station(), (2.4, .0, 1.8)),
        Placement("sheet_brake", brake_station(tone_cover_for_pickup()), (4.7, .0, 1.8)),
        Placement("design_desk", utility_workbench(machine_service=True), (-2.5, .0, 1.8)),
    )


def workshop_collision(graph, workshop):
    from bench_cables import machine_box

    for fixture in workshop:
        low, high = map(np.asarray, machine_box(graph, fixture.name))
        center, half = .5 * (low + high), .5 * (high - low)
        yield "box 0 0 " + " ".join(f"{value:.9g}" for value in (*center, *half)) + " 1 0 0 0 1 0 0 0 1 0 0"


def open_rack_collision(graph, identity):
    """Keep the walking envelope behind the wire tray's open front."""
    from bench_cables import machine_box

    low, high = map(np.asarray, machine_box(graph, identity))
    fascia = next(node for node in graph["nodes"] if node["identity"].startswith(identity + "/winder/")
                  and node.get("hull") == "front-panel")
    high[2] = fascia["reference_position"][2] + fascia["body_half_extent_m"][2]
    center, half = .5 * (low + high), .5 * (high - low)
    return "box 0 0 " + " ".join(f"{value:.9g}" for value in (*center, *half)) + " 1 0 0 0 1 0 0 0 1 0 0"


def region_records(polygon, cabinet, bounds):
    """Declare Blank's places and the fitted objects the native builder seats in them."""
    def record(kind, name, low, high):
        return f"{kind} {json.dumps(name)} " + " ".join(f"{value:.12g}" for value in (*low, *high))

    yield record("map_place", "Plane", np.min(polygon, axis=0), np.max(polygon, axis=0))
    yield "map_surface " + " ".join(f"{value:.12g}" for point in (polygon[0], polygon[1], polygon[3]) for value in point)
    yield record("map_place", "Service case", *cabinet)
    yield 'map_spawn "Plane"'
    for name, boxes in bounds.items():
        lows, highs = zip(*boxes, strict=True)
        yield record("map_placement_bounds", name, np.min(lows, axis=0), np.max(highs, axis=0))


def room_records(folder, graph, faces, rooms, identities, scene_file, boxes):
    """The records of the rooms that stand in the map with machines of their own, and in the drawn scene the screens they show.
    `boxes` are what else in the map stops a walker and never moves: low and high corners."""
    lines, drawn, at = [], {}, 0
    counts = [len(room.screens()) for room in rooms]
    firsts = [sum(counts[:k]) for k in range(len(rooms))]        # each room's first screen among them all
    for line in scene_file.read_text(encoding="utf-8").splitlines():
        lines.append(line)
        if line.startswith("instance "):
            identity = identities[at]
            drawn[identity] = int(line.split()[1])
            lines += [shows for room, first in zip(rooms, firsts) if (shows := room.shown(identity, first))]
            at += 1
    if at != len(identities):
        raise ValueError(f"The scene draws {at} of {len(identities)} parts")
    for screen in (screen for room in rooms for screen in room.screens()):
        lines.append(" ".join(["panel_screen", json.dumps(screen["identity"]), *(f"{v:.9g}" for key in ("center", "right", "up", "half", "pixels") for v in screen[key]),
                               json.dumps(screen["shows"])]))
    scene_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    records = []
    for room in rooms:
        records += room.records(folder, graph, drawn, faces, boxes)
    return records


def control_records(faceplates, every=False):
    """The placed buttons a hand can press, as the house's scenes declare them: a map's own kinds, or `every` one."""
    from src.compiler.machine_studio_property_target import _package_face_controls

    lines = []
    _package_face_controls(faceplates, {}, {},
                           lambda *words: lines.append(" ".join(map(str, words))), lambda text: json.dumps(str(text)))
    installed_controls = ('"creature_view"', '"power"', '"nodus.studio.phong.panel"', '"nodus.studio.video.matrix"',
                          '"nodus.studio.joystick_reader"', '"nodus.studio.map_console"', '"nodus.studio.geometry.filter"', '"ups"', '"game"')
    return [line for line in lines if every or any(firmware in line for firmware in installed_controls)]


def machine_collision_records(placement):
    """What a walker meets of a placed machine: the upright box round each part its document names under "collision"."""
    graph = compose([placement])
    names = placement.machine.document.get("collision") or ()
    solid = {f"{placement.name}/{name}" for name in names}
    source = {f"node_{node['identity'].replace('/', '_').replace('.', '_')}": node["identity"] for node in graph["nodes"]}
    found = set()
    for part in build_engine_mesh_instances(graph):
        identity = source.get(part.name)
        if identity not in solid:
            continue
        found.add(identity)
        points = np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation
        low, high = points.min(axis=0), points.max(axis=0)
        yield "box 0 0 " + " ".join(f"{value:.9g}" for value in (*(low + high) / 2, *(high - low) / 2)) + " 1 0 0 0 1 0 0 0 1 1 1"
    if found != solid:
        raise ValueError(f"No such solid parts in {placement.name}: {sorted(solid - found)[:4]}")


def room_collision_records(room):
    for pose, low, high in room.solids():
        low, high = np.asarray(low, float) + room.at, np.asarray(high, float) + room.at
        yield f"box {pose} 0 " + " ".join(f"{value:.9g}" for value in (*(low + high) / 2, *(high - low) / 2)) + " 1 0 0 0 1 0 0 0 1 1 1"


def coop_collision_records():
    """Static henhouse and run envelope at the coop's identity placement: solid but for the space behind the service door."""
    z0, z1, y0, y1 = SERVICE_DOOR
    top = 1.98
    spans = (((0., WIDTH), (0., y0), (0., DEPTH)), ((0., WIDTH), (y1, top), (0., DEPTH)), ((0., WIDTH), (y0, y1), (0., z0)),
             ((0., WIDTH), (y0, y1), (z1, DEPTH)), ((SERVICE_FACE + .006, WIDTH), (y0, y1), (z0, z1)))
    henhouse = [(tuple((a + b) / 2 for a, b in box), tuple((b - a) / 2 for a, b in box)) for box in spans]
    for centre, half in (
        *henhouse,
        ((0., RUN_ROOF_HEIGHT / 2, (DEPTH + RUN_END) / 2), (.04, RUN_ROOF_HEIGHT / 2, (RUN_END - DEPTH) / 2)),
        ((WIDTH, RUN_ROOF_HEIGHT / 2, (DEPTH + RUN_END) / 2), (.04, RUN_ROOF_HEIGHT / 2, (RUN_END - DEPTH) / 2)),
        ((WIDTH / 2, RUN_ROOF_HEIGHT / 2, RUN_END), (WIDTH / 2, RUN_ROOF_HEIGHT / 2, .04)),
    ):
        yield "box 0 0 " + " ".join(f"{value:.9g}" for value in (*centre, *half)) + " 1 0 0 0 1 0 0 0 1 1 0"
