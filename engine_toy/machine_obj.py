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


def print_atlas(entry: dict):
    """the entry's tiny print (print_labels decals) packed into one atlas: (png bytes, {identity: uv box}), or
    (None, {}) for a part with no print. Written beside the OBJ as <key>_print.png."""
    import print_labels
    prints = {b["identity"]: b["print"] for b in entry["bodies"] if b.get("print")}
    if not prints:
        return None, {}
    img, uv = print_labels.atlas(prints)
    return print_labels.png(img), uv


def part_obj(entry: dict, yaw_deg: float = 0.0, *, print_mesh=False) -> tuple[str, str]:
    """(obj text, mtl text) for one Studio part catalogue entry. A decal (tiny print) gets texture coordinates
    into the entry's print atlas (print_atlas), its material's map that atlas."""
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
    _png, print_uv = (None,{}) if print_mesh else print_atlas(entry)
    stem = key.replace("/", "_")
    mtl = "".join(_mtl_block(name, catalog[name])
                  + (f"map_Kd {stem}_print.png\nmap_d {stem}_print.png\n" if print_uv and name.startswith("print_")
                     else "") for name in used)
    import print_labels
    out = [f"mtllib {key}.mtl\n"]
    counter = 1
    tcounter = 1
    by_body = [[] for _ in bodies]
    for triangle, index in enumerate(owner):
        by_body[index].append(triangle)
    for index, body in enumerate(bodies):
        rows = by_body[index]
        if not rows:
            continue
        out.append(f"o {body['identity']}\n")
        if body.get("light_group"):
            # Studio's light group (obj_assets): placed copies of a machine keep
            # their own, so the group is named under the body's placement
            where = body["identity"].rsplit("/", 1)[0] + "/" if "/" in body["identity"] else ""
            out.append(f"g light:{where}{body['light_group']}\n")
        out.append(f"usemtl {body['studio_material']}\n")
        if print_mesh and (mark := body.get("print")):
            import numpy as np

            u, v = np.asarray(mark["u"]), np.asarray(mark["v"])
            normal = np.cross(u,v)
            ink = print_labels.ink_triangles(mark)
            points = ink @ np.stack((u,v,normal)) + mark["centre"]
            for face in points.reshape(-1,3,3):
                for vertex in face:
                    out.append("v {:.7f} {:.7f} {:.7f}\n".format(*turn(*vertex)))
                for _ in range(3):
                    out.append("vn {:.7f} {:.7f} {:.7f}\n".format(*turn(*normal)))
                out.append(f"f {counter}//{counter} {counter + 1}//{counter + 1} {counter + 2}//{counter + 2}\n")
                counter += 3
            continue
        box = print_uv.get(body["identity"])
        for t in rows:
            for corner in range(3):
                i = 9 * t + 3 * corner
                out.append("v {:.7f} {:.7f} {:.7f}\n".format(*turn(*vertices[i:i + 3])))
            for corner in range(3):
                i = 9 * t + 3 * corner
                out.append("vn {:.7f} {:.7f} {:.7f}\n".format(*turn(*normals[i:i + 3])))
            if box:
                for corner in range(3):
                    i = 9 * t + 3 * corner
                    out.append("vt {:.6f} {:.6f}\n".format(*print_labels.uv_of(vertices[i:i + 3], body["print"], box)))
                out.append(f"f {counter}/{tcounter}/{counter} {counter + 1}/{tcounter + 1}/{counter + 1} "
                           f"{counter + 2}/{tcounter + 2}/{counter + 2}\n")
                tcounter += 3
            else:
                out.append(f"f {counter}//{counter} {counter + 1}//{counter + 1} {counter + 2}//{counter + 2}\n")
            counter += 3
    return "".join(out), mtl


CONTROL_ROLES = {"control-knob", "control-button", "control-fader"}


def control_region(body, points):
    return {"id": body["identity"], "role": "control", "control": body.get("control_role"),
            "label": body.get("control_label") or body["identity"].rsplit(".", 1)[-1].replace("_", " "),
            "law_column": body.get("law_column"), "points_m": points,
            **{key: body[key] for key in ("setting", "control_step", "control_carry",
                "control_multiplicative", "control_positions", "control_sweep_deg", "pointer_angle_deg",
                "control_travel_m", "control_axis", "control_position", "control_taper") if key in body}}


def part_regions(entry: dict, yaw_deg: float = 0.0) -> list[dict]:
    """The regions a machine page maps onto its photograph, in the coordinates
    `part_obj` writes (the same yaw): each control (a knob: its law column and
    label), its pointer, each panel jack (the column it feeds), the region each keeps clear
    for its label, and each screen's raster. A region's `points_m` are its
    corners: a body's are its triangles' bounding box, a label region's and a
    raster's the rectangle on the face it lies in."""
    turn = _yaw(yaw_deg)
    triangles = entry["triangles"]
    vertices, owner = triangles["vertices_m"], triangles["body"]
    import signal_ports
    from pcb import placed_panel_controls
    bindings = placed_panel_controls(entry["graph"]["nodes"])
    feeds = {j["jack"]: j["device_input"] for j in signal_ports.signal_jacks(entry["graph"])}

    def box(index):
        rows = [t for t in range(len(owner)) if owner[t] == index]
        if not rows:
            raise ValueError(f"{entry['key']}: body {index} has no triangles")
        points = [vertices[9 * t + k:9 * t + k + 3] for t in rows for k in (0, 3, 6)]
        lo = [min(p[a] for p in points) for a in range(3)]
        hi = [max(p[a] for p in points) for a in range(3)]
        return [list(turn(x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                for z in (lo[2], hi[2])]

    def rectangle(center, half, tangent=(1.0, 0.0, 0.0), up=(0.0, 1.0, 0.0)):
        return [list(turn(*(center[a] + sx * half[0] * tangent[a] + sy * half[1] * up[a]
                            for a in range(3))))
                for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    # the frames the machine declares it is shown in beside its whole picture
    # (racked_bench: the cabinet, and the rack's interior, scrolled)
    regions = [{"id": f"view/{v['name']}", "role": "view", "name": v["name"], "scroll": bool(v.get("scroll")),
                "points_m": [list(turn(x, y, z)) for x in (v["box_m"][0][0], v["box_m"][1][0])
                             for y in (v["box_m"][0][1], v["box_m"][1][1])
                             for z in (v["box_m"][0][2], v["box_m"][1][2])]}
               for v in entry["graph"].get("views", ())]
    digits = {n["identity"]: n["seven_segment"] for n in entry["graph"]["nodes"] if "seven_segment" in n}
    for index, body in enumerate(entry["bodies"]):
        ident = body["identity"]
        if body["role"] in CONTROL_ROLES:
            region = control_region(body,box(index))
            if binding := bindings.get(ident):
                region["board_control"] = binding
            regions.append(region)
            if body["role"] == "control-fader":
                slot = ident.replace(".fader_", ".fader_slot_", 1)
                slot_index = next(i for i, b in enumerate(entry["bodies"]) if b["identity"] == slot)
                regions.append({"id": slot, "role": "fader-travel", "of": ident,
                                "points_m": box(slot_index)})
        elif body["role"] == "control-pointer":
            # the pointer on a knob's top: where it points is the control's position
            node = next(n for n in entry["graph"]["nodes"] if n["identity"] == ident)
            roles = {b["identity"]: b["role"] for b in entry["bodies"]}
            knob = next(other for e in entry["graph"]["edges"] if ident in (e["a"], e["b"])
                        for other in (e["a"], e["b"]) if roles.get(other) == "control-knob")
            regions.append({"id": ident, "role": "pointer", "of": knob,
                            "angle_deg": node["pointer_angle_deg"], "points_m": box(index)})
            continue
        elif body["role"] == "readout":
            # Keep the readout declaration and expose each physical digit slot
            # separately for the Studio sensor-window glyph atlas.
            regions.append({"id": ident, "role": "readout", **body["readout"],
                            "points_m": box(index)})
            import lcd_digits
            node = next(n for n in entry["graph"]["nodes"] if n["identity"] == ident)
            x, y, z = node["reference_position"]
            for slot, offset in enumerate(lcd_digits.SLOT_X_M):
                cx = x + offset
                cy = y if slot < 5 else y - 0.0015
                regions.append({"id": f"{ident}/digit/{slot}", "role": "digit-slot",
                                "of": ident, "slot": slot,
                                "points_m": rectangle((cx, cy, z + 0.0009),
                                                      (0.0029 if slot < 5 else 0.0020,
                                                       0.0053 if slot < 5 else 0.0037))})
            regions.append({"id": f"{ident}/annunciator/k", "role": "annunciator",
                            "of": ident, "symbol": "k",
                            "points_m": rectangle((x + lcd_digits.K_X_M, y - 0.0015,
                                                   z + 0.0009), (0.0025, 0.0034))})
            continue
        elif body["role"] == "indicator" and "segment" in body:
            # a seven-segment readout's segment: lit by the column its digit's field shows
            # (segment_display.field: the digit carrier `<field>_digit_<i>` holds the field)
            carrier = digits.get(ident.rsplit("_", 1)[0])
            if carrier is None:
                raise ValueError(f"{entry['key']}: segment {ident} has no digit")
            regions.append({"id": ident, "role": "segment", "segment": body["segment"],
                            **{k: carrier[k] for k in ("field", "column", "format", "index", "digits")},
                            "points_m": box(index)})
            continue
        elif body["role"] == "indicator" and "bar" in body:
            regions.append({"id": ident, "role": "bar-cell", **body["bar"], "points_m": box(index)})
            continue
        elif body["role"] == "indicator":
            regions.append({"id": ident, "role": "indicator", **body["indicator"],
                            "points_m": box(index)})
            continue
        elif body["role"] == "vu-meter":
            regions.append({"id": ident, "role": "meter", "column": body["meter"]["column"],
                            "zero": body["meter"]["zero"], "sweep_deg": body["meter"]["sweep_deg"],
                            "points_m": box(index)})
            continue
        elif body["role"] == "speaker-driver":
            # a cone the page moves by its band's envelope (and, a woofer, the
            # audio it plays on the cabinet's side)
            regions.append({"id": ident, "role": "driver", **body["driver"],
                            "points_m": box(index)})
            continue
        elif body["role"] == "door-glass":
            # a cabinet door's glass where it stands closed, whatever its
            # opening in this picture: what the closed door covers. A page dims
            # the cables and photographs behind it and takes no control input
            # through it while the door is closed.
            lo, hi = body["door_closed_m"]
            regions.append({"id": ident, "role": "door", "setting": "door_closed",
                            "points_m": [list(turn(x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                                         for z in (lo[2], hi[2])]})
            continue
        elif body["role"] == "door-pull":
            # the open door's pull, which closes it: it names its door, the one
            # door glass of the cabinet it belongs to
            doors = [b["identity"] for b in entry["bodies"] if b["role"] == "door-glass"]
            if len(doors) != 1:
                raise ValueError(f"{entry['key']}: a door pull needs exactly one door glass, found {doors}")
            regions.append({"id": ident, "role": "door-handle", "of": doors[0], "setting": "door_closed",
                            "points_m": box(index)})
            continue
        elif body["role"] == "media-drive":
            # a slot the page loads a file through: the medium and what it holds
            regions.append({"id": ident, "role": "media", **body["media"],
                            "points_m": box(index)})
            continue
        elif body["role"] in ("bnc-jack", "rca-jack", "speaker-terminal", "ground-post", "power-inlet"):
            # a socket a cable lands on: what it carries, in or out
            regions.append({"id": ident, "role": "connector", "connector": body["connector"],
                            "carries": body.get("carries"), "flow": body.get("connector_flow"),
                            **({"closure": body["closure"]} if body.get("closure") else {}),
                            "label": body.get("control_label", ""), "points_m": box(index)})
        elif body["role"] == "signal-jack":
            regions.append({"id": ident, "role": "jack", "input": feeds.get(ident),
                            "connector": body.get("connector"), "label": body.get("control_label", ""),
                            "points_m": box(index)})
        else:
            screen = body.get("screen")
            if screen:
                face = next(p for p in entry["ports"]
                            if p["part"] == ident and p["port_role"] == "screen-face")
                half = 0.5 * float(screen["span_m"])
                regions.append({"id": ident + ".raster", "role": "screen", "of": ident,
                                 "grid": screen["grid"], "shape": screen.get("shape", "rectangular"),
                                 "points_m": rectangle(face["position"], (half, half),
                                                       screen["tangent"])})
            continue
        if body.get("label_region"):
            region = body["label_region"]
            # a label on a face other than a front panel declares that face's tangent and up
            regions.append({"id": ident + ".label", "role": "label", "of": ident,
                            "points_m": rectangle(region["center_m"], region["half_extent_m"],
                                                  region.get("tangent", (1.0, 0.0, 0.0)),
                                                  region.get("up", (0.0, 1.0, 0.0)))})
    # which way each region faces (turned with the machine): a page photographed
    # from one side keeps only the regions facing its camera
    nodes = {n["identity"]: n for n in entry["graph"]["nodes"]}
    faces = {p["part"]: p["direction"] for p in entry["ports"] if p["port_role"] == "screen-face"}
    for r in regions:
        if r["role"] == "view":     # a frame the machine is shown in, from either side: it faces no way
            continue
        body = nodes.get(r.get("of") if r["role"] in ("label", "pointer", "screen") else r["id"], {})
        if r["role"] == "label":
            normal = body["label_region"].get("normal", (0.0, 0.0, 1.0))
        elif r["role"] == "screen":
            normal = faces[r["of"]]
        else:
            normal = body.get("drum_axis", body.get("face_normal", (0.0, 0.0, 1.0)))
        r["normal_m"] = [float(v) for v in turn(*normal)]
    return regions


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
