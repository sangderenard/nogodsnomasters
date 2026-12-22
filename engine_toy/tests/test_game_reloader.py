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


def test_avatar_circulation_uses_the_actual_body_local_mesh():
    from src.compiler.machine_studio_property_target import _package_avatar_circulation

    graph=human_form().build_graph()
    parts={node["identity"]:node for node in graph["nodes"]}
    lines=[line for node in parts.values() for line in node["game_circulation_lines"]]
    junctions={}
    forward,reverse={},{}

    def contains(node,point,radius):
        centre=np.asarray(node["reference_position"])
        if node["shape"]=="lathe":
            relative=point-centre
            profile=node["lathe_profile_m"]
            sizes=[r0+(r1-r0)*(relative[1]-h0)/(h1-h0)
                   for (h0,r0),(h1,r1) in zip(profile,profile[1:])
                   if h0<=relative[1]<=h1 and h1>h0]
            return bool(sizes) and np.hypot(relative[0],relative[2])+radius<=max(sizes)+1e-8
        points=np.asarray(node["sweep_points_m"])+centre
        distances=[]
        for a,b in zip(points,points[1:]):
            axis=b-a
            t=np.clip(np.dot(point-a,axis)/np.dot(axis,axis),0.,1.)
            distances.append(np.linalg.norm(point-a-t*axis))
        return min(distances)+radius<=node["sweep_radius_m"]+1e-8

    assert {line["class"] for line in lines}=={"arterial","venous","exchange","pump"}
    assert sum(line["class"]=="pump" for line in lines)==1
    for node in parts.values():
        assert node["physical_material"]=="avatar-sim-tissue"
        assert node["material"]=="clear-glass"
    for line in lines:
        part=parts[line["region"]]
        a,b=np.asarray(line["start_m"]),np.asarray(line["end_m"])
        assert np.isclose(np.linalg.norm(a-b),line["length_m"]) and line["diameter_m"]>0.
        for t in np.linspace(0.,1.,9):
            assert contains(part,a+t*(b-a),line["diameter_m"]*.5),line["identity"]
        assert junctions.setdefault(line["from"],tuple(a))==tuple(a)
        assert junctions.setdefault(line["to"],tuple(b))==tuple(b)
        forward.setdefault(line["from"],set()).add(line["to"])
        reverse.setdefault(line["to"],set()).add(line["from"])

    def reached(edges,root):
        seen={root}
        pending=[root]
        while pending:
            for item in edges.get(pending.pop(),()):
                if item not in seen:
                    seen.add(item)
                    pending.append(item)
        return seen

    assert reached(forward,"core.arterial")==set(junctions)
    assert reached(reverse,"core.venous")==set(junctions)
    groups={node["identity"].rsplit("/",1)[-1]:
            {"zone":node["game_hit_zone"],"weight":node["game_damage_weight"]} for node in parts.values()}
    declarations=[]
    regions=_package_avatar_circulation({"avatar_hit_groups":groups,"avatar_circulation_lines":lines},
                                        lambda *row:declarations.append(row),str)
    assert regions==set(groups)
    assert len(declarations)==len(lines)
    assert all(row[0]=="map_avatar_vessel" and len(row)==13 for row in declarations)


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
