"""Tiny print: labels as pixel-font textures, laid on parts as thin decals and drawn nearest-neighbour.

The way the LCD's screen keeps its pixel pitch, a label keeps its glyphs: each label is a bitmap of a 5x7 font, every
font pixel a texel, enlarged nearest-neighbour, so a 0.6 mm reference designator on a board is as sharp up close as
a panel legend. A label is a decal: a thin part lying on the surface it is printed on, its text and ink recorded on
it (`print`). machine_obj packs every decal's bitmap into one atlas texture and writes the decal's texture
coordinates, so a photograph prints them and a viewer without textures still gets a flat patch of ink where the
print is.

  INKS        silkscreen white (a board's legend), pad-print white and black (a plug's, a panel's), laser grey
              (a chip's marking: the package's own black, etched lighter), masking-tape pencil
  decal       a label on a surface: its centre, the direction its text reads (u) and the surface's normal; its
              height is the cap height, its width follows the text
  atlas       every decal of a machine packed into one RGBA bitmap: {identity: (u0, v0, u1, v1)} and the pixels
"""
from __future__ import annotations

import struct
import zlib

import numpy as np

from machines import MachinePart

FONT_W, FONT_H = 5, 7
#: a 5x7 font: each glyph seven rows of five, '#' inked; text prints as written ("10 MHz")
_GLYPHS = {
    "A": (" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
    "B": ("#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "),
    "C": (" ### ", "#   #", "#    ", "#    ", "#    ", "#   #", " ### "),
    "D": ("#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "),
    "E": ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"),
    "F": ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "),
    "G": (" ### ", "#   #", "#    ", "# ###", "#   #", "#   #", " ####"),
    "H": ("#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
    "I": (" ### ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    "J": ("  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "),
    "K": ("#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"),
    "L": ("#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"),
    "M": ("#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"),
    "N": ("#   #", "#   #", "##  #", "# # #", "#  ##", "#   #", "#   #"),
    "O": (" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    "P": ("#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "),
    "Q": (" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"),
    "R": ("#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"),
    "S": (" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "),
    "T": ("#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "),
    "U": ("#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    "V": ("#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "),
    "W": ("#   #", "#   #", "#   #", "# # #", "# # #", "# # #", " # # "),
    "X": ("#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"),
    "Y": ("#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "),
    "Z": ("#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"),
    "0": (" ### ", "#   #", "#  ##", "# # #", "##  #", "#   #", " ### "),
    "1": ("  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    "2": (" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"),
    "3": ("#####", "   # ", "  #  ", "   # ", "    #", "#   #", " ### "),
    "4": ("   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "),
    "5": ("#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "),
    "6": ("  ## ", " #   ", "#    ", "#### ", "#   #", "#   #", " ### "),
    "7": ("#####", "    #", "   # ", "  #  ", " #   ", " #   ", " #   "),
    "8": (" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "),
    "9": (" ### ", "#   #", "#   #", " ####", "    #", "   # ", " ##  "),
    " ": ("     ",) * 7,
    "-": ("     ", "     ", "     ", "#####", "     ", "     ", "     "),
    "+": ("     ", "  #  ", "  #  ", "#####", "  #  ", "  #  ", "     "),
    ".": ("     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "),
    ",": ("     ", "     ", "     ", "     ", " ##  ", "  #  ", " #   "),
    ":": ("     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", "     "),
    "/": ("     ", "    #", "   # ", "  #  ", " #   ", "#    ", "     "),
    "%": ("##   ", "##  #", "   # ", "  #  ", " #   ", "#  ##", "   ##"),
    "(": ("   # ", "  #  ", " #   ", " #   ", " #   ", "  #  ", "   # "),
    ")": (" #   ", "  #  ", "   # ", "   # ", "   # ", "  #  ", " #   "),
    "#": (" # # ", " # # ", "#####", " # # ", "#####", " # # ", " # # "),
    "_": ("     ", "     ", "     ", "     ", "     ", "     ", "#####"),
    "=": ("     ", "     ", "#####", "     ", "#####", "     ", "     "),
    "<": ("   # ", "  #  ", " #   ", "#    ", " #   ", "  #  ", "   # "),
    ">": (" #   ", "  #  ", "   # ", "    #", "   # ", "  #  ", " #   "),
    "!": ("  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "),
    "?": (" ### ", "#   #", "    #", "   # ", "  #  ", "     ", "  #  "),
    "'": ("  #  ", "  #  ", " #   ", "     ", "     ", "     ", "     "),
    "*": ("     ", "  #  ", "# # #", " ### ", "# # #", "  #  ", "     "),
    "~": ("     ", "     ", " #   ", "# # #", "   # ", "     ", "     "),
    "&": (" ##  ", "#  # ", "# #  ", " #   ", "# # #", "#  # ", " ## #"),
    "°": (" ##  ", "#  # ", "#  # ", " ##  ", "     ", "     ", "     "),
    "Ω": (" ### ", "#   #", "#   #", "#   #", " # # ", " # # ", "## ##"),
    "µ": ("     ", "     ", "#  # ", "#  # ", "#  # ", "#### ", "#    "),
    "→": ("     ", "  #  ", "   # ", "#####", "   # ", "  #  ", "     "),
    "▲": ("     ", "  #  ", "  #  ", " ### ", " ### ", "#####", "     "),
    # lowercase, x-height four rows, descenders folded into the cell (the HD44780's 5x7 forms)
    "a": ("     ", "     ", " ### ", "    #", " ####", "#   #", " ####"),
    "b": ("#    ", "#    ", "# ## ", "##  #", "#   #", "#   #", "#### "),
    "c": ("     ", "     ", " ### ", "#    ", "#    ", "#   #", " ### "),
    "d": ("    #", "    #", " ## #", "#  ##", "#   #", "#   #", " ####"),
    "e": ("     ", "     ", " ### ", "#   #", "#####", "#    ", " ### "),
    "f": ("  ## ", " #  #", " #   ", "###  ", " #   ", " #   ", " #   "),
    "g": ("     ", " ####", "#   #", "#   #", " ####", "    #", " ### "),
    "h": ("#    ", "#    ", "# ## ", "##  #", "#   #", "#   #", "#   #"),
    "i": ("  #  ", "     ", " ##  ", "  #  ", "  #  ", "  #  ", " ### "),
    "j": ("   # ", "     ", "  ## ", "   # ", "   # ", "#  # ", " ##  "),
    "k": ("#    ", "#    ", "#  # ", "# #  ", "##   ", "# #  ", "#  # "),
    "l": (" ##  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    "m": ("     ", "     ", "## # ", "# # #", "# # #", "#   #", "#   #"),
    "n": ("     ", "     ", "# ## ", "##  #", "#   #", "#   #", "#   #"),
    "o": ("     ", "     ", " ### ", "#   #", "#   #", "#   #", " ### "),
    "p": ("     ", "     ", "#### ", "#   #", "#### ", "#    ", "#    "),
    "q": ("     ", "     ", " ## #", "#  ##", " ####", "    #", "    #"),
    "r": ("     ", "     ", "# ## ", "##  #", "#    ", "#    ", "#    "),
    "s": ("     ", "     ", " ### ", "#    ", " ### ", "    #", "#### "),
    "t": (" #   ", " #   ", "###  ", " #   ", " #   ", " #  #", "  ## "),
    "u": ("     ", "     ", "#   #", "#   #", "#   #", "#  ##", " ## #"),
    "v": ("     ", "     ", "#   #", "#   #", "#   #", " # # ", "  #  "),
    "w": ("     ", "     ", "#   #", "#   #", "# # #", "# # #", " # # "),
    "x": ("     ", "     ", "#   #", " # # ", "  #  ", " # # ", "#   #"),
    "y": ("     ", "     ", "#   #", "#   #", " ####", "    #", " ### "),
    "z": ("     ", "     ", "#####", "   # ", "  #  ", " #   ", "#####"),
    "@": (" ### ", "#   #", "# ###", "# # #", "# ###", "#    ", " ### "),
    "$": ("  #  ", " ####", "# #  ", " ### ", "  # #", "#### ", "  #  "),
    "|": ("  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "),
    "_": ("     ", "     ", "     ", "     ", "     ", "     ", "#####"),
    "\\": ("     ", "#    ", " #   ", "  #  ", "   # ", "    #", "     "),
}
FONT = {ch: np.array([[c == "#" for c in row] for row in rows], bool) for ch, rows in _GLYPHS.items()}

#: inks: RGB of the print (the atlas's colour where the glyph is inked)
INKS = {"silkscreen": (0.93, 0.93, 0.90), "pad-white": (0.95, 0.95, 0.95), "pad-black": (0.04, 0.04, 0.04),
        "laser": (0.55, 0.56, 0.58), "pencil": (0.22, 0.22, 0.24), "pad-yellow": (0.95, 0.80, 0.10)}


def bitmap(text: str) -> np.ndarray:
    """the text in the 5x7 font, as written, one blank column between glyphs and a one-texel border: bool
    [rows, cols]. A character the font lacks prints as its capital, else as '?'."""
    cols = max(1, len(text)) * (FONT_W + 1) + 1
    out = np.zeros((FONT_H + 2, cols), bool)
    for k, ch in enumerate(text):
        g = FONT.get(ch, FONT.get(ch.upper(), FONT["?"]))
        out[1:1 + FONT_H, 1 + k * (FONT_W + 1):1 + k * (FONT_W + 1) + FONT_W] = g
    return out


def ink_triangles(mark):
    """The ink pixels as triangles in the decal's local frame."""
    image = bitmap(mark["text"])
    half_x, half_y = mark["half"]
    pitch_x, pitch_y = 2*half_x/image.shape[1], 2*half_y/image.shape[0]
    row, column = np.nonzero(image)
    x, y = column*pitch_x-half_x, half_y-row*pitch_y
    corners = np.stack((np.stack((x,y),axis=1), np.stack((x,y-pitch_y),axis=1),
                        np.stack((x+pitch_x,y),axis=1), np.stack((x+pitch_x,y-pitch_y),axis=1)),axis=1)
    xy = corners[:,[0,1,2,2,1,3],:].reshape(-1,2)
    return np.column_stack((xy,np.full(len(xy),.00002)))


def decal(identity, text, centre, u, normal, height, ink="silkscreen", *, align="centre", lift=0.00004):
    """a label of `text` lying on a surface at `centre` (its normal `normal`), reading along `u`, `height` the cap
    height (m): a thin part with its print recorded. align: centre, left (centre is the start), right."""
    u = np.asarray(u, float)
    u /= np.linalg.norm(u)
    n = np.asarray(normal, float)
    n /= np.linalg.norm(n)
    v = np.cross(n, u)
    bm = bitmap(text)
    texel = height / FONT_H
    half_w, half_h = 0.5 * bm.shape[1] * texel, 0.5 * bm.shape[0] * texel
    c = np.asarray(centre, float) + n * lift
    if align == "left":
        c = c + u * half_w
    elif align == "right":
        c = c - u * half_w
    axes = [list(u), list(v), list(n)]
    return MachinePart(identity, "print", tuple(float(x) for x in c), (half_w, half_h, 0.00001),
                       attributes={"material": f"print-{ink}", "box_axes": axes,
                                   "print": {"text": text, "ink": ink, "cols": int(bm.shape[1]),
                                             "rows": int(bm.shape[0]), "centre": [float(x) for x in c],
                                             "u": list(u), "v": list(v), "half": [half_w, half_h]}})


def atlas(prints: dict):
    """pack {identity: print} into one RGBA atlas, a row of labels at a time: (rgba uint8 [H, W, 4],
    {identity: (u0, v0, u1, v1)})."""
    items = sorted(prints.items(), key=lambda kv: -kv[1]["cols"])
    width = max(256, min(4096, max((p["cols"] for _, p in items), default=1)))
    rows_h = FONT_H + 2
    placed, x, y = {}, 0, 0
    for ident, p in items:
        if x + p["cols"] > width:
            x, y = 0, y + rows_h
        placed[ident] = (x, y)
        x += p["cols"]
    height = y + rows_h
    img = np.zeros((height, width, 4), np.uint8)
    uv = {}
    for ident, p in items:
        x, y = placed[ident]
        bm = bitmap(p["text"])
        ink = np.array(INKS[p["ink"]]) * 255
        block = img[y:y + bm.shape[0], x:x + bm.shape[1]]
        block[bm, :3] = ink.astype(np.uint8)
        block[bm, 3] = 255
        uv[ident] = (x / width, 1.0 - (y + bm.shape[0]) / height, (x + bm.shape[1]) / width, 1.0 - y / height)
    return img, uv


def uv_of(point, p, box):
    """a decal's texture coordinate at `point` (on its face): (u, v) within its atlas box."""
    d = np.asarray(point, float) - np.asarray(p["centre"], float)
    s = 0.5 + float(np.dot(d, p["u"])) / (2 * p["half"][0])
    t = 0.5 + float(np.dot(d, p["v"])) / (2 * p["half"][1])
    s, t = min(max(s, 0.0), 1.0), min(max(t, 0.0), 1.0)
    return box[0] + s * (box[2] - box[0]), box[1] + t * (box[3] - box[1])


def png(rgba: np.ndarray) -> bytes:
    """an RGBA array as PNG bytes (no imaging library needed)."""
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[r].tobytes() for r in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------------------------------------------------------------------------------------------- the dress
#: cap heights: a board's reference designators, its title, a chip's marking, a panel's legend, a cord's flag
REFDES_H, BOARD_H, MARK_H, LEGEND_H, FLAG_H = 0.0011, 0.0022, 0.0007, 0.0016, 0.0018
#: the panel parts whose control_label is printed under them, and the ink each panel colour takes
PANEL_ROLES = ("control-button", "indicator", "control-knob", "control-fader", "connector", "mains-receptacle",
               "dsub", "modular-jack", "dc-connector", "cable-gland", "ground-terminal-block", "power-switch",
               "readout", "led-housing", "panel-screen", "circuit-breaker")


def _box_axes(node):
    axes = node.get("box_axes")
    if axes:
        return [np.asarray(a, float) for a in axes]
    return [np.array((1.0, 0, 0)), np.array((0, 1.0, 0)), np.array((0, 0, 1.0))]


def _marking(node):
    """what a chip's top says: its part number from its circuit (a ref's value), else its component."""
    c = node.get("circuit") if isinstance(node.get("circuit"), dict) else {}
    value = c.get("value")
    if c.get("kind") == "chip" and isinstance(value, str):
        return value.upper().replace(", ", " ")
    comp = node.get("component", "")
    return {"relay": "12VDC 16A", "mosfet-to247": "N-FET 100V", "mosfet-to220": "N-FET 600V",
            "bridge-rectifier-gbu": "GBU8J", "x2-capacitor": "X2 0.47UF", "mov": "180V"}.get(comp, "")


FOOTPRINT_ROLES = ("control-scale", "fader-slot")


def _footprint(nodes, part):
    """the fixed panel marks that belong to `part` (its scale ring, a fader's slot and ticks): the legend goes
    below all of them, not just below the part (a knob's skirt sits inside a wider scale; a fader's cap moves)."""
    tail = part["identity"].rsplit(".", 1)[-1]
    placement = part["identity"].rpartition("/")[0]
    key = tail.split("_", 1)[1] if "_" in tail else tail
    x = part["reference_position"][0]
    out = []
    for n in nodes:
        if n.get("part_role") not in FOOTPRINT_ROLES or n["identity"].rpartition("/")[0] != placement:
            continue
        t = n["identity"].rsplit(".", 1)[-1]
        if (t.endswith("_" + key) or ("_" + key + "_") in t) and abs(n["reference_position"][0] - x) < 0.02 \
                and (n["reference_position"][2] > 0) == (part["reference_position"][2] > 0):
            out.append(n)
    return out


def _decals(doc):
    """the decals a machine's graph calls for: [(host identity, MachinePart)]."""
    nodes = doc["nodes"]
    out = []
    boards = {}
    printed_regions = set()
    shown = set()
    for n in nodes:
        if n.get("part_role") == "circuit-board" and n.get("board"):
            boards[n["identity"].rpartition("/")[0], n["board"]] = n
    for n in nodes:
        ident, pos, half = n["identity"], np.asarray(n["reference_position"], float), \
            np.asarray(n.get("body_half_extent_m", (0, 0, 0)), float)
        c = n.get("circuit") if isinstance(n.get("circuit"), dict) else None
        board = boards.get((ident.rpartition("/")[0], c.get("board"))) if c else None
        if board is not None and not c.get("member", False):
            top = board["reference_position"][1] + board["body_half_extent_m"][1]
            # the reference designator: on the board, in front of the part (toward +z), reading along x
            at = (pos[0], top, pos[2] + half[2] + 0.0018)
            out.append((ident, decal(f"{ident}.refdes", c["ref"], at, (1, 0, 0), (0, 1, 0), REFDES_H)))
            mark = _marking(n)
            if mark and n.get("part_role") == "component" and half[1] < 0.02:
                face = pos + np.array((0.0, half[1], 0.0))
                h = min(MARK_H, 1.6 * half[2] / (FONT_H + 2) * FONT_H)
                if len(mark) * (FONT_W + 1) * h / FONT_H < 1.9 * half[0]:
                    out.append((ident, decal(f"{ident}.marking", mark, face, (1, 0, 0), (0, 1, 0), h, "laser"
                                             if n.get("component", "").startswith(("mcu", "led", "mosfet",
                                                                                     "bridge")) else "pad-white")))
        if n.get("part_role") == "circuit-board" and n.get("board"):
            top = pos + np.array((0.0, half[1], 0.0))
            title = f"{n['board'].upper()} BD REV B"
            at = (pos[0] - half[0] + 0.004, top[1], pos[2] + half[2] - 0.004)
            if len(title) * (FONT_W + 1) * BOARD_H / FONT_H < 1.6 * half[0]:
                out.append((ident, decal(f"{ident}.title", title, at, (1, 0, 0), (0, 1, 0), BOARD_H, align="left")))
        label = n.get("control_label")
        region = n.get("label_region")
        if not (isinstance(region, dict) and ("center_m" in region or "centre" in region)):
            region = None
        if label and region and ident in printed_regions:
            region = None
        if label and region:
            printed_regions.add(ident)
            cm = np.asarray(region.get("center_m", region.get("centre")), float)
            face = np.array((0, 0, 1.0)) if n.get("panel_face", "front") == "front" and cm[2] > 0 else \
                np.array((0, 0, -1.0))
            u = np.array((1.0, 0, 0)) if face[2] > 0 else np.array((-1.0, 0, 0))
            if "tangent" in region:      # a region on another face (a top face) declares its own
                face, u = np.asarray(region["normal"], float), np.asarray(region["tangent"], float)
            out.append((ident, decal(f"{ident}.legend", label, cm, u, face, LEGEND_H, "pad-white", lift=0.0003)))
        elif label and n.get("part_role") in PANEL_ROLES and not n.get("label_printed"):
            front = pos[2] > 0
            face = np.array((0, 0, 1.0 if front else -1.0))
            u = np.array((1.0, 0, 0)) if front else np.array((-1.0, 0, 0))
            low, z = pos[1] - half[1], pos[2] + face[2] * half[2]
            marks = _footprint(nodes, n)                 # a knob's scale ring, a fader's whole slot
            for f in marks:
                low = min(low, f["reference_position"][1] - f["body_half_extent_m"][1])
            if marks:                                    # printed on the panel the marks lie on, not on the cap
                z = max(f["reference_position"][2] * face[2] + f["body_half_extent_m"][2] for f in marks) * face[2]
            if n.get("part_role") == "control-fader":    # clear of the slot's end screw
                low -= 0.0035
            at = (pos[0], low - 0.0022, z)
            out.append((ident, decal(f"{ident}.legend", label, at, u, face, LEGEND_H, "pad-white")))
        lf = n.get("label_face_m")
        if lf and n.get("label_of"):
            out.append((ident, decal(f"{ident}.text", str(n["label_of"]), lf["centre"], np.cross(lf["up"], lf["normal"]),
                                     lf["normal"], min(FLAG_H, 1.4 * lf["half_m"][1] * FONT_H / (FONT_H + 2)),
                                     "pencil")))
    return out


def printed(doc):
    """`doc` (a machine's graph) with its tiny print laid on: reference designators and board titles on its
    boards, markings on its chips, legends under its panel parts and in its label spaces, the text on its cord
    flags. Idempotent."""
    import copy
    from machines import Machine
    doc = copy.deepcopy(doc)
    # printed once: the document carries the mark (a decal a builder placed itself, such as a port's legend,
    # is no sign the rest of the print is on)
    if doc.get("printed"):
        return doc
    doc["printed"] = True
    by_id = {n["identity"]: n for n in doc["nodes"]}
    added = []
    for host_id, part in _decals(doc):
        host = Machine(identity=part.identity, label="print", power="self-contained", medium="mechanical", note="")
        host.parts = [part]
        host.lines = []
        for node in host.build_graph()["nodes"]:
            if by_id[host_id].get("placement") is not None:
                node["placement"] = by_id[host_id]["placement"]
            added.append(node)
    doc["nodes"] = list(doc["nodes"]) + added
    return doc


def with_prints(machine):
    from modular_assembly import AssembledMachine
    return AssembledMachine(machine.identity, machine.label, machine.note, printed(machine.build_graph()))
