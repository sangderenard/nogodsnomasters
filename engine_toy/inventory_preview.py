from pathlib import Path
import struct
from tempfile import TemporaryDirectory

import numpy as np


def write_image_mesh(meshes, path):
    """Spool positions and normals for the Phong worker. Material names refer to the Studio catalogue."""
    from studio_materials import entry

    groups = []
    for points, frame, position, material in meshes:
        triangles = (np.asarray(points).reshape(-1, 3) @ frame + position).reshape(-1, 3, 3)
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        length = np.linalg.norm(normals, axis=1)
        valid = length > 0
        vertices = triangles[valid].reshape(-1, 3)
        normals = np.repeat(normals[valid] / length[valid, None], 3, axis=0)
        if len(vertices):
            groups.append((entry(material)["studio"].encode("utf-8"), np.asarray(np.column_stack((vertices, normals)), dtype="<f4")))
    if not groups:
        return False
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as staging:
        pending = Path(staging) / path.name
        with pending.open("wb") as stream:
            stream.write(struct.pack("<4sI", b"PIM1", len(groups)))
            for material, vertices in groups:
                stream.write(struct.pack("<II", len(material), len(vertices)))
                stream.write(material)
                stream.write(vertices.tobytes())
        pending.replace(path)
    return True


def preview_instances(instances, nodes, path):
    return write_image_mesh(((part.geometry[0], part.frame, part.translation,
                              nodes[part.name].get("material") or "steel-plate") for part in instances), path)
