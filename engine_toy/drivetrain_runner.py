"""A deployable rotational Machine Sim graph with named shaft boundaries."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re

import numpy as np

from drivetrain_graph import DrivetrainSolver
from engine_abi import EDGE_FIELDS


class DrivetrainRunner:
    """Seat a Machine Sim graph and advance its existing solver once per period.

    The drive port prescribes angular velocity in rad/s. The load port
    applies signed torque in Nm. Positive drive reaction is torque the
    source must supply. Rigidly keyed members share one shaft.
    """

    def __init__(self, graph, drive, load):
        nodes = graph["nodes"]
        identities = {node["identity"] for node in nodes}
        if len(identities) != len(nodes):
            raise ValueError("Drivetrain node identities must be unique")
        constraints = set(DrivetrainSolver.RIGID_HUB_KINDS + DrivetrainSolver.TORQUE_CARRYING_KINDS)
        edges = [edge for edge in graph["edges"] if edge["constraint"] in constraints]
        if not edges or len({edge["identity"] for edge in edges}) != len(edges):
            raise ValueError("A drivetrain needs uniquely named rotational couplings")
        for edge in edges:
            if edge["a"] not in identities or edge["b"] not in identities:
                raise ValueError(f"{edge['identity']} must connect two declared bodies")
            if edge["constraint"] in DrivetrainSolver.SPRING_INTEGRATED_KINDS:
                ratio = float(edge.get("ratio", 1))
                if not math.isfinite(ratio) or ratio <= 0:
                    raise ValueError(f"{edge['identity']} requires a positive speed ratio")
            if edge["constraint"] == "rolling-friction-contact":
                ratio = float(edge.get("speed_ratio", 1))
                if not math.isfinite(ratio) or ratio == 0:
                    raise ValueError(f"{edge['identity']} requires a finite nonzero contact speed ratio")
        self.load_order = (load,) if isinstance(load, str) else tuple(load)
        if not self.load_order or len(set(self.load_order)) != len(self.load_order):
            raise ValueError("Name each load shaft once")
        self.solver = DrivetrainSolver({"nodes": nodes, "edges": edges}, drive_node=drive, load_node=self.load_order[0])
        if any(self.solver._inertia.get(shaft, 0.) <= 0 for shaft in self.load_order):
            raise ValueError("Every load port must name a shaft with positive inertia")
        self.shaft_order = tuple(node["identity"] for node in nodes if self.solver._inertia[node["identity"]] > 0)
        self._edges = tuple(self.solver._edge_state[edge["identity"]] for edge in edges)
        self.state_size = len(self.shaft_order) + len(self._edges) * len(EDGE_FIELDS)

    def _restore(self, span):
        node_count = len(self.shaft_order)
        self.solver.omega.update(zip(self.shaft_order, map(float, span[:node_count])))
        for edge, row in zip(self._edges, span[node_count:].reshape(-1, len(EDGE_FIELDS))):
            for (_, field, unit), value in zip(EDGE_FIELDS, row):
                setattr(edge, field, bool(value) if unit == "flag" else float(value))

    def _state(self):
        values = [self.solver.omega[node] for node in self.shaft_order]
        values.extend(getattr(edge, field) for edge in self._edges for _, field, _ in EDGE_FIELDS)
        return np.asarray(values, dtype="<f8").tobytes()

    def step(self, period_s, drive_omega_rad_s, load_torque_nm, reaction_nm, state):
        """The deployed card's pinout, with all evolving state on the table."""
        single = len(self.load_order) == 1
        loads = (load_torque_nm,) if single else np.frombuffer(load_torque_nm, dtype="<f8")
        if len(loads) != len(self.load_order):
            raise ValueError("Load torque span does not match the fitted shafts")
        if not all(math.isfinite(value) for value in (period_s, drive_omega_rad_s, *loads)) or period_s < 0:
            raise ValueError("Drivetrain period, speed and torque must be finite, with a nonnegative period")
        span = np.frombuffer(bytes(state), dtype="<f8")
        if span.size != self.state_size or not np.isfinite(span).all():
            raise ValueError("Drivetrain state does not match the fitted graph")
        self._restore(span)
        if period_s:
            solved = self.solver.step(period_s, drive_omega_rad_s,
                                      shaft_loads_nm=dict(zip(self.load_order, map(float, loads))))
            reaction_nm = solved["crank_reaction_torque_nm"]
        speeds = [self.solver.omega[shaft] for shaft in self.load_order]
        speed = speeds[0] if single else np.asarray(speeds, dtype="<f8").tobytes()
        return speed, reaction_nm, self._state()


def export_drivetrain_card(graph, drive, load, identity, destination):
    """Retain the graph, its named ports and its typed state in a Nodus row package."""
    import pcb
    from machine_object_export import json_graph

    runner = DrivetrainRunner(graph, drive, load)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", identity):
        raise ValueError("Invalid drivetrain card identity")
    folder = Path(destination).resolve() / identity
    folder.mkdir(parents=True, exist_ok=False)
    document = {"graph": json_graph(graph), "drive": drive, "load": load, "shaft_order": runner.shaft_order,
                "load_order": runner.load_order}
    data = json.dumps(document, sort_keys=True, allow_nan=False)
    (folder / "drivetrain.json").write_text(data + "\n", encoding="utf-8")
    module = "drivetrain_" + identity.replace("-", "_")
    source = folder / f"{module}.py"
    source.write_text(
        "from json import loads\n"
        "from drivetrain_runner import DrivetrainRunner\n\n"
        f"fitted = loads({data!r})\n"
        "runner = DrivetrainRunner(fitted['graph'], fitted['drive'], fitted['load'])\n\n"
        "def step(period_s, drive_omega_rad_s, load_torque_nm, reaction_nm, state):\n"
        "    return runner.step(period_s, drive_omega_rad_s, load_torque_nm, reaction_nm, state)\n", encoding="utf-8",
    )
    pins = (
        pcb.Pin("period_s", "in", pcb.Signal("f64", meaning="seconds")),
        pcb.Pin("drive_omega_rad_s", "in", pcb.Signal("f64", meaning=f"{drive}, rad/s")),
        pcb.Pin("load_torque_nm", "in", pcb.Signal("f64", len(runner.load_order), meaning="load shafts, Nm")),
        pcb.Pin("load_omega_rad_s", "out", pcb.Signal("f64", len(runner.load_order), meaning="load shafts, rad/s")),
        pcb.Pin("reaction_nm", "state", pcb.Signal("f64", meaning=f"{drive} reaction, Nm")),
        pcb.Pin("state", "state", pcb.Signal("f64", runner.state_size, meaning="shaft velocities and edge state")),
    )
    chip = pcb.Chip("drivetrain", "python", pins, source=f"{module}:step")
    descriptor = folder / "drivetrain.pyrow"
    descriptor.write_text(pcb.python_row_descriptor(chip, identity, str(source)), encoding="utf-8")
    fields = [f"field {pin.name} float64 {pin.signal.lanes}" for pin in pins]
    (folder / "drivetrain-card.class.txt").write_text(
        "nodus.table-class.v1\nclass Drivetrain\n" + "\n".join(fields) + "\n", encoding="utf-8",
    )
    return descriptor
