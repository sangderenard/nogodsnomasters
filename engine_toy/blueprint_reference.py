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
            design = pcb.machine_from_record(definition)
            schema = f"{stem}-schema.json"
            diagram = f"{stem}-schematic.svg"
            (destination/schema).write_text(json.dumps(definition, indent=2), encoding="utf-8")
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
                 for card in cards for circuit in card["circuits"]]
    printable.append(_construction_sheet(destination))
    (destination/"paper-catalogue.json").write_text(json.dumps(printable,indent=2),encoding="utf-8")
    return cards
