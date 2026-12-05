"""The light-table parts as Studio objects: one definition, two consumers.

`light_table_parts.LIGHT_TABLE_PARTS` defines each part once, as a machine.
The Studio's optics station (turing/examples/meowdoku/web/
marble_optics_station.js) places the parts `studio_part_catalog` lists and
holds no dimension, material or declaration of its own. A catalogue entry
is exactly the machine's graph, read by the systems that already read it:

  triangles  engine_mesh's own mesh of the graph, metres, in the part frame
             (Y up, origin at the centre of the face the part stands on),
             with the body each triangle belongs to
  bodies     every graph node and every member edge engine_mesh draws:
             identity, role, the machine material, the Studio catalogue
             material the bridge declares for it (studio_materials.BRIDGE),
             and a node's declarations: emitter, optic, apertures,
             context_spheres, screen, sensor
  ports      every declared port (ground anchor, seats, apertures, contacts)

An optic node (`drawn_by: studio-optic`) has no triangles; its declared
prescription is the Studio object. A node with triangles whose material has
no Studio record is refused: the bridge must declare it first.

A part with a parameter the Studio chooses is listed once per value
(`VARIANTS`): the machine built with that value, nothing else changed.
"""
from __future__ import annotations

import numpy as np

import engine_mesh
import light_table_parts as ltp
import studio_materials

SCHEMA = "engine_toy.light-table-studio-parts.v1"

#: node keys copied to the Studio as declarations, unchanged
DECLARATIONS = ("emitter", "optic", "apertures", "context_spheres", "screen", "sensor",
                "optical_axis", "drawn_by")

#: the parameter values the Studio chooses from: catalogue key -> builder
VARIANTS = {
    **{f"laser-module/{profile}": (lambda p=profile: ltp.laser_module(profile=p))
       for profile in ("laser_633nm_HeNe", "laser_532nm_green", "laser_405nm_violet")},
    "optical-housing/plano-convex-f100": lambda: ltp.optical_housing(
        lens=ltp.plano_convex(0.100)),
}


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    return value


def studio_part(key: str, machine) -> dict:
    """One catalogue entry: the machine's graph as the Studio places it."""
    graph = machine.build_graph()
    static, moving = engine_mesh.build_engine_mesh(graph)
    mesh = engine_mesh.merge_engine_meshes([static, moving])
    # engine_mesh names a node's mesh node_<identity> and a member's edge_<identity>
    owners = [("node", n) for n in graph["nodes"]] + [("member", e) for e in graph["edges"]]
    index = {f"{kind}_" + o["identity"].replace(".", "_") if kind == "node" else
             "edge_" + o["identity"].replace(".", "_"): i for i, (kind, o) in enumerate(owners)}
    body_of = np.full(mesh.n_triangles, -1, np.int32)
    for name, (a, b) in zip(mesh.part_names, mesh.part_ranges):
        if name not in index:
            raise ValueError(f"{key}: mesh part {name!r} is neither a graph node nor a member")
        body_of[a:b] = index[name]
    if (body_of < 0).any():
        raise ValueError(f"{key}: triangles outside every graph body")
    bodies = []
    for i, (kind, o) in enumerate(owners):
        meshed = bool((body_of == i).any())
        if kind == "member" and not meshed:
            continue
        bridged = studio_materials.entry(o["material"])["studio"]
        if bridged is None and meshed:
            raise KeyError(f"{key}: {o['identity']} is meshed in {o['material']!r}, "
                           "which has no Studio catalogue record in the bridge")
        bodies.append({"identity": o["identity"], "kind": kind, "role": o.get("part_role", ""),
                       "material": o["material"], "studio_material": bridged, "_owner": i,
                       **{k: _jsonable(o[k]) for k in DECLARATIONS if o.get(k) is not None}})
    position = {b.pop("_owner"): j for j, b in enumerate(bodies)}
    body_of = np.array([position[int(i)] for i in body_of], np.int32)
    ports = [_jsonable({k: p[k] for k in ("identity", "part", "kind", "port_role", "position",
                                          "direction", "radius_m", "mating")})
             for n in graph["nodes"] for p in n.get("ports", ())]
    tri = mesh.tri_vertices().reshape(-1)
    nrm = mesh.tri_normals().reshape(-1)
    return {"key": key, "identity": machine.identity, "label": machine.label, "note": machine.note,
            # nanometre vertices keep the thinnest declared body (a 12.7 um foil) exact
            "triangles": {"vertices_m": np.round(tri, 9).astype(float).tolist(),
                          "normals": np.round(nrm, 5).astype(float).tolist(),
                          "body": body_of.tolist()},
            "bodies": bodies, "ports": ports}


def studio_part_catalog() -> dict:
    """Every light-table part, and every Studio-chosen variant, as Studio objects."""
    builders = {**{key: build for key, build in ltp.LIGHT_TABLE_PARTS.items()}, **VARIANTS}
    return {"schema": SCHEMA, "unit": "m", "frame": "Y up, optical axis +Z, origin on the contact face",
            "parts": [studio_part(key, build()) for key, build in builders.items()]}
