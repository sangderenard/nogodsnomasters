"""Bake the moving-coil meter with Studio's Phong camera and sensor windows.

The movement is engine_toy.vu_meter_law; each requested deflection rebuilds
the actual machine mesh. The first machine-page shot solves one camera, then
every key uses that exact camera and the same Studio lighting/material rows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "turing"))
sys.path.insert(0, str(ROOT / "turing" / "examples"))
sys.path.insert(0, str(ROOT / "turing" / "examples" / "meowdoku"))

from meowdoku.obj_assets import Store
from meowdoku.studio_phong import StudioPhongSettingsHost
from meowdoku.studio_phong_bake import bake_phong_animation_regions
from engine_mesh import blackbody_emission_rgb
from machine_obj import part_obj, part_regions
from studio_parts import studio_part
from vu_meter_parts import FILAMENT_K
from vu_meter_exposure import meter_exposure_slices
import crt_bench
import incandescent_law


def entry_at(deflection):
    return studio_part("crt-whole-bench/uncabled",
                       crt_bench.whole_bench(cabled=False, needle_left=deflection))


def asset_at(entry, store):
    obj, mtl = part_obj(entry, yaw_deg=0)
    return {"digest": hashlib.sha256(obj.encode()).hexdigest(), "name": "crt-whole-bench/uncabled",
            "geometry": store._parse(obj, mtl)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--assets", type=Path, default=ROOT / "turing/build/meowdoku/web/assets.json")
    parser.add_argument("--chrome", type=Path, default=Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"))
    parser.add_argument("--width", type=int, default=800)
    parser.add_argument("--height", type=int, default=600)
    parser.add_argument("--upscale", type=int, default=1,
                        help="Phong sensor scale; stored images remain --width by --height")
    parser.add_argument("--seconds", type=float, default=0.6)
    parser.add_argument("--substeps", type=int, default=24)
    parser.add_argument("--sample-rate", type=int, default=1000)
    parser.add_argument("--bake-every", type=int, default=1,
                        help="Store every Nth managed-dt slice, plus the final slice")
    parser.add_argument("--shop-dimmer", type=float, default=0.5,
                        help="Studio lighting rack Shop lights master (default: 0.5)")
    parser.add_argument("--studio-dimmer", type=float, default=0.5,
                        help="Studio lighting rack Studio lights master (default: 0.5)")
    args = parser.parse_args()
    if (args.substeps < 2 or args.upscale < 1 or args.bake_every < 1 or
            any(not 16 <= v * args.upscale <= 2048 for v in (args.width, args.height))):
        parser.error("substeps must be >=2 and width/height * upscale must be 16..2048")
    defaults = ROOT / "turing/examples/meowdoku/deploy/studio_defaults.json"
    shot = json.loads((HERE / "bench_web/bench_shot.json").read_text())
    for flag, control in ((args.shop_dimmer, "shopDimmer"),
                          (args.studio_dimmer, "houseDimmer")):
        if flag is not None:
            if not math.isfinite(flag) or flag < 0 or flag > 1:
                parser.error("Studio main dimmers must be between 0 and 1")
            shot["lighting"]["lightingRacks"][control] = flag
    assets = json.loads(args.assets.read_text())
    default_lighting = shot["lighting"]
    material = "calibration_white"
    stride = assets["materials"]["pbr"]["floats_per_record"]
    start = assets["material_index"][material] * stride
    source_row = list(assets["materials"]["pbr"]["data"][start:start + stride])
    rated_red = blackbody_emission_rgb(FILAMENT_K, cap=float("inf"))[0]
    emission_scale = source_row[8] / rated_red
    amber = "marble_cat_eye_amber"
    amber_start = assets["material_index"][amber] * stride
    amber_row = list(assets["materials"]["pbr"]["data"][amber_start:amber_start + stride])
    amber_row[5], amber_row[6], amber_row[7] = 0.55, 1.49, 0.78
    def lighting_at(temperature_k):
        lighting = json.loads(json.dumps(default_lighting))
        row = list(source_row)
        row[8:11] = [v * emission_scale for v in blackbody_emission_rgb(temperature_k, cap=float("inf"))]
        lighting["materialEdits"] = {"version": 1, "materials": [
            {"name": material, "tables": {"pbr": {"stride": stride, "data": row}}},
            {"name": amber, "tables": {"pbr": {"stride": stride, "data": amber_row}}}]}
        return lighting
    store = Store(args.output.parent, None, ROOT / "spectral-analyzer")
    host = StudioPhongSettingsHost(chrome=args.chrome, assets=args.assets, defaults=defaults,
                                   modules=ROOT / "turing/examples/meowdoku/web", timeout=300)
    width, height = args.width * args.upscale, args.height * args.upscale
    def request(deflection, temperature_k, camera, *, machine_page=False):
        entry = entry_at(deflection)
        asset = asset_at(entry, store)
        xs = asset["geometry"]["vertices"][0::3]
        settings = {"object": shot["object"], "lighting": lighting_at(temperature_k), "camera": camera,
                    "scene": {**shot["scene"], "source_asset": asset["digest"],
                              "width": (max(xs) - min(xs)) / 0.3048}}
        phong = {"width": width, "height": height, "exposure_stops": shot["phong"]["exposure_stops"]}
        if machine_page:
            # Regions are in part_obj's source metres; Spectral's imported
            # geometry is recentered and rescaled by its loader.
            v = entry["triangles"]["vertices_m"]
            bounds = {"min": [min(v[i::3]) for i in range(3)],
                      "max": [max(v[i::3]) for i in range(3)]}
            meter = next(r for r in part_regions(entry) if r["role"] == "meter"
                         and r["id"].startswith("receiver/meter_left/"))
            phong["machine_page"] = {"regions": [meter], "obj_bounds_m": bounds,
                                      "oblique": [shot["camera"]["oblique"]] * 2,
                                      "pad": shot["phong"]["pad"],
                                      "margin": shot["phong"]["margin"]}
        return {"schema": "turing.studio-agent-request.v1", "operation": "phong",
                "settings": settings, "objAssets": [asset], "phong": phong}
    # Keep the authored CRT bench lens and film back; the two Studio rack
    # masters above determine the bake's ambient light.
    tripod = {"eye_m": [0, 0, 1], "target_m": [0, 0, 0], "fov_degrees": 18,
              "aperture_radius_m": 0.002, "focus_distance_m": 1,
              "photographic": {"lens": "custom", "focal_mm": shot["camera"]["focal_mm"],
                               "f_number": shot["camera"]["f_number"], "focus_mm": 1000,
                               "back": {"key": shot["camera"]["back"]}}}
    ambient = incandescent_law.PARAMS["lamp_ambient_k"]
    setup = request(0.0, ambient, tripod, machine_page=True)
    receipt = host.render({**setup, "phong": {**setup["phong"], "sensor_window":
                           {"x": 0, "y": 0, "width": width, "height": height}}})
    camera = receipt["machine_page"]["camera"]["resolved"]
    page = receipt["machine_page"]
    region = next(r for r in page["regions"] if r["role"] == "meter")
    bx0, by0, bx1, by1 = region["box_px"]
    pad = max(8 * args.upscale, 0.35 * (bx1 - bx0))
    raw_crop = {"x": max(0, math.floor(page["crop"]["x"] + bx0 - pad)),
                "y": max(0, math.floor(page["crop"]["y"] + by0 - pad))}
    raw_crop["width"] = min(width, math.ceil(page["crop"]["x"] + bx1 + pad)) - raw_crop["x"]
    raw_crop["height"] = min(height, math.ceil(page["crop"]["y"] + by1 + pad)) - raw_crop["y"]
    scale = args.upscale
    x0 = raw_crop["x"] // scale * scale
    y0 = raw_crop["y"] // scale * scale
    x1 = min(width, ((raw_crop["x"] + raw_crop["width"] + scale - 1) // scale) * scale)
    y1 = min(height, ((raw_crop["y"] + raw_crop["height"] + scale - 1) // scale) * scale)
    crop = {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}
    slices = meter_exposure_slices(seconds=args.seconds, substeps=args.substeps,
        sample_rate=args.sample_rate, piece_folder=ROOT / "turing/build/vu-meter-law")
    selected = [slices[i] for i in sorted(set(range(0, len(slices), args.bake_every)) | {len(slices) - 1})]
    base = request(0.0, ambient, camera)
    keys = [{"at": {"needle_left": item["needle_left"],
                    "filament_temperature_k": item["filament_temperature_k"]},
             "request": request(item["needle_left"], item["filament_temperature_k"], camera),
             "regions": [crop]} for item in selected]
    result = bake_phong_animation_regions(host, base_request=base,
        layers=[{"id": "meter", "parameters": ["needle_left", "filament_temperature_k"],
                 "blend": "replace", "keys": keys}],
        output=args.output, storage_size=(args.width, args.height), base_product=receipt)
    result["meter"] = {"scene": "crt-whole-bench/uncabled", "region": region,
                       "movement": "crt_amplifier.receiver", "column": "needle_left",
                       "lamp": "incandescent_law.lamp", "rated_temperature_k": FILAMENT_K,
                       "main_dimmers": {"shop": shot["lighting"]["lightingRacks"]["shopDimmer"],
                                        "studio": shot["lighting"]["lightingRacks"]["houseDimmer"]},
                       "rated_emission_rgb": lighting_at(FILAMENT_K)["materialEdits"]["materials"][0]["tables"]["pbr"]["data"][8:11],
                       "camera": camera, "slices": slices}
    (args.output / "animation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "keys": len(keys), "crop": crop,
                      "rated_emission_rgb": result["meter"]["rated_emission_rgb"]}))


if __name__ == "__main__":
    main()

