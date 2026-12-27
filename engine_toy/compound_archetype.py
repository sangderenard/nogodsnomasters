"""Save a selection from a Machine Sim object graph to its existing catalogue."""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile

from modular_assembly import AssembledMachine


def select_compound(graph: dict, selection: str) -> dict:
    """Keep an authored placement and every object contained by that placement.

    Part coordinates and local hand poses stay in their recorded frames.
    The map's connections crossing the selection are kept as boundary records;
    loading the compound cannot reconnect them to the old map by accident.
    """
    if not selection or selection in (graph.get("identity"), graph.get("identity", "").removesuffix("/machine")):
        return deepcopy(graph)

    def inside(identity):
        return bool(identity and (identity == selection or identity.startswith(selection + "/")))

    authored = [node for node in graph["nodes"] if inside(node["identity"])]
    if not authored:
        raise ValueError(f"No authored objects at {selection!r}")

    parts = {node["identity"] for node in authored}
    ports = {port["identity"] for node in authored for port in node.get("ports", ())}
    edges, boundary_edges, wires, boundary_wires = [], [], [], []
    for wire in graph.get("wires", ()):
        a, b = wire["a_port"] in ports, wire["b_port"] in ports
        if a and b:
            wires.append(wire)
            parts.update(wire.get("nodes", ()))
        elif a or b:
            boundary_wires.append(wire)
    for edge in graph["edges"]:
        a, b = edge["a"] in parts, edge["b"] in parts
        if a and b:
            edges.append(edge)
        elif a or b:
            boundary_edges.append(edge)

    return deepcopy({
        "schema": graph["schema"],
        "identity": selection,
        "machine": True,
        "label": graph.get("label", selection),
        "nodes": [node for node in graph["nodes"] if node["identity"] in parts],
        "edges": edges,
        "wires": wires,
        "work_edges": [edge for edge in graph.get("work_edges", ()) if edge["owner"] in parts],
        "actions": [action for action in graph.get("actions", ()) if inside(action.get("owner"))],
        "interaction_poses": [pose for pose in graph.get("interaction_poses", ()) if inside(pose.get("owner"))],
        "pose_signals": [signal for signal in graph.get("pose_signals", ()) if inside(signal["target"])],
        "transform_targets": {role: target for role, target in graph.get("transform_targets", {}).items() if inside(target)},
        "boundary": {"edges": boundary_edges, "wires": boundary_wires},
    })


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _save_runtime(folder: Path, canvas: Path, pose_products) -> dict:
    """Keep the native capsule and pose products inside the archetype's versioned assets."""
    canvas = canvas.resolve(strict=True)
    if canvas.suffix != ".canvas" or not canvas.is_file():
        raise ValueError("Runtime needs an exported Nodus canvas capsule")
    modules = canvas.with_suffix(".canvas.modules")
    assets = {canvas.name: canvas}
    if modules.is_dir():
        for path in sorted(modules.rglob("*")):
            if path.is_file():
                if not path.resolve().is_relative_to(modules.resolve()):
                    raise ValueError(f"A capsule module points outside its sidecar: {path}")
                assets[path.relative_to(canvas.parent).as_posix()] = path
    for pose in pose_products:
        pose = pose.resolve(strict=True)
        path = f"poses/{pose.name}"
        if path in assets or not pose.is_file():
            raise ValueError(f"Invalid or duplicate pose product: {pose}")
        assets[path] = pose

    hashes = {name: _digest(path) for name, path in assets.items()}
    revision = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode("utf-8")).hexdigest()
    base = folder / "runtime" / revision
    for name, path in assets.items():
        target = base / name
        if target.is_file() and _digest(target) == hashes[name]:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete=False) as output, path.open("rb") as source:
            shutil.copyfileobj(source, output)
        temporary = Path(output.name)
        if _digest(temporary) != hashes[name]:
            raise ValueError(f"Runtime product changed during export: {path}")
        os.replace(temporary, target)
    return {"revision": revision, "canvas": canvas.name, "files": hashes}


def save_compound(catalogue, category, identity, title, graph, *, selection="", group="dev", tool=False,
                  finishes=None, provenance=None, canvas=None, pose_products=()):
    from examples.meowdoku.machine_catalogue import KEY, write

    if not KEY.fullmatch(category) or not KEY.fullmatch(identity):
        raise ValueError("Invalid archetype category or identity")

    compound = select_compound(graph, selection)
    compound["label"] = title
    if provenance is not None:
        compound["provenance"] = deepcopy(provenance)
    if canvas is not None:
        compound["runtime"] = _save_runtime(Path(catalogue) / category / identity, Path(canvas), pose_products)
    elif pose_products:
        raise ValueError("Saved pose products need the native canvas to which they belong")
    return write(catalogue, category, identity, title, compound, group=group, tool=tool, finishes=finishes)


def catalogue_revision(catalogue, identity, revision, groups):
    """Resolve a pinned local revision under the catalogue's object permissions."""
    from examples.meowdoku.machine_catalogue import Catalogue, GROUPS, KEY, REVISION

    if not KEY.fullmatch(identity) or not REVISION.fullmatch(revision):
        raise ValueError("Invalid archetype identity or revision")
    store = Catalogue(catalogue)
    matches = list(store.folder.glob(f"*/{identity}/current.json"))
    if not matches:
        raise KeyError(identity)
    if len(matches) != 1 or not KEY.fullmatch(matches[0].parent.parent.name):
        raise ValueError("Invalid or duplicate machine object ID")
    current = matches[0]
    metadata = store._read(current)
    group = metadata.get("group")
    active = metadata.get("revision")
    if not isinstance(active, str) or not REVISION.fullmatch(active) or group not in GROUPS:
        raise ValueError("Invalid machine object revision or permission group")
    path = current.with_name(f"{revision}.machine.json")
    if (groups is not None and group not in groups) or not path.is_file():
        raise KeyError(identity)
    return {"definition": store._definition(identity, revision, path), "group": group,
            "category": current.parent.parent.name}


def load_compound(catalogue, identity, revision, groups):
    definition = catalogue_revision(catalogue, identity, revision, groups)["definition"]
    return AssembledMachine(identity, definition["title"], "", definition["graph"])


def load_runtime(catalogue, identity, revision, groups):
    """Resolve and verify the capsule and pose products from the same archetype revision."""
    from examples.meowdoku.machine_catalogue import REVISION

    entry = catalogue_revision(catalogue, identity, revision, groups)
    runtime = entry["definition"]["graph"].get("runtime")
    if runtime is None:
        return None
    if not REVISION.fullmatch(runtime["revision"]):
        raise ValueError("Invalid native capsule revision")
    directory = (Path(catalogue) / entry["category"] / identity / "runtime" / runtime["revision"]).resolve()
    assets = {}
    for name, digest in runtime["files"].items():
        path = (directory / name).resolve(strict=True)
        if not path.is_relative_to(directory) or not path.is_file() or _digest(path) != digest:
            raise ValueError(f"Missing or changed native capsule product: {name}")
        assets[name] = path
    return assets[runtime["canvas"]], tuple(path for name, path in assets.items() if name.startswith("poses/"))


def mount_record(catalogue, identity, revision, groups, name):
    runtime = load_runtime(catalogue, identity, revision, groups)
    if runtime is None:
        raise ValueError(f"This archetype has no saved Nodus canvas: {identity}")
    canvas, _ = runtime
    return f"map_mount_canvas {json.dumps(name, ensure_ascii=False)} {json.dumps(canvas.as_posix(), ensure_ascii=False)}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("category")
    parser.add_argument("identity")
    parser.add_argument("title")
    parser.add_argument("graph", type=Path)
    parser.add_argument("--object", default="", help="Authored object or placement path in the graph")
    parser.add_argument("--group", default="dev")
    parser.add_argument("--tool", action="store_true")
    parser.add_argument("--canvas", type=Path, help="Saved Nodus capsule for this object")
    parser.add_argument("--pose-product", type=Path, action="append", default=[],
                        help="An existing pose product bound to the capsule. Repeat to keep all products.")
    args = parser.parse_args()
    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    revision = save_compound(args.catalogue, args.category, args.identity, args.title, graph,
                             selection=args.object, group=args.group, tool=args.tool,
                             canvas=args.canvas, pose_products=args.pose_product)
    print(revision)


if __name__ == "__main__":
    main()
