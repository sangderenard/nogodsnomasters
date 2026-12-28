"""Replay an authorized, retained Studio result against a disposable Safe."""
import hashlib
import json
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import pytest


@pytest.mark.skipif(not all(os.environ.get(k) for k in ("TRUE_BLANK_MARKET_TEST_CABINET", "STUDIO_WORK_RECEIPT")),
                    reason="requires a real cabinet export and retained work contract")
def test_committed_work(tmp_path):
    from house_safe_service import PlayerSafe
    from meowdoku import studio_product_nodus as studio
    from safe_market import contracts, held
    d = Path(os.environ["STUDIO_WORK_RECEIPT"])
    receipt = json.loads((d / "receipt.json").read_bytes())
    assert receipt["fifo_accepted"] and receipt["windows_producer_commit_count"] == 1
    assert receipt["decision_flushed"]
    raw = (d / "oracle-result-envelope.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == receipt["envelope_sha256"]
    envelope = json.loads(raw)
    request = json.loads((d / "request-descriptor.json").read_bytes())
    result = envelope["identity"]
    contract = tuple(request["contract"])
    handle = int(receipt["result_handle_hex"], 16)
    host = request["worker"]
    assert host == result["host"] == receipt["oracle_worker"]
    assert result["generation"] == receipt["generation"]
    route = contract + (result["generation"], host, result["deadline"], handle)
    _, payload = studio.nodus_modules(Path(studio.DEFAULT_NODUS_TOOLS))
    results = payload.PayloadStore(d / "results")
    image = (d / "seed-1-linear.npz").read_bytes()
    assert hashlib.sha256(image).hexdigest() == receipt["product_sha256"]

    def accept(product):
        from base64 import b64decode
        assert product["sha256"] == receipt["product_sha256"]
        assert b64decode(product["blob"], validate=True) == image
        return 1

    def producer():
        return studio.StudioProductProducer(contract, prefix=request["prefix"], results=results, commit=accept)

    ledger = tmp_path / "game-orders.json"
    safe = PlayerSafe(ledger, os.environ["TRUE_BLANK_MARKET_TEST_CABINET"])
    actor = "isolated-verified-work"
    safe.bank.command("balance", player=actor, path=ledger, turn=None)
    work = producer()
    seat = dict(player=actor, session=41, host=host,
                authorize=lambda p, s, h: (p,s,h) == (actor,41,host))
    with pytest.raises(PermissionError):
        safe.assign_work(work, **{**seat, "host":host+1})
    settle = safe.assign_work(work, **seat)
    assert settle() == 0
    work.admitted(contract[0])
    assert settle() == 0
    assert work.route(route) == 1
    with ThreadPoolExecutor(max_workers=4) as pool:
        rewards = list(pool.map(lambda _: settle(), range(8)))
    terms = contracts()["coin"]
    assert sorted(rewards) == [0]*7 + [terms["coins_per_commit"]]
    assert work.route(route) == 1 and settle() == 0
    reopened = PlayerSafe(ledger, os.environ["TRUE_BLANK_MARKET_TEST_CABINET"])
    with pytest.raises(ValueError, match="already paid"):
        reopened.assign_work(producer(), **seat)
    book = json.loads(ledger.read_bytes())
    assert len(book["work_awards"]) == 1
    assert held(book["accounts"][actor], actor, terms) == terms["coins_per_commit"]
    assert book["orders"] == []
