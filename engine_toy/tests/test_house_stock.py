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


def test_safe_restores_each_players_balance_from_the_instance_ledger(tmp_path, monkeypatch):
    house = tmp_path / "house-purchases.json"
    monkeypatch.setenv("STUDIO_PURCHASES", str(house))
    ledger = tmp_path / "true-blank-purchases.json"
    first = {"4130-round-1x12": 1}
    second = {"4130-round-2x12": 2}
    first_price = house_stock.stock_order_price(first)
    second_price = house_stock.stock_order_price(second)
    assert first_price != second_price

    office_store.buy_stock(first, "1", ledger, player="first-player")
    office_store.buy_stock(second, "2", ledger, player="second-player")

    opening = office_store.SAFE_CURRENCY_USD
    assert office_store.safe_ledger(path=ledger, player="first-player")["currency_usd"] == opening - first_price
    assert office_store.safe_ledger(path=ledger, player="second-player")["currency_usd"] == opening - second_price
    assert office_store.safe_ledger(path=ledger)["currency_usd"] == opening
    assert not house.exists()
    with pytest.raises(ValueError, match="instance's ledger path"):
        office_store.buy_stock(first, "3", player="first-player")


@pytest.fixture(scope="module")
def safe_product(tmp_path_factory):
    from safe_cards import compile_cards
    return compile_cards(tmp_path_factory.mktemp("player_safe"))


def test_seated_stock_orders_are_durable_and_retry_safe(tmp_path, monkeypatch, safe_product):
    from functools import partial
    from safe_bank import Bank
    house = tmp_path / "house-purchases.json"
    monkeypatch.setenv("STUDIO_PURCHASES", str(house))
    ledger = tmp_path / "purchases.json"
    command = partial(office_store.player_safe_command, bank=Bank(safe_product))
    common = dict(path=ledger, turn="4ed4370c-79d2-4786-a752-be0d491c3a50")
    receipt = command("buy 1 pine-stud-2x4x8", player="first", **common)
    other = command("order a36-sheet-16ga 1", player="second", **common)
    assert receipt != other
    assert command("order pine-stud-2x4x8 1", player="first", **common) == receipt
    orders = office_store.load_orders(ledger)
    assert len(orders) == 2
    for order, result, total in zip(orders, [receipt, other], [4.41, 144.00]):
        record, = order["stock_records"]
        assert record["heat"] in result
        assert record["object"].startswith("Delivery shelf/deliveries/")
        balance = command("balance", path=ledger, player=order["paid_by"], turn=None)
        assert balance in result
        assert order["price_usd"] == total
        assert f"{office_store.SAFE_CURRENCY_USD - total:.2f}" in balance
    with pytest.raises(ValueError, match="different order"):
        command("buy 2 pine-stud-2x4x8", player="first", **common)
    with pytest.raises(ValueError, match="retry-safe"):
        command("buy 1 pine-stud-2x4x8", player="first", path=ledger, turn=None)
    with pytest.raises(ValueError, match="cannot cover"):
        command("buy 1000 a36-sheet-16ga", player="first", path=ledger, turn="another-purchase")
    assert office_store.load_orders(ledger) == orders
    assert not house.exists()


def test_compiled_safe_origins_and_rate_changes(tmp_path, safe_product):
    import json
    from safe_bank import Bank, SETTINGS
    bank = Bank(safe_product)
    path = tmp_path / "purchases.json"
    args = dict(path=path, player="one", today=100, turn="purchase")
    first = bank.command("buy 1 a36-sheet-16ga", **args)
    book = json.loads(path.read_text())
    order, = book["orders"]
    item, = order["stock_records"]
    assert item["origin"] == order["pricing"]["origin"]
    assert item["origin"]["region"] == "Foundry Coast"
    assert order["pricing"]["duty_cents"] == 960
    assert order["pricing"]["tax_cents"] == 640
    assert order["pricing"]["destination"]["tax_code"] == "PL-RETAIL"
    assert "144.00 USD" in first
    settings = json.loads(SETTINGS.read_text())
    settings["destination"] = "Foundry Coast"
    revised = tmp_path / "economy.json"
    revised.write_text(json.dumps(settings))
    other = Bank(safe_product, revised)
    assert other.command("buy 1 a36-sheet-16ga", **args) == first
    assert "total 133.12 USD" in other.command("quote 1 a36-sheet-16ga", **{**args, "turn": None})
    assert "total 4.48 USD" in other.command("quote 1 pine-stud-2x4x8", **{**args, "turn": None})
    assert json.loads(path.read_text()) == book


@pytest.mark.parametrize("plan,bp,compound", [
    ("member", 50, False), ("checking", 0, False), ("savings", 225, False), ("growth", 215, True)])
def test_safe_interest_settles_once_and_survives_reopen(tmp_path, safe_product, plan, bp, compound):
    import json
    from safe_bank import Bank
    bank = Bank(safe_product)
    path = tmp_path / "purchases.json"
    def invoke(command, day, turn=None):
        return bank.command(command, path=path, player="one", turn=turn, today=day)
    invoke("accounts", 10)
    profile = json.loads(path.read_text())["accounts"]["one"]
    assert profile["union"] in bank.settings["occupational_unions"] and profile["plan"] == "member"
    invoke("choose " + plan, 10, "choose")
    earned = remainder = 0
    for _ in range(365):
        credit, remainder = divmod((6000000 + (earned if compound else 0))*bp + remainder, 3650000)
        earned += credit
    invoke("balance", 115)
    bank = Bank(safe_product)
    before = invoke("balance", 375)
    assert invoke("balance", 375) == before
    saved = json.loads(path.read_text())["accounts"]["one"]
    assert (saved["earned"], saved["remainder"]) == (earned, remainder)
    assert saved["union"] == profile["union"]
    assert office_store.safe_ledger(path=path, player="one")["currency_usd"] == 60000 + earned/100
    invoke("choose checking", 375, "switch")
    invoke("choose " + plan, 375, "choose")
    after_switch = invoke("balance", 390)
    assert "checking" in after_switch and f"{earned/100:.2f} USD" in after_switch
    switched = json.loads(path.read_text())["accounts"]["one"]
    assert switched["plan"] == "checking" and switched["earned"] == earned
    with pytest.raises(ValueError, match="predates"):
        invoke("balance", 389)


def test_native_safe_funds_and_conflict_priority(tmp_path, safe_product):
    from safe_bank import Bank
    bank = Bank(safe_product)
    path = tmp_path / "purchases.json"
    args = dict(path=path, player="one", today=100, turn="last")
    office_store.save_orders([{"owner": "opening debit", "price_usd": 59856.01, "paid_by": "one"}], path)
    with pytest.raises(ValueError, match="cannot cover"):
        bank.command("buy 1 a36-sheet-16ga", **args)
    office_store.save_orders([{"owner": "opening debit", "price_usd": 59856.0, "paid_by": "one"}], path)
    receipt = bank.command("buy 1 a36-sheet-16ga", **args)
    assert "Safe balance 0.00 USD" in receipt
    assert bank.command("buy 1 a36-sheet-16ga", **args) == receipt
    with pytest.raises(ValueError, match="different order"):
        bank.command("buy 1 pine-stud-2x4x8", **args)
    assert len(office_store.load_orders(path)) == 2


def test_safe_catalogue_all_destinations(tmp_path, safe_product):
    from decimal import Decimal, ROUND_HALF_UP
    import json
    from safe_bank import Bank, SETTINGS
    settings = json.loads(SETTINGS.read_text())
    for dest in settings["regions"]:
        settings["destination"] = dest
        config = tmp_path / "settings.json"
        config.write_text(json.dumps(settings))
        bank = Bank(safe_product, config)
        account = dict(terms=settings["accounts"]["checking"], day=1, earned=0,
                       capitalized=0, remainder=0)
        for key, form in house_stock.FORMS.items():
            route = bank.routes[key]
            jurisdiction = settings["tax_codes"][settings["regions"][dest]["tax_code"]]
            for count in (1, 3, 10, 129):
                price = int((Decimal(str(form[4]*count))*100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
                duty = (price * route["duty_bp"] + 5000) // 10000
                base = price + duty if jurisdiction["include_duty"] else price
                tax = (base * jurisdiction["rate_bp"] + 5000) // 10000
                result, paid = bank.scan(account, [], "owner", 1, lines={key: count})
                assert (paid["duty_cents"], paid["tax_cents"], paid["total_cents"]) == (
                    duty, tax, price + tax + duty), (dest, key, count)
                assert result["approved"] == (price + tax + duty <= 6000000)


def test_held_terms_and_fractional_interest_after_spending(tmp_path, safe_product):
    import json
    from safe_bank import Bank, SETTINGS
    path = tmp_path / "purchases.json"
    bank = Bank(safe_product)
    bank.command("choose growth", path=path, player="one", turn="plan", today=1)
    bank.command("buy 1 a36-sheet-16ga", path=path, player="one", turn="sheet", today=14)
    settings = json.loads(SETTINGS.read_text())
    settings["accounts"]["growth"]["annual_bp"] = 300
    edited = tmp_path / "rates.json"
    edited.write_text(json.dumps(settings))
    bank = Bank(safe_product, edited)
    bank.command("balance", path=path, player="one", turn=None, today=122)
    earned = remainder = 0
    for day in range(1, 122):
        base = 6000000 - (14400 if day >= 14 else 0) + earned
        credit, remainder = divmod(base * 215 + remainder, 3650000)
        earned += credit
    account = json.loads(path.read_text())["accounts"]["one"]
    assert account["terms"]["annual_bp"] == 215
    assert (account["earned"], account["remainder"]) == (earned, remainder)
    assert "3.00% APR" in bank.command("choose growth", path=path, player="one", turn="new", today=122)
    assert office_store.load_orders(path)[0]["price_usd"] == 144
