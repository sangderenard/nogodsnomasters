"""Build the two-curvature correction as one float64 AbstractTensor WebAssembly stage."""
from pathlib import Path


def equations():
    from src.common.tensors.symbolic_linalg import linear_solve
    import sympy as sp
    aa,ab,bb,ra,rb = sp.symbols("aa ab bb ra rb")
    # The lens designer supplies its damped normal matrix and negative gradient.
    delta = linear_solve([[aa,ab],[ab,bb]],[ra,rb])
    return tuple(sp.Eq(sp.Symbol(name),v,evaluate=False) for name,v in zip(("front","back"),delta))


def build(out):
    from src.compiler.machine_law_wasm import compile_law_wasm
    from src.compiler.wasm_core_product import shell_source
    root = Path(out)
    entry = compile_law_wasm(equations(),"diagram_curvature",rows="lens",recurrence=False,batch_rows=1,out=root)
    (root/"stages"/"turing-wasm-shell.js").write_text(shell_source(),encoding="utf-8")
    return entry


if __name__=="__main__":
    import sys
    print(build(sys.argv[1]))
