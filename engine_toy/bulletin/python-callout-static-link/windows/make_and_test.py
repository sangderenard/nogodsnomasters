"""Make the staging-order patch from the current source and compare what both versions stage. Edits no repository file."""
import difflib, hashlib, importlib.util, pathlib, shutil, sys, time, zipfile
here = pathlib.Path(__file__).parent; before = (here / "before.py").read_text(encoding="utf-8")
old = '''        for source in sorted(runtime.stdlib.rglob("*")):
            if not source.is_file():
                continue
            relative = source.relative_to(runtime.stdlib)
            if excluded_parts.intersection(relative.parts):
                continue
            if source.suffix.casefold() in {".pyc", ".pyd", ".dll", ".so"}:
                continue
'''
new = '''        for source in sorted(runtime.stdlib.rglob("*")):
            relative = source.relative_to(runtime.stdlib)
            if excluded_parts.intersection(relative.parts):
                continue
            if source.suffix.casefold() in {".pyc", ".pyd", ".dll", ".so"}:
                continue
            # Asked last: it reads the disk once per entry, and an installed
            # site-packages is most of the entries and never staged.
            if not source.is_file():
                continue
'''
assert before.count(old) == 1
after = before.replace(old, new); (here / "after.py").write_bytes(after.encode())
name = "src/compiler/cpython_runtime.py"
(here / "staging-order.patch").write_bytes("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), "a/" + name, "b/" + name)).encode())
result = {}
for which in ("after", "before"):
    spec = importlib.util.spec_from_file_location("src.compiler.stage_" + which, here / (which + ".py")); m = importlib.util.module_from_spec(spec); sys.modules[spec.name] = m; spec.loader.exec_module(m)
    out = here / ("out_" + which); shutil.rmtree(out, ignore_errors=True)
    runtime = m.discover_cpython_runtime(); t = time.perf_counter(); m.stage_cpython_runtime(runtime, out, module_identities=("time.perf_counter",)); took = time.perf_counter() - t
    files = {}
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.suffix != ".zip": files[p.relative_to(out).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.suffix == ".zip":
            with zipfile.ZipFile(p) as z: files[p.name] = [(i.filename, i.CRC, i.file_size) for i in z.infolist()]
    result[which] = files; print(which, f"{took:.2f} s", len(files), "files,", len(files.get("python311.zip", ())), "archive members", flush=True)
print("identical staged result:", result["after"] == result["before"])
