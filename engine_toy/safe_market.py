"""Game-only custody on the Safe. Public data has no broker or withdrawal access."""
from collections import deque
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import secrets
import threading

from meowdoku import market_data, paper_arena, paper_mock
from src.compiler.abstract_ui_tools import EntityInventory, InventoryItem
import office_store
from safe_bank import usd

TERMS = Path(__file__).parent / "maps/true-blank-markets.json"
_depth = deque(maxlen=12)
_lock = threading.Lock()


def contracts():
    markets = json.loads(TERMS.read_bytes())
    btc, coin = markets["btc"], markets["coin"]
    if (btc["venue"], btc["settlement"], btc["symbol"], btc["units"]) != (
            "alpaca-public-depth", "virtual", market_data.CRYPTO, paper_mock.SATS_PER_UNIT):
        raise ValueError("No admitted public price source for this asset")
    if (coin["venue"], coin["settlement"], coin["units"], coin["markup_bp"], coin["fee_bp"]) != (
            "participant_book", "inventory", 1, 0, 0) or btc["asset"] == coin["asset"]:
        raise ValueError("The private coin requires a separate fee-free participant book")
    if not 0 < btc["quote_seconds"] <= 30 or type(coin["coins_per_commit"]) is not int or coin["coins_per_commit"] <= 0:
        raise ValueError("Invalid Safe market terms")
    return markets


def inventory(account, player):
    bag = EntityInventory("Safe/" + player, player)
    for item in account.get("assets", []):
        bag = bag.add(InventoryItem(**{**item, "properties":tuple(map(tuple, item["properties"]))}))
    return bag


def held(account, player, terms):
    return next((item.quantity for item in inventory(account, player).items
                 if item.stack_key == terms["asset"]), 0)


def deliver(account, player, terms, amount):
    bag = inventory(account, player)
    asset = terms["asset"]
    entity = f"{bag.identity}/{asset}"
    if held(account, player, terms):
        bag = bag.remove("held:" + entity)
    if amount:
        bag = bag.add(InventoryItem("held:" + entity, entity, terms["symbol"], stack_key=asset,
             quantity=amount, maximum_stack=2**53-1, properties=(("settlement", terms["settlement"]),
             ("units", terms["units"]), ("venue", terms["venue"]))))
    account["assets"] = [asdict(item) for item in bag.items]


def _depth_view(depth, waterfall):
    with _lock:
        if not _depth or _depth[-1]["t"] != depth["t"]:
            _depth.append(depth)
        samples = list(_depth)
    if waterfall:
        lines = ["BTC/USD depth • UTC     best bid     best ask   BTC in nearest five levels (bid | ask)"]
        for sample in samples:
            sizes = [sum(Decimal(str(x["s"])) for x in sample[k][:5]) for k in ("b", "a")]
            lines.append(f"{sample['t'][11:19]}  {sample['b'][0]['p']:12.2f}  {sample['a'][0]['p']:12.2f}   "
                         f"{sizes[0]:.6f} | {sizes[1]:.6f}")
        return "\n".join(lines+["Each fresh book request adds a row."])
    return "\n".join(["BTC/USD virtual • Alpaca  " + depth["t"], " Bid USD      BTC        Ask USD      BTC"] +
       [f"{b['p']:9.2f}  {b['s']:10.8f}   {a['p']:9.2f}  {a['s']:10.8f}" for b,a in zip(depth["b"][:6],depth["a"][:6])])


def command(bank, text, *, path, player, turn, authorize):
    if "market" not in bank.cards.enabled or not authorize():
        raise ValueError("Market card or player unavailable")
    markets = contracts()
    terms = markets["btc"]
    words = text.lower().split()[1:]
    if words[:1] == ["btc"]:
        words = words[1:]
    if not words or words == ["help"]:
        return ("Virtual BTC/USD only. Use btc book, btc waterfall, btc buy 0.001 or btc sell 0.001. "
                "Review the quoted game USD before confirming. Use market holdings or market coin.")
    if words == ["coin"]:
        return ("Meowdoku coin • inventory only • no fees. Earned for committed Nodus work. "
                "Shared order book offline. No orders accepted.")
    quote = None
    try:
        if words[0] in ("book", "waterfall", "buy", "sell"):
            if words[0] in ("buy", "sell"):
                if len(words) != 2 or not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,8})?", words[1]):
                    raise ValueError("Enter a BTC quantity with at most eight decimal places")
                amount = int(Decimal(words[1]) * terms["units"])
                if amount <= 0:
                    raise ValueError("Enter a positive BTC quantity")
            depth = market_data.public_btc_book()
            if not authorize():
                raise ValueError("Seat no longer admitted")
            screen = _depth_view(depth, words[0] == "waterfall")
            if words[0] in ("book", "waterfall"):
                return screen
            quote = paper_mock.depth_quote(depth, words[0], amount, terms["markup_bp"], terms["fee_bp"])
    except (market_data.MarketError, paper_arena.ArenaError) as error:
        raise ValueError(str(error)) from None
    if not authorize():
        raise ValueError("Seat no longer admitted")
    now = datetime.now(timezone.utc)
    today = now.date().toordinal()
    with office_store._purchase_lock:
        bank.command("balance", path=path, player=player, turn=None, today=today)
        ledger = office_store._purchase_book(path)
        account = ledger["accounts"][player]
        owned = held(account, player, terms)
        if words == ["holdings"]:
            coins = held(account, player, markets["coin"])
            return f"Your Safe inventory • {coins} Meowdoku coin • {owned/terms['units']:.8f} virtual BTC"
        if words == ["cancel"]:
            account.pop("quote", None)
            office_store._save_book(ledger, path)
            return "Virtual quote cleared."
        if quote:
            token = secrets.token_hex(6)
            expiry = min(now.timestamp() + terms["quote_seconds"], market_data.book_timestamp(quote["book_time"]).timestamp()+30)
            account["quote"] = dict(token=token, quote=quote, terms=terms, expires=expiry)
            office_store._save_book(ledger, path)
            return (f"Virtual {quote['side']} {words[1]} BTC • {len(quote['levels'])} levels. "
                    f"Gross {usd(quote['gross_cents'])}, markup {usd(quote['markup_cents'])}, "
                    f"fee {usd(quote['fee_cents'])}, total {usd(quote['cash_cents'])} game funds. "
                    f"Use btc confirm {token} by {datetime.fromtimestamp(expiry,timezone.utc):%H:%M:%S} UTC or btc cancel.")
        if len(words) != 2 or words[0] != "confirm" or not turn:
            raise ValueError("Use btc help")
        token = words[1]
        for prior in ledger["orders"]:
            if prior.get("paid_by") != player:
                continue
            if prior.get("quote_token") == token:
                return prior["receipt"]
            if prior.get("player_turn") == turn:
                raise ValueError("This turn already settled a different order")
        pending = account.get("quote", {})
        if (pending.get("token") != token or pending["terms"] != terms or pending["expires"] <= now.timestamp()
                or any(c["turn"] == turn for c in account["changes"])):
            raise ValueError("Quote missing, expired or no longer valid. Request a fresh quote.")
        fill = pending["quote"]
        buying = fill["side"] == "buy"
        cash = fill["cash_cents"]
        summary,_ = bank.scan(account,ledger["orders"],player,today,turn=turn,charge=cash if buying else 0)
        gate = bank.cards.run("market", cash=summary["balance_cents"], held=owned, price=cash,
                              size=fill["sats"], buying=buying)
        if not gate["admitted"] or not summary["approved"]:
            raise ValueError("Insufficient game cash or virtual holdings")
        try:
            totals = paper_mock.settle_depth(fill,summary["balance_cents"],owned,
                account.get("cost_cents",0),account.get("realized_cents",0))
        except paper_arena.ArenaError as error:
            raise ValueError(str(error)) from None
        if (gate["cash_after"], gate["held_after"]) != (totals["cash_cents"], totals["held_sats"]):
            raise ValueError("Safe settlement does not reconcile")
        deliver(account, player, terms, totals["held_sats"])
        account.update(cost_cents=totals["cost_cents"],realized_cents=totals["realized_cents"])
        account.pop("quote")
        receipt = (f"Virtual {fill['side']} settled. {totals['held_sats']/terms['units']:.8f} BTC held. "
                   f"Safe balance {usd(totals['cash_cents'])}.")
        ledger["orders"].append(dict(owner="virtual BTC " + token, kind="virtual fill", paid_by=player,
             price_usd=(cash if buying else -cash)/100, player_turn=turn, quote_token=token, fill=fill,
             terms=terms, receipt=receipt, day=today))
        office_store._save_book(ledger,path)
        return receipt
