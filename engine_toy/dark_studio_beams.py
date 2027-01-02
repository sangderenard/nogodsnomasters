"""The Dark Studio bench's light, through the native beam route.

Nothing here draws a beam. The composed bench (``dark_studio_bench``) is meshed
by ``engine_mesh``; its lasers shine at the gains the programmer circuit
solves; its placed optics hand their own catalogue declarations to
``camera_designer.studio_beam_preview_worker``, where T2 refracts through the
lenses and prism and T4 paints the apertures' edges. Transport lanes follow
the sources in use (``studio_named_emitters.source_band_plan``).
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("CABLE_DRAPE_TARGET", "python")

import numpy as np

_ENGINE_TOY = Path(__file__).resolve().parent
_SPECTRAL = _ENGINE_TOY.parent / "spectral-analyzer"
for _path in (_ENGINE_TOY, _SPECTRAL):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import dark_studio_bench as dsb  # noqa: E402
import engine_mesh  # noqa: E402
from studio_materials import transport_row  # noqa: E402

_DECLARED = ("optic", "apertures", "context_spheres")


def _part_id(name: str) -> str:
    identity = name.replace("_", "-")
    if not re.fullmatch(r"[a-z0-9-]{1,40}", identity):
        raise ValueError(f"placement {name!r} has no Studio part identity")
    return identity


def _studio_emission_row(chromaticity, strength):
    """Studio's fixture emitter row (marble_studio_scene.writeStudioFixtureRows)."""
    row = np.zeros(16, np.float32)
    c = np.asarray(chromaticity, np.float32)
    row[0:3] = c
    row[3] = 1.0
    row[7] = 1.0
    row[8:11] = c * np.float32(strength)
    return row


def _studio_surface_row(material):
    """A machine material's surface from its catalogue record (``studio_materials.transport_row``)."""
    surface = transport_row(material)
    if surface["glass"] is not None:
        raise ValueError(f"{material!r} is a refracting glass: its placed optic carries it, not a meshed surface")
    row = np.zeros(16, np.float32)
    row[0:3] = surface["albedo"]
    row[3:8] = surface["rough"], surface["metal"], surface["trans"], surface["ior"], surface["opacity"]
    return row


def bench_beam_job(*, broadband_lanes: int, ray_budget: int = 4096, seed: int = 42,
                   max_bounces: int = 8, omit: tuple[str, ...] = ()):
    """(arrays, config) for ``studio_beam_preview_worker.render``.

    ``omit`` names placements left out of the job entirely (mesh and
    declarations); the result says which, so a partial trace is never
    mistaken for the bench.
    """
    placements, _stage_top, _deck_y, _beam_y = dsb.dark_studio_bench_placements()
    return table_beam_job(placements, dsb.dark_studio_optics_bench().document, dsb.BENCH_CATALOGUE_KEYS,
                          broadband_lanes=broadband_lanes, ray_budget=ray_budget, seed=seed, max_bounces=max_bounces,
                          omit=omit)


def table_beam_job(placements, doc, catalogue_keys, *, broadband_lanes: int, ray_budget: int = 4096, seed: int = 42,
                   max_bounces: int = 8, omit: tuple[str, ...] = (), camera: dict | None = None,
                   bank_settings: dict | None = None):
    """``bench_beam_job`` of any light table: its placements, its composed document with the programmed lasers' wiring,
    and the inventory key of each placement that declares optics. ``camera`` ({"eye_m", "target_m"}) is where the
    Studio's camera stands: its housing is solid, and without one it stands at the origin."""
    from camera_designer.studio_named_emitters import named_emitter
    from light_table_scene import programmed_steady_gains, sync_programmed_emitters
    from studio_parts import studio_part

    by_name = {placement.name: placement for placement in placements}
    unknown = set(omit) - set(by_name)
    if unknown:
        raise ValueError(f"cannot omit unplaced parts: {sorted(unknown)}")
    if bank_settings is None and "delivery" in doc:
        raise ValueError("A remote bank needs all five programmed settings")
    if bank_settings is None:
        pots = {node["placement"]: node["pot_fraction"] for node in doc["nodes"] if "pot_fraction" in node}
        fractions = {channel: pots[name] for channel, name in doc["programmed_pots"].items()}
        _currents, gains = programmed_steady_gains(doc, fractions)
        sync_programmed_emitters(doc, gains)
    else:
        from scatter_spectrum import solve_banks
        drive = solve_banks(doc, bank_settings)
        gains = drive["gains"]

    static_mesh, moving_mesh = engine_mesh.build_engine_mesh(doc)
    merged = engine_mesh.merge_engine_meshes([static_mesh, moving_mesh])
    triangles = merged.tri_vertices().astype(np.float32)
    material_ids = merged.material_ids.astype(np.int32).copy()
    pbr = [row for row in engine_mesh.material_table()["pbr"].astype(np.float32)]
    keep = np.ones(len(triangles), bool)
    safe = lambda identity: "node_" + "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in identity)
    nodes = {safe(node["identity"]): node for node in doc["nodes"]}

    surface_ids = {}
    records, receivers, untraced = [], [], []
    volumes = []
    for part_name, (start, end) in zip(merged.part_names, merged.part_ranges):
        node = nodes.get(part_name)
        if node is None or start >= end:
            continue
        if node.get("placement") in omit or node.get("enclosed_delivery_optic"):
            keep[start:end] = False
            continue
        if node.get("optic", {}).get("form") == "plate-beamsplitter":
            # Both faces of the same closed, bare substrate. The volume
            # marcher owns Fresnel choices, including the displaced return.
            volumes.append(dict(part=node["identity"], start=int(keep[:start].sum()),
                                count=int(end-start), medium={"glass": node["optic"]["glass"]}))
            continue
        if node.get("part_role") == "lamp-envelope":
            # A bulb's thin glass, all but square to the light leaving its coil: named below, not traced.
            keep[start:end] = False
            untraced.append(node["identity"])
            continue
        # A cable is an edge and keeps the mesh's own look: its recorded material is the core, not the jacket.
        if node["material"] not in surface_ids:
            surface_ids[node["material"]] = len(pbr)
            pbr.append(_studio_surface_row(node["material"]))
        material_ids[start:end] = surface_ids[node["material"]]
        emitter = node.get("emitter")
        if not emitter or float(emitter.get("gain", 0.0)) <= 0.0:
            continue
        placement = node["placement"]
        if bank_settings is not None and placement == "aux":
            placement = node["identity"].split("/")[1]
        placement = emitter.get("source_placement",placement)
        definition, _ = named_emitter(emitter["profile"])
        if "inline_profile" in emitter and definition["definition"] != emitter["inline_profile"]:
            raise ValueError(f"{placement}: stored and named laser profiles differ")
        gain = float(emitter["gain"])
        # Studio's rule (marble_optics_station.js): only the emitter body's
        # front faces, whose normals lie along the declared direction, shine.
        faces = triangles[start:end].astype(np.float64)
        normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        direction = np.asarray(emitter["direction"], np.float64)
        # A body that glows all over (a coil) says so.
        front = (np.ones(len(normals), bool) if emitter.get("faces") == "all"
                 else normals @ (direction / np.linalg.norm(direction)) > .999)
        if not front.any():
            raise ValueError(f"{node['identity']}: no emitter face looks along its declared direction")
        material = len(pbr)
        pbr.append(_studio_emission_row(definition["preview_chromaticity"], gain))
        material_ids[start:end][front] = material
        records.append(dict(material=material, profile=emitter["profile"],
                            revision=definition["revision"], gain=gain, filter=None))
        kind = "laser" if emitter.get("coherent") else "lamp"
        receivers.append(dict(material=material, receiver=f"{kind}:{_part_id(placement)}",
                              frame_gain=True))

    elements = []
    for name, key in catalogue_keys.items():
        if name in omit:
            continue
        placement = by_name[name]
        entry = studio_part(key, placement.machine)
        frame = {"origin_m": [float(v) for v in placement.at_m],
                 "rotation": placement.matrix().tolist()}
        for body in entry["bodies"]:
            if body.get("optic", {}).get("form") == "plate-beamsplitter":
                if not any(v["part"] == f"{name}/{body['identity']}" for v in volumes):
                    raise ValueError(f"{name} has no closed splitter body")
                continue
            for kind in _DECLARED:
                if kind in body:
                    elements.append(dict(part=_part_id(name), catalogue=key, body=body["identity"],
                                         kind=kind, frame=frame, declaration=body[kind]))

    triangles, material_ids = triangles[keep], material_ids[keep]
    arrays = dict(vertices=np.zeros((0, 3, 3), np.float32), material_ids=np.zeros(0, np.int32),
                  pbr=np.zeros((0, 16), np.float32))
    config = {
        "transport": "fixed:3",
        "max_bounces": int(max_bounces),
        "beam_bands": {"broadband_lanes": int(broadband_lanes)},
        "emitter_sampling": {"version": 1, "seed": int(seed), "ray_budget": int(ray_budget),
                             "refresh_each_sweep": False},
        "fixtures": {
            "vertices": triangles.reshape(-1).tolist(),
            "material_ids": material_ids.tolist(),
            "pbr": np.asarray(pbr, np.float32).reshape(-1).tolist(),
            "emitter_profiles": {"version": 1, "records": records},
            "optics_receiver_candidates": receivers,
            "optical_elements": elements,
        },
    }
    if volumes:
        config["fixtures"]["volume_bodies"] = volumes
    if camera is not None:
        config["camera"] = camera
    return arrays, config, dict(**({"drive": drive} if bank_settings is not None else {}),
                                omitted=sorted(omit), laser_gains={str(k): float(v) for k, v in gains.items()},
                                sources=[r["receiver"] for r in receivers], elements=len(elements),
                                untraced=untraced)


def trace_bench_beams(out_dir: Path, **job) -> dict:
    """Run the native beam worker on the bench job; write its result beside the job."""
    from camera_designer.studio_beam_preview_worker import render

    arrays, config, summary = bench_beam_job(**job)
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dark-bench-beams-", dir=str(out_dir)) as tmp:
        payload, config_path = Path(tmp) / "subject.npz", Path(tmp) / "config.json"
        np.savez(payload, **arrays)
        config_path.write_text(json.dumps(config), encoding="utf-8")
        result = render(payload, config_path)
    result["job"] = summary
    (out_dir / "bench_beams.json").write_text(json.dumps(result), encoding="utf-8")
    return result
