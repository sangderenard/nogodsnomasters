"""A bench's Kahn process network as a Nodus canvas (CANVAS V4).

The canvas is the composition surface a bench runs on, in Nodus or on a
page: each placed instrument is a MODULE (a process), each cable between
two law columns an EDGE (a FIFO of frame packets with one writer). Written
with turing's canvas bridge (src.compiler.nodus_canvas_kpn), the format
Nodus saves and loads, so a C++ host reads the same wiring the page runs.

A module's contacts are its law sockets: inputs first, then outputs (the
canvas's one contact space), each in socket-identity order. Its rows are
an Input row per input, a plugin Tool row per law stage in dt order
(`turing.law.<stage key>`: the stage's compiled law row), and an Output
row per output. The rows are what runs: a host (Nodus, or the page's
bench_core.canvasSteps) reads which laws a process runs, and in which
order, from them; the dt system's round is the module, its rows the
sequential pieces. Its
NODE contract types every contact float64: a contact carries one law
column, a packet being a frame (`frame` samples) of it.

`bench_canvas(package, cables)` returns (canvas text, contacts, modules):
contacts maps each law socket to [module, contact], so a host joins a cable
it is given at run time (a page's re-patching) to the same contacts;
modules names each module's placement, by module index.
"""
from __future__ import annotations

from src.compiler.nodus_canvas_kpn import (
    ORIGIN_PLUGIN, ROW_INPUT, ROW_OUTPUT, ROW_TOOL, CanvasDocument, CanvasEdge, CanvasModule,
    CanvasNode, CanvasRow, dtype_to_wire, serialize_canvas)

#: a packet's element type
PACKET = "float64"
LAW_ROW = "turing.law."
GRID = (480, 360)


def law_sockets(package):
    """{placement: (inputs, outputs)}: each instrument's sockets that carry
    a law column, in identity order."""
    out = {p: ([], []) for p in package["instances"]}
    for ident in sorted(package["sockets"]):
        s = package["sockets"][ident]
        if s["column"] and s["flow"] in ("in", "out"):
            out[s["placement"]][0 if s["flow"] == "in" else 1].append(ident)
    return out


def bench_canvas(package, cables):
    """The bench's KPN as CANVAS V4 text, and each law socket's [module, contact].
    `cables` [{from, to}] are socket identities, either way round."""
    wire = dtype_to_wire(PACKET)
    sockets = law_sockets(package)
    doc = CanvasDocument()
    contacts = {}
    for k, (placement, kind) in enumerate(package["instances"].items()):
        ins, outs = sockets[placement]
        x, y = 40 + (k % 4) * GRID[0], 80 + (k // 4) * GRID[1]
        rows = ([CanvasRow(kind=ROW_INPUT, tool=0) for _ in ins]
                + [CanvasRow(kind=ROW_TOOL, tool=0, tool_origin=ORIGIN_PLUGIN,
                             plugin_id=f"{LAW_ROW}{s['key']}")
                   for s in package["steps"] if s["placement"] == placement]
                + [CanvasRow(kind=ROW_OUTPUT, tool=0) for _ in outs])
        doc.modules.append(CanvasModule(x=x, y=y, in_count=len(ins), out_count=len(outs),
                                        label=f"{placement} ({kind})", rows=rows))
        doc.nodes.append(CanvasNode(node_id=k, module_idx=k, input_types=[wire] * len(ins),
                                    output_types=[wire] * len(outs)))
        for i, ident in enumerate([*ins, *outs]):
            contacts[ident] = [k, i]
    for cable in cables:
        a, b = cable["from"], cable["to"]
        if a not in contacts or b not in contacts:
            continue                                  # ground, the reference: no law column
        if package["sockets"][a]["flow"] == "in":
            a, b = b, a
        if package["sockets"][a]["flow"] != "out" or package["sockets"][b]["flow"] != "in":
            raise ValueError(f"cable {cable}: joins two {package['sockets'][a]['flow']} sockets")
        doc.edges.append(CanvasEdge(a_module=contacts[a][0], a_contact=contacts[a][1],
                                    b_module=contacts[b][0], b_contact=contacts[b][1], type_id=wire))
    return serialize_canvas(doc), contacts, list(package["instances"])
