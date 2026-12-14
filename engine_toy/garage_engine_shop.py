"""The garage stations for machining and assembling the Engine Sim single."""

import connector_bin as cbin
from engine_bay import bay_part
from light_table_parts import _machine
from power_room_parts import GENERATOR_ENGINE
from room_parts import _box


def garage_engine_shop(width):
    shop = _machine("engine-shop", "Engine machine shop", "Garage tools for making an Engine Sim engine.")
    x = width - .46
    mill_x, mill_z = width*.63, -3.03

    def box(name, center, half, material, **attributes):
        low = tuple(value - extent for value, extent in zip(center, half))
        high = tuple(value + extent for value, extent in zip(center, half))
        shop.parts.append(_box(f"engine-shop.{name}", low, high, material, **attributes))

    def station(key, title, z, half_z, requires, produces, *, bench_x=None):
        center = x if bench_x is None else bench_x
        half_x = .34 if bench_x is None else .43 if key == "mill" else .61
        box(f"{key}.cabinet", (center, .43, z), (half_x, .43, half_z), "aluminium")
        box(f"{key}.bed", (center, .89, z), (half_x+.02, .035, half_z+.03), "blackened_steel")
        normal = (-1., 0., 0.) if bench_x is None else (0., 0., 1.)
        at = (center-.356, .72, z) if bench_x is None else (center, .72, z+half_z+.016)
        half = (.014, .10, .17) if bench_x is None else (.17, .10, .014)
        box(f"{key}.controls", at, half, "blackened_steel", engine_shop_station={
            "id": key, "label": title, "normal": normal, "half": half,
            "requires": requires, "produces": produces, "engine": GENERATOR_ENGINE,
        })

    station("lathe", "Engine lathe", -2.90, .53, (), ("Turned crankshaft", "Finished pistons"))
    station("mill", "Block and head mill", mill_z, .37, (), ("Decked block and head",), bench_x=mill_x)
    station("hone", "Cylinder boring and honing machine", 1.88, .37,
            ("Decked block and head",), ("Finished cylinder block and head",))
    station("grinder", "Crankshaft grinder and balancer", 3.01, .55,
            ("Turned crankshaft",), ("Finished crankshaft",))
    station("assembly", "Engine assembly stand", -2.86, .32,
            ("Finished cylinder block and head", "Finished crankshaft", "Finished pistons"),
            ("Assembled engine",), bench_x=1.10)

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
    bay = bay_part("engine-shop.assembled_engine", GENERATOR_ENGINE, (1.10, 1.13, -2.86))
    bay.attributes["engine_shop_output"] = "Assembled engine"
    shop.parts.append(bay)
    return shop
