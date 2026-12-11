"""A bench as a Nodus canvas (CANVAS V4): the machines and their cables.

The canvas is the bench, in Nodus and on the page alike: each placed
instrument is a MODULE, each of its sockets a port (contact), and each
cable on the bench an EDGE from an output port to an input port. Patching a
cable on the page is adding or removing that edge; Nodus loads the same
document. Written with turing's canvas bridge (src.compiler.nodus_canvas_kpn),
the format Nodus saves and loads.

A module's contacts are its sockets: inputs first, then outputs, each in
socket-identity order. A socket a law reads or writes is a float64 port (a
FIFO of frame packets of its column); one no law models yet (a reference
clock) is an untyped port, so its cable is still an edge. A module's rows
are an Input row per input, its law rows, and an Output row per output.
Its law rows are one plugin Tool row per stage (`turing.law.<stage key>`),
in the stage order inside the machine, which is how the machine computes a
sample; what connects machines is the edges, not the rows.

The rack's power is a canvas of its own (bench_package's `canvases`): its
laws (a module's CANVAS) and the sockets their columns use are on it and on
no other, and it runs at its own speed. `canvas` picks which one to write;
a placement is a module of every canvas it has stages or sockets on.

`bench_canvas(package, cables, canvas)` returns (canvas text, contacts, modules):
contacts maps each socket to [module, contact], so a host joins a cable it
is given at run time (a page's re-patching) to the same ports; modules
names each module's placement, by module index.
"""
from __future__ import annotations

from src.compiler.nodus_canvas_kpn import (
    ORIGIN_PLUGIN, ROW_INPUT, ROW_OUTPUT, ROW_TOOL, CanvasDocument, CanvasEdge, CanvasModule,
    CanvasNode, CanvasRow, dtype_to_wire, serialize_canvas)

#: a port no law reads (a reference): an untyped contract and edge
UNTYPED = 0
#: a packet's element type
PACKET = "float64"
LAW_ROW = "turing.law."
GRID = (480, 360)


def law_sockets(package, canvas="bench"):
    """{placement: (inputs, outputs)}: each instrument's ports on `canvas`,
    in identity order: every socket a cable can join, whether or not a law
    reads it (a reference socket is a port with an untyped contract)."""
    out = {p: ([], []) for p in package["instances"]}
    for ident in sorted(package["sockets"]):
        s = package["sockets"][ident]
        if s["flow"] in ("in", "out") and s.get("canvas", "bench") == canvas:
            out[s["placement"]][0 if s["flow"] == "in" else 1].append(ident)
    return out


def bench_canvas(package, cables, canvas="bench"):
    """`canvas`'s KPN as CANVAS V4 text, and each of its law sockets' [module,
    contact]. `cables` [{from, to}] are socket identities, either way round;
    those of other canvases are left out."""
    wire = dtype_to_wire(PACKET)
    sockets = law_sockets(package, canvas)
    steps = [s for s in package["steps"] if s.get("canvas", "bench") == canvas]
    placed = [(p, kind) for p, kind in package["instances"].items()
              if any(s["placement"] == p for s in steps) or any(sockets[p])]
    doc = CanvasDocument()
    contacts = {}
    for k, (placement, kind) in enumerate(placed):
        ins, outs = sockets[placement]
        x, y = 40 + (k % 4) * GRID[0], 80 + (k // 4) * GRID[1]
        rows = ([CanvasRow(kind=ROW_INPUT, tool=0) for _ in ins]
                + [CanvasRow(kind=ROW_TOOL, tool=0, tool_origin=ORIGIN_PLUGIN,
                             plugin_id=f"{LAW_ROW}{s['key']}")
                   for s in steps if s["placement"] == placement]
                + [CanvasRow(kind=ROW_OUTPUT, tool=0) for _ in outs])
        doc.modules.append(CanvasModule(x=x, y=y, in_count=len(ins), out_count=len(outs),
                                        label=f"{placement} ({kind})", rows=rows))
        typed = lambda ident: wire if package["sockets"][ident]["column"] else UNTYPED
        doc.nodes.append(CanvasNode(node_id=k, module_idx=k, input_types=[typed(i) for i in ins],
                                    output_types=[typed(o) for o in outs]))
        for i, ident in enumerate([*ins, *outs]):
            contacts[ident] = [k, i]
    for cable in cables:
        a, b = cable["from"], cable["to"]
        if a not in contacts or b not in contacts:
            continue                                  # a ground post, or another canvas's
        if package["sockets"][a]["flow"] == "in":
            a, b = b, a
        if package["sockets"][a]["flow"] != "out" or package["sockets"][b]["flow"] != "in":
            raise ValueError(f"cable {cable}: joins two {package['sockets'][a]['flow']} sockets")
        law = package["sockets"][a]["column"] and package["sockets"][b]["column"]
        doc.edges.append(CanvasEdge(a_module=contacts[a][0], a_contact=contacts[a][1],
                                    b_module=contacts[b][0], b_contact=contacts[b][1],
                                    type_id=wire if law else UNTYPED))
    return serialize_canvas(doc), contacts, [p for p, _kind in placed]
