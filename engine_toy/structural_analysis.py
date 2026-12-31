"""Apply the Machine Sim frame solve to a Blueprint structural request."""

from copy import deepcopy
from functools import cached_property
import json
import math
from pathlib import Path
import re

import numpy as np

from blueprint_structure import RIGID_BODY, _key, analysis_scopes, catalogue
from frame_solver import FrameSolver


class StructuralAnalysis:
    """Inspect an authored frame and recover its elastic settled pose."""

    def __init__(self, graph):
        from graph_columns import structural_nodes
        from machine_object_export import json_graph

        authored = json_graph({"nodes": graph["nodes"], "edges": graph["edges"]})
        self.edition = _key(json.dumps(authored, sort_keys=True, allow_nan=False))
        if len({node["identity"] for node in authored["nodes"]}) != len(authored["nodes"]):
            raise ValueError("Structural node identities must be unique")
        frame_graph = deepcopy(authored)
        mask = structural_nodes(frame_graph)
        active = {node["identity"] for node, participates in zip(frame_graph["nodes"], mask) if participates}
        if not active:
            raise ValueError("This object has no declared structural members or supports")
        nodes = [node for node in frame_graph["nodes"]
                 if node["identity"] in active or node.get("solver_condensed_into") in active]
        keep = {node["identity"] for node in nodes}
        edges = [edge for edge in frame_graph["edges"] if edge["a"] in keep and edge["b"] in keep]
        self.frame = FrameSolver({"nodes": nodes, "edges": edges})
        self.node_order = tuple(self.frame.index)
        selected = catalogue(authored["nodes"])
        self.scopes = analysis_scopes(authored["nodes"], members=selected["members"])
        self.supports = np.array([i for i, node in enumerate(nodes)
                                  if self.frame.structural_node[i] and (
                                      node.get("fixed_to") or node.get("kind") == "structural-body-pin-frame-foot")],
                                 dtype=np.intp)

    @cached_property
    def modes(self):
        return self.frame.modes()

    def _selection(self, scope):
        if scope not in self.scopes:
            raise ValueError(f"Unknown Blueprint structural scope {scope}")
        name, identities = self.scopes[scope]
        selected = np.asarray([self.frame.index[identity] for identity in identities if identity in self.frame.index],
                              dtype=np.intp)
        if not selected.size:
            raise ValueError(f"{name} has no declared structural points")
        return name, selected

    def inspect(self, scope=0, *, loads=None):
        """Recover the selected room from the unchanged whole-frame solve."""
        name, selected = self._selection(scope)
        if loads:
            for identity, force in loads.items():
                if identity not in self.frame.index:
                    raise ValueError(f"{identity} has no declared structural load path")
                values = np.asarray(force, dtype=float)
                if values.shape != (3,) or not np.isfinite(values).all():
                    raise ValueError(f"{identity} requires a finite three-axis load")
        result = {"scope": name, "edition": self.edition,
                  "mechanism_count": self.modes["mechanism_count"],
                  "frequencies_hz": self.modes["frequencies_hz"],
                  "node_identities": [self.node_order[i] for i in selected],
                  "support_identities": [self.node_order[i] for i in self.supports],
                  "declared_mass_kg": self.frame.solver_node_mass[np.unique(self.frame.solver_master_index[selected])].sum()}
        if result["mechanism_count"]:
            return result
        solved = self.frame.solve(loads=loads)
        motion = self.frame.endpoint_motion(solved["displacement"].ravel())
        support = solved["reaction"][self.supports]
        # Sum the support wrench about the graph's authored origin.
        moment = support[:, 3:] + np.cross(self.frame.position[self.supports], support[:, :3])
        result.update(displacement=motion[selected], settled_displacement=motion,
                      reaction=np.r_[support[:, :3].sum(axis=0), moment.sum(axis=0),
                                     np.linalg.norm(motion[selected, :3], axis=1).max()],
                      support_reactions=support)
        return result

    def request(self, edition, scope, load):
        """Use the desk's existing pressure, direction, area and weight lanes."""
        if edition != self.edition:
            raise ValueError("Blueprint structural request names a different edition")
        values = np.asarray(load, dtype=float)
        if values.shape != (7,) or not np.isfinite(values).all():
            raise ValueError("The structural load needs seven finite lanes")
        pressure, *direction, area, weight, elapsed = values
        if min(pressure, area, weight, elapsed) < 0:
            raise ValueError("Pressure, area, extra weight and elapsed time must be nonnegative")
        loads = None
        if pressure * area or weight:
            name, selected = self._selection(scope)
            if len(selected) != 1:
                raise ValueError(f"{name} needs a named load point for a pressure or weight request")
            if pressure * area and not math.isclose(math.hypot(*direction), 1.0, rel_tol=1e-9):
                raise ValueError("Pressure needs a unit inward normal")
            force = pressure * area * np.asarray(direction) + [0., -weight, 0.]
            loads = {self.node_order[selected[0]]: force}
        return self.inspect(scope, loads=loads)

    def step(self, request_id, member_key, load, completed_id, status, reaction, settled_displacement):
        """Accept at most one new request on the scheduled row turn."""
        if request_id <= completed_id:
            return completed_id, status, reaction, settled_displacement
        edition, scope = np.frombuffer(member_key, dtype="<i8")
        try:
            result = self.request(edition, scope, np.frombuffer(load, dtype="<f8"))
        except ValueError:
            return request_id, -1, reaction, settled_displacement
        except (np.linalg.LinAlgError, FloatingPointError):
            return request_id, -2, reaction, settled_displacement
        if result["mechanism_count"]:
            return request_id, result["mechanism_count"], reaction, settled_displacement
        return (request_id, 0, result["reaction"].astype("<f8").tobytes(),
                result["settled_displacement"].astype("<f8").tobytes())


def export_structural_card(graph, identity, destination, *, period_s=10., refresh=False):
    """Export the rigid-body socket's pins as a schedulable Machine Sim table."""
    import pcb
    from machine_object_export import json_graph

    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", identity):
        raise ValueError("Invalid structural card identity")
    if not math.isfinite(period_s) or not .0001 <= period_s <= 10.:
        raise ValueError("The existing Nodus Free clock accepts periods from 100 µs to 10 s")
    analysis = StructuralAnalysis(graph)
    graph = json_graph({"nodes": graph["nodes"], "edges": graph["edges"]})
    document = {"graph": graph, "edition": analysis.edition, "scopes": analysis.scopes,
                "node_order": analysis.node_order, "socket": RIGID_BODY.contract(),
                "period_us": round(period_s * 1_000_000)}
    folder = Path(destination).resolve() / identity
    folder.mkdir(parents=True, exist_ok=refresh)
    (folder / "structure.json").write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf8")
    module = "structure_" + identity.replace("-", "_")
    source = folder / f"{module}.py"
    source.write_text(
        "from json import loads\nfrom structural_analysis import StructuralAnalysis\n\n"
        f"analysis = StructuralAnalysis(loads({json.dumps(graph, allow_nan=False)!r}))\n\n"
        "def step(request_id, member_key, load, completed_id, status, reaction, settled_displacement):\n"
        "    return analysis.step(request_id, member_key, load, completed_id, status, reaction, settled_displacement)\n",
        encoding="utf8")
    socket_pins = {port.name: pcb.Pin(port.name, port.direction,
                                     pcb.Signal(port.messages[0].dtype, math.prod(port.messages[0].shape)))
                   for port in RIGID_BODY.ports}
    reaction = pcb.Pin("reaction", "state", socket_pins["reaction"].signal)
    i64 = pcb.Signal("i64")
    pins = (pcb.Pin("request_id", "in", i64), socket_pins["member_key"], socket_pins["load"],
            pcb.Pin("completed_id", "state", i64), pcb.Pin("status", "state", i64), reaction,
            pcb.Pin("settled_displacement", "state", pcb.Signal("f64", 6 * len(analysis.node_order))))
    chip = pcb.Chip("rigid-body", "python", pins, source=f"{module}:step")
    descriptor = folder / "structural-analysis.pyrow"
    descriptor.write_text(pcb.python_row_descriptor(chip, identity, str(source)), encoding="utf8")
    storage = {"i64": "int64", "f64": "float64"}
    fields = [f"field {pin.name} {storage[pin.signal.element]} {pin.signal.lanes}" for pin in pins]
    fields.extend(f"field {name} int64 1" for name in (
        "published_id", "published_pose_id", "published_reaction_id", "received_key", "received_load"
    ))
    (folder / "structural-analysis-card.class.txt").write_text(
        "nodus.table-class.v1\nclass StructuralAnalysis\n" + "\n".join(fields) + "\n", encoding="utf8")
    return descriptor
