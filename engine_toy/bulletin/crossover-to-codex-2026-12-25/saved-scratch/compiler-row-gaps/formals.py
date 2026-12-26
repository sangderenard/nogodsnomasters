# formals.py CASE FUNC_PREFIX : print each formal of the matching functions with its accounting, as the final audit sees it
import runpy, sys
sys.path.insert(0, "."); 
import src.compiler.identity_concordance as ic
case, prefix = sys.argv[1], sys.argv[2]
real = ic.CorrelationTable.findings
def spy(self, module, *a, **k):
    got = real(self, module, *a, **k)
    for name, f in module.functions.items():
        if name.startswith(prefix):
            print("==", name, len(got), "findings")
            for v in f.args: print("  ", int(v.id), v.dtype, dict(v.accounting or {}))
            print("  metadata:", {k: v for k, v in f.metadata.items() if "sequence" in k or "return" in k or "param" in k})
    return got
ic.CorrelationTable.findings = spy
sys.argv = ["o1_probe.py", case]
runpy.run_path("F:/nogodsnomasters/engine_toy/bulletin/crossover-to-codex-2026-12-25/saved-scratch/compiler-row-gaps/o1_probe.py", run_name="__main__")
