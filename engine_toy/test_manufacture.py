"""manufacture.py: the unit grammar and its inverse, serial uniqueness, and the house's object address.

Parametric: records are generated, not listed. Runs under pytest or as ``python test_manufacture.py``.
"""
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "turing"))

import manufacture as m

ALPHABET = "abcXYZ019_+-"
DIRTY = ALPHABET + " ./:@\\\t"


def generated(count=400, seed=2026):
    rng = random.Random(seed)

    def name(alphabet, low=1):
        return "".join(rng.choice(alphabet) for _ in range(rng.randint(low, 12)))

    for _ in range(count):
        raw = [name(DIRTY) for _ in range(5)]
        try:
            fields = [m.token(r) for r in raw]
        except ValueError:      # nothing but separators: refused, as it must be
            continue
        yield m.Unit(*fields[:5], rng.randint(1, 10**9), rng.random() * 1e5, name(DIRTY), name(DIRTY))


def object_address():
    try:
        from src.compiler.machine_studio_property_target import object_address
    except Exception:       # the packager's imports are not on this machine's path: use the order it documents
        def object_address(part):
            segments = part.split("/")
            for k in range(len(segments) - 1, -1, -1):
                if "." in segments[k]:
                    maker, head = segments[k].split(".", 1)
                    return "/".join(segments[:k]), maker, "/".join([head, *segments[k + 1:]])
            if len(segments) < 2:
                return "", segments[0], segments[0]
            return "/".join(segments[:-1]), segments[-2].partition("@")[0], segments[-1]
    return object_address


def test_round_trip():
    for unit in generated():
        again = m.parse_code(unit.code())
        assert (again.make, again.model, again.version, again.lot, again.batch, again.serial) == (
            unit.make, unit.model, unit.version, unit.lot, unit.batch, unit.serial)
        assert "/" not in unit.code() and "." not in unit.code()
        segment = m.with_unit("desk_chair", unit)
        assert m.split_segment(segment) == ("desk_chair", m.parse_code(unit.code()))
        path = f"office/{segment}/desk-chair.frame"
        assert m.strip_units(path) == "office/desk_chair/desk-chair.frame"
        assert [u.serial for u in m.units_of(path)] == [unit.serial]


def test_malformed_refused():
    good = "Studio:desk-chair:2:L3:B12:SN147"
    assert m.parse_code(good).serial == 147
    for bad in ("", "Studio", good + ":x", "Studio:desk-chair:2:3:B12:SN147", "Studio:desk-chair:2:L3:12:SN147",
                "Studio:desk-chair:2:L3:B12:147", "Studio:desk-chair:2:L3:B12:SN0", "Studio:desk-chair:2:L3:B12:SN-1",
                "Studio:desk-chair:2:L3:B12:SN01", "Studio:desk-chair:2:L3:B12:SNx", "Studio::2:L3:B12:SN1",
                "Studio:desk.chair:2:L3:B12:SN1", "Studio:desk chair:2:L3:B12:SN1"):
        for attempt in (lambda b=bad: m.parse_code(b),):
            try:
                attempt()
            except ValueError:
                continue
            raise AssertionError(f"accepted {bad!r}")
    for bad in ("@Studio:a:1:L1:B1:SN1", "chair@bad"):
        try:
            m.split_segment(bad)
        except ValueError:
            continue
        raise AssertionError(f"accepted segment {bad!r}")
    for kw in ({"serial": 0}, {"serial": True}, {"serial": 1.5}, {"make": "a/b"}, {"model": "a.b"}):
        base = dict(make="a", model="b", version="1", lot="1", batch="1", serial=1)
        base.update(kw)
        try:
            m.Unit(**base)
        except ValueError:
            continue
        raise AssertionError(f"accepted {kw}")


def test_serials_never_reused():
    book = m.SerialBook()
    issued = [book.issue() for _ in range(500)]
    assert len(set(issued)) == 500 and issued == sorted(issued)
    for serial in (1, 250, 500):
        try:
            book.take(serial)
        except ValueError:
            continue
        raise AssertionError("a serial was reused")
    assert book.take(10_000) == 10_000 and book.issue() == 501
    book = m.SerialBook()
    book.take(2)
    assert [book.issue(), book.issue(), book.issue()] == [1, 3, 4]


def test_object_address_reads_the_unit_segment_as_the_object():
    address = object_address()
    for unit in generated(120):
        for tail, field in (("desk-chair.frame", "frame"), ("desk-chair.leg.1", "leg/1")):
            plain = f"office/desk_chair/{tail}"
            stamped = f"office/{m.with_unit('desk_chair', unit)}/{tail}"
            obj, maker, part = address(plain)
            sobj, smaker, spart = address(stamped)
            assert (smaker, spart) == (maker, part) and m.strip_units(sobj) == obj
        # a part with no maker's dot is a part of its parent, whose class is its last segment, unit or not
        assert address("office/desk_chair/frame")[1] == "desk_chair"
        assert address(f"office/{m.with_unit('chair', unit)}/frame")[1] == "chair"


def test_assign_stamps_each_object_once_in_order():
    m.declare("test/chair", make="Studio", model="test-chair", version="2", lot="3", batch="12", classes=("test-chair",),
              made_by="woodshop/shell")
    m.declare("test/vendor", make="Vendor", model="v-1", version="1", lot="9", batch="8", classes=("test-vendor",),
              source="purchased")
    try:
        m.declare("test/chair", make="Studio", model="other", version="2", lot="3", batch="12", made_by="x")
    except ValueError:
        pass
    else:
        raise AssertionError("a different product under one key was accepted")
    identities = []
    for obj in ("a/one", "a/two", "b/three"):
        identities += [f"{obj}/test-chair.frame", f"{obj}/test-chair.leg", f"{obj}/test-vendor.box", f"{obj}/other.part"]
    ledger = m.assign(identities, object_address(), made=7.5)
    serials = [r["serial"] for r in ledger.records]
    assert serials == list(range(1, 1 + len(serials))) and len(serials) == 6          # chair and vendor box, 3 objects
    assert len({r["object"] for r in ledger.records}) == 6
    assert all(r["made"] == 7.5 for r in ledger.records)
    first = ledger.records[0]
    assert first["object"].startswith("a/one@Studio:test-chair:2:L3:B12:SN1") and first["made_by"] == "woodshop/shell"
    vendor = next(r for r in ledger.records if r["make"] == "Vendor")
    assert vendor["made_by"] == "" and vendor["lot"] == "9"
    assert ledger.identities["a/one/other.part"] == "a/one/other.part"
    assert ledger.undeclared == {"other": ["a/one", "a/two", "b/three"]}
    for plain, named in ledger.identities.items():
        assert m.strip_units(named) == plain
    # the same export again gives the same record
    assert m.assign(identities, object_address(), made=7.5).records == ledger.records


def test_register_writes_map_unit_for_each_stamped_object():
    import json
    import tempfile
    from src.compiler.machine_studio_property_target import ObjectRegister

    m.declare("test/chair2", make="Studio", model="test-chair2", version="2", lot="3", batch="12",
              classes=("test-chair2",), made_by="woodshop/shell")
    identities = [f"{obj}/test-chair2.{part}" for obj in ("a/one", "a/two") for part in ("frame", "leg")]
    ledger = m.assign(identities, object_address())
    register, lines = ObjectRegister(), []
    for k, identity in enumerate(ledger.identities.values()):
        register.place(identity, k)
    with tempfile.TemporaryDirectory() as folder:
        register.write(Path(folder), lambda tag, *v: lines.append(" ".join([tag, *map(str, v)])), json.dumps,
                       ledger.records)
    assert [l.split()[0] for l in lines].count("map_object") == 2
    units = [l for l in lines if l.startswith("map_unit ")]
    assert len(units) == 2 and all("SN" in l and "test-chair2" in l for l in units)
    try:
        register.write(Path(tempfile.mkdtemp()), lambda *a: None, json.dumps,
                       [{**ledger.records[0], "object": "nowhere@x:y:1:L1:B1:SN9"}])
    except ValueError:
        pass
    else:
        raise AssertionError("a unit of no object was accepted")


def test_object_product_beats_class_product():
    m.declare("test/rack", make="Studio", model="test-rack", version="1", lot="1", batch="0", classes=("test-m",),
              made_by="x")
    m.declare("test/support", make="Studio", model="test-support", version="1", lot="1", batch="0", classes=("*",),
              objects=("*_testsupport",), made_by="x")
    assert m.product_of("test-m", "r/test-m_testsupport").model == "test-support"
    assert m.product_of("test-m", "r/test-m").model == "test-rack"


def test_class_model_names_each_class_and_unplaced_parts_are_listed():
    m.declare("test/group", make="Studio-Build", model=m.CLASS_MODEL, version="1", lot="1", batch="1",
              classes=("tg-*",), made_by="estate/builders")
    ledger = m.assign(["x/tg-one.a", "x/tg-two.a", "lonely.part"], object_address())
    assert [r["model"] for r in ledger.records] == ["tg-one", "tg-two"]
    assert ledger.unplaced == {"lonely": ["lonely.part"]} and ledger.identities["lonely.part"] == "lonely.part"
    assert not ledger.undeclared


def test_house_catalogue_is_unambiguous():
    m.load_products()
    assert len(m.PRODUCTS) > 100
    classes = {c for p in m.PRODUCTS.values() for c in p.classes if "*" not in c and "?" not in c}
    for maker in classes:
        m.product_of(maker)     # raises when two different products claim one class
    for product in m.PRODUCTS.values():
        assert (product.source == "made") == bool(product.made_by) or product.source == "purchased"


def test_every_fabricator_that_makes_a_product_marks_and_the_boards_are_the_etchers_and_assemblers():
    records = {r["name"]: r for r in m.fabricator_records()}
    assert set(records) == set(m.FABRICATOR) - {"builders"}
    for name, record in records.items():
        assert record["marking"] == m.MARKING[name]
    boards = {name: [p["key"] for p in records[name]["products"] if p["key"].startswith("pcb/")] for name in ("etcher", "assembler")}
    assert boards == {"etcher": ["pcb/etched-board"], "assembler": ["pcb/populated-board"]}
    assert {j["job"]: j["product"] for j in records["etcher"]["jobs"]} == {"board": "pcb/etched-board"}
    assert {j["job"]: j["product"] for j in records["assembler"]["jobs"]} == {"board": "pcb/populated-board"}
    for record in records.values():           # a job names a product the machine makes
        keys = {p["key"] for p in record["products"]}
        assert all(j["product"] in keys for j in record["jobs"])
        # a recipe is a product's job, or (the engine shop) a station's work on an engine, "<station>:<engine>"
        assert all(r["product"] in keys or (record["name"] == "engine-shop" and ":" in r["product"]) for r in record["recipes"])


def test_recipes_and_stock_are_declared_once_and_refused_when_they_differ():
    records = {r["name"]: r for r in m.fabricator_records()}
    assert records["office"]["stock"] == [{"lane": "safe_usd", "count": 60000.0}]
    assert {r["product"] for r in records["winder"]["recipes"]} == {p["key"] for p in records["winder"]["products"]}
    m.declare_stock("office", "safe_usd", 60000.0)               # the same again changes nothing
    for bad in (lambda: m.declare_stock("office", "safe_usd", 1.0), lambda: m.declare_stock("nobody", "lane", 1.0),
                lambda: m.declare_recipe("office", "office/prebuilt-drop-in", seconds=3.0),
                lambda: m.declare_recipe("office", "x", seconds=-1.0)):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("a conflicting declaration was accepted")


def test_delivered_stock_carries_its_lot():
    from src.compiler.abstract_ui_tools import EntityInventory
    from stock import deliver_order, stock_lot

    mail = deliver_order(EntityInventory("office/desk/tray", "office"), "101", {"resistor-axial": 4})
    item, = mail.items
    lot = stock_lot("resistor-axial", "101")
    assert m.token(lot) == lot and lot in item.name
    assert dict(item.properties)["lot"] == lot
    assert stock_lot("resistor-axial", "102") != lot            # another delivery is another lot


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
