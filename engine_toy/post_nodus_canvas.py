"""One native Nodus canvas of electrical control rows for Studio actuator axes.

SymPy component laws are compiled by Turing into ordinary Nodus rows. Each
placed Machine post or gimbal joint instantiates the same control topology,
with its own motor and travel limits supplied by the Machine graph.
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

from post_electrical_laws import all_component_laws, component_laws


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
        "columns": columns, "backend": "llvm" if law.name.endswith("_drive") else "c",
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


def compile_actuator_circuit(graph, artifact_root: Path, *, include_gimbal=True,
                             nodus_root=None, turing_root=None):
    """Compile shared electrical laws once for every placed actuator axis."""
    definitions = {}
    loaded_ids = []
    laws = all_component_laws() if include_gimbal else component_laws()
    for law in laws:
        definition, loaded_id, _ = compile_component_row(
            graph, law, artifact_root, nodus_root=nodus_root, turing_root=turing_root)
        definitions[law.name] = definition
        loaded_ids.append(loaded_id)
    return definitions, tuple(loaded_ids)


def compile_post_circuit(graph, artifact_root: Path, *, nodus_root=None, turing_root=None):
    return compile_actuator_circuit(graph, artifact_root, include_gimbal=False,
                                    nodus_root=nodus_root, turing_root=turing_root)


def load_actuator_circuit(graph, artifact_root: Path, *, include_gimbal=True,
                          nodus_root=None):
    """Reload verified row products without recompiling their SymPy source."""
    from nodus_graph import graph_definition_from_row_product
    from nodus_graph.turing import load_row_product

    artifact_root = Path(artifact_root).resolve()
    nodus_root = Path(nodus_root or _nodus_root()).resolve()
    library = artifact_root / "module-library"
    definitions = {}
    loaded_ids = []
    laws = all_component_laws() if include_gimbal else component_laws()
    for law in laws:
        request = json.loads((artifact_root / f"{law.name}-request.json").read_text())
        backend = "llvm" if law.name.endswith("_drive") else "c"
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


def load_post_circuit(graph, artifact_root: Path, *, nodus_root=None):
    return load_actuator_circuit(graph, artifact_root, include_gimbal=False,
                                 nodus_root=nodus_root)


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
    kind: str = "post"

    @property
    def position(self) -> float:
        return self.height_m

    @property
    def target(self) -> float:
        return self.target_m

    @target.setter
    def target(self, value: float) -> None:
        self.target_m = value

    @property
    def low(self) -> float:
        return self.low_m

    @property
    def high(self) -> float:
        return self.high_m

    @property
    def velocity(self) -> float:
        return self.velocity_m_s

    def back_emf_inputs(self) -> dict[str, float]:
        return {"velocity_m_s": self.velocity_m_s,
                "back_emf_v_s_rad": self.actuator.back_emf_v_s_rad,
                "gear_ratio": self.actuator.gear_ratio,
                "lead_m": self.actuator.lead_m}

    def drive_inputs(self) -> dict[str, float]:
        return {"torque_n_m_a": self.actuator.torque_constant_nm_a,
                "gear_ratio": self.actuator.gear_ratio,
                "lead_m": self.actuator.lead_m,
                "screw_efficiency": self.actuator.efficiency}

    def current_from_effort(self, force_n: float) -> float:
        return (force_n * self.actuator.lead_m /
                (self.actuator.efficiency * 2 * math.pi *
                 self.actuator.gear_ratio * self.actuator.torque_constant_nm_a))

    def readout(self, effort: float) -> dict[str, float]:
        return {"target_m": self.target_m, "height_m": self.height_m,
                "error_m": self.target_m - self.height_m,
                "jointHeightM": self.joint_height_m,
                "current_a": self.current_a, "force_n": effort}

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
        self.actuator.velocity_m_s = self.velocity_m_s
        self.actuator.force_n = force


@dataclass
class TrackedGimbalJoint:
    """One Machine rotary joint; angles and angular velocity use SI internally."""

    machine: object
    part: object
    actuator: object
    axis: str
    low: float
    high: float
    inertia_kg_m2: float
    target: float = 0.0
    angle_rad: float = 0.0
    velocity_rad_s: float = 0.0
    current_a: float = 0.0
    integral_v: float = 0.0
    kind: str = "gimbal"

    @property
    def position(self) -> float:
        return self.angle_rad

    @property
    def velocity(self) -> float:
        return self.velocity_rad_s

    def back_emf_inputs(self) -> dict[str, float]:
        return {"velocity_rad_s": self.velocity_rad_s,
                "back_emf_v_s_rad": self.actuator.back_emf_v_s_rad,
                "gear_ratio": self.actuator.gear_ratio}

    def drive_inputs(self) -> dict[str, float]:
        return {"torque_n_m_a": self.actuator.torque_constant_nm_a,
                "gear_ratio": self.actuator.gear_ratio,
                "gear_efficiency": self.actuator.gear_efficiency}

    def current_from_effort(self, torque_nm: float) -> float:
        return (torque_nm / (self.actuator.gear_efficiency *
                             self.actuator.gear_ratio *
                             self.actuator.torque_constant_nm_a))

    def move(self, dt: float, motor_torque_nm: float) -> None:
        torque = max(-self.actuator.output_peak_torque_nm,
                     min(self.actuator.output_peak_torque_nm, motor_torque_nm))
        inertia = self.inertia_kg_m2 + self.actuator.reflected_inertia_kg_m2
        acceleration = (torque - self.actuator.bearing_drag_nm_s_rad *
                        self.velocity_rad_s) / inertia
        previous = self.velocity_rad_s
        speed = math.radians(self.actuator.output_rate_deg_s)
        self.velocity_rad_s = max(-speed, min(speed, previous + dt * acceleration))
        angle = self.angle_rad + 0.5 * (previous + self.velocity_rad_s) * dt
        if angle <= self.low:
            angle, self.velocity_rad_s = self.low, 0.0
        elif angle >= self.high:
            angle, self.velocity_rad_s = self.high, 0.0
        self.angle_rad = angle
        self.actuator.angle_deg = math.degrees(angle)
        self.actuator.rate_deg_s = math.degrees(self.velocity_rad_s)
        self.actuator.torque_nm = torque

    def readout(self, effort: float) -> dict[str, float]:
        return {"target_deg": math.degrees(self.target),
                "angle_deg": math.degrees(self.angle_rad),
                "error_deg": math.degrees(self.target - self.angle_rad),
                "current_a": self.current_a, "torque_nm": effort,
                "jointYaw" if self.axis == "yaw" else "jointPitch":
                    math.degrees(self.angle_rad)}


@dataclass
class TrackedGimbal:
    machine: object
    yaw: TrackedGimbalJoint
    pitch: TrackedGimbalJoint


class StudioActuatorCanvas:
    """One native Nodus canvas of circuit tables for placed Machine axes."""

    def __init__(self, definitions, *, graph=None):
        from nodus_graph import Graph

        self.graph = graph if graph is not None else Graph()
        self.definitions = dict(definitions)
        self.placements: dict[str, TrackedPost | TrackedGimbalJoint] = {}
        self.gimbals: dict[str, TrackedGimbal] = {}
        self.modules = {}
        self.elapsed_s = 0.0
        expected = {law.name for law in component_laws()}
        if not expected <= set(self.definitions):
            raise ValueError("actuator circuit needs all authored SymPy post rows")

    def add_post(self, name: str, *, machine=None, initial_height_m=None):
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
        actuator = next(part.actuator for part in machine.parts
                        if part.identity == sliders[0]["identity"])
        actuator.position_m = height - low
        state = TrackedPost(machine, actuator, origin, low, high,
                            float(sliders[0]["mass_kg"]), height)
        self._add_axis(name, state)
        return state

    def add_gimbal(self, name: str, *, machine=None) -> TrackedGimbal:
        from light_table_parts import gimbal_mount

        if not name or name in self.gimbals or any(
                f"{name}.{axis}" in self.placements for axis in ("yaw", "pitch")):
            raise ValueError("a new gimbal needs a distinct stable placement name")
        if not {"gimbal_back_emf", "gimbal_drive"} <= set(self.definitions):
            raise ValueError("gimbal requires the authored rotary SymPy rows")
        machine = machine if machine is not None else gimbal_mount()
        if machine.identity != "gimbal-mount":
            raise ValueError("gimbal circuit requires the Machine gimbal mount")
        body = machine.build_graph()
        joints = {}
        for axis in ("yaw", "pitch"):
            nodes = [node for node in body["nodes"]
                     if node.get("motion_group") == axis and "actuator" in node]
            if len(nodes) != 1 or "travel_deg" not in nodes[0]:
                raise ValueError(f"Machine gimbal needs one motorized {axis} joint")
            node = nodes[0]
            part = next(part for part in machine.parts if part.identity == node["identity"])
            # The moving assembly's mass and extents determine its rotational
            # inertia about the declared axis; rotor inertia is added in move().
            members = [n for n in body["nodes"] if n.get("motion_group") == axis]
            if axis == "yaw":
                members += [n for n in body["nodes"]
                            if n.get("motion_group") == "pitch" or
                            str(n.get("motion_group", "")).startswith("screw-")]
            coordinate = 1 if axis == "yaw" else 0
            other = (0, 2) if axis == "yaw" else (1, 2)
            pivot = node["reference_position"][coordinate]
            inertia = sum(float(n["mass_kg"]) * (
                (float(n["body_half_extent_m"][other[0]]) ** 2 +
                 float(n["body_half_extent_m"][other[1]]) ** 2) / 3 +
                sum((float(n["reference_position"][index]) -
                     (float(node["reference_position"][index]) if index != coordinate else pivot)) ** 2
                    for index in other)) for n in members)
            low, high = (math.radians(float(v)) for v in node["travel_deg"])
            joints[axis] = TrackedGimbalJoint(
                machine, part, part.actuator, axis, low, high, inertia)
        gimbal = TrackedGimbal(machine, joints["yaw"], joints["pitch"])
        for axis, state in joints.items():
            self._add_axis(f"{name}.{axis}", state)
        self.gimbals[name] = gimbal
        return gimbal

    def _add_axis(self, name: str, state: TrackedPost | TrackedGimbalJoint) -> None:
        if name in self.placements:
            raise ValueError("actuator axis name is already registered")
        prefix = "post" if state.kind == "post" else "gimbal"
        rows = {}
        for index, (role, law_name) in enumerate((
            ("target-integrator-pot", "post_pot"),
            ("sense-integrator-pot", "post_pot"),
            ("target-bridge-pot", "post_pot"),
            ("sense-bridge-pot", "post_pot"),
            ("integrator", "post_integrator"), ("bridge", "post_bridge"),
            ("back-emf", f"{prefix}_back_emf"), ("drive", f"{prefix}_drive"),
        )):
            definition = self.definitions[law_name]
            stable_id = int.from_bytes(hashlib.sha256(
                f"studio/actuator/{name}/{role}".encode("utf-8")).digest()[:8], "little") or 1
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

    def set_target(self, name: str, height_m: float) -> None:
        state = self.placements[name]
        if (isinstance(height_m, bool) or not isinstance(height_m, (int, float))
                or not math.isfinite(height_m) or not isinstance(state, TrackedPost)
                or not state.low <= height_m <= state.high):
            raise ValueError("post target is outside its Machine slider travel")
        state.target = float(height_m)

    def set_gimbal_target(self, name: str, *, yaw_deg=None, pitch_deg=None) -> None:
        gimbal = self.gimbals[name]
        for axis, degrees in ((gimbal.yaw, yaw_deg), (gimbal.pitch, pitch_deg)):
            if degrees is None:
                continue
            if (isinstance(degrees, bool) or not isinstance(degrees, (int, float))
                    or not math.isfinite(degrees) or not axis.low <= math.radians(degrees) <= axis.high):
                raise ValueError(f"{axis.axis} target is outside its Machine joint travel")
            axis.target = math.radians(float(degrees))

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
                span = state.high - state.low
                for role, position in (("target-integrator-pot", state.target),
                                       ("sense-integrator-pot", state.position),
                                       ("target-bridge-pot", state.target),
                                       ("sense-bridge-pot", state.position)):
                    for port, value in (
                        ("supply_v", float(supply_v)),
                        ("pot_fraction", (position - state.low) / span),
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
                for port, value in state.back_emf_inputs().items():
                    push(name, "back-emf", port, value)
                for port, value in (
                    ("current_a", state.current_a),
                    ("winding_ohm", state.actuator.winding_ohm),
                    ("inductance_h", state.actuator.inductance_h),
                    ("dt_s", scene_dt),
                ):
                    push(name, "drive", port, value)
                for port, value in state.drive_inputs().items():
                    push(name, "drive", port, value)
            self.graph.step(float(scene_dt))
            readings = {}
            for name, state in self.placements.items():
                integral_v = pull(name, "integrator", "integral_next_v")
                effort_name = "force_n" if state.kind == "post" else "torque_nm"
                effort = pull(name, "drive", effort_name)
                state.current_a = state.current_from_effort(effort)
                state.integral_v = max(-2.5, min(2.5, integral_v))
                state.move(float(scene_dt), effort)
                readings[name] = state.readout(effort)
                readings[name].update({
                    "target_pot_fraction": (state.target - state.low) /
                                           (state.high - state.low),
                    "sense_pot_fraction": (state.position - state.low) /
                                          (state.high - state.low),
                    "supply_v": float(supply_v)})
            self.elapsed_s += float(scene_dt)
            for values in readings.values():
                values["time_s"] = self.elapsed_s
            return readings
        finally:
            for handle in reversed(owned):
                self.graph.destroy_tensor(handle)

    def close(self):
        self.graph.close()


StudioPostCircuitCanvas = StudioActuatorCanvas


__all__ = ["StudioPostCanvas", "StudioActuatorCanvas", "StudioPostCircuitCanvas",
           "TrackedPost", "TrackedGimbal", "TrackedGimbalJoint",
           "compile_component_row", "compile_pot_row", "compile_post_circuit",
           "load_post_circuit", "compile_actuator_circuit", "load_actuator_circuit"]
