"""The bridge's avatar verb: relay order packages in, plain lines out, receipts sent back to their senders."""
import base64
import json

import pytest

import speaktome_bridge as bridge


class FakeRest:
    def __init__(self, packages):
        self.packages, self.sent = packages, []

    def call(self, path, body=None, timeout=40, raw_limit=None, *, method=None, headers=None):
        if path == "/api/relay/send":
            self.sent.append(body)
            return {"sent": True}
        assert path.startswith("/api/relay/receive?")
        return {"after": max((p["id"] for p in self.packages), default=0), "packages": self.packages}


def package(ident, sender, order, kind=bridge.ORDER_KIND):
    text = order if isinstance(order, str) else json.dumps(order)
    return {"id": ident, "from": sender, "kind": kind, "body_base64": base64.b64encode(text.encode()).decode()}


@pytest.mark.parametrize("order", [
    {"op": "pose"}, {"op": "look", "dx": 40, "dy": -3}, {"op": "use"}, {"op": "stop"},
    {"op": "walk", "seconds": 2.5, "x": 0, "z": 1, "stance": 0}, {"op": "dial", "control": 2, "value": .5}])
def test_every_operation_becomes_one_order_line(monkeypatch, order):
    monkeypatch.setenv("SPEAKTOME_RESIDENT_RELAY", "47701")
    monkeypatch.delenv("SPEAKTOME_RESIDENT_DRIVERS", raising=False)
    lines = bridge._avatar(FakeRest([package(9, "47702", order)]), {"after": 0})["avatar"].split("\n")
    assert lines[0] == "AFTER 9"
    fields = lines[1].split()
    assert fields[:4] == ["ORDER", "9", "47702", str(bridge.AVATAR_OPS[order["op"]])]
    assert len(fields) == 9 and all(float(v) == float(v) for v in fields[4:])


@pytest.mark.parametrize("order", [
    "not json", {"op": "fly"}, {"op": "walk", "seconds": 0, "x": 0, "z": 1},
    {"op": "walk", "seconds": 999, "x": 0, "z": 1}, {"op": "look", "dx": "left"}, {"op": "use", "target": 3}])
def test_bad_orders_are_refused_with_a_reason(monkeypatch, order):
    monkeypatch.setenv("SPEAKTOME_RESIDENT_RELAY", "47701")
    monkeypatch.delenv("SPEAKTOME_RESIDENT_DRIVERS", raising=False)
    line = bridge._avatar(FakeRest([package(4, "47702", order)]), {"after": 0})["avatar"].split("\n")[1]
    assert line.startswith("REFUSED 4 47702 ") and len(line.split()) > 3


def test_only_listed_drivers_drive_and_other_kinds_are_ignored(monkeypatch):
    monkeypatch.setenv("SPEAKTOME_RESIDENT_RELAY", "47701")
    monkeypatch.setenv("SPEAKTOME_RESIDENT_DRIVERS", "47702")
    rest = FakeRest([package(1, "47703", {"op": "use"}), package(2, "47702", {"op": "use"}),
                     package(3, "47702", "hello", kind="datagram")])
    lines = bridge._avatar(rest, {"after": 0})["avatar"].split("\n")
    assert lines[1].startswith("REFUSED 1 47703") and lines[2].startswith("ORDER 2 47702") and len(lines) == 3


def test_receipts_go_back_to_their_senders(monkeypatch):
    monkeypatch.setenv("SPEAKTOME_RESIDENT_RELAY", "47701")
    rest = FakeRest([])
    receipt = {"order": 2, "result": 0, "room": 3, "feet": [1., 0., 2.], "yaw": .5, "eye": 1.6}
    bridge._avatar(rest, {"after": 2, "receipts": [{"to": "47702", "receipt": receipt}]})
    assert rest.sent == [{"address": 47701, "to": "47702", "kind": bridge.RECEIPT_KIND,
                          "text": json.dumps(receipt, separators=(",", ":"))}]


def test_without_a_relay_address_the_verb_refuses(monkeypatch):
    monkeypatch.delenv("SPEAKTOME_RESIDENT_RELAY", raising=False)
    with pytest.raises(ValueError):
        bridge._avatar(FakeRest([]), {"after": 0})
