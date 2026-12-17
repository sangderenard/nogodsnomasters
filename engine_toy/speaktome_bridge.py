"""Firmware for the rack bridge. SpeakToMe owns both service contracts."""

import base64
import json
import math
import os
from pathlib import Path
from urllib.parse import urlencode, urlsplit

REQUEST_BYTES = 8192
RESPONSE_BYTES = 196608
DEFAULT_ORIGIN = "https://home.speaktome.dev"
_connection = None


def _session():
    from speaktome_mcp.rest import Rest

    global _connection
    origin = os.environ.get("SPEAKTOME_RESIDENT_BASE", DEFAULT_ORIGIN)
    user = os.environ.get("SPEAKTOME_RESIDENT_USER")
    secret = os.environ.get("SPEAKTOME_RESIDENT_SECRET_FILE")
    if user and not secret:
        raise ValueError("Set SPEAKTOME_RESIDENT_SECRET_FILE for the Resident account")
    settings = origin, user, secret
    if _connection is None or _connection[0] != settings:
        _connection = (settings, Rest(*settings), None)
    return _connection


# An agent drives the Resident by sending relay packages of kind ORDER_KIND to the Resident's relay address
# (SPEAKTOME_RESIDENT_RELAY); each receipt goes back to the sender's address as a package of kind RECEIPT_KIND.
# SPEAKTOME_RESIDENT_DRIVERS, when set, lists the sender addresses allowed to drive.
ORDER_KIND, RECEIPT_KIND = "avatar-order", "avatar-receipt"
AVATAR_OPS = {"pose": 0, "look": 2, "use": 3, "walk": 5, "stop": 6, "dial": 10}
AVATAR_FIELDS = {"pose": (), "look": ("dx", "dy"), "use": (), "stop": (), "walk": ("x", "z", "stance"),
                 "dial": ("control", "value")}
MAX_WALK_S = 30.


def avatar_order(text):
    """One order package's text -> (op, seconds, four parameters), or a refusal string."""
    try:
        order = json.loads(text)
    except ValueError:
        return "not JSON"
    if not isinstance(order, dict) or order.get("op") not in AVATAR_OPS:
        return "op must be one of " + ", ".join(AVATAR_OPS)
    op = order["op"]
    names = AVATAR_FIELDS[op]
    extra = set(order) - {"op", "seconds", *names}
    if extra:
        return "unknown fields " + ", ".join(sorted(extra))
    values = [order.get(name, 0) for name in names]
    seconds = order.get("seconds", 0) if op == "walk" else 0
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in [*values, seconds]):
        return "every value must be a finite number"
    if op == "walk" and not 0 < seconds <= MAX_WALK_S:
        return f"walk needs 0 < seconds <= {MAX_WALK_S:g}"
    return AVATAR_OPS[op], float(seconds), [float(v) for v in values] + [0.] * (4 - len(values))


def _avatar(rest, request):
    """Send the receipts the shell hands over, then read new orders. The reply is lines the shell reads:
    AFTER <id>, then ORDER <id> <from> <op> <seconds> <p0> <p1> <p2> <p3>, or REFUSED <id> <from> <why>."""
    address = int(os.environ.get("SPEAKTOME_RESIDENT_RELAY", "0") or 0)
    after = request.get("after", 0)
    receipts = request.get("receipts", [])
    if address <= 0 or not isinstance(after, int) or not isinstance(receipts, list):
        raise ValueError("Set SPEAKTOME_RESIDENT_RELAY to the Resident's relay address")
    drivers = {d.strip() for d in os.environ.get("SPEAKTOME_RESIDENT_DRIVERS", "").split(",") if d.strip()}
    for receipt in receipts:
        if not isinstance(receipt, dict) or not str(receipt.get("to", "")).isdigit():
            continue
        rest.call("/api/relay/send", {"address": address, "to": str(receipt["to"]), "kind": RECEIPT_KIND,
                                      "text": json.dumps(receipt.get("receipt"), separators=(",", ":"))}, timeout=5)
    got = rest.call("/api/relay/receive?" + urlencode({"address": address, "after": after, "limit": 32}), timeout=5)
    lines = [f"AFTER {int(got.get('after', after))}"]
    for package in got.get("packages", ()):
        sender = str(package.get("from", ""))
        if package.get("kind") != ORDER_KIND or not sender.isdigit():
            continue
        ident = int(package["id"])
        if drivers and sender not in drivers:
            lines.append(f"REFUSED {ident} {sender} this address may not drive the Resident")
            continue
        parsed = avatar_order(base64.b64decode(package.get("body_base64", "")).decode("utf-8", "replace"))
        if isinstance(parsed, str):
            lines.append(f"REFUSED {ident} {sender} {parsed}")
        else:
            op, seconds, params = parsed
            lines.append(f"ORDER {ident} {sender} {op} {seconds!r} " + " ".join(repr(v) for v in params))
    return {"avatar": "\n".join(lines)}


def _dispatch(order):
    global _connection
    if not isinstance(order, dict):
        raise ValueError("Expected a service request object")
    settings, rest, mcp = _session()
    if order.keys() == {"mcp"}:
        if mcp is None:
            from speaktome_mcp.server import Server

            mcp = Server(rest)
            _connection = settings, rest, mcp
        result = mcp.handle(order["mcp"])
        notices = mcp.outbox[:]
        mcp.outbox.clear()
        return {"mcp": result, "notifications": notices}
    if order.keys() == {"avatar"} and isinstance(order["avatar"], dict):
        return _avatar(rest, order["avatar"])
    if order.keys() == {"rest"} and isinstance(order["rest"], dict):
        request = order["rest"]
        path = request.get("path", "")
        method = request.get("method", "GET")
        body = request.get("body")
        if (not isinstance(path, str) or not path.startswith("/api/") or urlsplit(path).fragment
                or method not in ("GET", "POST") or (method == "GET" and body is not None)):
            raise ValueError("Expected a SpeakToMe /api/ GET or POST")
        payload, _ = rest.call(path, body, timeout=5, raw_limit=RESPONSE_BYTES-128, method=method)
        return {"rest": json.loads(payload)}
    raise ValueError("Expected one MCP message or REST request")


def exchange(request, serial, response, completed):
    if serial == completed:
        return response, completed
    from speaktome_mcp.rest import RestError

    try:
        result = _dispatch(json.loads(request.rstrip(b"\0")))
    except RestError as error:
        result = {"error": error.message, "status": error.status}
    except (ValueError, OSError):
        result = {"error": "Invalid service request or Resident account configuration"}
    encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()
    if len(encoded) > len(response):
        encoded = b'{"error":"Reply exceeds the bridge buffer"}'
    return encoded.ljust(len(response), b"\0"), serial


def board_product(firmware, board, folder):
    """Export the placed chip with the standard Python-row ABI and table fields."""
    import pcb

    if pcb.python_callable(firmware) is not exchange:
        raise ValueError("The SpeakToMe board has the wrong firmware")
    root = Path(folder) / "speaktome-bridge"
    root.mkdir(parents=True, exist_ok=True)
    descriptor = root / "work.pyrow"
    descriptor.write_text(pcb.python_row_descriptor(firmware, board, str(Path(__file__).resolve())),
                          encoding="utf-8")
    schema = root / "Bridge.table-class.txt"
    schema.write_text("nodus.table-class.v1\nclass SpeakToMeBridge\n" + "".join(
        f"field {pin.name} {('uint8' if pin.signal.element == 'bool' else 'int64')} {pin.signal.lanes}\n"
        for pin in firmware.pins), encoding="utf-8")
    return {"descriptor": descriptor.relative_to(folder).as_posix(),
            "class": schema.relative_to(folder).as_posix()}
