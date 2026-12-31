"""Reference cards from the placed machines, with Fabricator board drawings."""
from collections import Counter, defaultdict
from pathlib import Path
import json

import numpy as np
from PIL import Image, ImageDraw

import board_from_pcb
import pcb
import schematic_sheets


def _construction_sheet(destination):
    from room_parts import stud_wall_sheet

    construction = stud_wall_sheet()
    scale = 176
    upper=max(part["at_m"][1]+part["half_m"][1] for part in construction["parts"])
    body = []
    for part in construction["parts"]:
        x,y,_ = part["at_m"]
        width,height,_ = part["half_m"]
        style = 'fill="#c8aa80"' if part["framing"] else 'fill="none" stroke-dasharray="6 4"'
        body.append(f'<rect x="{24+(x-width)*scale:.1f}" y="{42+(upper-y-height)*scale:.1f}" '
                    f'width="{2*width*scale:.1f}" height="{2*height*scale:.1f}" {style} stroke="#494031"/>')
    body.extend(f'<text x="24" y="{575+21*i}" font-size="13">{count} × {material}</text>'
                for i,(material,count) in enumerate(construction["materials"].items()))
    body.append(f'<text x="24" y="646" font-size="13">{construction["framing_fasteners"]} framing fasteners · {construction["required_tool"]} or matching nail tool</text>')
    label = "Stud wall with door opening"
    sheet = "stud-wall-construction.svg"
    (destination/sheet).write_text(schematic_sheets._svg(660,665,body,label),encoding="utf-8")
    return {"label":label,"document":sheet,"construction":construction}


def _board_image(job, path):
    image = Image.new("RGB", (1100, 750), "#132537")
    draw = ImageDraw.Draw(image)
    design = job.design
    scale = min(980/design.width, 640/design.height)
    def point(p):
        return 54+p[0]*scale, 710-p[1]*scale
    draw.rectangle((point((0, design.height)), point((design.width, 0))), fill="#0f483a", outline="#b9ebe1", width=3)
    for layer, a, b, _ in job.traces:
        draw.line((point(a), point(b)), fill=("#cfad65" if not layer else "#6a95dc"), width=max(2, round(scale/4)))
    for _, _, x, y, size, _, _, _ in job.pads:
        a, b = point((x, y))
        rad = size*scale/2
        draw.ellipse((a-rad,b-rad,a+rad,b+rad),fill="#f1cc77")
    for component in design.components:
        draw.text(point(component.at), component.ref, fill="#edf8f8")
    draw.text((50,26), f"{design.name}   {design.width:g} x {design.height:g} mm   {len(job.unrouted)} unrouted",
              fill="#edf8f8")
    image.save(path)


def write_library(graph, destination, faceplates=None):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    groups, circuits = defaultdict(list), defaultdict(list)
    for node in graph["nodes"]:
        owner, _, _ = node["identity"].rpartition("/")
        if owner and node.get("render_primitive", True):
            groups[owner].append(node)
        if definition := node.get("pcb_machine"):
            circuits[owner].append(definition)
    cards = []
    for serial, owner in enumerate(sorted(groups, key=lambda key: (key not in circuits, key))):
        parts = groups[owner]
        title = owner.rpartition("/")[2].replace("_", " ").replace("-", " ").title()
        card = {"identity": owner, "title": title, "parts": len(parts),
                "room": next((p["room_id"] for p in parts if p.get("room_id")), parts[0]["placement"]),
                "materials": dict(Counter(p.get("material") or "unspecified" for p in parts)),
                "ports": sorted({p["connector"] for p in parts if p.get("connector")}),
                "circuits": [], "drawing": ""}
        if controls := (faceplates or {}).get(owner):
            card["controls"] = controls
        center = np.asarray([p["reference_position"] for p in parts])
        half = np.asarray([p.get("body_half_extent_m", (0, 0, 0)) for p in parts])
        card["bounds_m"] = ((center+half).max(axis=0)-(center-half).min(axis=0)).round(3).tolist()
        for k, definition in enumerate(circuits.get(owner, ())):
            stem = f"{serial}-{k}"
            schema = f"{stem}-schema.json"
            diagram = f"{stem}-schematic.svg"
            (destination/schema).write_text(json.dumps(definition, indent=2), encoding="utf-8")
            try:
                design = pcb.machine_from_record(definition)
            except KeyError as error:
                card["circuits"].append({
                    "machine": definition["name"], "schema": schema, "schematic": "",
                    "boards": [{"board": board["name"], "chips": [chip["name"] for chip in board.get("chips", ())],
                                "layout_error": f"PCB declaration missing {error}"} for board in definition["boards"]],
                })
                continue
            (destination/diagram).write_text(schematic_sheets.pinout_sheet(design), encoding="utf-8")
            circuit = {"machine": design.name, "schema": schema, "schematic": diagram, "boards": []}
            for j, board in enumerate(design.boards):
                description = {"board": board.name, "chips": [chip.name for chip in board.chips]}
                try:
                    job = board_from_pcb.lay_out(design, board.name, margins=(2.5, 5.5))
                except (ValueError, KeyError, StopIteration) as error:
                    description["layout_error"] = str(error) or type(error).__name__
                else:
                    drawing = f"{stem}-{j}-layout.bmp"
                    _board_image(job, destination / drawing)
                    description.update(drawing=drawing, unrouted=len(job.unrouted))
                    if not card["drawing"]:
                        card["drawing"] = drawing
                circuit["boards"].append(description)
            card["circuits"].append(circuit)
        cards.append(card)
    (destination/"catalog.json").write_text(json.dumps(cards, indent=2), encoding="utf-8")
    printable = [{"label":f"{card['title']} · {circuit['machine']}","document":circuit["schematic"]}
                 for card in cards for circuit in card["circuits"] if circuit["schematic"]]
    printable.append(_construction_sheet(destination))
    (destination/"paper-catalogue.json").write_text(json.dumps(printable,indent=2),encoding="utf-8")
    return cards


def rack_photo_name(rack):
    import hashlib

    return "rack-face-" + hashlib.sha256(rack.encode()).hexdigest()[:16] + ".bmp"


def write_rack_faces(graph, binders, destination, turing_root):
    """Photograph the placed racks through the bench's 2D machine-page pipeline."""
    from importlib.util import find_spec
    import os
    import sys
    from tempfile import TemporaryDirectory

    from build_bench_page import machine_photo
    from machine_obj import part_obj
    from modular_assembly import AssembledMachine
    from studio_parts import studio_part, studio_part_catalog

    turing_root = Path(turing_root)
    examples = turing_root / "examples"
    sys.path[:0] = [str(examples), str(examples / "meowdoku")]
    if "SPECTRAL_ANALYZER_ROOT" not in os.environ:
        loader = find_spec("camera_designer.obj_loader")
        if loader is None or loader.origin is None:
            raise RuntimeError("Rack photography requires the Marble Studio spectral-analyzer checkout")
        os.environ["SPECTRAL_ANALYZER_ROOT"] = str(Path(loader.origin).resolve().parents[1])
    from meowdoku.material_library_export import export_named_emitter_profiles
    from meowdoku.studio_phong import StudioPhongSettingsHost
    from meowdoku.web_export import (
        SPECTRAL_ROOT, browser_light_table_parts, export_material_stage, export_shadow_fragment, studio_assets,
    )

    defaults_source = examples / "meowdoku/deploy/studio_defaults.json"
    chrome = os.environ.get("STUDIO_CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe")
    with TemporaryDirectory() as temporary:
        assets = Path(temporary)
        shaders = assets / "shaders"
        shaders.mkdir()
        base_vertex = SPECTRAL_ROOT / "csrc/shaders/base_material.vert.glsl"
        export_material_stage(shaders / "base_material.webgl.studio.vert.glsl",
                              base_vertex.read_text(encoding="utf-8"), "base_material_vertex", "vertex")
        export_shadow_fragment(shaders / "base_material.webgl.shadow.frag.glsl")
        settings = studio_assets()
        settings["emitterProfiles"] = export_named_emitter_profiles()
        settings["lightTableParts"] = browser_light_table_parts(studio_part_catalog(include_instruments=False))
        (assets / "assets.json").write_text(json.dumps(settings), encoding="utf-8")
        # The imported racks use the current catalogue. The baked default sphere's
        # material rows are tied to its own older catalogue.
        defaults = json.loads(defaults_source.read_text(encoding="utf-8"))
        subject = defaults["object"]
        saved = subject["materials"]
        authored_rows = 1 + max(*saved["index"].values(), *saved["extra"].values())
        saved_pbr = saved["tables"]["pbr"]
        runtime_rows = len(saved_pbr["data"]) // saved_pbr["stride"] - authored_rows
        subject["materials"] = {
            "index": settings["material_index"], "extra": settings["material_extras"],
            "tables": {key: {"stride": table["floats_per_record"],
                             "data": table["data"] + [0.] * (runtime_rows * table["floats_per_record"])}
                       for key, table in settings["materials"].items()},
        }
        # The imported rack replaces the default sphere. Its optical prescription
        # belongs to the old sphere and its old material IDs.
        subject["design"].pop("optical_authoring",None)
        defaults_path = assets / "defaults.json"
        defaults_path.write_text(json.dumps(defaults), encoding="utf-8")
        host = StudioPhongSettingsHost(chrome=chrome, assets=assets / "assets.json", defaults=defaults_path,
                                      timeout=240, modules=examples / "meowdoku/web")
        try:
            for binder in binders:
                rack = binder["rack"]
                prefix = rack + "/"
                # Expose the installed units as the bench's interior view does.
                scopes = {"rack", *(machine["identity"] for machine in binder["machines"])}
                parts = [n for n in graph["nodes"]
                         if n["identity"].startswith(prefix)
                         and n["identity"][len(prefix):].partition("/")[0] in scopes
                         and ".side_binder" not in n["identity"]]
                front_planes = defaultdict(list)
                for node in parts:
                    if node.get("hull") == "front-panel":
                        owner = node["identity"][len(prefix):].partition("/")[0]
                        front_planes[owner].append(node["reference_position"][2])
                # The photographic elevation looks straight at the rails. Keep the
                # face and controls, including their recess, and leave the chassis
                # internals behind it out of the detached render.
                nodes = []
                for node in parts:
                    owner = node["identity"][len(prefix):].partition("/")[0]
                    if (owner == "rack" or owner not in front_planes or node.get("hull") == "front-panel" or
                        node["reference_position"][2] >= max(front_planes[owner])-.065):
                        nodes.append(node)
                if not nodes:
                    continue
                machine = AssembledMachine(rack, binder["title"], "Rack interior", {"nodes": nodes, "edges": []})
                entry = studio_part(rack, machine)
                obj, mtl = part_obj(entry,print_mesh=True)
                vertices = np.reshape(entry["triangles"]["vertices_m"], (-1, 3))
                bounds = {"min": vertices.min(axis=0).tolist(), "max": vertices.max(axis=0).tolist()}
                print(f"Photographing rack face {rack}", flush=True)
                image, _ = machine_photo(turing_root, host, rack, obj, mtl,
                                         {"width": 1200, "height": 2048, "oblique": 0., "placement": "replace",
                                          "exposure_stops": -.5, "position_decimals": 6, "reference_lights": True},
                                         mapped={"regions": [], "obj_bounds_m": bounds}, spectral_root=SPECTRAL_ROOT)
                filename = rack_photo_name(rack)
                image.save(destination / filename)
                binder["front_image"] = filename
                print(f"Prebaked rack face {rack}: {image.width} x {image.height}", flush=True)
        finally:
            host.close()
