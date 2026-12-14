"""Feed the power-room's placed flexible paths to the shared rod bake."""
from __future__ import annotations

import numpy as np

import cable_bake


def _stock(node):
    if node.get("shape") != "swept-tube":
        return None
    role = node.get("part_role")
    name = node["identity"].rsplit(".",1)[-1]
    if role == "mains-cord" or role == "cable":
        return "mains-3core"
    if role != "connector-wire":
        return None
    if "cable" in node:
        return "mains-3core" if node["sweep_radius_m"] >= .0035 else "zip-16"
    if name.startswith("wire_") and node["material"].startswith("cable-band-"):
        return "zip-16"
    return None


def _obstacle_boxes(graph):
    boxes = []
    for node in graph["nodes"]:
        identity = node["identity"]
        if not identity.startswith(("shell/cutaway-shell.rear_", "shell/cutaway-shell.return_",
                                     "partition/stud-wall.skin_", "lamp_table/lamp-table.leg_")):
            continue
        centre = np.asarray(node["reference_position"])
        half = np.asarray(node["body_half_extent_m"])
        if "box_axes" in node:
            half = half @ np.abs(np.asarray(node["box_axes"]))
        boxes.append((centre-half, centre+half))
    return boxes


def bake(graph, *, rounds=None, max_iter=None):
    """Solve the round flexible cables together and return paths by identity."""
    ids, routes = [], []
    for node in graph["nodes"]:
        stock = _stock(node)
        if stock is None:
            continue
        seed = np.asarray(node["sweep_points_m"])+np.asarray(node["reference_position"])
        ids.append(node["identity"])
        routes.append({"points":seed,"cable":stock,"radius":node["sweep_radius_m"]})
    points, report = cable_bake.relax_together(routes, boxes=_obstacle_boxes(graph),
                                              rounds=rounds, max_iter=max_iter)
    return dict(zip(ids,points)), report


def apply(graph, paths):
    """Write rested paths back to the same parts at the reference mesh quality."""
    nodes = {n["identity"]: n for n in graph["nodes"] if _stock(n) is not None}
    if set(paths) != set(nodes):
        raise ValueError("Cable bake belongs to a different set of placed runs")
    for identity, points in paths.items():
        node = nodes[identity]
        seed = np.asarray(node["sweep_points_m"])+node["reference_position"]
        if not np.allclose(np.asarray(points)[[0,-1]],seed[[0,-1]],rtol=0,atol=1e-7):
            raise ValueError(f"{identity}: cable bake endpoints changed")
        polyline = cable_bake.smooth(np.asarray(points), cable_bake.REFERENCE_RING_M)
        centre = (polyline.min(axis=0)+polyline.max(axis=0))/2
        node.update(reference_position=centre.tolist(),
                    body_half_extent_m=((polyline.max(axis=0)-polyline.min(axis=0))/2+
                                        node["sweep_radius_m"]).tolist(),
                    sweep_points_m=(polyline-centre).tolist(),
                    sweep_sides=cable_bake.REFERENCE_SIDES)
    return graph
