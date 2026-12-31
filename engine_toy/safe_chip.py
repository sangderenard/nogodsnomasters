"""The server-side Safe's ledger scan, compiled as a Nodus CPU law row."""
from pathlib import Path

NAME = "player_safe"
# One sample per stored purchase. The server supplies exact field comparisons,
# the authoritative mill quote and the opening amount, never client amounts.
SAMPLE = ("opening_cents", "subtotal_cents", "ordinal", "amount_cents", "same_player",
          "same_turn", "same_order", "same_owner", "tax_bp", "duty_bp", "tax_duty",
          "accrue_day", "annual_bp", "compound", "capitalized_cents")
STATE = {"spent": "spent_next", "replay": "replay_next", "occupied": "occupied_next",
         "earned": "earned_next", "remainder": "remainder_next"}
OUTPUTS = (*STATE.values(), "balance_cents", "tax_cents", "duty_cents", "total_cents", "approved")


def chip():
    import pcb
    pins = tuple(pcb.Pin(name, direction, pcb.Signal("f64", rate_hz=60., meaning=name))
                 for direction, names in (("in", (*SAMPLE, *STATE)), ("out", OUTPUTS))
                 for name in names)
    return pcb.Chip(NAME, "sympy", pins, source="safe_chip:equations",
                    settings={"entry": NAME, "state": dict(STATE)})


def equations():
    import sympy as sp
    (opening, subtotal, index, amount, payer, turn, order, owner, tax_bp, duty_bp, tax_duty,
     day, rate, compound, capitalized) = sp.symbols(SAMPLE, real=True)
    spent, replay, occupied, earned, remainder = sp.symbols(tuple(STATE), real=True)
    total = spent + payer * amount
    # First match wins, even if the proposed new order number is taken.
    # A positive index identifies the original receipt, a negative one a conflict.
    match = sp.Piecewise((payer * turn * index * (2 * order - 1), sp.Eq(replay, 0)),
                         (replay, True))
    taken = sp.Max(occupied, owner)
    # APR in basis points, actual days / 365. Carry fractions of a cent
    # so the number of requests cannot affect the interest posted.
    basis = sp.Max(0, opening - total + capitalized + compound * (earned - capitalized))
    numerator = remainder + day * basis * rate
    credit = sp.floor(numerator / 3650000)
    carried = numerator - credit * 3650000
    balance = opening + earned + credit - total
    duty = sp.floor((subtotal * duty_bp + 5000) / 10000)
    tax = sp.floor(((subtotal + tax_duty * duty) * tax_bp + 5000) / 10000)
    quote = subtotal + tax + duty
    accepted = sp.Piecewise((1, (balance >= quote) & sp.Eq(taken, 0) & sp.Eq(match, 0)), (0, True))
    return tuple(sp.Eq(sp.Symbol(key), value) for key, value in
                 zip(OUTPUTS, (total, match, taken, earned + credit, carried,
                               balance, tax, duty, quote, accepted), strict=True))


def compile_chip(directory):
    import hashlib
    import json
    from tools.build_law_nodus_row import build
    directory = Path(directory).resolve()
    board = chip()
    product = build(board.name, equations(), STATE, SAMPLE, dict.fromkeys(STATE, 0.), directory)
    if (product["output_aliases"] or product["passthrough"] or
            set(product["inputs"]) != {*SAMPLE, *STATE} or set(product["outputs"]) != set(OUTPUTS)):
        raise ValueError("Safe product does not match the fitted pins")
    product["sha256"] = hashlib.sha256(Path(product["dll"]).read_bytes()).hexdigest()
    product["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    receipt = directory / "player_safe.json"
    receipt.write_text(json.dumps(product, indent=2) + "\n", encoding="utf-8")
    return receipt


if __name__ == "__main__":
    import sys
    print(compile_chip(sys.argv[1]))
