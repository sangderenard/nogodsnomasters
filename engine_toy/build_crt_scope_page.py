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

import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


# Every stage but the recurrences over samples (each sample's state feeds the
# next: the drive boards' and the supply's, modular_assembly.recurrences) is
# also built as a batch core: the beam stages over one frame's samples, the
# texel law over chunks of (landing, texel) rows, the phosphor over chunks of
# texels (crt_screen.BATCH_ROWS).
from crt_screen import BATCH_ROWS  # noqa: E402


def compile_stage(module_name, stage, *, rows, recurrence, batch_rows, out, name=None):
    """Compile one law stage to Wasm under `out`/stages (turing
    `machine_law_wasm.compile_law_wasm`, from the module's equations). `name`
    is the files' stem (the stage's name when omitted)."""
    import importlib

    from src.compiler.machine_law_wasm import compile_law_wasm

    entry = compile_law_wasm(importlib.import_module(module_name).stage_laws()[stage], name or stage,
                             rows=rows, recurrence=recurrence, batch_rows=batch_rows, out=out,
                             name=stage)
    entry["law"] = f"engine_toy/{module_name}.py"
    return entry


def main(turing_root, out, revision, product="lab_scope"):
    sys.path[:0] = [str(HERE), str(turing_root)]

    import crt_scope_panel as panel
    import modular_assembly as modular
    import oscilloscope_parts
    from src.compiler.wasm_core_product import shell_source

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
        stages.append(compile_stage(
            module_name, stage, rows=ROWS[(module_name, stage)], recurrence=stage in SEQUENTIAL,
            batch_rows=BATCH_ROWS.get(stage, panel.SAMPLES if stage not in SEQUENTIAL else None),
            out=out))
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
