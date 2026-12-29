"""Pose the rack's existing knob pointers for Studio photographic keys.

The graph already contains each control and its attached pointer. This changes
only their authored angle and the pointer's rigid XY pose before engine_mesh
builds the actual machine scene.
"""
from __future__ import annotations

import math


def knob_extents(machine) -> list[dict]:
    graph = machine.build_graph()
    pointers = {n["identity"] for n in graph["nodes"] if n.get("part_role") == "control-pointer"}
    controls = []
    for node in graph["nodes"]:
        if node.get("part_role") != "control-knob":
            continue
        pointer = node["identity"].replace(".knob_", ".pointer_")
        if pointer not in pointers:
            raise ValueError(f"{node['identity']}: missing pointer")
        sweep = node.get("control_sweep_deg")
        if sweep is None:
            lo, hi = -180.0, 180.0  # one complete visual turn of a detentless knob
            positions = None
        else:
            lo, hi = -0.5 * float(sweep), 0.5 * float(sweep)
            positions = node.get("control_positions")
            if not positions or len(positions) < 2:
                raise ValueError(f"{node['identity']}: sweep needs positions")
        controls.append({"id": node["identity"], "pointer": pointer,
                         "setting": node.get("setting"), "law_column": node.get("law_column"),
                         "min_deg": lo, "max_deg": hi, "positions": positions})
    return controls


def pose_knob(machine, control_id: str, angle_deg: float):
    extents = {c["id"]: c for c in knob_extents(machine)}
    if control_id not in extents:
        raise KeyError(control_id)
    control = extents[control_id]
    if not math.isfinite(angle_deg) or not control["min_deg"] <= angle_deg <= control["max_deg"]:
        raise ValueError(f"{control_id}: angle outside declared visual extent")
    nodes = {n["identity"]: n for n in machine.document["nodes"]}
    knob, pointer = nodes[control_id], nodes[control["pointer"]]
    px, py, pz = pointer["reference_position"]
    kx, ky, _ = knob["reference_position"]
    radius = math.hypot(px - kx, py - ky)
    old = math.radians(pointer["pointer_angle_deg"])
    new = math.radians(angle_deg)
    delta = new - old
    cs, sn = math.cos(delta), math.sin(delta)
    pointer["reference_position"] = [kx + radius * math.sin(new),
                                      ky + radius * math.cos(new), pz]
    pointer["box_axes"] = [[cs * axis[0] + sn * axis[1],
                            -sn * axis[0] + cs * axis[1], axis[2]]
                           for axis in pointer["box_axes"]]
    pointer["pointer_angle_deg"] = angle_deg
    knob["pointer_angle_deg"] = angle_deg
    return machine


def fader_extents(machine) -> list[dict]:
    """Every slide fader (lab_instrument.fader): its cap, the parts that ride
    with it, its travel, the direction it rises along and where it stands."""
    graph = machine.build_graph()
    ids = {n["identity"] for n in graph["nodes"]}
    faders = []
    for node in graph["nodes"]:
        if node.get("part_role") != "control-fader":
            continue
        cap = node["identity"]
        riders = [cap.replace(".fader_", f".fader_{kind}_", 1) for kind in ("stem", "index")]
        if any(r not in ids for r in riders):
            raise ValueError(f"{cap}: missing its stem or index")
        faders.append({"id": cap, "riders": riders, "setting": node.get("setting"),
                       "law_column": node.get("law_column"),
                       "travel_m": float(node["control_travel_m"]),
                       "axis": [float(v) for v in node["control_axis"]],
                       "position": float(node["control_position"])})
    return faders


def pose_fader(machine, control_id: str, position: float):
    """Slide a fader's cap, stem and index to `position` (0 bottom .. 1 top)
    along its travel, in the machine's document."""
    extents = {f["id"]: f for f in fader_extents(machine)}
    if control_id not in extents:
        raise KeyError(control_id)
    fader = extents[control_id]
    if not math.isfinite(position) or not 0.0 <= position <= 1.0:
        raise ValueError(f"{control_id}: position outside its travel")
    step = (position - fader["position"]) * fader["travel_m"]
    moving = (control_id, *fader["riders"])
    if hasattr(machine, "document"):           # an assembled machine: its composed document
        nodes = {n["identity"]: n for n in machine.document["nodes"]}
        for ident in moving:
            node = nodes[ident]
            node["reference_position"] = [p + step * a for p, a in
                                          zip(node["reference_position"], fader["axis"])]
            node["control_position"] = position
        return machine
    parts = {p.identity: p for p in machine.parts}  # a machine: its parts
    for ident in moving:
        part = parts[ident]
        part.position = tuple(p + step * a for p, a in zip(part.position, fader["axis"]))
        part.attributes["control_position"] = position
    return machine


def control_angles(control, samples):
    lo, hi = control["min_deg"], control["max_deg"]
    if control["positions"]:
        count = len(control["positions"])
    else:
        count = samples
    return [lo + (hi - lo) * i / (count - 1) for i in range(count)]
