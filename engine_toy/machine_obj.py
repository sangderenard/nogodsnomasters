"""A Studio part as an OBJ scene archive for Marble Studio's scene import.

The geometry is the Studio part entry `studio_parts.studio_part_catalog()`
already exports (its triangles, the body each triangle belongs to, and each
body's Studio material): one OBJ group per body, `usemtl` its Studio material.
The MTL carries that material's `material_catalog` record in the terms the
Spectral OBJ loader (camera_designer/obj_loader.py) reads:

    Kd  albedo            Ke  emission         Ni  ior
    Ns  1000 (1 - roughness^2), the exact inverse of the loader's
        roughness = sqrt((1000 - Ns) / 1000)
    d   opacity           illum 7 where the record transmits

The loader has no metallic term, so a metal arrives as a dielectric of the same
albedo and roughness, and a transmitting record arrives with the loader's
illum-7 transmission (0.9), not the record's own. Those are the loader's
limits, named here rather than worked around.

Marble Studio opens the zip with "Scene ZIP" and places it on the product
table (placement "place"). `yaw_deg` turns the machine about the vertical (+Y)
axis before export: engine_toy machines face +Z, and the Studio camera looks
along +Z, so 180 shows a machine's front.
"""
from __future__ import annotations

import io
import math
import zipfile


def _catalog():
    from material_catalog import MATERIAL_CATALOG
    return MATERIAL_CATALOG


def _mtl_block(name: str, record: dict) -> str:
    albedo, emission = record["albedo"], record["emission"]
    shininess = 1000.0 * (1.0 - float(record["roughness"]) ** 2)
    lines = [f"newmtl {name}",
             "Kd {:.6f} {:.6f} {:.6f}".format(*albedo),
             "Ke {:.6f} {:.6f} {:.6f}".format(*emission),
             f"Ns {shininess:.6f}",
             f"Ni {float(record['ior']):.6f}",
             f"d {float(record['opacity']):.6f}"]
    if float(record["transmission"]) > 0.0:
        lines.append("illum 7")
    return "\n".join(lines) + "\n"


def _yaw(yaw_deg: float):
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    # rotation about +Y: x' = c x + s z, z' = -s x + c z
    return lambda x, y, z: (c * x + s * z, y, -s * x + c * z)


def part_obj(entry: dict, yaw_deg: float = 0.0) -> tuple[str, str]:
    """(obj text, mtl text) for one Studio part catalogue entry."""
    turn = _yaw(yaw_deg)
    catalog = _catalog()
    key = entry["key"]
    triangles, bodies = entry["triangles"], entry["bodies"]
    vertices, normals, owner = triangles["vertices_m"], triangles["normals"], triangles["body"]
    if len(vertices) != 9 * len(owner) or len(normals) != len(vertices):
        raise ValueError(f"{key}: triangle arrays do not agree")
    used = []
    for body in bodies:
        name = body.get("studio_material")
        if name not in catalog:
            raise ValueError(f"{key}: {body['identity']} has no Studio catalogue material ({name!r})")
        if name not in used:
            used.append(name)
    mtl = "".join(_mtl_block(name, catalog[name]) for name in used)
    out = [f"mtllib {key}.mtl\n"]
    counter = 1
    for index, body in enumerate(bodies):
        rows = [t for t in range(len(owner)) if owner[t] == index]
        if not rows:
            continue
        out.append(f"o {body['identity']}\nusemtl {body['studio_material']}\n")
        for t in rows:
            for corner in range(3):
                i = 9 * t + 3 * corner
                out.append("v {:.7f} {:.7f} {:.7f}\n".format(*turn(*vertices[i:i + 3])))
            for corner in range(3):
                i = 9 * t + 3 * corner
                out.append("vn {:.7f} {:.7f} {:.7f}\n".format(*turn(*normals[i:i + 3])))
            out.append(f"f {counter}//{counter} {counter + 1}//{counter + 1} {counter + 2}//{counter + 2}\n")
            counter += 3
    return "".join(out), mtl


def part_scene_archive(entry: dict, yaw_deg: float = 0.0) -> bytes:
    """The zip Studio's scene import reads: `<key>/<key>.obj` and its MTL."""
    obj, mtl = part_obj(entry, yaw_deg)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(f"{entry['key']}/{entry['key']}.obj", obj)
        archive.writestr(f"{entry['key']}/{entry['key']}.mtl", mtl)
    return buffer.getvalue()


if __name__ == "__main__":
    import sys
    from pathlib import Path
    from studio_parts import studio_part_catalog
    key, target = sys.argv[1], Path(sys.argv[2])
    yaw = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    catalog = studio_part_catalog()
    entries = {e["key"]: e for e in catalog["parts"] + catalog["instruments"]}
    target.write_bytes(part_scene_archive(entries[key], yaw))
    print(target, target.stat().st_size, "bytes")
