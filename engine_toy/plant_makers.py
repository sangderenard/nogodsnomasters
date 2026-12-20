"""The makers a generating set needs that the house does not hold yet, as designs to build (2026-12-19): a MIG welder
on its cart (tanks, skids and frames), a cold saw (tube, angle and bar to length), a coil winder (an alternator's stator windings) and a heavy engine bay (an
engine too big for the garage engine shop's benchtop stations: a floor stand, a gantry hoist and a line-boring bar).

Each is a machine like any other: built from stock by the house's fabricators, then placed, and only then a maker a
planned machine's bill (planned_bill.py) can name as made in the house.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin
from light_table_parts import _machine

AX = np.eye(3)


def _box(m, name, centre, half, material, **attrs):
    m.parts.append(cbin._box(f"{m.identity}.{name}", centre, half, AX, material, **attrs))


def welder():
    """A 250 A MIG welder on its cart: the power source, the wire feeder on top, the shielding gas cylinder chained
    at the back, the torch on its hanger, the earth clamp. Welds steel sheet, tube and angle to 10 mm."""
    m = _machine("welder", "MIG welder", "A 250 A MIG welder on its cart: steel to 10 mm, 75/25 argon-CO2 shielding.")
    _box(m, "cart", (0, .25, 0), (.30, .02, .45), "black_matte_paint", role="structure")
    for side in (-1, 1):
        m.parts.append(cbin._lathe(f"welder.wheel_{'l' if side < 0 else 'r'}", (side * .30, .10, -.35), (1, 0, 0),
                                   [(0, 0), (0, .10), (.05, .10), (.05, 0)], "polypropylene-black"))
    _box(m, "power_source", (0, .55, .05), (.22, .28, .32), "cable-band-blue", role="welding-power-source",
         welding={"process": "GMAW", "amps_max": 250, "duty_pct_at_max": 40, "input_v": 240})
    _box(m, "wire_feeder", (0, .92, .05), (.18, .09, .26), "cable-band-blue", role="wire-feeder",
         feed={"wire": "ER70S-6", "diameter_mm": .9})
    m.parts.append(cbin._lathe("welder.gas_cylinder", (0, .27, -.40), (0, 1, 0),
                               [(0, 0), (0, .11), (1.25, .11), (1.40, .04), (1.40, 0)], "cable-band-grey",
                               role="gas-cylinder", gas={"mix": "75Ar/25CO2", "litres": 40}))
    m.parts.append(cbin._tube("welder.torch_lead", [(.20, .90, .20), (.35, .80, .40), (.35, .40, .55)], .012,
                              "black-nylon", role="torch-lead"))
    _box(m, "earth_clamp", (-.25, .40, .40), (.03, .02, .06), "brass", role="earth-clamp")
    return m


def coil_winder():
    """A bench coil winder: a headstock spindle turning the stator's winding form, a traverse guide laying magnet
    wire from a tensioned spool, a turn counter. Winds a generator head's stator coils up to 600 mm across."""
    m = _machine("coil-winder", "Coil winder", "Bench coil winder: spindle, traverse, tensioner and turn counter.")
    _box(m, "bed", (0, .05, 0), (.60, .05, .25), "steel-plate", role="structure")
    _box(m, "headstock", (-.48, .30, 0), (.10, .20, .14), "black_matte_paint", role="winding-headstock",
         spindle={"max_form_mm": 600, "rpm_max": 600})
    m.parts.append(cbin._lathe("coil-winder.spindle", (-.38, .32, 0), (1, 0, 0),
                               [(0, 0), (0, .03), (.70, .03), (.70, 0)], "steel-plate", role="winding-spindle"))
    _box(m, "tailstock", (.48, .25, 0), (.06, .15, .10), "black_matte_paint", role="tailstock")
    _box(m, "traverse", (0, .55, -.18), (.45, .03, .03), "aluminium", role="wire-traverse")
    m.parts.append(cbin._lathe("coil-winder.supply_spool", (0, .30, -.45), (1, 0, 0),
                               [(0, 0), (0, .12), (.15, .12), (.15, 0)], "copper", role="spool",
                               spool={"wire": "magnet-wire-awg18"}))
    _box(m, "tensioner", (0, .48, -.40), (.05, .06, .03), "black_matte_paint", role="wire-tensioner")
    _box(m, "counter", (-.48, .55, .12), (.06, .03, .02), "black_matte_paint", role="readout",
         readout={"column": "turns", "format": "{:05d}"})
    return m


def cold_saw():
    """A 275 mm cold saw on its stand: cuts tube, angle and bar stock to length square, the vise holding the stick,
    the length stop on its rail. Stick stock (house_stock.FORMS) is cut here before it is welded or drilled."""
    m = _machine("cold-saw", "Cold saw", "275 mm cold saw: steel tube, angle and bar cut square to a length stop.")
    _box(m, "base", (0, .40, 0), (.35, .40, .30), "cable-band-grey", role="structure")
    _box(m, "vise", (0, .86, 0), (.12, .06, .10), "steel-plate", role="vise")
    _box(m, "head", (.05, 1.05, -.05), (.18, .12, .12), "cable-band-orange", role="saw-head",
         blade={"diameter_mm": 275, "teeth": 120, "rpm": (37, 74)})
    m.parts.append(cbin._lathe("cold-saw.blade", (.05, 1.00, .07), (0, 0, 1),
                               [(0, 0), (0, .1375), (.002, .1375), (.002, 0)], "steel-plate", role="saw-blade"))
    _box(m, "stop_rail", (.80, .86, 0), (.45, .015, .02), "aluminium", role="length-stop")
    return m


def heavy_engine_bay(*, height=2.60, crank_y=.95, rail_top=.42):
    """An engine built in place, where it will run: too big for the garage engine shop and too heavy to carry down a
    plant stair whole. A gantry hoist straddling the set's skid under the room's ceiling (`height`), block cradles
    on the skid rails (`rail_top`), and a portable line-boring bar on the crank axis (`crank_y`) for the block's main
    and cam bores, set up on the block itself. Its origin is the crank's middle on the floor."""
    m = _machine("heavy-engine-bay", "Heavy engine bay",
                 "Built in place: 3 t gantry hoist over the skid, block cradles on its rails, line-boring bar.")
    block_bottom = crank_y - .47
    for side in (-1, 1):
        _box(m, f"cradle_{'l' if side < 0 else 'r'}", (side * .70, .5 * (rail_top + block_bottom), 0),
             (.10, .5 * (block_bottom - rail_top), .40), "cable-band-red", role="engine-cradle", rated_kg=2500)
    beam = height - .10
    for side in (-1, 1):
        m.parts.append(cbin._tube(f"heavy-engine-bay.gantry_leg_{'l' if side < 0 else 'r'}",
                                  [(side * 1.45, 0, -1.0), (side * 1.45, beam, 0), (side * 1.45, 0, 1.0)], .05,
                                  "cable-band-yellow", role="gantry-leg"))
    m.parts.append(cbin._tube("heavy-engine-bay.gantry_beam", [(-1.50, beam, 0), (1.50, beam, 0)], .08,
                              "cable-band-yellow", role="gantry-beam", rated_kg=3000))
    _box(m, "chain_hoist", (0, beam - .20, 0), (.10, .12, .10), "black_matte_paint", role="chain-hoist", rated_kg=3000)
    m.parts.append(cbin._lathe("heavy-engine-bay.boring_bar", (-.95, crank_y, 0), (1, 0, 0),
                               [(0, 0), (0, .025), (1.90, .025), (1.90, 0)], "steel-plate", role="line-boring-bar",
                               boring={"bore_mm": (60, 160), "length_m": 1.9}))
    _box(m, "boring_drive", (-1.05, crank_y, 0), (.10, .10, .10), "black_matte_paint", role="boring-drive")
    return m


DESIGNS = {"welder": welder, "coil-winder": coil_winder, "cold-saw": cold_saw, "heavy-engine-bay": heavy_engine_bay}
