"""Exercise the actual workbench, spooler and compiled Safe against disposable game ledgers."""
import json

from safe_cards import Cards, SLOTS
from safe_bank import Bank
from safe_parts import NAME, safe_machine, layouts
import pytest


def test_empty_and_selected_cards(tmp_path):
    bare = safe_machine(installed=(), ledger_path=tmp_path / "empty")
    assert [p.attributes["safe_board"] for p in bare.parts if "safe_board" in p.attributes] == ["main"]
    assert sum("expansion_slot" in p.attributes for p in bare.parts) == len(SLOTS)
    bank = Bank(enabled=())
    args = dict(path=tmp_path/"ledger", player="one", turn="tx", today=1)
    assert "60000.00 USD" in bank.command("balance", **args)
    for cmd in ("buy 1 pine-stud-2x4x8", "choose growth"):
        with pytest.raises(ValueError, match="switched off"):
            bank.command(cmd, **args)
    stock = Bank(enabled=["stock"])
    assert "4.20 USD" in stock.command("buy 1 pine-stud-2x4x8", **args)
    assert "59995.80 USD" in bank.command("balance", **args)
    assert "59995.80 USD" in Bank().command("balance", **args)
    with pytest.raises(ValueError):
        safe_machine(installed=(), enabled=["market"])


def test_native_settlement_and_rewards():
    cards = Cards()
    for accepted in (0,1):
        for fresh in (0,1):
            assert cards.run("work", held=10, accepted=accepted, fresh=fresh, award=2)["held_next"] == (
                12 if accepted and fresh else 10)
    for buying in (0,1):
        assert cards.run("market", cash=40, held=5, price=40, size=5, buying=buying) == dict(
            cash_after=0 if buying else 80, held_after=10 if buying else 0, admitted=1)
        assert not cards.run("market", cash=39, held=4, price=40, size=5, buying=buying)["admitted"]


def test_guest_fun_bucks_reopen_without_member_access(tmp_path):
    path = tmp_path / "ledger"
    bank = Bank(enabled=())

    def guest(command, player="one", turn="first"):
        return bank.guest_command(command, path=path, player=player, turn=turn)

    assert "Checking 215 · Savings 85" in guest("deposit 35")
    assert "Checking 215 · Savings 85" in guest("deposit 35")
    with pytest.raises(ValueError, match="already transferred"):
        guest("withdraw 2")
    assert "Checking 262 · Savings 38" in guest("withdraw 12", player="two")
    with pytest.raises(ValueError, match="cannot cover"):
        guest("withdraw 90", turn="overdraw")
    with pytest.raises(ValueError, match="Fun Bucks checking and savings"):
        guest("market holdings")
    bank = Bank(enabled=())
    assert "Checking 215 · Savings 85" in guest("balance")
    assert "Checking 262 · Savings 38" in guest("accounts", player="two")
    book = json.loads(path.read_text())
    assert book["orders"] == [] and "accounts" not in book


def test_safe_fabricator(tmp_path):
    from fabricator import fabricator_rack
    from server_os import PanelJobController
    from server_parts import export_panel_order_board
    from workbench import panel_orders_directory
    rack = fabricator_rack(cabled=False).build_graph()
    card = export_panel_order_board(rack["nodes"], tmp_path)
    manifests = json.loads((tmp_path / card["manifest"]).read_bytes())
    controller = PanelJobController(tmp_path, manifests)
    result = controller.submit(NAME)
    print(result, flush=True)
    order, = panel_orders_directory(tmp_path).iterdir()
    saved = json.loads((order / "order.json").read_bytes())
    names = {b["name"] for b in saved["boards"]}
    assert {job.design.name for job in layouts().values()} <= names
    assert (order / "sheet" / "jobs.json").is_file()
    assert controller.submit(NAME) == result
    jobs = controller.server.spooler.jobs
    assert len(jobs) == len(names)
    for _ in range(50000):
        controller.server.tick()
        if all(job.state in {"done", "failed"} for job in jobs):
            break
    print([(job.name, job.state) for job in jobs],flush=True)
    assert all(job.state == "done" for job in jobs), controller.status()
    assert controller.advance(0) == len(names)
    outputs = json.loads((order.parent.parent / "fabricator-outputs.json").read_bytes())
    assert {item["name"] for item in outputs["items"]} == names
