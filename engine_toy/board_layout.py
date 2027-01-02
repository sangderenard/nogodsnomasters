"""Board layout: a design (components, footprints, nets) placed, routed, and written as the files a fab reads.

A DESIGN is an outline, components (a reference, a footprint, a value, where it goes, or None to be packed) and
nets (the pins each joins). layout() places the unplaced, routes every net on a grid over two copper layers
(top runs, bottom runs, vias between) and returns a Job: the placed design, its copper, its drills, its silk.

THE JOB'S FILES are the standard ones, so any fab tool (and our etcher, programmer and assembler) reads them:
  <name>-F_Cu.gbr, <name>-B_Cu.gbr     Gerber X2 (RS-274X with X2 attributes): pads flashed, traces drawn
  <name>-F_SilkS.gbr                   Gerber X2: reference designators and the title in the 5x7 print font,
                                       each lit pixel a flashed square; component outlines drawn
  <name>-Edge_Cuts.gbr                 Gerber X2: the outline
  <name>.drl                           Excellon: every hole by tool size
  <name>-pos.csv                       pick and place (centroid): Ref, Val, Package, PosX, PosY, Rot, Side
  <name>-bom.csv                       bill of materials: Refs, Qty, Value, Package
board_mesh(job, ...) is the board as the fabricator makes it: the laminate, its copper (traces, pads, vias),
its silkscreen as print decals, its holes; with `populated` its parts standing in their footprints.

Units: millimetres in the design, metres in meshes. Every footprint is through-hole (DIPs, axial and radial
parts, LEDs, digits, headers, tactile switches): parts an etched board and a hobby assembler take.
"""
from __future__ import annotations

import csv
import heapq
import io
import hashlib
import os
import pickle
from pathlib import Path
from dataclasses import dataclass, field, replace

import numpy as np

import connector_bin as cbin
import ic_parts
import print_labels

P = 2.54                                    # 0.1 inch
GRID = 0.635                                # the router's grid (1/40 inch)
TRACE, CLEAR = 0.40, 0.25                   # trace width, clearance (mm)
#: a board's design rules: router grid, trace width, clearance (mm). "standard" suits any home etch; "fine" halves
#: the grid for 6/6 mil copper, which the etcher can hold only with its tighter exposure and motion tolerance
#: (the plotter's step and the UV dose set the narrowest line it can keep): neighbouring cells 0.3175 mm apart
#: leave 0.1675 mm between 0.15 mm traces.
RULES = {"standard": (GRID, TRACE, CLEAR), "fine": (0.3175, 0.15, 0.15),
         "coarse": (GRID, 0.8128, 0.381), "coarse-socket": (GRID, 0.508, 0.381)}


def rules(design):
    return RULES[getattr(design, "rules", "standard") or "standard"]
VIA_PAD, VIA_DRILL = 1.0, 0.5


# --------------------------------------------------------------------------------- footprints
@dataclass
class Pad:
    number: str
    x: float
    y: float
    size: float = 1.6
    drill: float = 0.8
    square: bool = False
    face: str = ""                          # "" through-hole, both faces; "top"/"bottom": a surface pad, no hole
    h: float = 0.0                          # a rectangular pad's length along y (0: as wide as it is long)
    gold: bool = False                      # hard gold plating (a card edge's fingers)


@dataclass
class Footprint:
    name: str
    pads: list
    body: tuple                             # (half w, half h) of its outline, mm
    height: float = 3.0                     # its body's height (mm) above the board


def dip(n, rows=7.62):
    k = n // 2
    pads = [Pad(str(i + 1), -0.5 * (k - 1) * P + i * P, -0.5 * rows, square=(i == 0)) for i in range(k)]
    pads += [Pad(str(k + i + 1), 0.5 * (k - 1) * P - i * P, 0.5 * rows) for i in range(k)]
    return Footprint(f"DIP-{n}_W{rows:.2f}mm", pads, (0.5 * k * P, 0.5 * rows - 1.0), 4.0)


def cpu_contact_pad(side, *, pitch=3.0, face="top", contacts=None):
    """A keyed square socket made from plated surface contacts on the card."""
    if side < 1 or face not in {"top", "bottom"}:
        raise ValueError("A CPU contact grid needs a positive side and a board face")
    active = range(1, side * side + 1) if contacts is None else contacts
    half = (side - 1) * pitch / 2
    pads = []
    for contact in active:
        row, column = divmod(contact - 1, side)
        if contact < 1 or row >= side:
            raise ValueError("CPU contact lies outside the socket")
        pads.append(Pad(str(contact), column * pitch - half, row * pitch - half + (0.7 if face == "bottom" else 0.0),
                        size=1.3, drill=0, square=contact == 1, face=face, gold=True))
    return Footprint(f"CPU_Contact_{side}x{side}_{face}", pads, (half + pitch, half + pitch), 0.0)


#: single digits by character height: (row spacing, body half width, body half height) mm
DIGITS = {"0.39in": (10.16, 4.9, 6.9), "0.56in": (15.24, 6.3, 9.5)}


def seven_segment(size="0.39in"):
    """A single digit, common cathode, 10 pins: 1-5 along the bottom left to right, 6-10 along the top right to
    left (the 5161 pinout: 1 E, 2 D, 3 COM, 4 C, 5 DP, 6 B, 7 A, 8 COM, 9 F, 10 G)."""
    rows, hw, hh = DIGITS[size]
    pads = [Pad(str(i + 1), -2 * P + i * P, -0.5 * rows, size=1.4, square=(i == 0)) for i in range(5)]
    pads += [Pad(str(6 + i), 2 * P - i * P, 0.5 * rows, size=1.4) for i in range(5)]
    return Footprint(f"7SEG_{size}", pads, (hw, hh), 7.0)


def led_3mm():
    return Footprint("LED_D3.0mm", [Pad("1", -0.5 * P, 0.0, square=True), Pad("2", 0.5 * P, 0.0)], (1.8, 1.8), 5.0)


def axial(pitch=10.16):
    return Footprint(f"R_Axial_P{pitch:.2f}mm", [Pad("1", -0.5 * pitch, 0.0), Pad("2", 0.5 * pitch, 0.0)],
                     (0.5 * pitch - 1.5, 1.2), 2.5)


def disc(pitch=5.08):
    return Footprint(f"C_Disc_P{pitch:.2f}mm", [Pad("1", -0.5 * pitch, 0.0), Pad("2", 0.5 * pitch, 0.0)],
                     (0.5 * pitch + 0.6, 1.4), 5.0)


def radial(pitch=2.0, d=5.0, h=7.0):
    """An electrolytic can (d x h mm): 5 x 7 holds 10 uF at 16 V and stands under an 8 mm gap."""
    return Footprint(f"CP_Radial_D{d:.1f}mm_H{h:.1f}mm_P{pitch:.2f}mm",
                     [Pad("1", -0.5 * pitch, 0.0, square=True), Pad("2", 0.5 * pitch, 0.0)], (0.5 * d, 0.5 * d), h)


def idc(n):
    k = n // 2
    pads = []
    for i in range(k):                      # odd pins on the bottom row, even above: the ribbon's order
        pads.append(Pad(str(2 * i + 1), -0.5 * (k - 1) * P + i * P, -0.5 * P, square=(i == 0)))
        pads.append(Pad(str(2 * i + 2), -0.5 * (k - 1) * P + i * P, 0.5 * P))
    return Footprint(f"IDC-Header_2x{k:02d}_P2.54mm", pads, (0.5 * k * P + 2.5, 4.5), 9.0)


def tact():
    pads = [Pad(str(i + 1), x, y, size=1.8, drill=1.0) for i, (x, y) in
            enumerate(((-3.25, -2.25), (3.25, -2.25), (-3.25, 2.25), (3.25, 2.25)))]
    return Footprint("SW_PUSH_6mm", pads, (3.0, 3.0), 5.0)


#: multi-digit modules, common cathode, one digit pitch apart: segments bussed inside, a common pin per digit.
#: pins 1..k along the bottom left to right, then back along the top (the 3361AS / 2-digit equivalents)
DIGIT_MODULES = {
    3: ("E", "D", "DP", "C", "G", "DIG3", "B", "DIG2", "DIG1", "F", "A", "NC"),
    2: ("E", "D", "DP", "C", "G", "DIG2", "B", "DIG1", "F", "A"),
}


def digit_module(n=3, pitch=10.75, height=12.5):
    """A 0.5" n-digit module (pitch, character height mm): its pin names by number in `pin_names`."""
    names = DIGIT_MODULES[n]
    k = len(names) // 2
    pads = [Pad(str(i + 1), (i - 0.5 * (k - 1)) * P, -7.62, size=1.5, square=(i == 0)) for i in range(k)]
    pads += [Pad(str(k + 1 + i), (0.5 * (k - 1) - i) * P, 7.62, size=1.5) for i in range(k)]
    fp = Footprint(f"7SEG_{n}x0.5in", pads, (0.5 * n * pitch - 0.2, 0.76 * height), 8.0)
    fp.pin_names = {str(i + 1): nm for i, nm in enumerate(names)}
    fp.digits, fp.pitch = n, pitch
    return fp


def hc49():
    """An HC-49/U crystal: two leads 4.88 mm apart, its can 11 x 4.6 mm, 3.5 mm tall (the low HC-49/S)."""
    return Footprint("Crystal_HC49-U_Vertical", [Pad("1", -2.44, 0.0, size=1.5), Pad("2", 2.44, 0.0, size=1.5)],
                     (5.5, 2.3), 3.5)


def rj45():
    """An RJ45 jack with magnetics (the HR911105A family): 8 contacts in two staggered rows 1.27 mm apart, its
    LED pins left out, two 3.2 mm board locks and the shield tabs; the body 16 x 21 mm, 13.5 mm tall, its mouth at
    the board's edge (+y)."""
    pads = [Pad(str(i + 1), -4.445 + i * 1.27, 6.35 - (i % 2) * 2.54, size=1.4, drill=0.9, square=(i == 0))
            for i in range(8)]
    pads += [Pad("SH1", -7.75, 3.05, size=2.4, drill=1.6), Pad("SH2", 7.75, 3.05, size=2.4, drill=1.6),
             Pad("MH1", -5.715, -2.0, size=3.6, drill=3.2), Pad("MH2", 5.715, -2.0, size=3.6, drill=3.2)]
    return Footprint("RJ45_MagJack_HR911105A", pads, (8.0, 10.6), 13.5)


# ----------------------------------------------------------- board-to-board: card edges and mezzanines
#: what a board-to-board link stands on: (pad, drill) by pitch, and its heights (mm)
B2B_PADS = {2.54: (1.6, 1.0), 2.0: (1.4, 0.8), 1.27: (1.0, 0.6)}
SLOT_HEIGHT, SLOT_SEAT = 10.0, 2.0          # a card-edge socket's height; the card's edge stops this far above the board
FINGER_LENGTH = 7.0                         # gold fingers from the card's edge
CARD_THICKNESS = 1.6                        # mm, the plated edge connector takes the standard FR4 stock
FINGER_SURFACE = CARD_THICKNESS / 2 + .05   # laminate centre to outer surface of the gold land
SOCKET_HEIGHT, HEADER_PLASTIC = 8.5, 2.5    # a mezzanine's female socket on the mother; the male header's spacer


def edge_fingers(n, pitch=2.54):
    """A card's edge connector: gold fingers along its bottom edge (y = 0 at the edge once placed), odd
    conductors on the top face, even on the bottom face opposite, as an ISA or PCI card's A and B sides."""
    k = n // 2
    w = 0.6 * pitch
    pads = []
    for i in range(k):
        x = -0.5 * (k - 1) * pitch + i * pitch
        pads.append(Pad(str(2 * i + 1), x, 0.0, size=w, drill=0.0, square=True, face="top", h=FINGER_LENGTH,
                        gold=True))
        pads.append(Pad(str(2 * i + 2), x, 0.0, size=w, drill=0.0, square=True, face="bottom", h=FINGER_LENGTH,
                        gold=True))
    return Footprint(f"CardEdge_Fingers_2x{k:02d}_P{pitch:.2f}mm", pads, (0.5 * k * pitch + 1.0, 0.5 * FINGER_LENGTH),
                     0.0)


def edge_slot(n, pitch=2.54):
    """The socket a card's fingers go into: two rows of through-hole contacts 5.08 mm apart, odd conductors on
    the row that meets the card's top face (-y), even opposite."""
    k = n // 2
    size, drill = B2B_PADS.get(pitch, (1.4, 0.8))
    pads = []
    for i in range(k):
        x = -0.5 * (k - 1) * pitch + i * pitch
        pads.append(Pad(str(2 * i + 1), x, -2.54, size=size, drill=drill, square=(i == 0)))
        pads.append(Pad(str(2 * i + 2), x, 2.54, size=size, drill=drill))
    return Footprint(f"CardEdge_Socket_2x{k:02d}_P{pitch:.2f}mm", pads, (0.5 * k * pitch + 4.0, 4.0), SLOT_HEIGHT)


def mezzanine(n, pitch=2.54, female=True):
    """A stacking board-to-board pair: the female socket strip on the mother board, the male pin header on the
    daughter's underside over it, both 2 x n/2 at `pitch` (2.54 mm, or 1.27 mm for density), odd row at -y."""
    k = n // 2
    size, drill = B2B_PADS.get(pitch, (1.4, 0.8))
    pads = []
    for i in range(k):
        x = -0.5 * (k - 1) * pitch + i * pitch
        pads.append(Pad(str(2 * i + 1), x, -0.5 * pitch, size=size, drill=drill, square=(i == 0)))
        pads.append(Pad(str(2 * i + 2), x, 0.5 * pitch, size=size, drill=drill))
    kind = "Socket" if female else "Header"
    return Footprint(f"Mezz_{kind}_2x{k:02d}_P{pitch:.2f}mm", pads, (0.5 * k * pitch + 0.5, pitch),
                     SOCKET_HEIGHT if female else HEADER_PLASTIC)


FOOTPRINTS = {"dip": dip, "hc49": hc49, "rj45": rj45, "7seg": seven_segment, "led": led_3mm, "axial": axial, "disc": disc,
              "radial": radial, "idc": idc, "tact": tact,
              "edge_fingers": edge_fingers, "edge_slot": edge_slot, "mezzanine": mezzanine}


# --------------------------------------------------------------------------------- design
@dataclass
class Component:
    ref: str
    footprint: Footprint
    value: str = ""
    at: tuple | None = None                 # (x, y) mm, or None: packed
    rot: float = 0.0                        # degrees
    kind: str = ""                          # what the assembler takes from its stock: "dip", "led", ...
    marking: str = ""                       # a chip's top marking
    side: str = "top"                       # "top" or "bottom": which face it stands on (through-hole either way)
    edge: str = ""                          # "bottom": held to the board's bottom edge (a card's fingers)
    fixed: tuple | None = None              # (x, y) mm it must stand at, whatever packing does (a stack's holes)

    @property
    def requires_placement(self):
        return self.kind not in {"mount-hole", "cpu-contact-pad"} and not self.edge


@dataclass(frozen=True)
class HeightLimit:
    """Two planar clearance surfaces, specified at the left and right edges in mm."""
    top: tuple[float, float]
    bottom: tuple[float, float]

    def __post_init__(self):
        for pair in (self.top, self.bottom):
            if len(pair) != 2 or not all(np.isfinite(v) and v >= 0 for v in pair):
                raise ValueError("A height limit needs two finite nonnegative heights per face")

    def mesh(self, width, height):
        """The same two triangles per face used by the placement test, in board coordinates."""
        surfaces = {}
        for side, (a, b) in (("top", self.top), ("bottom", self.bottom)):
            if side == "bottom":
                a, b = -CARD_THICKNESS - a, -CARD_THICKNESS - b
            corners = [(0., 0., a), (width, 0., b), (width, height, b), (0., height, a)]
            surfaces[side] = [[corners[i] for i in tri] for tri in ((0, 1, 2), (0, 2, 3))]
        return surfaces

    def placement_margin(self, component, width):
        """At x=0, the minimum vertical clearance over the actual rotated package, and its slope."""
        from light_table_parts import _machine
        from vehicle_mesh import _node_solid_geometry

        left, right = self.bottom if component.side == "bottom" else self.top
        slope = (right - left) / width
        u, v, n = np.eye(3)
        def at(x, y, z=0.):
            return (.001 * x, .001 * y, z)

        part = replace(component, at=(0., 0.))
        package = _machine("clearance", "Package clearance", "")
        package.parts = _part_mesh(part, "clearance", at, u, v, n)
        if not package.parts:
            raise ValueError(f"{component.ref}: no package mesh for the height check")
        vertices = np.concatenate([_node_solid_geometry(node)[0] for node in package.build_graph()["nodes"]])
        return float(left + 1000. * np.min(slope * vertices[:, 0] - vertices[:, 2])), slope


@dataclass
class Design:
    name: str
    width: float
    height: float
    components: list
    nets: dict                              # net name -> [(ref, pad number)]
    title: str = ""
    keepout: list = field(default_factory=list)   # [(x0, y0, x1, y1)] mm where packing must not go
    rules: str = "standard"                       # RULES key: the grid, trace and clearance the board is drawn to
    planes: dict = field(default_factory=dict)    # a multilayer board's inner planes: net -> inner layer (1, 2..)
                                                  # (e.g. {"GND": 1, "VCC": 2}: a 4-layer board); empty: 2 layers

    component_models: dict = field(default_factory=dict)  # behavior parameters keyed by fitted reference
    height_limit: HeightLimit | None = None
    ring: tuple = ()                              # (inner, outer) mm: a quarter of a ring about the board's corner, its
                                                  # width and height the outer radius; empty: a rectangle

    def outline(self, inset=0.0, step=3.0):
        """The board's edge anticlockwise, `inset` mm inside it, its arcs in steps of `step` degrees."""
        if not self.ring:
            lo, w, h = inset, self.width - inset, self.height - inset
            return [(lo, lo), (w, lo), (w, h), (lo, h)]
        inner, outer = self.ring[0] + inset, self.ring[1] - inset
        def arc(r):
            a = np.linspace(np.arcsin(inset / r), np.arccos(inset / r), int(np.ceil(90.0 / step)) + 1)
            return [(float(r * np.cos(x)), float(r * np.sin(x))) for x in a]
        return arc(outer) + arc(inner)[::-1]

    def holds(self, box, edge=1.0):
        """Whether a part's (x0, y0, x1, y1) lies on the board, `edge` mm inside it."""
        x0, y0, x1, y1 = box
        if x0 < edge or y0 < edge or x1 > self.width - edge or y1 > self.height - edge:
            return False
        return not self.ring or (np.hypot(x1, y1) <= self.ring[1] - edge and np.hypot(x0, y0) >= self.ring[0] + edge)

    @property
    def layers(self):
        return 2 + len(self.planes)

    def check_heights(self):
        """Check hand placement too, including designs retrieved from the route cache."""
        clearances = {}
        if self.height_limit is not None:
            for part in self.components:
                if not part.requires_placement or part.at is None:
                    continue
                start, slope = self.height_limit.placement_margin(part, self.width)
                margin = start + slope * part.at[0]
                if margin < 0:
                    raise ValueError(f"{part.ref} exceeds the {part.side} height limit by {-margin:.3f} mm")
                clearances[part.ref] = margin
        return clearances


def _pad_xy(c: Component, pad: Pad):
    a = np.radians(c.rot)
    x = pad.x * np.cos(a) - pad.y * np.sin(a)
    y = pad.x * np.sin(a) + pad.y * np.cos(a)
    return c.at[0] + x, c.at[1] + y


def _extent(c: Component):
    hw, hh = c.footprint.body
    xs = [abs(p.x) + 0.5 * p.size for p in c.footprint.pads] + [hw]
    ys = [abs(p.y) + 0.5 * (p.h or p.size) for p in c.footprint.pads] + [hh]
    w, h = max(xs), max(ys)
    return (h, w) if int(round(c.rot / 90.0)) % 2 else (w, h)


def pack(design: Design, margin=1.5):
    """Place each unplaced component left to right, bottom to top, in the first free spot on a 1.27 mm step."""
    design.check_heights()
    boxes = [(c.at[0] - _extent(c)[0] - margin, c.at[1] - _extent(c)[1] - margin,
              c.at[0] + _extent(c)[0] + margin, c.at[1] + _extent(c)[1] + margin)
             for c in design.components if c.at is not None] + list(design.keepout)

    def free(b):
        if not design.holds(b):
            return False
        return all(b[2] <= o[0] or b[0] >= o[2] or b[3] <= o[1] or b[1] >= o[3] for o in boxes)

    for c in design.components:
        if c.at is not None:
            continue
        w, h = _extent(c)
        clearance = None
        if design.height_limit is not None and c.requires_placement:
            clearance = design.height_limit.placement_margin(c, design.width)
        done = False
        for y in np.arange(h + margin + 1.0, design.height - h - margin, 1.27):
            for x in np.arange(w + margin + 1.0, design.width - w - margin, 1.27):
                b = (x - w - margin, y - h - margin, x + w + margin, y + h + margin)
                if free(b) and (clearance is None or clearance[0] + x * clearance[1] >= 0):
                    c.at = (float(x), float(y))
                    boxes.append(b)
                    done = True
                    break
            if done:
                break
        if not done:
            raise ValueError(f"{design.name}: no room for {c.ref} ({c.footprint.name})")


# --------------------------------------------------------------------------------- routing
@dataclass
class Job:
    design: Design
    pads: list                              # [(ref, number, x, y, size, drill, square, net)]
    traces: list                            # [(layer 0 top | 1 bottom, (x0, y0), (x1, y1), net)]
    vias: list                              # [(x, y, net)]
    unrouted: list                          # [(net, ref.pad)]
    smd: dict = field(default_factory=dict)  # (ref, number) -> (layer, w, h, gold): surface pads, one face, no hole
    panel_circuit: dict | None = None        # Front Panel Maker's electrical design, beside fabrication files


def surface(job: Job, ref, number):
    """A pad's surface-pad record (layer, w, h, gold), or None for a through-hole pad."""
    return getattr(job, "smd", {}).get((ref, str(number)))


def place_edges(design: Design):
    """Hold each edge-bound component (a card's fingers) to its board edge, centred along it, and each fixed
    one (mounting holes, a stack's connector) where it must stand."""
    for c in design.components:
        if c.edge == "bottom":
            c.rot = 0.0
            c.at = (round(0.5 * design.width / 1.27) * 1.27, _extent(c)[1])
        elif c.fixed is not None:
            c.at = tuple(c.fixed)


# ------------------------------------------------------------------------- mounting holes
HOLE_INSET = 4.0                            # a hole's centre in from the board's edges (mm)
HOLE_SPAN = 100.0                           # no edge runs further than this between holes


def mount_hole():
    """An M3 mounting hole, plated through with a 6 mm land: tied to ground, so a metal standoff or screw
    grounds the board to the chassis, or to the board stacked on it."""
    return Footprint("MountingHole_3.2mm_M3_Pad", [Pad("1", 0.0, 0.0, size=6.0, drill=3.2)], (3.0, 3.0), 0.0)


def hole_points(width, height, inset=HOLE_INSET, span=HOLE_SPAN):
    """Where a board's holes go: each corner, and along any edge longer than `span` evenly between."""
    xs = np.linspace(inset, width - inset, int(np.ceil((width - 2 * inset) / span)) + 1)
    ys = np.linspace(inset, height - inset, int(np.ceil((height - 2 * inset) / span)) + 1)
    pts = [(x, y) for x in xs for y in (ys[0], ys[-1])] + [(x, y) for x in (xs[0], xs[-1]) for y in ys[1:-1]]
    return sorted({(round(float(x), 2), round(float(y), 2)) for x, y in pts})


def fit_holes(design: Design, extra=(), net="GND"):
    """(Re)place the board's grounded mounting holes for its present size, plus any `extra` points (a board
    stacked on it: its holes, so one standoff runs through both). Holes too close to another merge."""
    design.components = [c for c in design.components if c.kind != "mount-hole"]
    design.nets[net] = [pin for pin in design.nets.get(net, []) if not str(pin[0]).startswith("MH")]
    pts = []
    for p in list(hole_points(design.width, design.height)) + [tuple(e) for e in extra]:
        if HOLE_INSET - 0.01 <= p[0] <= design.width - HOLE_INSET + 0.01 and \
                HOLE_INSET - 0.01 <= p[1] <= design.height - HOLE_INSET + 0.01 and \
                all(np.hypot(p[0] - q[0], p[1] - q[1]) > 7.0 for q in pts):
            pts.append(p)
    for k, p in enumerate(pts):
        design.components.append(Component(f"MH{k + 1}", mount_hole(), "M3 GND", None, kind="mount-hole",
                                           fixed=p))
        design.nets.setdefault(net, []).append((f"MH{k + 1}", "1"))
    return pts


#: a routed board is kept here by its design: the first build routes, the rest read back. Bump ROUTE_VERSION when
#: the router changes what it draws.
ROUTE_DIR = Path(__file__).resolve().parent / "baked_boards"
ROUTE_VERSION = 1


def _design_key(design: Design, passes: int) -> str:
    comps = [(c.ref, c.value, c.kind, getattr(c, "side", None), c.at, getattr(c, "fixed", None),
              [(p.number, p.x, p.y, p.size, getattr(p, "h", None), p.drill, getattr(p, "square", None))
               for p in c.footprint.pads], *((c.rot,) if c.rot else ())) for c in design.components]
    blob = repr((ROUTE_VERSION, passes, design.name, design.width, design.height, comps,
                 sorted((k, sorted(map(tuple, v))) for k, v in design.nets.items()),
                 design.keepout, design.rules, sorted(design.planes.items()), *((design.ring,) if design.ring else ())))
    return hashlib.sha1(blob.encode()).hexdigest()[:20]


def route(design: Design, passes: int = 5) -> Job:
    """`_route`, kept in ROUTE_DIR by the design: the first call routes, the rest read back."""
    design.check_heights()
    path = ROUTE_DIR / f"{_design_key(design, passes)}.pkl"
    if path.exists():
        with open(path, "rb") as f:
            job = pickle.load(f)
        job.design = design
        return job
    job = _route(design, passes)
    ROUTE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.stem}.{os.getpid()}.tmp")
    with open(tmp, "wb") as f:
        pickle.dump(job, f)
    os.replace(tmp, path)
    return job


def _route(design: Design, passes: int = 5) -> Job:
    """Rip up and retry: each pass routes the nets that failed last time first, and the best pass is kept."""
    first, best = [], None
    for _ in range(passes):
        job = _route_once(design, first)
        if best is None or len(job.unrouted) < len(best.unrouted):
            best = job
        if not job.unrouted:
            break
        failed = list(dict.fromkeys(n for n, _ in job.unrouted))
        first = failed + [n for n in first if n not in failed]
    return best


def _route_once(design: Design, first=()) -> Job:
    GRID, width, CLEAR = rules(design)
    coarse = design.rules in {"coarse", "coarse-socket"}
    pad_clearance = CLEAR + (.5 * width if coarse else 0.)
    neighbours = ((1, 0), (-1, 0), (0, 1), (0, -1))
    if coarse and GRID * np.sqrt(2.) < width + CLEAR:
        neighbours += ((1, 1), (1, -1), (-1, 1), (-1, -1))
    nx, ny = int(design.width / GRID) + 1, int(design.height / GRID) + 1
    owner = np.full((2, ny, nx), -1, np.int32)
    owner[:, :2, :] = owner[:, -2:, :] = owner[:, :, :2] = owner[:, :, -2:] = -2       # the edge
    if design.ring:                                      # a ring's two arcs are its edge as well
        far = np.hypot(*np.meshgrid(np.arange(nx) * GRID, np.arange(ny) * GRID))
        owner[:, (far < design.ring[0] + 2 * GRID) | (far > design.ring[1] - 2 * GRID)] = -2
    copper = np.full_like(owner, -1)                     # routed traces only: the clearance between traces
    names = sorted(design.nets)
    net_of = {}
    for i, n in enumerate(names):
        for ref, num in design.nets[n]:
            net_of[(ref, str(num))] = i
    comps = {c.ref: c for c in design.components}
    pads = []
    pad_cells = {}
    pad_layers = {}
    smd = {}
    for c in design.components:
        quarter = int(round(c.rot / 90.0)) % 2
        for pad in c.footprint.pads:
            x, y = _pad_xy(c, pad)
            net = net_of.get((c.ref, pad.number), -3)
            pads.append((c.ref, pad.number, x, y, pad.size, pad.drill, pad.square,
                         names[net] if net >= 0 else ""))
            layers = (0, 1)
            if pad.face:                                 # a surface pad: its own face only (a bottom part's swap)
                top = (pad.face == "top") != (c.side == "bottom")
                layers = (0,) if top else (1,)
                w, h = (pad.h or pad.size, pad.size) if quarter else (pad.size, pad.h or pad.size)
                smd[(c.ref, pad.number)] = (layers[0], w, h, pad.gold)
            cx, cy = int(round(x / GRID)), int(round(y / GRID))
            if pad.h:                                    # a rectangle, its clearance all round
                hx = 0.5 * (pad.h if quarter else pad.size) + pad_clearance
                hy = 0.5 * (pad.size if quarter else pad.h) + pad_clearance
                for j in range(max(int(np.floor((y - hy) / GRID)), 0), min(int(np.ceil((y + hy) / GRID)) + 1, ny)):
                    for i in range(max(int(np.floor((x - hx) / GRID)), 0),
                                   min(int(np.ceil((x + hx) / GRID)) + 1, nx)):
                        if abs(i * GRID - x) <= hx and abs(j * GRID - y) <= hy:
                            for l in layers:
                                owner[l, j, i] = net if net >= 0 else -2
            else:
                r = 0.5 * pad.size + pad_clearance
                k = int(np.ceil(r / GRID))
                for j in range(max(cy - k, 0), min(cy + k + 1, ny)):
                    for i in range(max(cx - k, 0), min(cx + k + 1, nx)):
                        if (i * GRID - x) ** 2 + (j * GRID - y) ** 2 <= r * r:
                            for l in layers:
                                owner[l, j, i] = net if net >= 0 else -2
            if pad.h:                                    # a long pad's trace leaves from its inboard end
                cy = int(round((y + (0.5 * pad.h - 0.5 * pad.size if not quarter else 0.0)) / GRID))
            pad_cells[(c.ref, pad.number)] = (cx, cy)
            pad_layers[(c.ref, pad.number)] = layers

    def ok(l, i, j, net):
        if not (0 <= i < nx and 0 <= j < ny):
            return False
        if owner[l, j, i] not in (-1, net):
            return False
        for di, dj in neighbours:
            a, b = i + di, j + dj
            if 0 <= a < nx and 0 <= b < ny and copper[l, b, a] >= 0 and copper[l, b, a] != net:
                return False
        return True

    traces, vias, unrouted = [], [], []
    planes = getattr(design, "planes", {}) or {}
    for n in planes:                                     # a plane net: every through-hole pin is in its plane
        for ref, num in design.nets.get(n, []):         # already; a surface pad reaches it by a via in the pad
            sp = smd.get((ref, str(num)))
            if sp is not None:
                c = comps[ref]
                pad = next(p for p in c.footprint.pads if p.number == str(num))
                vias.append((*_pad_xy(c, pad), n))
    order = list(first) + sorted((n for n in names if n not in first and n not in planes),
                                 key=lambda n: len(design.nets[n]))
    for n in order:
        net = names.index(n)
        pins = [p for p in design.nets[n] if (p[0], str(p[1])) in pad_cells]
        if len(pins) < 2:
            continue
        p0 = (pins[0][0], str(pins[0][1]))
        tree = {(l, *pad_cells[p0]) for l in pad_layers[p0]}
        rest = [(pad_cells[(r, str(p))], pad_layers[(r, str(p))]) for r, p in pins[1:]]
        while rest:
            # the pin nearest the tree next
            rest.sort(key=lambda c: min(abs(c[0][0] - t[1]) + abs(c[0][1] - t[2]) for t in tree))
            (sx, sy), layers = rest.pop(0)
            path = _astar(ok, net, (sx, sy), tree, nx, ny, layers)
            if path is None:
                unrouted.append((n, f"{sx},{sy}"))
                continue
            for l, i, j in path:
                owner[l, j, i] = net
                copper[l, j, i] = net
            tree.update(path)
            tree.update({(l, sx, sy) for l in layers})
            _segments(path, n, traces, vias, GRID)
    return Job(design, pads, traces, vias, unrouted, smd)


def _astar(ok, net, start, targets, nx, ny, layers=(0, 1)):
    tl = list(targets)
    tx = np.array([t[1] for t in tl])
    ty = np.array([t[2] for t in tl])

    def h(i, j):
        return int(np.min(np.abs(tx - i) + np.abs(ty - j)))

    best = {}
    heap = []
    for l in layers:
        s = (l, start[0], start[1])
        best[s] = 0
        heapq.heappush(heap, (h(start[0], start[1]), 0, s, None))
    came = {}
    seen = set()
    while heap:
        f, g, s, prev = heapq.heappop(heap)
        if s in seen:
            continue
        seen.add(s)
        came[s] = prev
        if s in targets:
            path = []
            while s is not None:
                path.append(s)
                s = came[s]
            return path[::-1]
        l, i, j = s
        # each layer has a preferred direction (front across, back up and down), so runs don't wall each other in
        hc, vc = (1, 3) if l == 0 else (3, 1)
        steps = [(l, i + 1, j, hc), (l, i - 1, j, hc), (l, i, j + 1, vc), (l, i, j - 1, vc), (1 - l, i, j, 10)]
        for nl, a, b, cost in steps:
            n = (nl, a, b)
            if n in seen:
                continue
            if n not in targets and not ok(nl, a, b, net):
                continue
            # a turn costs a little: straight runs
            turn = 0
            if prev is not None and nl == l and (a - i, b - j) != (i - prev[1], j - prev[2]):
                turn = 1
            ng = g + cost + turn
            if ng < best.get(n, 1 << 30):
                best[n] = ng
                heapq.heappush(heap, (ng + h(a, b), ng, n, s))
        if len(seen) > 60000:
            return None
    return None


def _segments(path, net, traces, vias, GRID=GRID):
    run = [path[0]]
    for s in path[1:]:
        if s[0] != run[-1][0]:                                  # a via
            vias.append((s[1] * GRID, s[2] * GRID, net))
            _flush(run, net, traces, GRID)
            run = [s]
        else:
            run.append(s)
    _flush(run, net, traces, GRID)


def _flush(run, net, traces, GRID=GRID):
    if len(run) < 2:
        return
    a = run[0]
    d = None
    for p, q in zip(run, run[1:]):
        step = (q[1] - p[1], q[2] - p[2])
        if d is not None and step != d:
            traces.append((a[0], (a[1] * GRID, a[2] * GRID), (p[1] * GRID, p[2] * GRID), net))
            a = p
        d = step
    traces.append((a[0], (a[1] * GRID, a[2] * GRID), (run[-1][1] * GRID, run[-1][2] * GRID), net))


def layout(design: Design) -> Job:
    pack(design)
    return route(design)


# --------------------------------------------------------------------------------- the files
def _xy(v):
    return int(round(v * 1e6))


def _gerber_head(design, function, polarity="Positive"):
    return [f"%TF.GenerationSoftware,engine_toy,board_layout,1*%", f"%TF.ProjectId,{design.name}*%",
            f"%TF.FileFunction,{function}*%", f"%TF.FilePolarity,{polarity}*%", "%FSLAX46Y46*%", "%MOMM*%",
            "%LPD*%"]


def gerber_copper(job: Job, layer: int):
    d = job.design
    out = _gerber_head(d, "Copper,L1,Top" if layer == 0 else "Copper,L2,Bot")
    sizes = sorted({(p[4], p[6]) for p in job.pads if surface(job, p[0], p[1]) is None})
    rects = sorted({tuple(surface(job, p[0], p[1])[1:3]) for p in job.pads
                    if surface(job, p[0], p[1]) is not None and surface(job, p[0], p[1])[0] == layer})
    ap = {}
    code = 10
    out.append(f"%ADD{code}C,{rules(d)[1]:.3f}*%")
    trace_ap = code
    for size, square in sizes:
        code += 1
        ap[(size, square)] = code
        out.append(f"%ADD{code}{'R' if square else 'C'},{size:.3f}{'X%.3f' % size if square else ''}*%")
    rect_ap = {}
    for w, h in rects:
        code += 1
        rect_ap[(w, h)] = code
        out.append(f"%ADD{code}R,{w:.3f}X{h:.3f}*%")
    code += 1
    via_ap = code
    out.append(f"%ADD{code}C,{VIA_PAD:.3f}*%")
    out.append(f"D{trace_ap}*")
    for l, a, b, _net in job.traces:
        if l == layer:
            out.append(f"X{_xy(a[0])}Y{_xy(a[1])}D02*")
            out.append(f"X{_xy(b[0])}Y{_xy(b[1])}D01*")
    for (size, square), c in ap.items():
        out.append(f"D{c}*")
        for p in job.pads:
            if (p[4], p[6]) == (size, square) and surface(job, p[0], p[1]) is None:
                out.append(f"%TO.P,{p[0]},{p[1]}*%")  # Gerber X2: each pad flash names its part's pin
                out.append(f"X{_xy(p[2])}Y{_xy(p[3])}D03*")
                out.append("%TD*%")
    for (w, h), c in rect_ap.items():                # surface pads, this face's only
        out.append(f"D{c}*")
        for p in job.pads:
            sp = surface(job, p[0], p[1])
            if sp is not None and sp[0] == layer and tuple(sp[1:3]) == (w, h):
                out.append(f"%TO.P,{p[0]},{p[1]}*%")
                out.append(f"X{_xy(p[2])}Y{_xy(p[3])}D03*")
                out.append("%TD*%")
    out.append(f"D{via_ap}*")
    for x, y, _n in job.vias:
        out.append(f"X{_xy(x)}Y{_xy(y)}D03*")
    out.append("M02*")
    return "\n".join(out) + "\n"


def silk_text(text, x, y, height):
    """The 5x7 print font's lit pixels for `text` centred at (x, y), `height` its cap height: [(x, y, pixel)]."""
    bm = print_labels.bitmap(text)
    rows, cols = bm.shape
    px = height / 7.0
    x0 = x - 0.5 * cols * px
    y0 = y + 0.5 * rows * px
    return [(x0 + (c + 0.5) * px, y0 - (r + 0.5) * px, px) for r in range(rows) for c in range(cols) if bm[r, c]]


def silk(job: Job):
    """[(text, x, y, height)]: each component's reference over its outline, the title along the top edge."""
    d = job.design
    out = []
    for c in d.components:
        w, h = _extent(c)
        under = c.edge and c.at[1] > 0.5 * d.height          # fingers along the top: theirs is under them, on the board
        out.append((c.ref, c.at[0], c.at[1] + (-1 if under else 1) * (h + 1.2), 1.0))
    if d.title and d.ring:                                   # in the ring's width, clear of its arcs
        out.append((d.title, *(float(0.5 * sum(d.ring) * np.sqrt(0.5)),) * 2, 1.4))
    elif d.title:                                            # a card with fingers along its top: under the slot they go into
        top = d.height - (SLOT_HEIGHT - SLOT_SEAT if any(c.edge and c.at[1] > 0.5 * d.height for c in d.components) else 0.0)
        out.append((d.title, 0.5 * d.width, top - 2.2, 1.4))
    return out


def gerber_plane(job: Job, net: str):
    """An inner plane layer for `net`: copper over the whole board inside a 0.5 mm edge pullback, cleared
    (antipads) round every hole and via of another net; this net's pins join it through their plated holes."""
    d = job.design
    k = d.planes[net]
    out = _gerber_head(d, f"Copper,L{k + 1},Inr", polarity="Positive")
    out.append("%LPD*%")
    out.append("G36*")
    copper = d.outline(0.5)
    for x, y in (*copper, copper[0]):
        out.append(f"X{_xy(x)}Y{_xy(y)}D0{'2' if out[-1] == 'G36*' else '1'}*")
    out.append("G37*")
    out.append("%LPC*%")
    clears = sorted({round(p[5] + 0.8, 2) for p in job.pads if p[5] > 0 and p[7] != net} | {round(VIA_DRILL + 0.8, 2)})
    code = 10
    ap = {}
    for dia in clears:
        ap[dia] = code
        out.append(f"%ADD{code}C,{dia:.3f}*%")
        code += 1
    for dia, c in ap.items():
        out.append(f"D{c}*")
        for p in job.pads:
            if p[5] > 0 and p[7] != net and round(p[5] + 0.8, 2) == dia:
                out.append(f"X{_xy(p[2])}Y{_xy(p[3])}D03*")
        if dia == round(VIA_DRILL + 0.8, 2):
            for x, y, n in job.vias:
                if n != net:
                    out.append(f"X{_xy(x)}Y{_xy(y)}D03*")
    out.append("M02*")
    return "\n".join(out) + "\n"


def gerber_silk(job: Job):
    d = job.design
    out = _gerber_head(d, "Legend,Top")
    out += ["%ADD10C,0.150*%", "D10*"]
    for c in d.components:                                      # outlines
        w, h = _extent(c)
        x0, y0, x1, y1 = c.at[0] - w, c.at[1] - h, c.at[0] + w, c.at[1] + h
        out.append(f"X{_xy(x0)}Y{_xy(y0)}D02*")
        for x, y in ((x1, y0), (x1, y1), (x0, y1), (x0, y0)):
            out.append(f"X{_xy(x)}Y{_xy(y)}D01*")
    sizes = {}
    for text, x, y, hgt in silk(job):
        for px_, py_, s in silk_text(text, x, y, hgt):
            sizes.setdefault(round(s, 3), []).append((px_, py_))
    for k, (s, pts) in enumerate(sizes.items()):
        out.append(f"%ADD{20 + k}R,{s:.3f}X{s:.3f}*%")
        out.append(f"D{20 + k}*")
        out += [f"X{_xy(x)}Y{_xy(y)}D03*" for x, y in pts]
    out.append("M02*")
    return "\n".join(out) + "\n"


def gerber_edge(job: Job):
    d = job.design
    out = _gerber_head(d, "Profile,NP") + ["%ADD10C,0.100*%", "D10*"]
    edge = d.outline()
    out.append(f"X{_xy(edge[0][0])}Y{_xy(edge[0][1])}D02*")
    for x, y in (*edge[1:], edge[0]):
        out.append(f"X{_xy(x)}Y{_xy(y)}D01*")
    out.append("M02*")
    return "\n".join(out) + "\n"


def excellon(job: Job):
    holes = {}
    for p in job.pads:
        if p[5] > 0.0:                               # surface pads have no hole
            holes.setdefault(round(p[5], 2), []).append((p[2], p[3]))
    for x, y, _n in job.vias:
        holes.setdefault(VIA_DRILL, []).append((x, y))
    out = ["M48", "; DRILL file engine_toy board_layout", "FMAT,2", "METRIC,TZ"]
    tools = sorted(holes)
    out += [f"T{k + 1}C{d:.3f}" for k, d in enumerate(tools)]
    out.append("%")
    out.append("G90")
    out.append("G05")
    for k, d in enumerate(tools):
        out.append(f"T{k + 1}")
        out += [f"X{x:.3f}Y{y:.3f}" for x, y in holes[d]]
    out.append("M30")
    return "\n".join(out) + "\n"


def centroid(job: Job):
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side"])
    for c in job.design.components:
        if c.requires_placement:
            w.writerow([c.ref, c.value, c.footprint.name, f"{c.at[0]:.4f}", f"{c.at[1]:.4f}", f"{c.rot:.1f}", c.side])
    return f.getvalue()


def bom(job: Job):
    groups = {}
    for c in job.design.components:
        if c.requires_placement:
            groups.setdefault((c.value, c.footprint.name, c.kind), []).append(c.ref)
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["Refs", "Qty", "Value", "Package", "Stock"])
    for (v, fp, kind), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
        w.writerow([" ".join(refs), len(refs), v, fp, kind])
    return f.getvalue()


def fabrication_files(job: Job):
    """The Gerber, drill, placement and stock files handed to the Fabricator."""
    n = job.design.name
    files = {f"{n}-F_Cu.gbr": gerber_copper(job, 0), f"{n}-B_Cu.gbr": gerber_copper(job, 1),
             f"{n}-F_SilkS.gbr": gerber_silk(job), f"{n}-Edge_Cuts.gbr": gerber_edge(job),
             f"{n}.drl": excellon(job), f"{n}-pos.csv": centroid(job), f"{n}-bom.csv": bom(job)}
    for net, k in sorted(getattr(job.design, "planes", {}).items(), key=lambda kv: kv[1]):
        files[f"{n}-In{k}_Cu.gbr"] = gerber_plane(job, net)
    return files


def fabrication_key(files):
    """Identify an exact manufactured revision, independent of disk newline encoding."""
    digest = hashlib.sha256()
    for name,text in sorted(files.items()):
        digest.update(name.encode("utf-8")+b"\0")
        digest.update(text.replace("\r\n","\n").encode("utf-8")+b"\0")
    return digest.hexdigest()


def write(job: Job, directory):
    """Write the exact Fabricator input files and return their names."""
    os.makedirs(directory, exist_ok=True)
    files = fabrication_files(job)
    for name, text in files.items():
        with open(os.path.join(directory, name), "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    return list(files)


# --------------------------------------------------------------------------------- the mesh
#: what a board looks like as it goes through the fabricator, in order
STAGES = ("clad", "coated", "exposed", "developed", "unstripped", "etched", "drilled", "finished")
RESIST = "cable-band-blue"                  # dry-film photoresist: a blue film over the copper


def board_mesh(job: Job, identity, origin, u, v, *, populated=True, thickness=1.6, solder_mask=None,
               stage="finished", placed=None, soldered=None, silkscreen=None, holes=None, riveted=None, cut=True):
    """The board: its lower left corner at `origin` (m), x along `u`, y along `v` (its top face's normal u x v).

    `stage` is how far it has come (STAGES): a copper-clad blank, coated with photoresist, exposed, developed
    (the resist left as the copper pattern), unstripped (etched, the resist still on the pattern), etched (bare
    copper traces and pads, no holes), drilled (holes, the
    vias riveted), finished. `placed`: the refs standing in their footprints (default: all when `populated`, none
    before finished); `soldered`: the refs whose pads are tinned with solder (default: the placed ones when
    finished). `silkscreen`: the legend printed (default: when finished). `holes`: the (x, y) mm points drilled so far
    on an etched board (default: all once drilled, none before); `riveted`: the via points with their rivet set
    (default: all once drilled)."""
    if stage not in STAGES:
        raise ValueError(f"stage {stage!r} not in {STAGES}")
    u = np.asarray(u, float) / np.linalg.norm(u)
    v = np.asarray(v, float) / np.linalg.norm(v)
    n = np.cross(u, v)
    o = np.asarray(origin, float)
    t = thickness * 1e-3
    d = job.design
    axes = np.array([u, v, n])
    k_stage = STAGES.index(stage)
    if placed is None:
        placed = {c.ref for c in d.components} if (populated and stage == "finished") else set()
    if soldered is None:
        soldered = set(placed) if stage == "finished" else set()
    if silkscreen is None:
        silkscreen = stage == "finished"

    def at(x, y, z=0.0):
        return tuple((o + u * x * 1e-3 + v * y * 1e-3 + n * z).tolist())

    parts = [cbin._box(identity, at(0.5 * d.width, 0.5 * d.height, -0.5 * t), (0.5e-3 * d.width, 0.5e-3 * d.height,
                                                                                0.5 * t),
                       axes, "fr4-laminate", role="pcb", pcb={"board": d.name, "files": f"{d.name}-*.gbr",
                                                             "stage": stage, "placed": sorted(placed),
                                                             "soldered": sorted(soldered)})]
    if d.ring and cut:                                       # before that it is still its square blank
        parts[0].attributes.update(shape="panel", panel_thickness_m=t, panel_corners_m=[(np.subtract(at(x, y, -0.5 * t), parts[0].position)).tolist() for x, y in d.outline()])
    half_sheet = (0.5e-3 * d.width - 0.0002, 0.5e-3 * d.height - 0.0002, 0.000018)
    if k_stage < STAGES.index("developed"):
        # the copper still whole on both faces; from coated on, the resist film over it
        for side, z in (("f", 0.00002), ("b", -t - 0.00002)):
            parts.append(cbin._box(f"{identity}.copper_{side}", at(0.5 * d.width, 0.5 * d.height, z), half_sheet, axes,
                                   "copper", role="pcb-copper"))
            if stage != "clad":
                zf = z + (0.00004 if side == "f" else -0.00004)
                parts.append(cbin._box(f"{identity}.resist_{side}", at(0.5 * d.width, 0.5 * d.height, zf), half_sheet,
                                       axes, RESIST, role="pcb-resist"))
        return parts
    if stage == "developed":                    # copper whole, the resist left only where copper is to stay
        for side, z in (("f", 0.00002), ("b", -t - 0.00002)):
            parts.append(cbin._box(f"{identity}.copper_{side}", at(0.5 * d.width, 0.5 * d.height, z), half_sheet, axes,
                                   "copper", role="pcb-copper"))
    on_resist = stage in ("developed", "unstripped")       # the pattern still under its resist
    lift = 0.00004 if on_resist else 0.0
    TRACE = rules(d)[1]

    for k, (l, a, b, net) in enumerate(job.traces):
        z = (0.00002 + lift) if l == 0 else -t - 0.00002 - lift
        ax = np.array(b) - np.array(a)
        length = float(np.hypot(*ax)) + TRACE
        c = 0.5 * (np.array(a) + np.array(b))
        if abs(ax[0]) >= abs(ax[1]):
            half = (0.5e-3 * length, 0.5e-3 * TRACE, 0.000018)
        else:
            half = (0.5e-3 * TRACE, 0.5e-3 * length, 0.000018)
        parts.append(cbin._box(f"{identity}.trace_{k}", at(c[0], c[1], z), half, axes,
                               RESIST if on_resist else "copper", role="pcb-trace",
                               net=net, layer="F.Cu" if l == 0 else "B.Cu"))
    drilled = k_stage >= STAGES.index("drilled")

    def _key(x, y):
        return (round(x, 2), round(y, 2))

    holes = None if holes is None else {_key(*h) for h in holes}
    riveted = None if riveted is None else {_key(*h) for h in riveted}

    def bored(x, y):
        return drilled if holes is None else (drilled or _key(x, y) in holes)

    for k, (ref, num, x, y, size, drill, square, net) in enumerate(job.pads):
        material = RESIST if on_resist else ("tinned-copper" if ref in soldered else "copper")
        sp = surface(job, ref, num)
        if sp is not None:                           # a surface pad on its one face (gold fingers stay gold)
            layer, w, h, gold = sp
            if gold and not on_resist and k_stage >= STAGES.index("finished"):
                material = "gold-plate"
            elif gold and not on_resist:
                material = "copper"
            z = (0.00003 + lift) if layer == 0 else -t - 0.00003 - lift
            parts.append(cbin._box(f"{identity}.pad_{ref}_{num}_{'f' if layer == 0 else 'b'}", at(x, y, z),
                                   (0.5e-3 * w, 0.5e-3 * h, 0.00002), axes, material, role="pcb-pad",
                                   **({"finger": True} if gold else {})))
            continue
        hole = 0.5e-3 * drill if bored(x, y) else 0.0
        for side, z in (("f", 0.00003 + lift), ("b", -t - 0.00003 - lift)):
            if square:
                parts.append(cbin._box(f"{identity}.pad_{ref}_{num}_{side}", at(x, y, z),
                                       (0.5e-3 * size, 0.5e-3 * size, 0.00002), axes, material, role="pcb-pad"))
            else:
                parts.append(cbin._lathe(f"{identity}.pad_{ref}_{num}_{side}", at(x, y, z), tuple(n),
                                         [(-0.00002, hole), (-0.00002, 0.5e-3 * size), (0.00002, 0.5e-3 * size),
                                          (0.00002, hole)], material, role="pcb-pad", segments=12))
    for k, (x, y, net) in enumerate(job.vias):
        rivet = drilled if riveted is None else _key(x, y) in riveted
        if bored(x, y) and not rivet:            # drilled, its rivet not yet set: an open hole in the land
            for side, z in (("f", 0.00003 + lift), ("b", -t - 0.00003 - lift)):
                parts.append(cbin._lathe(f"{identity}.via_{k}_{side}", at(x, y, z), tuple(n),
                                         [(-0.00002, 0.5e-3 * VIA_DRILL), (-0.00002, 0.5e-3 * VIA_PAD),
                                          (0.00002, 0.5e-3 * VIA_PAD), (0.00002, 0.5e-3 * VIA_DRILL)], "copper",
                                         role="pcb-via", segments=10))
        elif rivet:                              # a tinned rivet through the hole, its heads on both faces
            parts.append(cbin._lathe(f"{identity}.via_{k}", at(x, y, -0.5 * t), tuple(n),
                                     [(-0.5 * t - 0.00006, 0.5e-3 * VIA_DRILL - 0.0001),
                                      (-0.5 * t - 0.00006, 0.5e-3 * VIA_PAD), (0.5 * t + 0.00006, 0.5e-3 * VIA_PAD),
                                      (0.5 * t + 0.00006, 0.5e-3 * VIA_DRILL - 0.0001)],
                                     "tinned-copper", role="pcb-via", segments=10))
        else:                                    # the via's land on each face, not yet drilled
            for side, z in (("f", 0.00003 + lift), ("b", -t - 0.00003 - lift)):
                parts.append(cbin._lathe(f"{identity}.via_{k}_{side}", at(x, y, z), tuple(n),
                                         [(-0.00002, 0.0), (-0.00002, 0.5e-3 * VIA_PAD), (0.00002, 0.5e-3 * VIA_PAD),
                                          (0.00002, 0.0)], RESIST if on_resist else "copper",
                                         role="pcb-via", segments=10))
    if silkscreen:
        for k, (text, x, y, hgt) in enumerate(silk(job)):
            if isinstance(silkscreen, (set, frozenset)) and k not in silkscreen:
                continue                         # that text not printed yet
            parts.append(print_labels.decal(f"{identity}.silk_{k}", text, at(x, y, 0.00005), u, n, hgt * 1e-3,
                                            ink="silkscreen"))
    if placed:
        def under(x, y, z=0.0):                  # the bottom face, measured away from it
            return at(x, y, -t - z)

        for c in d.components:
            if c.ref not in placed:
                continue
            if c.side == "bottom":
                parts += _part_mesh(c, identity, under, u, -v, -n)
            else:
                parts += _part_mesh(c, identity, at, u, v, n)
    return parts


def _part_mesh(c: Component, identity, at, u, v, n):
    a = np.radians(c.rot)
    cu = np.cos(a) * u + np.sin(a) * v
    cv = -np.sin(a) * u + np.cos(a) * v
    x, y = c.at
    name = f"{identity}.{c.ref}"
    fp = c.footprint.name
    if fp.startswith("DIP"):
        pins = len(c.footprint.pads)
        rows = round(float(fp.split("_W")[1].rstrip("m")) / 25.4, 1) if "_W" in fp else 0.3
        return ic_parts.dip(name, at(x, y, 0.0), cu, n, pins=pins, rows=rows, marking=c.marking or c.value)
    if fp.startswith("7SEG"):
        hw, hh = c.footprint.body
        body = cbin._box(name, at(x, y, 0.0040), (hw * 1e-3, hh * 1e-3, 0.0040), np.array([cu, cv, n]),
                         "black_matte_paint", role="pcb-component", component=c.value)
        k = getattr(c.footprint, "digits", 1)
        pitch = getattr(c.footprint, "pitch", 0.0)
        faces = [print_labels.decal(f"{name}_face_{i}", "8", at(x + (i - 0.5 * (k - 1)) * pitch, y, 0.0081),
                                    cu, n, 1.6 * hh * 1e-3 / (1.5 if k > 1 else 1.0), ink="laser")
                 for i in range(k)]
        return [body, *faces]
    if fp.startswith("LED"):
        return [cbin._lathe(name, at(x, y, 0.0), tuple(n), [(0.0, 0.0), (0.0, 0.0019), (0.0040, 0.0015),
                                                             (0.0052, 0.0)], "led-lens-green", role="pcb-component")]
    if fp.startswith("R_Axial"):
        p = c.footprint.pads
        a_ = np.array(at(x, y, 0.0012))
        half = 0.5e-3 * (p[1].x - p[0].x) - 0.0016
        return [cbin._tube(name, [tuple(a_ - cu * half), tuple(a_ + cu * half)], 0.0012, "fibre-beige", sides=10,
                           role="pcb-component"),
                cbin._tube(f"{name}_leads", [at(x + p[0].x, y, 0.0), tuple(a_ - cu * (half + 0.0015)),
                                             tuple(a_ + cu * (half + 0.0015)), at(x + p[1].x, y, 0.0)],
                           0.0003, "tinned-copper", sides=4)]
    if fp.startswith("C_Disc"):
        return [cbin._box(name, at(x, y, 0.0035), (0.0028, 0.0010, 0.0028), np.array([cu, cv, n]), "orange-dyed-glass",
                          role="pcb-component")]
    if fp.startswith("CP_Radial"):
        r, h = c.footprint.body[0] * 1e-3, c.footprint.height * 1e-3
        return [cbin._lathe(name, at(x, y, 0.0), tuple(n), [(0.0, r), (h - 0.0004, r), (h, r - 0.0004), (h, 0.0)],
                            "black_matte_paint", role="pcb-component")]
    if fp.startswith("IDC"):
        hw, hh = c.footprint.body
        h = 1e-3 * c.footprint.height
        return [cbin._box(name, at(x, y, 0.5 * h), (1e-3 * hw, 1e-3 * hh, 0.5 * h), np.array([cu, cv, n]),
                          "black-nylon", role="ribbon-header")]
    if fp.startswith(("Potentiometer_Motor", "Rotary_Selector_Motor")):
        h = 1e-3 * c.footprint.height
        return [cbin._box(name, at(x, y, 0.5 * h), (0.0062, 0.0062, 0.5 * h), np.array([cu, cv, n]), "steel-plate",
                          role="pcb-component", component=c.value),
                cbin._box(f"{name}_bracket", at(x, y, 0.0004), (0.0085, 0.0020, 0.0004), np.array([cu, cv, n]),
                          "steel-plate", role="pcb-component")]
    if fp.startswith("CardEdge_Socket"):
        hw, hh = c.footprint.body
        h = c.footprint.height * 1e-3
        ax3 = np.array([cu, cv, n])
        centre = np.asarray(at(x, y))
        gap = (FINGER_SURFACE + .35) * 1e-3
        wall = .5 * (hh * 1e-3 - gap)
        out = []
        for side, key in ((-1, "a"), (1, "b")):
            mid = centre + side * (gap + wall) * cv + .5 * h * n
            out.append(cbin._box(f"{name}_wall_{key}", mid, (hw * 1e-3, wall, .5 * h), ax3,
                                 "black-nylon", role="edge-socket", component=c.value))
        seat = SLOT_SEAT * .001
        out.append(cbin._box(f"{name}_floor", centre + .5 * seat * n, (hw * .001, gap, .5 * seat),
                             ax3, "black-nylon", role="edge-socket"))
        for pad in c.footprint.pads:
            side = np.sign(pad.y)
            spring = centre + pad.x * .001 * cu + side * .5 * (gap + .001 * FINGER_SURFACE) * cv
            spring += (seat + .0005 * FINGER_LENGTH) * n
            out.append(cbin._box(f"{name}_spring_{pad.number}", spring,
                                 (.0004, .5 * (gap - .001 * FINGER_SURFACE), .0027), ax3,
                                 "gold-plate", role="edge-socket", contact_number=pad.number))
        return out
    if fp.startswith("MountingHole"):
        return []                                            # a plated hole: the board's own copper
    if fp.startswith("CardEdge_Fingers"):
        return []                                            # the fingers are copper on the card, no part
    if fp.startswith("Mezz_"):
        hw, hh = c.footprint.body
        h = c.footprint.height * 1e-3
        ax3 = np.array([cu, cv, n])
        female = "Socket" in fp
        out = [cbin._box(name, at(x, y, 0.5 * h), (hw * 1e-3, hh * 1e-3, 0.5 * h), ax3, "black-nylon",
                         role="mezz-socket" if female else "mezz-header", component=c.value)]
        if not female:                                       # the male pins, through the spacer, past its face
            for p in c.footprint.pads:
                out.append(cbin._box(f"{name}_pin_{p.number}", at(x + p.x, y + p.y, h + 0.003), (0.00032, 0.00032, 0.003),
                                     ax3, "gold-plate", role="mezz-header"))
        return out
    if fp.startswith("Crystal"):
        return [cbin._box(name, at(x, y, 0.00175), (0.0055, 0.0023, 0.00175), np.array([cu, cv, n]),
                          "nickel-plate", role="pcb-component", component=c.value,
                          timing_crystal={"reference": c.ref, "frequency": c.value})]
    if fp.startswith("RJ45"):
        hw, hh = c.footprint.body
        h = c.footprint.height * 1e-3
        body = cbin._box(name, at(x, y, 0.5 * h), (hw * 1e-3, hh * 1e-3, 0.5 * h), np.array([cu, cv, n]),
                         "nickel-plate", role="pcb-component", component=c.value)
        mouth = cbin._box(f"{name}_mouth", at(x, y + hh - 0.6, 0.45 * h), (0.0058, 0.0007, 0.0035),
                          np.array([cu, cv, n]), "black_matte_paint")
        return [body, mouth]
    if fp.startswith("SW_PUSH"):
        return [cbin._box(name, at(x, y, 0.0018), (0.003, 0.003, 0.0018), np.array([cu, cv, n]), "black_matte_paint",
                          role="pcb-component"),
                cbin._lathe(f"{name}_cap", at(x, y, 0.0036), tuple(n), [(0.0, 0.0018), (0.0015, 0.0018), (0.0015, 0.0)],
                            "black-nylon")]
    return []
