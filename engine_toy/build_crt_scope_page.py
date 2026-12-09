"""Bake the CRT oscilloscope's law stages into the web page's WebAssembly.

Each stage of `crt_scope_law.STAGES` goes through the Turing compiler's
symbolic entry (`compile_symbolic_program`) and its scalar Wasm emitter
under the deploy contract, with the `continuous` solver: exp and log as the
one-limb signal cores, sin and cos as the reduced-argument series, so the
modules carry no lookup tables.

Writes, under the version folder:
  stages/<stage>.wasm   one module per stage, export = the stage's entry
  stages.json           stage order, input/output names and byte offsets,
                        sha256 of every module, the compiler revision
  panel.json            the launcher's PARAMS, CONTROLS and frame constants
  index.html, scope_core.js, worker.js, audio_worklet.js
                        the page, copied from crt_scope_web/

usage: python build_crt_scope_page.py <turing root> <version folder> <turing revision>
The Turing root goes on sys.path; the revision is recorded, not checked.
"""

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


# Stages the draw worker runs over many rows at once, as
# turing.wasm-law-batch.v1 kernels: (rows per call, arguments shared by a call).
BATCHES = {
    "crt_texel": (1 << 17, ("texel_area",)),
    "crt_phosphor": (1 << 15, ("aging_coefficient", "bimolecular_rate", "center_count",
                               "excitation_energy", "fast_lifetime", "initial_efficiency",
                               "trap_branching")),
}


def stage_producer(stage):
    """A module-authored producer: compile_symbolic_program digests its source."""

    import crt_scope_law as law

    def produce():
        return law.stage_laws()[stage], {}

    produce.__name__ = produce.__qualname__ = f"crt_stage_{stage}"
    return produce


def main(turing_root, out, revision):
    sys.path[:0] = [str(HERE), str(turing_root)]
    import crt_scope_law as law
    import crt_scope_panel as panel
    from src.compiler.symbolic_equation_compiler import compile_symbolic_program
    from src.compiler.ssa_wasm_backend import emit_ssa_function_to_wasm
    from src.compiler.work_contract import PRESETS, scoped_work_contract
    from src.compiler.wasm_law_batch import build_wasm_law_batch

    out = Path(out)
    (out / "stages").mkdir(parents=True, exist_ok=True)
    stages = []
    for stage, outputs in law.STAGES:
        started = time.time()
        # The law's identity pass (reduce_constant_exponent_pow) reads the
        # active contract: compile under the same deploy contract the Wasm is
        # emitted with, or square roots and half-integer powers stay pow cores.
        with scoped_work_contract(PRESETS["deploy"]):
            compiled = compile_symbolic_program(
                stage_producer(stage), name=stage, dtype="float64", key_sources=(law,),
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
            "file": f"stages/{stage}.wasm",
            "entry": artifact.name,
            "inputs": [[n, o] for n, o in zip(artifact.input_names, artifact.input_offsets)],
            "outputs": [[n, o] for n, o in zip(artifact.output_names, artifact.output_offsets)],
            "bytes": len(artifact.binary),
            "sha256": hashlib.sha256(artifact.binary).hexdigest(),
        })
        print(f"{stage}: {len(artifact.binary)} B in {time.time() - started:.1f}s", flush=True)
        if stage in BATCHES:   # the draw's hot loops: one Wasm call per pass
            capacity, shared = BATCHES[stage]
            with scoped_work_contract(PRESETS["deploy"]):
                binary, manifest = build_wasm_law_batch(
                    compiled.module, compiled.function.name, capacity=capacity, shared=shared)
            (out / "stages" / f"{stage}.batch.wasm").write_bytes(binary)
            (out / "stages" / f"{stage}.batch.json").write_text(json.dumps(manifest, indent=1))
            stages[-1]["batch"] = f"stages/{stage}.batch.json"
            print(f"{stage} batch: {len(binary)} B, {capacity} rows", flush=True)
    (out / "stages.json").write_text(json.dumps({
        "schema": "crt-scope-stage-chain-v1",
        "law": "engine_toy/crt_scope_law.py",
        "compiler": {"repository": "turing", "revision": revision,
                     "entry": "compile_symbolic_program -> emit_ssa_function_to_wasm",
                     "work_contract": "deploy", "trig_solver": "continuous"},
        "stages": stages,
    }, indent=1))
    for page_file in (HERE / "crt_scope_web").iterdir():
        shutil.copyfile(page_file, out / page_file.name)
    # The host for turing.wasm-law-batch.v1 kernels, as the compiler ships it.
    shutil.copyfile(Path(turing_root) / "examples" / "meowdoku" / "web" / "turing-wasm-law-batch.js",
                    out / "turing-wasm-law-batch.js")
    (out / "panel.json").write_text(json.dumps({
        "samples": panel.SAMPLES, "grid": panel.GRID, "span": panel.SPAN, "texel": panel.TEXEL,
        "params": panel.PARAMS,
        "controls": [list(row) for row in panel.CONTROLS],
    }, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
