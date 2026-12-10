"""Build a bench's web page: its instruments' laws compiled to WebAssembly,
its machine page (AbstractUI, over Studio Phong photographs of the bench),
and the runtime that runs the laws from the page's controls and cables.

One builder for any bench of machines: everything comes from the bench's
graph. bench_package says which stages run how; each kind's stage is
compiled once (build_crt_scope_page.compile_stage), however many of that
kind stand on the bench, and kept in a cache keyed by the law's source, the
compiler revision and the batch size, so a rebuild compiles only what
changed. The photographs are the machine page's (Studio's Phong host, the
lighting of bench_web/bench_shot.json), front and back, the bench without
its cables: the page draws the cables.

Writes, under the page folder:
  index.html                the machine page; its runtime is bench_page.js
  bench.json                the bench package, with `compiled` (each stage
                            key's manifest entry), each screen's draw
                            manifest and panel, and `initial_media`
  stages/                   the compiled stages
  media/                    the media the page starts with (a test card in
                            the raster source's frame store)
  bench_page.js, bench_worker.js, bench_core.js, bench_host.js, bench_audio.js,
  scope_core.js, turing-wasm-shell.js

usage: python build_bench_page.py <turing root> <page folder> <turing revision>
                                  <bench key> <cache folder> [<photo folder>]
`photo folder` holds <bench key>.front/.back .png and .json to use; omitted,
the photographs are taken (Chrome, Studio's web modules) into the cache,
under a digest of engine_toy's sources and the shot, and reused.
"""

import hashlib
import importlib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _digest(module_name, stage, revision, batch_rows):
    """A compiled stage's cache name: its law (the stage's equations, exactly),
    the compiler's revision and its batch. A change to its module that leaves
    the law as it was (a declaration, a helper) compiles nothing."""
    import sympy as sp
    h = hashlib.sha256()
    h.update(sp.srepr(importlib.import_module(module_name).stage_laws()[stage]).encode())
    h.update(f"{revision}|{batch_rows}".encode())
    return h.hexdigest()[:16]


def compile_kinds(package, out, revision, cache):
    """Each stage key once, from the cache or compiled into it."""
    import build_crt_scope_page as scope_build
    compiled = {}
    for step in package["steps"]:
        key = step["key"]
        if key in compiled:
            continue
        batch = (scope_build.BATCH_ROWS.get(step["stage"]) if step["run"] == "texel"
                 else package["frame"] if step["run"] == "frame" else None)
        cached = Path(cache) / f"{key}.{_digest(step['module'], step['stage'], revision, batch)}"
        if not (cached / "entry.json").exists():
            entry = scope_build.compile_stage(
                step["module"], step["stage"], rows="texel" if step["run"] == "texel" else "sample",
                recurrence=step["run"] == "sample", batch_rows=batch, out=cached, name=key)
            (cached / "entry.json").write_text(json.dumps(entry, indent=1))
        entry = json.loads((cached / "entry.json").read_text())
        for f in (cached / "stages").iterdir():
            shutil.copyfile(f, Path(out) / "stages" / f.name)
        compiled[key] = entry
    return compiled



def photograph(turing_root, key, yaw, out_stem):
    """The bench's machine-page photograph from one side (Studio Phong)."""
    import base64
    import os
    import tempfile
    os.environ["ENGINE_TOY_ROOT"] = str(HERE)
    turing_root = Path(turing_root)
    sys.path[:0] = [str(turing_root / "examples"), str(turing_root / "examples" / "meowdoku")]
    from meowdoku import obj_assets
    from meowdoku.studio_phong import StudioPhongSettingsHost
    shot = json.loads((HERE / "bench_web" / "bench_shot.json").read_text())
    part = f"{key}/uncabled"
    source = obj_assets.studio_part_source({"name": part, "studio_part": part, "yaw_deg": yaw})
    store = obj_assets.Store(Path(tempfile.mkdtemp()), None,
                             Path(os.environ.get("SPECTRAL_ANALYZER_ROOT", turing_root.parent / "spectral-analyzer")))
    geometry = store._parse(source["obj"], source["mtl"])
    sha = hashlib.sha256(source["obj"].encode()).hexdigest()
    mapped = obj_assets.studio_part_regions({"studio_part": part, "yaw_deg": yaw}, sha)
    xs = geometry["vertices"][0::3]
    camera = shot["camera"]
    settings = {"object": shot["object"], "lighting": shot["lighting"],
                "scene": {**shot["scene"], "source_asset": sha, "width": (max(xs) - min(xs)) / 0.3048},
                "camera": {"eye_m": [0, 0, 1], "target_m": [0, 0, 0], "fov_degrees": 18,
                           "aperture_radius_m": 0.002, "focus_distance_m": 1,
                           "photographic": {"lens": "custom", "focal_mm": camera["focal_mm"],
                                            "f_number": camera["f_number"], "focus_mm": 1000,
                                            "back": {"key": camera["back"]}}}}
    phong = shot["phong"]
    request = {"schema": "turing.studio-agent-request.v1", "operation": "phong", "settings": settings,
               "objAssets": [{"digest": sha, "name": part, "source_sha256": sha, "geometry": geometry}],
               "phong": {"width": phong["width"], "height": phong["height"],
                         "exposure_stops": phong["exposure_stops"],
                         "machine_page": {**mapped, "oblique": [camera["oblique"]] * 2,
                                          "pad": phong["pad"], "margin": phong["margin"]}}}
    host = StudioPhongSettingsHost(
        chrome=os.environ.get("STUDIO_CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe"),
        assets=str(turing_root / "build" / "meowdoku" / "web" / "assets.json"),
        defaults=str(turing_root / "examples" / "meowdoku" / "deploy" / "studio_defaults.json"),
        timeout=240, modules=str(turing_root / "examples" / "meowdoku" / "web"))
    product = host.render(request)
    Path(f"{out_stem}.png").write_bytes(base64.b64decode(product["blob"]))
    Path(f"{out_stem}.json").write_text(json.dumps(product["machine_page"], indent=1))


def main(turing_root, out, revision, key, cache, photos=None):
    sys.path[:0] = [str(HERE), str(turing_root)]
    import base64
    import io

    from PIL import Image

    import bench_package
    import studio_parts
    import machine_page_model
    from src.compiler.abstract_ui_machine_page import project_machine_page
    from src.compiler.wasm_core_product import shell_source

    out = Path(out)
    (out / "stages").mkdir(parents=True, exist_ok=True)
    (out / "media").mkdir(exist_ok=True)
    machine = studio_parts.instrument_builders()[key]()
    package = bench_package.bench_package(machine)
    package["compiled"] = compile_kinds(package, out, revision, cache)
    for screen in package["screens"]:
        p = screen["placement"]
        screen["manifest"] = {"stages": [{**package["compiled"][s["key"]], "stage": s["stage"]}
                                         for s in package["steps"] if s["placement"] == p]}
        screen["panel"] = {"samples": screen["samples"], "grid": screen["grid"], "span": screen["span"],
                           "params": {**package["shared_values"], **package["columns"][p]},
                           "controls": []}
    package["initial_media"] = {}
    for name, spec in package["media"].items():
        if spec.get("start"):
            module = importlib.import_module(spec["start"]["module"])
            file, write = module.MEDIA_START[spec["setting"]]
            write(out / "media" / file)
            package["initial_media"][name] = f"media/{file}"
    for screen in package["screens"]:
        shutil.copyfile(HERE / screen["draw"], out / Path(screen["draw"]).name)
        screen["draw"] = Path(screen["draw"]).name
    package["compiler"] = {"repository": "turing", "revision": revision,
                           "entry": "compile_symbolic_program -> emit_ssa_function_to_wasm",
                           "work_contract": "deploy", "trig_solver": "continuous"}
    # the network: the bench's processes and FIFOs as a Nodus canvas
    import bench_canvas
    import machine_page_model
    model = machine_page_model.bench_page_model(machine)
    canvas, contacts = bench_canvas.bench_canvas(package, model["cables"])
    (out / "bench.canvas").write_text(canvas, encoding="utf-8")
    package["kpn"] = {"canvas": "bench.canvas", "contacts": contacts}
    (out / "bench.json").write_text(json.dumps(package, indent=1))

    # the machine page over the bench's photographs
    # kept in the cache by everything the photograph depends on: the parts'
    # sources and the shot
    shape = hashlib.sha256()
    for f in sorted(HERE.glob("*.py")) + [HERE / "bench_web" / "bench_shot.json"]:
        shape.update(f.read_bytes())
    photos = Path(photos) if photos else Path(cache) / "photos" / shape.hexdigest()[:16]
    photos.mkdir(parents=True, exist_ok=True)
    views = []
    for side, yaw in (("front", 0.0), ("back", 180.0)):
        stem = photos / f"{key.replace('/', '_')}.{side}"
        if not Path(f"{stem}.json").exists():
            photograph(turing_root, key, yaw, stem)
        page = json.loads(Path(f"{stem}.json").read_text())
        buffer = io.BytesIO()
        Image.open(f"{stem}.png").convert("RGB").save(buffer, "JPEG", quality=82)
        views.append({"name": side, "width": page["width"], "height": page["height"],
                      "regions": page["regions"],
                      "image": "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()})
    setup = machine.build_graph().get("setup", {})
    unknown = sorted(set(setup) - set(model["settings"]))
    if unknown:
        raise ValueError(f"{key}: its setup names settings it does not have: {unknown}")
    model["settings"].update(setup)
    project_machine_page(model, views, runtime="bench_page.js").write(out / "index.html")

    for f in ("bench_page.js", "bench_worker.js", "bench_core.js", "bench_host.js", "bench_audio.js"):
        shutil.copyfile(HERE / "bench_web" / f, out / f)
    (out / "turing-wasm-shell.js").write_text(shell_source(), encoding="utf-8")
    print(f"wrote {out}: {len(package['compiled'])} compiled stages, "
          f"{sum(e['bytes'] + e.get('batch', {}).get('bytes', 0) for e in package['compiled'].values())} B")


if __name__ == "__main__":
    main(*sys.argv[1:7])
