"""Lay an authored flat map with the native Walk / Collide board."""

import argparse
import json
import subprocess
from pathlib import Path

from map_service_cabinet import MAP_SERVER, cabinet_collision_records, cabinet_door_records


ENGINE = Path(__file__).resolve().parent
WORKSPACE = ENGINE.parent
TEMPLATE = ENGINE / "maps" / "flat-plane.sdl.txt"
PLAY = ENGINE / "maps" / "flat-plane.play.sdl.txt"
DEFAULT_ASSETS = WORKSPACE / "turing/build/meowdoku/web"
PLANT_LAW = WORKSPACE / "studio-game/artifacts/plant-law"      # plant_law.py <folder> compiles it
BLANK_HEAD_PORT = 18920
COOP_HEAD_PORT = 18940


def save_maps(output, builder, library, coop_canvas=None, assets=DEFAULT_ASSETS, plant_law=PLANT_LAW,
              object_catalogue=None, shared=False, mounted_canvases=(), video_rack=False,
              blank_head_port=BLANK_HEAD_PORT, bench_line=False, fabricator_play_set=False,
              card_diagnostic_bench=False, diagnostic_bench_table=None, ups_chip_products=None):
    import graph_physics  # Make the canonical Turing checkout visible.
    from src.compiler.abstract_ui_physics import (
        compile_symbolic_world_physics_c,
        symbolic_world_physics_equations,
    )

    from blank_map_render import COOP_POSES, coop_collision_records, package_rendering
    from chicken_coop import RUN_FLOOR

    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if object_catalogue is None:
        object_catalogue = output / "machine-source-objects"
        from machine_object_export import export

        export(object_catalogue, (ENGINE, WORKSPACE / "turing/examples"))
    elif not Path(object_catalogue).is_dir():
        raise ValueError(f"Machine Sim object directory does not exist: {object_catalogue}")
    law = compile_symbolic_world_physics_c().compile(output / "physics")
    defaults = {parameter.name: parameter.default for parameter in symbolic_world_physics_equations().parameters}
    records = TEMPLATE.read_text(encoding="utf-8").splitlines()
    records.extend(cabinet_collision_records())
    binary = law.library_path.as_posix()
    records.append(f"physics {json.dumps(binary)} {json.dumps(law.name)}")
    records.extend(f"input {name} {defaults.get(name, 0.)}" for name in law.input_names)
    records.extend(f"output {name}" for name in law.output_names)

    play = PLAY.read_text(encoding="utf-8").splitlines()
    if diagnostic_bench_table is not None and not card_diagnostic_bench:
        raise ValueError("Use the diagnostic instrument table with the card diagnostic bench")
    mounts = [f"map_mount_canvas {json.dumps(name)} {json.dumps(Path(path).resolve(strict=True).as_posix())}"
              for name, path in mounted_canvases]

    def save(name, scene_records, head_port, *, with_coop=False):
        folder = output / f"{name}.render"
        door_pose = COOP_POSES if with_coop else 1
        scene_records = [f"poses {door_pose + 2}" if line.startswith("poses ") else line for line in scene_records]
        scene_only, render_scene = package_rendering(folder, scene_records, law, defaults, assets, with_coop=with_coop,
                                                    plant_law=plant_law, object_catalogue=object_catalogue, shared=shared,
                                                    cabinet_pose=door_pose,
                                                    fabricator_play_set=fabricator_play_set and not with_coop,
                                                    card_diagnostic_bench=card_diagnostic_bench and not with_coop,
                                                    diagnostic_bench_table=None if with_coop else diagnostic_bench_table,
                                                    ups_chip_products=ups_chip_products)
        rendered = render_scene.read_text(encoding="utf-8").splitlines()
        render_records = [line for line in rendered if line.startswith(
            ("sun ", "map_object_class ", "map_object ", "map_unit ", "panel_screen "))]
        if card_diagnostic_bench and not with_coop:
            from card_diagnostic_bench import bench_control_records, cable_factory_records, scope_spawn

            camera_record = scope_spawn(rendered)
            scene_records = [camera_record if line.startswith("camera ") else line for line in scene_records]
            render_records.extend(bench_control_records(scene_only, rendered))
            if diagnostic_bench_table is not None:
                render_records.extend(cable_factory_records(folder, rendered))
        if any(line.startswith("poses ") for line in scene_only):
            scene_records = [line for line in scene_records if not line.startswith("poses ")]
        scene = output / f"{name}.sdl.txt"
        if with_coop:
            play_records = [
                'map_joystick_reader "Service cabinet/Joystick Reader" "Service cabinet/Game I/O"',
                'map_av_dish "Service cabinet/AV"',
                *play,
            ]
        else:
            old_walker = "Service cabinet/Walk and Collide"
            walker = f"{MAP_SERVER}/Walk and Collide"
            scene_records = [f'map_machine "{MAP_SERVER}"' if line.startswith("map_machine ")
                             else line.replace(old_walker, walker) for line in scene_records]
            play_records = [line.replace(old_walker, walker)
                            .replace("Service cabinet/pose_output", f"{MAP_SERVER}/pose_output")
                            for line in play if not line.startswith("map_compute_fiber ")]
        bench = ()
        if bench_line and video_rack and not with_coop:
            from cooling_parts import MAINS_NOMINAL_V

            bench = (f"map_blank_rack_line {MAINS_NOMINAL_V:g}",)
        scene.write_text("\n".join([*scene_records, *scene_only, *cabinet_door_records(door_pose), *render_records, *play_records,
                                    *bench, *(() if with_coop else mounts), f"map_native_head_peer {head_port}"]) + "\n",
                         encoding="utf-8")
        canvas = output / f"{name}.canvas"
        subprocess.run([str(builder), str(scene), str(folder), str(library), str(canvas), "--blank-map"], check=True)
        return canvas

    name = "fabricator-map" if fabricator_play_set else "blank-map"
    if card_diagnostic_bench:
        name = "card-diagnostic-map"
    blank = save(name, records, blank_head_port)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--builder", type=Path,
                        default=WORKSPACE / "studio-game/build-next/Release/nodus_house_build.exe")
    parser.add_argument("--library", type=Path, default=WORKSPACE / "nodus/module_library")
    parser.add_argument("--coop-canvas", type=Path)
    parser.add_argument("--video-rack", action="store_true", help="Use with --bench-line. Blank always fits the video rack.")
    parser.add_argument("--fabricator-play-set", action="store_true",
                        help="Place the Fabricator rack, sheet cutter, brake and design workbench on Blank")
    parser.add_argument("--card-diagnostic-bench", action="store_true",
                        help="Fabricate and place the tone panel and diagnostic instruments on Blank")
    parser.add_argument("--diagnostic-bench-table", type=Path,
                        help="Mount the diagnostic instruments from a compiled Nodus machine bench table")
    parser.add_argument("--bench-line", action="store_true", help="Use nominal line voltage at the isolated rack rockers")
    parser.add_argument("--ups-chip-products", type=Path, help="Reuse the compiled UPS board's chip manifest")
    parser.add_argument("--head-port", type=int, default=BLANK_HEAD_PORT, help="Base loopback port for the Blank Play head")
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS, help="Marble Studio asset directory")
    catalogue_source = parser.add_mutually_exclusive_group()
    catalogue_source.add_argument("--object-catalogue", type=Path, help="Directory of Machine Sim object definitions")
    catalogue_source.add_argument("--download-object-catalogue", type=Path, metavar="NEW_DIRECTORY",
                                  help="Fetch the signed-in Meowdoku account's approved definition files before laying the map")
    parser.add_argument("--shared", action="store_true", help="Require Meowdoku approval for catalogue placement")
    parser.add_argument("--mount-canvas", action="append", nargs=2, default=[], metavar=("MACHINE", "CANVAS"),
                        help="Mount a saved machine canvas in the blank map")
    parser.add_argument("--studio-cabinet", action="store_true",
                        help="Export the cabinet shell and installed equipment for authoring")
    args = parser.parse_args()
    if args.download_object_catalogue:
        import graph_physics  # Make the canonical Turing checkout visible.
        from examples.meowdoku.machine_catalogue_client import download

        download(args.download_object_catalogue)
        args.object_catalogue = args.download_object_catalogue
        args.shared = True
    save_maps(args.output, args.builder.resolve(), args.library.resolve(), args.coop_canvas, args.assets.resolve(),
              object_catalogue=args.object_catalogue, shared=args.shared,
              mounted_canvases=args.mount_canvas, video_rack=args.video_rack, blank_head_port=args.head_port,
              bench_line=args.bench_line, fabricator_play_set=args.fabricator_play_set,
              card_diagnostic_bench=args.card_diagnostic_bench,
              diagnostic_bench_table=args.diagnostic_bench_table,
              ups_chip_products=args.ups_chip_products)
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
