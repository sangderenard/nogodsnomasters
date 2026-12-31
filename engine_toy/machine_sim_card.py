"""Lay a Machine Sim bench program in a standalone Nodus canvas.

A card is a thing from the Fabricator. This helper writes a software canvas
for a bench run. The historical function and file names identify that format.
"""

import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys


WORKSPACE = Path(__file__).resolve().parents[1]


def seat_card(graph, descriptor, *, target="best"):
    tool, report = graph.deploy_python_row(
        descriptor, target=target, nodus_root=WORKSPACE / "nodus",
        module_library_root=descriptor.parent / "modules",
    )
    table = graph.add_module(descriptor.parent.name).index
    lib, handle = graph.lib, graph._handle
    lib.nodus_headless_set_module_class.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p)
    lib.nodus_headless_set_module_class.restype = ctypes.c_int
    lib.nodus_headless_set_module_empty_input.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_int)
    lib.nodus_headless_set_module_empty_input.restype = ctypes.c_int
    text = (descriptor.parent / f"{descriptor.stem}-card.class.txt").read_bytes()
    if not lib.nodus_headless_set_module_class(handle, table, text):
        raise RuntimeError("Nodus could not lay the bench table class")
    if lib.nodus_headless_bind_plugin_tool(handle, table, tool.encode()) < 0:
        raise RuntimeError("Nodus could not bind the bench row to its table")
    # The graph clock schedules the bench table even without an incoming edge.
    lib.nodus_headless_set_module_empty_input(handle, table, 1)
    return table, report


def open_library(library):
    # Load the runtime's own dependencies before the Python host adds
    # any other library directories.
    if os.name == "nt":
        with os.add_dll_directory(str(library.parent)):
            return ctypes.CDLL(str(library))
    return ctypes.CDLL(str(library))


def seat_structural_ports(graph, table, solver_id, descriptor, period_us):
    """Fit the Blueprint card's existing tensor contacts and independent clock."""
    class Row(ctypes.Structure):
        _fields_ = [(name, ctypes.c_int32) for name in ("kind", "tool", "attachments", "origin")] + [
            ("plugin_id", ctypes.c_char_p)]

    class Edge(ctypes.Structure):
        _fields_ = [(name, ctypes.c_int32) for name in ("source", "output", "target", "input")]

    class Fifo(ctypes.Structure):
        _fields_ = [(name, ctypes.c_int32) for name in ("bytes", "slots", "keep", "type", "layout", "dtype", "backend")]

    def bind(name, *args):
        function = getattr(graph.lib, "nodus_headless_" + name)
        function.argtypes = args
        function.restype = ctypes.c_int32
        return function

    handle = graph._handle
    ptr, integer, string = ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p
    nodus = WORKSPACE / "nodus"
    source = nodus / "module_library/source/tools/structural_review_ports.cpp"
    tool = ctypes.create_string_buffer(1024)
    build = bind("build_plugin_source", string, string, string, ptr, integer)
    if not build(os.fsencode(source), os.fsencode(nodus), os.fsencode(descriptor.parent / "modules"), tool, len(tool)):
        raise RuntimeError("Nodus could not build the Blueprint structural port row")
    rows = (Row * 3)(Row(1, 0, 0, 1, tool.value), Row(1, 0, 0, 1, solver_id.encode()),
                     Row(1, 0, 0, 1, tool.value))
    if not bind("set_module_rows", ptr, integer, ctypes.POINTER(Row), integer)(handle, table, rows, len(rows)):
        raise RuntimeError("Nodus could not seat the structural ports and solver together")
    set_state = bind("set_row_state", ptr, integer, integer, ptr, ctypes.c_size_t)
    if not set_state(handle, table, 2, ctypes.byref(ctypes.c_uint8(1)), 1):
        raise RuntimeError("Nodus could not configure the Blueprint reply row")

    root_module = bind("canvas_root_module", ptr)
    declare = bind("declare_canvas_port", ptr, string, integer, integer)
    add = bind("add_edge", ptr, ctypes.POINTER(Edge), integer)
    configure = bind("configure_edge_fifo", ptr, integer, ctypes.POINTER(Fifo))
    tensor_type = bind("abstract_tensor_type_id")()
    fifo = Fifo(8, 8, 0, tensor_type, 2, 16, 0)
    for pin, name, incoming in ((0, b"member_key", True), (1, b"load", True), (2, b"reaction", False),
                                (3, b"settled_pose", False), (8, b"review_status", False)):
        contact = declare(handle, name, int(incoming), 0)
        if contact < 0:
            raise RuntimeError(f"Nodus could not declare the Blueprint port {name.decode()}")
        root = root_module(handle)
        row_port = 20000 + 64 * (0 if incoming else 2) + pin  # canvas_abi.h
        ends = Edge(root, contact, table, row_port) if incoming else Edge(table, row_port, root, contact)
        edge = add(handle, ctypes.byref(ends), 0)
        if edge < 0 or not configure(handle, edge, ctypes.byref(fifo)):
            raise RuntimeError(f"Nodus could not attach the Blueprint port {name.decode()}")
    mode = bind("set_module_exec_mode", ptr, integer, integer)
    clock = bind("set_module_free_clock", ptr, integer, integer)
    if not mode(handle, table, 3) or not clock(handle, table, period_us):
        raise RuntimeError("Nodus could not set the structural card's independent clock")


def main(descriptor, library):
    native = open_library(library)
    sys.path.insert(0, str(WORKSPACE / "nodus"))
    from nodus_graph import Graph

    canvas = descriptor.parent / f"{descriptor.stem}-card.canvas"
    with Graph(native._name) as graph:
        table, report = seat_card(graph, descriptor)
        if descriptor.stem == "structural-analysis":
            settings = json.loads((descriptor.parent / "structure.json").read_text(encoding="utf-8"))
            seat_structural_ports(graph, table, report["loaded_tool_id"], descriptor, settings["period_us"])
        graph.save(canvas)
    (descriptor.parent / f"{descriptor.stem}-deployment.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return canvas


def deploy_card(descriptor: Path):
    """Lay a bench canvas in a build process outside the game and any Nodus tick."""
    local = WORKSPACE / "studio-game" / "build-next" / "Release" / "nodus_headless.dll"
    library = Path(os.environ.get("NODUS_HEADLESS_LIB") or local).resolve()
    if not library.is_file():
        raise FileNotFoundError(f"Nodus runtime not found at {library}")
    logfile = descriptor.parent / f"{descriptor.stem}-deploy.log"
    with logfile.open("w", encoding="utf-8") as log:
        result = subprocess.run((sys.executable, "-B", __file__, str(descriptor), str(library)),
                                cwd=WORKSPACE / "engine_toy", stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        raise ValueError(f"Bench canvas lay failed. See {logfile}")
    return descriptor.parent / f"{descriptor.stem}-card.canvas"


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
