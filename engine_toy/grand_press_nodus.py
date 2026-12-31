"""Lay one Grand Printing Press router with a bank of retained native kernels."""
import ctypes as ct
import hashlib
from pathlib import Path
import struct

from grand_tensor_press import IDENTITY


SLOTS = ("grand_sheet", "glyphs", "indices_tensor", "char_columns", "line_rows",
         "x_jitter", "y_jitter", "gx", "gy", "total_height", "total_width",
         "glyph_width", "glyph_height", "letter_spacing", "line_spacing", "margin",
         "gradient_tensor", "mask_tensor", "pigment", "ink_mask", "paper_windows",
         "paper_kernel", "paper_on", "sheet")


def native(graph, name, args, output=ct.c_int32):
    fn = getattr(graph.lib, f"nodus_headless_{name}")
    fn.argtypes, fn.restype = args, output
    return fn


def kernel_state(products, clients, workers):
    """Keep the compiler's physical buffer order, dimensions, and entry point."""
    records = [struct.pack("<III", clients, workers, len(products))]
    hashes = {item["source_sha256"] for item in products}
    if len(hashes) != 1:
        raise ValueError("press kernel bank must be built from one authored tensor law")
    for item in products:
        path = Path(item["library"]).resolve(strict=True)
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"press artifact changed after compilation: {path}")
        if (item["glyphs"], item["glyph_width"], item["glyph_height"]) != (95, 9, 18):
            raise ValueError("press kernel has a different type case")
        w, h, glyphs, pages = (item[name] for name in ("width", "height", "chars", "pages"))
        pixels = pages * w * h
        characters = pages * glyphs
        float_counts = dict(grand_sheet=pixels, glyphs=pages * 95 * 162,
                            gradient_tensor=pixels, mask_tensor=pixels, pigment=pixels, ink_mask=pixels,
                            paper_kernel=9, paper_on=1, sheet=pixels)
        integer_counts = dict(indices_tensor=characters, char_columns=characters, line_rows=characters,
                              x_jitter=characters, y_jitter=characters, gx=162, gy=162,
                              total_height=1, total_width=1, glyph_width=1, glyph_height=1,
                              letter_spacing=1, line_spacing=1, margin=1, paper_windows=9*pixels)
        columns = {field["name"]: (field["type"], field["count"]) for field in item["fields"]}
        expected = {name: ("f64", count) for name, count in float_counts.items()}
        expected.update({name: ("i64", count) for name, count in integer_counts.items()})
        if columns != expected or len(item["fields"]) != len(SLOTS):
            raise ValueError(f"press buffer ABI disagrees with its compiled shape: {path}")
        records.append(struct.pack("<iiii", w, h, glyphs, pages))
        for string in (str(path), item["symbol"]):
            encoded = string.encode("utf-8")
            records.append(struct.pack("<I", len(encoded)) + encoded)
        records.extend(struct.pack("<IQ", SLOTS.index(field["name"]), field["count"])
                       for field in item["fields"])
    return b"".join(records)


def lay(graph, products, nodus_root, directory, *, clients=6, workers=0, fifo_slots=32):
    """Connect the client inputs, handwheel dispatch, and ticketed replies."""
    class Row(ct.Structure):
        _fields_ = [(n, ct.c_int32) for n in ("kind", "tool", "attachments", "origin")] + [
            ("plugin_id", ct.c_char_p)]

    class Edge(ct.Structure):
        _fields_ = [(n, ct.c_int32) for n in ("source", "output", "target", "input")]

    class Fifo(ct.Structure):
        _fields_ = [(n, ct.c_int32) for n in ("bytes", "slots", "keep", "type", "layout", "dtype", "backend")]

    config = kernel_state(products, clients, workers)
    transport = graph.build_plugin_source(Path(__file__).with_name("grand_press_tensor_router.cpp"),
                                         nodus_root=nodus_root, module_library_root=Path(directory) / "modules")
    ptr, num, string = ct.c_void_p, ct.c_int32, ct.c_char_p
    handle = graph._handle
    set_rows = native(graph, "set_module_rows", (ptr, num, ct.POINTER(Row), num))
    set_state = native(graph, "set_row_state", (ptr, num, num, ptr, ct.c_size_t))
    empty = native(graph, "set_module_empty_input", (ptr, num, num))
    declare = native(graph, "declare_canvas_port", (ptr, string, num, num))
    add = native(graph, "add_edge", (ptr, ct.POINTER(Edge), num))
    configure = native(graph, "configure_edge_fifo", (ptr, num, ct.POINTER(Fifo)))
    delay = native(graph, "set_edge_delay", (ptr, num, num))
    root = native(graph, "canvas_root_module", (ptr,))(handle)
    router = graph.add_module(IDENTITY).index
    rows = (Row * 1)(Row(1, 0, 0, 1, transport.encode()))
    state = ct.create_string_buffer(config, len(config))
    if not (set_rows(handle, router, rows, 1) and
            set_state(handle, router, 0, state, len(config)) and empty(handle, router, 1)):
        raise RuntimeError("Nodus refused the native Grand Printing Press router")

    def cable(name, pin, incoming, size):
        contact = declare(handle, name.encode(), int(incoming), 0)
        row_port = 20000 + pin
        ends = Edge(root, contact, router, row_port) if incoming else Edge(router, row_port, root, contact)
        fifo = Fifo(size, fifo_slots, 0, 0, 2, 8, 0)
        edge = add(handle, ct.byref(ends), 0) if contact >= 0 else -1
        if edge < 0 or not configure(handle, edge, ct.byref(fifo)):
            raise RuntimeError(f"Nodus refused the lossless press cable {name}")
        if not incoming and not delay(handle, edge, 1):
            raise RuntimeError(f"Nodus refused the asynchronous return cable {name}")

    for client in range(clients):
        cable(f"print-order/{client}", client, True, 32)
        cable(f"print-result/{client}", clients + 1 + client, False, 80)
    cable("handwheel", clients, True, 8)
    return {"router": router, "workers": workers, "clients": clients,
            "kernels": [{key: item[key] for key in ("width", "height", "pages", "source_sha256", "sha256", "symbol")}
                        for item in products]}
