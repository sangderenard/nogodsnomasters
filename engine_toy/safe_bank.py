"""Server bindings for the Safe. Only the compiled CPU law decides debits and interest."""
import json
import secrets
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import house_stock
import office_store
from safe_cards import Cards, PRODUCT, SLOTS

SETTINGS = Path(__file__).parent / "maps/true-blank-economy.json"


def cents(amount):
    return int((Decimal(str(amount)) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def usd(value):
    return f"{value / 100:.2f} USD"


def _rate(value):
    if type(value) is not int or not 0 <= value <= 10000:
        raise ValueError("Expected a game rate in whole basis points from 0 to 10000")
    return value


class Bank:
    def __init__(self, product=PRODUCT, settings=SETTINGS, *, enabled=SLOTS):
        self.cards = Cards(product, enabled)
        self.settings = s = json.loads(Path(settings).read_text(encoding="utf-8"))
        if not s["occupational_unions"] or "member" not in s["accounts"]:
            raise ValueError("The Safe requires an occupational credit union and member terms")
        for plan in s["accounts"].values():
            _rate(plan["annual_bp"])
            if plan["interest"] not in ("none", "simple", "daily-compound") or (
                    plan["interest"] == "none" and plan["annual_bp"]):
                raise ValueError("Unknown or inconsistent account terms")
        for region in s["regions"].values():
            if not (-90 <= region["latitude_deg"] <= 90 and -180 <= region["longitude_deg"] <= 180):
                raise ValueError("Invalid game geography")
            tax = s["tax_codes"][region["tax_code"]]
            _rate(tax["rate_bp"])
            if type(tax["include_duty"]) is not bool:
                raise ValueError("Tax base requires an explicit duty inclusion setting")
        self.routes = {}
        dest = s["regions"][s["destination"]]
        tax = s["tax_codes"][dest["tax_code"]]
        for group, source in s["sourcing"].items():
            origin = s["regions"][source["region"]]
            duty = (0 if origin["territory"] == dest["territory"] else
                    _rate(s["tariffs_bp"][dest["territory"]][origin["territory"]][group]))
            for key in source["forms"]:
                if key in self.routes:
                    raise ValueError(f"Ambiguous source for {key}")
                self.routes[key] = dict(edition=s["edition"], supplier=house_stock.SUPPLIER,
                                        origin=dict(region=source["region"], **origin),
                                        destination=dict(region=s["destination"], **dest),
                                        tariff_class=group, duty_bp=duty, tax_bp=tax["rate_bp"],
                                        tax_duty=tax["include_duty"])
        if set(self.routes) != set(house_stock.FORMS):
            raise ValueError("Every mill form must have an origin")

    def guest_command(self, command, *, path, player, turn):
        """Move fictional funds between the two pockets of an admitted guest."""
        words = command.lower().split()
        transfer = words[:1] in (["deposit"], ["withdraw"])
        if transfer:
            if (not turn or len(words) != 2 or not words[1].isascii() or
                    not words[1].isdecimal() or not 0 < int(words[1]) <= 1000000):
                raise ValueError("Use deposit <whole Fun Bucks> or withdraw <whole Fun Bucks>.")
        elif words not in (["safe"], ["menu", "safe"], ["balance"], ["safe", "balance"], ["accounts"]):
            raise ValueError("The guest Safe offers Fun Bucks checking and savings.")
        with office_store._purchase_lock:
            book = office_store._purchase_book(path)
            accounts = book.setdefault("guest_accounts", {})
            changed = player not in accounts
            if changed:
                opening = self.settings["guest_fun_bucks"]
                accounts[player] = dict(checking=opening["checking"], savings=opening["savings"], transfers={})
            account = accounts[player]
            if transfer:
                verb, quantity = words
                amount = int(quantity)
                prior = account["transfers"].get(turn)
                if prior is not None and prior != [verb, amount]:
                    raise ValueError("This turn already transferred Fun Bucks.")
                if prior is None:
                    source, target = ("checking", "savings") if verb == "deposit" else ("savings", "checking")
                    result = self.cards.run("core", spent=0, replay=0, occupied=0,
                                            opening=100 * account[source], earned=0, charge=100 * amount,
                                            ordinal=0, payer=0, amount=0, owner=0, turn=0, same=0)
                    if result["approved"] != 1:
                        raise ValueError(f"Your {source} account cannot cover {amount} Fun Bucks.")
                    account[source] -= amount
                    account[target] += amount
                    account["transfers"][turn] = [verb, amount]
                    changed = True
            if changed:
                office_store._save_book(book, path)
            return (f"Fun Bucks · Checking {account['checking']} · Savings {account['savings']}. "
                    "Use deposit <amount> to save or withdraw <amount> to move it back.")

    def scan(self, account, orders, player, today, *, turn=None, lines=None, number=None, charge=0):
        """Only fitted chips can issue a price, accrue interest or admit a debit."""
        run = self.cards.run
        route = {}
        if lines:
            key, = lines
            charge = run("stock", unit_usd=house_stock.FORMS[key][4], quantity=lines[key])["subtotal_cents"]
            if "region" in self.cards.enabled:
                route = self.routes[key]
        if type(charge) is not int or charge < 0 or charge * 20000 >= 2**53:
            raise ValueError("Order exceeds the Safe's exact range")
        pricing = dict(route, subtotal_cents=charge, tax_cents=0, duty_cents=0, total_cents=charge)
        if route:
            pricing.update(run("region", subtotal=charge, duty_bp=route["duty_bp"],
                               tax_bp=route["tax_bp"], tax_duty=route["tax_duty"]))
        opening = cents(office_store.SAFE_CURRENCY_USD)
        state = dict(spent=0, replay=0, occupied=0)
        for i, saved in enumerate(orders, 1):
            row = run("core", **state, opening=opening, earned=account["earned"], charge=0,
                      ordinal=i, payer=saved.get("paid_by") == player,
                      amount=cents(saved["price_usd"]), owner=saved["owner"] == f"stock order {number}",
                      turn=turn is not None and saved.get("player_turn") == turn,
                      same=saved.get("kind") == "raw stock" and saved.get("lines") == lines)
            state = {k: row[k + "_next"] for k in state}
        if today < account["day"]:
            raise ValueError("Safe clock predates the last posting")
        terms = account["terms"]
        if "interest" in self.cards.enabled and terms["annual_bp"]:
            for _ in range(account["day"], today):
                if (opening - state["spent"] + account["earned"]) * terms["annual_bp"] >= 2**53 - 3650000:
                    raise ValueError("Balance exceeds the Safe's exact range")
                day = run("interest", principal=opening - state["spent"], capitalized=account["capitalized"],
                          earned=account["earned"], compound=terms["interest"] == "daily-compound",
                          annual_bp=terms["annual_bp"], remainder=account["remainder"])
                account.update(earned=day["earned_next"], remainder=day["remainder_next"])
        account["day"] = today
        result = run("core", **state, opening=opening, earned=account["earned"], charge=pricing["total_cents"],
                     ordinal=0, payer=0, amount=0, owner=0, turn=0, same=0)
        return result, pricing

    def command(self, command, *, path, player, turn, today=None):
        from src.compiler.abstract_ui_tools import EntityInventory
        if not player or "\0" in player or len(player.encode()) >= 64 or path is None:
            raise ValueError("The Safe requires a player and an instance ledger")
        words = command.lower().split()
        if words[:1] == ["safe"]:
            words = words[1:] or ["balance"]
        if not words:
            raise ValueError("Enter a Safe command")
        if words[0] in ("buy", "order", "quote", "stock") and "stock" not in self.cards.enabled:
            raise ValueError("The stock card is absent or switched off")
        if words[0] in ("accounts", "choose") and "interest" not in self.cards.enabled:
            raise ValueError("The interest card is absent or switched off")
        if today is None:
            today = datetime.now(timezone.utc).date().toordinal()
        with office_store._purchase_lock:
            book = office_store._purchase_book(path)
            orders = book["orders"]
            accounts = book.setdefault("accounts", {})
            new = player not in accounts
            if new:
                accounts[player] = dict(union=secrets.choice(self.settings["occupational_unions"]),
                                        plan="member", terms=self.settings["accounts"]["member"],
                                        day=today, earned=0, capitalized=0, remainder=0, changes=[])
            account = accounts[player]
            changed = new or account["day"] != today
            plans = self.settings["accounts"]
            summary = ""
            purchase = words[0] in ("buy", "order")
            lines = number = None
            if purchase or words[0] == "quote":
                if len(words) != 3:
                    raise ValueError("Use buy <count> <form>, order <form> <count>, or quote <count> <form>")
                key, count = words[1:] if words[0] == "order" else words[:0:-1]
                if key not in self.routes or not count.isascii() or not count.isdecimal() or not 0 < int(count) <= 0x7fffffff:
                    raise ValueError("Order a positive whole quantity of a mill form")
                lines = {key: int(count)}
                number = str(1 + max((int(o["owner"][12:]) for o in orders
                                      if o["owner"].startswith("stock order ") and o["owner"][12:].isdigit()), default=0))
            if (purchase or words[0] == "choose") and not turn:
                raise ValueError("A purchase or account change requires a retry-safe request ID")
            prior = next((c for c in account["changes"] if c["turn"] == turn), None)
            if prior and (purchase or (words[0] == "choose" and words[1:] != [prior["to"]])):
                raise ValueError("This turn already changed another account setting")
            result, pricing = self.scan(account, orders, player, today, turn=turn, lines=lines, number=number)
            replay = result["replay_next"]
            if words == ["accounts"]:
                summary = "\n".join(f"{name}  {terms['annual_bp']/100:.2f}% APR  {terms['interest']}"
                                    for name, terms in plans.items()) + "\nUse choose <account>. "
            elif words[0] == "choose":
                if len(words) != 2 or words[1] not in plans:
                    raise ValueError("Use accounts to see the available plans")
                if replay:
                    raise ValueError("This turn already paid for a purchase")
                if not prior:
                    name = words[1]
                    # Settle the old plan first. Re-selecting it cannot capitalize simple interest.
                    if name != account["plan"] or plans[name] != account["terms"]:
                        account["capitalized"] = account["earned"]
                    account["changes"].append(dict(turn=turn, day=today, previous=account["plan"],
                                                   old_terms=account["terms"], to=name, terms=plans[name],
                                                   earned=account["earned"]))
                    account.update(plan=name, terms=plans[name])
                    changed = True
            elif words == ["stock"]:
                summary = "\n".join(f"{k}  {v[4]:.2f} USD per {v[3]}  {self.routes[k]['origin']['region']}"
                                    for k, v in house_stock.FORMS.items()) + "\nUse quote <count> <form>. "
            elif lines:
                if purchase:
                    if replay < 0:
                        raise ValueError("This purchase turn already paid for a different order")
                    if replay:
                        saved = orders[replay - 1]
                        pricing = saved.get("pricing")
                    else:
                        if result["occupied_next"]:
                            raise ValueError("Stock order number already reserved")
                        if result["approved"] != 1:
                            raise ValueError(f"The safe cannot cover {usd(pricing['total_cents'])} of stock")
                        shelf = EntityInventory("Delivery shelf", "office")
                        _, records = house_stock.deliver_stock_order(shelf, number, lines, provenance=pricing if "origin" in pricing else None)
                        saved = office_store._stock_receipt(number, lines, pricing["total_cents"]/100,
                                                            player, turn, records)
                        saved.update(pricing=pricing, account=account["plan"], day=today)
                        orders.append(saved)
                        changed = True
                        result, _ = self.scan(account, orders, player, today)
                    summary = (f"{saved['owner']} paid {saved['price_usd']:.2f} USD for {lines[key]} {key}, "
                               f"heat {saved['stock_records'][0]['heat']}. ")
                if pricing and "origin" not in pricing:
                    summary += f"Goods total {usd(pricing['total_cents'])}. "
                if pricing and "origin" in pricing:
                    origin = pricing["origin"]
                    summary += (f"{origin['region']} ({origin['latitude_deg']}, {origin['longitude_deg']}) "
                                f"to {pricing['destination']['region']}. Goods {usd(pricing['subtotal_cents'])}, "
                                f"tariff {usd(pricing['duty_cents'])}, {pricing['destination']['tax_code']} tax "
                                f"{usd(pricing['tax_cents'])}, total {usd(pricing['total_cents'])}. ")
            elif words != ["balance"]:
                raise ValueError("Use balance, accounts, choose, stock, quote, buy or order")
            if changed:
                office_store._save_book(book, path)
            if "interest" not in self.cards.enabled:
                return summary + f"Safe balance {usd(result['balance_cents'])}. Interest card offline."
            return (summary + f"{account['union']} · {account['plan']} "
                    f"({account['terms']['annual_bp']/100:.2f}% APR, {account['terms']['interest']}). "
                    f"Interest posted {usd(account['earned'])}. Safe balance {usd(result['balance_cents'])}.")
