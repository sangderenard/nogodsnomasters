"""Firmware for the rack bridge. SpeakToMe owns both service contracts."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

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
