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
import re

#: StockFamily of records_cabinet.h, in order; each family's eight property slots
FAMILIES = {
    "metal": ("yield_mpa", "tensile_mpa", "elongation_pct", "hardness_hb", "grain_size_um", "density_kg_m3", "youngs_gpa", "conductivity_w_m_k"),
    "wood": ("moisture_pct", "density_kg_m3", "rings_per_25mm", "youngs_long_gpa", "youngs_radial_gpa", "youngs_tangential_gpa", "shear_rt_gpa", "cutting_energy_j_m3"),
    "wafer": ("resistivity_ohm_cm", "thickness_um", "diameter_mm", "orientation_miller", "bow_um", "", "", ""),
    "filament": ("diameter_mm", "density_kg_m3", "tensile_mpa", "melt_c", "moisture_ppm", "bulk_youngs_gpa", "bulk_elongation_pct", "conductivity_w_m_k"),
    "wire": ("conductor_diameter_mm", "resistance_ohm_per_m", "tensile_mpa", "elongation_pct", "conductivity_pct_iacs", "copper_bulk_density_kg_m3", "copper_bulk_youngs_gpa", ""),
    "laminate": ("thickness_mm", "dielectric_constant", "loss_tangent", "glass_transition_c", "copper_oz", "density_kg_m3", "youngs_gpa", "conductivity_w_m_k"),
}
FAMILY_INDEX = {name: k for k, name in enumerate(FAMILIES)}

SUPPLIER = "Mill-Supply"
METAL_ELONGATION_SPREAD = .08


def _metal(key, label, form, composition, hardness_hb, grain_um, supplier=SUPPLIER):
    """A metal's certificate from milspec's record: yield, ultimate, elongation, density, modulus."""
    import milspec
    from material_physics import SUBSTANCES

    m = milspec.MATERIAL_BY_KEY[key]
    thermal = next(s.conductivity_w_m_k for s in SUBSTANCES.values() if s.milspec == key)
    return dict(key=key, form=form, supplier=supplier, descr=label[:31], family="metal", composition_spread=0.05,
                composition=composition,
                prop=(m.yield_pa / 1e6, m.ultimate_pa / 1e6, m.elongation * 100.0, hardness_hb, grain_um,
                      m.density_kg_m3, m.youngs_pa / 1e9, thermal),
                spread=(.06, .04, METAL_ELONGATION_SPREAD, .04, .15, .002, .01, 0.0))


def _copper(awg):
    """Stranded annealed copper of a gauge (cable_factory.AWG): its conductor's diameter and resistance per metre."""
    from cable_factory import AWG
    from material_physics import SUBSTANCES

    diameter_m, ohm_per_m, _ = AWG[awg]
    copper = SUBSTANCES["copper"]
    return dict(key=f"copper-awg{awg}", form="spool", supplier=SUPPLIER, descr=f"copper, stranded {awg} AWG",
                family="wire", composition_spread=0.05, composition=[("Cu", 0.0), ("O", .0003)],
                prop=(diameter_m * 1000.0, ohm_per_m, 220.0, 30.0, 100.0, copper.density_kg_m3, copper.youngs_pa / 1e9, 0),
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
    from material_physics import SUBSTANCES

    pine = wood_materials.KILN_DRY_PINE_STUD
    fr4 = em_materials.EM_MATERIALS["fr4"]
    copper, pp, laminate = (SUBSTANCES[key] for key in ("copper", "polypropylene", "fr4"))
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
             prop=(pine.moisture_content * 100.0, pine.density_kg_m3, 8.0, pine.youngs_l_pa / 1e9,
                   pine.youngs_r_pa / 1e9, pine.youngs_t_pa / 1e9, pine.shear_rt_pa / 1e9, pine.cutting_energy_j_m3),
             spread=(.10, .08, .20, .10, 0, 0, 0, 0)),
        dict(key="polypropylene", form="spool", supplier=SUPPLIER, descr="polypropylene", family="filament",
             composition_spread=0.002, composition=[("C", 0.0), ("H", .1437)],
             prop=(1.75, pp.density_kg_m3, 33.0, 165.0, 500.0, pp.youngs_pa / 1e9,
                   pp.elongation * 100., pp.conductivity_w_m_k), spread=(.01, .005, .06, .01, .3, 0, 0, 0)),
        dict(key="copper-awg26", form="spool", supplier=SUPPLIER, descr="tinned copper, stranded", family="wire",
             composition_spread=0.05, composition=[("Cu", 0.0), ("O", .0003), ("Sn", .01)],
             prop=(diameter_m * 1000.0, ohm_per_m, 220.0, 25.0, 100.0, copper.density_kg_m3, copper.youngs_pa / 1e9, 0),
             spread=(.005, .01, .05, .1, .01, 0, 0, 0)),
        *(_copper(awg) for awg in (22, 14, 12, 10, 8)),
        # M19 non-oriented silicon steel (ASTM A677 36F145, transformers.CORE_STEELS): a generator's stator and rotor
        # laminations, cut on the fiber laser
        dict(key="m19", form="sheet", supplier=SUPPLIER, descr="M19 electrical steel, 29 ga", family="metal",
             composition_spread=0.05, composition=[("Fe", 0.0), ("Si", .028), ("Al", .005), ("Mn", .002), ("C", .0003)],
             prop=(350.0, 470.0, 30.0, 150, 100, 7650.0, 200.0, 0.0), spread=(.06, .04, .08, .04, .15, .002, .01, 0.0)),
        # enamelled magnet wire (NEMA MW 35-C), a generator's windings: its copper's diameter and resistance
        dict(key="magnet-wire-awg18", form="spool", supplier=SUPPLIER, descr="magnet wire, 18 AWG, class H",
             family="wire", composition_spread=0.05, composition=[("Cu", 0.0), ("O", .0003)],
             prop=(1.024, 0.02095, 220.0, 30.0, 100.0, copper.density_kg_m3, copper.youngs_pa / 1e9, 0),
             spread=(.005, .01, .05, .1, .01, 0, 0, 0)),
        dict(key="silicon-p100", form="wafer", supplier=SUPPLIER, descr="silicon, p-type", family="wafer",
             composition_spread=0.1, composition=[("Si", 0.0), ("B", 1.5e-6), ("O", 1.0e-5)],
             prop=(10.0, 525.0, 100.0, 100.0, 15.0, 0, 0, 0), spread=(.2, .02, .001, 0.0, .3, 0, 0, 0)),
        dict(key="fr4", form="laminate", supplier=SUPPLIER, descr=fr4.label, family="laminate", composition_spread=0.05,
             composition=[("O", 0.0), ("Si", .23), ("C", .30), ("H", .03), ("Ca", .07), ("Al", .05)],
             prop=(1.6, fr4.relative_permittivity, fr4.loss_tangent, 130.0, 1.0, laminate.density_kg_m3,
                   laminate.youngs_pa / 1e9, laminate.conductivity_w_m_k), spread=(.03, .03, .1, .04, 0.0, 0, 0, 0)),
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
    # The lab cutter accepts the prepared 600 mm blank specified by lab_instrument.SHEET.
    # Price estimate scaled from the catalogue's 16 ga sheet by stock mass.
    "a36-blank-1.2x600": ("a36", "sheet", {"thickness": 0.0012, "width": 0.600, "length": 0.600},
                         "blank", 128.0 * (.0012 * .6 * .6) / (.00152 * 1.219 * 2.438), "paint stencil"),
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
    "fr4-blank-230x160": ("fr4", "laminate", {"thickness": 0.0016, "width": 0.230, "length": 0.160}, "blank",
                          3.1 * 230 / 100, "lot label"),
}


def _grade(material):
    return {"a36": "ASTM A36", "4130n": "AISI 4130 N", "6061t6": "6061-T6", "polypropylene": "PP", "copper-awg26": "AWG26 CU",
             **{f"copper-awg{g}": f"{g} AWG THHN CU" for g in (14, 12, 10, 8)}, "copper-awg22": "22 AWG CU",
             "m19": "M19 36F145", "magnet-wire-awg18": "18 AWG MW35-C",
             "silicon-p100": "P<100>", "fr4": "FR-4", None: "KD SPF #2"}[material]


# Native StockDimension order. Values are metres except mass_kg. Zero means no dimension of that kind.
DIMENSIONS = ("thickness", "width", "length", "leg_a", "leg_b", "side", "wall", "diameter", "mass_kg")


def form_record(form_key: str) -> dict:
    """The exact catalogue entry, including its purchase unit and marking method."""
    import wood_materials

    material, form, dimensions, unit, _, marking = FORMS[form_key]
    if not dimensions or any(k not in DIMENSIONS or v <= 0 for k, v in dimensions.items()):
        raise ValueError(f"Invalid stock dimensions for {form_key}")
    return dict(key=form_key, material=material or wood_materials.KILN_DRY_PINE_STUD.identity,
                form=form.replace(" ", "-"), dimensions=dict(dimensions), unit=unit,
                grade=_grade(material), marking=marking)


def mill_marks(form_key: str, heat: str) -> str:
    """The text the mill puts on a piece: grade, form, heat number and mill."""
    form = form_record(form_key)
    return f"{SUPPLIER.upper()} {form['grade']} {form['form'].replace('-', ' ').upper()} HT {heat}"


def _arrival(form_key, heat, batch, quantity, received, object_identity):
    form = form_record(form_key)
    return dict(material=form["material"], heat=heat, batch=batch, quantity=float(quantity), received=float(received),
                form=form_key, dimensions=form["dimensions"], unit=form["unit"], grade=form["grade"],
                marking=form["marking"], marks=mill_marks(form_key, heat), object=object_identity)


def stock_heat(order_id: str, form_key: str) -> str:
    """A delivery's heat token binds the original order and the complete catalogue form key."""
    if not re.fullmatch(r"[A-Za-z0-9_+-]+", order_id) or len(f"order-{order_id}") >= 24:
        raise ValueError("A stock delivery needs an order token that fits its batch")
    # The unit register's lot token allows 23 characters; the hash uses the exact form and order.
    return "H" + hashlib.sha256(f"{order_id}/{form_key}".encode()).hexdigest()[:22]


def deliver_stock_order(mail, order_id: str, lines: dict, *, received: float = 0.0, provenance=None):
    """Receive a raw stock order in the office mail: each line is a new heat (one delivery of one form is one heat,
    the lot token of everything made from it), every piece carrying the mill's marks. Returns the mail and the stock
    records of the delivery (as stock() gives them), for the records cabinet's intake."""
    from src.compiler.abstract_ui_tools import InventoryItem

    if not order_id or "/" in order_id or not lines:
        raise ValueError("A stock delivery needs an order number and at least one line")
    records = []
    for key, count in lines.items():
        if key not in FORMS:
            raise ValueError(f"{key}: the mill does not sell it")
        if type(count) is not int or count <= 0:
            raise ValueError(f"{key}: order a positive whole quantity")
        _, form, _, unit, _, _ = FORMS[key]
        heat = stock_heat(order_id, key)
        marks = mill_marks(key, heat)
        entity = f"{mail.identity}/deliveries/{order_id}/{key}"
        arrival = _arrival(key, heat, f"order-{order_id}", count, received, entity)
        origin_fields = ()
        if provenance is not None:
            origin = provenance["origin"]
            arrival.update(origin=dict(origin), supplier=provenance["supplier"],
                           tariff_class=provenance["tariff_class"], edition=provenance["edition"])
            origin_fields = (("origin_region", origin["region"]), ("origin_territory", origin["territory"]),
                             ("latitude_deg", origin["latitude_deg"]), ("longitude_deg", origin["longitude_deg"]),
                             ("supplier", provenance["supplier"]), ("tariff_class", provenance["tariff_class"]))
        mail = mail.add(InventoryItem(f"held:{entity}", entity, f"{unit} {form}, {key} [heat {heat}]",
                                      properties=(("catalogue_key", key), ("stock_form", key),
                                                  ("heat", heat), ("lot", heat), ("marks", marks),
                                                  ("unit", arrival["unit"]), ("grade", arrival["grade"]),
                                                  ("dimensions", tuple(arrival["dimensions"].items())), *origin_fields),
                                      quantity=count, maximum_stack=count))
        records.append(arrival)
    return mail, records


def stock_order_price(lines: dict) -> float:
    if not lines:
        raise ValueError("A stock order needs at least one line")
    for key, count in lines.items():
        if key not in FORMS or type(count) is not int or count <= 0:
            raise ValueError(f"{key}: order a positive whole quantity of a mill form")
    return sum(FORMS[key][4] * count for key, count in lines.items())


def arrival_mail(record: dict) -> bytes:
    """One office mail packet for the mill's existing stock-arrival duty."""
    import json

    quoted = lambda s: json.dumps(s, ensure_ascii=False)
    ticket = int(hashlib.sha256(record["heat"].encode()).hexdigest()[:15], 16)
    fields = (str(ticket), quoted(record["material"]), quoted(record["heat"]), quoted(record["batch"]),
              repr(float(record["quantity"])), repr(float(record["received"])),
              quoted(record["form"]), quoted(record["object"]))
    return " ".join(fields).encode("utf-8")


#: The form each starting heat was delivered as.
START_FORMS = {
    "chassis-sheet-1": "a36-blank-1.2x600", "steel-angle-1": "a36-angle-1.5x1.5x0.125", "iron-bar-1": "a36-flat-0.25x1",
    "aluminium-sheet-1": "6061-sheet-0.063", "kiln-dried-pine-1": "pine-stud-2x4x8",
    "polypropylene-spool-1": "pp-filament-1kg", "filament-spool-1": "pp-filament-1kg",
    "wire-spool-1": "copper-awg26-100m", "wire-awg14-1": "thhn-awg14-152m", "wire-awg12-1": "thhn-awg12-152m",
    "wire-awg10-1": "thhn-awg10-152m", "wire-awg8-1": "thhn-awg8-76m", "blank-wafer-1": "wafer-p100-100mm", "pcb-blank-1": "fr4-blank-230x160",
}


def stock() -> list[dict]:
    import wood_materials

    out = []
    for heat, material, batch, quantity, received in START:
        form = START_FORMS[heat]
        item = _arrival(form, heat, batch, quantity, received, f"stock/{form}/{heat}")
        if item["material"] != (material or wood_materials.KILN_DRY_PINE_STUD.identity):
            raise ValueError(f"Stock {heat} and form {form} disagree on material")
        out.append(item)
    return out


def unstocked_lots() -> list[str]:
    """Lots some product is made from that the house holds no stock record of (reported by the export)."""
    import manufacture

    manufacture.load_products()
    held = {heat for heat, *_ in START}
    return sorted({p.lot for p in manufacture.PRODUCTS.values() if p.source == "made"} - held)


def export(cabinet_part: str) -> dict:
    """The document's records: the cabinet, the mill's materials and the stock the house starts with."""
    import office_store

    held = materials()
    keys = {m["key"] for m in held}
    held_stock = stock()
    # A rebuilt house keeps the certificates of its paid deliveries. Older orders without receipt
    # records have no authoritative heat or exact received time and cannot be reconstructed.
    for order in office_store.load_orders():
        if order.get("kind") == "raw stock":
            held_stock.extend(order.get("stock_records", ()))
    heats = set()
    for item in held_stock:
        if item["material"] not in keys:
            raise ValueError(f"Stock {item['heat']} is of a material the mill does not know: {item['material']}")
        form = form_record(item["form"])
        if any(item[k] != form[k] for k in ("material", "dimensions", "unit", "grade", "marking")):
            raise ValueError(f"Stock {item['heat']} no longer agrees with its purchase form {item['form']}")
        if item["heat"] in heats:
            raise ValueError(f"Stock heat {item['heat']} appears twice")
        heats.add(item["heat"])
    return {"machine": "Records cabinet", "part": cabinet_part, "materials": held, "stock": held_stock,
            "forms": [form_record(key) for key in FORMS],
            "unstocked_lots": unstocked_lots()}
