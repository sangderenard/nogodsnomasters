"""Relax installed cable jackets on a rendering copy of a placed graph."""

from collections import defaultdict
import math

import numpy as np

import cable_bake


def _stock(record, radius):
    name = record.get("cable")
    if isinstance(name, str):
        name = name.upper()
        for coax in ("RG-58", "RG-174"):
            if name.startswith(coax):
                return cable_bake.CABLES[coax]
        if name.startswith("SJT"):
            return cable_bake.CABLES["mains-3core"]
    cores = record.get("conductor_roles", ())
    if len(cores) == 3 or record.get("service_connector") == "power":
        return cable_bake.CABLES["mains-3core"]
    if len(cores) == 2 and record.get("transport_domain") == "electrical":
        return cable_bake.CABLES["zip-16"]
    # A factory jacket without a named cable stock uses its existing material
    # and section. Neither its net nor its authored copper length is changed.
    from material_physics import profile, substance

    material = substance(profile(record.get("material", "pvc-insulation"))["substance"])
    return {
        "radius": radius,
        "kg_per_m": material.density_kg_m3 * math.pi * radius**2,
        "ei": material.youngs_pa * math.pi * radius**4 / 4,
    }


def _points(values):
    p = np.asarray(values, dtype=float).reshape(-1, 3)
    if len(p) < 2 or not np.isfinite(p).all():
        return None
    p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-8]]
    return p if len(p) >= 2 else None


def _scope(record):
    return record["identity"].rpartition("/")[0]


def settle(graph, *, floor_y=None, boxes=()):
    """Return a rendering graph and batch report for physically fitted leads.

    The placed port records are the mates, irrespective of panel direction.
    Existing plug tails and inline hardware supply the fixed ends of each
    flexible span. Electrical edges, connector identities and lengths stay
    in the original graph.
    """
    nodes = {node["identity"]: node for node in graph["nodes"]}
    ports = {port["identity"] for node in nodes.values() for port in node.get("ports", ())}
    ports.update(nodes)

    def mate(name, owner):
        scope = _scope(owner)
        while scope:
            if f"{scope}/{name}" in ports:
                return True
            scope = scope.rpartition("/")[0]
        return name in ports

    attached = defaultdict(set)
    for node in nodes.values():
        destinations = [node.get("connected_to"), *(p.get("connected_to") for p in node.get("ports", ()))]
        if node.get("service_cable") and any(name and mate(name, node) for name in destinations):
            attached[_scope(node), node["service_cable"]].update(name for name in destinations if name)

    routes, skins, jacket_ids = [], [], set()
    omitted = []

    def add(kind, record, points, radius, length=None, stock_from=None):
        line = _points(points)
        if line is None or not math.isfinite(radius) or radius <= 0:
            omitted.append(record["identity"])
            return
        route = {"points": line, "radius": radius, "stock": _stock(stock_from or record, radius)}
        if length is not None:
            length = float(length)
            if not math.isfinite(length) or length < np.linalg.norm(line[-1] - line[0]):
                omitted.append(record["identity"])
                return
            route["length"] = length
        routes.append(route)
        skins.append((kind, record))

    for edge in graph["edges"]:
        if edge.get("in_view") is False or not edge.get("cable_length_m") or not edge.get("waypoints"):
            continue
        ends = [nodes.get(edge[end]) for end in ("a", "b")]
        connections = list(edge.get("connects", ()))
        for end in ends:
            if end is not None:
                connections.extend([end.get("connected_to"), *(p.get("connected_to") for p in end.get("ports", ()))])
        if not any(name and mate(name, edge) for name in connections):
            continue
        radius = float(edge["radius"])
        drawn_by = edge.get("drawn_by") or edge.get("jacket")
        jacket = nodes.get(drawn_by) or nodes.get(f"{_scope(edge)}/{drawn_by}")
        if jacket is not None and jacket.get("sweep_points_m"):
            jacket_ids.add(jacket["identity"])
            add("node", jacket, np.asarray(jacket["sweep_points_m"]) + jacket["reference_position"],
                float(jacket["sweep_radius_m"]), edge["cable_length_m"], edge)
        elif all(end is not None for end in ends):
            path = np.asarray(edge["waypoints"], dtype=float)
            length = float(edge["cable_length_m"])
            # Some makers store the complete tail-to-tail route in waypoints.
            if not math.isclose(np.linalg.norm(np.diff(path, axis=0), axis=1).sum(), length, abs_tol=1e-5):
                path = [ends[0]["reference_position"], *path, ends[1]["reference_position"]]
            add("edge", edge, path, radius, length)

    for node in nodes.values():
        if (node["identity"] in jacket_ids or node.get("in_view") is False or
                not node.get("sweep_points_m")):
            continue
        factory_jacket = (node.get("part_role") in ("cable-jacket", "compute-optical-fiber")
                          and attached.get((_scope(node), node.get("service_cable"))))
        seated_cord = node.get("fed_from") and mate(node["fed_from"], node)
        if not (factory_jacket or seated_cord):
            continue
        add("node", node, np.asarray(node["sweep_points_m"]) + node["reference_position"],
            float(node["sweep_radius_m"]))

    paths, report = cable_bake.baked_together(routes, floor_y=floor_y, boxes=boxes)
    updated = {"node": {}, "edge": {}}
    for (kind, source), path in zip(skins, paths, strict=True):
        if kind == "node":
            if "sweep_radii_m" in source:
                path = cable_bake._resample(path, len(source["sweep_radii_m"]))
            update = {"sweep_points_m": (path - source["reference_position"]).tolist()}
        else:
            update = {"cable_skin_m": path.tolist()}
        updated[kind][source["identity"]] = {**source, **update}
    return {**graph, **{f"{kind}s": [changes.get(row["identity"], row) for row in graph[f"{kind}s"]]
                        for kind, changes in updated.items()}}, {
                            **report, "rested": [record["identity"] for _, record in skins], "omitted": omitted}
