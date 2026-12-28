"""Author the winder's projection board from adopted Fabricator row receipts.

Only the wiring runs here. The selector, reframe and return path are native
in house/cable_projection_board.h. Each throw drives one whole batch.
"""
import json
import math
from pathlib import Path

import pcb


def _kernel(job):
    job = Path(job).resolve()
    burn = json.loads((job / "programmed.json").read_text(encoding="utf8"))
    product = json.loads((job / "nodus-row-tool-product.json").read_text(encoding="utf8"))
    proof = burn["settings"]["burn"]
    abi = product["buffer_abi"]
    if (burn["status"] != "adopted" or proof["status"] != 1 or
            Path(burn["artefact"]).resolve() != job or str(proof["contract_id"]) != job.name or
            not product["loadable"] or abi["backend"] != "llvm" or
            abi["row_entry"] != burn["name"] or abi["tool_id"] != burn["settings"]["llvm_binding"]["tool"]):
        raise ValueError(f"Unadopted projection in {job}")
    slots = burn["batch"]
    layout = {
        "cable_projection": (("delta", "rest", "enabled", "mobility", "axes"), ("correction",)),
        "cable_link_projection": (("dx", "dy", "dz", "enabled", "mobility", "rest"), ("fix_x", "fix_y", "fix_z")),
    }[burn["name"]]
    pins = []
    buffers = {b["ssa_value_id"]: b for b in abi["buffers"]}
    for names, role, ids in zip(layout, ("input", "output"), (abi["arguments"], abi["outputs"])):
        for name, index in zip(names, ids, strict=True):
            b = buffers[index]
            shape = ([slots] if burn["name"] == "cable_link_projection" else
                     [3, 1] if name == "axes" else [slots, 3 if name in ("delta", "correction") else 1])
            if (b["column"], b["role"], b["dtype"], b["shape"]) != (name, role, "f64", shape):
                raise ValueError(f"{job}: wrong buffer for {name}")
            signal = pcb.Signal("f64", math.prod(shape), rate_hz=60., meaning=name)
            pins.append(pcb.Pin(name, "in" if role == "input" else "out", signal))
    return pcb.Chip(f"law_{job.name}", "nodus", tuple(pins), source=proof["tool_id"], batch=slots)


def projection_machine(jobs):
    """One input tensor bundle, mutually exclusive fitted laws and one return."""
    kernels = sorted((_kernel(job) for job in jobs), key=lambda c: (c.batch, c.name))
    if not kernels:
        raise ValueError("No programmed cable laws")
    route, collect, traces, connectors = [], [], [], []
    for name in ("delta", "rest", "enabled", "mobility", "correction"):
        returning = name == "correction"
        side, owner = (collect, "collect") if returning else (route, "route")
        side.append(pcb.Pin(name, "out" if returning else "in", pcb.TENSOR_HANDLE))
        connectors.append(pcb.Connector(name, f"{owner}.{name}", kind="board-edge"))
    for chip in kernels:
        for pin in chip.pins:
            leg = f"{chip.name}_{pin.name}"
            port = f"{chip.name}.{pin.name}"
            if pin.direction == "in":
                route.append(pcb.Pin(leg, "out", pin.signal))
                traces.append(pcb.Trace(f"route.{leg}", (port,)))
            else:
                collect.append(pcb.Pin(leg, "in", pin.signal))
                traces.append(pcb.Trace(port, (f"collect.{leg}",)))
    chips = [pcb.Chip("route", "nodus", tuple(route), source="house/cable_projection_board.h"),
             *kernels, pcb.Chip("collect", "nodus", tuple(collect), source="house/cable_projection_board.h")]
    machine = pcb.Machine("winder", [pcb.Board("Cable relaxer", chips, traces)], connectors)
    pcb.schedule(machine)
    return machine


def wired_kernels(machine):
    """Bind only complete paths, in the board's actual dependency order."""
    rows = pcb.schedule(machine).rows
    chips = machine.chips()
    if rows[0] != "route" or rows[-1] != "collect":
        raise ValueError("Unroutable projection board")
    traces = [(t.writer, tuple(t.readers)) for b in machine.boards for t in b.traces]
    for name in rows[1:-1]:
        chip = chips[name]
        for pin in chip.pins:
            port = f"{name}.{pin.name}"
            leg = f"{name}_{pin.name}"
            wire = ((f"route.{leg}", (port,)) if pin.direction == "in"
                    else (port, (f"collect.{leg}",)))
            if wire not in traces:
                raise ValueError(f"Missing projection trace for {port}")
            traces.remove(wire)
    if traces:
        raise ValueError("Extra projection traces")
    return tuple(chips[n] for n in rows[1:-1])
