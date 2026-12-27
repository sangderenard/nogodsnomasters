"""Lay an authored flat map with the native Walk / Collide board."""

import argparse
import json
import subprocess
from pathlib import Path

from map_service_cabinet import cabinet_collision


ENGINE = Path(__file__).resolve().parent
WORKSPACE = ENGINE.parent
TEMPLATE = ENGINE / "maps" / "flat-plane.sdl.txt"
PLAY = ENGINE / "maps" / "flat-plane.play.sdl.txt"
DEFAULT_ASSETS = WORKSPACE / "turing/build/meowdoku/web"
PLANT_LAW = WORKSPACE / "studio-game/artifacts/plant-law"      # plant_law.py <folder> compiles it
BLANK_HEAD_PORT = 18920
COOP_HEAD_PORT = 18940


def save_maps(output, builder, library, coop_canvas=None, assets=DEFAULT_ASSETS, plant_law=PLANT_LAW,
              mounted_canvases=()):
    import graph_physics  # Make the canonical Turing checkout visible.
    from src.compiler.abstract_ui_physics import (
        compile_symbolic_world_physics_c,
        symbolic_world_physics_equations,
    )

    from blank_map_render import COOP_POSES, coop_collision_records, package_rendering
    from chicken_coop import RUN_FLOOR

    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    law = compile_symbolic_world_physics_c().compile(output / "physics")
    defaults = {parameter.name: parameter.default for parameter in symbolic_world_physics_equations().parameters}
    records = TEMPLATE.read_text(encoding="utf-8").splitlines()
    centre, half_extent = cabinet_collision()
    bounds = " ".join(f"{value:.9g}" for value in (*centre, *half_extent))
    records.append(f"box 0 0 {bounds} 1 0 0 0 1 0 0 0 1 1 0")
    binary = law.library_path.as_posix()
    records.append(f"physics {json.dumps(binary)} {json.dumps(law.name)}")
    records.extend(f"input {name} {defaults.get(name, 0.)}" for name in law.input_names)
    records.extend(f"output {name}" for name in law.output_names)

    play = PLAY.read_text(encoding="utf-8").splitlines()

    mounts = [f"map_mount_canvas {json.dumps(name)} {json.dumps(Path(path).resolve(strict=True).as_posix())}"
              for name, path in mounted_canvases]
    def save(name, scene_records, head_port, *, with_coop=False):
        folder = output / f"{name}.render"
        scene_only, render_scene = package_rendering(folder, scene_records, law, defaults, assets, with_coop=with_coop, plant_law=plant_law)
        sunlight = next(line for line in render_scene.read_text(encoding="utf-8").splitlines() if line.startswith("sun "))
        scene = output / f"{name}.sdl.txt"
        regions = () if with_coop else blank_region_records(scene_records)
        scene.write_text("\n".join([*scene_records, *regions, *scene_only, sunlight, *play, *(() if with_coop else mounts), f"map_native_head_peer {head_port}"]) + "\n",
                         encoding="utf-8")
        canvas = output / f"{name}.canvas"
        subprocess.run([str(builder), str(scene), str(folder), str(library), str(canvas), "--blank-map"], check=True)
        return canvas

    blank = save("blank-map", records, BLANK_HEAD_PORT)
    if coop_canvas is None:
        return blank, None
    coop_file = Path(coop_canvas).resolve(strict=True).as_posix()
    coop = [f"poses {COOP_POSES}" if line.startswith("poses ") else line for line in records]
    coop.extend(coop_collision_records())
    coop.append(f'map_mount_canvas "Chicken coop" {json.dumps(coop_file)}')
    coop.append(f'map_flock_placement "chicken_coop/carrier/nn-training-carrier/flock controls" 0 {RUN_FLOOR} 0')
    coop.append('map_cable "@Chicken coop.*:hen_poses > @Service cabinet/Walk and Collide.walk_collide:edits" '
                '"bytes 144 slots 64 empty skip"')
    placed = save("coop-map", coop, COOP_HEAD_PORT, with_coop=True)
    return blank, placed


def blank_region_records(scene_records):
    """Use the map's authored support and fitted cabinet envelope."""
    from map_service_cabinet import FRONT, HALF_WIDTH, HEIGHT, MAP_POSITION, REAR

    surface = next(line.split() for line in scene_records if line.startswith("surface "))
    origin, end_u, end_v = (tuple(map(float, surface[i:i + 3])) for i in (1, 4, 7))
    last = tuple(u + v - x for u, v, x in zip(end_u, end_v, origin, strict=True))
    corners = tuple(zip(origin, end_u, end_v, last, strict=True))
    plane = (*map(min, corners), *map(max, corners))
    x, y, z = MAP_POSITION
    cabinet = (x - HALF_WIDTH, y, z + REAR, x + HALF_WIDTH, y + HEIGHT, z + FRONT)
    plane_bounds = " ".join(map(repr, plane))
    cabinet_bounds = " ".join(map(repr, cabinet))
    return (f'map_place "Plane" {plane_bounds}',
            f'map_place "Service case" {cabinet_bounds}',
            f'map_placement_bounds "Service cabinet/Render rack" {cabinet_bounds}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--builder", type=Path,
                        default=WORKSPACE / "studio-game/build-next/Release/nodus_house_build.exe")
    parser.add_argument("--library", type=Path, default=WORKSPACE / "nodus/module_library")
    parser.add_argument("--coop-canvas", type=Path)
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS, help="Marble Studio asset directory")
    parser.add_argument("--studio-cabinet", action="store_true",
                        help="Export the cabinet shell and installed equipment for authoring")
    parser.add_argument("--mount-canvas", action="append", nargs=2, default=[], metavar=("MACHINE", "CANVAS"),
                        help="Mount a saved machine canvas in the blank map")
    args = parser.parse_args()
    save_maps(args.output, args.builder.resolve(), args.library.resolve(), args.coop_canvas, args.assets.resolve(),
              mounted_canvases=args.mount_canvas)
    if args.studio_cabinet:
        from machine_obj import part_scene_archive
        from map_service_cabinet import cabinet_shell, map_service_cabinet
        from studio_parts import studio_part

        shell = studio_part("map-service-cabinet", cabinet_shell())
        (args.output / "map-service-cabinet.scene.zip").write_bytes(part_scene_archive(shell))
        graph = map_service_cabinet().build_graph()
        (args.output / "map-service-cabinet.machine.json").write_text(json.dumps(graph), encoding="utf-8")


if __name__ == "__main__":
    main()
