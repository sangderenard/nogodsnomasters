"""Manufactured parts carry their full accounting in their identity.

Real unit traceability (GS1 / UDI) has two halves. The DEVICE identifier says what the thing is: its make, model and
version. The PRODUCTION identifier says which one it is: the lot of stock it was made from, the batch (the run) that
made it, its serial, when it was made. A part the game can manufacture, or a part bought in, is named by both.

    make     who made it: a vendor, or the house's own fabricator that makes it (``made_by`` names that machine)
    model    the product's catalogue name
    version  the design's revision (a printed part's PARTS revision, a chip's source revision, a board's key)
    lot      the stock it was made FROM (sheet, filament spool, wafer, wire spool, lumber): traces the material
    batch    the job that made it (one fabricator job making several pieces): traces the run
    serial   unique per piece, house-wide, never reused: the serial IS the id
    made     game time it was made;  made_by  the machine that made it;  order  the order that asked

The identity grammar keeps the house's one-segment-per-object nesting (place/object/maker.part): the object's last
segment gains ``@<make>:<model>:<version>:L<lot>:B<batch>:SN<serial>``, e.g.
``office/desk_chair@Studio:desk-chair:2:L3:B12:SN147/desk-chair.frame``. The unit string holds no "/" and no ".", so
the place nesting and ``object_address`` (turing/src/compiler/machine_studio_property_target.py) read the segment as
the object they always did; the object's class (its maker) is read without the unit.

A product is declared once, beside its definition, with ``declare``; ``classes`` are the house's object classes (the
makers ``object_address`` names) that are units of it as installed. ``assign`` stamps every installed unit.
"""
from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field

MARK = "@"
_BAD = re.compile(r"[^A-Za-z0-9_+\-]+")


def token(text) -> str:
    """A name as one grammar field: runs of anything but letters, digits, '_', '+', '-' become one '-'."""
    out = _BAD.sub("-", str(text).strip()).strip("-")
    if not out:
        raise ValueError(f"A unit field cannot be empty: {text!r}")
    return out


@dataclass(frozen=True)
class Unit:
    make: str
    model: str
    version: str
    lot: str
    batch: str
    serial: int
    made: float = 0.0
    made_by: str = ""
    order: str = ""

    def __post_init__(self):
        for name in ("make", "model", "version", "lot", "batch"):
            value = getattr(self, name)
            if not isinstance(value, str) or token(value) != value:
                raise ValueError(f"Unit field {name}={value!r} is not a normalised token")
        if isinstance(self.serial, bool) or not isinstance(self.serial, int) or self.serial < 1:
            raise ValueError(f"A unit's serial is a positive integer: {self.serial!r}")

    def code(self) -> str:
        return f"{self.make}:{self.model}:{self.version}:L{self.lot}:B{self.batch}:SN{self.serial}"

    def record(self, obj: str) -> dict:
        """The unit as the export writes it: its object (the path with this unit's segment) and every field."""
        return {"object": obj, "make": self.make, "model": self.model, "version": self.version, "lot": self.lot,
                "batch": self.batch, "serial": self.serial, "made": float(self.made), "made_by": self.made_by,
                "order": self.order}


def parse_code(text: str) -> Unit:
    """The inverse of ``Unit.code``; refuses anything but exactly the six fields in order."""
    parts = text.split(":")
    if len(parts) != 6 or any(not part for part in parts):
        raise ValueError(f"Not a unit code: {text!r}")
    make, model, version, lot, batch, serial = parts
    if not lot.startswith("L") or not batch.startswith("B") or not serial.startswith("SN"):
        raise ValueError(f"Not a unit code: {text!r}")
    if not serial[2:].isascii() or not serial[2:].isdigit() or serial[2:] != str(int(serial[2:])):
        raise ValueError(f"Not a unit serial: {text!r}")
    return Unit(make, model, version, lot[1:], batch[1:], int(serial[2:]))


def with_unit(segment: str, unit: Unit) -> str:
    """A path segment carrying its unit. The segment is a name, not already a unit's."""
    if MARK in segment or "/" in segment:
        raise ValueError(f"Not a plain segment: {segment!r}")
    return segment + MARK + unit.code()


def split_segment(segment: str) -> tuple[str, Unit | None]:
    name, mark, code = segment.partition(MARK)
    if not mark:
        return segment, None
    if not name:
        raise ValueError(f"A unit segment names no object: {segment!r}")
    return name, parse_code(code)


def strip_units(path: str) -> str:
    """The path as it was before any unit was stamped on it."""
    return "/".join(split_segment(segment)[0] for segment in path.split("/"))


def units_of(path: str) -> list[Unit]:
    return [unit for _, unit in map(split_segment, path.split("/")) if unit]


# ------------------------------------------------------------------------------------------------ the serial book
class SerialBook:
    """The house's serials: one counter, a number is issued once and never again."""

    def __init__(self, first: int = 1):
        if first < 1:
            raise ValueError("Serials start at 1")
        self.next = first
        self.used: set[int] = set()

    def issue(self) -> int:
        while self.next in self.used:
            self.next += 1
        serial, self.next = self.next, self.next + 1
        self.used.add(serial)
        return serial

    def take(self, serial: int) -> int:
        """Record a serial somebody else issued (a saved game's); refused if it was issued already."""
        if serial in self.used:
            raise ValueError(f"Serial {serial} is already issued")
        self.used.add(serial)
        return serial


# ------------------------------------------------------------------------------------------------ the products
@dataclass(frozen=True)
class Product:
    key: str
    make: str
    model: str
    version: str
    lot: str
    batch: str
    classes: tuple[str, ...] = ()      # object classes (fnmatch) that are units of it as installed
    objects: tuple[str, ...] = ()      # when given, only objects whose last path segment matches (fnmatch)
    source: str = "made"                # "made": the house's own fabricator; "purchased": a vendor's
    made_by: str = ""                   # the machine identity that made the as-installed units
    order: str = "as-built"             # the order document that asked for them
    revision: str = ""                  # the design's own revision key, where it has one longer than ``version``

    def __post_init__(self):
        for name in ("make", "model", "version", "lot", "batch"):
            if name == "model" and self.model == CLASS_MODEL:
                continue
            if token(getattr(self, name)) != getattr(self, name):
                raise ValueError(f"Product {self.key} field {name}={getattr(self, name)!r} is not a normalised token")
        if self.source not in ("made", "purchased"):
            raise ValueError(f"Product {self.key} is made or purchased, not {self.source!r}")
        if self.source == "made" and not self.made_by:
            raise ValueError(f"Product {self.key} is made in the house: name the machine that makes it")

    def unit(self, serial: int, *, made: float = 0.0, made_by: str | None = None, order: str | None = None,
             maker: str = "") -> Unit:
        """``maker`` is the object's class: the model of a product that declares ``CLASS_MODEL`` (a group of
        products each named by its class, as a catalogue is)."""
        model = token(maker) if self.model == CLASS_MODEL else self.model
        return Unit(self.make, model, self.version, self.lot, self.batch, serial, made,
                    self.made_by if made_by is None else made_by, self.order if order is None else order)


PRODUCTS: dict[str, Product] = {}
#: a product whose model is the name of the object's class: one declaration for a group of classes
CLASS_MODEL = "*"

#: the house's fabricators, by the identity of the machine (its object path in the house): what ``made_by`` names
FABRICATOR = {
    "etcher": "lab_fabricator_rack/fabricator_rack/etcher",
    "assembler": "lab_fabricator_rack/fabricator_rack/assembler",
    "winder": "lab_fabricator_rack/fabricator_rack/winder",
    "programmer": "lab_fabricator_rack/fabricator_rack/programmer",
    "printer": "clinical_lab/bench_printer",
    "cutter": "clinical_lab/sheet_cutter",
    "brake": "clinical_lab/sheet_brake",
    "woodshop": "woodshop/shell",
    "engine-shop": "garage/engine_shop",
    # the metal corner and the plant's makers (plant_makers.py, 2026-12-19)
    "welder": "woodshop/welder",
    "cold-saw": "woodshop/cold_saw",
    "coil-winder": "lab_fabricator_rack/fabricator_rack/coil_winder",
    "heavy-engine-bay": "heavy_engine_bay",
    # the garage's machine tools in its front bay (garage_machine_tools.py)
    "lathe": "garage/toolroom_lathe",
    "cnc": "garage/cnc_5axis",
    "office": "office/purchase",             # the office's catalogue purchases (buy_prebuilt)
    "builders": "estate/builders",          # the house's building trades: shells, roofs, walls, runs of pipe, wire and fibre
}
#: who the house buys from where no vendor is named in the product's own definition
SUPPLIER = "Studio-Supply"

#: the modules that declare products beside their definitions and are light to import (the woodshop, which is not,
#: declares its own when it is imported)
PRODUCT_MODULES = (
    "printed_parts", "chip_programmer", "cable_factory", "fabricator", "fab_support", "sheet_metal_parts",
    "rack_parts", "rack_catalogue", "office_store", "garage_engine_shop", "house_parts", "house_program", "room_parts",
    "house_edit_tools",
    "in_wall_parts", "power_room_parts", "hot_light_parts", "light_modifiers", "photo_cabinet", "server_parts",
    "synth_rack_parts", "tone_generator_parts", "amplifier_parts", "arp_parts", "beat_parts", "clock_parts",
    "half_width_parts", "midi_parts", "house_compute", "house_resident", "learning_rack", "light_controls", "hal_panel",
    "house_accounting", "woodshop_stock", "blueprint_machine", "studio_room_parts", "flash_parts", "battery_pack", "oscilloscope_parts", "raster_source_parts", "sequencer_parts", "office_printer", "records_cabinet",
)


#: how each fabricator marks what it makes, in its industry's way (the mark carries the unit's code); the brake does
#: not mark: it keeps a stroke counter and per-tool wear, and each bend's record names its stroke and tool
MARKING = {
    "printer": "embossed-lettering", "cutter": "fiber-laser-etch", "brake": "stroke-record", "etcher": "silkscreen-legend",
    "assembler": "rating-plate-qr", "programmer": "top-marking", "winder": "jacket-legend-and-sleeves",
    "woodshop": "branded-mark", "engine-shop": "stamped-engine-number", "office": "vendor-label",
    "welder": "hard-stamp-by-the-weld", "cold-saw": "paint-pen-on-the-cut", "coil-winder": "coil-tag",
    "heavy-engine-bay": "stamped-engine-number",
    "lathe": "number-stamp-set", "cnc": "spindle-engraved-serial",
}
#: the product a fabricator's job makes, by the job's name on the machine's card (sheet motion cards' jobs)
JOB_PRODUCT = {
    ("printer", "knob"): "printed/knob", ("printer", "bracket"): "printed/bracket",
    ("cutter", "cover"): "sheet/cover-blank", ("cutter", "front"): "sheet/cut-blank", ("cutter", "rear"): "sheet/cut-blank",
    ("brake", "fold"): "sheet/folded-case",
    # a board of the fabricator server: the panel order card's count of finished boards (one count, both machines)
    ("etcher", "board"): "pcb/etched-board", ("assembler", "board"): "pcb/populated-board",
}


#: what a fabricator's machine holds in stock when the house starts, by fabricator name: {name: {lane: count}}. A lane is
#: a material lot, a part, or a store of value (the office's safe); the machine's job row draws on it.
STOCK: dict[str, dict[str, float]] = {}
#: the jobs a fabricator's job row can do beyond making a product for nothing: {name: {product key: recipe}}, a recipe being
#: ``seconds`` per piece, the ``cost_lane`` an order's cost is drawn from, and the lanes it ``requires`` and ``produces``
RECIPES: dict[str, dict[str, dict]] = {}


def declare_stock(fabricator: str, lane: str, count: float) -> None:
    """The machine of `fabricator` starts with `count` of `lane` in stock (declaring it again with another count is refused)."""
    if fabricator not in FABRICATOR or token(lane) != lane:
        raise ValueError(f"Unknown fabricator or stock lane: {fabricator} {lane}")
    if STOCK.setdefault(fabricator, {}).setdefault(lane, float(count)) != float(count):
        raise ValueError(f"Stock {fabricator}/{lane} is already declared differently")


def declare_recipe(fabricator: str, product: str, *, seconds: float = 0.0, cost_lane: str = "", requires=(), produces=()) -> None:
    """The job that makes `product` on `fabricator`: its time per piece, the stock lane an order's cost is drawn from, and
    the lanes it takes (``requires``) and puts (``produces``) as ``(lane, count)`` pairs. One recipe per product."""
    if fabricator not in FABRICATOR or not seconds >= 0.0:
        raise ValueError(f"Unknown fabricator or time: {fabricator} {seconds}")
    recipe = dict(seconds=float(seconds), cost_lane=cost_lane, requires=[list(r) for r in requires],
                  produces=[list(p) for p in produces])
    if RECIPES.setdefault(fabricator, {}).setdefault(product, recipe) != recipe:
        raise ValueError(f"Recipe {fabricator}/{product} is already declared differently")


def fabricator_records() -> list[dict]:
    """What the export declares to the house builder about each fabricator: its identity, how it marks, the products
    it makes (the row's product table: make, model, version, lot, revision) and the job names that make them."""
    load_products()
    records = []
    for name, identity in FABRICATOR.items():
        if name == "builders":
            continue
        products = [p for p in PRODUCTS.values()
                    if (p.source == "made" and p.made_by == identity) or (name == "office" and p.key.startswith("office/"))]
        records.append({
            "name": name, "identity": identity, "marking": MARKING[name],
            "products": [{"key": p.key, "make": p.make, "model": p.model, "version": p.version, "lot": p.lot,
                          "revision": p.revision or p.version} for p in sorted(products, key=lambda p: p.key)],
            "jobs": [{"job": job, "product": key} for (who, job), key in JOB_PRODUCT.items() if who == name],
            "stock": [{"lane": lane, "count": count} for lane, count in sorted(STOCK.get(name, {}).items())],
            "recipes": [{"product": key, **recipe} for key, recipe in sorted(RECIPES.get(name, {}).items())],
        })
    return records


def load_products() -> dict[str, Product]:
    """Import every module that declares products, so the book of products is whole before units are stamped."""
    import importlib

    for name in PRODUCT_MODULES:
        importlib.import_module(name)
    return PRODUCTS


def declare(key: str, *, make: str, model: str, version, lot, batch, classes=(), objects=(), source="made",
            made_by="", order="as-built", revision="") -> Product:
    """Declare a product: one declaration, beside the product's definition. Declaring the same again changes
    nothing; declaring a different product under a key is refused."""
    product = Product(key, token(make), model if model == CLASS_MODEL else token(model), token(version), token(lot), token(batch), tuple(classes),
                      tuple(objects), source, made_by, order, str(revision))
    if PRODUCTS.get(key, product) != product:
        raise ValueError(f"Product {key} is already declared differently")
    PRODUCTS[key] = product
    return product


def declare_catalogue(prefix: str, catalogue, *, make: str, version, lot, batch, made_by: str, source="made",
                      order="as-built"):
    """One declaration for every key of a ``*_PARTS`` catalogue: each key is a product whose model and house class
    are the key itself (a machine's class is the name it is built under)."""
    return [declare(f"{prefix}/{key}", make=make, model=key, version=version, lot=lot, batch=batch, classes=(key,),
                    source=source, made_by=made_by, order=order) for key in catalogue]


def product_of(maker: str, obj: str = "") -> Product | None:
    """The product an object (of class ``maker``, at path ``obj``) is a unit of. A product that names objects is the
    more specific and wins over one that names only the class; two different products at the same level claiming
    one object is a refusal."""
    last = obj.rpartition("/")[2]
    found = [p for p in PRODUCTS.values() if any(fnmatch.fnmatchcase(maker, glob) for glob in p.classes)
             and (not p.objects or any(fnmatch.fnmatchcase(last, glob) for glob in p.objects))]
    if any(p.objects for p in found):
        found = [p for p in found if p.objects]
    # one machine may be catalogued twice (a rack machine is also its own family's part): the same product, not two
    if len({(p.make, p.model, p.version, p.lot, p.batch, p.source, p.made_by, p.order, p.revision) for p in found}) > 1:
        raise ValueError(f"Object {obj!r} of class {maker!r} is claimed by {[p.key for p in found]}")
    return found[0] if found else None


# ------------------------------------------------------------------------------------------------ the export
@dataclass
class Ledger:
    """What ``assign`` found: each stamped object's record, and the classes no product claims."""
    identities: dict[str, str] = field(default_factory=dict)     # identity as named -> identity with its unit
    records: list[dict] = field(default_factory=list)
    undeclared: dict[str, list[str]] = field(default_factory=dict)  # class -> its objects, no product claims it
    unplaced: dict[str, list[str]] = field(default_factory=dict)    # class -> parts with no place: no segment carries a unit


def assign(identities, address, *, book: SerialBook | None = None, made: float = 0.0) -> Ledger:
    """Stamp every installed unit. ``identities`` are the export's part identities in export order; ``address`` is
    the house's ``object_address`` (part -> object, class, field). An object (with its class) gets one unit when
    its class is a declared product, its serial from the book in order of first appearance."""
    book = book or SerialBook()
    ledger = Ledger()
    stamped: dict[tuple[str, str], str] = {}
    for identity in identities:
        if identity in ledger.identities:
            continue
        obj, maker, _ = address(identity)
        if not obj:
            ledger.unplaced.setdefault(maker, []).append(identity)
            ledger.identities[identity] = identity
            continue
        key = (obj, maker)
        if key not in stamped:
            product = product_of(maker, obj)
            if product is None:
                stamped[key] = ""
                bucket = ledger.undeclared.setdefault(maker, [])
                if obj not in bucket:
                    bucket.append(obj)
            else:
                head, _, last = obj.rpartition("/")
                unit = product.unit(book.issue(), made=made, maker=maker)
                stamped[key] = (head + "/" if head else "") + with_unit(last, unit)
                ledger.records.append(unit.record(stamped[key]))
        ledger.identities[identity] = stamped[key] + identity[len(obj):] if stamped[key] else identity
    return ledger
