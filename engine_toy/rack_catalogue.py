"""The catalogue of rack-mount machines: every engine_toy machine built in its
rack form, searchable.

Each entry is read from the machine itself (its graph), not written beside
it: its label and note, the rack units and width its front panel declares,
its depth, its controls, its sockets (connector, flow, front or back) and the
laws its boards carry. Only the registry below is kept by hand: how to build
each machine in its rack form, and a few search tags. A machine joins the
catalogue by adding its builder here; racks (crt_bench.racked_bench) and
rooms of racks take their machines from the same builders.

    python rack_catalogue.py               every entry, as JSON
    python rack_catalogue.py bnc audio     entries matching every word
    python rack_catalogue.py --units 1     filtered by rack units (also --width, --connector)
"""
from __future__ import annotations

import argparse
import functools
import json

import numpy as np

import amplifier_parts as amp
import dc_supply_parts as dc
from grand_tensor_press import grand_tensor_press
import half_width_parts as half
import oscilloscope_parts as scope
from photo_inkjet import photo_inkjet
import raster_source_parts as raster
import tone_generator_parts as tone
from bench_cables import machine_box

#: key -> (builder of the machine in its rack form, search tags). The key is
#: the catalogue's name for the machine; a rack places it under any name.
RACK_MACHINES = {
    "tone-generator": (lambda: tone.tone_generator({}), ("signal", "audio", "oscillator", "lcd")),
    "lab-oscilloscope": (lambda: scope.oscilloscope(mount={}), ("instrument", "crt", "display", "x-y")),
    "raster-scan-generator": (lambda: raster.raster_source({}), ("video", "raster", "deflection", "colour")),
    "av-receiver": (lambda: amp.amplifier({}), ("audio", "video", "amplifier", "vu-meter", "switching")),
    "ab-switch": (lambda: half.ab_switch({"width": 0.5, "side": "left"}), ("switching", "half-rack")),
    "av-sampler": (lambda: half.stereo_sampler({"width": 0.5, "side": "right"}),
                   ("audio", "video", "media", "floppy", "half-rack")),
    "dc-supply": (lambda: dc.dc_supply(channels=2), ("power", "dc", "supply", "bench", "laser", "lv")),
    "grand-photo-inkjet": (photo_inkjet, ("photo", "contact sheet", "gantry", "inkjet")),
    "grand-tensor-press": (grand_tensor_press, ("photo", "handwheel", "tensor", "printing press")),
}


def _face(node):
    normal = node.get("face_normal")
    if normal is not None:
        return "back" if normal[2] < 0 else "front"
    return "back" if node.get("reference_position", (0, 0, 0))[2] < 0 else "front"


def describe(key, machine):
    """One catalogue entry, read from `machine` (built in its rack form)."""
    graph = machine.build_graph()
    nodes = graph["nodes"]
    front = next((n for n in nodes if n.get("hull") == "front-panel" and n.get("rack")), None)
    if front is None:
        raise ValueError(f"{key}: {graph['identity']} has no rack-form front panel")
    lo, hi = machine_box(graph)
    controls = [{"id": n["identity"], "label": n.get("control_label"), "role": n["control_role"]}
                for n in nodes if n.get("control_role")]
    sockets = [{"id": n["identity"], "label": n.get("control_label"), "connector": n["connector"],
                "flow": n.get("connector_flow"), "face": _face(n)}
               for n in nodes if n.get("connector")]
    laws = sorted({n["law"]["module"] for n in nodes if isinstance(n.get("law"), dict)})
    return {"key": key, "identity": graph["identity"], "label": machine.label, "note": machine.note,
            "units": front["rack"]["units"], "width": "half" if front["rack"]["width"] < 1 else "full",
            "depth_m": round(float(np.subtract(hi, lo)[2]), 4),
            "tags": list(RACK_MACHINES[key][1]), "controls": controls, "sockets": sockets, "laws": laws}


@functools.lru_cache(maxsize=None)
def catalogue():
    """Every rack machine's entry, in registry order."""
    return tuple(describe(key, build()) for key, (build, _tags) in RACK_MACHINES.items())


def _words(entry):
    parts = [entry["key"], entry["identity"], entry["label"], entry["note"], *entry["tags"], *entry["laws"]]
    for c in entry["controls"]:
        parts += [c["label"] or "", c["role"]]
    for s in entry["sockets"]:
        parts += [s["label"] or "", s["connector"], s["flow"] or "", s["face"]]
    return " ".join(str(p) for p in parts).casefold()


def search(query="", *, units=None, width=None, connector=None):
    """The entries whose words contain every word of `query`, optionally only
    those `units` high, of `width` ("full" or "half"), or with a `connector`."""
    words = query.casefold().split()
    found = []
    for entry in catalogue():
        if units is not None and entry["units"] != units:
            continue
        if width is not None and entry["width"] != width:
            continue
        if connector is not None and not any(connector.casefold() in s["connector"].casefold()
                                             for s in entry["sockets"]):
            continue
        text = _words(entry)
        if all(word in text for word in words):
            found.append(entry)
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("query", nargs="*")
    parser.add_argument("--units", type=int)
    parser.add_argument("--width", choices=("full", "half"))
    parser.add_argument("--connector")
    args = parser.parse_args(argv)
    print(json.dumps(search(" ".join(args.query), units=args.units, width=args.width,
                            connector=args.connector), indent=1))


# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("rack-machine", RACK_MACHINES, make="Studio", version="1", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])


if __name__ == "__main__":
    main()
