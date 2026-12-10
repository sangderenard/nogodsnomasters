"""Bake a CRT product's law stages into the web page's WebAssembly.

Each stage of the product's chain (`modular_assembly.law_chain` over the
modules installed in it, `oscilloscope_parts.crt_machine`) goes through the Turing compiler's
symbolic entry (`compile_symbolic_program`) and its scalar Wasm emitter
under the deploy contract, with the `continuous` solver: exp and log as the
one-limb signal cores, sin and cos as the reduced-argument series, so the
modules carry no lookup tables.

Writes, under the version folder:
  stages/<stage>.wasm   one module per stage, export = the stage's entry
  stages.json           stage order, input/output names and byte offsets,
                        sha256 of every module, the compiler revision
  panel.json            the product, its PARAMS, its CONTROLS and frame constants
  index.html, scope_core.js, worker.js, audio_worklet.js
                        the page, copied from crt_scope_web/

usage: python build_crt_scope_page.py <turing root> <version folder> <turing revision> [product]
The Turing root goes on sys.path; the revision is recorded, not checked.
"""

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


# Every stage but the recurrences over samples (each sample's state feeds the
# next: the drive boards' and the supply's, modular_assembly.recurrences) is
# also built as a batch core: the beam stages over one frame's samples, the
# texel law over chunks of (landing, texel) rows, the phosphor over chunks of
# texels.


# A batch core runs all its rows every call, and the column-at-a-time batch
# lane streams every operation through memory: 1024 texel rows keep the
# columns in cache and waste at most 1023 rows a pass. Measured 2026-12-09
# against 16384 rows, same output to the bit: 588 -> 488 ns a row, and the
# sweep frame's deposit 20 -> 10 ms (its last call was mostly padding).
BATCH_ROWS = {"crt_texel": 1024, "crt_phosphor": 4096}


def _law_return(source, name):
    import ast
    function = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == name)
    returned = next(node for node in ast.walk(function) if isinstance(node, ast.Return)).value
    return function, (returned.elts if isinstance(returned, ast.Tuple) else [returned])


def returned_names(source, name):
    """The temporaries the AbstractTensor source returns, in output order."""
    import ast
    return [node.id if isinstance(node, ast.Name) else None for node in _law_return(source, name)[1]]


def literal_outputs(source, name, returned, outputs):
    """Outputs the law reduces to a literal: they have no value id."""
    import ast
    function, _ = _law_return(source, name)
    literals = {node.targets[0].id: float(node.value.value) for node in function.body
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant)
                and type(node.value.value) in (int, float)}
    return {o: literals[t] for t, o in zip(returned, outputs) if t in literals}


def stage_producer(module, stage):
    """A module-authored producer: compile_symbolic_program digests its source."""

    import importlib

    law = importlib.import_module(module)

    def produce():
        return law.stage_laws()[stage], {}

    produce.__name__ = produce.__qualname__ = f"crt_stage_{stage}"
    return produce


def main(turing_root, out, revision, product="lab_scope"):
    sys.path[:0] = [str(HERE), str(turing_root)]
    import importlib

    import crt_law_kit
    import crt_scope_panel as panel
    import modular_assembly as modular
    import oscilloscope_parts
    from src.compiler.symbolic_equation_compiler import compile_symbolic_program
    from src.compiler.ssa_wasm_backend import emit_ssa_function_to_wasm
    from src.compiler.work_contract import PRESETS, scoped_work_contract
    from src.common.tensors import AbstractTensor
    from src.common.tensors.accelerator_backends.c_backend_llvm_ssa import (
        c_backend_repository_ssa_reference,
    )
    from src.common.tensors.extended_precision import Precision
    from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
    from src.compiler.ir_identities import two_product_flavor_scope
    from src.compiler.native_law_kernels import batch_contract
    from src.compiler.ssa_wasm_backend import emit_ssa_module_to_wasm_core
    from src.compiler.vehicle_python_compilation import symbolic_abstract_tensor_source
    from src.compiler.wasm_core_product import core_contract, shell_source

    out = Path(out)
    (out / "stages").mkdir(parents=True, exist_ok=True)
    stages = []
    doc = oscilloscope_parts.crt_machine(product).build_graph()
    chain = modular.law_chain(doc)
    SEQUENTIAL = {stage for _module, stage in modular.recurrences(doc)}
    ROWS = modular.law_rows(doc)
    modules, _columns = oscilloscope_parts.product_modules(product)
    controls = (*modular.controls_of([m for _n, m, _b, _h in modules]),
                *oscilloscope_parts.DISPLAY_CONTROLS)
    for module_name, stage in chain:
        started = time.time()
        law = importlib.import_module(module_name)
        # The law's identity pass (reduce_constant_exponent_pow) reads the
        # active contract: compile under the same deploy contract the Wasm is
        # emitted with, or square roots and half-integer powers stay pow cores.
        with scoped_work_contract(PRESETS["deploy"]):
            compiled = compile_symbolic_program(
                stage_producer(module_name, stage), name=stage, dtype="float64",
                key_sources=(law, crt_law_kit),
            )
        artifact = emit_ssa_function_to_wasm(
            compiled.module, compiled.function.name,
            work_contract="deploy", trig_solver="continuous",
        )
        if not artifact.complete:
            raise SystemExit(f"{stage}: {[s.reason for s in artifact.shortfalls]}")
        (out / "stages" / f"{stage}.wasm").write_bytes(artifact.binary)
        stages.append({
            "stage": stage,
            "law": f"engine_toy/{module_name}.py",
            # what one row is (a beam sample, a texel), and whether the rows
            # must run one after another (the stage keeps state)
            "rows": ROWS[(module_name, stage)],
            "recurrence": stage in SEQUENTIAL,
            "file": f"stages/{stage}.wasm",
            "entry": artifact.name,
            "inputs": [[n, o] for n, o in zip(artifact.input_names, artifact.input_offsets)],
            "outputs": [[n, o] for n, o in zip(artifact.output_names, artifact.output_offsets)],
            "bytes": len(artifact.binary),
            "sha256": hashlib.sha256(artifact.binary).hexdigest(),
        })
        print(f"{stage}: {len(artifact.binary)} B in {time.time() - started:.1f}s", flush=True)
        rows = BATCH_ROWS.get(stage, panel.SAMPLES if stage not in SEQUENTIAL else None)
        if rows:
            # The same law as an AbstractTensor program over batch columns,
            # lowered whole by the source compiler under a batch contract
            # (the native law pieces' route), emitted as one Wasm core.
            started = time.time()
            name = compiled.function.name
            # Deploy routes the law's transcendentals to the signal cores
            # (owner, 2026-12-09); Wasm has no single-rounding fma, so a
            # Wasm build lowers them with the split two_product, as the
            # scalar Wasm lane's cores do (owner: chosen in the Wasm builders).
            with scoped_work_contract(PRESETS["deploy"]), two_product_flavor_scope("split"):
                source = symbolic_abstract_tensor_source(compiled, name)
                module, _lowered, exports = lower_ast_source_to_ssa(
                    source, name,
                    python_bindings={"AbstractTensor": AbstractTensor, "Precision": Precision},
                    tensor_ssa_reference=c_backend_repository_ssa_reference(),
                    name=name, runtime_closure_only=True, progress_bars=False,
                    extraction_contract=batch_contract(
                        name, tuple(compiled.function.metadata["argument_names"]), rows),
                )
                core = emit_ssa_module_to_wasm_core(module, exports[0], entry_name=exports[0])
            if not core.complete:
                raise SystemExit(f"{stage} batch: {[s.reason for s in core.shortfalls]}")
            contract = core_contract(core, module, exports[0])
            # The source returns compiler temporaries; name them by position.
            named = dict(module.functions[exports[0]].metadata.get("named_outputs") or ())
            returned = returned_names(source, name)
            law_outputs = tuple(compiled.function.metadata["output_names"])
            ids = {int(named[t]): o for t, o in zip(returned, law_outputs) if t in named}
            contract["outputs"] = []
            for parameter in contract["parameters"]:
                if parameter["role"] == "output":
                    parameter["name"] = ids[int(parameter["value_id"])]
                    contract["outputs"].append(parameter["name"])
            contract["constant_outputs"] = literal_outputs(source, name, returned, law_outputs)
            # An output the law passes through from an input is read from that
            # input's column (core_contract's aliased_outputs).
            arguments = tuple(compiled.function.metadata["argument_names"])
            contract["aliases"] = {o: t for t, o in zip(returned, law_outputs) if t in arguments}
            if sorted(contract["aliases"].values()) != sorted(
                    a["input"] for a in contract.get("aliased_outputs", ())):
                raise SystemExit(f"{stage} batch: pass-through outputs {contract['aliases']} "
                                 f"disagree with the core's {contract.get('aliased_outputs')}")
            contract["rows"] = rows
            (out / "stages" / f"{stage}.batch.wasm").write_bytes(core.binary)
            (out / "stages" / f"{stage}.batch.abi.json").write_text(json.dumps(contract, indent=1))
            stages[-1]["batch"] = {"module": f"stages/{stage}.batch.wasm",
                                   "abi": f"stages/{stage}.batch.abi.json", "rows": rows,
                                   "bytes": len(core.binary),
                                   "sha256": hashlib.sha256(core.binary).hexdigest()}
            print(f"{stage} batch: {len(core.binary)} B, {rows} rows, "
                  f"{contract['reserved_bytes']} B reserved, {time.time() - started:.1f}s", flush=True)
    (out / "stages.json").write_text(json.dumps({
        "schema": "crt-scope-stage-chain-v1",
        "product": product,
        "modules": {name: m.identity for name, m, _b, _h in modules},
        "compiler": {"repository": "turing", "revision": revision,
                     "entry": "compile_symbolic_program -> emit_ssa_function_to_wasm",
                     "work_contract": "deploy", "trig_solver": "continuous"},
        "stages": stages,
    }, indent=1))
    for page_file in (HERE / "crt_scope_web").iterdir():
        shutil.copyfile(page_file, out / page_file.name)
    # The page-shell binding for turing.wasm-core-abi.v1, as the compiler ships it.
    (out / "turing-wasm-shell.js").write_text(shell_source(), encoding="utf-8")
    (out / "panel.json").write_text(json.dumps({
        "samples": panel.SAMPLES, "grid": panel.GRID, "span": panel.SPAN, "texel": panel.TEXEL,
        "product": product, "params": panel.PARAMS,
        "controls": [list(row) for row in panel.CONTROLS
                     if row[0] in controls],
    }, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
