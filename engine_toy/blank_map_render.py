"""Author the flat map's package for the existing Studio Phong raster."""

import json

import numpy as np

from chicken_coop import DEPTH, RUN_END, RUN_ROOF_HEIGHT, SPAWNS, WIDTH, chicken_coop
from engine_mesh import build_engine_mesh_instances
from light_table_parts import _machine
from light_table_scene import Placement, compose
from map_service_cabinet import MAP_POSITION, cabinet_shell
from material_physics import profile
from room_parts import _box
from studio_materials import entry


def package_rendering(folder, scene, law, defaults, assets, *, with_coop):
    from src.compiler.machine_studio_property_target import lower_property

    def numbers(key):
        return [float(value) for value in next(line.split()[1:] for line in scene if line.startswith(key + " "))]

    floor = numbers("surface")
    corners = np.array(floor[:9]).reshape(3, 3)
    corner, along_x, along_z = corners
    polygon = [corner, along_x, along_x + along_z - corner, along_z]
    low, high = np.min(polygon, axis=0), np.max(polygon, axis=0)
    plane = _machine("flat-plane", "Flat plane", "The map's support surface.")
    plane.parts.append(_box("flat-plane.surface", (low[0], low[1] - .04, low[2]), tuple(high),
                            "concrete", in_view=True, part_role="yard-grade"))
    placed = [Placement("plane", plane, (0., 0., 0.)), Placement("cabinet", cabinet_shell(), MAP_POSITION)]
    if with_coop:
        placed.append(Placement("coop", chicken_coop(count=len(SPAWNS), free_roam=True), (0., 0., 0.)))
    graph = compose(placed)
    source = {f"{kind}_{row['identity'].replace('/', '_').replace('.', '_')}": row
              for kind, rows in (("node", graph["nodes"]), ("edge", graph["edges"])) for row in rows}
    placements = []
    owners = {}
    materials = {}
    folder.mkdir(parents=True, exist_ok=True)
    document = folder / "studio-property.json"
    offset = 0
    shapes = {}
    with document.with_suffix(".f32").open("wb") as geometry:
        for part in build_engine_mesh_instances(graph):
            body = source[part.name]
            identity = body["identity"]
            scope = identity.split("/")[1]
            if identity.startswith("coop/hen_"):
                owners[identity] = 1 + int(scope.removeprefix("hen_"))
            key = id(part.geometry)
            if key not in shapes:
                vertices, normals = part.geometry
                count = int(np.size(vertices))
                shapes[key] = offset, count, part.geometry
                np.asarray(vertices, dtype="<f4").tofile(geometry)
                np.asarray(normals, dtype="<f4").tofile(geometry)
                offset += 2 * count
            first, count, _ = shapes[key]
            bridge = body["material"]
            material = entry(bridge)["studio"]
            if bridge not in materials:
                materials[bridge] = {**profile(bridge), "studio": material}
            placements.append([first, count, material, identity, part.frame.tolist(), part.translation.tolist(),
                               -1, 0, None, None, False, scope, [], None, identity, bridge])

    eye = numbers("camera")
    low_limit, high_limit = numbers("minimum"), numbers("maximum")
    walk = {
        "schema": "engine-toy.house-walk-v1",
        "camera": {"first_person": {"eye_m": eye[:3], "target_m": eye[3:6],
                                    "fov_degrees": eye[6], "eye_height_m": eye[7]}},
        "connections": [],
        "floor_surfaces": {"map": [{"part": "plane/flat-plane.surface", "polygon_m": [p.tolist() for p in polygon]}]},
        "collision_boxes": [
            {"part": "cabinet", "center_m": box[2:5], "half_extent_m": box[5:8],
             "axes": np.eye(3).tolist(), "walk_support": False}
            for box in ([float(value) for value in line.split()[1:]] for line in scene if line.startswith("box "))
        ],
        "site": {"lot_m": [[low_limit[0], low_limit[2]], [high_limit[0], high_limit[2]]]},
    }
    data = {
        "schema": "machine-sim.studio-property.v1", "float_count": offset, "placements": placements, "walk": walk,
        "material_physics": materials,
        "view_rack": {"camera": "Service cabinet/Player Camera", "geometry-filter": "Service cabinet/Geometry Filter"},
        "sun": {"direction": [.51, -.81, -.29], "color_linear": [1., .94, .81]},
        "native_physics": {"abi": "f64-input-output-arrays", "library": law.library_path.as_posix(),
                           "entry": law.name, "inputs": law.input_names, "outputs": law.output_names, "defaults": defaults},
    }
    document.write_text(json.dumps(data), encoding="utf-8")
    return lower_property(document, assets, folder, standalone_walk=True, pose_owners=owners)


def coop_collision_records():
    """Static henhouse and run envelope at the coop's identity placement."""
    for centre, half in (
        ((WIDTH / 2, .99, DEPTH / 2), (WIDTH / 2, .99, DEPTH / 2)),
        ((0., RUN_ROOF_HEIGHT / 2, (DEPTH + RUN_END) / 2), (.04, RUN_ROOF_HEIGHT / 2, (RUN_END - DEPTH) / 2)),
        ((WIDTH, RUN_ROOF_HEIGHT / 2, (DEPTH + RUN_END) / 2), (.04, RUN_ROOF_HEIGHT / 2, (RUN_END - DEPTH) / 2)),
        ((WIDTH / 2, RUN_ROOF_HEIGHT / 2, RUN_END), (WIDTH / 2, RUN_ROOF_HEIGHT / 2, .04)),
    ):
        yield "box 0 0 " + " ".join(f"{value:.9g}" for value in (*centre, *half)) + " 1 0 0 0 1 0 0 0 1 1 0"
