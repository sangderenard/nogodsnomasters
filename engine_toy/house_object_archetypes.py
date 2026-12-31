"""Archive the actual House object register in the Machine Sim catalogue."""

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
from tempfile import NamedTemporaryFile

import numpy as np


def archive_asset(catalogue, source):
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    relative = Path("assets") / digest / source.name
    target = catalogue / relative
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete=False) as output, source.open("rb") as stream:
            shutil.copyfileobj(stream, output)
        os.replace(output.name, target)
    with target.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Changed catalogue asset {target}")
    return {"file": relative.as_posix(), "sha256": digest}


def read_scene(scene):
    classes, objects, instances, part_names, poses = {}, {}, [], {}, defaultdict(list)
    cables = []
    with scene.open(encoding="utf-8") as stream:
        for line in stream:
            key, _, body = line.rstrip("\n").partition(" ")
            if key == "instance":
                instances.append(body.split())
            elif key == "map_object_class":
                index, maker, count, fields = shlex.split(body)
                classes[int(index)] = maker, int(count), int(fields)
            elif key == "map_object":
                index, column, owner = shlex.split(body)
                objects[int(index), int(column)] = owner
            elif key == "map_projectile_part":
                index, name, material = shlex.split(body)
                part_names[int(index)] = (name, material)
            elif key == "map_cable":
                cables.append(body)
            elif key in {"hinge", "box", "map_hidden_pose"}:
                poses[int(body.split(None, 1)[0])].append(line.rstrip("\n"))
    return classes, objects, instances, part_names, poses, cables


def _identity(maker, owner):
    leaf = owner.rsplit("/", 1)[-1].partition("@")[0] or maker
    leaf = re.sub(r"[^a-z0-9_-]+", "-", leaf.lower()).strip("-_") or "object"
    key = hashlib.sha256(f"{maker}\0{owner}".encode()).hexdigest()[:24]
    return f"house-{leaf[:32]}-{key}"


def export_collection(catalogue, package, property_path):
    from examples.meowdoku.machine_catalogue import Catalogue, write

    scene = package / "studio-property.sdl.txt"
    classes, objects, instances, part_names, poses, cables = read_scene(scene)
    source = json.loads(property_path.read_text(encoding="utf-8"))
    units = {row["object"]: row for row in source["units"]}
    producers = {row["identity"]: row for row in source["fabricators"]}
    assets = {path.name: archive_asset(catalogue, path) for path in (
        scene, property_path, package / "geometry.f32", package / "pbr.f32")}
    geometry_size = (package / "geometry.f32").stat().st_size // 4
    used_units, ids, receipt = set(), set(), []
    origins = {item["id"]: item["graph"].get("object_address") for item in Catalogue(catalogue).documents()}

    def save(maker, owner, graph):
        key = _identity(maker, owner)
        origin = [maker, owner]
        if key in ids or key in origins and origins[key] != origin:
            raise ValueError(f"Duplicate catalogue identity {key}: {origin}")
        ids.add(key)
        title = owner.rsplit("/", 1)[-1].partition("@")[0] or maker
        revision = write(catalogue, "house", key, title[:100], graph)
        receipt.append({"id": key, "revision": revision, "object": owner, "maker": maker,
                        "parts": len(graph["nodes"])})

    by_address = defaultdict(list)
    for line in cables:
        pair = shlex.split(line)[0]
        for side in pair.split(" > "):
            address = side.lstrip("@").rpartition(":")[0]
            while address:
                by_address[address].append(line)
                table, separator, _ = address.rpartition(".")
                if separator and "/" not in address[len(table):]:
                    by_address[table].append(line)
                address = address.rpartition("/")[0]
    for class_index, (maker, count, fields) in classes.items():
        folder = package / "objects"
        schema = (folder / f"{class_index}.class").read_text(encoding="utf-8")
        columns = np.fromfile(folder / f"{class_index}.i32", dtype="<i4").reshape(fields, count)
        names = [shlex.split(line)[1] for line in schema.splitlines() if line.startswith("field ")][:fields]
        if len(names) != fields:
            raise ValueError(f"Object class field count changed for {maker}")
        for column in range(count):
            owner = objects[class_index, column]
            origin = [maker, owner]
            nodes, used_poses = [], set()
            for field, at in zip(names, columns[:, column]):
                if at < 0:
                    continue
                placement = instances[at]
                first, vertices, material, pose = map(int, placement[:4])
                if first < 0 or vertices < 0 or 6 * (first + vertices) > geometry_size:
                    raise ValueError(f"Invalid packaged mesh range for {owner}/{field}")
                name, surface = part_names.get(int(at), (f"{owner}/{maker}.{field}", ""))
                nodes.append({"identity": name, "class_field": field, "material": surface,
                              "studio_instance": placement, "pose_slot": pose})
                used_poses.add(pose)
            unit = units.get(owner)
            original_owner = "/".join(segment.partition("@")[0] for segment in owner.split("/"))
            producer = producers.get(original_owner)
            if unit:
                used_units.add(owner)
            graph = {"schema": "engine-toy-drivetrain-graph-v1", "identity": owner, "machine": True,
                     "object_address": origin, "nodes": nodes, "edges": [],
                     "studio_poses": {str(pose): poses[pose] for pose in sorted(used_poses)},
                     "studio_boundary_cables": sorted(set(by_address[original_owner])),
                     "geometry_asset": assets["geometry.f32"], "material_asset": assets["pbr.f32"],
                     "provenance": {"unit": unit, "fabricator": producer,
                                    "property": assets[property_path.name],
                                    "made_by_fabricator": producers.get(unit["made_by"]) if unit else None}}
            save(maker, owner, graph)
            if maker == "garden":
                # house_garden._broadleaf labels each trunk, branch and crown with its tree's own name.
                trees = defaultdict(list)
                for node in nodes:
                    field = node["identity"].rsplit("/", 1)[-1]
                    match = re.fullmatch(r"garden\.(.+)\.(?:branch_\d+|crown_\w+)", field)
                    if match:
                        trees[match[1]].append(node)
                for name, parts in trees.items():
                    tree = f"{owner}/{name}"
                    save("broadleaf-tree", tree, {**graph, "identity": tree, "nodes": parts,
                         "object_address": ["broadleaf-tree", tree], "studio_boundary_cables": [],
                         "studio_poses": {str(part["pose_slot"]): poses[part["pose_slot"]] for part in parts},
                         "provenance": {"parent_object": origin, "parent_unit": unit,
                                        "property": assets[property_path.name]}})
    if used_units != units.keys():
        raise ValueError(f"Missing provenance for {len(units.keys() - used_units)} manufactured objects")
    report = {"assets": assets, "objects": receipt, "units": len(used_units), "fabricators": len(producers)}
    return report


def packaged_mesh_instances(catalogue, graph):
    """Read the original triangles and placement frames through the shared mesh representation."""
    from vehicle_mesh import SolidPartInstance

    asset = graph["geometry_asset"]
    root = Path(catalogue).resolve()
    file = (root / asset["file"]).resolve(strict=True)
    if not file.is_relative_to(root):
        raise ValueError("Object geometry is outside the catalogue")
    with file.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != asset["sha256"]:
            raise ValueError("Object geometry has changed")
    buffer = np.memmap(file, mode="r", dtype="<f4").reshape(-1, 6)
    for node in graph["nodes"]:
        placement = node["studio_instance"]
        first, count = map(int, placement[:2])
        if first < 0 or count <= 0 or count % 3 or first + count > len(buffer):
            raise ValueError(f"Invalid triangle range for {node['identity']}")
        vertices = buffer[first:first+count]
        frame = np.asarray(placement[11:20], dtype=float).reshape(3, 3)
        yield SolidPartInstance((vertices[:, :3], vertices[:, 3:]), frame, placement[8:11],
                                None, node["identity"], node["material"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("property", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    report = export_collection(args.catalogue, args.package, args.property)
    args.receipt.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"{len(report['objects'])} object definitions, {report['units']} manufactured units, "
          f"{report['fabricators']} production records in the source property")


if __name__ == "__main__":
    main()
