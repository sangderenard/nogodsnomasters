"""What the planned generating sets take, and who makes each line (planned_machine.BillLine).

A line's makers are house fabricators (manufacture.FABRICATOR), `purchased` (bought finished: bearings, breakers,
batteries, hose), or one of plant_makers.DESIGNS: a maker the house must build first. The makers' own bills are here
too, made by the house's fabricators, so every line ends at a machine the house has.
"""
from __future__ import annotations

from planned_machine import BillLine as L

#: the 5.5 kW split-phase generator (power_room_parts.generator)
SMALL_GENERATOR = (
    L("engine/genset-420cc-ohv-single-5500w-split-phase", 1, ("engine-shop",), ("engine-castings-1",),
      "lathe, mill, hone, grinder and assembly stand (garage_engine_shop)"),
    L("lamination/stator-5k5", 120, ("cutter",), ("m19-sheet-29ga",), "stator laminations, fiber laser"),
    L("lamination/rotor-5k5", 120, ("cutter",), ("m19-sheet-29ga",), "rotor laminations, fiber laser"),
    L("winding/stator-5k5", 1, ("coil-winder",), ("magnet-wire-awg18-10lb",), "two-pole split-phase stator"),
    L("shaft/rotor-5k5", 1, ("lathe",), ("4130-round-2x12",), "turned on the lathe"),
    L("bearing/6205", 2, ("purchased",)),
    L("frame/tube-hoop", 2, ("cold-saw", "welder"), ("a36-tube-1x1x14ga",), "cut, bent on the builders' conduit bender, welded"),
    L("tank/fuel-25l", 1, ("cutter", "brake", "welder"), ("a36-sheet-16ga",), "cut on the laser, folded on the brake, seam welded"),
    L("panel/generator", 1, ("cutter", "brake"), ("a36-sheet-16ga",), "cut on the laser, folded on the brake"),
    L("breaker/push-30a", 1, ("purchased",)),
    L("receptacle/nema-5-20r", 2, ("purchased",)),
    L("receptacle/nema-l14-30r", 1, ("purchased",)),
    L("meter/hour", 1, ("purchased",)),
    L("battery/12v-18ah", 1, ("purchased",)),
    L("wheel/8in", 2, ("purchased",)),
    L("isolator/rubber-m8", 4, ("purchased",)),
    L("pcb/generator-engine-card", 1, ("etcher", "assembler", "programmer"), ("fr4-blank-100x160",), "etched, populated, its chip programmed"),
    L("cable/battery-cable", 2, ("winder",), ("thhn-awg8-76m",), "the heavy loadout"),
)

#: the CAT C18 500 kW three-phase set (cat_plant.py), on its installed exhaust, intake, brine and feeder
CAT_SET = (
    L("engine/cat-c18-industrial-diesel-500kw-three-phase", 1, ("heavy-engine-bay",), ("engine-castings-1",),
      "block, head and crank castings bought; bored on the line-boring bar, built up on the floor stand"),
    L("lamination/stator-500k", 2400, ("cutter",), ("m19-sheet-29ga",), "stator laminations, fiber laser"),
    L("lamination/rotor-500k", 2400, ("cutter",), ("m19-sheet-29ga",), "rotor laminations, fiber laser"),
    L("winding/stator-500k", 12, ("coil-winder",), ("magnet-wire-awg18-10lb",), "four-pole three-phase coils"),
    L("shaft/rotor-500k", 1, ("heavy-engine-bay",), ("a36-flat-0.25x1",), "turned between the bay's centres"),
    L("bearing/6322", 2, ("purchased",)),
    L("tank/day-1000l-double-wall", 1, ("cutter", "brake", "welder"), ("a36-sheet-16ga",), "cut, folded, welded, leak-tested"),
    L("skid/rail", 2, ("cold-saw", "welder"), ("a36-angle-1.5x1.5x0.125",), "cut and welded"),
    L("box/terminal", 1, ("cutter", "brake"), ("a36-sheet-16ga",), "cut and folded"),
    L("panel/plant-control", 1, ("cutter", "brake"), ("a36-sheet-16ga",), "cut and folded"),
    L("pcb/plant-engine-card", 1, ("etcher", "assembler", "programmer"), ("fr4-blank-100x160",), "etched, populated, its chip programmed"),
    L("hose/jacket-water-100mm", 2, ("purchased",)),
    L("isolator/spring-2t", 6, ("purchased",)),
    L("cable/high-current-lead", 6, ("winder",), ("thhn-awg10-152m",), "the heavy loadout: control and auxiliaries"),
)

#: the planned sites the house holds: site -> (label, the builder of the finished machine, its bill)
SITES = {
    "generator": ("5.5 kW split-phase generator", "power_room_parts.generator", SMALL_GENERATOR),
    "cat-plant": ("CAT C18 500 kW generating set", "cat_plant.cat_plant", CAT_SET),
}

#: the makers' own bills: what the house's fabricators make them from
MAKERS = {
    "welder": (
        L("cart/welder", 1, ("cutter", "brake"), ("a36-sheet-16ga",), "cut, folded and bolted: no welder needed"),
        L("case/welder", 1, ("cutter", "brake"), ("a36-sheet-16ga",), "cut and folded"),
        L("transformer/welding-250a", 1, ("purchased",), note="the power source's transformer and rectifier"),
        L("feeder/wire-drive", 1, ("purchased",)),
        L("pcb/welder-control", 1, ("etcher", "assembler", "programmer"), ("fr4-blank-100x160",)),
        L("cylinder/75ar-25co2-40l", 1, ("purchased",)),
        L("cable/high-current-lead", 2, ("winder",), ("thhn-awg8-76m",), "torch and earth leads"),
    ),
    "coil-winder": (
        L("bed/coil-winder", 1, ("cutter", "brake"), ("a36-sheet-16ga",), "cut and folded"),
        L("spindle/coil-winder", 1, ("lathe",), ("4130-round-1x12",), "turned on the lathe"),
        L("motor/spindle-400w", 1, ("purchased",)),
        L("traverse/linear-rail", 1, ("purchased",)),
        L("bracket/tensioner", 2, ("printer",), ("pp-filament-1kg",)),
        L("pcb/winder-counter", 1, ("etcher", "assembler", "programmer"), ("fr4-blank-100x160",)),
    ),
    "cold-saw": (
        L("base/cold-saw", 1, ("cutter", "brake"), ("a36-sheet-16ga",), "cut, folded and bolted"),
        L("head/cold-saw-275mm", 1, ("purchased",), note="the gearhead, motor and 275 mm HSS blade"),
        L("vise/cold-saw", 1, ("cnc",), ("a36-flat-0.25x1",), "milled"),
        L("stop/length", 1, ("printer",), ("pp-filament-1kg",)),
    ),
    "heavy-engine-bay": (
        L("stand/engine-floor", 1, ("cold-saw", "welder"), ("a36-tube-1x1x14ga",), "cut and welded"),
        L("gantry/3t", 1, ("cold-saw", "welder"), ("a36-tube-1x1x14ga",), "cut and welded; rated by proof load"),
        L("hoist/chain-3t", 1, ("purchased",)),
        L("bar/line-boring", 1, ("lathe", "engine-shop"), ("4130-round-2x12",), "turned, ground on the engine shop's grinder"),
        L("drive/boring", 1, ("purchased",)),
    ),
}
