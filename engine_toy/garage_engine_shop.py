"""The garage stations and work orders for machining Engine Sim engines."""

import connector_bin as cbin
from engine_bay import bay_part
from light_table_parts import _machine
from power_room_parts import GENERATOR_ENGINE
from print_labels import decal
from room_parts import _box

TRIMMER_ENGINE = "25cc-two-stroke-trimmer"

ENGINE_SHOP_RECIPES = {
    GENERATOR_ENGINE: ("420 cc OHV generator engine", "Assembled engine"),
    TRIMMER_ENGINE: ("25.4 cc two-stroke trimmer engine", "Assembled two-stroke engine"),
}


def garage_engine_shop(width):
    shop = _machine("engine-shop", "Engine machine shop", "Garage tools for making an Engine Sim engine.")
    x = width - .46
    mill_x, mill_z = width*.63, -3.03

    def box(name, center, half, material, **attributes):
        low = tuple(value - extent for value, extent in zip(center, half))
        high = tuple(value + extent for value, extent in zip(center, half))
        shop.parts.append(_box(f"engine-shop.{name}", low, high, material, **attributes))

    def station(key, title, z, half_z, generator_work, trimmer_work, *, bench_x=None):
        center = x if bench_x is None else bench_x
        half_x = .34 if bench_x is None else .43 if key == "mill" else .61
        box(f"{key}.cabinet", (center, .43, z), (half_x, .43, half_z), "aluminium")
        box(f"{key}.bed", (center, .89, z), (half_x+.02, .035, half_z+.03), "blackened_steel")
        normal = (-1., 0., 0.) if bench_x is None else (0., 0., 1.)
        at = (center-.356, .72, z) if bench_x is None else (center, .72, z+half_z+.016)
        half = (.014, .10, .17) if bench_x is None else (.17, .10, .014)
        box(f"{key}.controls", at, half, "blackened_steel", engine_shop_station={
            "id": key, "label": title, "normal": normal, "half": half,
            "work": {engine: {"requires": requires, "produces": produces}
                     for engine, (requires, produces) in zip(ENGINE_SHOP_RECIPES, (generator_work, trimmer_work), strict=True)},
        })

    station("lathe", "Engine lathe", -2.90, .53,
            ((), ("Turned crankshaft", "Finished pistons")),
            ((), ("Turned trimmer crank", "Finished trimmer piston")))
    station("mill", "Block and head mill", mill_z, .37,
            ((), ("Decked block and head",)),
            ((), ("Decked trimmer cylinder and crankcase",)), bench_x=mill_x)
    station("hone", "Cylinder boring and honing machine", 1.88, .37,
            (("Decked block and head",), ("Finished cylinder block and head",)),
            (("Decked trimmer cylinder and crankcase",), ("Finished trimmer cylinder",)))
    station("grinder", "Crankshaft grinder and balancer", 3.01, .55,
            (("Turned crankshaft",), ("Finished crankshaft",)),
            (("Turned trimmer crank",), ("Balanced trimmer crank",)))
    station("assembly", "Engine assembly stand", -2.86, .32,
            (("Finished cylinder block and head", "Finished crankshaft", "Finished pistons"),
             (ENGINE_SHOP_RECIPES[GENERATOR_ENGINE][1],)),
            (("Finished trimmer cylinder", "Balanced trimmer crank", "Finished trimmer piston"),
             (ENGINE_SHOP_RECIPES[TRIMMER_ENGINE][1],)), bench_x=1.10)
    selector = (1.42, .72, -2.522)
    selector_half = (.105, .047, .014)
    box("assembly.recipe", selector, selector_half, "blackened_steel", engine_shop_station={
        "id": "recipe", "label": "Select engine recipe", "normal": (0., 0., 1.), "half": selector_half,
        "work": {},
    })
    shop.parts.append(decal("engine-shop.assembly.recipe.legend", "RECIPE",
                            (selector[0], selector[1], selector[2]+selector_half[2]), (1, 0, 0), (0, 0, 1),
                            .021, "pad-white"))

    box("lathe.headstock", (x, 1.10, -3.21), (.25, .18, .18), "blackened_steel")
    box("lathe.tailstock", (x, 1.05, -2.53), (.16, .10, .12), "steel-plate")
    shop.parts.append(cbin._lathe("engine-shop.lathe.chuck", (x, 1.14, -3.03), (0, 0, 1),
                                 [(0., .095), (.07, .095)], "steel-plate", role="machining-chuck"))
    box("mill.column", (mill_x, 1.36, mill_z-.19), (.20, .43, .115), "aluminium")
    box("mill.head", (mill_x, 1.57, mill_z-.015), (.115, .13, .235), "blackened_steel")
    shop.parts.append(cbin._lathe("engine-shop.mill.spindle", (mill_x, 1.43, mill_z+.15), (0, -1, 0),
                                 [(0., .044), (.13, .027)], "steel-plate", role="machining-spindle"))
    box("hone.column", (x+.18, 1.34, 1.88), (.12, .42, .22), "aluminium")
    box("hone.head", (x, 1.55, 1.88), (.23, .11, .13), "blackened_steel")
    shop.parts.append(cbin._lathe("engine-shop.hone.arbor", (x-.15, 1.44, 1.88), (0, -1, 0),
                                 [(0., .036), (.26, .036)], "steel-plate", role="machining-arbor"))
    box("grinder.guard", (x+.12, 1.15, 3.01), (.19, .19, .12), "blackened_steel")
    shop.parts.append(cbin._lathe("engine-shop.grinder.wheel", (x-.02, 1.14, 3.01), (1, 0, 0),
                                 [(0., .115), (.05, .115)], "steel-plate", role="grinding-wheel"))
    for side in (-1, 1):
        box(f"assembly.stand_{side}", (1.10+side*.18, 1., -2.86), (.04, .11, .11), "steel-plate")
    for order, (engine, (label, output)) in enumerate(ENGINE_SHOP_RECIPES.items()):
        bay = bay_part(f"engine-shop.assembled.{engine}", engine, (1.10, 1.13, -2.86))
        bay.attributes.update(engine_shop_output=output, engine_shop_recipe=label, engine_shop_order=order)
        shop.parts.append(bay)
    return shop

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# every engine the shop's assembly stand can build, and the shop itself
for _engine in ENGINE_SHOP_RECIPES:
    manufacture.declare(f"engine/{_engine}", make="Studio", model=_engine, version="1", lot="engine-castings-1",
                        batch="0", made_by=manufacture.FABRICATOR["engine-shop"])
manufacture.declare("machine/engine-shop", make="Studio", model="engine-shop", version="1", lot="chassis-sheet-1",
                    batch="0", classes=("engine-shop",), made_by=manufacture.FABRICATOR["assembler"])

# the shop's own times (declared: the machines hold no timing of their own) and its raw stock: a station's work on an
# engine takes the seconds below and the lathe and mill each draw a casting's worth of raw stock; a delivery is two engines'
STATION_SECONDS = {"lathe": 2400.0, "mill": 1800.0, "hone": 1500.0, "grinder": 1200.0, "assembly": 3600.0}
STATION_RAW = {"lathe": 1.0, "mill": 1.0}
#: the trimmer's work is the generator's scaled by displacement (25.4 cc to 420 cc)
ENGINE_WORK_SCALE = {GENERATOR_ENGINE: 1.0, TRIMMER_ENGINE: 25.4 / 420.0}
for _engine in ENGINE_SHOP_RECIPES:
    for _station, _seconds in STATION_SECONDS.items():
        manufacture.declare_recipe("engine-shop", f"{_station}:{_engine}", seconds=_seconds * ENGINE_WORK_SCALE[_engine],
                                   requires=(("engine-castings-1", STATION_RAW[_station]),) if _station in STATION_RAW else ())
manufacture.declare_stock("engine-shop", "engine-castings-1", 4.0)
