"""The Dark Studio's photo server: a 1U rack server that takes pictures of the light table from its light bakes.

  ANGLES    every picture it knows by name: its camera, each source's brightness, and its look.
  REST      its network card's contract (rest_chip): submit or cancel an order, read the angles, bakes, orders and state.
  FIRMWARE  `photo_orders`, a Python chip on the card. It checks an order against ANGLES, files it on the server's disk
            and returns; it never traces or draws, so a turn of the graph never waits for a picture.
  WORKER    this module run as a process of its own. It takes the filed orders one at a time: makes or extends the bake,
            draws the view, writes the picture or clip. It holds the disk's lock, so there is never a second one.
  FEED      this module run as another process: live video of one angle, from a leaky integrator that traces new bursts
            of the bake's bench for as long as it is wanted. It ends with the server.

The disk is the folder DARK_PHOTO_DISK names:
  <name>.lightbake/       a light bake (spectral-analyzer/docs/LIGHT_BAKES.md); its pictures/ holds the finished pictures
  tables/<name>.json      a saved light table
  orders/<number>.json    an order and how far it is; <number>.cancel beside it asks the worker to stop
  feed/wanted.json        the feed's settings; feed/state.json what it is doing; feed/frame.jpg its newest frame

AN ORDER (JSON; only `angle` and `bake` are needed)
  angle       a name in ANGLES
  bake        the light bake's name
  turn        0 to 1, where the camera of a turning angle stands
  width       pixels across; the angle's own shape is kept unless square is specified
  square      diagram field {side, centre_m: [x,y,z], span_m} in the bake frame, on any overhead angle
  rays        rays the bake must hold: it is traced further until it does. Without it the bake is drawn as it is
  brightness  {source: brightness}: 0 turns a source off; those not named keep the angle's
  look        {setting: number} over the angle's look
  new_bake    settings (BAKE_SETTINGS) for a bake that does not exist yet
  table       a saved table (light_table_desk): makes a new bake of it, for the angles named table-
  export      true also writes the bake's USD, glTF and ribbons
  animation   settings (CLIP_SETTINGS) for a clip instead of a picture. The camera stands still while the window of rays
              moves on; an angle that turns goes once round instead, each frame with its own window of saved rays

A TABLE ORDER is {"table_order": {...}}, an order of light_table_desk.do: make, copy, look at or change a saved table.
The worker carries it out, since composing a table takes longer than a turn; the order's row then holds what it reported.

THE FEED (JSON; only `angle` and `bake` are needed): angle, bake, turn, width, brightness and look as in an order, and
  video_width the width the frames are sent at: the picture is drawn at `width`, then scaled
  fps         frames a second at most; the feed keeps up as well as the computer lets it
  history     bursts of rays the picture remembers
  exposure    "held" keeps the first frame's exposure; "following" sets it again for every frame
  Sent again while it runs, the brightness, look, video_width, fps, history and exposure change without a restart.
  {"stop": true} ends it.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

IDENTITY = "dark-photo-server"
ADDRESS = "10.40.2.13"
CHIP = "photo"
SUBMIT_BYTES, REPLY_BYTES, LIST_BYTES = 8192, 2048, 16384
SERVICES = (
    {"method": "PUT", "path": "/orders/submit", "type": "record", "to": f"{CHIP}.submit"},
    {"method": "PUT", "path": "/orders/cancel", "type": "record", "to": f"{CHIP}.cancel"},
    {"method": "GET", "path": "/orders/replies", "type": "record", "from": f"{CHIP}.reply"},
    {"method": "GET", "path": "/orders", "type": "record", "from": f"{CHIP}.orders"},
    {"method": "GET", "path": "/angles", "type": "record", "from": f"{CHIP}.angles"},
    {"method": "GET", "path": "/bakes", "type": "record", "from": f"{CHIP}.bakes"},
    {"method": "PUT", "path": "/feed/set", "type": "record", "to": f"{CHIP}.feed_set"},
    {"method": "GET", "path": "/feed", "type": "record", "from": f"{CHIP}.feed"},
    {"method": "GET", "path": "/raster", "type": "record", "from": "raster.published"},
)

LAMP, GREEN, RED, CYAN = "lamp:lab-lamp", "laser-green", "laser-red", "laser-cyan"
_ALL = {LAMP: .7, GREEN: 1.6, RED: 1.6, CYAN: 1.6}
_ABOVE = {LAMP: 51.2, GREEN: 8., RED: 3.2, CYAN: 96.}
_TABLE = {"kind": "OverheadPlane", "x_m": (1.5, 3.4), "z_m": (1.2, 2.27)}


def _eye(eye, target, fov, shape=(2560, 1440)):
    return {"kind": "PerspectiveView", "eye_m": eye, "target_m": target, "fov_degrees": fov, "shape": shape}


#: name: what it shows, its camera, the brightness of each source (others are off), its look, its usual width
ANGLES = {
    "overhead": dict(shows="the whole table from straight above, the beams alone", camera=_TABLE,
                     brightness=_ABOVE, look={"bloom": .06}, width=2560),
    "overhead-parts": dict(shows="the beams from above over the bench's parts", camera=_TABLE,
                           brightness=_ABOVE, look={"bloom": 0., "parts": 1.}, width=2560),
    "overhead-lasers": dict(shows="the three lasers from above, the lamp off", camera=_TABLE,
                            brightness={**_ABOVE, LAMP: 0.}, look={"bloom": .06}, width=2560),
    "achromat": dict(shows="the green beam through the achromat and the iris, from above",
                     camera={"kind": "OverheadPlane", "x_m": (2.38, 2.68), "z_m": (1.70, 1.80)},
                     brightness={GREEN: 1.6}, look={"bloom": 0.}, width=3000),
    "lamp-prism": dict(shows="the lamp's beam to the prism and its spectrum, from above",
                       camera={"kind": "OverheadPlane", "x_m": (1.86, 2.96), "z_m": (1.20, 1.94)},
                       brightness={LAMP: 51.2}, look={"bloom": .06}, width=2400),
    "lamp-inside": dict(shows="inside the lamp: coil, mirror, lens and stop, from above",
                        camera={"kind": "OverheadPlane", "x_m": (1.872, 2.052), "z_m": (1.52, 1.62)},
                        brightness={LAMP: 1.6}, look={"bloom": 0.}, width=2400),
    "bench": dict(shows="the whole bench from its front corner",
                  camera=_eye((3.62, 2.02, 2.72), (2.40, 1.32, 1.66), 40.),
                  brightness=_ALL, look={"surface": .03}, width=2560),
    "bench-left": dict(shows="the bench from low at its left",
                       camera=_eye((1.62, 1.56, 2.42), (2.62, 1.38, 1.60), 46.),
                       brightness=_ALL, look={"surface": .03}, width=2560),
    "bench-behind": dict(shows="the bench from behind the blue laser",
                         camera=_eye((3.45, 1.62, 1.20), (2.62, 1.36, 1.80), 44.),
                         brightness=_ALL, look={"surface": .03}, width=2560),
    "orbit": dict(shows="the bench from a camera going round it, at `turn` 0 to 1", camera="orbit",
                  brightness=_ALL, look={"surface": .03}, width=1280),
    "spectrum": dict(shows="the lamp's spectrum on its screen",
                     camera=_eye((2.36, 1.74, 1.60), (2.562, 1.395, 1.448), 30., (2400, 1600)),
                     brightness={LAMP: 1.6}, look={"surface": .012}, width=2400),
    "prism": dict(shows="the lamp's beam through the prism and its lens, splitting on the way to its screen",
                  camera=_eye((2.22, 1.64, 1.76), (2.53, 1.395, 1.48), 32., (2560, 1440)),
                  brightness={LAMP: 1.6}, look={"surface": .012}, width=2560),
    "slits-beam": dict(shows="along the blue beam from its slits to its screen",
                       camera=_eye((3.10, 1.62, 1.62), (2.74, 1.395, 1.76), 42.),
                       brightness={LAMP: 0., GREEN: .25, RED: .25, CYAN: 1.6}, look={"surface": .012}, width=2560),
    "bands": dict(shows="the two rows of fringes on the blue laser's screen",
                  camera=_eye((2.795, 1.425, 1.95), (2.78, 1.405, 2.0795), 11., (1920, 1200)),
                  brightness={CYAN: .35}, look={"surface": .12, "bloom": .05}, width=1920),
    "wave-phase": dict(shows="the phase of the blue laser's wave behind each pair of slits, and its screen",
                       camera="wave", brightness={}, look={}, width=2560),
    # a saved table's own angles, in its frame: the board's middle, at beam height. `each` is every laser's brightness
    "table-above": dict(shows="a saved table from straight above, its beams over its parts", table=True, each=3e3,
                        camera={"kind": "OverheadPlane", "x_m": (-.6, .6), "z_m": (-.375, .375)},
                        brightness={}, look={"bloom": 0., "parts": 1.}, width=2560),
    "table-side": dict(shows="a saved table's right half from its front edge", table=True, each=2e3,
                       camera=_eye((.02, .17, .36), (.10, -.03, -.01), 52., (1920, 1080)),
                       brightness={}, look={"surface": .03, "bloom": 0.}, width=1920),
}
#: what `look` may set: for a view from an eye, and for one from straight above
EYE_LOOK, ABOVE_LOOK = ("fill", "surface", "smooth_px", "bloom"), ("bloom", "parts", "outlines")
#: a new bake's settings and what each is when an order leaves it out
BAKE_SETTINGS = {
    "omit": ["beamsplitter", "dichroic_mirror", "diffraction_grating"],     # they have no native law yet
    "broadband_lanes": 12, "ray_budget": 4096, "seed": 42, "max_bounces": 8,
    "distance_fade": "divided-out", "lamp_housing_one_in": 16, "ring_wave_grids": False,
}
#: a clip's settings and what each is when an order leaves it out; the last is for an angle that turns, the two before
#: it for one that stands still
CLIP_SETTINGS = {"frames": 48, "fps": 12., "video_width": None, "kind": "avi", "history": 1000, "bursts_per_frame": 2,
                 "chunks_per_frame": 2}
FEED_SETTINGS = {"width": 960, "video_width": None, "fps": 12., "history": 1000, "exposure": "held"}
WIDTHS = (320, 4096)
#: bytes one traced ray takes on the disk, measured on the 43 million ray phase bench (1276 MB)
RAY_BYTES = 31
FREE_BYTES = 10 * 2 ** 30               # left free on the disk after a trace
ORDER_KEYS = {"angle", "square", "bake", "turn", "width", "rays", "brightness", "look", "new_bake", "export", "animation", "table"}
NAME = r"[a-z0-9][a-z0-9-]{0,47}"


# ------------------------------------------------------------------------------------------------ orders
def _number(value, what, low, high, whole=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not low <= value <= high or (whole and value != int(value)):
        raise ValueError(f"{what} is {'a whole number' if whole else 'a number'} from {low:g} to {high:g}")
    return int(value) if whole else float(value)


def _only(given, allowed, what):
    if not isinstance(given, dict):
        raise ValueError(f"{what} is a record")
    if extra := set(given) - set(allowed):
        raise ValueError(f"{what} has no {', '.join(sorted(map(str, extra)))}; it has {', '.join(sorted(allowed))}")
    return given


def check_order(order, disk):
    """The order with every setting filled in, or a ValueError that says what is wrong with it."""
    if "raster" in order:
        import scatter_fiber
        _only(order, {"raster", "band"}, "a detector exposure")
        return scatter_fiber.check(order, disk)
    if "table_order" in order:
        _only(order, {"table_order"}, "a table order")
        wanted = order["table_order"]
        if not isinstance(wanted, dict) or not isinstance(wanted.get("table"), str) or not re.fullmatch(NAME, wanted["table"]):
            raise ValueError("a table order names its table in small letters, digits and dashes")
        return {"table_order": wanted}
    _only(order, ORDER_KEYS, "an order")
    if order.get("angle") not in ANGLES:
        raise ValueError(f"angle is one of {', '.join(ANGLES)}")
    bake = order.get("bake")
    if not isinstance(bake, str) or not re.fullmatch(NAME, bake):
        raise ValueError("bake is a name of small letters, digits and dashes")
    angle, exists = ANGLES[order["angle"]], (Path(disk) / f"{bake}.lightbake/bake.json").exists()
    full = {"angle": order["angle"], "bake": bake}
    if order.get("new_bake") is not None:
        if exists:
            raise ValueError(f"the bake {bake} exists; its settings cannot be changed, so name a new one")
        full["new_bake"] = _bake_settings(order["new_bake"])
        if not order.get("rays"):
            raise ValueError("a new bake needs rays")
    elif "table" in order:
        if exists:
            raise ValueError(f"the bake {bake} exists; name a new one for the table as it is now")
        if not isinstance(order["table"], str) or not re.fullmatch(NAME, order["table"]) \
                or not (Path(disk) / f"tables/{order['table']}.json").exists():
            raise ValueError(f"there is no table {order['table']}")
        if not order.get("rays"):
            raise ValueError("a new bake needs rays")
        full["table"] = order["table"]
    elif not exists and not _bake_ordered(disk, bake):
        raise ValueError(f"there is no bake {bake}; give new_bake to make it")
    if exists:
        of_table = "table" in json.loads((Path(disk) / f"{bake}.lightbake/bake.json").read_text(encoding="utf-8"))["notes"]
    else:
        of_table = "table" in full or any(row["order"].get("bake") == bake and "table" in row["order"]
                                          for row in read_orders(disk).values())
    if of_table != angle.get("table", False):
        raise ValueError(f"{bake} is {'a saved table: its angles are named table-' if of_table else 'the bench, not a saved table'}")
    if angle["camera"] == "orbit":
        full["turn"] = _number(order.get("turn", 0.), "turn", 0., 1.)
    elif "turn" in order:
        raise ValueError(f"the camera of {order['angle']} does not turn")
    if angle["camera"] == "wave":
        if given := {"width", "brightness", "look"} & set(order):
            raise ValueError(f"wave-phase takes no {', '.join(sorted(given))}")
        above = False
    else:
        above = angle["camera"] != "orbit" and angle["camera"]["kind"] == "OverheadPlane"
        full["width"] = _number(order.get("width", angle["width"]), "width", *WIDTHS, whole=True)
    if "square" in order:
        if not above:
            raise ValueError("A local square requires a beam diagram")
        from camera_designer.beam_diagram import DIAGRAM_SIDES
        sq = _only(order["square"], {"side","centre_m","span_m"}, "square")
        if sq.get("side") not in tuple(DIAGRAM_SIDES):
            raise ValueError(f"diagram side is one of {', '.join(DIAGRAM_SIDES)}")
        centre = sq.get("centre_m")
        if not isinstance(centre,(tuple,list)) or len(centre)!=3:
            raise ValueError("A square needs three centre coordinates")
        full["square"] = dict(side=sq["side"],
            centre_m=[_number(x,"centre coordinate",-math.inf,math.inf) for x in centre],
            span_m=_number(sq.get("span_m"),"span",0,math.inf))
        if not full["square"]["span_m"]>0:
            raise ValueError("Diagram span must be positive")
        camera(full)
    full["rays"] = _number(order.get("rays", 0), "rays", 0, 1e10, whole=True)
    if full["rays"] * RAY_BYTES + FREE_BYTES > shutil.disk_usage(disk).free:
        raise ValueError(f"{full['rays']} rays do not fit on the disk")
    given = order.get("brightness", {})
    _only(given, given if of_table else {LAMP, GREEN, RED, CYAN}, "brightness")
    full["brightness"] = {**angle["brightness"],
                          **{s: _number(v, f"brightness of {s}", 0., 1e4) for s, v in given.items()}}
    given = _only(order.get("look", {}), ABOVE_LOOK if above else EYE_LOOK, "look")
    full["look"] = {**angle["look"], **{k: _number(v, k, 0., 100.) for k, v in given.items()}}
    if not isinstance(order.get("export", False), bool):
        raise ValueError("export is true or false")
    full["export"] = order.get("export", False)
    if order.get("animation") is not None:
        if angle["camera"] == "wave":
            raise ValueError("wave-phase is a still picture")
        full["animation"] = _clip_settings(order["animation"], full["width"], turns=angle["camera"] == "orbit")
        if "turn" in order:
            raise ValueError("a clip goes all the way round; leave out turn")
    return full


def _clip_settings(given, width, turns):
    from camera_designer.light_window import CLIP_KINDS
    unused = ("history", "bursts_per_frame") if turns else ("chunks_per_frame",)
    allowed = [key for key in CLIP_SETTINGS if key not in unused]
    full = {**{key: CLIP_SETTINGS[key] for key in allowed}, **_only(given, allowed, "animation")}
    full["video_width"] = full["video_width"] or width
    for key, low, high in (("frames", 2, 2400), ("history", 1, 100000), ("bursts_per_frame", 1, 1000),
                           ("chunks_per_frame", 1, 1000), ("video_width", *WIDTHS)):
        if key in full:
            full[key] = _number(full[key], key, low, high, whole=True)
    full["fps"] = _number(full["fps"], "fps", 1., 60.)
    if full["kind"] not in CLIP_KINDS:
        raise ValueError(f"kind is one of {', '.join(CLIP_KINDS)}")
    return full


def check_feed(settings, disk):
    """The feed's settings with every one filled in, or a ValueError that says what is wrong with them."""
    shared = ("angle", "bake", "turn", "width", "brightness", "look", "square")
    _only(settings, (*shared, *FEED_SETTINGS), "the feed")
    if settings.get("angle") == "wave-phase":
        raise ValueError("wave-phase is a still picture")
    order = check_order({"width": FEED_SETTINGS["width"], **{k: settings[k] for k in shared if k in settings}}, disk)
    if not (Path(disk) / f"{order['bake']}.lightbake/bake.json").exists():
        raise ValueError(f"the bake {order['bake']} is not made yet")
    full = {**{k: order[k] for k in shared if k in order},
            **{k: settings.get(k, v) for k, v in FEED_SETTINGS.items() if k not in shared}}
    full["brightness"] = _brightness(json.loads(
        (Path(disk) / f"{order['bake']}.lightbake/bake.json").read_text(encoding="utf-8"))["sources"], order)
    full["video_width"] = _number(full["video_width"] or full["width"], "video_width", *WIDTHS, whole=True)
    full["fps"] = _number(full["fps"], "fps", 1., 60.)
    full["history"] = _number(full["history"], "history", 1, 100000, whole=True)
    if full["exposure"] not in ("held", "following"):
        raise ValueError("exposure is held or following")
    return full


def _brightness(sources, order):
    """An order's brightness of each source; a saved table's sources are known once its bake is made."""
    if not ANGLES[order["angle"]].get("table"):
        return order["brightness"]
    _only(order["brightness"], sources, "brightness")
    return {**dict.fromkeys(sources, ANGLES[order["angle"]]["each"]), **order["brightness"]}


def set_feed(disk, settings):
    """Start the feed, change it, or stop it."""
    folder = Path(disk) / "feed"
    if settings.get("stop") is True and len(settings) == 1:
        (folder / "wanted.json").unlink(missing_ok=True)
        return
    full = check_feed(settings, disk)
    folder.mkdir(exist_ok=True)
    _write(folder / "wanted.json", full)


def _bake_settings(given):
    _only(given, BAKE_SETTINGS, "new_bake")
    full = {**BAKE_SETTINGS, **given}
    if not isinstance(full["omit"], list) or not all(isinstance(name, str) for name in full["omit"]):
        raise ValueError("omit is a list of the bench's parts")
    for key, low, high in (("broadband_lanes", 1, 32), ("ray_budget", 1, 65536), ("seed", 0, 2 ** 31 - 1),
                           ("max_bounces", 1, 16), ("lamp_housing_one_in", 1, 1024)):
        full[key] = _number(full[key], key, low, high, whole=True)
    if full["distance_fade"] not in ("divided-out", "kept"):
        raise ValueError("distance_fade is divided-out or kept")
    if not isinstance(full["ring_wave_grids"], bool):
        raise ValueError("ring_wave_grids is true or false")
    return full


def _write(path, record):
    _replace(path, json.dumps(record, indent=1).encode())


def _replace(path, data):
    part = path.with_suffix(".part")
    part.write_bytes(data)
    until = time.monotonic() + 5.
    while True:
        try:
            return os.replace(part, path)
        except PermissionError:         # Windows refuses while the other process has the file open to read
            if time.monotonic() >= until:
                raise
            time.sleep(.01)


def read_orders(disk):
    """Every order on the disk, by number."""
    return {int(path.stem): json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((Path(disk) / "orders").glob("*.json"))}


def _bake_ordered(disk, bake):
    return any(row["order"].get("bake") == bake and {"new_bake", "table"} & set(row["order"]) and row["state"] in ("queued", "working")
               for row in read_orders(disk).values())


def submit(disk, order):
    """File a checked order and return its number."""
    full = check_order(order, disk)
    if {"new_bake", "table"} & set(full) and _bake_ordered(disk, full["bake"]):
        raise ValueError(f"the bake {full['bake']} is already ordered")
    folder = Path(disk) / "orders"
    number = max(read_orders(disk), default=0) + 1
    _write(folder / f"{number:06d}.json", {"order": full, "state": "queued"})
    return number


def diagram_orders(disk,bake,centre_m,span_m,*,width=800,look=None,brightness=None):
    """Queue the six matching orthographic exposures of an already traced product."""
    from camera_designer.beam_diagram import DIAGRAM_SIDES
    from camera_designer.light_bake import LightBake
    if not isinstance(bake,str) or not re.fullmatch(NAME,bake):
        raise ValueError("A product diagram needs a bake name")
    source = LightBake(Path(disk)/f"{bake}.lightbake")
    if not source.rays_traced():
        raise ValueError("Trace the product before requesting diagram views")
    angle = "table-above" if "table" in source.meta["notes"] else "overhead-parts"
    (Path(disk)/"orders").mkdir(exist_ok=True)
    return {side:submit(disk,dict(angle=angle,bake=bake,width=width,
                square=dict(side=side,centre_m=list(centre_m),span_m=span_m),
                look={} if look is None else look,brightness={} if brightness is None else brightness))
            for side in DIAGRAM_SIDES}


def cancel(disk, number):
    row = read_orders(disk).get(number)
    if row is None or row["state"] not in ("queued", "working"):
        raise ValueError(f"order {number} is not waiting or being worked on")
    (Path(disk) / f"orders/{number:06d}.cancel").touch()


# ------------------------------------------------------------------------------------------------ the worker
class Cancelled(Exception):
    pass


def camera(order):
    """The order's camera, from the bake library's own kinds."""
    from camera_designer.beam_diagram import OverheadPlane, PerspectiveView
    row, width = ANGLES[order["angle"]]["camera"], order["width"]
    if row == "orbit":
        # out and back once round the front of the bench, dipping toward it half way
        s = .5 - .5 * math.cos(2 * math.pi * order["turn"])
        angle, dip = math.radians(-30. + 165. * s), math.sin(math.pi * s)
        reach, target = 1.42 - .22 * dip, (2.45, 1.33, 1.62)
        eye = (target[0] + math.cos(angle) * reach, target[1] + .62 - .22 * dip, target[2] + math.sin(angle) * reach)
        return PerspectiveView(eye, target, 44., width, round(width * 720 / 1280))
    if row["kind"] == "OverheadPlane":
        if "square" in order:
            return OverheadPlane.square(width=width,**order["square"])
        return OverheadPlane(row["x_m"], row["z_m"], width)
    across, tall = row["shape"]
    return PerspectiveView(row["eye_m"], row["target_m"], row["fov_degrees"], width, round(width * tall / across))


def make_bake(folder, settings):
    """A new, empty light bake of the Dark Studio's bench as it is now."""
    import dark_studio_beams as beams
    import dark_studio_bench as bench
    from camera_designer.light_bake import LightBake
    from machine_object_export import json_graph

    placements = bench.dark_studio_bench_placements()[0]
    parts = {placement.name for placement in placements}
    if unknown := set(settings["omit"]) - parts:
        raise ValueError(f"the bench has no {', '.join(sorted(unknown))}; it has {', '.join(sorted(parts))}")
    arrays, config, summary = beams.bench_beam_job(
        broadband_lanes=settings["broadband_lanes"], ray_budget=settings["ray_budget"], seed=settings["seed"],
        max_bounces=settings["max_bounces"], omit=tuple(settings["omit"]))
    if not settings["ring_wave_grids"]:
        fixtures = config["fixtures"]
        fixtures["optical_elements"] = [e for e in fixtures["optical_elements"] if not (
            ".ring_" in e["body"] and e["kind"] in ("apertures", "context_spheres"))]
    thinning = None
    if settings["lamp_housing_one_in"] > 1 and "lab_lamp" not in settings["omit"]:
        lamp, = (p for p in placements if p.name == "lab_lamp")
        stop, = (p.position[2] for p in lamp.machine.parts if p.identity.endswith(".stop"))
        x = float(lamp.at_m[0] + stop)
        thinning = {"source": LAMP, "inside_m": [[x - .2, 0, 0], [x, 3, 9]], "one_in": settings["lamp_housing_one_in"]}
    return LightBake.create(folder, arrays, config, document=json_graph(bench.dark_studio_optics_bench().document),
                            distance_fade=settings["distance_fade"], thinning=thinning,
                            notes={"settings": settings, "left_out": summary["omitted"],
                                   "untraced": summary["untraced"]})


def make_table_bake(folder, path):
    """A new, empty light bake of a saved table as it is now."""
    import light_table_layout as layout
    from camera_designer.light_bake import LightBake
    from machine_object_export import json_graph

    scene = layout.load(path)
    arrays, config, summary = layout.beam_job(scene, broadband_lanes=BAKE_SETTINGS["broadband_lanes"])
    return LightBake.create(folder, arrays, config, document=json_graph(layout.document(scene)),
                            notes={"table": scene["name"], "scene": scene, "untraced": summary["untraced"]})


def _ray_budget(folder):
    return json.loads((folder / "job/config.json").read_text(encoding="utf-8"))["emitter_sampling"]["ray_budget"]


def take(disk, number, order, report):
    """Carry one order out and return its picture's path on the disk."""
    if "raster" in order:
        import scatter_fiber
        report("reading detector")
        return scatter_fiber.print_frame(disk, number, order)
    from camera_designer.light_bake import LightBake
    folder = Path(disk) / f"{order['bake']}.lightbake"
    if not (folder / "bake.json").exists():
        report("setting up the bench")
        if "table" in order:
            make_table_bake(folder, Path(disk) / f"tables/{order['table']}.json")
        elif "new_bake" in order:
            make_bake(folder, order["new_bake"])
        else:
            raise ValueError(f"the bake {order['bake']} was not made: its own order failed")
    bake = LightBake(folder)
    order = {**order, "brightness": _brightness(bake.meta["sources"], order)}
    budget = _ray_budget(folder)
    held = bake.rays_traced()
    if order["rays"] > held:
        report("tracing", held, order["rays"])
        bake.trace(rays=order["rays"] - held, ray_budget=budget,
                   report=lambda more, _seed: report("tracing", held + more, order["rays"]))
    name = f"order-{number:06d}-{order['angle']}"
    pictures = folder / "pictures"
    if order["angle"] == "wave-phase":
        from camera_designer.wave_figure import wave_figure
        report("drawing")
        if not bake.wave_fields():
            bake.save_wave_fields()
        pictures.mkdir(exist_ok=True)
        path = pictures / f"{name}.png"
        wave_figure(bake).save(path)
    elif "animation" in order:
        from camera_designer import light_window
        clip = dict(order["animation"])
        kind, fps, frames, view = clip.pop("kind"), clip.pop("fps"), clip.pop("frames"), "clip"
        common = dict(brightness=order["brightness"], report=lambda k, of: report("filming", frame=k, frames=of),
                      **clip, **order["look"])
        if ANGLES[order["angle"]]["camera"] == "orbit":
            cameras = [camera({**order, "turn": k / frames}) for k in range(frames)]
            film = light_window.moving_frames(bake, view, cameras, **common)
        else:
            report("filling the window")
            bake.add_view(view, camera(order))
            film = light_window.live_frames(bake, view, frames=frames, ray_budget=budget, **common)
        pictures.mkdir(exist_ok=True)
        path = pictures / f"{name}.{ {'apng': 'png'}.get(kind, kind)}"
        light_window.write_clip(path, film, fps=fps, kind=kind)
    else:
        from camera_designer.light_bake_picture import save_picture
        report("drawing")
        # one film for each camera, brought up to date by every order that uses it
        turn = f"-{order['turn']:.4f}" if "turn" in order else ""
        view = f"{order['angle']}{turn}-{order['width']}"
        if "square" in order:
            sq = order["square"]
            key = hashlib.sha256(json.dumps(sq,sort_keys=True).encode()).hexdigest()[:16]
            view += f"-{sq['side']}-{key}"
        bake.add_view(view, camera(order))
        path = save_picture(bake, view, name, brightness=order["brightness"], **order["look"])
    if order["export"]:
        from camera_designer.light_bake_export import export
        report("exporting")
        export(bake)
    return path.relative_to(disk).as_posix()


def work(disk):
    """Carry out the queued orders in turn, until none is left. Only one worker runs on a disk."""
    from camera_designer.studio_field_package import artifact_lock
    disk = Path(disk)
    # a worker left by an earlier run of the server finishes first; this one waits for it
    with artifact_lock(disk / "orders/worker.lock", math.inf, None):
        for number, row in read_orders(disk).items():
            if row["state"] == "working":
                _write(disk / f"orders/{number:06d}.json",
                       {**row, "state": "failed", "why": "the worker stopped before it was done; its rays are kept"})
        while True:
            waiting = [(n, row) for n, row in read_orders(disk).items() if row["state"] == "queued"]
            if not waiting:
                return
            number, row = waiting[0]
            path, flag = disk / f"orders/{number:06d}.json", disk / f"orders/{number:06d}.cancel"
            began = time.time()

            def report(doing, done=None, of=None, **more):
                if flag.exists():
                    raise Cancelled
                progress = more if of is None else {"rays": done, "of": of}
                _write(path, {"order": row["order"], "state": "working", "doing": doing, **progress})

            try:
                report("starting")
                if "table_order" in row["order"]:
                    import light_table_desk as desk
                    _, told = desk.do(disk, row["order"]["table_order"])
                    result = {"state": "done", **({"report": told} if told else {})}
                else:
                    result = {"state": "done", "picture": take(disk, number, row["order"], report)}
            except Cancelled:
                result = {"state": "cancelled"}
            except Exception as error:      # the order's own failure: it is told, and the next order is taken
                result = {"state": "failed", "why": f"{type(error).__name__}: {error}"}
            _write(path, {"order": row["order"], **result, "seconds": round(time.time() - began, 1)})
            flag.unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------ the feed
def _ended(parent):
    """A question to ask again and again: has the program that started this one ended?"""
    if os.name != "nt":
        return lambda: os.getppid() != parent
    import _winapi
    synchronize = 0x00100000
    try:
        handle = _winapi.OpenProcess(synchronize, False, parent)
    except OSError:
        return lambda: True
    return lambda: _winapi.WaitForSingleObject(handle, 0) == _winapi.WAIT_OBJECT_0


def feed(disk, ended):
    """Live video for as long as feed/wanted.json is there and `ended()` is false. Only one runs on a disk."""
    from camera_designer.light_bake import LightBake
    from camera_designer.light_bake_picture import drawn, exposures
    from camera_designer.light_window import LiveLight, jpeg, scaled
    from camera_designer.studio_field_package import artifact_lock

    folder = Path(disk) / "feed"
    wanted = folder / "wanted.json"

    def read():
        """(settings, when they were written), or None when the feed is to end."""
        if ended():
            return None
        try:
            return json.loads(wanted.read_text(encoding="utf-8")), wanted.stat().st_mtime_ns
        except FileNotFoundError:
            return None

    def tell(state, **more):
        _write(folder / "state.json", {"state": state, **more})

    with artifact_lock(folder / "feed.lock", math.inf, None):
        now = read()
        try:
            while now is not None:
                order, when = now
                where = {key: order.get(key) for key in ("bake", "angle", "turn", "width", "square")}
                tell("filling the window", feed=order)
                bake = LightBake(Path(disk) / f"{order['bake']}.lightbake")
                view = f"feed-{order['angle']}-{order['width']}"
                bake.add_view(view, camera(order))
                live = LiveLight(bake, view, history=order["history"], ray_budget=_ray_budget(bake.folder))
                gains, sent, told, frames = None, 0, time.monotonic(), 0
                stream = live.stream(order["fps"])
                try:
                    for window in stream:
                        now = read()
                        if now is None or {key: now[0].get(key) for key in where} != where:
                            break
                        if now[1] != when:
                            if now[0]["brightness"] != order["brightness"]:
                                gains = None
                            restart = now[0]["fps"] != order["fps"]
                            order, when = now
                            window.history = float(order["history"])
                            if restart:
                                break
                        film = window.film()
                        if gains is None or order["exposure"] == "following":
                            gains = exposures(bake, film, order["brightness"])
                        frame = scaled(drawn(bake, view, film, gains, **order["look"]), order["video_width"])
                        _replace(folder / "frame.jpg", jpeg(frame))
                        sent, frames = sent + 1, frames + 1
                        if (passed := time.monotonic() - told) >= 1.:
                            tell("live", feed=order, picture="feed/frame.jpg", frame=sent, bursts=round(window.bursts, 1),
                                 size=[frame.shape[1], frame.shape[0]], fps=round(frames / passed, 1), gains=gains)
                            told, frames = time.monotonic(), 0
                finally:
                    stream.close()
                    live.close()
            tell("off")
        except Exception as error:
            tell("failed", why=f"{type(error).__name__}: {error}")
            raise


# ------------------------------------------------------------------------------------------------ the firmware
def python_program():
    """The Python that runs the worker. Inside Nodus, sys.executable is the host program."""
    if Path(sys.executable).stem.lower().startswith("python"):
        return sys.executable
    return str(Path(sys.base_prefix) / ("python.exe" if os.name == "nt" else "bin/python3"))


def start_worker(disk, *what):
    """The worker; or with "feed" and this program's process number the feed, which ends when this program does."""
    quiet = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    paths = os.pathsep.join(p for p in sys.path if p)
    return subprocess.Popen([python_program(), "-B", str(Path(__file__).resolve()), str(disk), *map(str, what)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env={**os.environ, "PYTHONPATH": paths}, **quiet)


_worker = None          # the worker this chip started
_stopped = None         # the exit code of one that broke; no other is started until a new order comes
_feed = None            # the feed this chip started
_feed_broke = None      # when the settings a broken feed had were written; it is not started again with the same ones
_seen = {}              # disk: (the change times of its order folder and itself, the lists made from it)


def _record(value, size):
    """A record in its pin: JSON, zero-filled. Lists drop their oldest rows to fit."""
    while len(text := json.dumps(value, separators=(",", ":")).encode()) >= size:
        rows = next(v for v in value.values() if isinstance(v, list) and v)
        rows.pop(0)
        value["earlier_left_out"] = value.get("earlier_left_out", 0) + 1
    return text.ljust(size, b"\0")


def _lists(disk):
    orders, folder = read_orders(disk), Path(disk)
    bakes = []
    for path in sorted(folder.glob("*.lightbake/bake.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        bakes.append({"bake": path.parent.name.removesuffix(".lightbake"), "made": meta["created"],
                      "sources": meta["sources"], "settings": meta["notes"].get("settings")})
    rows = [{"order": number, **{k: row["order"][k] for k in ("angle", "bake", "table_order", "raster", "band") if k in row["order"]},
             **{k: v for k, v in row.items() if k != "order"}} for number, row in orders.items()]
    return orders, _record({"orders": rows}, LIST_BYTES), _record({"bakes": bakes}, LIST_BYTES)


def _angles():
    return _record({"angles": [{"angle": name, "shows": row["shows"], "width": row["width"],
                                "brightness": row["brightness"], "look": row["look"]}
                               for name, row in ANGLES.items()]}, LIST_BYTES)


def _run_feed(disk):
    """Keep the feed's process as the disk wants it, and return the feed's record."""
    global _feed, _feed_broke
    folder = Path(disk) / "feed"
    try:
        wanted = (folder / "wanted.json").stat().st_mtime_ns
    except FileNotFoundError:
        wanted = None
    if _feed is not None and (code := _feed.poll()) is not None:
        _feed, _feed_broke = None, wanted if code else None
    if _feed is None and wanted is not None and wanted != _feed_broke:
        _feed = start_worker(disk, "feed", os.getpid())
    try:
        state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, PermissionError):
        state = {"state": "off" if _feed is None else "starting"}
    if _feed is None and state["state"] != "failed":
        state = {"state": "off"}
    return _record(state, REPLY_BYTES)


def photo_orders(submit_slot, cancel_slot, feed_slot, reply):
    """The card's firmware, one turn. The three slots are mailboxes of "ticket<tab>JSON" lines, emptied here; each gets
    a line in the reply slot. Returns (orders, angles, bakes, feed, submit, cancel, feed_set, reply)."""
    global _worker, _stopped
    from fab_chips import _answer, _mail

    where = os.environ.get("DARK_PHOTO_DISK")
    answers = []
    for slot, act, told in ((submit_slot, submit, lambda body, number: {"order": number}),
                            (cancel_slot, lambda d, body: cancel(d, body.get("order")),
                             lambda body, _: {"cancelling": body["order"]}),
                            (feed_slot, set_feed, lambda body, _: {"feed": "stopping" if "stop" in body else "wanted"})):
        for ticket, body in _mail(slot):
            try:
                if not where:
                    raise ValueError("the server has no disk: DARK_PHOTO_DISK is not set")
                record = json.loads(body)
                if not isinstance(record, dict):
                    raise ValueError("a request is a record")
                number = act(where, record)
                answers.append((ticket, json.dumps(told(record, number))))
                if act is submit:
                    _stopped = None
            except (ValueError, OSError) as error:
                answers.append((ticket, json.dumps({"refused": str(error)})))
    if answers:
        reply = _answer(reply, answers)
    empty = bytes(len(submit_slot)), bytes(len(cancel_slot)), bytes(len(feed_slot)), reply
    if not where or not Path(where).is_dir():
        return (_record({"orders": []}, LIST_BYTES), _angles(), _record({"bakes": []}, LIST_BYTES),
                _record({"state": "off"}, REPLY_BYTES), *empty)
    folder = Path(where) / "orders"
    folder.mkdir(exist_ok=True)
    changed = folder.stat().st_mtime_ns, Path(where).stat().st_mtime_ns
    if _seen.get(where, (None,))[0] != changed:
        try:
            _seen[where] = (changed, _lists(where))
        except PermissionError:         # the worker is replacing an order's file: the last lists stand until next turn
            _seen.setdefault(where, (None, ({}, _record({"orders": []}, LIST_BYTES), _record({"bakes": []}, LIST_BYTES))))
    orders, order_list, bake_list = _seen[where][1]
    if _worker is not None and (code := _worker.poll()) is not None:
        _worker, _stopped = None, code or None
    if _worker is None and _stopped is None and any(row["state"] == "queued" for row in orders.values()):
        _worker = start_worker(where)
    if _stopped is not None:
        order_list = _record({"worker": f"stopped with code {_stopped}; a new order starts it again",
                              "orders": json.loads(order_list.rstrip(b"\0"))["orders"]}, LIST_BYTES)
    return (order_list, _angles(), bake_list, _run_feed(where), *empty)


# ------------------------------------------------------------------------------------------------ the machine
def dark_photo_server():
    """The 1U server: server_parts' own, with the card's contract and the firmware chip on its network board."""
    import netplan
    import network
    import pcb
    import server_parts

    address = netplan.PortAddress(IDENTITY, "eth0", network.mac(f"{IDENTITY}.eth0"), 30, mode="static", ip=ADDRESS,
                                  prefix=24)
    m = server_parts.server(name=IDENTITY, address=address, services=SERVICES)
    m.label, m.note = "Dark photo server", "Takes pictures of the light table from its light bakes, ordered over REST."
    record = lambda size, meaning: pcb.Signal("bool", size, 1, 2., meaning)     # noqa: E731
    pins = (pcb.Pin("orders", "out", record(LIST_BYTES, "UTF-8 order list")),
            pcb.Pin("angles", "out", record(LIST_BYTES, "UTF-8 angle list")),
            pcb.Pin("bakes", "out", record(LIST_BYTES, "UTF-8 bake list")),
            pcb.Pin("feed", "out", record(REPLY_BYTES, "UTF-8 feed state")),
            pcb.Pin("submit", "state", record(SUBMIT_BYTES, "UTF-8 order mail")),
            pcb.Pin("cancel", "state", record(REPLY_BYTES, "UTF-8 cancel mail")),
            pcb.Pin("feed_set", "state", record(REPLY_BYTES, "UTF-8 feed mail")),
            pcb.Pin("reply", "state", record(REPLY_BYTES, "UTF-8 reply mail")))
    controller = server_parts.server_machine(m)
    controller.boards[0].chips.append(pcb.Chip(CHIP, "python", pins, source="dark_photo_server:orders_row",
                                               bus=("disk",)))
    import scatter_fiber
    scatter_fiber.fit_input(m, controller)
    pcb.check_memory(controller)
    board, = (part for part in m.parts if part.identity == f"{IDENTITY}.eth0_board")
    board.attributes["pcb_machine"] = asdict(controller)
    return m


def orders_row(submit, cancel, feed_set, reply):
    """The chip's entry: its arguments are its pins."""
    return photo_orders(submit, cancel, feed_set, reply)


if __name__ == "__main__":
    if sys.argv[2:3] == ["feed"]:
        feed(Path(sys.argv[1]), _ended(int(sys.argv[3])))
    else:
        work(Path(sys.argv[1]))
