"""Bake the receiver's two illuminated moving-coil meters with Studio's Phong
camera and sensor windows.

Each key rebuilds the actual machine mesh with both needles at one deflection
and the lamp's filament at one temperature; each meter is a layer cropped on
its own. The first machine-page shot solves one camera, then every key uses
that exact camera and the same Studio lighting/material rows.

The pictures follow the state, not the time: a ladder of lamp temperatures
with the needles at rest, and each needle's full range with the lamp at its
rated temperature. The sequences say how the state moves, from the managed-dt
laws (crt_amplifier.receiver, incandescent_law.lamp): `warm_up` (switched on
cold) and `shut_off` (switched off hot), slice by slice, and `full_range`
(warm, each needle 0 to its stop). A page plays a sequence by looking up the
key at each slice's state.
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
import crt_amplifier
import crt_bench
import incandescent_law


#: the receiver's two illuminated meters (placements in the receiver), both baked
METERS = ("meter_left", "meter_right")


def entry_at(needle):
    """The bench with both needles at `needle` (each meter is cropped on its own)."""
    return studio_part("crt-whole-bench/uncabled",
                       crt_bench.whole_bench(cabled=False, needle_left=needle, needle_right=needle))


def asset_at(entry, store):
    obj, mtl = part_obj(entry, yaw_deg=0)
    return {"digest": hashlib.sha256(obj.encode()).hexdigest(), "name": "crt-whole-bench/uncabled",
            "geometry": store._parse(obj, mtl)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="the folder holding turing and spectral-analyzer (default: this workspace)")
    parser.add_argument("--studio", type=Path,
                        help="Studio's web modules and deploy defaults: a turing tree (default: <root>/turing)")
    parser.add_argument("--assets", type=Path, help="default: <root>/turing/build/meowdoku/web/assets.json")
    parser.add_argument("--chrome", type=Path, default=Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"))
    parser.add_argument("--width", type=int, default=800)
    parser.add_argument("--height", type=int, default=600)
    parser.add_argument("--upscale", type=int, default=1,
                        help="Phong sensor scale; stored images remain --width by --height")
    parser.add_argument("--warm-seconds", type=float, default=1.0, help="warm-up sequence length")
    parser.add_argument("--warm-slices", type=int, default=25, help="warm-up slices (Studio exposures)")
    parser.add_argument("--off-seconds", type=float, default=6.0, help="shut-off sequence length")
    parser.add_argument("--off-slices", type=int, default=60, help="shut-off slices")
    parser.add_argument("--sample-rate", type=int, default=1000)
    parser.add_argument("--lamp-keys", type=int, default=16,
                        help="pictures along the lamp's temperatures, needles at rest")
    parser.add_argument("--needle-keys", type=int, default=12,
                        help="pictures along each needle's range, lamp at rated temperature")
    parser.add_argument("--law-folder", type=Path, help="default: <root>/turing/build/vu-meter-law")
    parser.add_argument("--shop-dimmer", type=float, default=0.5,
                        help="Studio lighting rack Shop lights master (default: 0.5)")
    parser.add_argument("--studio-dimmer", type=float, default=0.5,
                        help="Studio lighting rack Studio lights master (default: 0.5)")
    args = parser.parse_args()
    if (args.upscale < 1 or args.lamp_keys < 2 or args.needle_keys < 2 or
            any(not 16 <= v * args.upscale <= 2048 for v in (args.width, args.height))):
        parser.error("lamp and needle keys must be >=2 and width/height * upscale must be 16..2048")
    root = args.root
    args.assets = args.assets or root / "turing/build/meowdoku/web/assets.json"
    args.law_folder = args.law_folder or root / "turing/build/vu-meter-law"
    studio = args.studio or root / "turing"
    defaults = studio / "examples/meowdoku/deploy/studio_defaults.json"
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
    store = Store(args.output.parent, None, root / "spectral-analyzer")
    host = StudioPhongSettingsHost(chrome=args.chrome, assets=args.assets, defaults=defaults,
                                   modules=studio / "examples/meowdoku/web", timeout=300)
    width, height = args.width * args.upscale, args.height * args.upscale
    def request(needle, temperature_k, camera, *, machine_page=False):
        entry = entry_at(needle)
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
            meters = [r for r in part_regions(entry) if r["role"] == "meter"
                      and r["id"].split("/")[1] in METERS]
            phong["machine_page"] = {"regions": meters, "obj_bounds_m": bounds,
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
    rated = incandescent_law.PARAMS["lamp_rated_temperature_k"]
    setup = request(0.0, ambient, tripod, machine_page=True)
    receipt = host.render({**setup, "phong": {**setup["phong"], "sensor_window":
                           {"x": 0, "y": 0, "width": width, "height": height}}})
    camera = receipt["machine_page"]["camera"]["resolved"]
    page = receipt["machine_page"]
    scale = args.upscale

    def crop_of(region):
        # the meter and a margin round it, on whole stored pixels
        bx0, by0, bx1, by1 = region["box_px"]
        pad = max(8 * scale, 0.35 * (bx1 - bx0))
        x0 = max(0, math.floor(page["crop"]["x"] + bx0 - pad)) // scale * scale
        y0 = max(0, math.floor(page["crop"]["y"] + by0 - pad)) // scale * scale
        x1 = min(width, (math.ceil(page["crop"]["x"] + bx1 + pad) + scale - 1) // scale * scale)
        y1 = min(height, (math.ceil(page["crop"]["y"] + by1 + pad) + scale - 1) // scale * scale)
        return {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}
    regions = {r["id"].split("/")[1]: r for r in page["regions"] if r["role"] == "meter"}
    crops = {meter: crop_of(regions[meter]) for meter in METERS}

    # The law's state over time (managed dt): warm-up from a cold lamp, shut-off
    # from one at temperature; the needles rest (no signal) through both.
    folder = Path(args.law_folder)
    rest = lambda t: 0.0   # no signal: the needles stay at rest, only the lamp's law moves
    warm_up = meter_exposure_slices(seconds=args.warm_seconds, substeps=args.warm_slices,
        sample_rate=args.sample_rate, piece_folder=folder, audio_feed=rest,
        lamp_feed=lambda t: incandescent_law.PARAMS["lamp_rated_voltage_v"], movement=False)
    shut_off = meter_exposure_slices(seconds=args.off_seconds, substeps=args.off_slices,
        sample_rate=args.sample_rate, piece_folder=folder, audio_feed=rest,
        lamp_feed=lambda t: 0.0, initial={"filament_temperature_k": rated}, movement=False)
    # What a picture depends on is the state, not the time: the lamp's ladder at
    # rest (every temperature warm-up and shut-off pass through), and the
    # needle's full range at rated temperature.
    temperatures = sorted({round(s["filament_temperature_k"], 1) for s in warm_up + shut_off} | {ambient, rated})
    if args.lamp_keys < len(temperatures):
        pick = [round(i * (len(temperatures) - 1) / (args.lamp_keys - 1)) for i in range(args.lamp_keys)]
        temperatures = [temperatures[i] for i in sorted(set(pick))]
    pin = float(crt_amplifier.VU_PIN)
    needles = [pin * i / (args.needle_keys - 1) for i in range(args.needle_keys)]
    states = [(0.0, t) for t in temperatures] + [(n, rated) for n in needles if n > 0]

    base = request(0.0, ambient, camera)
    layers = []
    for meter in METERS:
        column = f"needle_{meter.split('_')[1]}"
        layers.append({"id": meter, "parameters": [column, "filament_temperature_k"], "blend": "replace",
                       "keys": [{"at": {column: n, "filament_temperature_k": t},
                                 "request": request(n, t, camera), "regions": [crops[meter]]}
                                for n, t in states]})
    result = bake_phong_animation_regions(host, base_request=base, layers=layers,
        output=args.output, storage_size=(args.width, args.height), base_product=receipt)

    def timeline(slices):
        return [{"t0": s["t0"], "t1": s["t1"], "filament_temperature_k": s["filament_temperature_k"],
                 "lamp_current_a": s["lamp_current_a"], "needle": s["needle_left"]} for s in slices]
    result["sequences"] = {
        "warm_up": {"note": "lamp switched on cold at t=0, no signal", "slices": timeline(warm_up)},
        "shut_off": {"note": "lamp switched off at rated temperature at t=0, no signal",
                     "slices": timeline(shut_off)},
        "full_range": {"note": "lamp at rated temperature, each needle 0 to its stop",
                       "filament_temperature_k": rated, "needle": needles}}
    result["meters"] = {meter: {"region": regions[meter], "crop": crops[meter],
                                "column": f"needle_{meter.split('_')[1]}"} for meter in METERS}
    result["lamp"] = {"law": "incandescent_law.lamp", "rated_temperature_k": FILAMENT_K,
                      "ambient_k": ambient, "shared_by": list(METERS),
                      "rated_emission_rgb": lighting_at(FILAMENT_K)["materialEdits"]["materials"][0]["tables"]["pbr"]["data"][8:11]}
    result["movement"] = "crt_amplifier.receiver"
    result["scene"] = "crt-whole-bench/uncabled"
    result["camera"] = camera
    result["main_dimmers"] = {"shop": shot["lighting"]["lightingRacks"]["shopDimmer"],
                              "studio": shot["lighting"]["lightingRacks"]["houseDimmer"]}
    (args.output / "animation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "keys": len(states) * len(METERS), "crops": crops,
                      "warm_up_s": args.warm_seconds, "shut_off_s": args.off_seconds}))

if __name__ == "__main__":
    main()

