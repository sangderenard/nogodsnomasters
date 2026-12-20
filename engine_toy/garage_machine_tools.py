"""The garage's machine tools (2026-12-19): a 5-axis trunnion machining centre and a toolroom lathe, in the garage's
front bay that came forward over the lab terrace. They turn and mill what the engine shop's engine-dedicated stations
do not: shafts, spindles, vise jaws, boring bars, brackets, and parts of the racks and machines to come.

Each machine's origin is its footprint's middle on the floor; its operator stands on -z.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin
from light_table_parts import _machine

AX = np.eye(3)


def _box(m, name, centre, half, material, **attrs):
    m.parts.append(cbin._box(f"{m.identity}.{name}", centre, half, AX, material, **attrs))


def cnc_5axis():
    """A 5-axis trunnion vertical machining centre, 2.3 x 2.0 m: the column and spindle head over a tilting cradle (A)
    carrying a rotary platter (C), a 30-tool carousel, the control pendant on its arm, sliding doors with polycarbonate
    windows, the chip conveyor and coolant tank. Needs a 240 V three-phase feed."""
    m = _machine("cnc-5axis", "5-axis machining centre",
                 "Trunnion VMC: X 630, Y 500, Z 500 mm; A -35..120 deg, C 360 deg; 8100 rpm, 30 tools.")
    _box(m, "base", (0, .40, .15), (1.0, .40, .80), "blackened_steel", role="machine-base")
    _box(m, "column", (0, 1.45, .62), (.35, .85, .28), "blackened_steel", role="column")
    _box(m, "spindle_head", (0, 1.62, .15), (.22, .25, .26), "cable-band-grey", role="spindle-head",
         cnc={"axes": "XYZAC", "travel_mm": [630, 500, 500], "a_deg": [-35, 120], "c_deg": 360,
              "spindle_rpm": 8100, "tools": 30, "input": "240 V three-phase", "rated_kw": 15.0})
    m.parts.append(cbin._lathe("cnc-5axis.spindle", (0, 1.37, .05), (0, -1, 0),
                               [(0, 0), (0, .06), (.10, .06), (.18, .025), (.18, 0)], "steel-plate", role="spindle"))
    for side in (-1, 1):
        _box(m, f"trunnion_{'l' if side < 0 else 'r'}", (side * .52, .98, -.10), (.08, .18, .22), "blackened_steel",
             role="trunnion-support")
    _box(m, "cradle", (0, .90, -.10), (.44, .08, .24), "cable-band-grey", role="tilt-cradle")
    m.parts.append(cbin._lathe("cnc-5axis.platter", (0, .98, -.10), (0, 1, 0),
                               [(0, 0), (0, .25), (.05, .25), (.05, 0)], "steel-plate", role="rotary-platter"))
    m.parts.append(cbin._lathe("cnc-5axis.tool_carousel", (-.78, 1.75, .45), (0, 1, 0),
                               [(0, 0), (0, .28), (.12, .28), (.12, 0)], "cable-band-grey", role="tool-changer"))
    # the enclosure: back and sides of sheet, a roof, and two sliding doors with windows on the operator's side
    _box(m, "enclosure_back", (0, 1.30, .98), (1.15, 1.30, .02), "cable-band-grey", role="enclosure")
    for side in (-1, 1):
        _box(m, f"enclosure_{'l' if side < 0 else 'r'}", (side * 1.13, 1.30, 0), (.02, 1.30, 1.0), "cable-band-grey",
             role="enclosure")
    _box(m, "enclosure_roof", (0, 2.58, 0), (1.15, .02, 1.0), "cable-band-grey", role="enclosure")
    for side in (-1, 1):
        x = side * .52
        _box(m, f"door_{'l' if side < 0 else 'r'}", (x, 1.30, -.98), (.50, 1.0, .02), "cable-band-grey",
             role="sliding-door")
        _box(m, f"window_{'l' if side < 0 else 'r'}", (x, 1.45, -1.005), (.32, .45, .006), "clear-polycarbonate",
             role="door-window")
    _box(m, "pendant_arm", (1.02, 1.65, -.90), (.03, .03, .12), "blackened_steel", role="pendant-arm")
    _box(m, "pendant", (1.02, 1.45, -1.06), (.22, .26, .05), "black_matte_paint", role="control-pendant")
    _box(m, "pendant_screen", (1.02, 1.55, -1.115), (.16, .10, .004), "crt-glass", role="screen")
    _box(m, "chip_conveyor", (1.30, .35, .10), (.16, .30, .70), "cable-band-grey", role="chip-conveyor")
    _box(m, "coolant_tank", (1.30, .12, -.70), (.16, .12, .22), "blackened_steel", role="coolant-tank",
         fluid={"litres": 200, "coolant": "semi-synthetic 7 %"})
    return m


def toolroom_lathe():
    """A 14 x 40 gear-head toolroom lathe on its stand, 2.0 m long: headstock and three-jaw chuck, the bed, the
    carriage with cross slide, compound and tool post, the tailstock, the lead screw and feed rod, the chip pan.
    Turns 356 mm over the bed and 1016 mm between centres on 240 V single phase."""
    m = _machine("toolroom-lathe", "Toolroom lathe", "14 x 40 gear head: 356 mm swing, 1016 mm centres, 70-2000 rpm.")
    for side in (-1, 1):
        _box(m, f"stand_{'l' if side < 0 else 'r'}", (side * .72, .40, 0), (.22, .40, .26), "cable-band-green",
             role="stand")
    _box(m, "chip_pan", (0, .82, 0), (1.0, .02, .30), "steel-plate", role="chip-pan")
    _box(m, "bed", (0, .96, .04), (.95, .12, .15), "blackened_steel", role="lathe-bed",
         lathe={"swing_mm": 356, "centres_mm": 1016, "spindle_rpm": [70, 2000], "input": "240 V single-phase",
                "rated_kw": 2.2})
    _box(m, "headstock", (-.74, 1.27, .04), (.22, .20, .20), "cable-band-green", role="headstock")
    m.parts.append(cbin._lathe("toolroom-lathe.chuck", (-.52, 1.27, .04), (1, 0, 0),
                               [(0, 0), (0, .10), (.09, .10), (.09, 0)], "steel-plate", role="chuck"))
    _box(m, "tailstock", (.72, 1.20, .04), (.12, .12, .10), "cable-band-green", role="tailstock")
    m.parts.append(cbin._lathe("toolroom-lathe.quill", (.60, 1.27, .04), (-1, 0, 0),
                               [(0, 0), (0, .025), (.08, .025), (.11, 0)], "steel-plate", role="quill"))
    _box(m, "apron", (0, 1.04, -.13), (.20, .12, .04), "cable-band-green", role="apron")
    _box(m, "cross_slide", (0, 1.11, .04), (.10, .03, .16), "blackened_steel", role="cross-slide")
    _box(m, "tool_post", (0, 1.19, .00), (.04, .05, .04), "steel-plate", role="tool-post")
    m.parts.append(cbin._tube("toolroom-lathe.lead_screw", [(-.55, .90, -.14), (.90, .90, -.14)], .011,
                              "steel-plate", role="lead-screw"))
    m.parts.append(cbin._tube("toolroom-lathe.feed_rod", [(-.55, .86, -.14), (.90, .86, -.14)], .009,
                              "steel-plate", role="feed-rod"))
    return m


DESIGNS = {"cnc-5axis": cnc_5axis, "toolroom-lathe": toolroom_lathe}
