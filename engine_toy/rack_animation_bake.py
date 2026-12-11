"""Bake real CRT-rack knob poses and LCD glyphs through Marble Studio Phong.

Each key rebuilds the machine graph, imports its OBJ into the Studio, and
captures a sensor window with the same resolved camera and full lens pass.
The glyph atlas is per physical slot: a consumer composes seven selected
images over the all-off rack image for each tone generator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TURING_ROOT = Path(os.environ.get("MARBLE_TURING_ROOT", ROOT / "turing"))
SPECTRAL_ROOT = Path(os.environ.get("MARBLE_SPECTRAL_ROOT", ROOT / "spectral-analyzer"))
sys.path[:0] = [str(HERE), str(TURING_ROOT),
                str(TURING_ROOT / "examples"), str(TURING_ROOT / "examples" / "meowdoku")]

from meowdoku.obj_assets import Store
from meowdoku.studio_phong import StudioPhongSettingsHost
from meowdoku.studio_phong_bake import bake_phong_animation_regions

import crt_bench
import lcd_digits
import disk_led_exposure
import rack_control_pose
from machine_obj import part_obj, part_regions
from studio_parts import studio_part


BLANK = " " * lcd_digits.SLOT_COUNT
CHANNELS = ("tone_ch1", "tone_ch2")
GLYPHS = "0123456789 "


def entry_at(*, control_angles=None, lcd_glyphs=None, lcd_k=None):
    glyphs = {**dict.fromkeys(CHANNELS, BLANK), **(lcd_glyphs or {})}
    return studio_part("crt-whole-bench/uncabled",
                       crt_bench.whole_bench(cabled=False, control_angles=control_angles,
                                             lcd_glyphs=glyphs, lcd_k=lcd_k))


def asset_at(entry, store):
    obj, mtl = part_obj(entry)
    return {"digest": hashlib.sha256(obj.encode()).hexdigest(),
            "name": "crt-whole-bench/uncabled", "geometry": store._parse(obj, mtl)}


def aligned_crop(page, region_id, width, height, scale, pad_px):
    region = next(r for r in page["regions"] if r["id"] == region_id)
    x0, y0, x1, y1 = region["box_px"]
    ox, oy = page["crop"]["x"], page["crop"]["y"]
    left = max(0, math.floor(ox + x0 - pad_px))
    top = max(0, math.floor(oy + y0 - pad_px))
    right = min(width, math.ceil(ox + x1 + pad_px))
    bottom = min(height, math.ceil(oy + y1 + pad_px))
    left, top = left // scale * scale, top // scale * scale
    right = min(width, ((right + scale - 1) // scale) * scale)
    bottom = min(height, ((bottom + scale - 1) // scale) * scale)
    if right <= left or bottom <= top:
        raise ValueError(f"{region_id}: empty projected sensor region")
    return {"x": left, "y": top, "width": right - left, "height": bottom - top}


def lcd_crop(page, channel, region_id, width, height, scale):
    """Partition a display into disjoint sensor cells before replacement."""
    ids = [f"{channel}/tone-generator.readout/digit/{slot}"
           for slot in range(lcd_digits.SLOT_COUNT)]
    ids.append(f"{channel}/tone-generator.readout/annunciator/k")
    boxes = {r["id"]: r["box_px"] for r in page["regions"] if r["id"] in ids}
    centers = sorted((0.5 * (boxes[identity][0] + boxes[identity][2]), identity)
                     for identity in ids)
    at = next(i for i, (_center, identity) in enumerate(centers)
              if identity == region_id)
    center = centers[at][0]
    ox = page["crop"]["x"]
    left = 0 if at == 0 else round((ox + 0.5 * (centers[at - 1][0] + center)) / scale) * scale
    right = width if at == len(centers) - 1 else round(
        (ox + 0.5 * (center + centers[at + 1][0])) / scale) * scale
    crop = aligned_crop(page, region_id, width, height, scale, scale)
    x0, x1 = max(crop["x"], left), min(crop["x"] + crop["width"], right)
    if x1 <= x0:
        raise ValueError(f"{region_id}: no independent sensor pixels")
    return {**crop, "x": x0, "width": x1 - x0}


def control_angles(control, samples):
    lo, hi = control["min_deg"], control["max_deg"]
    if control["positions"]:
        count = len(control["positions"])
    else:
        count = samples
    return [lo + (hi - lo) * i / (count - 1) for i in range(count)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--assets", type=Path, default=TURING_ROOT / "build/meowdoku/web/assets.json")
    parser.add_argument("--chrome", type=Path, default=Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"))
    parser.add_argument("--width", type=int, default=800)
    parser.add_argument("--height", type=int, default=600)
    parser.add_argument("--upscale", type=int, default=1)
    parser.add_argument("--control-samples", type=int, default=9)
    parser.add_argument("--control", action="append", help="Exact knob identity; repeat. Default: all knobs.")
    parser.add_argument("--no-controls", action="store_true")
    parser.add_argument("--no-lcd", action="store_true")
    parser.add_argument("--lcd-slot", action="append",
                        help="Bake one channel:slot; repeat. Default: all 14 slots.")
    parser.add_argument("--glyph", action="append",
                        help="Bake one digit 0..9 or off; repeat. Default: all states.")
    parser.add_argument("--no-led", action="store_true")
    parser.add_argument("--seconds", type=float, default=0.6)
    parser.add_argument("--substeps", type=int, default=12)
    parser.add_argument("--sample-rate", type=int, default=1000)
    parser.add_argument("--bake-every", type=int, default=1)
    parser.add_argument("--shop-dimmer", type=float, default=0.5)
    parser.add_argument("--studio-dimmer", type=float, default=0.5)
    args = parser.parse_args()
    if (args.upscale < 1 or args.control_samples < 2 or
            any(not 16 <= v * args.upscale <= 2048 for v in (args.width, args.height)) or
            any(not math.isfinite(v) or not 0 <= v <= 1 for v in
                (args.shop_dimmer, args.studio_dimmer)) or
            args.seconds <= 0 or args.substeps < 2 or args.sample_rate < 1000 or
            args.bake_every < 1):
        parser.error("Invalid sensor, sample count, or Studio master dimmer")
    width, height = args.width * args.upscale, args.height * args.upscale
    shot = json.loads((HERE / "bench_web/bench_shot.json").read_text())
    shot["lighting"]["lightingRacks"]["shopDimmer"] = args.shop_dimmer
    shot["lighting"]["lightingRacks"]["houseDimmer"] = args.studio_dimmer
    defaults = TURING_ROOT / "examples/meowdoku/deploy/studio_defaults.json"
    store = Store(args.output.parent, None, SPECTRAL_ROOT)
    host = StudioPhongSettingsHost(chrome=args.chrome, assets=args.assets, defaults=defaults,
                                   modules=TURING_ROOT / "examples/meowdoku/web", timeout=300)
    base_entry = entry_at()
    controls = rack_control_pose.knob_extents(crt_bench.whole_bench(cabled=False,
                                                                    lcd_glyphs=dict.fromkeys(CHANNELS, BLANK)))
    by_id = {c["id"]: c for c in controls}
    selected = [] if args.no_controls else (args.control if args.control is not None else list(by_id))
    if len(selected) != len(set(selected)) or any(c not in by_id for c in selected):
        parser.error("--control must name each existing knob at most once")
    all_slots = [f"{channel}:{slot}" for channel in CHANNELS
                 for slot in range(lcd_digits.SLOT_COUNT)]
    selected_slots = args.lcd_slot if args.lcd_slot is not None else all_slots
    glyph_selection = [(" " if g == "off" else g) for g in args.glyph] if args.glyph else list(GLYPHS)
    if (len(selected_slots) != len(set(selected_slots)) or
            any(slot not in all_slots for slot in selected_slots) or
            len(glyph_selection) != len(set(glyph_selection)) or
            any(g not in GLYPHS for g in glyph_selection)):
        parser.error("--lcd-slot or --glyph has an unknown or repeated value")
    if not selected and (args.no_lcd or not selected_slots) and args.no_led:
        parser.error("Select a knob, LCD glyphs, or the read LED")

    assets = json.loads(args.assets.read_text())
    material = "rack_disk_read_led_green"
    stride = assets["materials"]["pbr"]["floats_per_record"]
    start = assets["material_index"][material] * stride
    led_row = list(assets["materials"]["pbr"]["data"][start:start + stride])

    def lighting_at(led_level):
        lighting = json.loads(json.dumps(shot["lighting"]))
        row = list(led_row)
        row[8:11] = [v * led_level for v in led_row[8:11]]
        lighting["materialEdits"] = {"version": 1, "materials": [
            {"name": material, "tables": {"pbr": {"stride": stride, "data": row}}}]}
        return lighting

    def request(entry, camera, *, machine_page=False, led_level=0.0):
        asset = asset_at(entry, store)
        xs = asset["geometry"]["vertices"][0::3]
        settings = {"object": shot["object"], "lighting": lighting_at(led_level), "camera": camera,
                    "scene": {**shot["scene"], "source_asset": asset["digest"],
                              "width": (max(xs) - min(xs)) / 0.3048}}
        phong = {"width": width, "height": height,
                 "exposure_stops": shot["phong"]["exposure_stops"]}
        if machine_page:
            verts = entry["triangles"]["vertices_m"]
            bounds = {"min": [min(verts[i::3]) for i in range(3)],
                      "max": [max(verts[i::3]) for i in range(3)]}
            wanted = set(selected)
            regions = [r for r in part_regions(entry)
                       if (r["role"] == "control" and r["id"] in wanted) or
                          (r["role"] in ("digit-slot", "annunciator") and not args.no_lcd) or
                          (r["role"] == "indicator" and not args.no_led)]
            phong["machine_page"] = {"regions": regions, "obj_bounds_m": bounds,
                                      "oblique": [shot["camera"]["oblique"]] * 2,
                                      "pad": shot["phong"]["pad"],
                                      "margin": shot["phong"]["margin"]}
        return {"schema": "turing.studio-agent-request.v1", "operation": "phong",
                "settings": settings, "objAssets": [asset], "phong": phong}

    tripod = {"eye_m": [0, 0, 1], "target_m": [0, 0, 0], "fov_degrees": 18,
              "aperture_radius_m": 0.002, "focus_distance_m": 1,
              "photographic": {"lens": "custom", "focal_mm": shot["camera"]["focal_mm"],
                               "f_number": shot["camera"]["f_number"], "focus_mm": 1000,
                               "back": {"key": shot["camera"]["back"]}}}
    setup = request(base_entry, tripod, machine_page=True)
    receipt = host.render({**setup, "phong": {**setup["phong"], "sensor_window":
                           {"x": 0, "y": 0, "width": width, "height": height}}})
    camera = receipt["machine_page"]["camera"]["resolved"]
    page = receipt["machine_page"]
    layers = []
    for control_id in selected:
        c = by_id[control_id]
        crop = aligned_crop(page, control_id, width, height, args.upscale, 5 * args.upscale)
        keys = []
        for angle in control_angles(c, args.control_samples):
            entry = entry_at(control_angles={control_id: angle})
            keys.append({"at": {control_id: angle}, "request": request(entry, camera),
                         "regions": [crop]})
        layers.append({"id": control_id, "parameters": [control_id],
                       "blend": "replace", "keys": keys})
    digit_maps = []
    if not args.no_lcd:
        for channel in CHANNELS:
            for slot in range(lcd_digits.SLOT_COUNT):
                if f"{channel}:{slot}" not in selected_slots:
                    continue
                parameter = f"{channel}/lcd_digit_{slot}"
                region_id = f"{channel}/tone-generator.readout/digit/{slot}"
                crop = lcd_crop(page, channel, region_id, width, height, args.upscale)
                keys = []
                for glyph in glyph_selection:
                    code = GLYPHS.index(glyph)
                    state = list(BLANK)
                    state[slot] = glyph
                    entry = entry_at(lcd_glyphs={channel: "".join(state)})
                    keys.append({"at": {parameter: code},
                                 "request": request(entry, camera), "regions": [crop]})
                layers.append({"id": parameter, "parameters": [parameter],
                               "blend": "replace", "keys": keys})
                digit_maps.append({"channel": channel, "slot": slot, "parameter": parameter,
                                   "available_codes": {("off" if g == " " else g):
                                                       GLYPHS.index(g) for g in glyph_selection},
                                   "all_on": 8, "all_off": 10,
                                   "size": "whole" if slot < 5 else "fractional"})
            parameter = f"{channel}/lcd_k"
            crop = lcd_crop(page, channel,
                            f"{channel}/tone-generator.readout/annunciator/k",
                            width, height, args.upscale)
            layers.append({"id": parameter, "parameters": [parameter], "blend": "replace",
                           "keys": [{"at": {parameter: on},
                                     "request": request(entry_at(lcd_k={channel: bool(on)}), camera),
                                     "regions": [crop]} for on in (0, 1)]})
    led_slices = []
    if not args.no_led:
        led_slices = disk_led_exposure.disk_led_exposure_slices(
            seconds=args.seconds, substeps=args.substeps, sample_rate=args.sample_rate,
            piece_folder=TURING_ROOT / "build/rack-disk-led-law")
        selected_slices = [led_slices[i] for i in
                           sorted(set(range(0, len(led_slices), args.bake_every)) |
                                  {len(led_slices) - 1})]
        indicator_id = "sampler/stereo-sampler.disk_busy_lamp"
        crop = aligned_crop(page, indicator_id, width, height, args.upscale,
                            5 * args.upscale)
        parameter = "sampler/disk_led_level"
        layers.append({"id": "sampler/read_led", "parameters": [parameter],
                       "blend": "replace", "keys": [
                           {"at": {parameter: item["disk_led_level"]},
                            "request": request(base_entry, camera,
                                               led_level=item["disk_led_level"]),
                            "regions": [crop]} for item in
                           {s["disk_led_level"]: s for s in selected_slices}.values()]})
    base = request(base_entry, camera)
    result = bake_phong_animation_regions(host, base_request=base, layers=layers,
        output=args.output, storage_size=(args.width, args.height), base_product=receipt)
    result["rack"] = {"scene": "crt-whole-bench/uncabled", "camera": camera,
                      "control_extents": [by_id[c] for c in selected],
                      "digit_maps": digit_maps,
                      "disk_led": {"column": "sampler/disk_led_level",
                                   "event": "sampler/disk_read", "slices": led_slices,
                                   "rated_emission_rgb": led_row[8:11]},
                      "frequency_format": {"integer_digits": 5, "decimal_digits": 2,
                                           "k_threshold_hz": 1000.0, "unit": "Hz",
                                           "k_parameter_suffix": "/lcd_k"},
                      "main_dimmers": {"shop": args.shop_dimmer,
                                       "studio": args.studio_dimmer}}
    (args.output / "animation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "layers": len(layers),
                      "keys": sum(len(layer["keys"]) for layer in layers)}))


if __name__ == "__main__":
    main()
