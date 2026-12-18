"""The office's prebuilt drop-in replacements and the house safe (office_store)."""
import json

import pytest


@pytest.fixture
def orders(tmp_path, monkeypatch):
    path = tmp_path / "purchases.json"
    monkeypatch.setenv("STUDIO_PURCHASES", str(path))
    return path


def _timing_health():
    from house_compute import timing_rack
    from studio_property import machine_health
    doc = timing_rack().build_graph()
    return doc, machine_health(doc["nodes"], {}, {}, [])


def _ring(health, owner):
    row, = [m for m in health if m["machine"] == owner]
    return [f["issue"] for f in row["findings"] if f["issue"].startswith("Ring")]


def test_a_machine_bought_prebuilt_arrives_on_the_ring_and_the_safe_pays(orders):
    import office_store
    doc, health = _timing_health()
    catalogue = office_store.catalogue(health, doc["nodes"])
    assert catalogue and all(entry["price_usd"] > 0 and not entry["ordered"] for entry in catalogue)
    entry = catalogue[0]
    before = office_store.safe_ledger()["currency_usd"]
    office_store.buy_prebuilt(entry)
    assert office_store.safe_ledger()["currency_usd"] == pytest.approx(before - entry["price_usd"])
    doc, health = _timing_health()
    assert _ring(health, entry["owner"]) == []
    others = [e["owner"] for e in catalogue[1:]]
    assert all(_ring(health, owner) for owner in others)          # the rest are still faulted
    with pytest.raises(ValueError):
        office_store.buy_prebuilt(entry)                          # already ordered


@pytest.mark.parametrize("units, boards", [(1, 1), (2, 3), (4, 8)])
def test_prebuilt_costs_more_than_its_build(units, boards):
    import office_store
    build = office_store.BUILD_BASE_USD + office_store.BUILD_PER_UNIT_USD * units + \
        office_store.BUILD_PER_BOARD_USD * boards
    assert office_store.prebuilt_price(units, boards) > build


def test_the_safe_refuses_what_it_cannot_cover(orders):
    import office_store
    too_much = office_store.SAFE_CURRENCY_USD + 1.0
    with pytest.raises(ValueError):
        office_store.buy_prebuilt({"owner": "rack/m", "price_usd": too_much})
    assert office_store.load_orders() == []


def test_the_safe_holds_its_currency_and_valuables(orders):
    import office_store
    safe = office_store.house_safe()
    held = [p.attributes["safe_valuable"] for p in safe.parts if "safe_valuable" in p.attributes]
    currency = sum(v["value_usd"] for v in held if v["kind"] == "currency")
    assert currency == pytest.approx(office_store.safe_ledger()["currency_usd"])
    assert {v["kind"] for v in held} - {"currency"} == {v["kind"] for v in office_store.SAFE_VALUABLES}
