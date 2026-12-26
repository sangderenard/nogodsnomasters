"""pytest plugin: load the edited compiler modules from git 618cfe89a (this process only)."""
import importlib.machinery as m, subprocess, pathlib, os
REV = os.environ.get("O1_REV", "618cfe89a")
FILES = ("src/compiler/ast_control_normalization.py", "src/compiler/fortran_c_shell.py", "src/compiler/precompile_to_ssa.py", "src/transmogrifier/graph/graph_express2.py", "src/compiler/glsl_deployment_strategy.py", "src/compiler/ssa_call_input_adapters.py", "src/common/tensors/topological_reducer.py", "src/compiler/loop_composer.py", "src/compiler/control_source.py")
TEXT = {f: subprocess.run(["git", "-c", "safe.directory=*", "show", REV + ":" + f], capture_output=True, check=True).stdout for f in FILES}
original = m.SourceFileLoader.get_code
def get_code(self, name):
    path = pathlib.Path(self.path).as_posix()
    for f, text in TEXT.items():
        if path.endswith(f):
            print(REV, "version of", f, flush=True)
            return compile(text, self.path, "exec", dont_inherit=True)
    return original(self, name)
m.SourceFileLoader.get_code = get_code
