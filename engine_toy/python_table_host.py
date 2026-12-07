"""Python application host for a real Nodus table context.

The native library owns table layout, raster and hitboxes. A Python class
instance owns application state; this module catches development errors so a
bad edit does not destroy the last working table.
"""

from __future__ import annotations

import copy
import ctypes as C
import json
import os
from pathlib import Path
import struct
import sys
import threading
import traceback
import types
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.compiler.abstract_ui_nodus_rows import CELL_KINDS, ROW_KINDS, compile_table_rows
from src.common.dt_system.engine_api import DtCompatibleEngine
from src.common.dt_system.dt_scaler import Metrics
from src.common.dt_system.state_table import StateTable


class NativeError(RuntimeError):
    pass


class Cell(C.Structure):
    _fields_ = [("kind", C.c_int32), ("text", C.c_char * 96),
                ("flags", C.c_uint32), ("value", C.c_float),
                ("hold_s", C.c_float), ("last_s", C.c_float),
                ("wave", C.c_void_p), ("image", C.c_void_p),
                ("reserved0", C.c_int32)]


class Row(C.Structure):
    _fields_ = [("kind", C.c_int32), ("depth", C.c_int32),
                ("expanded", C.c_int32), ("selected", C.c_int32),
                ("label", C.c_char * 96), ("cells", Cell * 8),
                ("cell_count", C.c_int32), ("reserved0", C.c_int32)]


class Column(C.Structure):
    _fields_ = [("kind", C.c_int32), ("width_px", C.c_int32),
                ("align", C.c_int32)]


class Geometry(C.Structure):
    _fields_ = [("width_px", C.c_int32), ("height_px", C.c_int32),
                ("col_x0", C.c_int32 * 8), ("col_w", C.c_int32 * 8)]


class Hit(C.Structure):
    _fields_ = [(name, C.c_int32) for name in
                ("x0", "y0", "x1", "y1", "row_idx", "col_idx", "cell_kind",
                 "part", "aux0", "aux1")] + [("flags", C.c_uint32)]


StepCallback = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(C.c_float), C.c_int32,
                           C.POINTER(C.c_float), C.c_int32, C.c_double)


def _library_path() -> Path:
    if candidate := os.environ.get("CANVAS_TABLES_LIB"):
        path = Path(candidate)
        if path.is_file():
            return path
        raise NativeError(f"CANVAS_TABLES_LIB does not name a file: {path}")
    roots = [Path(os.environ.get("NODUS_ROOT", "")), Path.cwd() / "nodus"]
    for root in roots:
        for name in ("build/Release/canvas_tables.dll", "build/Debug/canvas_tables.dll",
                     "build/libcanvas_tables.so", "build/libcanvas_tables.dylib"):
            path = root / name
            if path.is_file():
                return path
    raise NativeError("Set CANVAS_TABLES_LIB to the built Nodus table library")


class NodusTable:
    """One persistent native GP_TableContext and its latest AbstractUI rows."""

    def __init__(self, library: str | Path | None = None):
        path = Path(library) if library else _library_path()
        self._dll_dir = os.add_dll_directory(str(path.resolve().parent)) if os.name == "nt" else None
        self.lib = C.CDLL(str(path))
        self.lib.gp_table_create.argtypes = [C.c_void_p]
        self.lib.gp_table_create.restype = C.c_void_p
        self.lib.gp_table_destroy.argtypes = [C.c_void_p]
        self.lib.gp_table_set_columns.argtypes = [C.c_void_p, C.POINTER(Column), C.c_int32]
        self.lib.gp_table_set_rows.argtypes = [C.c_void_p, C.POINTER(Row), C.c_int32]
        self.lib.gp_table_get_geom.argtypes = [C.c_void_p, C.POINTER(Geometry)]
        self.lib.gp_table_render_rgba_with_hits.argtypes = [
            C.c_void_p, C.POINTER(C.c_uint8), C.c_int32, C.POINTER(Geometry),
            C.POINTER(Hit), C.c_int32, C.POINTER(C.c_int32)]
        self.lib.gp_table_set_step_callback.argtypes = [C.c_void_p, StepCallback, C.c_void_p]
        self.lib.gp_table_step.argtypes = [C.c_void_p, C.POINTER(C.c_float), C.c_int32,
                                           C.POINTER(C.c_float), C.c_int32, C.c_double]
        self.context = self.lib.gp_table_create(None)
        if not self.context:
            raise NativeError("Nodus refused to create the table context")
        self.rows = ()
        self.state_instance = None
        self.hits = ()
        self.geometry = Geometry()
        self._columns = None
        self._native_rows = None
        self._step_callback = None
        self._step_error = ""

    def close(self):
        if self.context:
            self.lib.gp_table_destroy(self.context)
            self.context = None
        if self._dll_dir:
            self._dll_dir.close()

    def enable_scene_ticks(self):
        """Bind this table's Python instance to the native Nodus step callback."""
        if self._step_callback is not None:
            return

        def call(_user, _inputs, _in_count, _outputs, _out_count, dt):
            try:
                if self.state_instance is None or not hasattr(self.state_instance, "tick"):
                    raise RuntimeError("table state class has no tick(dt) method")
                self.state_instance.tick(float(dt))
            except BaseException:
                self._step_error = traceback.format_exc()

        self._step_callback = StepCallback(call)
        if self.lib.gp_table_set_step_callback(self.context, self._step_callback, None) != 1:
            self._step_callback = None
            raise NativeError("Nodus refused the table step callback")

    def step(self, dt: float):
        """One externally supplied scene dt; there is no autonomous table clock."""
        if not isinstance(dt, (int, float)) or not 0 < float(dt) < float("inf"):
            raise ValueError("scene dt must be finite and positive")
        if self._step_callback is None:
            raise NativeError("table has no scene tick callback")
        self._step_error = ""
        if self.lib.gp_table_step(self.context, None, 0, None, 0, float(dt)) != 1:
            raise NativeError("Nodus refused the scene dt table tick")
        if self._step_error:
            raise NativeError(self._step_error)
        self.set_rows(self.state_instance.table_rows())

    def set_rows(self, abstract_rows):
        rows = compile_table_rows(abstract_rows)
        count = max(len(row.cells) for row in rows)
        if count < 1 or count > 8:
            raise ValueError("Nodus table needs one to eight cell columns")
        columns = (Column * count)(*(Column(0, 150, 0) for _ in range(count)))
        native = (Row * len(rows))()
        for index, source in enumerate(rows):
            target = native[index]
            target.kind = ROW_KINDS[source.kind]
            target.expanded = 1
            target.label = source.label.encode("utf-8")[:95]
            target.cell_count = len(source.cells)
            for column, cell in enumerate(source.cells):
                target.cells[column].kind = CELL_KINDS[cell.kind]
                target.cells[column].text = (b"0 1 0 0" if cell.kind == "axis"
                                             else cell.text.encode("utf-8")[:95])
                target.cells[column].value = cell.value
                target.cells[column].flags = cell.flags
        if self.lib.gp_table_set_columns(self.context, columns, count) != 1 or \
                self.lib.gp_table_set_rows(self.context, native, len(rows)) != 1:
            raise NativeError("Nodus refused the AbstractUI table rows")
        self._columns, self._native_rows, self.rows = columns, native, rows

    def render(self) -> tuple[bytes, dict]:
        if not self.rows or self.lib.gp_table_get_geom(self.context, C.byref(self.geometry)) != 1:
            raise NativeError("Nodus table has no renderable rows")
        width, height = self.geometry.width_px, self.geometry.height_px
        if not 0 < width <= 4096 or not 0 < height <= 4096:
            raise NativeError("Nodus returned invalid table geometry")
        rgba = (C.c_uint8 * (width * height * 4))()
        hits = (Hit * 1024)()
        written = C.c_int32()
        if self.lib.gp_table_render_rgba_with_hits(self.context, rgba, len(rgba),
                C.byref(self.geometry), hits, len(hits), C.byref(written)) != 1:
            raise NativeError("Nodus table raster failed")
        self.hits = tuple(hits[:written.value])
        model = {"width": width, "height": height,
                 "columns": [{"x": self.geometry.col_x0[i], "width": self.geometry.col_w[i]}
                             for i in range(len(self._columns))],
                 "rows": [{"identity": row.identity, "label": row.label,
                           "cells": [{"identity": cell.identity, "kind": cell.kind,
                                      "text": cell.text, "value": cell.value}
                                     for cell in row.cells]} for row in self.rows]}
        return bytes(rgba), model

    def hit(self, x: int, y: int):
        for hit in self.hits:
            if hit.x0 <= x < hit.x1 and hit.y0 <= y < hit.y1 and \
                    0 <= hit.row_idx < len(self.rows) and 0 <= hit.col_idx < len(self.rows[hit.row_idx].cells):
                return self.rows[hit.row_idx].cells[hit.col_idx], hit
        return None


class LiveTableHost:
    """One Nodus table; optionally attach a Python state-machine class."""

    def __init__(self, source: str | Path, class_name: str | None = None, *, library=None,
                 state_table: StateTable | None = None):
        self.source = Path(source).resolve()
        self.class_name = class_name
        self.library = library
        self.state_table = state_table if state_table is not None else StateTable()
        self.table = None
        self.instance = None
        self.error = ""
        self._mtime = None
        self.lock = threading.RLock()
        self.reload(force=True)

    def reload(self, *, force=False):
        with self.lock:
            checkpoint = None
            try:
                mtime = self.source.stat().st_mtime_ns
                if not force and mtime == self._mtime:
                    return
                checkpoint = self.state_table.snapshot()
                module_name = "_live_nodus_table_state"
                module = types.ModuleType(module_name)
                module.__file__ = str(self.source)
                previous = sys.modules.get(module_name)
                sys.modules[module_name] = module
                try:
                    source = self.source.read_text(encoding="utf-8")
                    exec(compile(source, str(self.source), "exec"), module.__dict__)
                except BaseException:
                    if previous is None:
                        sys.modules.pop(module_name, None)
                    else:
                        sys.modules[module_name] = previous
                    raise
                candidate = (getattr(module, self.class_name)(self.state_table)
                             if self.class_name else None)
                rows = candidate.table_rows() if candidate is not None else module.table_rows()
                if self.table is None:
                    self.table = NodusTable(self.library)
                self.table.set_rows(rows)
                self.instance = candidate
                self.table.state_instance = candidate
                if candidate is not None and hasattr(candidate, "tick"):
                    self.table.enable_scene_ticks()
                self._mtime = mtime
                self.error = ""
            except BaseException:
                if checkpoint is not None:
                    self.state_table.restore(checkpoint)
                self.error = traceback.format_exc()

    def snapshot(self) -> tuple[bytes, dict]:
        with self.lock:
            self.reload()
            if self.table is None:
                return bytes((0, 0, 0, 255)), {"width": 1, "height": 1,
                    "columns": [], "rows": [], "state_class": self.class_name,
                    "error": self.error or "No working table state class has loaded"}
            if self.instance is not None:
                self.table.set_rows(self.instance.table_rows())
            rgba, model = self.table.render()
            model["state_class"] = self.class_name
            model["error"] = self.error
            return rgba, model

    def click(self, x: int, y: int):
        with self.lock:
            self.reload()
            if self.table is None:
                return
            match = self.table.hit(x, y)
            if not match:
                return
            cell, hit = match
            if not cell.destination or self.instance is None:
                return
            checkpoint = self.state_table.snapshot()
            try:
                candidate = copy.copy(self.instance)
                candidate.transition(cell.destination, part=hit.part,
                                     fraction=max(0., min(1., (x-hit.x0)/max(1, hit.x1-hit.x0))))
                self.table.set_rows(candidate.table_rows())
                self.instance = candidate
                self.table.state_instance = candidate
                self.error = ""
            except BaseException:
                self.state_table.restore(checkpoint)
                self.table.set_rows(self.instance.table_rows())
                self.error = traceback.format_exc()


class TableDtEngine(DtCompatibleEngine):
    """Scene-dt adapter for Nodus table ticks; use Turing's worker wrapper."""

    def __init__(self, host: LiveTableHost):
        self.host = host
        self.last_worker_ident = None

    def get_state(self, state=None):
        return self.host.state_table if state is None else state

    def step(self, dt: float, state=None, state_table=None):
        if state_table is not None and state_table is not self.host.state_table:
            raise ValueError("scene dt must use the table's registered StateTable")
        with self.host.lock:
            self.host.reload()
            if self.host.table is None:
                raise NativeError(self.host.error or "No Nodus table is loaded")
            before = self.host.state_table.snapshot()
            try:
                self.host.table.step(dt)
            except BaseException:
                self.host.state_table.restore(before)
                self.host.table.set_rows(self.host.instance.table_rows())
                raise
            self.last_worker_ident = threading.get_ident()
        return True, Metrics(0., 0., 0., 0., advanced_dt=float(dt)), self.get_state(state)


PAGE = """<!doctype html><meta charset=utf-8><title>Python table host</title>
<style>body{background:#101017;color:#eee;font:14px system-ui;margin:20px}canvas{cursor:pointer;max-width:100%;border:1px solid #444}pre{white-space:pre-wrap;color:#ffb4a8}</style>
<h1>Python table host</h1><p>Nodus table raster and hitboxes; Python state class.</p>
<canvas id=table></canvas><p><button id=save>Save table image</button></p><pre id=error></pre>
<script>
const canvas=document.querySelector('#table'),ctx=canvas.getContext('2d');
async function refresh(){
  const [frame,meta]=await Promise.all([fetch('/frame'),fetch('/state').then(r=>r.json())]);
  if(!frame.ok)throw Error(await frame.text());
  canvas.width=meta.width;canvas.height=meta.height;
  const data=new Uint8ClampedArray(await frame.arrayBuffer());
  ctx.putImageData(new ImageData(data,meta.width,meta.height),0,0);
  ctx.fillStyle='#f0f0f5';ctx.font='12px system-ui';
  meta.rows.forEach((row,i)=>{
    const y=(i+.7)*meta.height/meta.rows.length;
    ctx.fillText(row.label,22,y,145);
    row.cells.forEach((cell,j)=>{
      if(cell.kind==='text'||cell.kind==='button')ctx.fillText(cell.text,meta.columns[j].x+6,y,meta.columns[j].width-10);
    });
  });
  document.querySelector('#error').textContent=meta.error;
}
canvas.addEventListener('click',async e=>{
  const box=canvas.getBoundingClientRect();
  await fetch('/click',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({x:Math.floor((e.clientX-box.left)*canvas.width/box.width),y:Math.floor((e.clientY-box.top)*canvas.height/box.height)})});
  await refresh();
});
document.querySelector('#save').addEventListener('click',()=>{
  const link=document.createElement('a');link.download='nodus-table.png';link.href=canvas.toDataURL('image/png');link.click();
});
setInterval(()=>refresh().catch(e=>document.querySelector('#error').textContent=String(e)),400);refresh();
</script>"""


def serve(host: LiveTableHost, *, address="127.0.0.1", port=8765):
    def table_png(rgba: bytes, width: int, height: int) -> bytes:
        def chunk(tag: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + tag + data + \
                   struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
        stride = width * 4
        scanlines = b"".join(b"\0" + rgba[y*stride:(y+1)*stride]
                             for y in range(height))
        return (b"\x89PNG\r\n\x1a\n" +
                chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                if self.path == "/":
                    body, kind = PAGE.encode(), "text/html; charset=utf-8"
                elif self.path in ("/frame", "/state", "/table.png"):
                    rgba, model = host.snapshot()
                    if self.path == "/frame":
                        body, kind = rgba, "application/octet-stream"
                    elif self.path == "/table.png":
                        body, kind = table_png(rgba, model["width"], model["height"]), "image/png"
                    else:
                        body, kind = json.dumps(model).encode(), "application/json"
                else:
                    self.send_error(404); return
                self.send_response(200);self.send_header("Content-Type",kind)
                self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)))
                self.end_headers();self.wfile.write(body)
            except Exception as exc:
                self.send_error(500,str(exc))

        def do_POST(self):
            if self.path != "/click":
                self.send_error(404);return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 256:
                    raise ValueError("invalid click request")
                point = json.loads(self.rfile.read(length))
                host.click(int(point["x"]), int(point["y"]))
                self.send_response(204);self.end_headers()
            except Exception as exc:
                self.send_error(400,str(exc))

    server = ThreadingHTTPServer((address, port), Handler)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        if host.table is not None:
            host.table.close()


__all__ = ["LiveTableHost", "NodusTable", "NativeError", "TableDtEngine", "serve"]
