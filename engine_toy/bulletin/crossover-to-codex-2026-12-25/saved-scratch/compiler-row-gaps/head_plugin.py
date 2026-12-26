"""Load every compiler module that differs from O1_REV out of git (this process only).

O1_REV may be a commit or a tree (the tree `git merge-tree` writes)."""
import importlib.machinery as m, subprocess, pathlib, os
REV = os.environ.get("O1_REV", "618cfe89a")
def _git(*a):
    return subprocess.run(["git", "-c", "safe.directory=*", *a], capture_output=True, check=True).stdout
CHANGED = [l.split("\t") for l in _git("diff", "--name-status", "--no-renames", REV, "--", "src").decode().splitlines()]
TEXT = {f: _git("show", REV + ":" + f) for s, f in CHANGED if f.endswith(".py") and s != "A"}
ADDED = [f for s, f in CHANGED if f.endswith(".py") and s == "A"]
ROOT = pathlib.Path.cwd().resolve().as_posix().lower() + "/"
USED = set()
print("REV", REV, "replaces", sorted(TEXT), "absent there", ADDED, flush=True)
original = m.SourceFileLoader.get_code
def get_code(self, name):
    path = pathlib.Path(self.path).resolve().as_posix()
    rel = path[len(ROOT):] if path.lower().startswith(ROOT) else None
    if rel in ADDED:
        raise ImportError(f"{rel} does not exist at {REV}")
    if rel in TEXT:
        USED.add(rel)
        return compile(TEXT[rel], self.path, "exec", dont_inherit=True)
    return original(self, name)
m.SourceFileLoader.get_code = get_code
