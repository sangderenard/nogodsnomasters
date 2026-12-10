"""What a machine page knows about a bench besides its photographs: each
instrument placed on it, every setting's starting value, and the cables.

The settings are the laws' own columns at their panel defaults, named
`<placement>/<column>` (the tone generator's columns lose their placement
prefix: `tone_ch1/frequency`); a region's control sets
`<placement>/<setting or law_column>`, the same name. Cables are the bench's
patch runs, from the socket part they leave to the one they reach.
"""
from __future__ import annotations

import crt_raster_source
import crt_scope_panel
import crt_tone_source

#: each instrument kind's settings at their defaults, for its placement
KIND_SETTINGS = {
    "crt-oscilloscope": lambda placement: dict(crt_scope_panel.PARAMS),
    "raster-source": lambda placement: {**crt_raster_source.PARAMS, "frame_store": None},
    "tone-generator": lambda placement: {k.removeprefix(f"{placement}_"): v
                                         for k, v in crt_tone_source.params(placement).items()},
}


def _kind(identity):
    """The instrument a part belongs to: `tone_ch1/tone-generator.knob_wave` -> tone-generator."""
    return identity.rsplit("/", 1)[1].split(".")[0]


def bench_page_model(machine) -> dict:
    """{instances, settings, cables} for a bench (or one instrument)."""
    graph = machine.build_graph()
    fronts = [n for n in graph["nodes"] if n.get("hull") == "front-panel"]
    instances = {}
    for n in fronts:
        placement = n.get("placement") or ""
        instances[placement] = {"kind": _kind(n["identity"])}
    settings = {}
    for placement, instance in instances.items():
        for name, value in KIND_SETTINGS[instance["kind"]](placement).items():
            settings[f"{placement}/{name}" if placement else name] = value
    ports = {p["identity"]: p for n in graph["nodes"] for p in n.get("ports", ())}
    parts = {n["identity"]: n for n in graph["nodes"]}
    cables = []
    for e in graph["edges"]:
        if not e.get("connects"):
            continue
        a, b = (ports[p]["part"] for p in e["connects"])
        cables.append({"identity": e["identity"].split("/")[0], "from": a, "to": b,
                       "carries": parts[a].get("carries")})
    return {"identity": graph["identity"], "label": graph.get("label", graph["identity"]),
            "instances": instances, "settings": settings, "cables": cables}
