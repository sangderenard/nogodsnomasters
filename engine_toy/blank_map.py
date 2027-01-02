"""Lay an authored flat map with the native Walk / Collide board."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from map_service_cabinet import (MAP_SERVER, UNION_RACK_UNITS, cabinet_collision, cabinet_collision_records,
                                 cabinet_door_records)


ENGINE = Path(__file__).resolve().parent
WORKSPACE = ENGINE.parent
TEMPLATE = ENGINE / "maps" / "flat-plane.sdl.txt"
PLAY = ENGINE / "maps" / "flat-plane.play.sdl.txt"
DEFAULT_ASSETS = WORKSPACE / "turing/build/meowdoku/web"
PLANT_LAW = WORKSPACE / "studio-game/artifacts/plant-law"      # plant_law.py <folder> compiles it
BLANK_HEAD_PORT = 18920
COOP_HEAD_PORT = 18940
TEXT_LEDGER = WORKSPACE / "studio-game/artifacts/true-blank/purchases.json"
TEXT_CATALOGUE = WORKSPACE / "studio-game/actor-house/assembler-development/placeable-machines"
TEXT_PINS = "text-archetypes.json"


# The source inputs to these factories and their placements. Keep the scope
# explicit: a trace of arbitrary files read during assembly would also include
# the Safe's purchase book, machine-local settings and binary caches.
_TOOL_SOURCES = """
    automation blank_map compound_archetype house_edit_tools light_table_parts
    light_table_scene machine_object_export machines manufacture modular_assembly
    room_parts
""".split()
_CABINET_SOURCES = """
    battery_cells battery_harness battery_pack bench_cables blueprint_machine
    board_from_pcb board_layout blueprint_rooms cabinet cable_bake cable_factory connector_bin
    connector_grid cooling_parts crt_bench dc_power dimmer_law electrical_distribution
    electrical_hardware emissive_importance fasteners fft_spectrogram front_panel game_io_parts geometry_feed
    hardware_catalogue hardware_construction house_compute house_resident ic_parts
    lab_instrument lcd_display led_parts light_controls light_table_cabling
    mains_detail map_service_cabinet netplan network office_store panel_adjusters
    pcb print_labels rack_ground rack_network rack_parts rack_power rest_chip
    safe_cards safe_chip safe_parts segment_display server_parts servo_chip
    studio_property synth_panel synth_rack_parts tungsten_head_law ups_chips
    ups_harness ups_parts ups_schematic
""".split()


def _authored_sources(modules):
    """Retain exact authored bytes, including original line endings, in the object revision."""
    sources = {}
    for path in [TEMPLATE, *(ENGINE / (name + ".py") for name in modules)]:
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f"Invalid authored source: {path.name}")
        raw = path.read_bytes()
        sources[path.relative_to(WORKSPACE).as_posix()] = {
            "sha256": hashlib.sha256(raw).hexdigest(), "text": raw.decode("utf-8")}
    return sources


def author_text_archetypes(catalogue, *, ledger_path, safe_options=None):
    """Publish the assembled hardware once. No map is created or started here."""
    import graph_physics
    from automation import fit
    from compound_archetype import save_compound
    from house_edit_tools import edit_tool, precision_tool_bag
    from house_resident import geometry_filter, map_server
    from game_io_parts import blank_player_machine
    from machine_object_export import json_graph
    from map_service_cabinet import map_service_cabinet, object_library
    from safe_parts import safe_machine

    common = _authored_sources(_TOOL_SOURCES)
    assembly = {**common, **_authored_sources(_CABINET_SOURCES)}
    cabinet = map_service_cabinet(
        equipment=[("Map server", map_server(video=False)), ("Player", blank_player_machine()),
                   ("Safe", safe_machine(ledger_path=ledger_path, **(safe_options or {}))),
                   ("object-library", object_library()),
                   ("Geometry Filter", geometry_filter(with_los_selector=True))],
        cabled=True, ledger_path=ledger_path)
    revisions = {}
    for machine, factory in ((cabinet, map_service_cabinet), (edit_tool("room"), edit_tool),
                             (edit_tool("placement"), edit_tool), (precision_tool_bag(), precision_tool_bag)):
        fit(machine)
        graph = json_graph(machine.build_graph())
        provenance = {**graph.get("provenance", {}), "factory": f"{factory.__module__}.{factory.__name__}",
                      "object": machine.identity, "sources": assembly if machine is cabinet else common}
        revisions[machine.identity] = save_compound(
            catalogue, factory.__module__, machine.identity, machine.label, graph,
            tool=machine is not cabinet, provenance=provenance)
    return revisions


def _package_text_catalogue(catalogue, target, revisions):
    """Copy the admitted pins through the existing catalogue writer, preserving their access group."""
    from compound_archetype import catalogue_revision
    from examples.meowdoku.machine_catalogue import write

    for identity, revision in revisions.items():
        entry = catalogue_revision(catalogue, identity, revision, {"dev"})
        definition = entry["definition"]
        provenance = definition["graph"]["provenance"]
        sources = provenance.get("sources", {})
        factory = provenance["factory"].rsplit(".", 1)[0]
        if f"engine_toy/{factory}.py" not in sources or any(
                hashlib.sha256(record["text"].encode("utf-8")).hexdigest() != record["sha256"]
                for record in sources.values()):
            raise ValueError(f"Missing or changed authored source for {identity}")
        if Path(catalogue).resolve() == target.resolve():
            continue
        copied = write(target, entry["category"], identity, definition["title"], definition["graph"],
                       tool=definition["tool"], group=entry["group"], finishes=definition["finishes"])
        if copied != revision:
            raise ValueError(f"Catalogue changed while packaging {identity}")


def export_text_map(output, *, map_product, physics_scene, object_catalogue, revisions):
    """Place only the requested catalogue revisions, retaining the fitted MapState and vertical law."""
    import shlex
    import graph_physics  # Canonical checkout, as in save_maps.
    import rack_power
    from compound_archetype import load_compound
    from light_table_scene import Placement, compose
    from map_service_cabinet import (HEIGHT, IDENTITY, MAP_POSITION, cabinet_faceplates, cabinet_object_details,
                                     cabinet_service_parts, fitted_object_library)
    from safe_parts import fitted_cards
    from studio_property import _inventory_parts, living_map, player_seat_boards, rest_routes
    from src.compiler.machine_studio_property_target import ObjectRegister, _package_map_machine, write_faceplate_cache
    from src.compiler.abstract_ui_tools import InventoryItem, portable_control_permissions

    tool_offsets = {"room-tool": -.12, "placement-tool": .12}
    if not isinstance(revisions, dict) or set(revisions) != {IDENTITY, *tool_offsets, "precision-tool-bag"}:
        raise ValueError("True Blank requires its complete pinned archetype set")
    machines = {key: load_compound(object_catalogue, key, revision, {"dev"})
                for key, revision in revisions.items()}
    cabinet = machines[IDENTITY]
    kit = machines["precision-tool-bag"].document
    action, = (a for a in kit["actions"] if a["gesture"] == "held-primary" and a["operation"] == "inventory_use")
    wrench, = (n for n in kit["nodes"] if n["identity"] == action["destination"])
    if action["fabrication_key"] != wrench["fabrication_key"]:
        raise ValueError("The Precision action and its physical tool have different revisions")
    base = [line for line in TEMPLATE.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    fields = {key: shlex.split(value) for key, value in (line.split(" ", 1) for line in base)}
    holder, = fields["map_machine"]
    x, y, z = MAP_POSITION
    placements = [Placement(holder, cabinet, MAP_POSITION)]
    for identity, offset in tool_offsets.items():
        tool = machines[identity]
        placements.append(Placement(holder + "/" + tool.label, tool, (x + offset, y + HEIGHT, z)))
    graph = compose(placements)
    fitted_cards(graph)
    library_board, library_chip, _ = fitted_object_library(graph)
    nodes = {n["identity"]: n for n in graph["nodes"]}
    if len(nodes) != len(graph["nodes"]):
        raise ValueError("Duplicate placed part in the object library")
    def board(name):
        found, = (n for n in graph["nodes"] if n.get("pcb_machine", {}).get("name") == name)
        return found

    geometry = board("geometry-filter")
    geometry_owner = geometry["identity"].rsplit("/", 1)[0]
    if geometry_owner not in rack_power.plugged(graph) or not any(
            chip["source"] == "nodus.studio.geometry.filter"
            for pcb_board in geometry["pcb_machine"]["boards"] for chip in pcb_board["chips"]):
        raise ValueError("The placed cabinet needs its powered Geometry Filter")

    server, walker, card = board("house-map-server"), board("walk_collide"), board("pather")
    slot, = (n["expansion_slot"] for n in graph["nodes"] if n.get("expansion_slot", {}).get("accepts") == "pather")
    if not slot["installed"] or not card["identity"].endswith("/" + slot["card"]):
        raise ValueError("The map server needs its seated PATHER card")
    game_boards = player_seat_boards(nodes)
    if not game_boards:
        raise ValueError("No Player machine in the service cabinet")
    portable = {key: node for key, node in nodes.items()
                if any(key.startswith(pl.name + "/") for pl in placements[1:])}
    tools = _inventory_parts(portable)
    if not tools:
        raise ValueError("No portable equipment on the cabinet")
    service = cabinet_service_parts(graph, holder, wrench=wrench)
    items = [*tools, *service]
    indexes = {item["part"]: index for index, item in enumerate(items)}
    if len(indexes) != len(items) or not indexes.keys() <= nodes.keys():
        raise ValueError("Each Inventory pose needs a distinct physical target")
    origin, u, v = [list(map(float, fields["surface"][i:i+3])) for i in (0, 3, 6)]
    polygon = [origin, u, [a+b-c for a, b, c in zip(u, v, origin)], v]
    room = "Plane"
    walk = {"floor_surfaces": {room: [{"polygon_m": polygon}]}, "connections": [],
            "room_contracts": {room: {"parent": None}}, "spawn": {"floor": room}}
    graph.update(identity="true-blank", label="True Blank")
    layout = [{"id": pl.machine.identity, "revision": revisions[pl.machine.identity],
               "title": pl.machine.label, "placement": pl.name, "at_m": pl.at_m,
               "provenance": pl.machine.document["provenance"]} for pl in placements]
    graph["provenance"] = {"placements": layout, "archetypes": revisions}
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    _package_text_catalogue(object_catalogue, output / "catalogue", revisions)
    # The service cabinet is the map's native holder. Preserve the actual board,
    # its network address, table contract and installed firmware.
    data = {"map_machine": {"board": server["identity"], "circuit": {**server["pcb_machine"], "name": holder}},
            "map_occupants": [{"identity": "Player", "room": room, "local_player": True,
                               "eye_m": list(map(float, fields["camera"][:3]))}],
            "rest_routes": rest_routes(graph), "walk": walk, "living_map": living_map(graph, walk),
            "map_display": {"levels": list(walk["floor_surfaces"])}, "inventory_parts": items,
            "player_seat_boards": game_boards}
    records = [line for line in base if line.split()[0] not in ("map_machine", "map_walk_board", "poses")]
    def add(*values):
        if values[0] == "map_place":
            # Keep MapState's place order and name. Blank's region bounds
            # belong to the same floor polygons that feed Walk and PATHER.
            surfaces = walk["floor_surfaces"][json.loads(values[1])]
            axes = tuple(zip(*(point for surface in surfaces for point in surface["polygon_m"]), strict=True))
            values = (*values, *map(min, axes), *map(max, axes))
        records.append(" ".join(map(str, values)))

    q = json.dumps
    _package_map_machine(data, output, None, Path(map_product).resolve(strict=True), add, q)
    # Each cell addresses the actual part at this index in the exported
    # machine's nodes array. No rendered instance buffer is needed.
    register = ObjectRegister()
    for ordinal, node in enumerate(graph["nodes"]):
        register.place(node["identity"], ordinal)
    add("map_object_store", q(library_board["identity"]), q(library_chip["source"]))
    register.write(output, add, q)
    chip, = (c for b in walker["pcb_machine"]["boards"] for c in b["chips"] if c["name"] == "walk")
    add("map_walk_board", q(walker["identity"]), q(chip["source"]))
    pather, = (c for b in card["pcb_machine"]["boards"] for c in b["chips"] if c["name"] == "pather")
    add("map_chip", q(pather["kind"]), q(pather["source"]))
    for board in game_boards:
        add("map_player_seat_board", q(board["board"]), board["reserved"], board["public"])
    # The same placed machine can be addressed by walking, by a menu or by
    # an aimed use. A cabinet shelf alone does not make a portable a chassis.
    rack_owners = {key.rsplit("/", 1)[0] for key, node in nodes.items() if "rack" in node}
    rack_owners.update(item["part"] for item in service)
    for owner in sorted(rack_owners):
        add("map_player_rack", q(owner))
    add("map_player_journeys")
    add("map_retain_player_inventory")
    # The saved physics declaration carries the exact DLL, entry and ordered buffer ABI.
    law = [line for line in Path(physics_scene).read_text(encoding="utf-8").splitlines()
           if line.startswith(("physics ", "input ", "output "))]
    binary, entry = next(shlex.split(line)[1:] for line in law if line.startswith("physics "))
    if not Path(binary).is_file() or not entry or not all(any(line.startswith(k) for line in law)
                                                       for k in ("input ", "output ")):
        raise ValueError("The installed world physics product is incomplete")
    records.extend(law)
    add("poses", 1 + len(items))
    def box(pose, center, half):
        add("box", pose, 0, *center, *half, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 0)

    # The shell is the fixed object in the map, not the enclosing map
    # machine. The portable boxes already have pose owners in inventory_part.
    center, half = cabinet_collision()
    add("map_placement_bounds", q(f"{holder}/{cabinet.identity}"),
        *(x - r for x, r in zip(center, half)), *(x + r for x, r in zip(center, half)))
    box(0, center, half)
    for index, item in enumerate(items):
        part = InventoryItem(identity="held:" + item["part"], entity=item["part"],
                             name=item["label"], is_tool=item["tool"])
        add("inventory_part", q(part.entity), q(part.name), index + 1, int(part.is_tool),
            *item["position"], *item["normal"], item["radius"], int(item["requires_tool"]), 0, q(""))
        if item.get("chassis"):
            add("inventory_chassis", index, *item["rest_origin"], *item["target_half"],
                *(indexes[key] for key in item.get("release", ())))
            poses = [indexes[child["part"]] + 1 for child in service if child.get("bench_parent") == part.entity]
            add("inventory_chassis_poses", index, index + 1, *poses)
            continue
        if parent := item.get("bench_parent"):
            add("inventory_service", index, indexes[parent], int(item.get("cover", False)),
                *(indexes[key] for key in item.get("release", ())))
            if item.get("cover"):
                add("inventory_fixed_service", index, q(item["tool_revision"]))
            continue
        lo, hi = item["portable_bounds"]
        add("inventory_portable", index, *lo, *hi, q(item["interaction_tool"]))
        mounted = any(part.entity == owner or part.entity.startswith(owner + "/") for owner in rack_owners)
        for identity, control, allowed in portable_control_permissions(item, mounted=mounted):
            add("map_player_permission", q(identity), q(control), allowed)
        box(index + 1, [(a + b) / 2 for a, b in zip(lo, hi)], [(b - a) / 2 for a, b in zip(lo, hi)])
    # Retain the machine interface as well as the narrator's observations.
    # Both refer to the same placed controls, pin bindings and panel geometry.
    panels, bindings = cabinet_faceplates(graph, holder)
    write_faceplate_cache({"faceplates": panels, "machine_actions": graph["actions"], "walk": walk},
                          output / "faceplates.json")
    # The narrator reads its existing four-column detail file as bytes. Keep
    # the authored fields intact, including LF line endings on Windows.
    details = cabinet_object_details(graph, holder, room, tools, panels=panels, bindings=bindings)
    (output / "object_details.tsv").write_bytes(details.encode("utf-8"))
    (output / TEXT_PINS).write_text(json.dumps(revisions, indent=2), encoding="utf-8")
    (output / "catalogue-layout.json").write_text(json.dumps(layout, indent=2), encoding="utf-8")
    scene = output / "true-blank.sdl.txt"
    scene.write_text("\n".join(records) + "\n", encoding="utf-8")
    (output / "service-cabinet.machine.json").write_text(json.dumps(graph), encoding="utf-8")
    return scene


def save_maps(output, builder, library, coop_canvas=None, assets=DEFAULT_ASSETS, plant_law=PLANT_LAW,
              object_catalogue=None, shared=False, mounted_canvases=(), video_rack=False,
              blank_head_port=BLANK_HEAD_PORT, bench_line=False, fabricator_play_set=False,
              card_diagnostic_bench=False, diagnostic_bench_table=None, ups_chip_products=None,
              union_true_blank=False, map_product=None, ledger_path=TEXT_LEDGER,
              machines=(), rooms=(), products=None, name=None):
    import graph_physics  # Make the canonical Turing checkout visible.
    from src.compiler.abstract_ui_physics import (
        compile_symbolic_world_physics_c,
        symbolic_world_physics_equations,
    )

    from blank_map_render import COOP_POSES, coop_collision_records, machine_collision_records, package_rendering, room_collision_records
    from chicken_coop import RUN_FLOOR

    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if object_catalogue is None:
        object_catalogue = output / "machine-source-objects"
        from machine_object_export import export

        export(object_catalogue, (ENGINE, WORKSPACE / "turing/examples"))
    elif not Path(object_catalogue).is_dir():
        raise ValueError(f"Machine Sim object directory does not exist: {object_catalogue}")
    law = compile_symbolic_world_physics_c().compile(output / "physics")
    defaults = {parameter.name: parameter.default for parameter in symbolic_world_physics_equations().parameters}
    records = TEMPLATE.read_text(encoding="utf-8").splitlines()
    rack_units = UNION_RACK_UNITS if union_true_blank else None
    records.extend(cabinet_collision_records(units=rack_units))
    binary = law.library_path.as_posix()
    records.append(f"physics {json.dumps(binary)} {json.dumps(law.name)}")
    records.extend(f"input {name} {defaults.get(name, 0.)}" for name in law.input_names)
    records.extend(f"output {name}" for name in law.output_names)

    play = PLAY.read_text(encoding="utf-8").splitlines()
    if diagnostic_bench_table is not None and not card_diagnostic_bench:
        raise ValueError("Use the diagnostic instrument table with the card diagnostic bench")
    mounts = [f"map_mount_canvas {json.dumps(name)} {json.dumps(Path(path).resolve(strict=True).as_posix())}"
              for name, path in mounted_canvases]
    for placement in machines:
        records.extend(machine_collision_records(placement))

    def save(name, scene_records, head_port, *, with_coop=False):
        folder = output / f"{name}.render"
        door_pose = COOP_POSES if with_coop else 1
        scene_records = [f"poses {door_pose + 2}" if line.startswith("poses ") else line for line in scene_records]
        scene_only, render_scene = package_rendering(folder, scene_records, law, defaults, assets, with_coop=with_coop,
                                                    plant_law=plant_law, object_catalogue=object_catalogue, shared=shared,
                                                    cabinet_pose=door_pose,
                                                    fabricator_play_set=fabricator_play_set and not with_coop,
                                                    card_diagnostic_bench=card_diagnostic_bench and not with_coop,
                                                    diagnostic_bench_table=None if with_coop else diagnostic_bench_table,
                                                    ups_chip_products=ups_chip_products,
                                                    union_true_blank=union_true_blank and not with_coop,
                                                    ledger_path=ledger_path,
                                                    map_product=map_product, machines=machines, products=products,
                                                    rooms=() if with_coop else rooms)
        if veil := 0 if with_coop else next((room.veil for room in rooms if getattr(room, "veil", 0)), 0):
            scene_records = [" ".join([*line.split()[:10], str(veil)]) if line.startswith("surface ") and line.split()[10:] in ([], ["0"]) else
                             f"box {veil} {line[6:]}" if line.startswith("box 0 ") else line for line in scene_records]
        if bounds := None if with_coop else next((room.bounds for room in rooms if getattr(room, "bounds", None)), None):
            walks = {"minimum": np.minimum, "maximum": np.maximum}              # a level may reach farther than the template's floor
            scene_records = [" ".join([key, *(f"{v:.9g}" for v in walks[key](bounds[key == "maximum"], [float(v) for v in line.split()[1:4]]))])
                             if (key := line.split(" ")[0]) in walks else line for line in scene_records]
        rendered = render_scene.read_text(encoding="utf-8").splitlines()
        render_records = [line for line in rendered if line.startswith(
            ("sun ", "map_object_class ", "map_object ", "map_unit ", "panel_screen "))]
        if card_diagnostic_bench and not with_coop:
            from card_diagnostic_bench import bench_control_records, cable_factory_records, scope_spawn

            camera_record = scope_spawn(rendered)
            scene_records = [camera_record if line.startswith("camera ") else line for line in scene_records]
            render_records.extend(bench_control_records(scene_only, rendered))
            if diagnostic_bench_table is not None:
                render_records.extend(cable_factory_records(folder, rendered))
        if not with_coop:
            views = [view for room in rooms if (view := getattr(room, "spawn_camera", None)) is not None]
            if len(views) > 1:
                raise ValueError("A Blank level has one starting camera")
            if views:
                camera_record = "camera " + " ".join(f"{value:.9g}" for value in views[0])
                scene_records = [camera_record if line.startswith("camera ") else line for line in scene_records]
        if any(line.startswith("poses ") for line in scene_only):
            scene_records = [line for line in scene_records if not line.startswith("poses ")]
        scene = output / f"{name}.sdl.txt"
        if with_coop:
            play_records = [
                'map_joystick_reader "Service cabinet/Joystick Reader" "Service cabinet/Game I/O"',
                'map_av_dish "Service cabinet/AV"',
                *play,
            ]
        else:
            old_walker = "Service cabinet/Walk and Collide"
            walker = f"{MAP_SERVER}/house-map-server.walk_board" if union_true_blank else f"{MAP_SERVER}/Walk and Collide"
            if union_true_blank:
                scene_records = [line.replace(old_walker, walker) for line in scene_records
                                 if not line.startswith("map_machine ")]
                play_records = [line.replace(old_walker, walker)
                                .replace("Service cabinet/pose_output", f"{MAP_SERVER}/pose_output")
                                for line in play
                                if not line.startswith(("map_compute_fiber ", "map_object_store "))]
            else:
                scene_records = ['map_machine "Blank"' if line.startswith("map_machine ")
                                 else line.replace(old_walker, walker) for line in scene_records]
                play_records = [line.replace(old_walker, walker)
                                .replace("Service cabinet/pose_output", f"{MAP_SERVER}/pose_output")
                                for line in play if not line.startswith("map_compute_fiber ")]
        bench = ()
        if bench_line and video_rack and not with_coop:
            from cooling_parts import MAINS_NOMINAL_V

            bench = (f"map_blank_rack_line {MAINS_NOMINAL_V:g}",)
        doors = cabinet_door_records(door_pose, units=None if with_coop else rack_units)
        scene.write_text("\n".join([*scene_records, *scene_only, *doors, *render_records, *play_records,
                                    *bench, *(() if with_coop else mounts), f"map_native_head_peer {head_port}"]) + "\n",
                         encoding="utf-8")
        canvas = output / f"{name}.canvas"
        subprocess.run([str(builder), str(scene), str(folder), str(library), str(canvas), "--blank-map"], check=True)
        return canvas

    default = "blank-union-map" if union_true_blank else ("fabricator-map" if fabricator_play_set else "blank-map")
    if card_diagnostic_bench:
        default = "card-diagnostic-map"
    blank = save(name or default, records, blank_head_port)
    if coop_canvas is None:
        return blank, None
    coop_file = Path(coop_canvas).resolve(strict=True).as_posix()
    coop = [f"poses {COOP_POSES}" if line.startswith("poses ") else line for line in records]
    coop.extend(coop_collision_records())
    coop.append(f'map_mount_canvas "Chicken coop" {json.dumps(coop_file)}')
    coop.append(f'map_flock_placement "chicken_coop/carrier/nn-training-carrier/flock controls" 0 {RUN_FLOOR} 0')
    coop.append('map_cable "@Chicken coop.*:hen_poses > @Service cabinet/Walk and Collide.walk_collide:edits" '
                '"bytes 144 slots 64 empty skip"')
    placed = save("coop-map", coop, COOP_HEAD_PORT, with_coop=True)
    return blank, placed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--text-only", action="store_true", help="Lay the text player map without a video head")
    parser.add_argument("--union-template", action="store_true",
                        help="Lay the Blank U True Blank default template (full video + True Blank object config + Diagnostic controls + auto-fuse)")
    parser.add_argument("--author-text-archetypes", action="store_true",
                        help="Publish the fitted machine definitions and write their revisions without laying a map")
    parser.add_argument("--text-archetypes", type=Path, help="Pinned text-archetypes.json from the author step")
    parser.add_argument("--map-product", type=Path, help="Installed MapState product directory")
    parser.add_argument("--physics-scene", type=Path, help="Blank SDL with installed world physics DLL and ABI")
    parser.add_argument("--ledger", type=Path, default=TEXT_LEDGER, help="True Blank Safe purchase ledger")
    parser.add_argument("--builder", type=Path,
                        default=WORKSPACE / "studio-game/build-next/Release/nodus_house_build.exe")
    parser.add_argument("--library", type=Path, default=WORKSPACE / "nodus/module_library")
    parser.add_argument("--coop-canvas", type=Path)
    parser.add_argument("--video-rack", action="store_true", help="Use with --bench-line. Blank always fits the video rack.")
    parser.add_argument("--fabricator-play-set", action="store_true",
                        help="Place the Fabricator rack, sheet cutter, brake and design workbench on Blank")
    parser.add_argument("--card-diagnostic-bench", action="store_true",
                        help="Fabricate and place the tone panel and diagnostic instruments on Blank")
    parser.add_argument("--diagnostic-bench-table", type=Path,
                        help="Mount the diagnostic instruments from a compiled Nodus machine bench table")
    parser.add_argument("--bench-line", action="store_true", help="Use nominal line voltage at the isolated rack rockers")
    parser.add_argument("--ups-chip-products", type=Path, help="Reuse the compiled UPS board's chip manifest")
    parser.add_argument("--head-port", type=int, default=BLANK_HEAD_PORT, help="Base loopback port for the Blank Play head")
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS, help="Marble Studio asset directory")
    catalogue_source = parser.add_mutually_exclusive_group()
    catalogue_source.add_argument("--object-catalogue", type=Path, help="Directory of Machine Sim object definitions")
    catalogue_source.add_argument("--download-object-catalogue", type=Path, metavar="NEW_DIRECTORY",
                                  help="Fetch the signed-in Meowdoku account's approved definition files before laying the map")
    parser.add_argument("--shared", action="store_true", help="Require Meowdoku approval for catalogue placement")
    parser.add_argument("--mount-canvas", action="append", nargs=2, default=[], metavar=("MACHINE", "CANVAS"),
                        help="Mount a saved machine canvas in the blank map")
    parser.add_argument("--machine", action="append", nargs=5, default=[], metavar=("PLACEMENT", "GRAPH", "X", "Y", "Z"),
                        help="Stand a saved machine graph on the map's floor. The parts it names under \"collision\" are solid")
    parser.add_argument("--room", nargs=4, metavar=("MODULE", "X", "Y", "Z"),
                        help="Stand a room with machines of its own on the map (holodeck_room.level)")
    parser.add_argument("--products", type=Path, help="The room's compiled laws, a folder each")
    parser.add_argument("--name", help="The level's file name")
    parser.add_argument("--studio-cabinet", action="store_true",
                        help="Export the cabinet shell and installed equipment for authoring")
    args = parser.parse_args()
    if args.author_text_archetypes:
        if any((args.text_only, args.text_archetypes, args.coop_canvas, args.mount_canvas, args.studio_cabinet,
                args.map_product, args.physics_scene, args.download_object_catalogue)):
            parser.error("Authoring is separate from laying a map")
        pins = author_text_archetypes(args.object_catalogue or TEXT_CATALOGUE, ledger_path=args.ledger)
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / TEXT_PINS).write_text(json.dumps(pins, indent=2), encoding="utf-8")
        return
    if args.text_only:
        if args.coop_canvas or args.mount_canvas or args.studio_cabinet or args.download_object_catalogue:
            parser.error("--text-only takes the fitted text cabinet alone")
        if not args.map_product or not args.physics_scene or not args.text_archetypes:
            parser.error("--text-only requires --map-product, --physics-scene and --text-archetypes")
        scene = export_text_map(args.output, map_product=args.map_product, physics_scene=args.physics_scene,
                                object_catalogue=args.object_catalogue or TEXT_CATALOGUE,
                                revisions=json.loads(args.text_archetypes.read_text(encoding="utf-8")))
        subprocess.run([str(args.builder.resolve()), str(scene), str(scene.parent), str(args.library.resolve()),
                        str(scene.parent / "true-blank.canvas"), "--blank-map"], check=True)
        return
    if args.union_template and not args.map_product:
        parser.error("--union-template requires --map-product")
    if not args.union_template and (args.map_product or args.physics_scene or args.text_archetypes):
        parser.error("--map-product, --physics-scene and --text-archetypes require --text-only (or --map-product with --union-template)")
    from light_table_scene import Placement
    from modular_assembly import AssembledMachine

    machines = []
    for placement, graph, *at in args.machine:
        document = json.loads(Path(graph).read_text(encoding="utf-8"))
        machines.append(Placement(placement, AssembledMachine(document["identity"], document["label"], "", document), tuple(map(float, at))))
    products = args.products and args.products.resolve(strict=True)
    rooms = []
    if args.room:
        import importlib

        import graph_physics  # noqa: F401  the canonical Turing checkout

        module, *at = args.room
        rooms.append(importlib.import_module(module).level(tuple(map(float, at)), products))
    if args.download_object_catalogue:
        import graph_physics  # Make the canonical Turing checkout visible.
        from examples.meowdoku.machine_catalogue_client import download

        download(args.download_object_catalogue)
        args.object_catalogue = args.download_object_catalogue
        args.shared = True
    save_maps(args.output, args.builder.resolve(), args.library.resolve(), args.coop_canvas, args.assets.resolve(),
              object_catalogue=args.object_catalogue, shared=args.shared,
              mounted_canvases=args.mount_canvas, video_rack=args.video_rack, blank_head_port=args.head_port,
              bench_line=args.bench_line, fabricator_play_set=args.fabricator_play_set,
              card_diagnostic_bench=args.card_diagnostic_bench,
              diagnostic_bench_table=args.diagnostic_bench_table,
              ups_chip_products=args.ups_chip_products,
              union_true_blank=args.union_template,
              map_product=args.map_product,
              ledger_path=args.ledger, machines=machines, rooms=rooms, products=products, name=args.name)
    if args.studio_cabinet:
        from machine_obj import part_scene_archive
        from map_service_cabinet import cabinet_shell, map_service_cabinet
        from studio_parts import studio_part

        shell = studio_part("map-service-cabinet", cabinet_shell())
        (args.output / "map-service-cabinet.scene.zip").write_bytes(part_scene_archive(shell))
        graph = map_service_cabinet().build_graph()
        (args.output / "map-service-cabinet.machine.json").write_text(json.dumps(graph), encoding="utf-8")


if __name__ == "__main__":
    main()
