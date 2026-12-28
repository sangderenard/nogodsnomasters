"""The office's equipment store and the house safe (owner, 2026-12-18).

"add to the office the ability to purchase upgraded equipment prebuilt for a drop in replacement, fastest way to fix
out of date machines, but costs the most money, and give the house a safe that carries currency and objects of value"

A racked machine not yet on its rack's IBM ring is faulted (studio_property.ring_findings). Converting it by hand is
cheap but slow; buying it prebuilt is the fastest fix and the dearest. A purchase is an order in the house's saved
purchases (STUDIO_PURCHASES, else house_purchases.json beside this file): the safe's cash pays for it, and the rack
that holds the machine builds it as the prebuilt unit, with its stack card PCB, its two IBM Data Connectors in its own
case behind a cover cut on its left side, and every board header carrying the ring's address and data circuit.
"""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock

import numpy as np

#: the safe as the house starts: currency, and objects of value with what each is worth (USD)
SAFE_CURRENCY_USD = 60000.0
SAFE_VALUABLES = (
    {"kind": "gold bar", "count": 2, "each_usd": 9800.0},
    {"kind": "silver coin roll", "count": 6, "each_usd": 640.0},
    {"kind": "watch", "count": 1, "each_usd": 7200.0},
    {"kind": "bearer bond", "count": 3, "each_usd": 5000.0},
)

#: a prebuilt drop-in replacement costs this many times the machine's own build (parts and labour)
PREBUILT_PREMIUM = 3.0
#: the build of a racked machine: per rack unit, and per board inside it
BUILD_PER_UNIT_USD = 400.0
BUILD_PER_BOARD_USD = 900.0
BUILD_BASE_USD = 1200.0
_purchase_lock = RLock()


def purchases_path() -> Path:
    return Path(os.environ.get("STUDIO_PURCHASES") or Path(__file__).with_name("house_purchases.json"))


def _purchase_book(path: Path | None = None) -> dict:
    path = path or purchases_path()
    if not path.exists():
        return {"orders": []}
    return json.loads(path.read_text(encoding="utf-8"))


def load_orders(path: Path | None = None) -> list[dict]:
    return list(_purchase_book(path).get("orders", ()))


def save_orders(orders: list[dict], path: Path | None = None) -> None:
    path = path or purchases_path()
    with _purchase_lock:
        _save_book({**_purchase_book(path), "orders": orders}, path)


def _save_book(book: dict, path: Path) -> None:
    pending = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            pending = Path(stream.name)
            stream.write(json.dumps(book, indent=2, allow_nan=False) + "\n")
        os.replace(pending, path)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def player_scope(path: Path, graph: str) -> str:
    """Keep the first graph's player namespace with this instance's Safe.

    A graph server assigns a new served ID at each boot. Save keys must survive
    that change, while admission still checks the current live graph ID.
    """
    with _purchase_lock:
        book = _purchase_book(path)
        if not isinstance(book, dict):
            raise ValueError("Invalid Safe ledger")
        scope = book.get("player_scope", graph)
        if not isinstance(scope, str) or not scope or "\0" in scope or len(scope.encode()) > 512:
            raise ValueError("Invalid Safe player namespace")
        if "player_scope" not in book:
            _save_book({**book, "player_scope": scope}, path)
        return scope


def safe_ledger(orders: list[dict] | None = None, *, path: Path | None = None,
                player: str | None = None, opening_usd: float = SAFE_CURRENCY_USD) -> dict:
    """Read the Safe's shared ledger or the account of an already admitted player."""
    if player is not None:
        if not isinstance(player, str) or not player or "\0" in player or len(player.encode("utf-8")) >= 64:
            raise ValueError("Invalid admitted player identity")
        if orders is None and path is None:
            raise ValueError("A player Safe requires its instance's ledger path")
    if not math.isfinite(opening_usd) or opening_usd < 0:
        raise ValueError("Invalid Safe opening balance")
    if orders is None:
        book = _purchase_book(path)
        orders = book.get("orders", [])
        if player is not None:
            opening_usd += book.get("accounts", {}).get(player, {}).get("earned", 0) / 100
    spent = sum(float(order["price_usd"]) for order in orders if order.get("paid_by") == player)
    valuables = [dict(v, total_usd=v["count"] * v["each_usd"]) for v in SAFE_VALUABLES] if player is None else []
    return {"currency_usd": opening_usd - spent, "spent_usd": spent, "valuables": valuables,
            "valuables_usd": sum(v["total_usd"] for v in valuables)}


def prebuilt_price(units: int, boards: int) -> float:
    return PREBUILT_PREMIUM * (BUILD_BASE_USD + BUILD_PER_UNIT_USD * units + BUILD_PER_BOARD_USD * boards)


def catalogue(health: list[dict], nodes: list[dict]) -> list[dict]:
    """The office catalogue: every machine faulted for want of the ring, with its prebuilt drop-in's price."""
    by_name = {node["identity"]: node for node in nodes}
    bought = {order["owner"] for order in load_orders()}
    entries = []
    for machine in health:
        if not any(f["issue"].startswith("Ring:") for f in machine.get("findings", ())):
            continue
        owner = machine["machine"]
        prefix = owner + "/"
        mine = [n for name, n in by_name.items() if name.startswith(prefix)]
        units = max((n.get("rack", {}).get("units", 1) for n in mine if n.get("hull") == "front-panel"), default=1)
        boards = sum(len((n.get("pcb_machine") or {}).get("boards", ())) for n in mine)
        entries.append({"owner": owner, "units": units, "boards": boards,
                        "price_usd": prebuilt_price(units, boards), "ordered": owner in bought})
    return entries


def buy_prebuilt(entry: dict, path: Path | None = None) -> dict:
    """Order a catalogue entry's prebuilt drop-in, paid from the safe. Refused if it is already ordered or the safe
    cannot cover it. Returns the order."""
    with _purchase_lock:
        orders = load_orders(path)
        if any(order["owner"] == entry["owner"] for order in orders):
            raise ValueError(f"{entry['owner']} is already ordered")
        if safe_ledger(orders)["currency_usd"] < entry["price_usd"]:
            raise ValueError(f"The safe cannot cover {entry['price_usd']:.2f} USD for {entry['owner']}")
        order = {"owner": entry["owner"], "kind": "prebuilt drop-in", "price_usd": float(entry["price_usd"])}
        orders.append(order)
        save_orders(orders, path)
        return order


def buy_stock(lines: dict, order_id: str, path: Path | None = None, *, stock_records=(),
              player: str | None = None, opening_usd: float = SAFE_CURRENCY_USD,
              player_turn: str | None = None) -> dict:
    """Order raw stock from the mill (house_stock.FORMS), paid from the safe. Refused if the safe cannot cover it.
    Returns the order; house_stock.deliver_stock_order receives it."""
    import house_stock

    price = house_stock.stock_order_price(lines)
    if player is not None and path is None:
        raise ValueError("A player Safe requires its instance's ledger path")
    with _purchase_lock:
        orders = load_orders(path)
        if player_turn is not None:
            if not player or not player_turn:
                raise ValueError("A purchase turn requires a player and a request ID")
            for saved in orders:
                if saved.get("paid_by") == player and saved.get("player_turn") == player_turn:
                    if saved.get("kind") != "raw stock" or saved.get("lines") != lines:
                        raise ValueError("This purchase turn already paid for a different order")
                    return saved
        if any(order["owner"] == f"stock order {order_id}" for order in orders):
            raise ValueError(f"Stock order {order_id} was already purchased")
        if safe_ledger(orders, player=player, opening_usd=opening_usd)["currency_usd"] < price:
            raise ValueError(f"The safe cannot cover {price:.2f} USD of stock")
        order = _stock_receipt(order_id, lines, price, player, player_turn, stock_records)
        orders.append(order)
        save_orders(orders, path)
        return order


def _stock_receipt(order_id, lines, price, player, player_turn, stock_records):
    order = {"owner": f"stock order {order_id}", "kind": "raw stock", "lines": dict(lines), "price_usd": float(price)}
    if player is not None:
        order["paid_by"] = player
    if player_turn is not None:
        order["player_turn"] = player_turn
    if stock_records:
        order["stock_records"] = list(stock_records)
    return order


def player_safe_command(command: str, *, path: Path, player: str, turn: str | None, bank=None) -> str:
    """The fitted Safe accepts an authorized player turn and uses the compiled ledger."""
    if bank is None:
        from safe_bank import Bank
        bank = Bank()
    return bank.command(command, path=path, player=player, turn=turn)


def finish_price(material: str, area_m2: float) -> float:
    """A finish (a coat: enamel, paint, powder coat, plating, anodizing...) bought by the square metre of the surface
    it goes on: its coat's applied price (material_physics.COATS) by the area."""
    import material_physics

    if material not in material_physics.PHYSICS:
        raise ValueError(f"{material!r} is not a material the library knows")
    _, coat = material_physics.PHYSICS[material]
    if coat is None:
        raise ValueError(f"{material!r} has no coat: a finish is bought by area only as a coat")
    if not area_m2 > 0:
        raise ValueError("A finish needs the area it covers")
    return material_physics.COATS[coat].price_m2 * float(area_m2)


def buy_finish(part: str, material: str, area_m2: float, path: Path | None = None) -> dict:
    """Order a finish for a part (its identity in the house, or the scope of a machine: every part under it), by the
    square metre the library measured for it, paid from the safe. The next build draws the part in the finish, and the
    material library holds it as the part's material, its coat at the finish's thickness."""
    price = finish_price(material, area_m2)
    with _purchase_lock:
        orders = load_orders(path)
        if safe_ledger(orders)["currency_usd"] < price:
            raise ValueError(f"The safe cannot cover {price:.2f} USD of {material}")
        order = {"owner": part, "kind": "finish", "material": material, "area_m2": float(area_m2), "price_usd": price}
        orders.append(order)
        save_orders(orders, path)
        return order


def finishes(orders: list[dict] | None = None) -> dict[str, str]:
    """The finishes bought: part (or scope) -> material, the newest order for a part winning."""
    orders = load_orders() if orders is None else orders
    return {order["owner"]: order["material"] for order in orders if order.get("kind") == "finish"}


def finish_for(identity: str, bought: dict[str, str]) -> str | None:
    """The finish bought for a part: its own, else the nearest scope above it that has one."""
    at = identity
    while at:
        if at in bought:
            return bought[at]
        at = at.rpartition("/")[0]
    return None


def ordered(rack_identity: str, placement: str, orders: list[dict] | None = None) -> bool:
    """Whether the machine at `placement` in rack `rack_identity` was bought prebuilt: the order names the machine
    by its place in the house, which ends with the rack's identity and the placement."""
    orders = load_orders() if orders is None else orders
    tail = f"{rack_identity}/{placement}"
    # A rack built on its own names its machines by placement alone.
    return any(order["owner"] in (tail, placement) or order["owner"].endswith("/" + tail) for order in orders)


def prebuilt_dropin(machine):
    """The prebuilt unit of `machine`: the same machine, with the ring fitted at the factory. On its left side as one
    faces its front plate, a cover cut and behind it the stack card, a PCB carrying STACK IN and STACK OUT on two IBM
    Data Connectors in the machine's own case; every board header carries the ring's address and data circuit."""
    import connector_bin as cbin
    from bench_cables import machine_box
    from room_parts import _box

    built = copy.deepcopy(machine)
    lo, hi = machine_box(built.build_graph())
    x = float(lo[0]) + 0.004
    y = 0.5 * (float(lo[1]) + float(hi[1]))
    z = 0.5 * (float(lo[2]) + float(hi[2]))
    hy = min(0.022, 0.5 * (float(hi[1]) - float(lo[1])) - 0.001)
    ident = built.identity
    ring_board = {"name": "stack-card", "chips": [], "ring_header": {"address": True, "data": True}}
    built.parts.append(_box(f"{ident}.stack_cut", (x - 0.0045, y - hy - 0.002, z - 0.040),
                            (x - 0.0035, y + hy + 0.002, z + 0.040), "black-nylon", stack_cut=True))
    built.parts.append(_box(f"{ident}.stack_card", (x, y - hy, z - 0.046), (x + 0.003, y + hy, z + 0.046),
                            "fr4-laminate", role="stack-card", stack_card=ident,
                            pcb_machine={"name": f"{ident}-stack-card", "boards": [ring_board]}))
    for end, dz in (("in", 0.022), ("out", -0.022)):
        con = cbin.ibm_data_connector(f"{ident}.stack_card.stack_{end}", (x, y, z + dz), (-1.0, 0.0, 0.0),
                                      (0.0, 1.0, 0.0), mount="panel", flange=False)
        con[0].attributes.update(stack_port=end, stack_machine=ident, label=f"STACK {end.upper()}", prebuilt=True)
        built.parts.extend(con)
    for part in built.parts:
        circuit = part.attributes.get("pcb_machine")
        if not circuit:
            continue
        circuit = copy.deepcopy(circuit)
        for board in circuit.get("boards", ()):
            board["ring_header"] = {"address": True, "data": True}
        part.attributes["pcb_machine"] = circuit
    built.note = (built.note + " " if built.note else "") + "Prebuilt drop-in replacement: on the ring from the factory."
    return built


def house_safe(*, ledger_path: Path | None = None, empty=False):
    """The house safe: a steel body and door, a dial and handle, two shelves, and what it holds. Its contents carry
    their worth; its ledger (safe_ledger) is what the house can spend."""
    import connector_bin as cbin
    from light_table_parts import _machine
    from room_parts import _box

    safe = _machine("house-safe", "House safe", "Currency and objects of value. Pays for what the office orders.")
    w, d, h, t = 0.30, 0.28, 0.42, 0.012
    safe.parts.extend((
        _box("house-safe.base", (-w, 0, -d), (w, t, d), "steel-plate"),
        _box("house-safe.top", (-w, 2 * h - t, -d), (w, 2 * h, d), "steel-plate"),
        _box("house-safe.left", (-w, t, -d), (-w + t, 2 * h - t, d), "steel-plate"),
        _box("house-safe.right", (w - t, t, -d), (w, 2 * h - t, d), "steel-plate"),
        _box("house-safe.back", (-w + t, t, -d), (w - t, 2 * h - t, -d + t), "steel-plate"),
        _box("house-safe.door", (-w, t, d), (w, 2 * h - t, d + 0.03), "steel-plate", role="door", safe_door=True),
        _box("house-safe.shelf_low", (-w + t, 0.28, -d + t), (w - t, 0.29, d), "steel-plate"),
        _box("house-safe.shelf_high", (-w + t, 0.56, -d + t), (w - t, 0.57, d), "steel-plate"),
        cbin._lathe("house-safe.dial", (0.08, h + 0.08, d + 0.03), (0, 0, 1),
                    [(0, 0), (0, 0.045), (0.018, 0.045), (0.018, 0)], "stainless-sheet", segments=48,
                    role="control-button", control_role="momentary", control_label="Safe", safe_dial=True),
        _box("house-safe.handle", (-0.14, h - 0.01, d + 0.03), (-0.04, h + 0.01, d + 0.06), "stainless-sheet"),
    ))
    if empty:
        return safe
    ledger = safe_ledger(path=ledger_path)
    stacks = max(1, min(12, int(ledger["currency_usd"] // 5000)))
    for k in range(stacks):
        x = -w + 0.04 + (k % 6) * 0.09
        y = t + 0.005 + (k // 6) * 0.02
        safe.parts.append(_box(f"house-safe.cash_{k}", (x, y, -0.05), (x + 0.07, y + 0.016, 0.03), "pvc-green",
                               safe_valuable={"kind": "currency", "value_usd": ledger["currency_usd"] / stacks}))
    shelf_y = {0: 0.29, 1: 0.57}
    for k, item in enumerate(SAFE_VALUABLES):
        x = -w + 0.05 + (k % 2) * 0.26
        y = shelf_y[k // 2]
        size = {"gold bar": (0.09, 0.02, 0.04), "silver coin roll": (0.08, 0.025, 0.025),
                "watch": (0.06, 0.03, 0.06), "bearer bond": (0.10, 0.01, 0.07)}[item["kind"]]
        material = {"gold bar": "gold-plate", "silver coin roll": "nickel-plate",
                    "watch": "gold-plate", "bearer bond": "bond-paper"}[item["kind"]]
        safe.parts.append(_box(f"house-safe.{item['kind'].replace(' ', '_')}", (x, y, -0.06),
                               tuple(np.add((x, y, -0.06), size).tolist()), material,
                               safe_valuable={"kind": item["kind"], "count": item["count"],
                                              "value_usd": item["count"] * item["each_usd"]}))
    return safe


def _main(argv: list[str]) -> int:
    """python office_store.py ledger | buy <owner> <units> <boards> | finish <part> <material> <area_m2>"""
    if argv[:1] == ["ledger"]:
        print(json.dumps(safe_ledger(), indent=2))
        return 0
    if argv[:1] == ["buy"] and len(argv) == 4:
        units, boards = int(argv[2]), int(argv[3])
        print(json.dumps(buy_prebuilt({"owner": argv[1], "price_usd": prebuilt_price(units, boards)}), indent=2))
        return 0
    if argv[:1] == ["finish"] and len(argv) == 4:
        print(json.dumps(buy_finish(argv[1], argv[2], float(argv[3])), indent=2))
        return 0
    print(_main.__doc__)
    return 2


# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# a prebuilt drop-in bought from the office catalogue (buy_prebuilt): the vendor's own lot and batch
manufacture.declare("office/prebuilt-drop-in", make=manufacture.SUPPLIER, model="prebuilt-drop-in", version="1",
                    lot="vendor-stock-1", batch="vendor-run-1", source="purchased")
# the office's purchase draws the order's price from the safe's currency (the safe as the house starts: SAFE_CURRENCY_USD);
# it is bought, not made, so no time passes in the house
manufacture.declare_stock("office", "safe_usd", SAFE_CURRENCY_USD)
manufacture.declare_recipe("office", "office/prebuilt-drop-in", cost_lane="safe_usd")


if __name__ == "__main__":
    import sys
    raise SystemExit(_main(sys.argv[1:]))
