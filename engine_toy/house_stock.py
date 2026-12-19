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


def materials() -> list[dict]:
    """Every material the house holds stock of, with its nominals and how far a heat may stray from them."""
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
    ("blank-wafer-1", "silicon-p100", "delivery-1", 25.0, 0.0),
    ("pcb-blank-1", "fr4", "delivery-1", 80.0, 0.0),
)


def stock() -> list[dict]:
    import wood_materials

    out = []
    for heat, material, batch, quantity, received in START:
        out.append(dict(material=material or wood_materials.KILN_DRY_PINE_STUD.identity, heat=heat, batch=batch,
                        quantity=quantity, received=received))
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
