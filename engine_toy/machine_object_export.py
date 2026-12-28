"""Find authored Machine Sim factories and export their reproducible definitions."""

from __future__ import annotations

import argparse
import ast
from collections import defaultdict
from dataclasses import asdict, is_dataclass
import hashlib
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np


def source_modules(roots, failures):
    modules = {}
    for root in roots:
        for path in sorted(root.rglob("*.py")):
            relative = path.relative_to(root)
            if path.stem in {"__init__", "studio_parts"} or path.stem.startswith("test_") or any(
                part.startswith(('.', '_')) or part in {"tests", "artifacts", "build", "bulletin", "__pycache__"}
                for part in relative.parts[:-1]
            ):
                continue
            module = ".".join(relative.with_suffix("").parts)
            if module in modules or any(not part.isidentifier() for part in module.split(".")):
                continue
            try:
                modules[module] = path, ast.parse(path.read_bytes(), filename=str(path))
            except (OSError, SyntaxError) as error:
                failures.append({"file": str(path), "status": "source-error", "error": str(error)})
    return modules


def imports(module, tree):
    bindings = {}
    for node in tree:
        if isinstance(node, ast.Import):
            for entry in node.names:
                bindings[entry.asname or entry.name.partition(".")[0]] = entry.name if entry.asname else entry.name.partition(".")[0]
        elif isinstance(node, ast.ImportFrom):
            parent = module.split(".")[:-node.level] if node.level else []
            source = ".".join([*parent, *([node.module] if node.module else [])])
            for entry in node.names:
                bindings[entry.asname or entry.name] = ".".join(filter(None, (source, entry.name)))
    return bindings


def address(node, module, bindings):
    if isinstance(node, ast.Name):
        return bindings.get(node.id, f"{module}.{node.id}")
    if isinstance(node, ast.Attribute):
        owner = address(node.value, module, bindings)
        if owner:
            return f"{owner}.{node.attr}"
    return ""


def body_nodes(function):
    pending = list(reversed(function.body))
    while pending:
        node = pending.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        yield node
        pending.extend(reversed(list(ast.iter_child_nodes(node))))


def returned_calls(function, module, bindings):
    assigned = defaultdict(list)
    returns = []
    for node in body_nodes(function):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assigned[target.id].append(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            assigned[node.target.id].append(node.value)
        elif isinstance(node, ast.Return):
            returns.append(node.value)
    pending = [*returns]
    visited = set()
    while pending:
        value = pending.pop()
        if isinstance(value, ast.Call):
            yield address(value.func, module, bindings)
        elif isinstance(value, ast.IfExp):
            pending += [value.body, value.orelse]
        elif isinstance(value, ast.Name) and value.id not in visited:
            visited.add(value.id)
            pending.extend(assigned[value.id])


def literal(node, constants):
    if isinstance(node, ast.Name) and node.id in constants:
        return constants[node.id]
    return ast.literal_eval(node)


def discover(modules):
    functions = {}
    bindings = {module: imports(module, tree.body) for module, (_, tree) in modules.items()}
    for module, (_, tree) in modules.items():
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                key = f"{module}.{node.name}"
                local = {**bindings[module], **imports(module, body_nodes(node))}
                deps = set(returned_calls(node, module, local))
                dispatches = any(isinstance(result, ast.Return) and isinstance(result.value, ast.Call)
                                 and isinstance(result.value.func, ast.Subscript) for result in body_nodes(node))
                if node.returns is not None and not dispatches:
                    deps.add(address(node.returns, module, local))
                functions[key] = module, node, deps

    contracts = {"machines.Machine", "modular_assembly.AssembledMachine",
                 "engine_toy.machines.Machine", "engine_toy.modular_assembly.AssembledMachine"}
    matched = set(contracts)
    while True:
        more = {key for key, (_, _, deps) in functions.items() if deps & matched} - matched
        if not more:
            break
        matched.update(more)
    candidates = {key: functions[key] for key in sorted(matched - contracts) if not functions[key][1].name.startswith('_')}

    invocations = defaultdict(set)
    for key, (_, function, _) in candidates.items():
        args = function.args
        if len(args.posonlyargs) + len(args.args) == len(args.defaults) and all(
            default is not None for default in args.kw_defaults
        ):
            invocations[key].add('[[],{}]')

    # Literal invocations in authored function bodies give parameterized factories
    # real arguments. Module-level registries are outside this scan.
    for module, (_, tree) in modules.items():
        constants = {}
        for item in tree.body:
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id.isupper():
                        try:
                            constants[target.id] = ast.literal_eval(item.value)
                        except (TypeError, ValueError):
                            continue
        for function in (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)):
            local = {**bindings[module], **imports(module, body_nodes(function))}
            for call in (node for node in body_nodes(function) if isinstance(node, ast.Call)):
                key = address(call.func, module, local)
                if key not in candidates or any(arg.arg is None for arg in call.keywords):
                    continue
                try:
                    args = [literal(arg, constants) for arg in call.args]
                    kwargs = {arg.arg: literal(arg.value, constants) for arg in call.keywords}
                    invocations[key].add(json.dumps([args, kwargs], sort_keys=True, separators=(",", ":"), allow_nan=False))
                except (OverflowError, TypeError, ValueError):
                    continue
    return candidates, invocations


def json_graph(graph):
    def detail(value):
        if is_dataclass(value):
            return asdict(value)
        if isinstance(value, (np.ndarray, np.generic)):
            return value.tolist()
        raise TypeError(type(value).__name__)

    return json.loads(json.dumps(graph, default=detail, allow_nan=False))


def slug(name):
    stem = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-_")
    return stem if len(stem) <= 64 else stem[:47] + "-" + hashlib.sha256(name.encode()).hexdigest()[:16]


def materialize(job, output):
    from examples.meowdoku.machine_catalogue import write

    key, form, source = job
    module, name = key.rsplit(".", 1)
    args, kwargs = json.loads(form)
    try:
        machine = getattr(importlib.import_module(module), name)(*args, **kwargs)
        graph = json_graph(machine.build_graph())
        if not graph.get("nodes"):
            raise ValueError("The definition has no object bodies")
        token = "" if not args and not kwargs else "." + hashlib.sha256(form.encode()).hexdigest()[:12]
        identity = slug(key + token)
        title = machine.label
        if token:
            arguments = [*(str(arg) for arg in args), *(f"{k}={value}" for k, value in kwargs.items())]
            title = f"{title} ({', '.join(arguments)})"
        revision = write(output, slug(module), identity, title[:100], graph,
                         tool=getattr(machine, "power", None) == "human-held")
        return {**source, "status": "exported", "id": identity, "revision": revision}
    except Exception as error:
        return {**source, "status": "export-error", "call": form, "error": f"{type(error).__name__}: {error}"}


def worker():
    import graph_physics  # Make the canonical Turing checkout visible.

    request = json.load(sys.stdin)
    sys.path.extend(root for root in request["roots"] if root not in sys.path)
    with Path(request["receipt"]).open("w", encoding="utf-8", buffering=1) as receipt:
        for index, job in enumerate(request["jobs"]):
            receipt.write(json.dumps([index, None]) + "\n")
            receipt.write(json.dumps([index, materialize(job, request["output"])]) + "\n")


def run_module(jobs, roots, output, receipt, timeout):
    while jobs:
        request = {"jobs": jobs, "roots": [str(root) for root in roots], "output": str(output), "receipt": str(receipt)}
        stop_reason = "Worker exited before finishing the definition"
        try:
            subprocess.run([sys.executable, "-B", __file__, "--worker"], input=json.dumps(request), text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            stop_reason = f"The definition exceeded the {timeout}s source build window"
        progress = {}
        if receipt.is_file():
            for line in receipt.read_text(encoding="utf-8").splitlines():
                try:
                    index, row = json.loads(line)
                except json.JSONDecodeError:
                    break
                progress[index] = row
            receipt.unlink()
        processed = max(progress, default=0) + 1
        for index, job in enumerate(jobs[:processed]):
            yield progress.get(index) or {**job[2], "status": "export-error", "call": job[1], "error": stop_reason}
        jobs = jobs[processed:]


def write_engine_definition(output, model, *, group="dev"):
    """Write a catalogued or custom Engine Sim build through the shared format."""
    import graph_physics  # Make the canonical Turing checkout visible.
    from examples.meowdoku.machine_catalogue import write
    from drivetrain_graph import build_drivetrain_graph

    graph = build_drivetrain_graph(model)
    graph["engine_model"] = model.identity
    return write(output, "engine", model.identity, model.label, json_graph(graph), group=group)


def export_part_sources(output):
    """Publish the Engine Sim and stock definitions from their own authored sources."""
    from examples.meowdoku.machine_catalogue import write
    from engines import CATALOGUE
    from stock_objects import stock_objects

    for model in CATALOGUE:
        revision = write_engine_definition(output, model)
        yield {"factory": "drivetrain_graph.build_drivetrain_graph", "source": "engines.CATALOGUE",
               "status": "exported", "id": model.identity, "revision": revision}
    for identity, label, graph, source in stock_objects():
        identity = slug(identity)
        revision = write(output, "stock", identity, label, json_graph(graph))
        yield {"factory": source, "status": "exported", "id": identity, "revision": revision}


def export(output, roots, graph_roots=(), timeout=25):
    from examples.meowdoku.machine_catalogue import write

    manifest = []
    modules = source_modules(roots, manifest)
    candidates, invocations = discover(modules)
    output.mkdir(parents=True, exist_ok=True)
    jobs = defaultdict(list)
    for key, (module, function, _) in candidates.items():
        source = {"factory": key, "file": str(modules[module][0]), "line": function.lineno}
        if not invocations[key]:
            manifest.append({**source, "status": "requires-authored-arguments"})
        for form in sorted(invocations[key]):
            jobs[module].append((key, form, source))
    with TemporaryDirectory(prefix="machine-object-export-") as work:
        receipt = Path(work) / "module.jsonl"
        for module, group in jobs.items():
            completed = list(run_module(group, roots, output, receipt, timeout))
            manifest.extend(completed)
            print(f"{module}: {sum(row['status'] == 'exported' for row in completed)}/{len(completed)} exported", flush=True)

    if "engines" in modules and "stock_objects" in modules:
        manifest.extend(export_part_sources(output))

    for root in graph_roots:
        for path in sorted(root.rglob("*.machine.json")):
            if path.resolve().is_relative_to(output.resolve()):
                continue
            try:
                graph = json.loads(path.read_text(encoding="utf-8"))
                if graph.get("schema") == "machine-sim.object.v1":
                    continue  # An existing catalogue revision has its own current manifest.
                identity = slug(path.name.removesuffix(".machine.json"))
                revision = write(output, "imported", identity, graph["label"], graph)
                manifest.append({"file": str(path), "status": "exported", "id": identity, "revision": revision})
            except (KeyError, OSError, TypeError, ValueError) as error:
                manifest.append({"file": str(path), "status": "export-error", "error": str(error)})
    (output / "source-index.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", action="append", type=Path, help="An authored Python source root")
    parser.add_argument("--graphs", action="append", type=Path, default=[], help="A directory of exported Machine Sim graphs")
    parser.add_argument("--index-only", action="store_true")
    parser.add_argument("--module-timeout", type=int, default=25, help="Seconds before recording a blocked factory and continuing")
    args = parser.parse_args()
    roots = [path.resolve() for path in args.source or [Path(__file__).parent]]
    if args.index_only:
        failures = []
        candidates, invocations = discover(source_modules(roots, failures))
        print(json.dumps({"factories": {key: sorted(invocations[key]) for key in candidates}, "failures": failures}, indent=2))
        return
    import graph_physics  # Make the canonical Turing checkout visible.

    sys.path.extend(str(path) for path in roots if str(path) not in sys.path)
    manifest = export(args.output, roots, args.graphs, args.module_timeout)
    print(json.dumps({status: sum(entry["status"] == status for entry in manifest) for status in
                      ("exported", "requires-authored-arguments", "export-error", "source-error")}))


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        main()
