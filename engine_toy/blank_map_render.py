"""Author the flat map's package for the existing Studio Phong raster."""

import json
from collections import defaultdict
from itertools import chain

import numpy as np

import coop_life
import creature_view
from chicken_coop import (COOP_FLOOR, DEPTH, RUN_END, RUN_FLOOR, RUN_ROOF_HEIGHT, SERVICE_DOOR, SERVICE_FACE, SERVICE_LEAF,
                          SPAWNS, WIDTH, chicken_coop, service_door_records)
from chicken_ecology import MIN_STOCK, PLANT, STOCK_TARGET, layout, population_counts
from light_table_parts import _machine
from light_table_scene import Placement, compose
import plant_objects
from house_edit_tools import precision_tool_bag
from map_service_cabinet import (AUTOMATOR, FLOOR_OUTLET, FRONT, GAME_IO, HALF_WIDTH, WIRED_HEIGHT, JOYSTICK, MAP_POSITION, MAP_SERVER, REAR, UPS,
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
                      ups_chip_products=None):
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
    placed = [Placement("plane", plane, (0., 0., 0.)), Placement("cabinet", cabinet_shell(hinged=True), MAP_POSITION)]
    equipment = list(minimum_rack_placements()) if not with_coop else []
    placed.extend(equipment)
    developer_records, catalogue_report = [], []
    bag_pose = cabinet_pose + 2
    bag_at = (MAP_POSITION[0], WIRED_HEIGHT, MAP_POSITION[2] + .02)
    if not with_coop:
        placed.append(Placement("Precision tool bag", precision_tool_bag(), bag_at))
    workshop = fabricator_placements() if fabricator_play_set else ()
    placed.extend(workshop)
    portable_probes = {}
    if card_diagnostic_bench:
        from card_diagnostic_bench import bnc_stock, cable_jackets, placements as diagnostic_placements, probes, wire_factory_placements

        bench = diagnostic_placements(folder / "front-panel", live_cabling=diagnostic_bench_table is not None)
        placed.extend(bench)
        workshop += bench[:1]
        tools = [*probes()]
        if diagnostic_bench_table is not None:
            rack, outlet, crimper = wire_factory_placements()
            placed.extend((rack, outlet, *cable_jackets()))
            tools.extend((bnc_stock(), crimper))
        for pose, probe in enumerate(tools, start=bag_pose + 1):
            portable_probes[probe.name] = (probe, pose)
            placed.append(probe)
    first_catalogue_pose = bag_pose + len(portable_probes) + 1
    low_limit, high_limit = numbers("minimum"), numbers("maximum")
    definitions = developer_parts(object_catalogue, shared, np.subtract(high_limit, low_limit),
                                  developer_records, catalogue_report,
                                  first_pose=first_catalogue_pose) if not with_coop and object_catalogue is not None else ()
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
        from card_diagnostic_bench import power_leads

        cables = compose(power_leads(graph))
        for key in ("nodes", "edges"):
            graph[key].extend(cables[key])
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
                elif (owner := identity.split("/", 1)[0]) in portable_probes:
                    owners[identity] = portable_probes[owner][1]
                elif body.get("map_cabinet_door"):
                    owners[identity] = cabinet_pose + (body["map_cabinet_door"] == "rear")
                elif identity.startswith("coop/hen_"):
                    owners[identity] = 1 + int(scope.removeprefix("hen_"))
                elif identity.partition("/")[0] in lives:
                    owners[identity] = lives[identity.partition("/")[0]]
                elif with_coop and identity.rpartition(".")[2] in SERVICE_LEAF:
                    owners[identity] = DOOR_POSE
                if _panel_role(body) is not None:
                    controls[identity] = np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation
                key = id(part.geometry)
                if key not in shapes:
                    vertices, normals = part.geometry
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
                if finish := body.get("engine_finish"):
                    material = f"engine_sim_{finish.name}"
                    engine_finishes[material] = {"pbr": finish.pbr_record(), "phong": finish.phong_record()}
                placements.append([first, count, material, identity, part.frame.tolist(), part.translation.tolist(),
                                   body.get("phong_segment", -1), 0, None, None, False, scope, [], None, identity, bridge])

    eye = numbers("camera")
    walk = {
        "schema": "engine-toy.house-walk-v1",
        "camera": {"first_person": {"eye_m": eye[:3], "target_m": eye[3:6],
                                    "fov_degrees": eye[6], "eye_height_m": eye[7]}},
        "connections": [],
        "floor_surfaces": {"map": [{"part": "plane/flat-plane.surface", "polygon_m": [p.tolist() for p in polygon]}]},
        "collision_boxes": [
            {"part": "cabinet", "center_m": box[2:5], "half_extent_m": box[5:8],
             "axes": np.eye(3).tolist(), "walk_support": False}
            for box in ([float(value) for value in line.split()[1:]] for line in scene if line.startswith("box "))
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
    face_nodes = [dict(node, power_switch=True) if node.get("blank_ups_button") else node for node in graph["nodes"]]
    missing_bindings = []
    bindings = placed_panel_controls(face_nodes, orphaned=missing_bindings)
    data["faceplates"] = _face_controls(face_nodes, controls, board_controls=bindings)
    if missing_bindings:
        data["unbound_panel_controls"] = missing_bindings
    records = developer_records + control_records(data["faceplates"])
    records.extend(workshop_collision(graph, workshop))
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
        cabinet = ((cx - HALF_WIDTH, cy, cz + REAR), (cx + HALF_WIDTH, cy + WIRED_HEIGHT, cz + FRONT))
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
        records.extend((
            f'map_blank_service_rack "{MAP_SERVER}" "{AUTOMATOR}"',
            "map_wired_head",
            f'map_joystick_reader "{JOYSTICK}/joystick-reader.board" "{GAME_IO}/game-io.board"',
            f'map_blank_power "{FLOOR_OUTLET}" "{UPS}" "{descriptor}" {rated:g}',
            f'map_inventory_board "{MAP_SERVER}/inventory_board" "nodus.studio.inventory" {item + 1 + len(portable_probes)} 10 1',
            f'inventory_part "Precision tool bag" "Precision tool bag" {bag_pose} 1 {x} {y} {z} 0 0 0 .13 0 0 ""',
            f'inventory_portable {item} {x-.105} {y} {z-.067} {x+.105} {y+.050} {z+.067} "machine-service"',
        ))
        for index, (probe, pose) in enumerate(portable_probes.values(), start=item + 1):
            x, y, z = probe.at_m
            if probe.name == "bnc-patch-stock":
                from card_diagnostic_bench import bnc_records, cable_relax_descriptor, CRIMPER, FABRICATOR, FABRICATOR_OUTLET, FINISHED_LEAD_M

                crimper = item + 2 + list(portable_probes).index(CRIMPER)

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
            records.extend((
                f'inventory_part "{probe.name}" "{probe.machine.label}" {pose} 1 {x} {y} {z} 0 0 0 .074 0 0 ""',
                f'inventory_portable {index} {x-.063} {y} {z-.008} {x+.070} {y+.017} {z+.008} "scope-probe"',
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
    return records, lower_property(document, assets, folder, standalone_walk=True, pose_owners=owners)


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


def control_records(faceplates):
    """The placed buttons a hand can press, as the house's scenes declare them."""
    from src.compiler.machine_studio_property_target import _package_face_controls

    lines = []
    _package_face_controls(faceplates, {}, {},
                           lambda *words: lines.append(" ".join(map(str, words))), lambda text: json.dumps(str(text)))
    installed_controls = ('"creature_view"', '"power"', '"nodus.studio.phong.panel"', '"nodus.studio.video.matrix"',
                          '"nodus.studio.joystick_reader"')
    return [line for line in lines if any(firmware in line for firmware in installed_controls)]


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
