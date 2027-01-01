"""Build a bench's machine product: its origin, then its web page.

The origin (turing `machine_product`, docs/MACHINE_PRODUCT_CONTRACT.md) is
written from the machine alone (machine_origin.write_origin), with its
photographs as its views; the web target (turing `machine_web_target`)
reads the origin and nothing else. The photographs are the machine page's
(Studio's Phong host, the lighting of bench_web/bench_shot.json), front and
back, the bench without its cables: the page draws the cables.

usage: python build_bench_page.py <turing root> <page folder> <turing revision>
                                  <bench key> <cache folder> [<photo folder>]
Writes the origin under <cache>/origins/<bench key> and the page under
<page folder>. `photo folder` holds <bench key>.front/.back .png and .json to
use; omitted, the photographs are taken (Chrome, Studio's web modules) into
the cache, under a digest of engine_toy's sources and the shot, and reused.
"""

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def photograph(turing_root, key, yaw, out_stem):
    """The bench's machine-page photograph from one side (Studio Phong): the
    part and size crt_bench.PAGE_PHOTOGRAPHS names for it, or its uncabled
    form at the shot's size."""
    import os
    os.environ["ENGINE_TOY_ROOT"] = str(HERE)
    turing_root = Path(turing_root)
    sys.path[:0] = [str(turing_root / "examples"), str(turing_root / "examples" / "meowdoku")]
    from meowdoku import obj_assets
    sys.path.insert(0, str(HERE))
    import crt_bench
    page = crt_bench.PAGE_PHOTOGRAPHS.get(key, {})
    part = page.get("part", f"{key}/uncabled")
    source = obj_assets.studio_part_source({"name": part, "studio_part": part, "yaw_deg": yaw})
    from meowdoku.studio_phong import StudioPhongSettingsHost

    host = StudioPhongSettingsHost(
        chrome=os.environ.get("STUDIO_CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe"),
        assets=str(turing_root / "build" / "meowdoku" / "web" / "assets.json"),
        defaults=str(turing_root / "examples" / "meowdoku" / "deploy" / "studio_defaults.json"),
        timeout=240, modules=str(turing_root / "examples" / "meowdoku" / "web"))
    try:
        image, mapping = machine_photo(turing_root, host, part, source["obj"], source["mtl"], page, yaw=yaw)
    finally:
        host.close()
    image.save(f"{out_stem}.png")
    Path(f"{out_stem}.json").write_text(json.dumps(mapping, indent=1))


def machine_photo(turing_root, host, part, obj, mtl, page, *, yaw=0., mapped=None, spectral_root=None, geometry=None, request_file=None):
    """Render and crop a machine page with Marble Studio's original Phong host."""
    import base64
    import io
    import os
    from tempfile import TemporaryDirectory
    from PIL import Image
    from meowdoku import obj_assets, studio_phong

    shot = json.loads((HERE / "bench_web" / "bench_shot.json").read_text())
    spectral_root = spectral_root or Path(os.environ.get("SPECTRAL_ANALYZER_ROOT", turing_root.parent / "spectral-analyzer"))
    if geometry is None:
        with TemporaryDirectory() as scratch:
            store = obj_assets.Store(Path(scratch), None, spectral_root)
            geometry = store._parse(obj, mtl)
        sha = hashlib.sha256(obj.encode()).hexdigest()
    else:
        # A machine already has a native triangle stream. Reuse it intact
        # for reference shots without baking it through text a second time.
        sha = hashlib.sha256(json.dumps(geometry,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    if (decimals := page.get("position_decimals")) is not None:
        import numpy as np
        original = np.asarray(geometry["vertices"]).reshape(-1,3,3)
        triangles = np.round(original,decimals)
        cross = np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
        collapsed = np.linalg.norm(cross,axis=1)<=1.e-16
        triangles[collapsed] = original[collapsed]
        geometry["vertices"] = triangles.ravel().tolist()
    if mapped is None:
        mapped = obj_assets.studio_part_regions({"studio_part": part, "yaw_deg": yaw}, sha)
    xs = geometry["vertices"][0::3]
    camera = shot["camera"]
    lighting = {**shot["lighting"], "table": {**shot["lighting"]["table"], **page.get("table", {})}}
    settings = {"object": shot["object"], "lighting": lighting,
                "scene": {**shot["scene"], "source_asset": sha, "width": (max(xs) - min(xs)) / 0.3048,
                          "placement": page.get("placement", shot["scene"]["placement"])},
                "camera": {"eye_m": [0, 0, 1], "target_m": [0, 0, 0], "fov_degrees": 18,
                           "aperture_radius_m": 0.002, "focus_distance_m": 1,
                           "photographic": {"lens": "custom", "focal_mm": page.get("focal_mm", camera["focal_mm"]),
                                            "f_number": page.get("f_number", camera["f_number"]), "focus_mm": 1000,
                                            "back": {"key": camera["back"]}}}}
    phong = shot["phong"]
    request = {"schema": "turing.studio-agent-request.v1", "operation": "phong", "settings": settings,
               "objAssets": [{"digest": sha, "name": part, "source_sha256": sha, "geometry": geometry}],
               "phong": {"width": page.get("width", phong["width"]), "height": page.get("height", phong["height"]),
                         "exposure_stops": page.get("exposure_stops", phong["exposure_stops"]),
                         "reference_lights": page.get("reference_lights", False),
                         "machine_page": {**mapped, "oblique": [page.get("oblique", camera["oblique"])] * 2,
                                          "pad": phong["pad"], "margin": phong["margin"]}}}
    if request_file is not None:
        with Path(request_file).open("w", encoding="utf8") as stream:
            json.dump(request, stream, separators=(",", ":"), allow_nan=False)
    if max(request["phong"]["width"], request["phong"]["height"]) <= studio_phong.MAX_RASTER:
        product = getattr(host, "render_product", host.render)(request)
        return Image.open(io.BytesIO(base64.b64decode(product["blob"]))).convert("RGB"), product["machine_page"]
    # a sensor past one raster: drawn in tiles, joined, then cropped to the
    # machine page (its crop and regions are in the whole sensor's pixels)
    image, machine_page = studio_phong.render_tiled(host, request)
    crop = machine_page["crop"]
    return image.crop((crop["x"], crop["y"], crop["x"] + crop["width"], crop["y"] + crop["height"])), machine_page


#: the widest a view's picture is kept (the wide view is scaled down to it; a
#: cabinet or interior view keeps its photograph's pixels up to it)
VIEW_WIDTH = 1600


def cut_views(side, image, regions):
    """One side's views from its photograph: the whole picture (scaled to
    VIEW_WIDTH), and each frame the machine declares (its "view" regions: a
    rack's cabinet, its interior, scrolled), cut from the same pixels with the
    regions whose centre it holds. [(name, image, regions, scroll)]"""
    frames = [r for r in regions if r["role"] == "view"]
    regions = [r for r in regions if r["role"] != "view"]

    def view(name, box, scroll):
        x0, y0, x1, y1 = box
        k = min(1.0, VIEW_WIDTH / (x1 - x0))
        cut = image.crop((x0, y0, x1, y1))
        if k < 1.0:
            cut = cut.resize((round((x1 - x0) * k), round((y1 - y0) * k)))
        held = []
        for r in regions:
            bx0, by0, bx1, by1 = r["box_px"]
            if x0 <= 0.5 * (bx0 + bx1) <= x1 and y0 <= 0.5 * (by0 + by1) <= y1:
                held.append({**r, "box_px": [(bx0 - x0) * k, (by0 - y0) * k, (bx1 - x0) * k, (by1 - y0) * k]})
        return name, cut, held, scroll

    out = [view(side, (0, 0, *image.size), False)]
    for f in frames:
        fx0, fy0, fx1, fy1 = f["box_px"]
        m = 0.02 * max(fx1 - fx0, fy1 - fy0)
        box = (max(0, round(fx0 - m)), max(0, round(fy0 - m)),
               min(image.size[0], round(fx1 + m)), min(image.size[1], round(fy1 + m)))
        out.append(view(f"{side} {f['name']}", box, f["scroll"]))
    return out


def views(turing_root, key, cache, photos=None):
    """The bench's front and back photographs as origin views, and the views
    cut from them."""
    import io

    from PIL import Image

    # kept in the cache by everything the photograph depends on: the parts'
    # sources and the shot
    shape = hashlib.sha256()
    for f in sorted(HERE.glob("*.py")) + [HERE / "bench_web" / "bench_shot.json"]:
        shape.update(f.read_bytes())
    photos = Path(photos) if photos else Path(cache) / "photos" / shape.hexdigest()[:16]
    photos.mkdir(parents=True, exist_ok=True)
    out = []
    for side, yaw in (("front", 0.0), ("back", 180.0)):
        stem = photos / f"{key.replace('/', '_')}.{side}"
        if not Path(f"{stem}.json").exists():
            photograph(turing_root, key, yaw, stem)
        page = json.loads(Path(f"{stem}.json").read_text())
        for name, image, regions, scroll in cut_views(side, Image.open(f"{stem}.png").convert("RGB"),
                                                      page["regions"]):
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=82)
            out.append({"name": name, "width": image.size[0], "height": image.size[1], "scroll": scroll,
                        "regions": regions, "image": buffer.getvalue()})
    return out


def main(turing_root, out, revision, key, cache, photos=None):
    sys.path[:0] = [str(HERE), str(turing_root)]
    import machine_origin
    import studio_parts
    from src.compiler.machine_web_target import build_web_target

    machine = studio_parts.instrument_builders()[key]()
    origin = Path(cache) / "origins" / key.replace("/", "_")
    machine_origin.write_origin(machine, origin, views(turing_root, key, cache, photos))
    build_web_target(origin, out, revision, Path(cache) / "stages")


if __name__ == "__main__":
    main(*sys.argv[1:7])
