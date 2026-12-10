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


def views(turing_root, key, cache, photos=None):
    """The bench's front and back photographs as origin views."""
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
        buffer = io.BytesIO()
        Image.open(f"{stem}.png").convert("RGB").save(buffer, "JPEG", quality=82)
        out.append({"name": side, "width": page["width"], "height": page["height"],
                    "regions": page["regions"], "image": buffer.getvalue()})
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
