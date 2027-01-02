"""Physical purchase forms and Fabricator stock for the Machine Sim object catalogue."""

import math

import numpy as np

import board_layout as pcb
import connector_bin as connectors
import fab_support
import house_stock
import stock
from cable_factory import AWG
from engine_mesh import build_engine_mesh_instances
from light_table_parts import _machine
from light_table_scene import Placement, compose
from material_physics import SUBSTANCES
from print_labels import decal
from room_parts import _box


PILE_LAYERS = 10


def _cylinder(name, axis, length, radius, material, at=(0., 0., 0.)):
    start, end = -.5 * length, .5 * length
    return connectors._lathe(name, at, axis, [(start, 0.), (start, radius), (end, radius), (end, 0.)],
                             material, role="raw-stock")


def _spool(form):
    d, material = form["dimensions"], form["material"]
    if material == "polypropylene":
        volume = d["mass_kg"] / SUBSTANCES["polypropylene"].density_kg_m3
        finish = "polypropylene-black"
    else:
        awg = int(material.split("awg")[-1])
        conductor, _, jacket_radius = AWG[awg]
        magnet = material.startswith("magnet-wire-")
        radius = conductor / 2 if magnet else jacket_radius
        volume = d["length"] * math.pi * radius ** 2
        finish = "copper" if magnet else "black-nylon"
    # Display reel proportions. The wound cross-section is sized by the stock's actual volume.
    width = .07
    core = .035
    outer = math.sqrt(core ** 2 + volume / (.8 * math.pi * width))
    flange = outer + .009
    return [_cylinder("reel.coil", (0., 1., 0.), width, outer, finish, (0., .004 + width/2, 0.)),
            _cylinder("reel.bottom", (0., 1., 0.), .004, flange, "polypropylene-black", (0., .002, 0.)),
            _cylinder("reel.top", (0., 1., 0.), .004, flange, "polypropylene-black", (0., width + .006, 0.))]


def mill_piece(form):
    """One piece of an authored mill form, with its exact section and length."""
    d, kind = form["dimensions"], form["form"]
    material = form["material"]
    finish = {"a36": "a36", "4130n": "steel-shaft", "6061t6": "aluminium", "m19": "steel-plate",
              "fr4": "fr4-laminate", "silicon-p100": "reference-gray"}.get(material, "pine-framing")
    if kind == "spool":
        return _spool(form)
    if kind == "wafer":
        return [_cylinder("wafer", (0., 1., 0.), d["thickness"], d["diameter"]/2, finish)]
    if kind == "round-bar":
        return [_cylinder("bar", (1., 0., 0.), d["length"], d["diameter"]/2, finish)]
    length = d["length"] / 2
    if kind == "angle":
        a, b, t = (d[k] for k in ("leg_a", "leg_b", "thickness"))
        return [_box("angle.flange", (-length, 0., 0.), (length, t, a), finish),
                _box("angle.web", (-length, t, 0.), (length, b, t), finish)]
    if kind == "square-tube":
        side, wall = d["side"], d["wall"]
        return [_box("tube.bottom", (-length, 0., 0.), (length, wall, side), finish),
                _box("tube.top", (-length, side-wall, 0.), (length, side, side), finish),
                _box("tube.left", (-length, wall, 0.), (length, side-wall, wall), finish),
                _box("tube.right", (-length, wall, side-wall), (length, side-wall, side), finish)]
    return [_box(kind, (-length, 0., -d["width"]/2), (length, d["thickness"], d["width"]/2), finish)]


def _fabricator_piece(item, footprint=None):
    if footprint:
        part = pcb.Component("part", footprint, at=(0., 0.))
        at = lambda x, y, z: np.array((.001*x, z, -.001*y))
        return pcb._part_mesh(part, item.key, at, *np.array(((1., 0., 0.), (0., 0., -1.), (0., 1., 0.))))
    if item.key in {"led-3mm", "screw", "programmable-blank"}:
        kind = "led" if item.key == "led-3mm" else item.key
        return fab_support._stock(kind, item.key, (0., .008, 0.), fab_support._rng(0))
    if item.key == "bnc-vertical":
        return connectors.bnc_pcb_jack(item.key, (0., 0., 0.), (0., 1., 0.), (1., 0., 0.))
    if item.key == "blank":
        return mill_piece(house_stock.form_record("fr4-blank-230x160"))
    if item.key == "fuse":
        return [_cylinder("fuse.glass", (1., 0., 0.), .014, .0025, "laminated-glass"),
                *(_cylinder(f"fuse.cap-{side}", (1., 0., 0.), .003, .0025, "nickel-plate",
                            (side*.0085, 0., 0.)) for side in (-1, 1))]
    # Bulk goods without an individually authored solid are delivered in a marked stock pack.
    half_w, height = (.057, .036) if item.held.startswith("etcher:") else (.034, .014)
    return [_box("stock-pack", (-half_w, 0., -.027), (half_w, height, .027), "polypropylene-black"),
            decal("stock-pack.label", item.key.upper(), (-half_w+.003, height+.0004, .003),
                  (1., 0., 0.), (0., 1., 0.), .003, "pad-white")]


def _pile(identity, label, parts, definition, layers=PILE_LAYERS):
    piece = _machine(identity, label, "One unit as supplied.")
    piece.parts = parts
    bounds = [part.vertices[:, 1] for part in build_engine_mesh_instances(piece.build_graph())]
    bottom = min(axis.min() for axis in bounds)
    height = max(axis.max() for axis in bounds) - bottom
    graph = compose([Placement(f"layer-{i}", piece, (0., i*height-bottom, 0.)) for i in range(layers)])
    graph["identity"] = identity
    graph["stock_pile"] = {"layers": layers, "unit": definition["unit"], "definition": definition}
    for node in graph["nodes"]:
        node["stock_layer"] = int(node["placement"].removeprefix("layer-"))
    return graph


def casting_stock():
    """Supplier crates for the existing engine-shop lot and the heavy engine bill."""
    from drivetrain_graph import build_drivetrain_graph
    from engines import get
    from garage_engine_shop import CASTING_LOT, CASTING_STOCK, ENGINE_SHOP_RECIPES
    from planned_bill import CAT_SET

    models = dict.fromkeys(ENGINE_SHOP_RECIPES, CASTING_STOCK)
    models.update({line.key.partition("/")[2]: int(line.count) for line in CAT_SET
                   if line.key.startswith("engine/") and CASTING_LOT in line.made_with})
    for model, count in models.items():
        engine = get(model)
        parts = build_engine_mesh_instances(build_drivetrain_graph(engine))
        bounds = [part.vertices for part in parts if part.name.startswith(("crankcase_", "block_", "head_casting_"))]
        size = np.max([v.max(axis=0) for v in bounds], axis=0) - np.min([v.min(axis=0) for v in bounds], axis=0)
        x, y, z = .5*size + .035
        identity, label = f"castings-{model}", f"{engine.label[:73]} casting stock"
        crate = [_box("crate", (-x, 0., -z), (x, 2*y, z), "pine-framing"),
                 _box("crate.runner-a", (-x, -.03, -z), (x, 0., -z+.04), "pine-framing"),
                 _box("crate.runner-b", (-x, -.03, z-.04), (x, 0., z), "pine-framing"),
                 decal("crate.stamp", "ENGINE CASTINGS", (-x+.01, 2*y+.0004, .5*z),
                       (1., 0., 0.), (0., 1., 0.), min(.016, x*.21), "laser")]
        definition = {"key": CASTING_LOT, "engine": model, "unit": "kit", "form": "supplier-crate"}
        yield identity, label, _pile(identity, label, crate, definition, count), "garage_engine_shop and planned_bill"


def stock_objects():
    for key in house_stock.FORMS:
        form = house_stock.form_record(key)
        identity, label = f"mill-{key}", f"{form['grade']} {key} stock pile"
        yield identity, label, _pile(identity, label, mill_piece(form), form), "house_stock.FORMS"
    yield from casting_stock()
    from woodshop_stock import BOARD_LENGTH_M, SECTIONS, lane
    from wood_materials import KILN_DRY_PINE_STUD

    for section, (thickness, width) in SECTIONS.items():
        if section == "2x4":
            continue  # The mill already sells the same dressed stud.
        key = lane(section)
        form = {"key": key, "material": KILN_DRY_PINE_STUD.identity, "unit": "board", "form": "stud",
                "dimensions": {"length": BOARD_LENGTH_M, "thickness": thickness, "width": width}}
        label = f"Kiln-dried {section} pine stock pile"
        yield key, label, _pile(key, label, mill_piece(form), form), "woodshop_stock.SECTIONS"

    # The footprint selection belongs to the stock's authored package, not to a Studio object roster.
    footprints = {
        "dip": tuple(pcb.dip(n) for n in (8, 14, 16, 20, 24, 28, 40)),
        "display": (pcb.digit_module(),), "resistor-axial": (pcb.axial(),), "capacitor-disc": (pcb.disc(),),
        "capacitor-radial": (pcb.radial(),), "switch-tact": (pcb.tact(),), "header-idc": (pcb.idc(16),),
        "header-idc-127-30": (pcb.mezzanine(30, pitch=1.27, female=False),),
        "mezz-header-8": (pcb.mezzanine(8, female=False),),
        "mezz-socket-8": (pcb.mezzanine(8),),
        "edge-socket-20": (pcb.edge_slot(20),), "crystal": (pcb.hc49(),), "rj45": (pcb.rj45(),),
    }
    for key, item in stock.catalogue_items().items():
        for footprint in footprints.get(key, (None,)):
            variant = f"-{len(footprint.pads)}" if key == "dip" else ""
            identity = f"fabricator-{key}{variant}"
            label = f"{'DIP' + variant if variant else item.what} stock pile"[:100]
            definition = {"key": key, "unit": "charge" if key in stock.ETCHER_SUPPLIES else "piece",
                          "package": footprint.name if footprint else None, "location": item.held}
            yield identity, label, _pile(identity, label, _fabricator_piece(item, footprint), definition), "stock.catalogue_items"
