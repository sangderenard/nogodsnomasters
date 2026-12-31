"""Native AbstractTensor laws for the two linear chips on the UPS board set."""

import re
from pathlib import Path

from ups_circuit import LINE_HZ, R_OFF


def circuit_inputs(bank):
    """The fitted component settings and the columns driven by other boards."""
    bridge = next(part for part in bank.components if part.kind == "BRIDGE")
    ac = {"wiring": .15, "bond": .5, f"{bridge.ref}.rds": bridge.value,
          f"{bridge.ref}.float": R_OFF}
    dc = {"BT1.r": bank.pack_r}
    for part in bank.components:
        if part.kind in ("R", "L", "C"):
            (ac if part.side == "ac" else dc)[part.ref] = part.value
        elif part.kind == "MOV":
            ac[part.ref] = R_OFF
        elif part.kind == "T" and part.ref != "T1":
            ac[part.ref] = part.value
    return ac, dc


def circuit_matrix(network, omega, fixed, *, phasor):
    """The fitted network's real MNA system and component column names."""
    import sympy as sp

    n = network.size()
    size = n * (2 if phasor else 1)
    a = sp.zeros(size)
    b = sp.zeros(size, 1)
    columns = {}
    values = {}
    for kind, name, _ in network.elements:
        if name in fixed:
            values[name] = sp.Float(fixed[name])
            continue
        stem = "component_" + re.sub(r"[^a-zA-Z0-9_]", "_", name)
        real = sp.Symbol(f"{stem}_re", real=True)
        imag = sp.Symbol(f"{stem}_im", real=True) if phasor and kind == "Z" else sp.S.Zero
        columns[name] = (real.name, imag.name if imag else None)
        values[name] = real + sp.I * imag

    def matrix(row, col, value):
        real, imag = sp.sympify(value).as_real_imag()
        a[row, col] += real
        if phasor:
            a[row, col + n] -= imag
            a[row + n, col] += imag
            a[row + n, col + n] += real

    def rhs(row, value):
        real, imag = sp.sympify(value).as_real_imag()
        b[row] += real
        if phasor:
            b[row + n] += imag

    network.stamp_into(values, omega, matrix, rhs, imaginary=sp.I)
    return a, b, columns


def _compile_network(name, network, omega, fixed, probes, directory):
    """Compile the stamps and Turing's retained-loop AbstractTensor solve together."""
    import sympy as sp
    from src.common.tensors.linalg_kernels import SOLVE_SOURCE

    phasor = omega > 0.
    a, b, columns = circuit_matrix(network, omega, fixed, phasor=phasor)
    inputs = sorted(a.free_symbols | b.free_symbols, key=lambda symbol: symbol.name)
    expressions = {symbol: sp.IndexedBase("components")[idx] for idx, symbol in enumerate(inputs)}
    size = a.rows
    buffers = {"matrix": size * size, "rhs": size, "current_row": size, "pivot_row_values": size,
               "current_rhs": size, "pivot_rhs": size, "pivot_rows": size * size,
               "pivot_magnitudes": size * size, "components": len(inputs)}
    stamps = [f"def solve({', '.join(buffers)}):",
              f"    for k in range({size * size}):", "        matrix[k] = 0.0",
              f"    for k in range({size}):", "        rhs[k] = 0.0"]
    for buffer, entries in (("matrix", a), ("rhs", b)):
        stamps += [f"    {buffer}[{i}] = {sp.sstr(value.xreplace(expressions))}"
                   for i, value in enumerate(entries) if value != 0]
    solve = SOLVE_SOURCE.splitlines()[2:]
    source = "\n".join((*stamps, *solve)).replace("__BATCH__", "1").replace("__N__", str(size))
    product = compile_buffers(name, "solve", source, buffers, directory)
    nodes = network.nodes[1:]
    extras = network.extras()
    indexes = {probe: len(nodes) + extras.index("line") if probe == "line_current" else nodes.index(probe)
               for probe in probes}
    return {**product, "inputs": [symbol.name for symbol in inputs], "columns": columns,
            "probes": indexes, "imaginary_offset": network.size() if phasor else 0}


def compile_buffers(name, entry, source, buffers, directory):
    """Publish a fitted chip using Turing's existing float64 span ABI."""
    from src.compiler.extraction_contract import ExtractionContract
    from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
    from src.compiler.ssa_llvm_backend import compile_artifact, emit_ssa_function_to_llvm

    root = Path(__file__).resolve().parents[1] / "turing"
    contract = ExtractionContract(root / "extraction_contracts/program_extraction.yaml").with_program_abi({
        "records": {}, "bindings": [], "values": [
            {"function": entry, "parameter": buffer, "storage": "span", "dtype": "float64",
             "rank": 1, "shape": [extent], "python_type": "src.common.tensors.abstraction.AbstractTensor"}
            for buffer, extent in buffers.items()
        ],
    })
    module, _, _ = lower_ast_source_to_ssa(source, entry, name=name, extraction_contract=contract)
    function = f"{name}__{entry}"
    artifact = emit_ssa_function_to_llvm(module, function, entry_name=name)
    if artifact.shortfalls:
        raise RuntimeError(f"{name}: {artifact.shortfalls!r}")
    artifact = compile_artifact(artifact, directory=directory)
    parameters = {int(value): str(param) for param, value in module.functions[function].metadata["parameter_names"]}
    if artifact.extent_order or any(dtype != "double" for dtype in artifact.buffer_dtypes):
        raise RuntimeError(f"{name}: the fitted board requires fixed float64 spans")
    return {"library": Path(artifact.library_path).name, "entry": artifact.name,
            "buffers": [[parameters[value], int(shape[0])]
                        for value, shape in zip(artifact.buffer_order, artifact.buffer_shapes, strict=True)]}


def compile_chips(bank, directory):
    """Produce the native AC and DC simulation chips and their ordered columns."""
    import math
    directory = Path(directory)
    ac_fixed, dc_fixed = circuit_inputs(bank)
    chips = {}
    for name, network, omega, fixed, probes in (
        ("ac", bank.ac, 2 * math.pi * LINE_HZ, ac_fixed, ("out", "filt", "inlet", "line_current")),
        ("dc", bank.dc, 0., dc_fixed, ("bus", "cells_int", "cells")),
    ):
        if name == "dc" and "BT2" in bank.ref:
            probes = (*probes, "bus_int")
        chips[name] = _compile_network(f"ups_{name}_circuit", network, omega, fixed, probes, directory)
    return chips


class CircuitChip:
    """Bind the compiled buffer ABI to the UPS's component columns."""

    def __init__(self, directory, chip):
        import ctypes

        self.chip = chip
        self.library = ctypes.CDLL(str(Path(directory) / chip["library"]))
        self.run = getattr(self.library, chip["entry"])
        self.run.restype = None
        self.run.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
        self.buffers = {name: (ctypes.c_double * size)() for name, size in chip["buffers"]}
        self.arguments = (ctypes.c_void_p * len(self.buffers))(
            *(ctypes.addressof(buffer) for buffer in self.buffers.values()))
        indexes = {name: i for i, name in enumerate(chip["inputs"])}
        self.wires = [(name, indexes[real], indexes[imag] if imag else None)
                      for name, (real, imag) in chip["columns"].items() if real in indexes]

    def __call__(self, values, _omega):
        components = self.buffers["components"]
        for name, real, imag in self.wires:
            value = values[name]
            components[real] = value.real
            if imag is not None:
                components[imag] = value.imag
        self.run(self.arguments, None)
        rhs = self.buffers["rhs"]
        offset = self.chip["imaginary_offset"]
        probes = {name: complex(rhs[idx], rhs[idx + offset] if offset else 0.)
                  for name, idx in self.chip["probes"].items()}
        return probes, {"line": probes.pop("line_current")} if offset else {}
