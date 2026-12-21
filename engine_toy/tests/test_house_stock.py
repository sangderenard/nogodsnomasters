"""Raw stock receipts retain the same heat, exact form and dimensions through purchase and export."""
import shlex

import pytest

import house_stock
import office_store
from src.compiler.abstract_ui_tools import EntityInventory


def test_starting_stock_form_dimensions_match_the_fabricator():
    stock = {item["heat"]: item for item in house_stock.stock()}
    assert stock["chassis-sheet-1"]["dimensions"] == {"thickness": .0012, "width": .6, "length": .6}
    assert stock["pcb-blank-1"]["dimensions"] == {"thickness": .0016, "width": .23, "length": .16}
    assert house_stock.form_record(stock["steel-angle-1"]["form"])["form"] == "angle"
    assert house_stock.form_record(stock["iron-bar-1"]["form"])["form"] == "flat-bar"
    assert stock["wire-awg14-1"]["unit"] == "500 ft spool"
    assert stock["wire-awg14-1"]["dimensions"]["length"] == 152.


def test_purchase_keeps_distinct_heats_and_inventory_receipts(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_PURCHASES", str(tmp_path / "orders.json"))
    lines = {"4130-round-1x12": 2, "4130-round-2x12": 1}
    mail, records = house_stock.deliver_stock_order(EntityInventory("mail", "office"), "1", lines, received=17.5)
    assert len({record["heat"] for record in records}) == 2
    assert all(len(record["heat"]) <= 23 for record in records)
    for parcel, record in zip(mail.items, records):
        props = dict(parcel.properties)
        assert props["lot"] == props["heat"] == record["heat"]
        assert props["catalogue_key"] == record["form"]
        assert dict(props["dimensions"]) == record["dimensions"]
        assert props["unit"] == record["unit"]
        assert record["object"] == parcel.entity
        _, material, heat, batch, count, received, form, object_identity = shlex.split(house_stock.arrival_mail(record).decode())
        assert (material, heat, batch, float(count), float(received), form, object_identity) == (
            record["material"], record["heat"], record["batch"], record["quantity"], record["received"],
            record["form"], record["object"])

    office_store.buy_stock(lines, "1", stock_records=records)
    assert office_store.load_orders()[0]["stock_records"] == records
    assert all(record in house_stock.export("cabinet")["stock"] for record in records)
    with pytest.raises(ValueError, match="already purchased"):
        office_store.buy_stock(lines, "1", stock_records=records)
    assert len(office_store.load_orders()) == 1

    # Replaying a receipt preserves the exact heat identity.
    _, again = house_stock.deliver_stock_order(EntityInventory("mail", "office"), "1", lines, received=17.5)
    assert again == records
    # Another order of the same bars is a different delivery.
    _, later = house_stock.deliver_stock_order(EntityInventory("mail", "office"), "2", lines)
    assert not {record["heat"] for record in later}.intersection(record["heat"] for record in records)
