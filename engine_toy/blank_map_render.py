"""Author the flat map's package for the existing Studio Phong raster."""

import json

import numpy as np

import coop_life
import creature_view
from chicken_coop import (COOP_FLOOR, DEPTH, RUN_END, RUN_FLOOR, RUN_ROOF_HEIGHT, SERVICE_DOOR, SERVICE_FACE, SERVICE_LEAF,
                          SPAWNS, WIDTH, chicken_coop, service_door_records)
from chicken_ecology import MIN_STOCK, PLANT, STOCK_TARGET, layout, population_counts
from engine_mesh import build_engine_mesh_instances
from light_table_parts import _machine
from light_table_scene import Placement, compose
import plant_objects
from map_service_cabinet import HEIGHT, MAP_POSITION, cabinet_shell
from material_physics import profile
from room_parts import _box
from studio_materials import entry


#: the hens' poses are 1 and on; the service door's leaf is the next one
DOOR_POSE = 1 + len(SPAWNS)
LIFE_POSE = DOOR_POSE + 1
PLANT_POSE = LIFE_POSE + sum(population_counts(len(SPAWNS))[1:])
#: each of the coop's plants is the clover's segments, modelled where its other body is: a stem's and a leaf's pose each
CLOVER = plant_objects.clover((0., RUN_FLOOR - coop_life.BURIED, 0.))
PLANTS = population_counts(len(SPAWNS))[PLANT]
COOP_POSES = PLANT_POSE + 2 * len(CLOVER) * PLANTS


def plant_pose(plant, segment, body):
    return PLANT_POSE + 2 * (plant * len(CLOVER) + segment) + (body == "leaf")


def plant_records(product):
    agents, _ = layout(len(SPAWNS))
    first = len(SPAWNS)             # the plants are the agents after the hens
    return [plant_objects.law_record(product), *plant_objects.records(
        "Coop clover", [(first + p, CLOVER) for p in range(PLANTS)], plant_pose, interval=.5, days_per_second=.25,
        stock="chicken_coop/carrier/nn-training-carrier/flock controls.chicken_flock_out:world", world=7 * agents,
        grown=STOCK_TARGET[PLANT], least=MIN_STOCK[PLANT], buried=coop_life.BURIED, yard=(RUN_END, RUN_FLOOR), origin=(0., RUN_FLOOR, 0.))]


def package_rendering(folder, scene, law, defaults, assets, *, with_coop, plant_law=None, machines=(), rooms=()):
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
    placed += [*machines, *(p for room in rooms for p in room.placements)]
    if with_coop:
        placed.append(Placement("coop", chicken_coop(count=len(SPAWNS), free_roam=True), (0., 0., 0.)))
        x, y, z = MAP_POSITION
        placed += creature_view.placements((SERVICE_FACE, COOP_FLOOR, sum(SERVICE_DOOR[:2]) / 2), (x + .16, y + HEIGHT + .001, z - .06),
                                           [coop_life.NAMES[kind] for kind in sorted(coop_life.NAMES)])
        placed += coop_life.placements(len(SPAWNS), LIFE_POSE)
        placed += [Placement(f"clover_{p}_{k}_{body}", getattr(segment, body), (0., 0., 0.))
                   for p in range(PLANTS) for k, segment in enumerate(CLOVER) for body in ("stem", "leaf")]
    graph = compose(placed)
    source = {f"{kind}_{row['identity'].replace('/', '_').replace('.', '_')}": row
              for kind, rows in (("node", graph["nodes"]), ("edge", graph["edges"])) for row in rows}
    placements = []
    owners = {}
    lives = {scope: pose for scope, _, pose in coop_life.bodies(len(SPAWNS), LIFE_POSE)} if with_coop else {}
    if with_coop:
        lives.update({f"clover_{p}_{k}_{body}": plant_pose(p, k, body)
                      for p in range(PLANTS) for k in range(len(CLOVER)) for body in ("stem", "leaf")})
    controls = {}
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
            elif identity.partition("/")[0] in lives:
                owners[identity] = lives[identity.partition("/")[0]]
            elif with_coop and identity.rpartition(".")[2] in SERVICE_LEAF:
                owners[identity] = DOOR_POSE
            elif moved := next((pose for room in rooms if (pose := room.pose_of(identity))), 0):
                owners[identity] = moved
            elif body.get("creature_view_control") or body.get("power_switch") or rooms and body.get("part_role") in ("control-button", "control-knob"):
                controls[identity] = np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation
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
        for identity, vertices, normals, at, bridge in (mesh for room in rooms for mesh in room.meshes()):
            count = int(np.size(vertices))
            np.asarray(vertices, dtype="<f4").tofile(geometry)
            np.asarray(normals, dtype="<f4").tofile(geometry)
            material = entry(bridge)["studio"]
            materials.setdefault(bridge, {**profile(bridge), "studio": material})
            placements.append([offset, count, material, identity, np.eye(3).tolist(), np.asarray(at, float).tolist(),
                               -1, 0, None, None, False, identity.split("/")[1], [], None, identity, bridge])
            offset += 2 * count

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
    records = []
    if with_coop:
        x, y, z = creature_view.HEN_EYE
        hens = [(f"hen {k + 1}", 0, 1 + k, (sx + x, RUN_FLOOR + y, sz + z), creature_view.HEN_LOOK, creature_view.HEN_FACE_M)
                for k, (sx, sz) in enumerate(SPAWNS)]
        living = [*hens, *coop_life.living(len(SPAWNS), LIFE_POSE)]
        records = [*service_door_records(DOOR_POSE), coop_life.record(len(SPAWNS), LIFE_POSE), *plant_records(plant_law), *creature_view.records(graph, living), *control_records(graph, controls)]
        owner = next(node["identity"] for node in graph["nodes"] if node.get("creature_view")).rpartition("/")[0]
        data["camera_heads"] = [creature_view.camera_head(owner, hens[0])]
    document.write_text(json.dumps(data), encoding="utf-8")
    scene_file = lower_property(document, assets, folder, standalone_walk=True, pose_owners=owners)
    if rooms:
        records = [*records, *room_records(folder, graph, controls, rooms, [p[14] for p in placements], scene_file)]
    return records, scene_file


def room_records(folder, graph, meshes, rooms, identities, scene_file):
    """The records of the rooms that stand in the map with machines of their own, and in the drawn scene the screens they show."""
    lines, drawn, at = [], {}, 0
    counts = [len(room.screens()) for room in rooms]
    firsts = [sum(counts[:k]) for k in range(len(rooms))]        # each room's first screen among them all
    for line in scene_file.read_text(encoding="utf-8").splitlines():
        lines.append(line)
        if line.startswith("instance "):
            identity = identities[at]
            drawn[identity] = int(line.split()[1])
            lines += [shows for room, first in zip(rooms, firsts) if (shows := room.shown(identity, first))]
            at += 1
    if at != len(identities):
        raise ValueError(f"The scene draws {at} of {len(identities)} parts")
    for screen in (screen for room in rooms for screen in room.screens()):
        lines.append(" ".join(["panel_screen", json.dumps(screen["identity"]), *(f"{v:.9g}" for key in ("center", "right", "up", "half", "pixels") for v in screen[key]),
                               json.dumps(screen["shows"])]))
    scene_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    faces = control_records(graph, meshes, every=True)
    records = [line for line in faces if '"power"' in line]
    for room in rooms:
        records += room.records(folder, graph, drawn[room.floor_part], faces)
    return records


def control_records(graph, meshes, every=False):
    """The placed buttons a hand can press, as the house's scenes declare them: a map's own kinds, or `every` one."""
    from src.compiler.machine_studio_property_target import _package_face_controls
    from studio_property import _face_controls

    lines = []
    _package_face_controls(_face_controls(graph["nodes"], meshes, board_controls={}), {}, {},
                           lambda *words: lines.append(" ".join(map(str, words))), lambda text: json.dumps(str(text)))
    return [line for line in lines if every or '"creature_view"' in line or '"power"' in line]


def machine_collision_records(placement):
    """What a walker meets of a placed machine: the upright box round each part its document names under "collision"."""
    graph = compose([placement])
    names = placement.machine.document.get("collision") or ()
    solid = {f"{placement.name}/{name}" for name in names}
    source = {f"node_{node['identity'].replace('/', '_').replace('.', '_')}": node["identity"] for node in graph["nodes"]}
    found = set()
    for part in build_engine_mesh_instances(graph):
        identity = source.get(part.name)
        if identity not in solid:
            continue
        found.add(identity)
        points = np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation
        low, high = points.min(axis=0), points.max(axis=0)
        yield "box 0 0 " + " ".join(f"{value:.9g}" for value in (*(low + high) / 2, *(high - low) / 2)) + " 1 0 0 0 1 0 0 0 1 1 1"
    if found != solid:
        raise ValueError(f"No such solid parts in {placement.name}: {sorted(solid - found)[:4]}")


def room_collision_records(room):
    for pose, low, high in room.solids():
        low, high = np.asarray(low, float) + room.at, np.asarray(high, float) + room.at
        yield f"box {pose} 0 " + " ".join(f"{value:.9g}" for value in (*(low + high) / 2, *(high - low) / 2)) + " 1 0 0 0 1 0 0 0 1 1 1"


def coop_collision_records():
    """Static henhouse and run envelope at the coop's identity placement: solid but for the space behind the service door."""
    z0, z1, y0, y1 = SERVICE_DOOR
    top = 1.98
    spans = (((0., WIDTH), (0., y0), (0., DEPTH)), ((0., WIDTH), (y1, top), (0., DEPTH)), ((0., WIDTH), (y0, y1), (0., z0)),
             ((0., WIDTH), (y0, y1), (z1, DEPTH)), ((SERVICE_FACE + .006, WIDTH), (y0, y1), (z0, z1)))
    henhouse = [(tuple((a + b) / 2 for a, b in box), tuple((b - a) / 2 for a, b in box)) for box in spans]
    for centre, half in (
        *henhouse,
        ((0., RUN_ROOF_HEIGHT / 2, (DEPTH + RUN_END) / 2), (.04, RUN_ROOF_HEIGHT / 2, (RUN_END - DEPTH) / 2)),
        ((WIDTH, RUN_ROOF_HEIGHT / 2, (DEPTH + RUN_END) / 2), (.04, RUN_ROOF_HEIGHT / 2, (RUN_END - DEPTH) / 2)),
        ((WIDTH / 2, RUN_ROOF_HEIGHT / 2, RUN_END), (WIDTH / 2, RUN_ROOF_HEIGHT / 2, .04)),
    ):
        yield "box 0 0 " + " ".join(f"{value:.9g}" for value in (*centre, *half)) + " 1 0 0 0 1 0 0 0 1 1 0"
