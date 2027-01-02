"""Build float64 AbstractTensor correction stages for a singlet or the entire reducer."""
from pathlib import Path


def equations(train=False):
    from src.common.tensors.symbolic_linalg import linear_solve
    import sympy as sp
    # The lens designer supplies its symmetric damped normal matrix and negative gradient.
    keys = "abcde" if train else "ab"
    names = ("collector_in","collector_out","ocular_in","ocular_out","spacing") if train else ("front","back")
    delta = linear_solve([[sp.Symbol("".join(sorted((a,b)))) for b in keys] for a in keys],
                         [sp.Symbol("r"+a) for a in keys])
    return tuple(sp.Eq(sp.Symbol(name),v,evaluate=False) for name,v in zip(names,delta))


def build(out,train=False):
    from src.compiler.machine_law_wasm import compile_law_wasm
    from src.compiler.wasm_core_product import shell_source
    root = Path(out)
    stem = "diagram_train" if train else "diagram_curvature"
    entry = compile_law_wasm(equations(train),stem,rows="lens",recurrence=False,batch_rows=1,out=root)
    (root/"stages"/"turing-wasm-shell.js").write_text(shell_source(),encoding="utf-8")
    return entry


if __name__=="__main__":
    import sys
    if "--train" not in sys.argv:
        print(build(sys.argv[1]))
    if "--singlet" not in sys.argv:
        print(build(sys.argv[1],train=True))
