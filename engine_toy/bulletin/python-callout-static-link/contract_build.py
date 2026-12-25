"""Build one node through the Python call-out contract and time each stage.

usage: python contract_build.py OUTPUT_DIR [--library] [--native-library PATH]...
Run with the Turing repository root as the working directory.
The three calls are those of
tests/test_cpython_runtime.py::test_standalone_fortran_c_shell_calls_private_cpython_runtime.
"""
import argparse, json, sys, time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("output")
parser.add_argument("--library", action="store_true")
parser.add_argument("--native-library", action="append", default=[])
parser.add_argument("--c-object", action="append", default=[], help="extra compiled C object linked into the node")
parser.add_argument("--name", default="callout_node")
parser.add_argument("--stop-after", choices=("lower", "emit"))
args = parser.parse_args()

def stamp(label, start):
    print(f"{label}: {time.perf_counter() - start:.2f} s", flush=True)

t = time.perf_counter()
from src.compiler.fortran_c_shell import NativeObjectSection, compile_fortran_module_c_shell, lower_ast_source_to_ssa
from src.compiler.ssa_fortran_backend import emit_module
stamp("import compiler", t)

contract = Path("extraction_contracts/program_extraction.yaml").resolve()
SOURCE = "import time\ndef root():\n    time.perf_counter()\n    return 1\n"

t = time.perf_counter()
module, outputs, exports = lower_ast_source_to_ssa(
    SOURCE, "root", name=args.name, extraction_contract=contract,
)
stamp("lower_ast_source_to_ssa", t)
if args.stop_after == "lower":
    sys.exit(0)

t = time.perf_counter()
emitted = emit_module(
    module, name=args.name, outputs=outputs, extra_roots=exports,
    progress=lambda _message: None,
)
stamp("emit_module", t)
if args.stop_after == "emit":
    sys.exit(0)

t = time.perf_counter()
artifact = compile_fortran_module_c_shell(
    emitted, {}, args.output, entrypoint=f"{args.name}__root", name=args.name,
    library=args.library, native_libraries=tuple(args.native_library),
    native_object_sections=tuple(NativeObjectSection(language="c", path=Path(o), symbols=()) for o in args.c_object),
)
stamp("compile_fortran_module_c_shell (staging + native compile)", t)

print("product:", artifact.executable_path, artifact.executable_path.stat().st_size, "bytes")
total = 0
for path in sorted(Path(args.output).rglob("*")):
    if path.is_file():
        total += path.stat().st_size
        print(f"{path.stat().st_size:>10}  {path.relative_to(args.output).as_posix()}")
print("total bytes in output folder:", total)
if not args.library:
    completed = artifact.run()
    print("run:", completed.returncode, completed.stdout.strip()[:300], completed.stderr.strip()[:300])
