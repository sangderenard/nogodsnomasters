"""The Dark Studio's photo server: a 1U rack server that takes pictures of the light table from its light bakes.

  ANGLES    every picture it knows by name: its camera, each source's brightness, and its look.
  REST      its network card's contract (rest_chip): submit or cancel an order, read the angles, bakes, orders and state.
  FIRMWARE  `photo_orders`, a Python chip on the card. It checks an order against ANGLES, files it on the server's disk
            and returns; it never traces or draws, so a turn of the graph never waits for a picture.
  WORKER    this module run as a process of its own. It takes the filed orders one at a time: makes or extends the bake,
            draws the view, writes the picture. It holds the disk's lock, so there is never a second one.

The disk is the folder DARK_PHOTO_DISK names:
  <name>.lightbake/       a light bake (spectral-analyzer/docs/LIGHT_BAKES.md); its pictures/ holds the finished pictures
  orders/<number>.json    an order and how far it is; <number>.cancel beside it asks the worker to stop

AN ORDER (JSON; only `angle` and `bake` are needed)
  angle       a name in ANGLES
  bake        the light bake's name
  turn        0 to 1, where the camera of a turning angle stands
  width       pixels across; the angle's own shape is kept
  rays        rays the bake must hold: it is traced further until it does. Without it the bake is drawn as it is
  brightness  {source: brightness}: 0 turns a source off; those not named keep the angle's
  look        {setting: number} over the angle's look
  new_bake    settings (BAKE_SETTINGS) for a bake that does not exist yet
  export      true also writes the bake's USD, glTF and ribbons
"""
from __future__ import annotations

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
                       brightness={**_ALL, CYAN: 40.}, look={"surface": .05}, width=2560),
    "bands": dict(shows="the two rows of fringes on the blue laser's screen",
                  camera=_eye((2.795, 1.425, 1.95), (2.78, 1.405, 2.0795), 11., (1920, 1200)),
                  brightness={CYAN: .35}, look={"surface": .12, "bloom": .05}, width=1920),
    "wave-phase": dict(shows="the phase of the blue laser's wave behind each pair of slits, and its screen",
                       camera="wave", brightness={}, look={}, width=2560),
}
#: what `look` may set: for a view from an eye, and for one from straight above
EYE_LOOK, ABOVE_LOOK = ("fill", "surface", "smooth_px", "bloom"), ("bloom", "parts")
#: a new bake's settings and what each is when an order leaves it out
BAKE_SETTINGS = {
    "omit": ["beamsplitter", "dichroic_mirror", "diffraction_grating"],     # they have no native law yet
    "broadband_lanes": 12, "ray_budget": 4096, "seed": 42, "max_bounces": 8,
    "distance_fade": "divided-out", "lamp_housing_one_in": 16, "ring_wave_grids": False,
}
WIDTHS = (320, 4096)
#: bytes one traced ray takes on the disk, measured on the 43 million ray phase bench (1276 MB)
RAY_BYTES = 31
FREE_BYTES = 10 * 2 ** 30               # left free on the disk after a trace
ORDER_KEYS = {"angle", "bake", "turn", "width", "rays", "brightness", "look", "new_bake", "export"}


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
    _only(order, ORDER_KEYS, "an order")
    if order.get("angle") not in ANGLES:
        raise ValueError(f"angle is one of {', '.join(ANGLES)}")
    bake = order.get("bake")
    if not isinstance(bake, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", bake):
        raise ValueError("bake is a name of small letters, digits and dashes")
    angle, exists = ANGLES[order["angle"]], (Path(disk) / f"{bake}.lightbake/bake.json").exists()
    full = {"angle": order["angle"], "bake": bake}
    if order.get("new_bake") is not None:
        if exists:
            raise ValueError(f"the bake {bake} exists; its settings cannot be changed, so name a new one")
        full["new_bake"] = _bake_settings(order["new_bake"])
        if not order.get("rays"):
            raise ValueError("a new bake needs rays")
    elif not exists and not _bake_ordered(disk, bake):
        raise ValueError(f"there is no bake {bake}; give new_bake to make it")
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
    full["rays"] = _number(order.get("rays", 0), "rays", 0, 1e10, whole=True)
    if full["rays"] * RAY_BYTES + FREE_BYTES > shutil.disk_usage(disk).free:
        raise ValueError(f"{full['rays']} rays do not fit on the disk")
    given = _only(order.get("brightness", {}), {LAMP, GREEN, RED, CYAN}, "brightness")
    full["brightness"] = {**angle["brightness"],
                          **{s: _number(v, f"brightness of {s}", 0., 1e4) for s, v in given.items()}}
    given = _only(order.get("look", {}), ABOVE_LOOK if above else EYE_LOOK, "look")
    full["look"] = {**angle["look"], **{k: _number(v, k, 0., 100.) for k, v in given.items()}}
    if not isinstance(order.get("export", False), bool):
        raise ValueError("export is true or false")
    full["export"] = order.get("export", False)
    return full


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
    part = path.with_suffix(".part")
    part.write_text(json.dumps(record, indent=1), encoding="utf-8")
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
    return any(row["order"]["bake"] == bake and "new_bake" in row["order"] and row["state"] in ("queued", "working")
               for row in read_orders(disk).values())


def submit(disk, order):
    """File a checked order and return its number."""
    full = check_order(order, disk)
    if "new_bake" in full and _bake_ordered(disk, full["bake"]):
        raise ValueError(f"the bake {full['bake']} is already ordered")
    folder = Path(disk) / "orders"
    number = max(read_orders(disk), default=0) + 1
    _write(folder / f"{number:06d}.json", {"order": full, "state": "queued"})
    return number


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


def take(disk, number, order, report):
    """Carry one order out and return its picture's path on the disk."""
    from camera_designer.light_bake import LightBake
    folder = Path(disk) / f"{order['bake']}.lightbake"
    if not (folder / "bake.json").exists():
        report("setting up the bench")
        make_bake(folder, order["new_bake"])
    bake = LightBake(folder)
    held = bake.rays_traced()
    if order["rays"] > held:
        report("tracing", held, order["rays"])
        budget = json.loads((folder / "job/config.json").read_text(encoding="utf-8"))["emitter_sampling"]["ray_budget"]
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
    else:
        from camera_designer.light_bake_picture import save_picture
        report("drawing")
        # one film for each camera, brought up to date by every order that uses it
        turn = f"-{order['turn']:.4f}" if "turn" in order else ""
        view = f"{order['angle']}{turn}-{order['width']}"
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

            def report(doing, done=None, of=None):
                if flag.exists():
                    raise Cancelled
                progress = {} if of is None else {"rays": done, "of": of}
                _write(path, {"order": row["order"], "state": "working", "doing": doing, **progress})

            try:
                report("starting")
                result = {"state": "done", "picture": take(disk, number, row["order"], report)}
            except Cancelled:
                result = {"state": "cancelled"}
            except Exception as error:      # the order's own failure: it is told, and the next order is taken
                result = {"state": "failed", "why": f"{type(error).__name__}: {error}"}
            _write(path, {"order": row["order"], **result, "seconds": round(time.time() - began, 1)})
            flag.unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------ the firmware
def python_program():
    """The Python that runs the worker. Inside Nodus, sys.executable is the host program."""
    if Path(sys.executable).stem.lower().startswith("python"):
        return sys.executable
    return str(Path(sys.base_prefix) / ("python.exe" if os.name == "nt" else "bin/python3"))


def start_worker(disk):
    quiet = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    paths = os.pathsep.join(p for p in sys.path if p)
    return subprocess.Popen([python_program(), "-B", str(Path(__file__).resolve()), str(disk)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env={**os.environ, "PYTHONPATH": paths}, **quiet)


_worker = None          # the worker this chip started
_stopped = None         # the exit code of one that broke; no other is started until a new order comes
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
    rows = [{"order": number, "angle": row["order"]["angle"], "bake": row["order"]["bake"],
             **{k: v for k, v in row.items() if k != "order"}} for number, row in orders.items()]
    return orders, _record({"orders": rows}, LIST_BYTES), _record({"bakes": bakes}, LIST_BYTES)


def _angles():
    return _record({"angles": [{"angle": name, "shows": row["shows"], "width": row["width"],
                                "brightness": row["brightness"], "look": row["look"]}
                               for name, row in ANGLES.items()]}, LIST_BYTES)


def photo_orders(submit_slot, cancel_slot, reply):
    """The card's firmware, one turn. The two slots are mailboxes of "ticket<tab>JSON" lines, emptied here; each gets a
    line in the reply slot. Returns (orders, angles, bakes, submit, cancel, reply)."""
    global _worker, _stopped
    from fab_chips import _answer, _mail

    where = os.environ.get("DARK_PHOTO_DISK")
    answers = []
    for slot, act in ((submit_slot, submit), (cancel_slot, lambda d, body: cancel(d, body.get("order")))):
        for ticket, body in _mail(slot):
            try:
                if not where:
                    raise ValueError("the server has no disk: DARK_PHOTO_DISK is not set")
                record = json.loads(body)
                if not isinstance(record, dict):
                    raise ValueError("a request is a record")
                number = act(where, record)
                answers.append((ticket, json.dumps({"order": number} if number else {"cancelling": record["order"]})))
                _stopped = None
            except (ValueError, OSError) as error:
                answers.append((ticket, json.dumps({"refused": str(error)})))
    if answers:
        reply = _answer(reply, answers)
    empty = bytes(len(submit_slot)), bytes(len(cancel_slot)), reply
    if not where or not Path(where).is_dir():
        return (_record({"orders": []}, LIST_BYTES), _angles(), _record({"bakes": []}, LIST_BYTES), *empty)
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
    return (order_list, _angles(), bake_list, *empty)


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
            pcb.Pin("submit", "state", record(SUBMIT_BYTES, "UTF-8 order mail")),
            pcb.Pin("cancel", "state", record(REPLY_BYTES, "UTF-8 cancel mail")),
            pcb.Pin("reply", "state", record(REPLY_BYTES, "UTF-8 reply mail")))
    controller = server_parts.server_machine(m)
    controller.boards[0].chips.append(pcb.Chip(CHIP, "python", pins, source="dark_photo_server:orders_row",
                                               bus=("disk",)))
    pcb.check_memory(controller)
    board, = (part for part in m.parts if part.identity == f"{IDENTITY}.eth0_board")
    board.attributes["pcb_machine"] = asdict(controller)
    return m


def orders_row(submit, cancel, reply):
    """The chip's entry: its arguments are its pins."""
    return photo_orders(submit, cancel, reply)


if __name__ == "__main__":
    work(Path(sys.argv[1]))
