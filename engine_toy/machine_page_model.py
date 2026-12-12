"""What a machine page knows about a bench besides its photographs: each
instrument placed on it, every setting's starting value, the cables, and the
laws they run (bench_laws).

Settings are the laws' own columns at their operating points, named
`<placement>/<column>` for the page (bench_laws names the same column
`<placement>__<column>`); a region's control sets `<placement>/<setting or
law_column>`, the same name. Cables are the bench's patch runs, from the
socket part they leave to the one they reach; `laws` lists the composed
stages in dt order and the columns each cable joins.
"""
from __future__ import annotations

import bench_laws


def bench_page_model(machine) -> dict:
    """{identity, label, instances, settings, cables, laws} for a bench."""
    composed = bench_laws.bench_laws(machine)
    graph = machine.build_graph()
    settings = {}
    for name, value in composed["parameters"].items():
        # "<placement>__<column>", split at the first "__" as bench_package does (a column may hold "__")
        placement, col = name.split("__", 1) if "__" in name else ("", name)
        settings[f"{placement}/{col}" if placement else col] = value
    for n in graph["nodes"]:
        media = n.get("media")
        if media:
            placement = bench_laws._placement(n["identity"], composed["instances"])
            settings[f"{placement}/{media['setting']}" if placement else media["setting"]] = None
        if n.get("power_switch"):
            # a rocker on the instrument's power: ON (1) to start
            placement = bench_laws._placement(n["identity"], composed["instances"])
            settings[f"{placement}/power" if placement else "power"] = 1
    ports = {p["identity"]: p for n in graph["nodes"] for p in n.get("ports", ())}
    parts = {n["identity"]: n for n in graph["nodes"]}
    cables = []
    for e in graph["edges"]:
        if not e.get("connects"):
            continue
        a, b = (ports[p]["part"] for p in e["connects"])
        cables.append({"identity": e["identity"].split("/")[0], "from": a, "to": b,
                       "carries": parts[a].get("carries")})
    # the law wires an electrical cable carries between its ends' law ports
    lports = bench_laws.law_ports(graph)
    for name, out, into in bench_laws.law_port_cables(graph):
        cables.append({"identity": f"{name}#{lports[out]['name']}", "from": out, "to": into,
                       "carries": lports[out]["carries"], "rides": name})
    return {"identity": graph["identity"], "label": graph.get("label", graph["identity"]),
            "instances": {p: {"kind": k} for p, k in composed["instances"].items()},
            "settings": settings, "cables": cables,
            "laws": {"stages": ["/".join(s) for s in composed["stages"]],
                     "rows": {"/".join(s): r for s, r in composed["rows"].items()},
                     "joins": composed["cables"], "unmodelled": composed["unmodelled"],
                     "missing": composed["missing"]}}
