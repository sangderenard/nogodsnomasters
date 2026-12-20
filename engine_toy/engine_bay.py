"""An engine from the engine catalogue, seated in a machine.

A machine that carries an engine (a generator, a pump, a compressor) holds a bay node for it, as the station's
powerplant bays do (`station_reference`): the node is where the engine sits and which catalogue engine it is, and
nothing is drawn for the node itself. The engine is the engine sim's own: its drivetrain graph
(`drivetrain_graph.build_drivetrain_graph`), its mesh (`engine_mesh.build_engine_mesh`), its running state
(`engine_cycle_sim.EngineCycleSim`). The machine loads its crank through the sim's `external_crank_torque_nm`.

  bay_part(identity, engine, at)     the bay node: `at` is where the engine's own origin (its crank's centre)
                                     lands in the machine; the engine's crank runs along the machine's x
  bay_mesh(part)                     the engine's mesh at the bay, (vertices, normals, triangles, material names)
  bay_obj(parts, first_vertex)       every bay among `parts` as OBJ text and its MTL, for a preview photograph
  shaft_load_nm(power_w, rpm, eff)   the crank torque an alternator of efficiency `eff` draws to deliver power_w
"""
from __future__ import annotations

import functools
import math

import numpy as np

from machines import MachinePart

#: engine-graph parts a bay leaves out of its picture because the machine draws its own (the starting battery
#: sits in the machine's frame, not where a car's engine bay would put it)
DRAWN_BY_THE_MACHINE = ("battery",)


def bay_part(identity, engine, at, *, half=(0.25, 0.25, 0.25)):
    return MachinePart(identity, "structural-member", tuple(float(v) for v in at), tuple(half), mass_kg=0.0,
                       material="aluminium", part_role="engine-bay",
                       attributes={"in_view": False, "engine_bay": {"engine": engine, "at": [float(v) for v in at]}})


@functools.lru_cache(maxsize=8)
def _engine_mesh(engine):
    import engine_mesh
    import engines
    from drivetrain_graph import build_drivetrain_graph, engine_mesh_view_graph
    graph = engine_mesh_view_graph(build_drivetrain_graph(engines.get(engine)))
    static, moving = engine_mesh.build_engine_mesh(graph, crank_angle_deg=0.0)
    out = []
    for mesh in (static, moving):
        for name, (a, b) in zip(mesh.part_names, mesh.part_ranges):
            if any(k in name for k in DRAWN_BY_THE_MACHINE):
                continue
            tri = mesh.triangles[a:b]
            out.append((name, mesh.vertices[tri.reshape(-1)], mesh.normals[tri.reshape(-1)],
                        engine_mesh.MATERIALS[int(mesh.material_ids[a])]))
    return out


def bay_mesh(part):
    """[(name, vertices (3n x 3), normals, engine_mesh Material)] of the engine at the bay."""
    attrs = part.attributes if hasattr(part, "attributes") else part
    bay = attrs["engine_bay"]
    # where the bay is now: a part's own position, or its node's in an assembly that has moved it
    at = attrs.get("reference_position") or (part.position if hasattr(part, "position") else bay["at"])
    at = np.asarray(at, float)
    axes = attrs.get("box_axes")
    meshes = _engine_mesh(bay["engine"])
    if bay.get("planned"):
        # a planned engine (planned_machine.plan): its mesh, drawn clear blue
        from engine_mesh import Material
        from planned_machine import PLANNED_COLOUR, PLANNED_OPACITY

        blue = Material("planned_blue", "Planned", PLANNED_COLOUR, opacity=PLANNED_OPACITY, roughness=.1)
        meshes = [(name, v, n, blue) for name, v, n, _ in meshes]
    if axes is None:
        return [(name, v + at, n, m) for name, v, n, m in meshes]
    frame = np.asarray(axes, float)
    return [(name, v @ frame + at, n @ frame, m) for name, v, n, m in meshes]


def bay_obj(parts, first_vertex=1):
    """Every bay among `parts` -> (OBJ text, MTL text): one object per engine part, materials prefixed engine_."""
    obj, mats, k = [], {}, first_vertex
    for part in parts:
        attrs = part.attributes if hasattr(part, "attributes") else part
        if not attrs.get("engine_bay"):
            continue
        for name, v, n, m in bay_mesh(part):
            mats[m.name] = m
            obj.append(f"o engine_{name}\nusemtl engine_{m.name}")
            obj += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in v]
            obj += [f"vn {x:.4f} {y:.4f} {z:.4f}" for x, y, z in n]
            obj += [f"f {i}//{i} {i + 1}//{i + 1} {i + 2}//{i + 2}" for i in range(k, k + len(v), 3)]
            k += len(v)
    mtl = [f"newmtl engine_{m.name}\nKd {m.albedo[0]:.4f} {m.albedo[1]:.4f} {m.albedo[2]:.4f}\nKs 0.3 0.3 0.3\n"
           f"Ns {m.shininess:.1f}\nd {m.opacity:.2f}\n" for m in mats.values()]
    return "\n".join(obj) + ("\n" if obj else ""), "\n".join(mtl)


def shaft_load_nm(power_w, rpm, efficiency=0.88):
    """The torque the alternator puts on the crank: its output over its efficiency, at the crank's speed."""
    return power_w / (efficiency * max(rpm * 2.0 * math.pi / 60.0, 1.0))
