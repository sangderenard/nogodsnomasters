"""Mesh Machine Sim catalogue entries and write their existing placement records."""

import json
from dataclasses import replace

import numpy as np

from drivetrain_graph import engine_mesh_view_graph
from engine_mesh import MATERIALS, build_engine_mesh_instances, classify
from light_table_scene import Placement, compose


MATERIAL_FINISHES = {"steel": "steel-plate", "medium-carbon-steel": "steel-plate",
                     "ductile-iron": "cast-iron", "steel-rubber-pad": "elastomer"}



def mesh_parts(graph):
    source = {f"{kind}_{row['identity'].replace('/', '_').replace('.', '_')}": row
              for kind, rows in (("node", graph["nodes"]), ("edge", graph["edges"])) for row in rows}
    return [(part, source[part.name]) for part in build_engine_mesh_instances(graph)]


def engine_parts(graph, scope, *, bay=None):
    """Keep Engine Sim's generated castings, ports and mechanical parts in its own frame."""
    frame = np.asarray(bay.get("box_axes", np.eye(3))) if bay else np.eye(3)
    offset = np.asarray(bay["reference_position"]) if bay else np.zeros(3)
    source = {f"{kind}_{row['identity'].replace('/', '_').replace('.', '_')}": row
              for kind, rows in (("node", graph["nodes"]), ("edge", graph["edges"])) for row in rows}
    from engine_bay import DRAWN_BY_THE_MACHINE
    from studio_materials import BRIDGE

    for index, part in enumerate(build_engine_mesh_instances(engine_mesh_view_graph(graph))):
        if bay and any(name in part.name for name in DRAWN_BY_THE_MACHINE):
            continue
        declared = source.get(part.name, {}).get("material") or part.declared_material
        physical = MATERIAL_FINISHES.get(declared, declared)
        material = MATERIALS[classify(part.name, declared)]
        yield replace(part, frame=part.frame @ frame, translation=part.translation @ frame + offset), {
            "identity": f"{scope}/{index}.{part.name}",
            "material": physical if physical in BRIDGE else "unresolved-composite",
            "engine_finish": material,
        }


def catalogue_meshes(graph, scope):
    if graph.get("engine_model"):
        return list(engine_parts(graph, scope))
    from drivetrain_graph import build_drivetrain_graph
    from engines import get
    from modular_assembly import AssembledMachine

    placed = compose([Placement(scope, AssembledMachine(scope, scope, "", graph), (0., 0., 0.))])
    parts = mesh_parts(placed)
    for node in placed["nodes"]:
        if bay := node.get("engine_bay"):
            parts.extend(engine_parts(build_drivetrain_graph(get(bay["engine"])), node["identity"], bay=node))
    return parts


def developer_parts(folder, shared, limits, records, report, *, first_pose=1, identity=None):
    from examples.meowdoku.machine_catalogue import Catalogue
    from studio_materials import BRIDGE

    installed = 0
    pose_count = first_pose
    catalogue = Catalogue(folder)
    for definition in catalogue.documents():
        if identity is not None and definition["id"] != identity:
            continue
        listing = {field: definition[field] for field in ("id", "revision", "title")}
        key, revision, label = listing["id"], listing["revision"], listing["title"]
        scope = f"developer_{key}"
        try:
            graph = definition["graph"]
            parts = catalogue_meshes(graph, scope)
            if not parts:
                raise ValueError("The Studio renderer found no visible bodies")
            low, high = np.full(3, np.inf), np.full(3, -np.inf)
            for part, _ in parts:
                points = part.vertices
                low = np.minimum(low, points.min(axis=0))
                high = np.maximum(high, points.max(axis=0))
            center, size = (low + high) / 2, high - low
            if not np.all(np.isfinite(size) & (size >= 0) & (size <= limits)):
                raise ValueError("Placement bounds do not fit the map")
            origin = np.array((-center[0], -low[1], -center[2]))
            parts = [(replace(part, translation=part.translation + origin), body) for part, body in parts]
            pile = graph.get("stock_pile")
            layers = pile["layers"] if pile else 0
            if pile and (type(layers) is not int or not 1 <= layers <= 100 or
                         {body.get("stock_layer") for _, body in parts} != set(range(layers))):
                raise ValueError("Invalid stock pile layers")
            finishes = {**MATERIAL_FINISHES, **definition["finishes"]}
            missing = {finishes.get(body["material"], body["material"]) for _, body in parts} - BRIDGE.keys()
            if missing:
                raise ValueError("Missing Studio material bindings: " + ", ".join(sorted(missing)))
        except (ArithmeticError, AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
            report.append({**listing, "status": "unlaid", "reason": str(error)})
            continue
        pose = pose_count
        pose_count += 1 + layers
        half = np.maximum(size / 2, .0005)
        extent = " ".join(f"{value:.9g}" for value in half)
        records.extend((
            "map_developer_item " + " ".join(json.dumps(value, ensure_ascii=False) for value in (label, key, revision)),
            f'inventory_part {json.dumps(scope)} {json.dumps(label, ensure_ascii=False)} {pose} {int(definition["tool"])} '
            f'0 {half[1]:.9g} 0 0 0 0 {max(np.linalg.norm(half), .09):.9g} 0 0 ""',
            f"map_developer_slot {installed} {installed} {extent}",
            f"map_hidden_pose {pose}",
            f"box {pose} 0 0 {half[1]:.9g} 0 {extent} 1 0 0 0 1 0 0 0 1 1 0",
        ))
        if layers:
            records.append(f"map_stock_pile {installed} {pose+1} {layers}")
            records.extend(f"map_hidden_pose {pose+1+i}" for i in range(layers))
            parts = [(part, {**body, "placement_pose": pose+1+body["stock_layer"]}) for part, body in parts]
        installed += 1
        report.append({**listing, "status": "placeable"})
        yield parts, pose, finishes
    if installed:
        records.append(f"map_developer_catalogue {int(shared)}")
    records.append(f"poses {pose_count}")


