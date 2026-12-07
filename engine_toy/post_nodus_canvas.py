"""One native Nodus device canvas; Studio post placements become table modules.

This first component is the loaded three-terminal control pot. The law is
authored in SymPy, compiled by Turing, and adopted as an ordinary Nodus row.
The remaining motor, screw, and feedback laws live in post_electrical_laws;
they are not executed by this first table until their ports are connected.
"""

from __future__ import annotations

import json
import hashlib
import math
import os
from dataclasses import dataclass
from pathlib import Path
import sys

import yaml

from post_electrical_laws import component_laws


def _nodus_root() -> Path:
    return Path(os.environ.get("NODUS_ROOT", Path(__file__).resolve().parents[1] / "nodus"))


def _turing_root() -> Path:
    return Path(os.environ.get("TURING_ROOT", Path(__file__).resolve().parents[1] / "turing"))


def compile_component_row(graph, law, artifact_root: Path, *, nodus_root=None, turing_root=None):
    """Build one Nodus row product from an authored SymPy component law."""
    from nodus_graph import graph_definition_from_row_product
    from nodus_graph.turing import load_row_product

    nodus_root = Path(nodus_root or _nodus_root()).resolve()
    turing_root = Path(turing_root or _turing_root()).resolve()
    artifact_root = Path(artifact_root).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    product = artifact_root / f"{law.name}-product"
    contract_path = artifact_root / f"{law.name}-contract.yaml"
    request_path = artifact_root / f"{law.name}-request.json"
    template = turing_root / "extraction_contracts" / "program_extraction.yaml"
    contract = yaml.safe_load(template.read_text(encoding="utf-8"))
    contract["program_abi"] = {
        "records": {}, "bindings": [],
        "values": [{"function": law.name, "parameter": name,
                    "storage": "span", "dtype": "float64", "rank": 1, "shape": [1],
                    "python_type": "src.common.tensors.abstraction.AbstractTensor"}
                   for name in law.inputs],
    }
    contract_path.write_text(yaml.safe_dump(contract), encoding="utf-8")
    columns = [{"name": name, "role": "input", "dtype": "f64", "rank": 1,
                "shape": [1]} for name in law.inputs]
    columns.append({"name": law.output, "role": "output", "dtype": "f64", "rank": 1,
                    "shape": [1]})
    request_path.write_text(json.dumps({
        "source_text": law.source(), "row_entry": law.name,
        "columns": columns, "backend": "llvm" if law.name == "post_drive" else "c",
        "output_dir": product.as_posix(), "product_name": law.name,
        "turing_root": turing_root.as_posix(),
        "extraction_contract": contract_path.as_posix(),
        "allow_uncompiled": False,
    }, indent=2), encoding="utf-8")
    loaded_id, report = graph.compile_turing_row(
        request_path, python_executable=sys.executable,
        turing_root=turing_root, product_dir=product, nodus_root=nodus_root,
        module_library_root=artifact_root / "module-library")
    definition = graph_definition_from_row_product(
        load_row_product(product), stable_id=int.from_bytes(hashlib.sha256(
            law.name.encode("utf-8")).digest()[:8], "little") or 1,
        abstract_tensor_type_id=graph.abstract_tensor_type_id)
    return definition, loaded_id, report


def compile_pot_row(graph, artifact_root: Path, *, nodus_root=None, turing_root=None):
    """Retain the single-pot entry used by existing native crossing tests."""
    return compile_component_row(graph, component_laws()[0], artifact_root,
                                 nodus_root=nodus_root, turing_root=turing_root)


def compile_post_circuit(graph, artifact_root: Path, *, nodus_root=None, turing_root=None):
    """Compile each SymPy electrical law once for every placed post to share."""
    definitions = {}
    loaded_ids = []
    for law in component_laws():
        definition, loaded_id, _ = compile_component_row(
            graph, law, artifact_root, nodus_root=nodus_root, turing_root=turing_root)
        definitions[law.name] = definition
        loaded_ids.append(loaded_id)
    return definitions, tuple(loaded_ids)


def load_post_circuit(graph, artifact_root: Path, *, nodus_root=None):
    """Reload verified row products without recompiling their SymPy source."""
    from nodus_graph import graph_definition_from_row_product
    from nodus_graph.turing import load_row_product

    artifact_root = Path(artifact_root).resolve()
    nodus_root = Path(nodus_root or _nodus_root()).resolve()
    library = artifact_root / "module-library"
    definitions = {}
    loaded_ids = []
    for law in component_laws():
        request = json.loads((artifact_root / f"{law.name}-request.json").read_text())
        backend = "llvm" if law.name == "post_drive" else "c"
        if request["source_text"] != law.source() or request["backend"] != backend:
            raise ValueError(f"{law.name}: stored row product does not match authored law")
        wrapper = library / "source" / "tools" / f"imported_{law.name}_{backend}.cpp"
        loaded_ids.append(graph.build_plugin_source(
            wrapper, nodus_root=nodus_root, module_library_root=library))
        definitions[law.name] = graph_definition_from_row_product(
            load_row_product(artifact_root / f"{law.name}-product"),
            stable_id=int.from_bytes(hashlib.sha256(law.name.encode()).digest()[:8], "little") or 1,
            abstract_tensor_type_id=graph.abstract_tensor_type_id)
    return definitions, tuple(loaded_ids)


class StudioPostCanvas:
    """Nodus graph authority for one Studio scene's placed post tables."""

    def __init__(self, component_definition, *, graph=None):
        from nodus_graph import Graph

        self.graph = graph if graph is not None else Graph()
        self.component_definition = component_definition
        if len(component_definition.modules) != 1:
            raise ValueError("a post component must define exactly one Nodus table")
        self.rows = component_definition.modules[0].rows
        self.placements = {}

    def add_post(self, placement_name: str):
        """A new scene placement instantiates a distinct native table."""
        from nodus_graph import ExecutionContract

        if not placement_name or not isinstance(placement_name, str):
            raise ValueError("a post placement needs a stable name")
        if placement_name in self.placements:
            return self.placements[placement_name]
        stable_id = int.from_bytes(hashlib.sha256(
            ("studio/post/" + placement_name).encode("utf-8")).digest()[:8], "little") or 1
        module = self.graph.add_module(
            f"Post {placement_name}",
            x=60 + 470 * (len(self.placements) % 3),
            y=60 + 380 * (len(self.placements) // 3), stable_id=stable_id)
        module.set_rows(*self.rows)
        if module.native_contract is not ExecutionContract.ABSTRACT_TENSOR_POINTER:
            raise RuntimeError("compiled post row did not retain AbstractTensor transport")
        for port in self.component_definition.inputs:
            self.graph.bind_input(f"{placement_name}/{port.name}",
                                  module.input(port.connector.ordinal), fifo=port.fifo)
        for port in self.component_definition.outputs:
            self.graph.bind_output(f"{placement_name}/{port.name}",
                                   module.output(port.connector.ordinal), fifo=port.fifo)
        self.placements[placement_name] = module
        return module

    def step(self, scene_dt: float):
        """Studio gives one dt to the Nodus canvas; its scheduler fans it out."""
        if not isinstance(scene_dt, (int, float)) or not math.isfinite(scene_dt) or scene_dt <= 0:
            raise ValueError("Studio scene dt must be finite and positive")
        self.graph.step(float(scene_dt))

    def close(self):
        self.graph.close()


@dataclass
class TrackedPost:
    """Machine slide and its electrical state; the Nodus circuit advances it."""

    machine: object
    actuator: object
    origin_m: float
    low_m: float
    high_m: float
    moving_mass_kg: float
    target_m: float
    velocity_m_s: float = 0.0
    current_a: float = 0.0
    integral_v: float = 0.0

    @property
    def height_m(self) -> float:
        return self.low_m + self.actuator.position_m

    @property
    def joint_height_m(self) -> float:
        return self.height_m - self.origin_m

    def move(self, dt: float, motor_force_n: float) -> None:
        """Advance the Machine slide under screw thrust, weight, and drag."""
        force = max(-self.actuator.max_force_n,
                    min(self.actuator.max_force_n, motor_force_n))
        gravity = self.moving_mass_kg * 9.80665
        if self.actuator.self_locking and abs(force) < gravity and self.velocity_m_s == 0:
            return
        effective_mass = self.moving_mass_kg + self.actuator.reflected_mass_kg
        acceleration = (force - gravity - self.velocity_m_s) / effective_mass
        previous = self.velocity_m_s
        speed = self.actuator.max_speed_m_s
        self.velocity_m_s = max(-speed, min(speed, previous + dt * acceleration))
        height = self.height_m + 0.5 * (previous + self.velocity_m_s) * dt
        if height <= self.low_m:
            height, self.velocity_m_s = self.low_m, 0.0
        elif height >= self.high_m:
            height, self.velocity_m_s = self.high_m, 0.0
        self.actuator.position_m = height - self.low_m


class StudioPostCircuitCanvas:
    """One native Nodus canvas of circuit tables for all placed Machine posts."""

    def __init__(self, definitions, *, graph=None):
        from nodus_graph import Graph

        self.graph = graph if graph is not None else Graph()
        self.definitions = dict(definitions)
        self.placements: dict[str, TrackedPost] = {}
        self.modules = {}
        self.elapsed_s = 0.0
        expected = {law.name for law in component_laws()}
        if set(self.definitions) != expected:
            raise ValueError("post circuit needs all authored SymPy component rows")

    def add_post(self, name: str, *, machine=None, initial_height_m=None):
        from armature import ElectricLinearActuator
        from light_table_parts import post_mount

        if not name or name in self.placements:
            raise ValueError("a new post needs a distinct stable placement name")
        machine = machine if machine is not None else post_mount()
        if machine.identity != "post-mount":
            raise ValueError("post circuit requires the Machine post mount")
        body = machine.build_graph()
        sliders = [node for node in body["nodes"] if node.get("motion_group") == "height"]
        fixtures = [port for node in body["nodes"] for port in node.get("ports", ())
                    if port.get("port_role") == "fixture-mount"]
        if len(sliders) != 1 or len(fixtures) != 1:
            raise ValueError("Machine post needs one height slider and fixture mount")
        origin = float(fixtures[0]["position"][1])
        travel = sliders[0]["travel_m"]
        low, high = origin + float(travel[0]), origin + float(travel[1])
        height = origin if initial_height_m is None else float(initial_height_m)
        if not low <= height <= high:
            raise ValueError("initial post height is outside its Machine slider travel")
        actuator = ElectricLinearActuator(
            identity=f"{name}.post-screw", stroke_m=high - low,
            lead_m=0.002, motor_torque_nm=0.01, motor_rated_rpm=600.0,
            screw_kind="acme", position_m=height - low)
        state = TrackedPost(machine, actuator, origin, low, high,
                            float(sliders[0]["mass_kg"]), height)
        rows = {}
        for index, (role, law_name) in enumerate((
            ("target-integrator-pot", "post_pot"),
            ("sense-integrator-pot", "post_pot"),
            ("target-bridge-pot", "post_pot"),
            ("sense-bridge-pot", "post_pot"),
            ("integrator", "post_integrator"), ("bridge", "post_bridge"),
            ("back-emf", "post_back_emf"), ("drive", "post_drive"),
        )):
            definition = self.definitions[law_name]
            stable_id = int.from_bytes(hashlib.sha256(
                f"studio/post/{name}/{role}".encode("utf-8")).digest()[:8], "little") or 1
            module = self.graph.add_module(f"{name} {role}",
                                           x=60 + 440 * (index % 4),
                                           y=60 + 350 * (index // 4),
                                           stable_id=stable_id)
            module.set_rows(*definition.modules[0].rows)
            rows[role] = (module, definition)
        def wire(source_role, target_role, target_input):
            source, source_def = rows[source_role]
            target, target_def = rows[target_role]
            source_output = source_def.outputs[0]
            inputs = {port.name: port for port in target_def.inputs}
            self.graph.connect(source.output(source_output.connector.ordinal),
                               target.input(inputs[target_input].connector.ordinal),
                               fifo=source_output.fifo)
        for destination in ("integrator", "bridge"):
            wire(f"target-{destination}-pot", destination, "target_v")
            wire(f"sense-{destination}-pot", destination, "sensed_v")
        wire("bridge", "drive", "drive_v")
        wire("back-emf", "drive", "back_emf_v")
        wired = {"integrator": {"target_v", "sensed_v"},
                 "bridge": {"target_v", "sensed_v"},
                 "drive": {"drive_v", "back_emf_v"}}
        for role, (module, definition) in rows.items():
            for port in definition.inputs:
                if port.name not in wired.get(role, ()):
                    self.graph.bind_input(f"{name}/{role}/{port.name}",
                                          module.input(port.connector.ordinal), fifo=port.fifo)
            if role in ("integrator", "drive"):
                for port in definition.outputs:
                    self.graph.bind_output(f"{name}/{role}/{port.name}",
                                           module.output(port.connector.ordinal), fifo=port.fifo)
        self.placements[name] = state
        self.modules[name] = rows
        return state

    def set_target(self, name: str, height_m: float) -> None:
        state = self.placements[name]
        if (isinstance(height_m, bool) or not isinstance(height_m, (int, float))
                or not math.isfinite(height_m) or not state.low_m <= height_m <= state.high_m):
            raise ValueError("post target is outside its Machine slider travel")
        state.target_m = float(height_m)

    def step(self, scene_dt: float, *, supply_v: float = 5.0) -> dict[str, dict[str, float]]:
        from nodus_graph import pack_tensor_handle, unpack_tensor_handle
        import struct

        if (isinstance(scene_dt, bool) or not isinstance(scene_dt, (int, float))
                or not math.isfinite(scene_dt) or scene_dt <= 0):
            raise ValueError("Studio scene dt must be finite and positive")
        if (isinstance(supply_v, bool) or not isinstance(supply_v, (int, float))
                or not math.isfinite(supply_v) or not 0 <= supply_v <= 30):
            raise ValueError("bench supply must be between 0 and 30 V")
        if not self.placements:
            return {}
        owned = []
        try:
            def push(name, role, port, value):
                handle = self.graph.create_tensor(2, (1,), struct.pack("=d", value))
                owned.append(handle)
                result = self.graph.push_bytes(
                    f"{name}/{role}/{port}", pack_tensor_handle(handle))
                if not result.accepted:
                    raise RuntimeError(f"Nodus rejected {name}/{role}/{port}")

            def pull(name, role, port):
                payload = self.graph.pull_bytes(f"{name}/{role}/{port}", 8)
                if payload is None:
                    raise RuntimeError(f"Nodus did not produce {name}/{role}/{port}")
                handle = unpack_tensor_handle(payload)
                owned.append(handle)
                return struct.unpack("=d", self.graph.read_tensor(handle))[0]

            for name, state in self.placements.items():
                span = state.high_m - state.low_m
                for role, height in (("target-integrator-pot", state.target_m),
                                     ("sense-integrator-pot", state.height_m),
                                     ("target-bridge-pot", state.target_m),
                                     ("sense-bridge-pot", state.height_m)):
                    for port, value in (
                        ("supply_v", float(supply_v)),
                        ("pot_fraction", (height - state.low_m) / span),
                        ("track_ohm", 10_000.0), ("sense_ohm", 1_000_000.0),
                        ("source_ohm", 0.1),
                    ):
                        push(name, role, port, value)
                for port, value in (
                    ("integral_v", state.integral_v), ("integrator_ohm", 100_000.0),
                    ("integrator_f", 10e-6), ("dt_s", scene_dt),
                ):
                    push(name, "integrator", port, value)
                push(name, "bridge", "integral_v", state.integral_v)
                for port, value in (
                    ("velocity_m_s", state.velocity_m_s),
                    ("back_emf_v_s_rad", 0.01), ("gear_ratio", state.actuator.gear_ratio),
                    ("lead_m", state.actuator.lead_m),
                ):
                    push(name, "back-emf", port, value)
                for port, value in (
                    ("current_a", state.current_a), ("winding_ohm", 5.0),
                    ("inductance_h", 0.01), ("dt_s", scene_dt),
                ):
                    push(name, "drive", port, value)
                for port, value in (
                    ("torque_n_m_a", 0.01), ("gear_ratio", state.actuator.gear_ratio),
                    ("lead_m", state.actuator.lead_m),
                    ("screw_efficiency", state.actuator.efficiency),
                ):
                    push(name, "drive", port, value)
            self.graph.step(float(scene_dt))
            readings = {}
            for name, state in self.placements.items():
                integral_v = pull(name, "integrator", "integral_next_v")
                force_n = pull(name, "drive", "force_n")
                state.current_a = (force_n * state.actuator.lead_m /
                                   (state.actuator.efficiency * 2 * math.pi *
                                    state.actuator.gear_ratio * 0.01))
                state.integral_v = max(-2.5, min(2.5, integral_v))
                state.move(float(scene_dt), force_n)
                readings[name] = {
                    "target_m": state.target_m, "height_m": state.height_m,
                    "error_m": state.target_m - state.height_m,
                    "jointHeightM": state.joint_height_m,
                    "target_pot_fraction": (state.target_m - state.low_m) /
                                           (state.high_m - state.low_m),
                    "sense_pot_fraction": (state.height_m - state.low_m) /
                                          (state.high_m - state.low_m),
                    "supply_v": float(supply_v),
                    "current_a": state.current_a, "force_n": force_n,
                }
            self.elapsed_s += float(scene_dt)
            for values in readings.values():
                values["time_s"] = self.elapsed_s
            return readings
        finally:
            for handle in reversed(owned):
                self.graph.destroy_tensor(handle)

    def close(self):
        self.graph.close()


__all__ = ["StudioPostCanvas", "StudioPostCircuitCanvas", "TrackedPost",
           "compile_component_row", "compile_pot_row", "compile_post_circuit",
           "load_post_circuit"]
