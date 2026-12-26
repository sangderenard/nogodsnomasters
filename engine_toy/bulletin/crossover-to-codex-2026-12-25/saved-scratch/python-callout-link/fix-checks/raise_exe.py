"""A standalone program whose authored raise nobody catches. Run from the Turing root."""
import subprocess, sys, tempfile, pathlib
from src.compiler.fortran_c_shell import compile_fortran_module_c_shell, lower_ast_source_to_ssa
from src.compiler.ssa_fortran_backend import emit_module
quiet = lambda *_: None
m, o, e = lower_ast_source_to_ssa('def root(n: int) -> int:\n    if n < 1:\n        raise ValueError("n is too small")\n    return n + 1\n', "root", name="raise_exe", extraction_contract=str(pathlib.Path("extraction_contracts/program_extraction.yaml").resolve()), progress=quiet)
em = emit_module(m, name="raise_exe", outputs=o, extra_roots=e, progress=quiet)
name = [p.source_name or p.name for p in em.api.entry_point(e[0]).parameters if p.role in ("input", "inout")]
for n in (4, 0):
    d = pathlib.Path(sys.argv[1]) / str(n); d.mkdir(parents=True, exist_ok=True)
    a = compile_fortran_module_c_shell(em, {name[0]: n}, d, entrypoint=e[0], name="raise_exe")
    r = subprocess.run([str(a.executable_path), "1"], capture_output=True, text=True, cwd=d); print("RESULT", n, r.returncode, r.stdout.strip()[:120], "|", r.stderr.strip())
