"""The text map uses the same fitted boards as the map and player machines."""

import hashlib
import json
from pathlib import Path
import shlex

import pytest

from blank_map import TEXT_PINS, WORKSPACE, author_text_archetypes, export_text_map
from house_resident import map_server
from map_service_cabinet import IDENTITY as CABINET_ID, RACK_UNITS
from office_store import SAFE_CURRENCY_USD
from studio_property import player_seat_boards


def test_text_map_keeps_navigation_card_without_the_video_board():
    text = map_server(video=False).build_graph()
    standard = map_server().build_graph()
    for graph in (text, standard):
        slot, = (n["expansion_slot"] for n in graph["nodes"] if n.get("expansion_slot", {}).get("accepts") == "pather")
        assert slot["installed"] and any(n["identity"] == slot["card"] for n in graph["nodes"])
    assert any(n.get("map_console_dvi") for n in standard["nodes"])
    assert not any(n.get("map_console_dvi") for n in text["nodes"])


def test_fitted_text_export_on_installed_products(tmp_path, monkeypatch):
    assets = WORKSPACE / "studio-game/actor-house"
    product = assets / "game/map-machine/product"
    physics = assets / "assembler-development/fabrication-template/blank-map.sdl.txt"
    if not physics.is_file() or not (product / "nodus-row-tool-product.receipt").is_file():
        pytest.skip("Requires the installed native physics and MapState products")
    # Any accidental read from the House ledger must fail.
    monkeypatch.setenv("STUDIO_PURCHASES", str(tmp_path))
    from office_store import player_scope
    ledger = tmp_path / "purchases.json"
    scope = player_scope(ledger, tmp_path.name + "-private-player-scope")
    catalogue = tmp_path / "authored-catalogue"
    pins = author_text_archetypes(catalogue, ledger_path=ledger)
    assert set(pins) == {CABINET_ID, "room-tool", "placement-tool", "precision-tool-bag"}
    sources = dict(map_product=product, physics_scene=physics, object_catalogue=catalogue)
    with pytest.raises(ValueError, match="complete pinned"):
        export_text_map(tmp_path, **sources, revisions={})
    with pytest.raises(KeyError):
        export_text_map(tmp_path, **sources, revisions={**pins, CABINET_ID: "0" * 64})
    path = export_text_map(tmp_path, **sources, revisions=pins)
    rows = [shlex.split(s) for s in path.read_text(encoding="utf-8").splitlines()]
    graph = json.loads((tmp_path / "service-cabinet.machine.json").read_text(encoding="utf-8"))
    assert json.loads((tmp_path / TEXT_PINS).read_text()) == graph["provenance"]["archetypes"] == pins
    layout = json.loads((tmp_path / "catalogue-layout.json").read_text(encoding="utf-8"))
    assert graph["provenance"]["placements"] == layout
    assert {row["id"] for row in layout} == {CABINET_ID, "room-tool", "placement-tool"}
    assert {row["placement"] for row in layout} == {n["placement"] for n in graph["nodes"]}
    from compound_archetype import catalogue_revision, load_compound
    bundled = tmp_path / "catalogue"
    for identity, revision in pins.items():
        entry = catalogue_revision(bundled, identity, revision, {"dev"})
        assert entry == catalogue_revision(catalogue, identity, revision, {"dev"})
        with pytest.raises(KeyError):
            load_compound(bundled, identity, revision, {"member"})
        provenance = entry["definition"]["graph"]["provenance"]
        retained = provenance["sources"]
        assert "engine_toy/house_edit_tools.py" in retained
        assert "engine_toy/blank_map.py" in retained
        assert "engine_toy/maps/flat-plane.sdl.txt" in retained
        assert scope not in json.dumps(entry)
        for name, source in retained.items():
            path = (WORKSPACE / name).resolve(strict=True)
            assert path.is_relative_to(WORKSPACE / "engine_toy")
            assert path.suffix == ".py" or name == "engine_toy/maps/flat-plane.sdl.txt"
            assert path.read_bytes() == source["text"].encode("utf-8")
            assert hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"]
        if identity == CABINET_ID:
            from light_table_cabling import drape_source
            assert drape_source() in retained["engine_toy/light_table_cabling.py"]["text"].replace("\r\n", "\n")
            for module in ("game_io_parts", "map_service_cabinet", "safe_parts", "safe_cards",
                           "house_resident", "blueprint_machine", "fasteners", "pcb"):
                assert f"engine_toy/{module}.py" in retained
    for row in layout:
        assert row["revision"] == pins[row["id"]]
        source = load_compound(catalogue, row["id"], row["revision"], {"dev"}).document
        assert row["provenance"] == source["provenance"]
        assert [n["identity"] for n in graph["nodes"] if n["placement"] == row["placement"]] == [
            row["placement"] + "/" + n["identity"] for n in source["nodes"]]
    nodes = {n["identity"]: n for n in graph["nodes"]}
    import rack_power
    from safe_parts import fitted_cards, SLOTS
    assert fitted_cards(graph) == SLOTS
    inlet = rack_power.solve_rack_power(graph)["instruments"]["Service cabinet/Safe"]
    print("Safe input", inlet, flush=True)
    assert inlet["inlet_v"] >= 108.
    filters = [node for node in nodes.values() if node.get("pcb_machine", {}).get("name") == "geometry-filter"]
    geometry, = filters
    filter_owner = geometry["identity"].rsplit("/", 1)[0]
    assert filter_owner in rack_power.plugged(graph)
    assert rack_power.solve_rack_power(graph)["instruments"][filter_owner]["inlet_v"] >= 108.
    nodes["Service cabinet/Safe/acme-safe.button_market"]["control_position"] = 0
    assert fitted_cards(graph) == tuple(name for name in SLOTS if name != "market")
    board, = player_seat_boards(nodes)
    assert board["public"] == board["reserved"] == 4
    assert ["map_player_seat_board", board["board"], "4", "4"] in rows
    assert ["map_player_journeys"] in rows and ["map_retain_player_inventory"] in rows
    assert ["map_chip", "nodus", "pather"] in rows
    place, = (r for r in rows if r[0] == "map_place")
    surface, = (r for r in rows if r[0] == "map_surface")
    assert place[1] == "Plane" and rows.index(surface) == rows.index(place) + 1
    origin, u, v = (list(map(float, surface[i:i+3])) for i in (1, 4, 7))
    opposite = [a + b - c for a, b, c in zip(u, v, origin)]
    axes = list(zip(origin, u, opposite, v))
    assert list(map(float, place[2:])) == [*map(min, axes), *map(max, axes)]
    assert not any(r[0] == "photo_subject" for r in rows)
    assert not any(r[0] in {"map_edge", "map_view_rack", "map_native_head_peer", "map_data_dish"} for r in rows)
    inventory, = (r for r in rows if r[0] == "map_inventory_board")
    assert inventory[3:] == ["8", "10", "32"]
    parts = [r for r in rows if r[0] == "inventory_part"]
    assert len(parts) == int(inventory[3]) == len({r[1] for r in parts})
    assert all(part[1] in nodes for part in parts)
    poses, = (int(r[1]) for r in rows if r[0] == "poses")
    assert {int(part[3]) for part in parts} == set(range(1, poses))
    portable_rows = [r for r in rows if r[0] == "inventory_portable"]
    items = [parts[int(row[1])] for row in portable_rows]
    assert {r[2] for r in items} == {"Room editor", "Placement tool"}
    assert {int(r[1]): r[-1] for r in portable_rows} == {
        i: nodes[item[1]]["interaction_tool"] for i, item in enumerate(items)}
    chassis, = (r for r in rows if r[0] == "inventory_chassis")
    service = [r for r in rows if r[0] == "inventory_service"]
    assert len(service) == 5 and all(r[2] == chassis[1] for r in service)
    cover, = (r for r in service if r[3] == "1")
    screws = {r[1] for r in service if r[3] == "0"}
    assert set(cover[4:]) == screws and len(screws) == 4
    for service_part in service:
        node = nodes[parts[int(service_part[1])][1]]
        assert node["service_remove_words"] and node["service_install_words"]
    assert all(parts[int(i)][12] == "1" for i in screws)  # requires a tool
    from house_edit_tools import SMALL_SPANNER
    kit = load_compound(catalogue, "precision-tool-bag", pins["precision-tool-bag"], {"dev"}).document
    wrench, = (node for node in kit["nodes"] if node.get("fabrication_key") == SMALL_SPANNER.revision)
    use, = (a for a in kit["actions"] if a["operation"] == "inventory_use")
    assert use["destination"] == wrench["identity"] and use["fabrication_key"] == wrench["fabrication_key"]
    fixed, = (r for r in rows if r[0] == "inventory_fixed_service")
    assert fixed[1:] == [cover[1], wrench["fabrication_key"]]
    assert not any(key.endswith(wrench["identity"]) for key in nodes)
    for i in screws:
        part = parts[int(i)]
        bolt = nodes[part[1]]
        assert bolt["tool_drive"] == wrench["tool_drive"]
        assert bolt["across_flats_m"] == wrench["across_flats_m"]
        assert list(map(float, part[8:11])) == pytest.approx(bolt["drum_axis"])
        assert list(map(float, part[5:8])) == pytest.approx([
            x + d * bolt["drum_length_m"] / 2 for x, d in zip(bolt["reference_position"], bolt["drum_axis"])])
    members, = (r for r in rows if r[0] == "inventory_chassis_poses")
    assert members[1] == chassis[1]
    fitted_parts = [parts[int(i)] for i in (chassis[1], *screws, cover[1])]
    assert set(members[2:]) == {part[3] for part in fitted_parts}
    assert not any(r[0].startswith("inventory_output_") for r in rows)
    racks = {r[1] for r in rows if r[0] == "map_player_rack"}
    chassis_roots = {key.rsplit("/", 1)[0] for key, node in nodes.items() if "rack" in node}
    assert racks == chassis_roots | {part[1] for part in fitted_parts}
    assert {"Service cabinet/Player", "Service cabinet/Safe", "Service cabinet/Map server"} <= racks
    assert [r[1:] for r in rows if r[0] == "map_player_permission"] == [
        [r[1], control, "1"] for r in items for control in ("pickup", "hold")]
    assert all(r[1] in nodes for r in items) and len([r for r in rows if r[0] == "inventory_portable"]) == 2
    assert sum(n["safe_valuable"]["value_usd"] for n in nodes.values()
               if n.get("safe_valuable", {}).get("kind") == "currency") == SAFE_CURRENCY_USD
    machine, = (r for r in rows if r[0] == "map_machine")
    assert machine[2] in nodes and all((tmp_path / Path(name)).is_file() for name in machine[4:7])

    # PATHER's cabinet destination is the existing fixed panel. Check the
    # assembled machine against the collision shape supplied to the walker.
    holder = machine[1]
    front, rear = (nodes[f"{holder}/{CABINET_ID}.{side}"] for side in ("front", "rear"))
    assert parts[int(chassis[1])][1] == f"{holder}/{CABINET_ID}.base"
    assert parts[int(cover[1])][1] == front["identity"]
    assert front["placement"] == rear["placement"] == holder
    assert {front["identity"], rear["identity"], holder}.isdisjoint(r[1] for r in items)
    shell, = (r for r in rows if r[:3] == ["box", "0", "0"])
    x, y, z, width, height, depth = map(float, shell[3:9])
    placement, = (r for r in rows if r[0] == "map_placement_bounds")
    assert placement[1] == front["identity"].rpartition(".")[0] == rear["identity"].rpartition(".")[0]
    assert list(map(float, placement[2:])) == [x - width, y - height, z - depth,
                                              x + width, y + height, z + depth]
    assert {r[1] for r in rows if r[0] == "box"} == {"0", *(r[3] for r in items)}
    assert all(list(map(float, r[8:11])) == [0, 0, 0] for r in items)
    assert list(map(float, shell[9:18])) == [1, 0, 0, 0, 1, 0, 0, 0, 1]
    for panel, sign in ((front, 1), (rear, -1)):
        half_x, half_y, half_z = panel["body_half_extent_m"]
        assert 0 < half_x <= width and 0 < half_y <= height and 0 < half_z < depth
        assert panel["reference_position"] == pytest.approx([x, y, z + sign * (depth - half_z)])
    assert front["reference_position"][2] > rear["reference_position"][2]
    for side, sign in (("left", -1), ("right", 1)):
        panel = nodes[f"{placement[1]}.{side}"]
        assert panel["placement"] == holder
        assert panel["reference_position"] == pytest.approx(
            [x + sign * (width - panel["body_half_extent_m"][0]), y, z])
    fitted = [node["rack"] for node in nodes.values() if "rack" in node]
    assert all(part["label"].strip() and part["units"] > 0 for part in fitted)
    assert sum(part["units"] for part in fitted) == RACK_UNITS

    from map_service_cabinet import fitted_object_library
    board, chip, links = fitted_object_library(graph)
    assert [r for r in rows if r[0] == "map_object_store"] == [
        ["map_object_store", board["identity"], chip["source"]]]
    assert board["identity"] in nodes and len(links) == 2
    _check_object_register(tmp_path, rows, graph)

    interface = json.loads((tmp_path / "faceplates.json").read_text(encoding="utf-8"))
    assert interface["schema"] == "machine-sim.faceplate-cache.v1"
    controls = {control["id"]: control for panel in interface["panels"].values() for control in panel}
    actions = {action["source"]: action for action in interface["actions"]}
    assert controls.keys() <= nodes.keys()
    for key, node in nodes.items():
        if node.get("safe_switch"):
            control = controls[key]
            assert control["label"] == node["control_label"] and control["role"] == "control"
            assert control["interaction"]["destination"] == actions[key]["destination"]
            assert actions[key]["owner"] == key.rpartition("/")[0]
            assert control["board_control"] == actions[key]["board_control"]
            assert control["board_control"]["placement"] in nodes
            assert actions[key]["command"] == control["board_control"]["pin"]

    # The native narrator splits its existing field on LF, then TAB.
    raw = (tmp_path / "object_details.tsv").read_bytes()
    assert 0 < len(raw) < 65536 and raw.endswith(b"\n") and b"\r" not in raw
    details = [line.split("\t") for line in raw.decode("utf-8").splitlines()]
    assert all(len(row) == 4 and row[0] == place[1] and all(field and field.isprintable() for field in row)
               for row in details)
    def labels(owner, kind):
        return {label for _, name, role, label in details if (name, role) == (owner, kind)}

    assert labels(holder, "portable tool") == {r[2] for r in items}
    assert {node["control_label"] for node in nodes.values() if node.get("safe_switch")} <= labels("Safe", "front control")
    assert labels("Player", "DIP switch") == {
        node["control_label"] for node in nodes.values() if node.get("control_bits")}
    for rack in fitted:
        assert any(rack["label"] in label for _, _, kind, label in details if kind == "front panel")
    # Unplug one end of the actual lead. Neither panel should still advertise it.
    from map_service_cabinet import cabinet_object_details
    from studio_property import _inventory_parts
    lead, = (key for key, node in nodes.items() if node.get("stack_cable", {}).get("to") == "Safe")
    peer = nodes[lead]["stack_cable"]["from"]
    assert peer in labels("Safe", "stack lead") and "Safe" in labels(peer, "stack lead")
    nodes[lead + ".b"]["stack_plugged"] = False
    tool_placements = {nodes[r[1]]["placement"] for r in items}
    portable = _inventory_parts({key: node for key, node in nodes.items() if node.get("placement") in tool_placements})
    disconnected = cabinet_object_details(graph, holder, place[1], portable)
    assert f"\tSafe\tstack lead\t{peer}\n" not in disconnected
    assert f"\t{peer}\tstack lead\tSafe\n" not in disconnected

    # An edited historic file cannot be served under its previous digest.
    # Leave the verified catalogue intact for replay against the exported map.
    from shutil import copytree
    damaged = copytree(catalogue, tmp_path / "damaged-catalogue")
    definition, = damaged.glob(f"*/room-tool/{pins['room-tool']}.machine.json")
    changed = json.loads(definition.read_text(encoding="utf-8"))
    changed["title"] += " changed"
    definition.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid or changed machine definition"):
        export_text_map(tmp_path / "changed", **{**sources, "object_catalogue": damaged}, revisions=pins)
    assert not (tmp_path / "changed").exists()


def _check_object_register(folder, rows, graph):
    import numpy as np
    from src.compiler.machine_studio_property_target import object_address

    directory = {(int(c), int(column)): path for key, c, column, path in
                 (r for r in rows if r[0] == "map_object")}
    seen = []
    for _, index, maker, count, fields in (r for r in rows if r[0] == "map_object_class"):
        prefix = folder / "objects" / index
        schema = prefix.with_suffix(".class").read_text(encoding="utf-8").splitlines()
        assert shlex.split(schema[1]) == ["class", maker]
        data = np.fromfile(prefix.with_suffix(".i32"), dtype="<i4").reshape(int(fields), int(count))
        for field, column in zip(*np.where(data >= 0)):
            ordinal = int(data[field, column])
            path, kind, part = object_address(graph["nodes"][ordinal]["identity"])
            assert (directory[int(index), int(column)], maker) == (path, kind)
            assert shlex.split(schema[2 + field])[1] == part
            seen.append(ordinal)
    assert sorted(seen) == list(range(len(graph["nodes"])))
