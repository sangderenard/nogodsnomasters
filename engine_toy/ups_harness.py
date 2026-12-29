"""The UPS's internal power harnesses, drawn in its mesh: the wires between the cord, the boards and the outlets, each
board end a Molex Mini-Fit Jr pair (the board's header, the harness's receptacle on it), the panel end crimped onto
the part's own terminals.

Runs (North American colours: line black, neutral white, protective earth green; DC red and black):
  input     the cord's gland -> the input breaker or fuse -> the conditioner board's AC IN (2 x 2: L, N, PE, PE)
  bypass    the breaker -> each pass-through outlet (surge only: straight from the input)
  feed      the conditioner's AC OUT (2 x 2) -> the inverter board's AC IN (the transfer relays sit on it)
  backed    the inverter's AC OUT (2 x 3: L, N, PE for two groups) -> each backed outlet
  charge    the charger board's DC OUT (1 x 2: +, -) -> the inverter's BATT IN, along the battery leads

Every wire runs up from its end to a lane just under the lid, along it, and down to the other end; the lanes keep
the runs clear of the components on the boards. A housing's `pinout` names each cavity's signal, so the harness
is the record of what the circuit connects as much as a drawing of it.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin

#: a wire's outer radius (16 AWG mains, 18 AWG DC, PVC insulated) and its colour by conductor
WIRE_R = {"ac": 0.00115, "dc": 0.00095}
COLOURS = {"L": "black", "N": "white", "PE": "green", "+": "red", "-": "black"}
FAMILY = "Mini-Fit-Jr"
DEPTH = cbin.MOLEX_FAMILIES[FAMILY]["depth"]


def _board(m, name):
    return next(p for p in m.parts if p.part_role == "circuit-board" and p.attributes.get("board") == name)


def _pair(ident, name, board, *, rows, cols, pinout, along=0.25, inset=0.010):
    """The header on `board`'s top near its back edge (`along` its width), mouth up, and the harness's receptacle
    seated on it -> (parts, {signal: the point a wire leaves the receptacle's back})."""
    (bx, by, bz), (hx, hy, hz) = board.position, board.half_extent_m
    top = by + hy
    at = np.array((bx - hx + along * 2 * hx, top, bz - hz + inset))
    up, toward = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    cells = [{"label": s, "wire": COLOURS[s.rstrip("12")], "key": "d" if s in ("PE", "-") else "square"}
             for s in pinout]
    parts = cbin.molex(f"{ident}.{name}_header", at, up, toward, family=FAMILY, rows=rows, cols=cols,
                       gender="male", side="board", pinout=cells, material="natural-nylon")
    seat = at + np.array(up) * 0.004               # the receptacle pushed into the header's shroud
    parts += cbin.molex(f"{ident}.{name}_plug", seat, up, toward, family=FAMILY, rows=rows, cols=cols,
                        gender="female", side="board", pinout=cells, material="natural-nylon")
    p = cbin.MOLEX_FAMILIES[FAMILY]["pitch"]
    mouths = {}
    for k, s in enumerate(pinout):
        rr, cc = divmod(k, cols)
        mouths.setdefault(s, at + np.array(((cc - 0.5 * (cols - 1)) * p, 0.004 + DEPTH, (0.5 * (rows - 1) - rr) * p)))
    parts[0].attributes["harness_end"] = {"board": board.attributes.get("board"), "connector": f"{FAMILY} {rows}x{cols}",
                                          "pinout": list(pinout)}
    return parts, mouths


def _run(identity, a, b, lane_y, kind, colour, offset):
    """A wire from point `a` to `b`: up to the lane, across, and down; `offset` spreads a run's wires apart."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    o = np.array((offset, 0.0, offset))
    pts = [a, a + np.array((0.0, 0.006, 0.0)), np.array((a[0], lane_y, a[2])) + o,
           np.array((b[0], lane_y, b[2])) + o, b + np.array((0.0, 0.006, 0.0)) * np.sign(lane_y - b[1]), b]
    radius = WIRE_R[kind]
    pts = cbin_fillet(pts, 4.0 * radius)
    return cbin._tube(identity, pts, radius, f"cable-band-{colour}" if colour != "white" else "cable-band-white",
                      sides=8, wire={"kind": kind, "colour": colour, "awg": 16 if kind == "ac" else 18})


def cbin_fillet(points, radius):
    import cable_factory
    return [np.asarray(q, float) for q in cable_factory._fillet(points, radius)]


def _terminal(part):
    """Where a wire lands on a back-panel part: just inside the panel behind its centre."""
    x, y, z = part.position
    return np.array((x, y, z + part.half_extent_m[2] + 0.010)) if z < 0 else np.array((x, y, z - 0.010))


def fit(m, ident, room):
    """Draw the harnesses into UPS `m` (ups_parts.ups, its boards and back already in it)."""
    lane = room["y1"] - 0.004                    # under the lid
    parts = []
    inverter, charger, conditioner = (_board(m, n) for n in ("inverter", "charger", "conditioner"))
    hp, cond_in = _pair(ident, "conditioner_ac_in", conditioner, rows=2, cols=2, pinout=["L", "N", "PE", "PE2"],
                        along=0.25)
    parts += hp
    hp, cond_out = _pair(ident, "conditioner_ac_out", conditioner, rows=2, cols=2, pinout=["L", "N", "PE", "PE2"],
                         along=0.70)
    parts += hp
    hp, inv_in = _pair(ident, "inverter_ac_in", inverter, rows=2, cols=2, pinout=["L", "N", "PE", "PE2"], along=0.15)
    parts += hp
    hp, inv_out = _pair(ident, "inverter_ac_out", inverter, rows=2, cols=3, pinout=["L", "N", "PE", "L2", "N2", "PE2"],
                        along=0.45)
    parts += hp
    hp, chg_out = _pair(ident, "charger_dc_out", charger, rows=1, cols=2, pinout=["+", "-"], along=0.5)
    parts += hp
    hp, batt_in = _pair(ident, "inverter_batt_in", inverter, rows=1, cols=2, pinout=["+", "-"], along=0.80)
    parts += hp
    gland = next(p for p in m.parts if p.part_role == "cable-gland")
    protect = next((p for p in m.parts if p.identity.endswith((".input_breaker", ".input_fuse"))), gland)
    g_at, p_at = _terminal(gland), _terminal(protect)
    rocker = next((part for part in m.parts if part.attributes.get("power_switch")), None)
    sigs = ("L", "N", "PE")
    for k, s in enumerate(sigs):
        d = 0.0016 * (k - 1)
        # the cord to the protection: line only (neutral and earth go straight on to the conditioner)
        if s == "L":
            upstream = g_at
            if rocker is not None:
                r_at = _terminal(rocker)
                feed = r_at + np.array((-.003, 0., 0.))
                upstream = r_at + np.array((.003, 0., 0.))
                parts.append(_run(f"{ident}.wire_cord_rocker_{s}", g_at, feed, lane - .009, "ac", COLOURS[s], d))
            parts.append(_run(f"{ident}.wire_cord_breaker_{s}", upstream, p_at, lane - .006, "ac", COLOURS[s], d))
            src = p_at
        else:
            src = g_at
        parts.append(_run(f"{ident}.wire_input_{s}", src, cond_in[s], lane, "ac", COLOURS[s], d))
        parts.append(_run(f"{ident}.wire_feed_{s}", cond_out[s], inv_in[s], lane - 0.003, "ac", COLOURS[s], d))
    outlets = sorted((p for p in m.parts if p.attributes.get("ups_outlet")),
                     key=lambda p: (p.attributes["ups_outlet"]["group"], p.attributes["ups_outlet"]["index"]))
    for o in outlets:
        info = o.attributes["ups_outlet"]
        at = _terminal(o)
        for k, s in enumerate(sigs):
            d = 0.0016 * (k - 1)
            if info["backed"]:
                group = info["group"]
                key = s if group.endswith("1") else f"{s}2"
                src = inv_out.get(key, inv_out[s])
            else:
                src = p_at if s == "L" else g_at
            parts.append(_run(f"{ident}.wire_{info['group']}_{info['index']}_{s}", src, at,
                              lane - (0.0015 if info["backed"] else 0.0045), "ac", COLOURS[s], d))
    for k, s in enumerate(("+", "-")):
        parts.append(_run(f"{ident}.wire_charge_{'pos' if s == '+' else 'neg'}", chg_out[s], batt_in[s],
                          lane - 0.009, "dc", COLOURS[s], 0.0014 * (k - 0.5)))
    m.parts += parts
    return parts
