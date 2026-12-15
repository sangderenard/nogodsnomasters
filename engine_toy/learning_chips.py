"""Compile and certify the AbstractTensor programs handled by the learning rack."""

from dataclasses import dataclass
from hashlib import sha256
import inspect
import json
from math import prod
from pathlib import Path
import re
from textwrap import dedent
from zipfile import ZipFile

import numpy as np


@dataclass(frozen=True)
class Port:
    name: str
    shape: tuple[int, ...]
    parameter: bool = False

    def __post_init__(self):
        if not self.name.isidentifier() or any(size < 1 for size in self.shape):
            raise ValueError(f"invalid tensor port {self.name!r} {self.shape}")

    def array(self, value):
        array = np.asarray(value)
        if array.dtype != np.float64 or array.shape != self.shape or not np.isfinite(array).all():
            raise ValueError(f"{self.name} requires finite float64 data of shape {self.shape}")
        return array


@dataclass(frozen=True)
class Network:
    """A notebook function and its fixed-shape tensor socket contract."""

    name: str
    forward: object
    ports: tuple[Port, ...]

    def __post_init__(self):
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", self.name):
            raise ValueError("network name must be usable as an LLVM symbol")
        names = {port.name for port in self.ports}
        if len(names) != len(self.ports) or "target" in names:
            raise ValueError("tensor ports must have unique names, with target reserved for loss")
        if not any(port.parameter for port in self.ports):
            raise ValueError("a network must declare a trainable parameter")
        if any(not port.shape for port in self.ports if port.parameter):
            raise ValueError("native Adam requires shaped parameter buffers")

    @property
    def source(self):
        return dedent(inspect.getsource(self.forward))

    def trace(self, name, *, target=None):
        from src.common.tensors.accelerator_backends.ssa_backend import (
            SSATensorOperations, SSATensorProgram,
        )

        program = SSATensorProgram(name)
        bindings = {
            port.name: SSATensorOperations.input(program, port.shape)
            for port in self.ports
        }
        prediction = self.forward(**bindings)
        if target is not None:
            bindings["target"] = SSATensorOperations.input(program, target.shape)
        return prediction, bindings

    def example(self, values):
        if values.keys() != {port.name for port in self.ports}:
            raise ValueError("example must supply every network port exactly once")
        return {port.name: port.array(values[port.name]) for port in self.ports}


def _eager(function, values):
    from src.common.tensors.abstraction import AbstractTensor
    from src.common.tensors.numpy_backend import NumPyTensorOperations

    bindings = {
        name: AbstractTensor.get_tensor(value, cls=NumPyTensorOperations)
        for name, value in values.items()
    }
    result = function(**bindings)
    if not isinstance(result, AbstractTensor):
        raise ValueError("a chip program must return an AbstractTensor")
    return np.asarray(result.numpy())


def _run(artifact, feeds):
    from src.compiler.ssa_llvm_backend import prepare_artifact_execution

    return prepare_artifact_execution(artifact, feeds).run().buffers


def _feeds(product, values):
    return {value_id: values[name] for name, value_id in product.input_value_ids.items()}


def _same(actual, expected):
    if actual.dtype != expected.dtype or actual.shape != expected.shape or not np.isfinite(actual).all():
        raise ValueError("native result disagrees with the reference tensor contract")
    np.testing.assert_allclose(actual, expected, rtol=2e-9, atol=2e-11, equal_nan=False)


@dataclass(frozen=True)
class ForwardChip:
    network: Network
    native: object
    source_path: Path
    output: Port
    examples: tuple
    binary_sha256: str

    def check_certificate(self):
        if (_digest(self.source_path) != self.native.source_sha256
                or _digest(self.native.artifact.library_path) != self.binary_sha256):
            raise ValueError("forward chip source or lowering changed after certification")


@dataclass(frozen=True)
class ReverseChip:
    forward: ForwardChip
    native: object
    binary_sha256: str

    def check_certificate(self):
        self.forward.check_certificate()
        if _digest(self.native.artifact.library_path) != self.binary_sha256:
            raise ValueError("reverse lowering changed after certification")


def _digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def assemble_forward(network, examples, directory):
    """The tensor assembler accepts the Python chip only after native parity."""
    from src.compiler.llvm_training_runtime import compile_native_graph_forward

    cases = tuple({key: value.copy() for key, value in network.example(case).items()}
                  for case in examples)
    if len(cases) < 2:
        raise ValueError("certification requires at least two reference cases")
    source = network.source
    identity = sha256((source + repr(network.ports)).encode("utf-8")).hexdigest()[:12]
    name = f"{network.name}_{identity}"
    output, bindings = network.trace(name)
    native = compile_native_graph_forward(output, bindings=bindings, source=source,
                                          name=name, directory=directory)
    for case in cases:
        reference = _eager(network.forward, case)
        result = _run(native.artifact, _feeds(native, case))[native.output_value_ids[0]]
        _same(result, reference)
    source_path = Path(directory) / f"{name}.py"
    source_path.write_bytes(source.encode("utf-8"))
    return ForwardChip(network, native, source_path, Port("prediction", reference.shape),
                       cases, _digest(native.artifact.library_path))


def invert_forward(forward, directory):
    """Adam-izer uses the same LLVM compiler for the ProcessGraph VJP chip."""
    from src.compiler.llvm_training_runtime import compile_native_graph_reverse

    forward.check_certificate()
    network = forward.network
    name = f"{forward.native.name}_vjp"
    prediction, bindings = network.trace(name)
    ids = {key: int(value.data.value.id) for key, value in bindings.items()}
    parameters = [port for port in network.ports if port.parameter]
    native = compile_native_graph_reverse(
        prediction, bindings=bindings, wrt_value_ids=[ids[port.name] for port in parameters],
        name=name, directory=directory,
    )
    output_id, = native.output_value_ids
    seed_id = native.seed_value_ids[output_id]
    rng = np.random.default_rng(0)
    for case in forward.examples:
        seed = np.asarray(rng.normal(size=forward.output.shape))
        values = _run(native.artifact, {**_feeds(native, case), seed_id: seed})
        for port in parameters:
            # A directional derivative certifies the VJP against the eager program.
            direction = rng.normal(size=port.shape)
            offset = 1e-5 * direction
            above = _eager(network.forward, {**case, port.name: case[port.name] + offset})
            below = _eager(network.forward, {**case, port.name: case[port.name] - offset})
            gradient = values[native.gradient_value_ids[ids[port.name]]]
            if gradient.shape != port.shape or not np.isfinite(gradient).all():
                raise ValueError(f"invalid gradient buffer for {port.name}")
            np.testing.assert_allclose(np.sum(gradient * direction),
                                       np.sum((above - below) * seed) / 2e-5,
                                       rtol=2e-5, atol=2e-7, equal_nan=False)
    return ReverseChip(forward, native, _digest(native.artifact.library_path))


def mse(prediction, target):
    from src.common.tensors.abstract_nn import MSELoss
    return MSELoss()(prediction, target)


@dataclass(frozen=True)
class LossCard:
    name: str
    evaluate: object


@dataclass(frozen=True)
class LossChip:
    card: LossCard
    native: object
    input_shape: tuple
    binary_sha256: str

    def check_certificate(self):
        source = dedent(inspect.getsource(self.card.evaluate))
        if (sha256(source.encode()).hexdigest() != self.native.source_sha256
                or _digest(self.native.artifact.library_path) != self.binary_sha256):
            raise ValueError("loss chip changed after certification")


@dataclass(frozen=True)
class AdamCard:
    learning_rate: float = .001
    beta1: float = .9
    beta2: float = .999
    epsilon: float = 1e-8
    accumulation: int = 1
    clipping: float | None = None

    def __post_init__(self):
        if not (np.isfinite(self.learning_rate) and self.learning_rate > 0
                and 0 <= self.beta1 < 1 and 0 <= self.beta2 < 1
                and np.isfinite(self.epsilon) and self.epsilon > 0
                and isinstance(self.accumulation, int) and 1 <= self.accumulation <= np.iinfo(np.int32).max
                and (self.clipping is None or np.isfinite(self.clipping) and self.clipping > 0)):
            raise ValueError("invalid Adam card parameters")


MSE = LossCard("mse", mse)


def compile_loss_card(card, examples, directory):
    """Burn the removable loss card with a fixed prediction and target ABI."""
    from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations, SSATensorProgram
    from src.compiler.llvm_training_runtime import compile_native_graph_forward

    cases = tuple(examples)
    if len(cases) < 2 or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", card.name):
        raise ValueError("a loss card needs a named entry and at least two reference cases")
    shape = np.shape(cases[0]["prediction"])
    ports = [Port(key, shape) for key in ("prediction", "target")]
    source = dedent(inspect.getsource(card.evaluate))
    key = sha256((source + repr(shape)).encode()).hexdigest()[:12]
    name = f"{card.name}_loss_{key}"
    program = SSATensorProgram(name)
    bindings = {port.name: SSATensorOperations.input(program, shape) for port in ports}
    loss = card.evaluate(**bindings)
    if tuple(loss.shape):
        raise ValueError("the learning carrier requires a scalar loss")
    native = compile_native_graph_forward(
        loss, bindings=bindings, source=source, name=name, directory=directory,
    )
    output, = native.output_value_ids
    for case in cases:
        values = {port.name: port.array(case[port.name]) for port in ports}
        reference = _eager(card.evaluate, values)
        _same(_run(native.artifact, _feeds(native, values))[output], reference)
    return LossChip(card, native, shape, _digest(native.artifact.library_path))


def dataset(path, ports):
    """Read one named minibatch per NPZ in a folder or ZIP, without extracting."""
    path = Path(path)
    ports = {port.name: port for port in ports}

    def read(stream):
        with np.load(stream, allow_pickle=False) as data:
            if set(data.files) != ports.keys():
                raise ValueError(f"dataset arrays must be {sorted(ports)}")
            return {key: port.array(data[key]) for key, port in ports.items()}

    if path.is_dir():
        for entry in sorted(path.glob("*.npz")):
            with entry.open("rb") as stream:
                yield read(stream)
    else:
        with ZipFile(path) as archive:
            for entry in sorted(archive.infolist(), key=lambda item: item.filename):
                if not entry.is_dir() and entry.filename.lower().endswith(".npz"):
                    with archive.open(entry) as stream:
                        yield read(stream)


def small_neuron_layer(x, weights, connections, bias):
    """One feed-forward layer with independently switchable synapses."""
    return (x @ (weights * connections) + bias).tanh()


def mutate_connection(connections, *, seed):
    """Produce a seeded one-edge mutation of a tiny explicitly mutable graph."""
    mask = np.asarray(connections)
    if (mask.dtype != np.float64 or mask.ndim != 2 or not 0 < mask.size <= 64
            or not np.isin(mask, (0, 1)).all()):
        raise ValueError("a mutable graph requires a float64 binary mask of 1 to 64 synapses")
    variant = mask.copy()
    selected = np.random.default_rng(seed).integers(variant.size)
    variant.flat[selected] = 1 - variant.flat[selected]
    return variant


@dataclass(frozen=True)
class TrainingChip:
    artifact: object
    columns: dict
    inputs: tuple
    inouts: tuple
    outputs: tuple
    steps_per_call: int
    optimizer: AdamCard
    forward: ForwardChip
    loss_chip: LossChip

    def controls(self, *, learning):
        card = self.optimizer
        return {
            "learning_steps": np.int32(self.steps_per_call if learning else 0),
            "learning_rate": np.float64(card.learning_rate),
            "beta1": np.float64(card.beta1),
            "beta2": np.float64(card.beta2),
            "epsilon": np.float64(card.epsilon),
        }

    def initial_optimizer_state(self):
        return {
            name: np.float64(1) if name in {"beta1_power", "beta2_power"}
            else np.int32(0) if name == "iteration"
            else np.zeros(self.artifact.buffer_shapes[self.artifact.buffer_order.index(self.columns[name])])
            for name in self.inouts if name in {"beta1_power", "beta2_power", "iteration"}
            or name.startswith(("first_moment_", "second_moment_"))
        }


def assemble_nn_chip(forward, reverse, loss_chip, optimizer, directory):
    """Compile the seated network, loss and optimizer as one native training motion."""
    from src.compiler.process_graph_autograd import (
        lower_training_motion_to_repository_ssa, obtain_graph_reverse,
    )
    from src.compiler.ssa_llvm_backend import (
        compile_artifact, emit_ssa_function_to_llvm, with_native_adam_loop,
    )

    if (not isinstance(forward, ForwardChip) or not isinstance(reverse, ReverseChip)
            or reverse.forward is not forward or not isinstance(loss_chip, LossChip)
            or not isinstance(optimizer, AdamCard)):
        raise ValueError("seat the matched forward and reverse chips, loss card, and Adam chip")
    reverse.check_certificate()
    loss_chip.check_certificate()
    if loss_chip.input_shape != forward.output.shape:
        raise ValueError("the loss socket does not match the network prediction tensor")
    network = forward.network
    revision = sha256((reverse.binary_sha256 + loss_chip.binary_sha256 + repr(optimizer)).encode()).hexdigest()[:12]
    name = f"{network.name}_nn_{revision}"
    target = Port("target", forward.output.shape)
    prediction, bindings = network.trace(name, target=target)
    loss = loss_chip.card.evaluate(prediction, bindings["target"])
    ids = {key: int(value.data.value.id) for key, value in bindings.items()}
    parameters = [port.name for port in network.ports if port.parameter]
    data_inputs = [key for key in bindings if key not in parameters]
    product = obtain_graph_reverse(loss, bindings=bindings, wrt=[ids[key] for key in parameters],
                                   packaging="combined", unit_output_seed=True)
    motion = lower_training_motion_to_repository_ssa(
        product.motion, function_name=f"{name}_motion",
        observed_outputs={"prediction": int(prediction.data.value.id)},
    )
    if motion.shortfalls:
        raise ValueError(f"training motion is incomplete: {motion.shortfalls!r}")
    emitted = emit_ssa_function_to_llvm(motion.module, motion.function_name)
    pairs = [(ids[key], product.motion.gradient_value_ids[ids[key]]) for key in parameters]
    count = optimizer.accumulation
    wrapped = with_native_adam_loop(
        emitted, parameter_gradient_pairs=pairs,
        cycled_value_ids=tuple(ids[key] for key in data_inputs) + (motion.outputs["loss_0"],),
        cycle_length=count, gradient_accumulation_steps=count,
        max_global_gradient_norm=optimizer.clipping, entry_name=name,
    )
    artifact = compile_artifact(wrapped, directory=directory)
    state = artifact.optimizer_state_value_ids
    controls = {"learning_steps": state["steps"]}
    controls.update({key: state[key] for key in ("learning_rate", "beta1", "beta2", "epsilon")})
    persistent = {key: ids[key] for key in parameters}
    persistent.update({key: state[key] for key in ("beta1_power", "beta2_power", "iteration")})
    for moment in ("first_moment", "second_moment"):
        persistent.update({f"{moment}_{key}": state[moment][ids[key]] for key in parameters})
    outputs = {
        "prediction": motion.outputs["prediction"], "loss": motion.outputs["loss_0"],
        "gradient_norm": state["gradient_norm"],
        "clipped_gradient_norm": state["clipped_gradient_norm"],
    }
    inputs = {key: ids[key] for key in data_inputs} | controls
    if len(inputs | persistent | outputs) != len(inputs) + len(persistent) + len(outputs):
        raise ValueError("network port names collide with fixed Nodus training columns")
    return TrainingChip(artifact, inputs | persistent | outputs, tuple(inputs),
                        tuple(persistent), tuple(outputs), count, optimizer, forward, loss_chip)


def publish_nodus_chip(training, directory, *, nodus_root, turing_root):
    """Join the certified inference and LLVM training motions in a Nodus table."""
    import subprocess
    import sys

    import importlib.util

    compiler_path = Path(nodus_root) / "tools" / "compile_row_table.py"
    compiler_spec = importlib.util.spec_from_file_location("compile_row_table", compiler_path)
    compiler = importlib.util.module_from_spec(compiler_spec)
    sys.modules[compiler_spec.name] = compiler
    compiler_spec.loader.exec_module(compiler)

    from src.compiler.ssa_llvm_backend import emit_ssa_function_to_llvm
    from src.transmogrifier.ssa import BasicBlock, Function, IRModule, Instr, SSAValue

    products = Path(directory).resolve()
    fields = {"learning": {"name": "learning", "dtype": "f64", "shape": []}}

    def product(artifact, columns, source, *, scratch_prefix):
        if artifact.extent_order:
            raise ValueError("the Nodus training carrier requires fixed buffer extents")
        name = artifact.name
        root = products / name
        backend = root / "backend"
        backend.mkdir(parents=True, exist_ok=True)
        names = {value_id: column for column, value_id in columns.items()}
        row_fields = []
        for value_id, shape, dtype in zip(artifact.buffer_order, artifact.buffer_shapes,
                                          artifact.buffer_dtypes, strict=True):
            column = names.get(value_id, f"{scratch_prefix}_{value_id}")
            storage = {"double": "f64", "i32": "i32"}.get(dtype)
            if storage is None:
                raise ValueError(f"unsupported Nodus training buffer dtype {dtype!r}")
            field = {"name": column, "dtype": storage, "shape": list(shape or ())}
            if fields.setdefault(column, field) != field:
                raise ValueError(f"Nodus field {column!r} has inconsistent tensor storage")
            row_fields.append(compiler.Value(column, storage, tuple(field["shape"]), "OUTPUT"))
        (root / "authored-source.py").write_text(source, encoding="utf-8", newline="\n")
        (backend / f"{name}.ll").write_text(artifact.llvm_ir, encoding="utf-8", newline="\n")
        (backend / f"{name}.nodus_buffer_abi.txt").write_text(
            compiler.object_descriptor_text(name, row_fields), encoding="utf-8", newline="\n")
        return name

    forward = training.forward
    loss_card = training.loss_chip.card
    forward.check_certificate()
    training.loss_chip.check_certificate()
    prediction, = forward.native.output_value_ids
    forward_columns = {port.name if port.parameter else f"inference_{port.name}":
                       forward.native.input_value_ids[port.name] for port in forward.network.ports}
    forward_columns["prediction"] = prediction
    inference = product(forward.native.artifact, forward_columns, forward.network.source,
                        scratch_prefix="inference_buffer")
    training_program = product(training.artifact, training.columns,
                               forward.network.source + "\n" + dedent(inspect.getsource(loss_card.evaluate)),
                               scratch_prefix="training_buffer")
    # The DIP setting is a fabrication-time constant. Its exact i32 storage
    # matches the native Adam ABI; the separate learning socket is an F64 level.
    activation_name = f"{training.artifact.name}_gate"
    count = SSAValue(0, "int32")
    block = BasicBlock("entry", [
        Instr("Const", [], count, attributes={"value": training.steps_per_call}),
        Instr("Ret", [count], None),
    ])
    module = IRModule({activation_name: Function(activation_name, [], {"entry": block})})
    activation = emit_ssa_function_to_llvm(module, activation_name)
    if activation.shortfalls:
        raise ValueError(f"accumulation constant did not lower: {activation.shortfalls!r}")
    activation_source = f"def accumulation_steps():\n    return {training.steps_per_call}\n"
    activation_row = product(activation, {"learning_steps": count.id}, activation_source,
                             scratch_prefix="activation_buffer")
    table = f"{training.artifact.name}_cell"
    spec = {
        "table": table, "products_root": str(products), "module_library_root": str(products),
        "turing_root": str(Path(turing_root).resolve()), "fields": list(fields.values()),
        "rows": [{"flow": "if", "condition": "learning"}, {"product": activation_row},
                 {"product": training_program},
                 {"flow": "else"}, {"product": inference}, {"flow": "end"}],
    }
    path = products / f"{table}.table.json"
    path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    # The installed Nodus compiler owns linkage, descriptor, adoption receipt and provenance.
    command = [sys.executable, "-B", str(compiler_path), str(path)]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    built = json.loads(result.stdout.splitlines()[-1])
    _write_machine_table(built, table, fields, training, forward_columns)
    return built


def _write_machine_table(product, table, fields, training, inference):
    """Wire the compiled object to standard Nodus field feed rows and FIFOs."""
    root = Path(product["product_dir"])
    storage = {"f64": "float64", "i32": "int32"}
    class_path = root / f"{table}.table-class.txt"
    declaration = ["nodus.table-class.v1", f"class {table}"]
    declaration.extend(f"field {name} {storage[field['dtype']]} {prod(field['shape'])}"
                       for name, field in fields.items())
    class_path.write_text("\n".join(declaration) + "\n", encoding="utf-8")
    table_path = root / f"{table}.machine-table.txt"
    controls = training.controls(learning=True)
    controls.pop("learning_steps")
    lines = [
        "nodus.machine-table.v1", f"machine {table}", "frame 1", "rate 60",
        f"class ./{class_path.name}", f"tool nn_chip ./{Path(product['receipt']).name}",
        "input learning learning", "output prediction prediction",
    ]
    lines.extend(f"input {name} {name}" for name in inference if name.startswith("inference_"))
    lines.extend(f"input training_{key} {key}" for key in training.inputs if key not in {
        "learning_steps", "learning_rate", "beta1", "beta2", "epsilon",
    })
    for port in training.forward.network.ports:
        if port.parameter:
            lines.append(f"output weight_updates.{port.name} {port.name}")
            # Build a usable default machine from the notebook's reference weights.
            weights = training.forward.examples[0][port.name]
            lines.append(f"values {port.name} " + " ".join(str(float(item)) for item in weights.flat))
    controls.update({"beta1_power": 1., "beta2_power": 1.})
    lines.extend(f"value {name} {float(value)}" for name, value in controls.items())
    table_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    product["machine_table"] = str(table_path)
    product["table_class"] = str(class_path)



def linear(x, weight, bias):
    from src.common.tensors.abstract_nn import Linear
    layer = Linear(3, 2, like=x, init="xavier")
    layer.W, layer.b = weight, bias
    return layer.forward(x)


def reference_product(directory, nodus_root, turing_root):
    """Certify and burn the four products supplied loose with the lab rack."""
    ports = (Port("x", (2, 3)), Port("weight", (3, 2), True), Port("bias", (1, 2), True))
    rng = np.random.default_rng(29)
    cases = [{port.name: rng.normal(size=port.shape) for port in ports} for _ in range(2)]
    chip = assemble_forward(Network("linear", linear, ports), cases, directory)
    reverse = invert_forward(chip, directory)
    loss = compile_loss_card(MSE, (
        {"prediction": _eager(linear, case), "target": rng.normal(size=chip.output.shape)}
        for case in cases), directory)
    from learning_rack import burn_nn_chip
    return burn_nn_chip(chip, reverse, loss, AdamCard(accumulation=2, clipping=.25), directory,
                        nodus_root=nodus_root, turing_root=turing_root)


def drive_batches(drive):
    """Read pairs of minibatches from the server drive. A supplied archive takes precedence."""
    from itertools import islice
    root = Path(drive) / "datasets"
    archive = root / "learning.zip"
    folder = root / "learning"
    if not archive.exists() and not folder.exists():
        folder.mkdir(parents=True)
        for i in range(2):
            x = np.arange(6, dtype=np.float64).reshape(2, 3) / 6 + i
            with (folder / f"example-{i}.npz").open("xb") as stream:
                np.savez(stream, x=x, target=x[:, :2].copy())
    batches = dataset(archive if archive.is_file() else folder,
                      (Port("x", (2, 3)), Port("target", (2, 2))))
    while pair := list(islice(batches, 2)):
        if len(pair) != 2:
            raise ValueError("Learning needs pairs of minibatches")
        values = [float(v) for key in ("x", "target") for batch in pair for v in batch[key].flat]
        if not np.isfinite(values).all():
            raise ValueError("Nonfinite learning batch")
        # Twenty doubles fit the 384-byte stock reply without decimal truncation.
        yield "OK " + np.asarray(values, dtype=">f8").tobytes().hex()
