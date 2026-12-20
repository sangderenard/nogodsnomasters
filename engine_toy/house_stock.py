"""The stock the house holds, as a records cabinet files it (nodus/module_library/source/tools/house/records_cabinet.h).

Every lot a fabricator makes things from (the `lot` of a manufactured product, manufacture.py) is stock the house holds:
a HEAT or LOT number (the lot token itself, so a query by lot answers the stock and every unit made from it), a
material, and a mill test certificate's fingerprint. The cabinet's mill makes the fingerprint from this table: the
material's nominal properties, strayed deterministically by the heat number (so each lot has its own), never random.

Where the repository already declares a material's properties they are READ, not copied: milspec (steels, aluminium:
yield, ultimate, elongation, density, modulus), woodshop (kiln-dried pine: moisture, density, modulus), em_materials (FR-4
permittivity and loss), cable_factory (AWG conductor size and resistance). The rest of a certificate (composition, hardness,
grain size, and the properties of a polymer, wafer or laminate the repository does not declare) is declared here, once, as
typical datasheet nominals, and is the owner's to correct. Engine castings (`engine-castings-1`) are not declared: cast
iron has no record in machine_materials, and nothing here is invented for it.

`export()` is what the house export writes (document["records"]); the Turing target writes it as the scene's
`map_stock_material` and `map_stock` lines for nodus/tools/house_build/build_records.cpp.
"""
from __future__ import annotations

import hashlib

#: StockFamily of records_cabinet.h, in order; each family's eight property slots
FAMILIES = {
    "metal": ("yield_mpa", "tensile_mpa", "elongation_pct", "hardness_hb", "grain_size_um", "density_kg_m3", "youngs_gpa", ""),
    "wood": ("moisture_pct", "density_kg_m3", "rings_per_25mm", "youngs_long_gpa", "", "", "", ""),
    "wafer": ("resistivity_ohm_cm", "thickness_um", "diameter_mm", "orientation_miller", "bow_um", "", "", ""),
    "filament": ("diameter_mm", "density_kg_m3", "tensile_mpa", "melt_c", "moisture_ppm", "", "", ""),
    "wire": ("conductor_diameter_mm", "resistance_ohm_per_m", "tensile_mpa", "elongation_pct", "conductivity_pct_iacs", "", "", ""),
    "laminate": ("thickness_mm", "dielectric_constant", "loss_tangent", "glass_transition_c", "copper_oz", "", "", ""),
}
FAMILY_INDEX = {name: k for k, name in enumerate(FAMILIES)}

SUPPLIER = "Mill-Supply"


def _metal(key, label, form, composition, hardness_hb, grain_um, supplier=SUPPLIER):
    """A metal's certificate from milspec's record: yield, ultimate, elongation, density, modulus."""
    import milspec

    m = milspec.MATERIAL_BY_KEY[key]
    return dict(key=key, form=form, supplier=supplier, descr=label[:31], family="metal", composition_spread=0.05,
                composition=composition,
                prop=(m.yield_pa / 1e6, m.ultimate_pa / 1e6, m.elongation * 100.0, hardness_hb, grain_um,
                      m.density_kg_m3, m.youngs_pa / 1e9, 0.0),
                spread=(.06, .04, .08, .04, .15, .002, .01, 0.0))


def _copper(awg):
    """Stranded annealed copper of a gauge (cable_factory.AWG): its conductor's diameter and resistance per metre."""
    from cable_factory import AWG

    diameter_m, ohm_per_m, _ = AWG[awg]
    return dict(key=f"copper-awg{awg}", form="spool", supplier=SUPPLIER, descr=f"copper, stranded {awg} AWG",
                family="wire", composition_spread=0.05, composition=[("Cu", 0.0), ("O", .0003)],
                prop=(diameter_m * 1000.0, ohm_per_m, 220.0, 30.0, 100.0, 0, 0, 0),
                spread=(.005, .01, .05, .1, .01, 0, 0, 0))


def materials() -> list[dict]:
    """Every material the house holds stock of, with its nominals and how far a heat may stray from them. Its key, form
    and supplier are the records cabinet's tokens (letters, digits, _ + -), as its mill table refuses anything else."""
    import re
    rows = _materials()
    for row in rows:
        for field in ("key", "form", "supplier"):
            if not re.fullmatch(r"[0-9A-Za-z_+-]+", row[field]):
                raise ValueError(f"stock material {row['key']!r}: its {field} {row[field]!r} is not a records token")
        if len(row["descr"]) >= 32 or len(row["composition"]) > 8:
            raise ValueError(f"stock material {row['key']!r} does not fit a mill certificate")
    return rows


def _materials() -> list[dict]:
    import em_materials
    import wood_materials
    from cable_factory import AWG

    pine = wood_materials.KILN_DRY_PINE_STUD
    fr4 = em_materials.EM_MATERIALS["fr4"]
    diameter_m, ohm_per_m, _ = AWG[26]          # a jumper's stranded hookup wire
    return [
        # A36 structural steel (ASTM A36): the chassis sheet, angle and bar
        _metal("a36", "A36 structural steel", "sheet",
               [("Fe", 0.0), ("C", .0026), ("Mn", .0090), ("Si", .0020), ("P", .0004), ("S", .0005), ("Cu", .0020)], 119, 20),
        # AISI 4130 normalized chromoly: round bar turned into shafts, spindles and boring bars
        _metal("4130n", "AISI 4130 chromoly, normalized", "round-bar",
               [("Fe", 0.0), ("C", .0030), ("Mn", .0050), ("Cr", .0095), ("Mo", .0020), ("Si", .0025)], 197, 25),
        # 6061-T6 aluminium: the cutter's sheet
        _metal("6061t6", "6061-T6 aluminium", "sheet",
               [("Al", 0.0), ("Mg", .0100), ("Si", .0060), ("Fe", .0040), ("Cu", .0028), ("Cr", .0020), ("Zn", .0010)], 95, 40),
        dict(key=pine.identity, form="stud", supplier=SUPPLIER, descr="pine", family="wood", composition_spread=0.02,
             composition=[("C", 0.0), ("O", .43), ("H", .06), ("N", .0005)],
             prop=(pine.moisture_content * 100.0, pine.density_kg_m3, 8.0, pine.youngs_l_pa / 1e9, 0, 0, 0, 0),
             spread=(.10, .08, .20, .10, 0, 0, 0, 0)),
        dict(key="polypropylene", form="spool", supplier=SUPPLIER, descr="polypropylene", family="filament",
             composition_spread=0.002, composition=[("C", 0.0), ("H", .1437)],
             prop=(1.75, 905.0, 33.0, 165.0, 500.0, 0, 0, 0), spread=(.01, .005, .06, .01, .3, 0, 0, 0)),
        dict(key="copper-awg26", form="spool", supplier=SUPPLIER, descr="tinned copper, stranded", family="wire",
             composition_spread=0.05, composition=[("Cu", 0.0), ("O", .0003), ("Sn", .01)],
             prop=(diameter_m * 1000.0, ohm_per_m, 220.0, 25.0, 100.0, 0, 0, 0), spread=(.005, .01, .05, .1, .01, 0, 0, 0)),
        *(_copper(awg) for awg in (22, 14, 12, 10, 8)),
        # M19 non-oriented silicon steel (ASTM A677 36F145, transformers.CORE_STEELS): a generator's stator and rotor
        # laminations, cut on the fiber laser
        dict(key="m19", form="sheet", supplier=SUPPLIER, descr="M19 electrical steel, 29 ga", family="metal",
             composition_spread=0.05, composition=[("Fe", 0.0), ("Si", .028), ("Al", .005), ("Mn", .002), ("C", .0003)],
             prop=(350.0, 470.0, 30.0, 150, 100, 7650.0, 200.0, 0.0), spread=(.06, .04, .08, .04, .15, .002, .01, 0.0)),
        # enamelled magnet wire (NEMA MW 35-C), a generator's windings: its copper's diameter and resistance
        dict(key="magnet-wire-awg18", form="spool", supplier=SUPPLIER, descr="magnet wire, 18 AWG, class H",
             family="wire", composition_spread=0.05, composition=[("Cu", 0.0), ("O", .0003)],
             prop=(1.024, 0.02095, 220.0, 30.0, 100.0, 0, 0, 0), spread=(.005, .01, .05, .1, .01, 0, 0, 0)),
        dict(key="silicon-p100", form="wafer", supplier=SUPPLIER, descr="silicon, p-type", family="wafer",
             composition_spread=0.1, composition=[("Si", 0.0), ("B", 1.5e-6), ("O", 1.0e-5)],
             prop=(10.0, 525.0, 100.0, 100.0, 15.0, 0, 0, 0), spread=(.2, .02, .001, 0.0, .3, 0, 0, 0)),
        dict(key="fr4", form="laminate", supplier=SUPPLIER, descr=fr4.label, family="laminate", composition_spread=0.05,
             composition=[("O", 0.0), ("Si", .23), ("C", .30), ("H", .03), ("Ca", .07), ("Al", .05)],
             prop=(1.6, fr4.relative_permittivity, fr4.loss_tangent, 130.0, 1.0, 0, 0, 0), spread=(.03, .03, .1, .04, 0.0, 0, 0, 0)),
    ]


#: (heat = the lot token of the products made from it, material, delivery batch, quantity, game time received)
START = (
    ("chassis-sheet-1", "a36", "delivery-1", 40.0, 0.0),
    ("steel-angle-1", "a36", "delivery-2", 24.0, 0.0),
    ("iron-bar-1", "a36", "delivery-3", 16.0, 0.0),
    ("aluminium-sheet-1", "6061t6", "delivery-1", 30.0, 0.0),
    ("kiln-dried-pine-1", None, "delivery-1", 60.0, 0.0),       # None: the woodshop's own pine record
    ("polypropylene-spool-1", "polypropylene", "delivery-1", 6.0, 0.0),
    ("filament-spool-1", "polypropylene", "delivery-2", 4.0, 0.0),
    ("wire-spool-1", "copper-awg26", "delivery-1", 12.0, 0.0),
    ("wire-awg14-1", "copper-awg14", "delivery-4", 2.0, 0.0),
    ("wire-awg12-1", "copper-awg12", "delivery-4", 4.0, 0.0),
    ("wire-awg10-1", "copper-awg10", "delivery-4", 2.0, 0.0),
    ("wire-awg8-1", "copper-awg8", "delivery-4", 2.0, 0.0),
    ("blank-wafer-1", "silicon-p100", "delivery-1", 25.0, 0.0),
    ("pcb-blank-1", "fr4", "delivery-1", 80.0, 0.0),
)


#: The raw stock catalogue: what the house can order from the mill, as the mill sells it. key -> (material key (None:
#: the woodshop's pine), the form, its dimensions in metres, the unit sold, the price of one unit in USD, what the mill
#: stencils on it). Prices are typical retail for one piece (December 2026, US steel service centre / lumber yard).
FORMS = {
    "a36-sheet-16ga":   ("a36", "sheet", {"thickness": 0.00152, "width": 1.219, "length": 2.438}, "sheet", 128.0, "paint stencil"),
    "a36-angle-1.5x1.5x0.125": ("a36", "angle", {"leg_a": 0.0381, "leg_b": 0.0381, "thickness": 0.00318, "length": 6.096},
                                "20 ft stick", 46.0, "paint stencil"),
    "a36-tube-1x1x14ga": ("a36", "square tube", {"side": 0.0254, "wall": 0.00190, "length": 6.096}, "20 ft stick", 58.0,
                          "paint stencil"),
    "a36-flat-0.25x1":  ("a36", "flat bar", {"thickness": 0.00635, "width": 0.0254, "length": 6.096}, "20 ft stick", 41.0,
                         "paint stencil"),
    "4130-round-2x12":  ("4130n", "round-bar", {"diameter": 0.0508, "length": 3.658}, "12 ft bar", 236.0,
                         "paint stencil"),
    "4130-round-1x12":  ("4130n", "round-bar", {"diameter": 0.0254, "length": 3.658}, "12 ft bar", 72.0,
                         "paint stencil"),
    "6061-plate-0.5x12": ("6061t6", "plate", {"thickness": 0.0127, "width": 0.3048, "length": 0.3048}, "plate", 64.0,
                          "ink-jet line marking"),
    "6061-sheet-0.063": ("6061t6", "sheet", {"thickness": 0.0016, "width": 1.219, "length": 2.438}, "sheet", 262.0,
                         "ink-jet line marking"),
    "pine-stud-2x4x8":  (None, "stud", {"thickness": 0.0381, "width": 0.0889, "length": 2.438}, "stud", 4.2, "grade stamp"),
    "pp-filament-1kg":  ("polypropylene", "spool", {"diameter": 0.00175, "mass_kg": 1.0}, "1 kg spool", 31.0, "spool label"),
    "copper-awg26-100m": ("copper-awg26", "spool", {"length": 100.0}, "100 m spool", 24.0, "spool label"),
    "copper-awg22-305m": ("copper-awg22", "spool", {"length": 305.0}, "1000 ft spool", 62.0, "spool label"),
    "thhn-awg14-152m":  ("copper-awg14", "spool", {"length": 152.0}, "500 ft spool", 74.0, "print legend"),
    "thhn-awg12-152m":  ("copper-awg12", "spool", {"length": 152.0}, "500 ft spool", 108.0, "print legend"),
    "thhn-awg10-152m":  ("copper-awg10", "spool", {"length": 152.0}, "500 ft spool", 172.0, "print legend"),
    "thhn-awg8-76m":    ("copper-awg8", "spool", {"length": 76.0}, "250 ft spool", 156.0, "print legend"),
    "m19-sheet-29ga":   ("m19", "sheet", {"thickness": 0.00036, "width": 0.914, "length": 1.829}, "sheet", 95.0,
                         "ink-jet line marking"),
    "magnet-wire-awg18-10lb": ("magnet-wire-awg18", "spool", {"length": 704.0, "mass_kg": 4.54}, "10 lb spool", 168.0,
                               "spool label"),
    "wafer-p100-100mm": ("silicon-p100", "wafer", {"diameter": 0.100, "thickness": 0.000525}, "wafer", 26.0,
                         "laser scribe"),
    "fr4-blank-100x160": ("fr4", "laminate", {"thickness": 0.0016, "width": 0.100, "length": 0.160}, "blank", 3.1,
                          "lot label"),
}


def mill_marks(form_key: str, heat: str) -> str:
    """What the mill puts on a piece of the heat, by its method: the grade, the heat number and the mill's name, as a
    paint stencil along a stick, an ink-jet line on a sheet, a grade stamp on a stud, a label on a spool or blank, or
    the laser scribe on a wafer's flat. The text is the mark; the record of the heat is the records cabinet's."""
    material, form, _, _, _, method = FORMS[form_key]
    grade = {"a36": "ASTM A36", "4130n": "AISI 4130 N", "6061t6": "6061-T6", "polypropylene": "PP", "copper-awg26": "AWG26 CU",
             **{f"copper-awg{g}": f"{g} AWG THHN CU" for g in (14, 12, 10, 8)}, "copper-awg22": "22 AWG CU",
             "m19": "M19 36F145", "magnet-wire-awg18": "18 AWG MW35-C",
             "silicon-p100": "P<100>", "fr4": "FR-4", None: "KD SPF #2"}[material]
    return f"{SUPPLIER.upper()} {grade} {form.replace('-', ' ').upper()} HT {heat}"


def deliver_stock_order(mail, order_id: str, lines: dict):
    """Receive a raw stock order in the office mail: each line is a new heat (one delivery of one form is one heat,
    the lot token of everything made from it), every piece carrying the mill's marks. Returns the mail and the stock
    records of the delivery (as stock() gives them), for the records cabinet's intake."""
    import manufacture
    import wood_materials
    from src.compiler.abstract_ui_tools import InventoryItem

    if not order_id or "/" in order_id or not lines:
        raise ValueError("A stock delivery needs an order number and at least one line")
    records = []
    for key, count in lines.items():
        if key not in FORMS:
            raise ValueError(f"{key}: the mill does not sell it")
        if type(count) is not int or count <= 0:
            raise ValueError(f"{key}: order a positive whole quantity")
        material, form, size, unit, _, _ = FORMS[key]
        # The heat number, short enough for a job's lot (23 characters): the order, the material and the form.
        code = {"a36": "a36", "4130n": "4130", "6061t6": "6061", "polypropylene": "pp", "copper-awg26": "cu26", "silicon-p100": "si",
                **{f"copper-awg{g}": f"cu{g}" for g in (22, 14, 12, 10, 8)}, "m19": "m19", "magnet-wire-awg18": "mw18",
                "fr4": "fr4", None: "pine"}[material]
        heat = manufacture.token(f"H{order_id}-{code}-{form}")
        if len(heat) > 23:
            raise ValueError(f"Heat {heat} is longer than a lot holds")
        marks = mill_marks(key, heat)
        entity = f"{mail.identity}/deliveries/{order_id}/{key}"
        mail = mail.add(InventoryItem(f"held:{entity}", entity, f"{unit} {form}, {key} [heat {heat}]",
                                      properties=(("stock_form", key), ("heat", heat), ("marks", marks)),
                                      quantity=count, maximum_stack=count))
        records.append(dict(material=material or wood_materials.KILN_DRY_PINE_STUD.identity, heat=heat,
                            batch=f"order-{order_id}", quantity=float(count), received=0.0, form=key, marks=marks))
    return mail, records


def stock_order_price(lines: dict) -> float:
    return sum(FORMS[key][4] * count for key, count in lines.items())


#: The form each starting heat was delivered as.
START_FORMS = {
    "chassis-sheet-1": "a36-sheet-16ga", "steel-angle-1": "a36-angle-1.5x1.5x0.125", "iron-bar-1": "a36-flat-0.25x1",
    "aluminium-sheet-1": "6061-sheet-0.063", "kiln-dried-pine-1": "pine-stud-2x4x8",
    "polypropylene-spool-1": "pp-filament-1kg", "filament-spool-1": "pp-filament-1kg",
    "wire-spool-1": "copper-awg26-100m", "wire-awg14-1": "thhn-awg14-152m", "wire-awg12-1": "thhn-awg12-152m",
    "wire-awg10-1": "thhn-awg10-152m", "wire-awg8-1": "thhn-awg8-76m", "blank-wafer-1": "wafer-p100-100mm", "pcb-blank-1": "fr4-blank-100x160",
}


def stock() -> list[dict]:
    import wood_materials

    out = []
    for heat, material, batch, quantity, received in START:
        form = START_FORMS[heat]
        out.append(dict(material=material or wood_materials.KILN_DRY_PINE_STUD.identity, heat=heat, batch=batch,
                        quantity=quantity, received=received, form=form, marks=mill_marks(form, heat)))
    return out


def unstocked_lots() -> list[str]:
    """Lots some product is made from that the house holds no stock record of (reported by the export)."""
    import manufacture

    manufacture.load_products()
    held = {heat for heat, *_ in START}
    return sorted({p.lot for p in manufacture.PRODUCTS.values() if p.source == "made"} - held)


def export(cabinet_part: str) -> dict:
    """The document's records: the cabinet, the mill's materials and the stock the house starts with."""
    held = materials()
    keys = {m["key"] for m in held}
    held_stock = stock()
    for item in held_stock:
        if item["material"] not in keys:
            raise ValueError(f"Stock {item['heat']} is of a material the mill does not know: {item['material']}")
    return {"machine": "Records cabinet", "part": cabinet_part, "materials": held, "stock": held_stock,
            "unstocked_lots": unstocked_lots()}
