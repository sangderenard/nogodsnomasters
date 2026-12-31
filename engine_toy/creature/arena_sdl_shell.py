"""Live, watchable Head-to-Head Creature Arena hosted inside the Native C++ SDL3 Shell (`frontend_shell.exe`).

STRICT VIDEO CONTRACT: ZERO Python windows, ZERO pygame display, ZERO moderngl, ZERO browser.
All video output is presented exclusively by the repo's native C++ SDL3 shell (`frontend_shell.exe`)
through a real Nodus `CANVAS V4` graph laid via `nodus_headless.dll`:

    [shell.input.v2] ──► Arena Link (tcp_byte_stream.dll)
                                │
                                ▼  (u64-len + NFRM001 FrameTensorPacket)
                         Arena Frame Decoder (frame_tensor_packet.dll, Mode::decode)
                                │
                                ▼  (U8 [H, W, 4] RGBA Nodus tensor handle)
                         Arena Display (sdl_transmitter.dll) ──► [shell.display]

Usage (from engine_toy):
    python -m creature.arena_sdl_shell person hen dog horse --auto
    python -m creature.arena_sdl_shell person --port 24880

Controls (live inside native `frontend_shell.exe` via `shell.input.v2`):
    S         Deliver identical twin shove to BOTH fighters simultaneously
    M         Toggle Auto-Tournament (runs official unseen seed=7 bouts live)
    O / A     Cycle Opponent solver (Left) / Our Arena solver (Right)
    1..4      Switch species (Person, Hen, Dog, Horse)
    [ / ]     Decrease / increase manual shove strength
    R         Stand both fighters back up & reset round
    F         Toggle DCM capture point & 3D friction-cone contact force arrows
    Space     Pause / resume
"""
from __future__ import annotations

import argparse
import ctypes
import math
import os
import select
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import anybody, arena_bench, aware, live, momentum_wbc, toys

CHECKPOINT_DIR = Path(__file__).resolve().parent / "arena_results" / "checkpoints"
ARENA_CANVAS_DIR = Path(__file__).resolve().parent / "arena_results" / "sdl_shell"

# Exact Nodus C ABI constants (verified from canvas_abi.h, port_empty.h, tensor_abi.h, nodus_shell_contract.h)
GP_CANVAS_PORT_OUT = 0
GP_CANVAS_PORT_IN = 1
GP_CANVAS_ROW_PORT_CONTACT_BASE = 20000
GP_CANVAS_ROW_PORT_STRIDE = 64
K_PORT_EMPTY_SKIP = 4
NODUS_DTYPE_U8 = 7
NODUS_SHELL_INPUT_V2_BYTES = 256  # keys[8](64) + mouse(24) + pads[2](128) + mouse_presses[5](40)
CONTRACT_HELLO_BYTES = 72

# USB HID keyboard scancodes (matching SDL_Scancode in NodusShellInput.keys[8])
HID_A = 4
HID_F = 9
HID_M = 16
HID_O = 18
HID_R = 21
HID_S = 22
HID_1 = 30
HID_2 = 31
HID_3 = 32
HID_4 = 33
HID_SPACE = 44
HID_LBRACKET = 47
HID_RBRACKET = 48


def _find_nodus_bins() -> tuple[Path, Path]:
    """Return `(shell_bin_dir, module_bin_dir)` containing `frontend_shell.exe`, `nodus_headless.dll`,
    and the native Nodus row plugin DLLs (`tcp_byte_stream.dll`, `frame_tensor_packet.dll`, `sdl_transmitter.dll`)."""
    here = Path(__file__).resolve()
    roots = []
    if os.environ.get("NODUS_ROOT"):
        roots.append(Path(os.environ["NODUS_ROOT"]).parent)
        roots.append(Path(os.environ["NODUS_ROOT"]))
    roots.extend((*here.parents, Path(r"F:\nogodsnomasters"), Path(r"C:\dev\Powershell")))

    shell_bin = None
    mod_bin = None
    for r in roots:
        for cand in (
            r / "studio-game" / "build-next" / "Release",
            r / "studio-game" / "build" / "Release",
            r / "nodus" / "build" / "Release",
            r / "build" / "Release",
        ):
            if (cand / "frontend_shell.exe").is_file() and (cand / "nodus_headless.dll").is_file():
                shell_bin = cand
                break
        if shell_bin is not None:
            break
    for r in roots:
        for cand in (
            r / "nodus" / "module_library" / "bin",
            r / "module_library" / "bin",
        ):
            if (cand / "tcp_byte_stream.dll").is_file() and (cand / "sdl_transmitter.dll").is_file():
                mod_bin = cand
                break
        if mod_bin is not None:
            break
    if shell_bin is None or mod_bin is None:
        raise FileNotFoundError(
            "Native Nodus SDL shell (`frontend_shell.exe`, `nodus_headless.dll`, and row DLLs) not found. "
            "Set NODUS_ROOT to your nodus checkout (e.g. F:\\nogodsnomasters\\nodus)."
        )
    return shell_bin, mod_bin


# ------------------------------------------------------------------ Nodus CANVAS V4 laying via nodus_headless.dll
class _GP_CanvasModuleDesc(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int32),
        ("y", ctypes.c_int32),
        ("w", ctypes.c_int32),
        ("h", ctypes.c_int32),
        ("label", ctypes.c_char * 64),
    ]


class _GP_CanvasEdgeDesc(ctypes.Structure):
    _fields_ = [
        ("a_module", ctypes.c_int32),
        ("a_contact_idx", ctypes.c_int32),
        ("b_module", ctypes.c_int32),
        ("b_contact_idx", ctypes.c_int32),
    ]


class _NodusHeadlessFifoConfig(ctypes.Structure):
    _fields_ = [
        ("token_bytes", ctypes.c_int32),
        ("slots", ctypes.c_int32),
        ("top_k", ctypes.c_int32),
        ("type_id", ctypes.c_int32),
        ("layout", ctypes.c_int32),
        ("dtype", ctypes.c_int32),
        ("backend_type", ctypes.c_int32),
    ]


def _contact(row: int, port: int) -> int:
    return GP_CANVAS_ROW_PORT_CONTACT_BASE + row * GP_CANVAS_ROW_PORT_STRIDE + port


_LAY_CANVAS_SUBPROC = r"""
import ctypes, os, shutil, struct, sys
from pathlib import Path

bin_dir = Path(sys.argv[1])
mod_bin = Path(sys.argv[2])
out_canvas = Path(sys.argv[3])
tcp_port = int(sys.argv[4])
width = int(sys.argv[5])
height = int(sys.argv[6])

GP_CANVAS_PORT_OUT = 0
GP_CANVAS_PORT_IN = 1
GP_CANVAS_ROW_PORT_CONTACT_BASE = 20000
GP_CANVAS_ROW_PORT_STRIDE = 64
K_PORT_EMPTY_SKIP = 4
NODUS_SHELL_INPUT_V2_BYTES = 256

os.environ["PATH"] = str(bin_dir) + os.pathsep + str(mod_bin) + os.pathsep + os.environ.get("PATH", "")
if hasattr(os, "add_dll_directory"):
    os.add_dll_directory(str(bin_dir))
    os.add_dll_directory(str(mod_bin))

dll = ctypes.CDLL(str(bin_dir / "nodus_headless.dll"))

class _GP_CanvasModuleDesc(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32), ("w", ctypes.c_int32), ("h", ctypes.c_int32), ("label", ctypes.c_char * 64)]

class _GP_CanvasEdgeDesc(ctypes.Structure):
    _fields_ = [("a_module", ctypes.c_int32), ("a_contact_idx", ctypes.c_int32), ("b_module", ctypes.c_int32), ("b_contact_idx", ctypes.c_int32)]

class _NodusHeadlessFifoConfig(ctypes.Structure):
    _fields_ = [("token_bytes", ctypes.c_int32), ("slots", ctypes.c_int32), ("top_k", ctypes.c_int32), ("type_id", ctypes.c_int32), ("layout", ctypes.c_int32), ("dtype", ctypes.c_int32), ("backend_type", ctypes.c_int32)]

dll.nodus_headless_create.restype = ctypes.c_void_p
dll.nodus_headless_destroy.argtypes = [ctypes.c_void_p]
dll.nodus_headless_add_module.argtypes = [ctypes.c_void_p, ctypes.POINTER(_GP_CanvasModuleDesc)]
dll.nodus_headless_add_module.restype = ctypes.c_int32
dll.nodus_headless_claim_module_identity.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int32]
dll.nodus_headless_claim_module_identity.restype = ctypes.c_int32
dll.nodus_headless_set_module_stack_contract.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32]
dll.nodus_headless_set_module_stack_contract.restype = ctypes.c_int32
dll.nodus_headless_set_module_empty_input.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32]
dll.nodus_headless_set_module_empty_input.restype = ctypes.c_int32
dll.nodus_headless_load_row_library.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int32]
dll.nodus_headless_load_row_library.restype = ctypes.c_int32
dll.nodus_headless_bind_plugin_tool.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p]
dll.nodus_headless_bind_plugin_tool.restype = ctypes.c_int32
dll.nodus_headless_set_row_state.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_char_p, ctypes.c_size_t]
dll.nodus_headless_set_row_state.restype = ctypes.c_int32
dll.nodus_headless_declare_canvas_port.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32, ctypes.c_int32]
dll.nodus_headless_declare_canvas_port.restype = ctypes.c_int32
dll.nodus_headless_canvas_root_module.argtypes = [ctypes.c_void_p]
dll.nodus_headless_canvas_root_module.restype = ctypes.c_int32
dll.nodus_headless_abstract_tensor_type_id.restype = ctypes.c_int32
dll.nodus_headless_add_edge.argtypes = [ctypes.c_void_p, ctypes.POINTER(_GP_CanvasEdgeDesc), ctypes.c_int32]
dll.nodus_headless_add_edge.restype = ctypes.c_int32
dll.nodus_headless_configure_edge_fifo.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.POINTER(_NodusHeadlessFifoConfig)]
dll.nodus_headless_configure_edge_fifo.restype = ctypes.c_int32
dll.nodus_headless_set_port_empty.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
dll.nodus_headless_set_port_empty.restype = ctypes.c_int32
dll.nodus_headless_save_file.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
dll.nodus_headless_save_file.restype = ctypes.c_int32

def _contact(row, port):
    return GP_CANVAS_ROW_PORT_CONTACT_BASE + row * GP_CANVAS_ROW_PORT_STRIDE + port

out_canvas.parent.mkdir(parents=True, exist_ok=True)
if out_canvas.exists():
    out_canvas.unlink()
sidecar = Path(str(out_canvas) + ".modules")
if sidecar.exists():
    shutil.rmtree(sidecar, ignore_errors=True)

g = dll.nodus_headless_create()
if not g:
    raise RuntimeError("nodus_headless_create failed")
try:
    def add_table(label, x):
        d = _GP_CanvasModuleDesc(x=x, y=80, w=260, h=110, label=label.encode("utf-8")[:63])
        mid = dll.nodus_headless_add_module(g, ctypes.byref(d))
        if mid < 0: raise RuntimeError(f"add_module failed for {label}")
        if not dll.nodus_headless_claim_module_identity(g, mid, label.encode("utf-8"), None, 0): raise RuntimeError(f"identity failed for {label}")
        if not dll.nodus_headless_set_module_stack_contract(g, mid, 1): raise RuntimeError(f"stack contract failed for {label}")
        if not dll.nodus_headless_set_module_empty_input(g, mid, 1): raise RuntimeError(f"empty input failed for {label}")
        return mid

    def bind_row(table, lib):
        tid = ctypes.create_string_buffer(512)
        if not dll.nodus_headless_load_row_library(str(lib).encode("utf-8"), tid, 512): raise RuntimeError(f"load_row_library failed for {lib}")
        row = dll.nodus_headless_bind_plugin_tool(g, table, tid.value)
        if row < 0: raise RuntimeError(f"bind_plugin_tool failed for {tid.value}")
        return row

    m_link = add_table("Arena Link", 80)
    r_link = bind_row(m_link, mod_bin / "tcp_byte_stream.dll")
    sid = b"creature_arena_stream"
    tcp_state = (
        struct.pack("<III", 0x31424354, 3, len(sid)) + sid
        + struct.pack("<QQQQ", tcp_port, 8 * 1024 * 1024, 4, 0)
        + struct.pack("<ii", NODUS_SHELL_INPUT_V2_BYTES, -1)
        + struct.pack("<BBB", 1, 1, 0)
    )
    if not dll.nodus_headless_set_row_state(g, m_link, r_link, tcp_state, len(tcp_state)):
        raise RuntimeError("set_row_state failed for Arena Link")

    m_dec = add_table("Arena Frame Decoder", 380)
    r_dec = bind_row(m_dec, mod_bin / "frame_tensor_packet.dll")
    pkt_state = struct.pack("<IIIIQI", 0x31505446, 2, 2, 0, 8 * 1024 * 1024, 2)
    if not dll.nodus_headless_set_row_state(g, m_dec, r_dec, pkt_state, len(pkt_state)):
        raise RuntimeError("set_row_state failed for Arena Frame Decoder")

    m_disp = add_table("Arena Display", 680)
    r_disp = bind_row(m_disp, mod_bin / "sdl_transmitter.dll")
    tx_state = struct.pack("<4sII", b"HSDX", 1, width * height * 4)
    if not dll.nodus_headless_set_row_state(g, m_disp, r_disp, tx_state, len(tx_state)):
        raise RuntimeError("set_row_state failed for Arena Display")

    tensor_tid = int(dll.nodus_headless_abstract_tensor_type_id())
    fifo_in = _NodusHeadlessFifoConfig(NODUS_SHELL_INPUT_V2_BYTES, 2, 0, -1, 2, 0, 0)
    fifo_pix = _NodusHeadlessFifoConfig(8, 2, 0, tensor_tid, 2, 16, 0)
    fifo_link = _NodusHeadlessFifoConfig(4, 2, 0, -1, 2, 0, 0)

    def add_wire(a_m, a_c, b_m, b_c, cfg):
        e_desc = _GP_CanvasEdgeDesc(a_m, a_c, b_m, b_c)
        e_idx = dll.nodus_headless_add_edge(g, ctypes.byref(e_desc), 0)
        cfg_ok = dll.nodus_headless_configure_edge_fifo(g, e_idx, ctypes.byref(cfg)) if e_idx >= 0 else 0
        if e_idx < 0 or not cfg_ok:
            raise RuntimeError(f"wire failed ({a_m}:{a_c} -> {b_m}:{b_c}) e_idx={e_idx} cfg_ok={cfg_ok}")

    p_in = dll.nodus_headless_declare_canvas_port(g, b"shell.input.v2", GP_CANVAS_PORT_IN, 1)
    p_disp = dll.nodus_headless_declare_canvas_port(g, b"shell.display", GP_CANVAS_PORT_OUT, 1)
    p_lnk = dll.nodus_headless_declare_canvas_port(g, b"shell.link", GP_CANVAS_PORT_OUT, 1)
    if p_in < 0 or p_disp < 0 or p_lnk < 0:
        raise RuntimeError("declare_canvas_port failed")
    root = int(dll.nodus_headless_canvas_root_module(g))

    add_wire(root, p_in, m_link, _contact(r_link, 0), fifo_in)
    add_wire(m_link, _contact(r_link, 1), m_dec, _contact(r_dec, 0), fifo_pix)
    add_wire(m_dec, _contact(r_dec, 1), m_disp, _contact(r_disp, 0), fifo_pix)
    add_wire(m_disp, _contact(r_disp, 1), root, p_disp, fifo_pix)
    add_wire(m_link, _contact(r_link, 2), root, p_lnk, fifo_link)

    for mod, row, pin in ((m_link, r_link, 0), (m_dec, r_dec, 0), (m_disp, r_disp, 0)):
        dll.nodus_headless_set_port_empty(g, mod, _contact(row, pin), K_PORT_EMPTY_SKIP)

    if not dll.nodus_headless_save_file(g, str(out_canvas).encode("utf-8")):
        raise RuntimeError(f"nodus_headless_save_file failed for {out_canvas}")
finally:
    dll.nodus_headless_destroy(g)
print("CANVAS_LAID_OK", out_canvas)
"""


def lay_arena_sdl_canvas(
    out_canvas: Path,
    tcp_port: int,
    *,
    width: int = 960,
    height: int = 540,
    nodus_root: Path | None = None,
) -> tuple[Path, Path]:
    """Lay the native SDL shell Arena head `CANVAS V4` via `nodus_headless.dll` in a clean stdlib subprocess.

    Returns `(canvas_path, frontend_shell_exe)`.
    """
    bin_dir, mod_bin = _find_nodus_bins()
    shell_exe = bin_dir / "frontend_shell.exe"
    out_canvas = Path(out_canvas).resolve()
    res = subprocess.run(
        [sys.executable, "-c", _LAY_CANVAS_SUBPROC, str(bin_dir), str(mod_bin), str(out_canvas), str(tcp_port), str(width), str(height)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or not out_canvas.is_file():
        raise RuntimeError(f"lay_arena_sdl_canvas failed (rc={res.returncode}):\n{res.stdout}\n{res.stderr}")
    return out_canvas, shell_exe


def pack_frame_tensor_packet(rgba: np.ndarray) -> bytes:
    """Encode a contiguous `uint8 [H, W, 4]` RGBA image into Nodus `NFRM001\\0` FrameTensorPacket."""
    arr = np.ascontiguousarray(rgba, dtype=np.uint8)
    h, w, c = arr.shape
    assert c == 4
    total = h * w * 4
    header = struct.pack(
        "<8sIIIIQQQQ",
        b"NFRM001\x00",
        NODUS_DTYPE_U8,
        3,
        2,  # sRGB
        0,  # top-left origin
        total,
        h,
        w,
        4,
    )
    payload = header + arr.tobytes()
    return struct.pack("<Q", len(payload)) + payload


# ------------------------------------------------------------------ Pure in-memory NumPy 3D + HUD rasterizer
_FONT5X7 = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01111", "10000", "10000", "10111", "10001", "10001", "01110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10011", "10101", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "00100", "00100"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "|": ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
    "[": ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    "]": ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def _draw_text(img: np.ndarray, text: str, x: int, y: int, color: tuple[int, int, int], scale: int = 2) -> None:
    h, w, _ = img.shape
    cx = x
    for ch in text.upper():
        glyph = _FONT5X7.get(ch, _FONT5X7[" "])
        for row_i, bits in enumerate(glyph):
            py0 = y + row_i * scale
            if py0 >= h or py0 + scale <= 0:
                continue
            for col_i, bit in enumerate(bits):
                if bit == "1":
                    px0 = cx + col_i * scale
                    if px0 >= w or px0 + scale <= 0:
                        continue
                    img[max(0, py0) : min(h, py0 + scale), max(0, px0) : min(w, px0 + scale), :3] = color
        cx += 6 * scale


def _draw_rect(img: np.ndarray, x0: int, y0: int, rw: int, rh: int, color: tuple[int, int, int], alpha: float = 1.0) -> None:
    h, w, _ = img.shape
    xa, xb = max(0, x0), min(w, x0 + rw)
    ya, yb = max(0, y0), min(h, y0 + rh)
    if xa >= xb or ya >= yb:
        return
    if alpha >= 0.999:
        img[ya:yb, xa:xb, :3] = color
    else:
        patch = img[ya:yb, xa:xb, :3].astype(np.float32)
        c = np.array(color, dtype=np.float32)
        img[ya:yb, xa:xb, :3] = (patch * (1.0 - alpha) + c * alpha).astype(np.uint8)


def _draw_line(img: np.ndarray, x0: float, y0: float, x1: float, y1: float, color: tuple[int, int, int], thick: int = 1) -> None:
    h, w, _ = img.shape
    dx, dy = x1 - x0, y1 - y0
    steps = int(max(abs(dx), abs(dy))) + 1
    if steps <= 0 or steps > 2000:
        return
    t = np.linspace(0.0, 1.0, steps)
    xs = np.rint(x0 + dx * t).astype(np.int32)
    ys = np.rint(y0 + dy * t).astype(np.int32)
    r = max(0, thick // 2)
    for ox in range(-r, r + 1):
        for oy in range(-r, r + 1):
            xx = xs + ox
            yy = ys + oy
            ok = (xx >= 0) & (xx < w) & (yy >= 0) & (yy < h)
            img[yy[ok], xx[ok], :3] = color


def _draw_disk(img: np.ndarray, cx: float, cy: float, radius: int, color: tuple[int, int, int]) -> None:
    h, w, _ = img.shape
    ix, iy = int(round(cx)), int(round(cy))
    x0, x1 = max(0, ix - radius), min(w, ix + radius + 1)
    y0, y1 = max(0, iy - radius), min(h, iy + radius + 1)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.ogrid[y0:y1, x0:x1]
    mask = (xx - ix) ** 2 + (yy - iy) ** 2 <= radius * radius
    img[y0:y1, x0:x1, :3][mask] = color


def _look_proj(eye: np.ndarray, at: np.ndarray, aspect: float, fov: float = 0.70) -> np.ndarray:
    z = eye - at
    z = z / max(float(np.linalg.norm(z)), 1e-9)
    x = np.cross(np.array([0.0, 1.0, 0.0]), z)
    x = x / max(float(np.linalg.norm(x)), 1e-9)
    y = np.cross(z, x)
    v = np.eye(4)
    v[:3, :3] = np.stack([x, y, z], axis=0)
    v[:3, 3] = -v[:3, :3] @ eye
    f = 1.0 / math.tan(fov / 2.0)
    near, far = 0.05, 100.0
    p = np.array(
        [
            [f / aspect, 0.0, 0.0, 0.0],
            [0.0, f, 0.0, 0.0],
            [0.0, 0.0, (far + near) / (near - far), 2.0 * far * near / (near - far)],
            [0.0, 0.0, -1.0, 0.0],
        ],
        dtype=float,
    )
    return p @ v


# ------------------------------------------------------------------ Live Arena Engine
class ArenaFighter:
    def __init__(self, label: str, spec: str, side: str, one: live.Live, spot: np.ndarray, controller=None):
        self.label = label
        self.spec = spec
        self.side = side
        self.one = one
        self.spot = spot.copy()
        self.controller = controller
        self.scale = 1.25 / max(float(one.tall), 0.15)
        self.pace = float(one.tall) ** 0.5
        self.bout_ticks = 0
        self.up_ticks = 0
        self.down_ticks = 0
        self.tipped = False

    def reset_bout(self) -> None:
        self.one.pain.clear()
        self.bout_ticks = self.up_ticks = self.down_ticks = 0
        self.tipped = False

    def tick_one(self) -> None:
        if self.controller is not None:
            arena_bench.tick_with_controller(self.one, self.controller)
        else:
            self.one.tick()
        s = self.one.spans
        self.bout_ticks += 1
        by, ty = float(s["being"][4]), float(s["turn"][4])
        if by < 0.85:
            self.tipped = True
        if not self.tipped:
            self.up_ticks += 1
        if ty < 0.5 or by < 0.5:
            self.down_ticks += 1

    def world_pt(self, p: np.ndarray) -> np.ndarray:
        return self.scale * np.asarray(p, dtype=float) + self.spot

    @property
    def uptime_pct(self) -> float:
        return 100.0 * self.up_ticks / max(self.bout_ticks, 1)

    @property
    def status_text(self) -> str:
        s = self.one.spans
        if float(s["turn"][4]) < 0.5 or float(s["being"][4]) < 0.5:
            return "DOWN"
        if float(s["being"][4]) < 0.85:
            return "TIPPING"
        return "UPRIGHT"


def available_our_specs(species: str) -> list[tuple[str, str]]:
    specs: list[tuple[str, str]] = []
    arena_ckpt = CHECKPOINT_DIR / f"{species}_arena.npz"
    if arena_ckpt.is_file():
        specs.append((f"ARENANET+WBC", f"arena:{arena_ckpt}"))
    wbc_ckpt = CHECKPOINT_DIR / f"{species}_wbc.json"
    if wbc_ckpt.is_file():
        specs.append(("MOMENTUMWBC-OPT", f"wbc:{wbc_ckpt}"))
    specs.append(("MOMENTUMWBC", "wbc"))
    return specs


class NativeSDLArenaServer:
    """Runs twin fighters on unmodified LLVM plant and streams frames to native `frontend_shell.exe`."""

    def __init__(
        self,
        species_list: list[str],
        *,
        width: int = 960,
        height: int = 540,
        auto_mode: bool = True,
        suite: str = "winners",
    ):
        self.w, self.h = width, height
        self.lut = arena_bench.stock_lookup()
        self.species_list = [s for s in species_list if s in self.lut] or ["person", "hen", "dog", "horse"]
        self.species_idx = 0
        self.herds: dict[str, live.Herd] = {}
        self.opp_specs: list[tuple[str, str]] = []
        self.our_specs: list[tuple[str, str]] = []
        self.opp_idx = 0
        self.our_idx = 0
        self.left: ArenaFighter | None = None
        self.right: ArenaFighter | None = None

        self.auto_mode = auto_mode
        self.suite = suite
        self.bouts: list[tuple[float, float]] = []
        self.bout_idx = 0
        self.bout_phase = "idle"
        self.bout_timer = 0.0
        self.strength = 0.60
        self.paused = False
        self.show_forces = True
        self.wins_left = self.wins_right = self.draws = 0
        self.last_msg = "PRESS S TO SHOVE | M AUTO | O/A SOLVERS | 1-4 SPECIES"
        self.prev_keys = [0] * 8
        self.yaw = 0.14
        self.pitch = 0.22
        self._load_species(0)

    def _load_species(self, idx: int) -> None:
        self.species_idx = idx % len(self.species_list)
        sp = self.species_list[self.species_idx]
        _, group, fp = self.lut[sp]
        if sp not in self.herds:
            body = (toys if group == 2 else anybody).load(str(fp))
            self.herds[sp] = live.Herd([body])
        self.opp_specs = arena_bench.default_opponent_specs(sp)
        self.opp_idx = len(self.opp_specs) - 1
        self.our_specs = available_our_specs(sp)
        self.our_idx = 0
        self.wins_left = self.wins_right = self.draws = 0
        self.bouts = (
            arena_bench.winners_shoves(seed=7) if self.suite == "winners" else arena_bench.evolve_shoves(seed=7)
        )
        self.bout_idx = 0
        self._spawn_fighters()
        if self.auto_mode:
            self._start_auto_bout()

    def _spawn_fighters(self) -> None:
        sp = self.species_list[self.species_idx]
        herd = self.herds[sp]
        opp_label, opp_spec = self.opp_specs[self.opp_idx]
        our_label, our_spec = self.our_specs[self.our_idx]

        one_l = arena_bench.make_opponent(herd, opp_spec)
        one_r = live.Live(herd, herd[0].body)
        ctrl_r = arena_bench.make_controller(one_r, our_spec)

        self.left = ArenaFighter(opp_label, opp_spec, "left", one_l, np.array([-1.05, 0.0, 0.0]), controller=None)
        self.right = ArenaFighter(our_label, our_spec, "right", one_r, np.array([+1.05, 0.0, 0.0]), controller=ctrl_r)

    def _twin_shove(self, vx_norm: float, vz_norm: float, tag: str = "") -> None:
        assert self.left is not None and self.right is not None
        self.left.reset_bout()
        self.right.reset_bout()
        for f in (self.left, self.right):
            f.one.shove(vx_norm * f.pace, vz_norm * f.pace)
        self.last_msg = f"{tag}SHOVE {math.hypot(vx_norm, vz_norm):.2f} M/S*SQRT(H)"

    def _start_auto_bout(self) -> None:
        self._spawn_fighters()
        self.bout_phase = "settle"
        self.bout_timer = 0.0

    def _finish_auto_bout(self) -> None:
        assert self.left is not None and self.right is not None
        lu, ru = self.left.uptime_pct, self.right.uptime_pct
        ld, rd = float(self.left.one.pain.damage.sum()), float(self.right.one.pain.damage.sum())
        if ru > lu + 2.0 or (abs(ru - lu) <= 2.0 and rd < 0.92 * ld):
            self.wins_right += 1
            self.last_msg = f"BOUT {self.bout_idx + 1}: OURS WINS ({ru:.0f}% VS {lu:.0f}%)"
        elif lu > ru + 2.0 or (abs(ru - lu) <= 2.0 and ld < 0.92 * rd):
            self.wins_left += 1
            self.last_msg = f"BOUT {self.bout_idx + 1}: OPP WINS ({lu:.0f}% VS {ru:.0f}%)"
        else:
            self.draws += 1
            self.last_msg = f"BOUT {self.bout_idx + 1}: DRAW ({ru:.0f}% VS {lu:.0f}%)"
        self.bout_idx = (self.bout_idx + 1) % len(self.bouts)
        self._start_auto_bout()

    def handle_shell_input(self, payload: bytes) -> None:
        if len(payload) < 64:
            return
        keys = struct.unpack_from("<8Q", payload, 0)
        def edge(sc: int) -> bool:
            w, b = sc >> 6, 1 << (sc & 63)
            return bool(keys[w] & b) and not bool(self.prev_keys[w] & b)

        if edge(HID_S):
            ang = time.perf_counter() * 1.7
            self._twin_shove(self.strength * math.sin(ang), self.strength * math.cos(ang), tag="TWIN ")
        elif edge(HID_M):
            self.auto_mode = not self.auto_mode
            if self.auto_mode:
                self._start_auto_bout()
            else:
                self.bout_phase = "idle"
        elif edge(HID_O):
            self.opp_idx = (self.opp_idx + 1) % len(self.opp_specs)
            self._spawn_fighters()
        elif edge(HID_A):
            self.our_idx = (self.our_idx + 1) % len(self.our_specs)
            self._spawn_fighters()
        elif edge(HID_R):
            self._spawn_fighters()
        elif edge(HID_F):
            self.show_forces = not self.show_forces
        elif edge(HID_SPACE):
            self.paused = not self.paused
        elif edge(HID_LBRACKET):
            self.strength = max(0.1, self.strength - 0.1)
        elif edge(HID_RBRACKET):
            self.strength = min(1.2, self.strength + 0.1)
        for k_i, sc in enumerate((HID_1, HID_2, HID_3, HID_4)):
            if edge(sc) and k_i < len(self.species_list):
                self._load_species(k_i)
        self.prev_keys = list(keys)

    def step_sim(self, dt_wall: float) -> None:
        if self.paused or self.left is None or self.right is None:
            return
        ticks = max(1, min(12, int(round(dt_wall / self.left.one.dt))))
        for _ in range(ticks):
            self.left.tick_one()
            self.right.tick_one()
        sim_dt = ticks * self.left.one.dt
        if self.auto_mode:
            self.bout_timer += sim_dt
            if self.bout_phase == "settle" and self.bout_timer >= 0.22:
                sp, ang = self.bouts[self.bout_idx]
                self._twin_shove(sp * math.sin(ang), sp * math.cos(ang), tag=f"BOUT {self.bout_idx + 1} ")
                self.bout_phase = "combat"
                self.bout_timer = 0.0
            elif self.bout_phase == "combat" and self.bout_timer >= 3.0:
                self._finish_auto_bout()

    def render_rgba(self) -> np.ndarray:
        """Rasterize the side-by-side 3D Arena + HUD directly into a `uint8 [H, W, 4]` RGBA tensor."""
        assert self.left is not None and self.right is not None
        img = np.zeros((self.h, self.w, 4), dtype=np.uint8)
        img[:, :, 0] = 12
        img[:, :, 1] = 28
        img[:, :, 2] = 34
        img[:, :, 3] = 255

        eye = np.array([math.sin(self.yaw) * 4.4, 1.85, math.cos(self.yaw) * 4.4])
        vp = _look_proj(eye, np.array([0.0, 0.72, 0.0]), self.w / self.h)

        def proj(pt: np.ndarray) -> tuple[float, float, float]:
            v = vp @ np.array([pt[0], pt[1], pt[2], 1.0])
            d = max(float(v[3]), 1e-4)
            return (0.5 + 0.5 * float(v[0]) / d) * self.w, (0.5 - 0.5 * float(v[1]) / d) * self.h, d

        # Floor grid & center arena ring divider
        for gx in range(-4, 5):
            a = proj(np.array([float(gx), 0.0, -3.5]))
            b = proj(np.array([float(gx), 0.0, +3.5]))
            col = (75, 175, 185) if gx == 0 else (26, 56, 64)
            _draw_line(img, a[0], a[1], b[0], b[1], col, 2 if gx == 0 else 1)
        for gz in range(-3, 4):
            a = proj(np.array([-4.0, 0.0, float(gz)]))
            b = proj(np.array([+4.0, 0.0, float(gz)]))
            _draw_line(img, a[0], a[1], b[0], b[1], (26, 56, 64), 1)

        # Draw both articulated 3D skeletons, upright vectors, DCM, and 3D contact force arrows
        for fighter, main_col, bone_col in (
            (self.left, (255, 165, 90), (235, 130, 70)),
            (self.right, (85, 240, 215), (70, 210, 195)),
        ):
            one = fighter.one
            s = one.spans
            turns, places = one.pose()
            sk = one.body.skeleton
            # Shadow + Bones
            for i, up in enumerate(sk.parent):
                if up >= 0:
                    p0 = fighter.world_pt(places[up])
                    p1 = fighter.world_pt(places[i])
                    s0, s1 = proj(np.array([p0[0], 0.005, p0[2]])), proj(np.array([p1[0], 0.005, p1[2]]))
                    _draw_line(img, s0[0], s0[1], s1[0], s1[1], (8, 18, 22), 3)
                    q0, q1 = proj(p0), proj(p1)
                    _draw_line(img, q0[0], q0[1], q1[0], q1[1], bone_col, 4)
            for p_raw in places:
                q = proj(fighter.world_pt(p_raw))
                _draw_disk(img, q[0], q[1], 3, main_col)

            # Upright vector & CoM marker
            being = fighter.world_pt(s["being"][:3])
            com = fighter.world_pt(s["sense"][[15, 18, 16]])
            pb, pc = proj(being), proj(com)
            pup = proj(being + np.array([0.0, 0.35, 0.0]))
            pnow = proj(being + 0.35 * s["being"][3:6])
            _draw_line(img, pb[0], pb[1], pup[0], pup[1], (90, 210, 235), 2)
            _draw_line(img, pb[0], pb[1], pnow[0], pnow[1], main_col, 3)
            _draw_disk(img, pc[0], pc[1], 5, (250, 250, 245))

            # Solved 3D friction-cone contact forces + DCM capture point (for our solver)
            if self.show_forces:
                wbc = fighter.controller if hasattr(fighter.controller, "last_state") else getattr(fighter.controller, "wbc", None)
                if wbc is not None and wbc.last_state:
                    dcm = wbc.last_state["dcm_xz"]
                    yg = float(s["height"][0])
                    pd = proj(fighter.world_pt(np.array([dcm[0], yg + 0.01, dcm[1]])))
                    _draw_disk(img, pd[0], pd[1], 5, (100, 255, 160))
                    f_phys = wbc._buf_f_state[: 3 * momentum_wbc.WBC_P].reshape(momentum_wbc.WBC_P, 3) * wbc.mg
                    spots = s["spots"].reshape(wbc.P, 3)
                    for k in range(wbc.P):
                        if wbc._buf_w_foot[k] > 0.05 and f_phys[k, 1] > 0.03 * wbc.mg:
                            fvec = f_phys[k] / wbc.mg
                            pa = proj(fighter.world_pt(spots[k]))
                            pb2 = proj(fighter.world_pt(spots[k] + 0.30 * wbc.tall * fvec))
                            _draw_line(img, pa[0], pa[1], pb2[0], pb2[1], (105, 255, 185), 2)

        # HUD Top Banner
        _draw_rect(img, 0, 0, self.w, 56, (8, 18, 22), 0.85)
        sp_name = self.species_list[self.species_idx].upper()
        _draw_text(
            img,
            f"CREATURE ARENA SDL | {sp_name} | OPP {self.wins_left} - {self.wins_right} OURS (D {self.draws})",
            14,
            10,
            (225, 245, 240),
            2,
        )
        _draw_text(img, self.last_msg[:74], 14, 34, (255, 215, 120), 1)

        # Left & Right Fighter Cards
        for fighter, x0, accent in ((self.left, 14, (255, 165, 90)), (self.right, self.w - 294, (85, 240, 215))):
            _draw_rect(img, x0, 68, 280, 126, (10, 20, 24), 0.82)
            _draw_text(img, f"{fighter.label[:20]}", x0 + 8, 76, accent, 2)
            st_col = (100, 245, 165) if fighter.status_text == "UPRIGHT" else (255, 110, 95)
            _draw_text(img, f"{fighter.status_text}  UP {fighter.uptime_pct:5.1f}%", x0 + 8, 98, st_col, 1)
            dmg = fighter.one.pain.damage.sum(0)
            for idx, (kname, val, sc) in enumerate(zip(("IMP", "EXT", "EXR", "JRK"), dmg, (0.4, 0.2, 30.0, 120.0))):
                yy = 114 + idx * 18
                _draw_text(img, f"{kname} {val:5.1f}", x0 + 8, yy, (205, 225, 220), 1)
                bx, bw = x0 + 104, 164
                _draw_rect(img, bx, yy, bw, 9, (30, 48, 54), 1.0)
                frac = min(1.0, float(val) / sc)
                bcol = (95, 230, 165) if frac < 0.45 else ((255, 200, 85) if frac < 0.8 else (255, 95, 85))
                _draw_rect(img, bx, yy, int(bw * frac), 9, bcol, 1.0)

        # Bottom Controls Strip
        _draw_rect(img, 0, self.h - 24, self.w, 24, (8, 18, 22), 0.85)
        _draw_text(
            img,
            "S:SHOVE  M:AUTO  O/A:SOLVERS  1-4:SPECIES  R:RESET  F:FORCES  SPACE:PAUSE",
            14,
            self.h - 16,
            (165, 205, 200),
            1,
        )
        return img


def run_native_sdl_arena(
    species: list[str],
    *,
    port: int = 24880,
    auto_mode: bool = True,
    suite: str = "winners",
    launch_shell: bool = True,
    max_seconds: float | None = None,
) -> dict:
    """Lay the Nodus canvas, start the TCP frame/input server, and launch native `frontend_shell.exe`."""
    canvas_path, shell_exe = lay_arena_sdl_canvas(ARENA_CANVAS_DIR / "creature_arena_head.canvas", port)
    arena = NativeSDLArenaServer(species, auto_mode=auto_mode, suite=suite)

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(2)
    srv.setblocking(False)

    proc = None
    if launch_shell:
        proc = subprocess.Popen(
            [str(shell_exe), "--canvas", str(canvas_path)],
            cwd=str(shell_exe.parent),
        )
        print(f"[arena-sdl] Launched native SDL3 shell: {shell_exe} --canvas {canvas_path}", flush=True)
    else:
        print(f"[arena-sdl] Canvas ready at {canvas_path}; listening on 127.0.0.1:{port}", flush=True)

    peer: socket.socket | None = None
    hello_buf = bytearray()
    in_buf = bytearray()
    frames_sent = 0
    t_start = time.perf_counter()
    last_t = t_start
    last_frame_t = 0.0

    try:
        while True:
            now = time.perf_counter()
            if max_seconds is not None and (now - t_start) >= max_seconds:
                break
            if proc is not None and proc.poll() is not None:
                break

            # Accept connecting `tcp_byte_stream.dll` from native `frontend_shell.exe`
            rlist = [srv] + ([peer] if peer is not None else [])
            ready, _, _ = select.select(rlist, [], [], 0.005)
            if srv in ready:
                conn, _ = srv.accept()
                conn.setblocking(False)
                if peer is not None:
                    peer.close()
                peer = conn
                hello_buf.clear()
                in_buf.clear()
                print("[arena-sdl] Native SDL shell connected via tcp_byte_stream!", flush=True)

            if peer is not None and peer in ready:
                try:
                    chunk = peer.recv(65536)
                except BlockingIOError:
                    chunk = b""
                except OSError:
                    chunk = b""
                if not chunk:
                    peer.close()
                    peer = None
                else:
                    if len(hello_buf) < CONTRACT_HELLO_BYTES:
                        need = CONTRACT_HELLO_BYTES - len(hello_buf)
                        hello_buf.extend(chunk[:need])
                        chunk = chunk[need:]
                    if chunk:
                        in_buf.extend(chunk)
                        while len(in_buf) >= 8:
                            plen = struct.unpack_from("<Q", in_buf, 0)[0]
                            if plen > 1_000_000:
                                in_buf.clear()
                                break
                            if len(in_buf) < 8 + plen:
                                break
                            payload = bytes(in_buf[8 : 8 + plen])
                            del in_buf[: 8 + plen]
                            arena.handle_shell_input(payload)

            dt = min(now - last_t, 1.0 / 20.0)
            last_t = now
            arena.step_sim(dt)

            if peer is not None and len(hello_buf) >= CONTRACT_HELLO_BYTES and (now - last_frame_t) >= (1.0 / 30.0):
                pkt = pack_frame_tensor_packet(arena.render_rgba())
                try:
                    peer.sendall(pkt)
                    frames_sent += 1
                    last_frame_t = now
                except (BlockingIOError, OSError):
                    pass
    finally:
        if peer is not None:
            peer.close()
        srv.close()
        if proc is not None and proc.poll() is None:
            proc.terminate()

    return {
        "canvas": str(canvas_path),
        "shell_exe": str(shell_exe),
        "frames_sent": frames_sent,
        "wins_left": arena.wins_left,
        "wins_right": arena.wins_right,
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="creature.arena_sdl_shell")
    ap.add_argument("species", nargs="*", default=["person", "hen", "dog", "horse"])
    ap.add_argument("--port", type=int, default=24880)
    ap.add_argument("--auto", action="store_true", default=True)
    ap.add_argument("--manual", dest="auto", action="store_false")
    ap.add_argument("--suite", choices=["winners", "evolve"], default="winners")
    ap.add_argument("--no-launch", action="store_true", help="Only lay canvas and listen (do not spawn frontend_shell)")
    ap.add_argument("--lay-only", action="store_true", help="Only lay and validate the Nodus CANVAS V4 file")
    ap.add_argument("--seconds", type=float, default=None, help="Run for bounded seconds (smoke testing)")
    args = ap.parse_args(argv)

    if args.lay_only:
        cpath, exe = lay_arena_sdl_canvas(ARENA_CANVAS_DIR / "creature_arena_head.canvas", args.port)
        print(f"[arena-sdl] Laid Nodus CANVAS V4: {cpath} (shell: {exe})", flush=True)
        return

    res = run_native_sdl_arena(
        args.species,
        port=args.port,
        auto_mode=args.auto,
        suite=args.suite,
        launch_shell=not args.no_launch,
        max_seconds=args.seconds,
    )
    print(f"[arena-sdl] Done: {res}", flush=True)


if __name__ == "__main__":
    main()
