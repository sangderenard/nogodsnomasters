"""The garage's fictional pickup stock and reload control use the house exports."""

import numpy as np

from engine_mesh import build_engine_mesh_instances
from game_reloader import MODES, reloader_station
from house_resident import human_form
from studio_property import _face_controls, _inventory_parts, _panel_role


def test_avatar_hit_groups_are_actual_mesh_parts():
    graph=human_form().build_graph()
    zones={node["identity"].rsplit("/",1)[-1]: (node["game_hit_zone"],node["game_damage_weight"])
           for node in graph["nodes"] if node.get("game_hit_zone")}
    meshes=build_engine_mesh_instances(graph)
    mesh_names={part.name for part in meshes}
    assert len(zones)==12
    assert sum(zone==("core",1.) for zone in zones.values())==4
    assert sum(zone==("limb",.5) for zone in zones.values())==8
    for node in graph["nodes"]:
        if node.get("game_hit_zone"):
            assert "node_"+node["identity"].replace("/","_").replace(".","_") in mesh_names


def test_reloader_exports_physical_inventory_and_ordinary_control_face():
    graph = reloader_station().build_graph()
    nodes = {node["identity"]: node for node in graph["nodes"]}
    controllers=[node for node in nodes.values() if node.get("projectile_board")]
    assert {node["projectile_board"]["kind"] for node in controllers} == {"trigger","trajectory","impact","tumble","area"}
    assert all(len(node["pcb_machine"]["boards"])==1 and node["projectile_board"]["batch"]==4
               for node in controllers)
    pickups = [item for item in _inventory_parts(nodes) if item.get("game_item")]
    for kind in ("pistol", "case", "slug"):
        entries = [item for item in pickups if item["game_item"]["kind"] == kind]
        assert {item["game_item"]["mode"] for item in entries} == {mode for mode, _ in MODES}
        assert all(item["game_item"]["loaded"] == (kind == "pistol") for item in entries)
    assert sorted(item["game_item"]["kind"] for item in pickups if not item["game_item"]["mode"]) == ["filler", "primer"]
    assert all(item["portable_bounds"] and item["members"] for item in pickups)

    # Use the exact scene-mesh transform read by the canonical property export.
    sources = {f"{prefix}_{row['identity'].replace('/', '_').replace('.', '_')}": row
               for prefix, rows in (("node", graph["nodes"]), ("edge", graph["edges"])) for row in rows}
    meshes = {}
    for part in build_engine_mesh_instances(graph):
        authored = sources[part.name]
        if _panel_role(authored):
            meshes[authored["identity"]] = np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation
    faceplates = _face_controls(graph["nodes"], meshes, board_controls={})
    control, = [control for controls in faceplates.values() for control in controls
                if control.get("machine") == "game" and control.get("action") == "reload"]
    assert control["role"] == "control" and not control["drag"]
    assert all(value > 0 for value in control["half"])
