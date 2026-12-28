"""Opt-in public depth, virtual custody only. Use the exported True Blank cabinet."""
import json
import os
import re

import pytest


@pytest.mark.skipif(not os.environ.get("TRUE_BLANK_MARKET_TEST_CABINET"),
                    reason="requires an exported cabinet and access to public market depth")
def test_virtual_round_trip(tmp_path):
    from house_safe_service import PlayerSafe
    from house_text_terminal import SEAT, ORDER, LENGTH

    ledger = tmp_path / "game-purchases.json"
    cabinet = os.environ["TRUE_BLANK_MARKET_TEST_CABINET"]
    safe = PlayerSafe(ledger, cabinet)
    session = 2**63 + 17

    def say(who, text, turn):
        packet = SEAT.pack(who.encode(), session) + ORDER.pack(turn, text.encode())
        with safe.pending(packet, lambda p,s: (p,s) == (who,session), str(turn)):
            reply = safe.reply(packet)
        assert reply[:SEAT.size+LENGTH.size] == packet[:SEAT.size+LENGTH.size]
        body = reply[SEAT.size+LENGTH.size:].partition(b"\0")[0].decode()
        print(who, body, flush=True)
        return body

    assert "Markets" in say("buyer", "safe", 1)
    assert "Virtual BTC" in say("buyer", "Markets", 2)
    assert "Waterfall" in say("buyer", "Virtual BTC", 3)
    assert "best bid" in say("buyer", "Waterfall", 4)
    for offset, side in enumerate(("buy", "sell"), 1):
        turn = 10*offset
        quote = say("buyer", f"btc {side} 0.001", turn)
        confirm = re.search(r"btc confirm [0-9a-f]{12}", quote)
        assert confirm, quote
        assert "Quote missing" in say("other", confirm[0], turn+1)
        receipt = say("buyer", confirm[0], turn+2)
        assert f"Virtual {side} settled" in receipt
        safe = PlayerSafe(ledger, cabinet)
        assert say("buyer", confirm[0], turn+3) == receipt
        assert len(json.loads(ledger.read_bytes())["orders"]) == offset
        assert ("0.00100000" if side == "buy" else "0.00000000") in say("buyer", "market holdings", turn+4)
        assert "0.00000000" in say("other", "market holdings", turn+5)
    orders = json.loads(ledger.read_bytes())["orders"]
    total = 6000000 - sum(round(100*order["price_usd"]) for order in orders)
    assert f"{total/100:.2f} USD" in say("buyer", "balance", 30)
    assert "60000.00 USD" in say("other", "balance", 31)
