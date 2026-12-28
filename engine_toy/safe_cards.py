"""Removable Safe boards. One set of pins for the PCB, the native law and its loader."""
from __future__ import annotations
import ctypes
import hashlib
import json
import math
from pathlib import Path

import pcb

SLOTS = ("stock", "region", "interest", "market", "work")
PRODUCT = Path(__file__).resolve().parents[1] / "studio-game/artifacts/true-blank/safe/boards.json"
PINS = {
    "core": ("opening spent ordinal amount payer turn same replay owner occupied earned charge",
             "spent_next replay_next occupied_next balance_cents approved"),
    "stock": ("unit_usd quantity", "subtotal_cents"),
    "region": ("subtotal duty_bp tax_bp tax_duty", "duty_cents tax_cents total_cents"),
    "interest": ("principal capitalized earned compound annual_bp remainder", "earned_next remainder_next"),
    "market": ("cash held price size buying", "cash_after held_after admitted"),
    "work": ("held accepted fresh award", "held_next"),
}


def equations(name):
    import sympy as s
    inputs, outputs = PINS[name]
    values = s.symbols(inputs, real=True)
    def flag(when):
        return s.Piecewise((1, when), (0, True))
    if name == "core":
        opening, spent, index, amount, payer, turn, same, replay, owner, occupied, earned, charge = values
        total = spent + payer * amount
        match = s.Piecewise((payer * turn * index * (2 * same - 1), s.Eq(replay, 0)), (replay, True))
        taken = s.Max(occupied, owner)
        balance = opening + earned - total
        result = total, match, taken, balance, flag((balance >= charge) & s.Eq(taken, 0) & s.Eq(match, 0))
    elif name == "stock":
        unit, quantity = values
        result = (s.floor(unit * quantity * 100 + s.Rational(1, 2)),)
    elif name == "region":
        subtotal, duty_bp, tax_bp, include = values
        duty = s.floor((subtotal * duty_bp + 5000) / 10000)
        tax = s.floor(((subtotal + duty * include) * tax_bp + 5000) / 10000)
        result = duty, tax, subtotal + duty + tax
    elif name == "interest":
        principal, capitalized, earned, compound, rate, remainder = values
        basis = s.Max(0, principal + capitalized + compound * (earned - capitalized))
        numerator = remainder + basis * rate
        credit = s.floor(numerator / 3650000)
        result = earned + credit, numerator - credit * 3650000
    elif name == "market":
        cash, held, price, size, buying = values
        # Price is the total cost of the matched lots, in game cents.
        change = 2 * buying - 1
        balance, inventory = cash - change * price, held + change * size
        result = balance, inventory, flag((balance >= 0) & (inventory >= 0) & (price > 0) & (size > 0))
    elif name == "work":
        held, accepted, fresh, award = values
        result = (held + accepted * fresh * award,)
    return tuple(s.Eq(s.Symbol(key), expr) for key, expr in zip(outputs.split(), result, strict=True))


def chips():
    result = {}
    for name, pair in PINS.items():
        pins = tuple(pcb.Pin(key, direction, pcb.Signal("f64", rate_hz=60., meaning=key))
                     for direction, names in zip(("in", "out"), pair) for key in names.split())
        result[name] = pcb.Chip("safe_" + name, "sympy", pins, source="safe_cards:equations",
                                settings={"entry": "safe_" + name, "board": name, "xtal": True})
    return result


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compile_cards(directory, installed=SLOTS):
    from tools.build_law_nodus_row import build
    directory = Path(directory).resolve()
    products = {}
    for name in ("core", *installed):
        spec = build("safe_" + name, equations(name), {}, PINS[name][0].split(), {}, directory)
        spec["sha256"] = _sha(spec["dll"])
        products[name] = spec
        print(name, spec["entry"], spec["sha256"], flush=True)
    receipt = directory / "boards.json"
    receipt.write_text(json.dumps(dict(source=_sha(__file__), boards=products), indent=2), encoding="utf-8")
    return receipt


class Cards:
    def __init__(self, product=PRODUCT, enabled=SLOTS):
        path = Path(product).resolve()
        spec = json.loads(path.read_bytes())
        if spec["source"] != _sha(__file__):
            raise ValueError("Safe card source differs from the compiled product")
        self.enabled = frozenset(enabled)
        if self.enabled - set(SLOTS):
            raise ValueError("Unknown Safe expansion")
        self.entries = {}
        for name in ("core", *self.enabled):
            board = spec["boards"][name]
            dll = path.parent / Path(board["dll"]).name
            ins, outs = PINS[name]
            if (board["schema"] != "nodus.cpu-law-row.v1" or board["batch"] != 1 or
                    board["entry"] != f"safe_{name}__safe_{name}" or board["sha256"] != _sha(dll)
                    or sorted(board["inputs"]) != sorted(ins.split()) or sorted(board["outputs"]) != sorted(outs.split())
                    or board["state"] or board["passthrough"] or board["output_aliases"]):
                raise ValueError(f"Safe {name} firmware and pins disagree")
            library = ctypes.CDLL(str(dll))
            fn = getattr(library, board["entry"])
            fn.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_int32)]
            fn.restype = None
            self.entries[name] = fn, board["inputs"], board["outputs"]

    def run(self, name, **values):
        if name not in self.entries:
            raise ValueError(f"The Safe {name} card is absent or switched off")
        fn, ins, outs = self.entries[name]
        if set(values) != set(ins) or any(not math.isfinite(v) or abs(v) >= 2**53 for v in values.values()):
            raise ValueError("Invalid input at the Safe card")
        fields = [ctypes.c_double(values[k]) for k in ins] + [ctypes.c_double() for _ in outs]
        fn((ctypes.c_void_p * len(fields))(*(ctypes.addressof(v) for v in fields)), None)
        result = {}
        for key, field in zip(outs, fields[len(ins):], strict=True):
            if not field.value.is_integer() or abs(field.value) >= 2**53:
                raise ValueError("Safe card result is outside exact integer range")
            result[key] = int(field.value)
        return result


if __name__ == "__main__":
    import sys
    print(compile_cards(sys.argv[1]))
