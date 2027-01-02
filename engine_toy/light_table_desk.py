"""The light table's desk: saved tables on a disk, one order at a time, and what an interface needs to draw them.

``do(disk, order)`` carries out one order and answers with the table as it now stands. An order names a table and one of

    {"table": "orders", "new": true}            an empty board
    {"table": "copy", "copy_of": "orders"}      a saved table under another name
    {"table": "orders"}                         just look
    {"table": "orders", "do": "place", ...}     an operator of light_table_layout, with its arguments

Every accepted order is on the disk before it is answered, so a table is always saved; a refused one changes nothing.
The dark photo server's chip and the page (``python light_table_desk.py DISK [PORT]``, this machine only) use the same
function.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np

import light_table_layout as layout

_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
#: how far past a grating its orders are drawn
ORDER_REACH_M = 0.45


def _path(disk, name):
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise ValueError("a table's name is small letters, digits and dashes")
    return Path(disk) / "tables" / f"{name}.json"


def tables(disk):
    return sorted(path.stem for path in (Path(disk) / "tables").glob("*.json"))


def do(disk, order):
    """Carry out one order; (what `view` tells of the table now, the operator's report or None)."""
    order = dict(order)
    path = _path(disk, order.pop("table", None))
    path.parent.mkdir(parents=True, exist_ok=True)
    report = None
    if "new" in order or "copy_of" in order:
        if path.exists():
            raise ValueError(f"there is a table {path.stem} already")
        if order == {"new": True}:
            scene = layout.new_scene(path.stem)
        elif set(order) == {"copy_of"}:
            scene = {**layout.load(_known(disk, order["copy_of"])), "name": path.stem}
        else:
            raise ValueError("a new table is empty, or a copy of one")
        change = True
    else:
        scene = layout.load(_known(disk, path.stem))
        if order.get("do") == "aim":
            given = {k: v for k, v in order.items() if k != "do"}
            try:
                scene, report = layout.aim(scene, **given)
            except TypeError as error:
                raise ValueError(str(error)) from None
        elif order:
            scene = layout.apply(scene, order)
        change = bool(order)
    seen = view(scene)
    if change:
        layout.save(scene, path)
    return seen, report


def _known(disk, name):
    path = _path(disk, name)
    if not path.exists():
        raise ValueError(f"there is no table {name}")
    return path


def stock():
    """The inventory's keys, by what each stands on."""
    rows = []
    for key in sorted(layout.inventory()):
        if layout._port(key, "ground-anchor") is None:
            continue
        low, high = layout._box(key)
        try:
            layout._optic_height(key)
            post = True
        except ValueError:
            post = False
        rows.append({"item": key, "label": layout._item(key)[0].label, "size_m": (high - low).tolist(), "post": post,
                     "rider": any(p.part_role=="rail-carriage" for p in layout._item(key)[0].parts),
                     "name": layout.WORKING_NAMES.get(key),
                     "takes": "carrier" if layout._port(key, "rail-seat") else "part" if layout._port(key, "deck") else None})
    return rows


def view(scene):
    """The table to draw: every part's upright box in the scene's frame, its own stages, and where the light goes."""
    frames, parts = layout._frames(scene), []
    for part in scene["parts"]:
        turn, at, rise = frames[part["id"]]
        low, high = layout._box(part["item"])
        corners = np.array([(low[0], 0, low[2]), (high[0], 0, low[2]), (high[0], 0, high[2]), (low[0], 0, high[2])])
        stages = []
        for action in (a for a in layout._settable(part["item"]) if a in layout.STEPS):
            joint = layout._joint(part["item"], action)
            unit = math.degrees(1.) if joint["unit"] == "rad" else 1.
            drive, step = layout.STEPS[action]
            stages.append({"action": action, "value": part["joints"].get(action, joint["value"] * unit),
                           "low": joint["limit"]["lower"] * unit, "high": joint["limit"]["upper"] * unit,
                           "unit": "deg" if joint["unit"] == "rad" else "m", "drive": drive, "step": step})
        role = next((r for r in ("sensor-face", "screen-face") if layout._port(part["item"], r)), None)
        kinds = [p.attributes for p in layout._item(part["item"])[0].parts]
        parts.append({**part, "corners": (corners @ turn.T + at)[:, [0, 2]].tolist(),
                      "y": [float(at[1] + low[1] - rise), float(at[1] + high[1])], "stages": stages,
                      "role": "target" if role else "laser" if any(k.get("emitter", {}).get("coherent") for k in kinds)
                      else "grating" if any(k.get("optic", {}).get("form") == "ruled-grating" for k in kinds) else None,
                      "takes": "carrier" if layout._port(part["item"], "rail-seat")
                      else "part" if layout._port(part["item"], "deck") else None})
    pitch = layout.obp.lab_kit("breadboard_pitch_m6")
    return {"scene": scene, "parts": parts, "light": _light(scene, parts), "pitch_m": pitch}


def _light(scene, parts):
    """The lines a laser draws: to the grating it meets and on along that grating's orders, or straight on."""
    lines = []
    gratings = [p["id"] for p in parts if p["role"] == "grating"]
    for part in (p for p in parts if p["role"] == "laser"):
        wavelength = layout.laser_wavelength_m(scene, part["id"])
        r, at, _ = layout._frames(scene)[part["id"]]
        emitter = next(p.attributes["emitter"] for p in layout._item(part["item"])[0].parts if "emitter" in p.attributes)
        start, way = r @ np.asarray(emitter["face_center_m"]) + at, r @ np.asarray(emitter["direction"], np.float64)
        row = lambda a, b, order: {"laser": part["id"], "wavelength_nm": wavelength * 1e9, "order": order,       # noqa: E731
                                   "from": [float(a[0]), float(a[2])], "to": [float(b[0]), float(b[2])]}
        met = None
        for ident in gratings:
            try:
                g = layout._light_on(scene, part["id"], ident)
            except ValueError:
                continue
            if met is None or (g["middle"] - start) @ way < (met["middle"] - start) @ way:
                met = g
        if met is None:
            lines.append(row(start, start + ORDER_REACH_M * way, None))
            continue
        lines.append(row(start, met["middle"], None))
        # the landing law, on a line parallel to the film
        g = {**met, "card": met["middle"] + ORDER_REACH_M * met["normal"]}
        columns = layout._columns(g, met["ruling"])
        for order in range(-9, 10):
            if abs(way @ met["ruling"] + order * wavelength / met["optic"]["pitch_m"]) < .95:
                slide = layout._law("landing", wavelength=wavelength, m=float(order), **columns)["slide"]
                gap = g["card"] + slide * met["ruling"] - met["middle"]
                lines.append(row(met["middle"], met["middle"] + ORDER_REACH_M * gap / np.linalg.norm(gap), order))
    return lines


# ------------------------------------------------------------------------------------------------ the page
def serve(disk, port, *, tuner=None):
    """Publish the photo studios' desk and diagram pages on their local origin.
    The optical engine is loaded only when the first tuner request arrives."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Lock
    page, lock = Path(__file__).with_name("light_table_desk.html"), Lock()
    rays = None
    own = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Desk(BaseHTTPRequestHandler):
        def answer(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def ours(self):
            origin = self.headers.get("Origin")
            if self.headers.get("Host") in own and (origin is None or origin.removeprefix("http://") in own):
                return True
            self.answer(403, {"refused": "this desk answers its own page only"})
            return False

        def do_GET(self):
            if not self.ours():
                return
            url = urlsplit(self.path)
            assets = {"/stages/diagram_curvature.batch.wasm":"application/wasm",
                      "/stages/diagram_curvature.batch.abi.json":"application/json",
                      "/stages/diagram_train.batch.wasm":"application/wasm",
                      "/stages/diagram_train.batch.abi.json":"application/json",
                      "/stages/turing-wasm-shell.js":"text/javascript"}
            if self.path in assets:
                product = Path(disk)/self.path[1:]
                if product.is_file():
                    return self.answer(200, product.read_bytes(), assets[self.path])
                return self.answer(404, {"refused": "Build the diagram fit on this desk disk first"})
            if url.path=="/desk-navigation.js":
                self.answer(200,page.with_name("light_table_navigation.js").read_bytes(),"text/javascript; charset=utf-8")
            elif url.path=="/rays" or (url.path=="/tuner" and "table" in parse_qs(url.query)):
                self.answer(200,page.with_name("light_table_rays.html").read_bytes(),"text/html; charset=utf-8")
            elif url.path == "/tuner":
                self.answer(200,page.with_name("diagram_tuner.html").read_bytes(),"text/html; charset=utf-8")
            elif url.path == "/":
                self.answer(200, page.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/stock":
                self.answer(200, {"stock": stock()})
            elif self.path == "/tables":
                self.answer(200, {"tables": tables(disk)})
            else:
                self.answer(404, {"refused": "nothing here"})

        def do_POST(self):
            if not self.ours():
                return
            size = int(self.headers.get("Content-Length", 0))
            nonlocal tuner, rays
            diagram = self.path=="/diagram"
            table_rays = self.path=="/table-rays"
            if self.path not in ("/do","/diagram","/table-rays") or not self.headers.get("Content-Type", "").startswith("application/json") or size > 65536:
                return self.answer(400, {"refused": "an order is JSON sent to /do"})
            try:
                order = json.loads(self.rfile.read(size))
                if not isinstance(order, dict):
                    raise ValueError("an order is a record")
                if table_rays:
                    path = _path(disk,order.get("table"))
                    _known(disk,path.stem)
                    with lock:
                        if rays is None:
                            from light_table_rays import TableRays
                            rays = TableRays(disk)
                    return self.answer(200,rays.request(path,order))
                if diagram:
                    with lock:
                        if tuner is None:
                            from diagram_tuner import Tuner
                            tuner = Tuner(disk)
                    return self.answer(200,tuner.request(order))
                with lock:
                    table, report = do(disk, order)
                self.answer(200, {**table, "report": report})
            except (ValueError,FloatingPointError) as error:
                self.answer(409, {"refused": str(error)})

        def log_message(self, *_):
            pass

    ThreadingHTTPServer(("127.0.0.1", port), Desk).serve_forever()


if __name__ == "__main__":
    serve(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 8932)
