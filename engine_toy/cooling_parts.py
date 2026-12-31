"""Power and cooling fitted to a case: the power board behind the mains end,
and the vents, fans and heatsink that take its heat away.

`fit_power(m)` builds the instrument's supply on a board in a "power bay"
behind its mains inlet, the transformer chosen from POWER_KINDS for the
instrument's nameplate (its inlet law's `mains_rated_w`) and for the
height the case leaves inside: a toroid, an open-frame EI, a PCB-
encapsulated EI, or, where none of those stands low enough (a 1U case), an
open-frame switch-mode board. The law board gives the bay its corner.

`fit_cooling(m, mode)` then cools it:
  "passive"   slots: an intake low on the far side near the front, an
              exhaust high on the near side over the power bay;
  "fan"       an exhaust fan inside the near side wall by the power bay
              (the largest of FANS the case's height takes), behind a
              punched round grille in the wall, its screws countersunk
              flush: a rack's support rails run along a unit's sides, so
              nothing there stands proud; an intake slot grille on the far
              side near the front;
  "rear"      the fan on the back panel's far end instead, both sides'
              intakes near the front;
  "heatsink"  a finned aluminium extrusion on the back's far end, fins
              upright, the regulators bolted through the panel to it, with
              passive slots for the rest;
  "auto"      "passive" for an instrument dissipating under AUTO_FAN_W,
              else "fan".
Whatever sits on the back is marked `back_keepout`, so a connector grid
(connector_grid.back_region) keeps off it: fit cooling before the grid.

Every part declares what a thermal model needs (`thermal`): a supply's
`heat_w` (its losses at the nameplate), a fan's flow curve (`flow_max_m3s`
at no back-pressure, `pressure_max_pa` at no flow), a grille's
`open_area_m2` and which way air goes through it, a heatsink's
`r_th_k_per_w` to still air. `detailed_cooling` draws the fans as built
(frame, bore, hub, raked blades), chained into fasteners.detailed."""
from __future__ import annotations

import copy
import math

import numpy as np

from machines import Machine, MachinePart

# ---------------------------------------------------------------------
#  CATALOGUES
# ---------------------------------------------------------------------
#: square axial fans: size -> (depth, screw-hole spacing, free-air flow
#: m^3/s, stall pressure Pa) -- typical sleeve-bearing 12 V parts
FANS = {
    0.025: (0.010, 0.020, 0.00094, 12.0),
    0.030: (0.010, 0.024, 0.00165, 15.0),
    0.040: (0.010, 0.032, 0.0033, 20.0),
    0.050: (0.015, 0.040, 0.0057, 25.0),
    0.060: (0.025, 0.050, 0.0094, 35.0),
    0.080: (0.025, 0.0715, 0.0179, 40.0),
    0.092: (0.025, 0.0825, 0.0236, 45.0),
    0.120: (0.025, 0.105, 0.0378, 55.0),
}
#: supplies, in the order "auto" prefers them: kind -> [(VA, x, z, y height,
#: efficiency)], each kind's sizes smallest first; a toroid's x = z is its
#: diameter. Board-mounted kinds stand on the board; "ei-open-frame" on the pan.
POWER_KINDS = {
    "toroid": [(15, .060, .060, .028, .85), (30, .070, .070, .032, .88), (50, .080, .080, .035, .89),
               (80, .090, .090, .040, .90), (160, .105, .105, .045, .91), (225, .110, .110, .050, .92),
               (300, .115, .115, .055, .92),
               # larger toroids (catalogue sizes: outside diameter, height), for drives in a rack unit
               (500, .125, .125, .060, .93), (625, .130, .130, .065, .93), (800, .140, .140, .070, .94),
               (1000, .150, .150, .075, .94)],
    "ei-open-frame": [(12, .048, .040, .042, .78), (25, .057, .048, .050, .82),
                      (50, .066, .056, .057, .85), (100, .076, .064, .066, .87)],
    "pcb-encapsulated": [(1.5, .0325, .0275, .0235, .60), (3.2, .0385, .0325, .0265, .65),
                         (5.0, .0425, .0355, .0300, .70), (10, .0480, .0400, .0325, .75)],
    "smps": [(15, .070, .040, .016, .80), (40, .085, .050, .020, .84), (100, .110, .065, .026, .87)],
}
ON_PAN = ("ei-open-frame",)
#: a supply's headroom over the nameplate
VA_HEADROOM = 1.25
#: the power board: its standoffs, thickness, the clearance over a part
BOARD_STANDOFF, BOARD_T, HEAD_CLEAR = 0.004, 0.0016, 0.001
#: the bay starts this far in from the back panel (the inlet's body and tabs)
BAY_BEHIND = 0.032
#: an instrument dissipating this much or more gets a fan when "auto"
AUTO_FAN_W = 15.0
#: slot grilles: slot width, pitch, end radius; punched grilles: hole
#: diameter and pitch
SLOT_W, SLOT_PITCH = 0.002, 0.004
HOLE_D, HOLE_PITCH = 0.0032, 0.0045
#: still air's film coefficient on a heatsink's fins (W/m^2 K)
FIN_FILM = 7.0


def _hull(m, hull):
    return next((p for p in m.parts if p.attributes.get("hull") == hull), None)


def interior(m):
    """`m`'s inside: dict of x half width (inside the wrapper's sides),
    y0, y1 (the pan's top, the top's underside), z_back, z_front (inside
    the back and front panels), the wrapper's outer half width hx, its
    outer top y_top."""
    pan, back, wrapper = _hull(m, "bottom-pan"), _hull(m, "back-panel"), _hull(m, "wrapper")
    import lab_instrument as lab
    hx = back.half_extent_m[0] + lab.SHEET
    return {"hx": hx, "x": hx - lab.SHEET,
            "y0": pan.position[1] + pan.half_extent_m[1],
            "y1": back.position[1] + back.half_extent_m[1],
            "y_top": back.position[1] + back.half_extent_m[1] + lab.SHEET,
            "z_back": back.position[2] + back.half_extent_m[2],
            "z_front": pan.position[2] + pan.half_extent_m[2] - lab.LIP_DEPTH,
            "wrapper": wrapper}


def _rated_w(m):
    inlet = next((p for p in m.parts if p.part_role == "power-inlet"), None)
    if inlet is None:
        return None
    return float(inlet.attributes["law"]["parameters"]["mains_rated_w"])


def _box(identity, centre, half, material, role, *, mass=None, **attrs):
    half = tuple(float(v) for v in half)
    if mass is None:
        mass = 8 * half[0] * half[1] * half[2] * 2000.0
    return MachinePart(identity, "structural-member", tuple(float(v) for v in centre), half,
                       mass_kg=mass, material=material, part_role=role, attributes=attrs)


def _drum(identity, centre, axis, r, length, material, role, **attrs):
    axis = [float(v) for v in axis]
    half = [r, r, r]
    for i in range(3):
        if abs(axis[i]) > 0.9:
            half[i] = 0.5 * length
    return _box(identity, centre, half, material, role, shape="drum", drum_axis=axis,
                drum_radius_m=float(r), drum_length_m=float(length), **attrs)


def _contact_all(m, anchor, parts):
    from light_table_parts import _contact
    m.parts += parts
    m.lines += [_contact(f"{anchor.identity}_to_{p.identity.rsplit('.', 1)[1]}", anchor.identity, p.identity)
                for p in parts]


# ---------------------------------------------------------------------
#  THE POWER BOARD
# ---------------------------------------------------------------------
def choose_supply(rated_w, height, width, *, kind="auto"):
    """(kind, VA, x, z, y, efficiency) of the supply for `rated_w` that
    stands within `height` (on the pan for an open-frame EI, on the board
    for the rest) and is no wider than `width`: the first of POWER_KINDS
    (or only `kind`) with a size big enough."""
    need = VA_HEADROOM * rated_w
    on_board = height - BOARD_STANDOFF - BOARD_T - HEAD_CLEAR
    kinds = POWER_KINDS if kind == "auto" else {kind: POWER_KINDS[kind]}
    for name, sizes in kinds.items():
        room = height - HEAD_CLEAR if name in ON_PAN else on_board
        for va, x, z, y, eff in sizes:
            if va >= need and y <= room and x <= width:
                return name, va, x, z, y, eff
    raise ValueError(f"no supply of {need:.0f} VA stands in {height * 1e3:.1f} mm "
                     f"within {width * 1e3:.0f} mm" + ("" if kind == "auto" else f" as {kind}"))


#: the power board's latch (Nodus row `power_latch`): how the machine comes on and goes off.
#:   auto       on while the supply is good, off when it fails
#:   push-on    the front switch latches it on; a press or a supply failure latches it off
#:   restore    as push-on, and a machine that was on when the supply failed comes back on
#:   always-on  on whatever the supply does
#: The supply is good at `on_fraction` of the inlet's nominal volts and failed below `off_fraction`,
#: and must stay good `good_turns` turns before the latch closes. On the turn the machine comes on
#: from off its power board runs its BIOS procedure once: every setup step of the machine's boards.
#: The machine's rear rocker (lab_instrument.power_switch) is part of this board's circuit (`switch_circuit`): a
#: contact in series between the inlet's line and the latch's supply (Nodus row `power_switch`), so the latch needs
#: no order from it: open, there is no supply. It is closed when its `control_position` is ON (the default).
LATCH_MODES = ("auto", "push-on", "restore", "always-on")
LATCH_DEFAULT = {"mode": "auto", "on_fraction": 0.90, "off_fraction": 0.80, "good_turns": 2}
MAINS_NOMINAL_V = 120.0


def power_latch(m, *, latch=None):
    """The latch options of `m`'s power board, with its supply's volts and its switch (the rear rocker's
    identity, None without one): `latch` over LATCH_DEFAULT."""
    opts = {**LATCH_DEFAULT, **(latch or {})}
    rocker = next((p for p in m.parts if p.attributes.get("power_switch")), None)
    if opts["mode"] not in LATCH_MODES:
        raise ValueError(f"latch mode {opts['mode']!r} is not one of {LATCH_MODES}")
    if not 0.0 < opts["off_fraction"] <= opts["on_fraction"]:
        raise ValueError("the latch's off fraction must be above zero and at most its on fraction")
    inlet = next((p for p in m.parts if p.part_role == "power-inlet"), None)
    params = ((inlet.attributes.get("law") or {}).get("parameters") or {}) if inlet else {}
    nominal = float(params.get("mains_v", MAINS_NOMINAL_V))
    return {"mode": opts["mode"], "on_v": opts["on_fraction"] * nominal, "off_v": opts["off_fraction"] * nominal,
            "good_turns": int(opts["good_turns"]), "nominal_v": nominal,
            "switch": rocker.identity if rocker is not None else None}


SWITCH_WIRES = (("line", "black_matte_paint"), ("common", "white-enamel"), ("ground", "pvc-green"))
SWITCH_PIN_PITCH = 0.00396      # a 3-way mains header (JST VH)


def switch_circuit(m, x1, z0, top, *, inlet=None):
    """The rear rocker's wiring to `m`'s power board, whose bay ends at x1 on the right, with its rear edge at z0 and
    its top at `top`: the circuit's record and its parts, or (None, []) for a machine with no rocker. Three conductors
    end on one header on the board: the inlet's line through the rocker, and the common and the ground straight from
    the inlet."""
    rocker = next((p for p in m.parts if p.attributes.get("power_switch")), None)
    if inlet is None:
        inlet = next((p for p in m.parts if p.part_role == "power-inlet"), None)
    if rocker is None or inlet is None:
        return None, []
    import connector_bin as cbin
    ident = m.identity
    back = interior(m)["z_back"]
    hx, hy = x1 - 0.016, top + 0.004
    header = f"{ident}.switch_header"
    parts = [_box(header, (hx, hy, z0 + 0.0022), (1.5 * SWITCH_PIN_PITCH, 0.004, 0.0022), "natural-nylon", "pin-housing",
                  connector="JST VH 1x3", pinout=[{"label": name} for name, _ in SWITCH_WIRES])]
    rx, ry = rocker.position[:2]
    ix, iy = inlet.position[:2]
    conductors = []
    for k, (name, material) in enumerate(SWITCH_WIRES):
        pin = (hx + (k - 1) * SWITCH_PIN_PITCH, hy, z0)
        out = z0 - 0.005 - 0.003 * k                 # each wire crosses to the header in its own plane
        start = (rx + 0.003, ry, back + 0.004) if name == "line" else (ix + (k - 1.5) * 0.014, iy, back + 0.012)
        parts.append(cbin._tube(f"{ident}.switch_{name}", [start, (start[0], start[1], out), (pin[0], pin[1], out), pin],
                                0.0009, material, conductor=name))
        conductors.append({"name": name, "from": inlet.identity, "to": header, "pin": k + 1, "wire": parts[-1].identity,
                           **({"through": rocker.identity} if name == "line" else {})})
    parts.append(cbin._tube(f"{ident}.switch_feed", [(ix - 0.007, iy, back + 0.012), (ix - 0.007, iy, back + 0.018),
                            (rx - 0.003, ry, back + 0.018), (rx - 0.003, ry, back + 0.004)],
                            0.0009, SWITCH_WIRES[0][1], conductor="line"))
    return {"switch": rocker.identity, "contact": "series, in the line", "row": "power_switch",
            "conductors": conductors}, parts


def fit_power(m, *, kind="auto", right_margin=0.004, latch=None):
    """`m`'s supply in a power bay behind its mains end, in place (see the
    module's note); returns the bay's (x0, x1, z0, z1). Nothing changes on
    a machine with no inlet or a supply already fitted. The power board
    carries its latch (`power_latch`, LATCH_DEFAULT unless `latch` says)."""
    rated = _rated_w(m)
    if rated is None or any(p.part_role == "power-supply" for p in m.parts):
        return None
    room = interior(m)
    ident = m.identity
    height = room["y1"] - room["y0"]
    inlet = next(p for p in m.parts if p.part_role == "power-inlet")
    x_right = room["x"] - right_margin
    name, va, tx, tz, ty, eff = choose_supply(rated, height, 0.6 * room["x"], kind=kind)
    heat = va / VA_HEADROOM * (1.0 / eff - 1.0)
    extra_x = 0.040 if name != "smps" else 0.020        # rectifier, caps, regulator beside it
    bw, bd = tx + extra_x + 0.008, max(tz, 0.030) + 0.010
    x1 = x_right
    x0 = x1 - bw
    z0 = room["z_back"] + BAY_BEHIND
    z1 = z0 + bd
    board_y = room["y0"] + BOARD_STANDOFF + 0.5 * BOARD_T
    top = board_y + 0.5 * BOARD_T
    pan = _hull(m, "bottom-pan")
    circuit, wiring = switch_circuit(m, x1, z0, top)
    parts = [_box(f"{ident}.power_board", (0.5 * (x0 + x1), board_y, 0.5 * (z0 + z1)),
                  (0.5 * bw, 0.5 * BOARD_T, 0.5 * bd), "fr4-laminate", "power-supply",
                  supply={"kind": name, "va": va, "efficiency": eff, "rated_w": rated},
                  thermal={"heat_w": heat},
                  power_latch=power_latch(m, latch=latch),
                  **({"switch_circuit": circuit} if circuit else {}),
                  nodus_row={"row": "power_latch", "bios": "every setup step of the machine's boards",
                             "flow": [*(["power_switch"] if circuit else []), "power_latch", "flow_break powered=0", "flow_if boot", "<BIOS>", "flow_end"]})]
    for k, (sx, sz) in enumerate(((x0 + 0.004, z0 + 0.004), (x1 - 0.004, z0 + 0.004),
                                  (x0 + 0.004, z1 - 0.004), (x1 - 0.004, z1 - 0.004))):
        parts.append(_drum(f"{ident}.power_standoff_{k}", (sx, room["y0"] + 0.5 * BOARD_STANDOFF, sz),
                           (0.0, 1.0, 0.0), 0.0025, BOARD_STANDOFF, "nickel-plate", "power-dress"))
    cx, cz = x0 + 0.004 + 0.5 * tx, 0.5 * (z0 + z1)
    if name == "toroid":
        r = 0.5 * tx
        parts.append(_box(f"{ident}.transformer", (cx, top + 0.5 * ty, cz), (r, 0.5 * ty, r),
                          "copper", "transformer", shape="lathe", lathe_axis=[0.0, 1.0, 0.0],
                          lathe_u=[1.0, 0.0, 0.0], lathe_segments=36,
                          lathe_profile_m=[[-0.5 * ty, 0.28 * r], [-0.5 * ty, 0.85 * r],
                                           [-0.35 * ty, r], [0.35 * ty, r], [0.5 * ty, 0.85 * r],
                                           [0.5 * ty, 0.28 * r], [0.35 * ty, 0.2 * r],
                                           [-0.35 * ty, 0.2 * r], [-0.5 * ty, 0.28 * r]],
                          thermal={"heat_w": heat}))
        parts.append(_drum(f"{ident}.transformer_bolt", (cx, top + 0.5 * ty + 0.001, cz), (0.0, 1.0, 0.0),
                           0.0035, 0.002, "steel-plate", "power-dress"))
    elif name == "ei-open-frame":
        # on the pan, past the board's edge: laminations, bobbin, frame feet
        cx = x0 - 0.004 - 0.5 * tx
        y = room["y0"]
        lam = (0.5 * tx, 0.5 * ty * 0.8, 0.5 * tz * 0.45)
        parts.append(_box(f"{ident}.transformer", (cx, y + 0.5 * ty, cz), lam, "blackened_steel",
                          "transformer", thermal={"heat_w": heat}))
        parts.append(_box(f"{ident}.transformer_winding", (cx, y + 0.5 * ty, cz),
                          (0.36 * tx, 0.34 * ty, 0.5 * tz), "orange-acrylic", "power-dress"))
        parts.append(_box(f"{ident}.transformer_frame", (cx, y + 0.002, cz), (0.5 * tx + 0.006, 0.002, 0.5 * tz * 0.5),
                          "steel-plate", "power-dress"))
    elif name == "pcb-encapsulated":
        parts.append(_box(f"{ident}.transformer", (cx, top + 0.5 * ty, cz), (0.5 * tx, 0.5 * ty, 0.5 * tz),
                          "pvc-insulation", "transformer", thermal={"heat_w": heat}))
    else:
        # switch-mode: a ferrite transformer, its primary's heatsink, a bulk cap
        parts.append(_box(f"{ident}.transformer", (cx - 0.15 * tx, top + 0.45 * ty, cz),
                          (0.14 * tx, 0.45 * ty, 0.16 * tz), "blackened_steel", "transformer",
                          thermal={"heat_w": 0.4 * heat}))
        parts.append(_box(f"{ident}.smps_heatsink", (cx + 0.2 * tx, top + 0.5 * ty, cz),
                          (0.004, 0.5 * ty, 0.4 * tz), "aluminium", "heatsink",
                          thermal={"heat_w": 0.6 * heat}))
        parts.append(_drum(f"{ident}.smps_bulk_cap", (cx - 0.38 * tx, top + 0.5 * min(ty, 0.016), cz + 0.25 * tz),
                           (0.0, 1.0, 0.0), 0.005, min(ty, 0.016), "black_matte_paint", "power-dress"))
    # rectifier, reservoir caps, regulator on its tab heatsink, the fuse
    if name != "smps":
        ax = x0 + 0.008 + tx
        cap_h = min(0.020, height - BOARD_STANDOFF - BOARD_T - HEAD_CLEAR - 0.001)
        parts.append(_box(f"{ident}.rectifier", (ax + 0.006, top + 0.002, z0 + 0.010), (0.004, 0.002, 0.004),
                          "black_matte_paint", "power-dress"))
        for k in range(2):
            parts.append(_drum(f"{ident}.reservoir_{k}", (ax + 0.010 + 0.012 * k, top + 0.5 * cap_h, z1 - 0.010),
                               (0.0, 1.0, 0.0), 0.005, cap_h, "black_matte_paint", "power-dress"))
        sink_h = min(0.015, cap_h)
        parts.append(_box(f"{ident}.regulator_sink", (ax + 0.030, top + 0.5 * sink_h, z0 + 0.012),
                          (0.006, 0.5 * sink_h, 0.0035), "aluminium", "heatsink",
                          thermal={"heat_w": 0.5 * heat}))
    parts.append(_drum(f"{ident}.fuse", (x1 - 0.004, top + 0.003, 0.5 * (z0 + z1)), (0.0, 0.0, 1.0),
                       0.0025, 0.020, "crt-glass", "power-dress"))
    _contact_all(m, pan, parts + wiring)
    _trim_law_board(m, x0 - (tx + 0.012 if name in ON_PAN else 0.0) - 0.004, z1)
    return x0, x1, z0, z1


def _trim_law_board(m, x_edge, z_edge):
    """The law board cut back from the bay: its right edge to `x_edge` (the
    bay's left), keeping its own left edge."""
    board = next((p for p in m.parts if p.part_role == "circuit-board"), None)
    if board is None:
        return
    (bx, by, bz), (hx, hy, hz) = board.position, board.half_extent_m
    if bx + hx <= x_edge:
        return
    left = bx - hx
    board.position = (0.5 * (left + x_edge), by, bz)
    board.half_extent_m = (0.5 * (x_edge - left), hy, hz)


# ---------------------------------------------------------------------
#  VENTS, FANS, THE HEATSINK
# ---------------------------------------------------------------------
def _side_slots(ident, name, side, room, y_mid, z_mid, length, height, flow):
    """A slot grille in a side wall (`side` -1 far, +1 near): slots upright
    on its outer face, SLOT_PITCH apart along z."""
    count = max(int(length // SLOT_PITCH), 2)
    x = side * (room["hx"] + 0.00005)
    parts = []
    for k in range(count):
        z = z_mid + (k - 0.5 * (count - 1)) * SLOT_PITCH
        parts.append(_box(f"{ident}.{name}_slot_{k}", (x, y_mid, z), (0.00005, 0.5 * height, 0.5 * SLOT_W),
                          "black_matte_paint", "vent-grille", mass=1e-6, hull="wrapper-grille"))
    parts[0].attributes["thermal"] = {"open_area_m2": count * height * SLOT_W, "flow": flow}
    parts[0].attributes["grille"] = {"pattern": "slots", "slots": count}
    return parts


def _punched(ident, name, centre, normal, radius, flow, *, hull="wrapper-grille"):
    """A punched round grille: holes on a hexagonal pitch inside `radius`."""
    n = np.asarray(normal, np.float64)
    a = np.array((0.0, 1.0, 0.0)) if abs(n[1]) < 0.9 else np.array((1.0, 0.0, 0.0))
    b = np.cross(n, a)
    parts = []
    rows = int(radius // (HOLE_PITCH * 0.866)) + 1
    for i in range(-rows, rows + 1):
        for j in range(-rows - 1, rows + 2):
            du = (j + 0.5 * (i % 2)) * HOLE_PITCH
            dv = i * HOLE_PITCH * 0.866
            if math.hypot(du, dv) + 0.5 * HOLE_D > radius:
                continue
            at = np.asarray(centre) + a * dv + b * du + n * 0.00005
            parts.append(_drum(f"{ident}.{name}_hole_{len(parts)}", at, n.tolist(), 0.5 * HOLE_D, 0.0001,
                               "black_matte_paint", "vent-grille", mass=1e-7, **({"hull": hull} if hull else {})))
    if parts:
        parts[0].attributes["thermal"] = {"open_area_m2": len(parts) * math.pi * (0.5 * HOLE_D) ** 2,
                                          "flow": flow}
        parts[0].attributes["grille"] = {"pattern": "punched", "holes": len(parts)}
    return parts


def fit_fan_size(height, *, clear=0.002):
    """The largest of FANS standing within `height`."""
    sizes = [s for s in sorted(FANS) if s <= height - clear]
    if not sizes:
        raise ValueError(f"no fan stands in {height * 1e3:.1f} mm")
    return sizes[-1]


def fan(ident, name, centre, axis, size, *, flush=True):
    """A fan inside a wall: its frame (a box the detailed pass draws as
    built) at `centre`, blowing along `axis` (out of the wall), and the four
    screws through the wall into its corners, flush countersunk heads where
    a rail runs (`flush`)."""
    import fasteners
    depth, spacing, flow, stall = FANS[size]
    n = np.asarray(axis, np.float64)
    half = [0.5 * size] * 3
    half[int(np.argmax(np.abs(n)))] = 0.5 * depth
    frame = _box(f"{ident}.{name}", centre, half, "pvc-insulation", "fan", mass=0.004 + 0.4 * size ** 2,
                 fan={"size_m": size, "depth_m": depth, "axis": n.tolist()},
                 thermal={"flow_max_m3s": flow, "pressure_max_pa": stall})
    a = np.array((0.0, 1.0, 0.0)) if abs(n[1]) < 0.9 else np.array((1.0, 0.0, 0.0))
    b = np.cross(n, a)
    wall = np.asarray(centre) + n * (0.5 * depth + 0.0012)
    head = "flat" if flush else "pan"
    sink = fasteners.envelope("4-40", head)[1] if flush else 0.0
    screws = [fasteners.fastener(f"{ident}.{name}_screw_{k}",
                                 tuple((wall - n * sink + a * sa * 0.5 * spacing + b * sb * 0.5 * spacing).tolist()),
                                 n.tolist(), thread="4-40", head=head, material="steel-plate", mass_kg=0.001,
                                 attributes={"flush": flush, **({"hull": "shell-screw"} if flush else {})})
              for k, (sa, sb) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1)))]
    return [frame, *screws]


def fit_cooling(m, mode="auto", *, bay=None):
    """`m` cooled by `mode` (see the module's note), in place; `bay` the
    power bay fit_power returned (found again when not given)."""
    room = interior(m)
    ident = m.identity
    pan = _hull(m, "bottom-pan")
    board = next((p for p in m.parts if p.part_role == "power-supply"), None)
    if bay is None and board is not None:
        (bx, _by, bz), (hx, _hy, hz) = board.position, board.half_extent_m
        bay = (bx - hx, bx + hx, bz - hz, bz + hz)
    rated = _rated_w(m) or 0.0
    if mode == "auto":
        mode = "fan" if rated >= AUTO_FAN_W else "passive"
    if mode == "fan" and any(p.part_role == "slide-tap" for p in m.parts):
        mode = "rear"                                  # the slide runs down the side the fan would use
    height = room["y1"] - room["y0"]
    y_mid = 0.5 * (room["y0"] + room["y1"])
    z_front, z_back = room["z_front"], room["z_back"]
    bay_z = 0.5 * (bay[2] + bay[3]) if bay else z_back + BAY_BEHIND + 0.03
    parts = []
    intake_len = min(0.06, 0.4 * (z_front - z_back))
    intake_z = z_front - 0.03 - 0.5 * intake_len
    if mode in ("passive", "heatsink"):
        parts += _side_slots(ident, "intake", -1, room, room["y0"] + 0.35 * height, intake_z, intake_len,
                             0.4 * height, "in")
        parts += _side_slots(ident, "exhaust", 1, room, room["y0"] + 0.65 * height, bay_z,
                             min(0.05, bay[3] - bay[2] if bay else 0.04), 0.4 * height, "out")
    if mode == "fan":
        size = fit_fan_size(height)
        depth = FANS[size][0]
        z = max(z_back + BAY_BEHIND + 0.5 * size, bay_z)
        centre = (room["x"] - 0.5 * depth, y_mid, z)
        parts += fan(ident, "fan", centre, (1.0, 0.0, 0.0), size, flush=True)
        parts += _punched(ident, "fan_grille", (room["hx"], y_mid, z), (1.0, 0.0, 0.0),
                          0.46 * size, "out")
        parts += _side_slots(ident, "intake", -1, room, y_mid, intake_z, intake_len, 0.6 * height, "in")
        _trim_bay_for(m, room["x"] - depth - 0.002)
    if mode == "rear":
        size, (x0, y0, y1) = _back_spot(m, lambda h: fit_fan_size(min(h, height)), lambda s_: s_)
        depth = FANS[size][0]
        x = x0 + 0.5 * size
        y_mid = 0.5 * (y0 + y1)
        centre = (x, y_mid, z_back + 0.5 * depth)
        rear = fan(ident, "fan", centre, (0.0, 0.0, -1.0), size, flush=False)
        rear += _punched(ident, "fan_grille", (x, y_mid, z_back - 0.002), (0.0, 0.0, -1.0),
                         0.46 * size, "out", hull=None)
        for p in rear:
            p.attributes["back_keepout"] = True
        parts += rear
        for side in (-1, 1):
            parts += _side_slots(ident, f"intake_{'far' if side < 0 else 'near'}", side, room, y_mid,
                                 intake_z, intake_len, 0.5 * height, "in")
    if mode == "heatsink":
        parts += _back_heatsink(m, room, rated)
    if mode not in ("passive", "fan", "rear", "heatsink", "none"):
        raise ValueError(f"cooling {mode!r}: auto, passive, fan, rear, heatsink or none")
    if parts:
        _contact_all(m, pan, parts)
    return mode


def _trim_bay_for(m, x_edge):
    """Move the power bay's parts clear of a fan inside the near wall."""
    bay = [p for p in m.parts if p.identity.startswith(f"{m.identity}.power_")
           or p.identity.rsplit(".", 1)[-1].startswith(("transformer", "rectifier", "reservoir",
                                                        "regulator", "fuse", "smps_"))]
    over = max((p.position[0] + p.half_extent_m[0] for p in bay), default=x_edge) - x_edge
    if over <= 0:
        return
    for p in bay:
        p.position = (p.position[0] - over, p.position[1], p.position[2])
    board = next((p for p in m.parts if p.part_role == "circuit-board"), None)
    if board is not None:
        (bx, by, bz), (hx, hy, hz) = board.position, board.half_extent_m
        left, right = bx - hx, bx + hx - over
        board.position = (0.5 * (left + right), by, bz)
        board.half_extent_m = (0.5 * (right - left), hy, hz)


def _back_spot(m, pick, width_of):
    """(choice, (x0, y0, y1)): the back's free region at its far end
    (connector_grid.back_region: inside its flanges and their screws), and
    `pick(height)` -- what stands in it, or ValueError -- of width
    `width_of(choice)`; the back taken down its styles until one fits."""
    import connector_grid as cg
    import lab_instrument as lab
    styles = [s for s in lab.BACK_STYLES
              if lab.BACK_STYLES.index(s) >= lab.BACK_STYLES.index(lab.back_style(m) or "full")]
    for style in styles:
        lab.set_back(m, style)
        (x0, x1, y0, y1), _face = cg.back_region(m)
        try:
            choice = pick(y1 - y0)
        except ValueError:
            continue
        if width_of(choice) <= x1 - x0:
            return choice, (x0, y0, y1)
    raise ValueError(f"{m.identity}: no room on its back")


def _back_heatsink(m, room, rated):
    """A finned extrusion on the back's far end: base plate on the panel,
    fins upright out the back, the regulators' bolts through the panel."""
    ident = m.identity
    import fasteners
    fins = max(4, min(12, int(rated // 4) + 4))
    pitch, fin_t, base_t = 0.006, 0.0015, 0.004
    width = fins * pitch

    def pick(h):
        if h < 0.015:
            raise ValueError("too low for a heatsink")
        return h
    height, (x0, y0, y1) = _back_spot(m, pick, lambda _h: width)
    fin_d = 0.018 if height < 0.03 else 0.025
    x = x0 + 0.5 * width
    y = 0.5 * (y0 + y1)
    z_face = room["z_back"] - 0.002
    parts = [_box(f"{ident}.heatsink", (x, y, z_face - 0.5 * base_t), (0.5 * width, 0.5 * height, 0.5 * base_t),
                  "black_anodize", "heatsink", back_keepout=True)]
    for k in range(fins):
        fx = x - 0.5 * width + (k + 0.5) * pitch
        parts.append(_box(f"{ident}.heatsink_fin_{k}", (fx, y, z_face - base_t - 0.5 * fin_d),
                          (0.5 * fin_t, 0.5 * height, 0.5 * fin_d), "black_anodize", "heatsink-dress",
                          back_keepout=True))
    area = 2 * fins * height * fin_d + width * height
    parts[0].attributes["thermal"] = {"r_th_k_per_w": 1.0 / (FIN_FILM * area), "heat_w": 0.5 * rated * 0.2}
    for k, dx in enumerate((-0.25, 0.25)):
        at = (x + dx * width, y, room["z_back"] + 0.0001)
        parts.append(_box(f"{ident}.heatsink_device_{k}", (at[0], at[1], at[2] + 0.0025), (0.005, 0.0075, 0.0025),
                          "black_matte_paint", "power-dress", back_keepout=True))
        parts.append(fasteners.fastener(f"{ident}.heatsink_bolt_{k}", (at[0], at[1], at[2] + 0.005),
                                        (0.0, 0.0, 1.0), thread="M3", head="pan", material="steel-plate",
                                        mass_kg=0.001, attributes={"back_keepout": True}))
    return parts


def fit_power_and_cooling(m, *, supply="auto", cooling="auto", latch=None):
    """`fit_power` then `fit_cooling`, in place; the cooling mode chosen."""
    bay = fit_power(m, kind=supply, latch=latch)
    if bay is None:
        return None
    return fit_cooling(m, cooling, bay=bay)


# ---------------------------------------------------------------------
#  FANS DRAWN AS BUILT
# ---------------------------------------------------------------------
BLADES = 7


def _fan_dress(node):
    f = node["fan"]
    size, depth = f["size_m"], f["depth_m"]
    n = np.asarray(f["axis"], np.float64)
    a = np.array((0.0, 1.0, 0.0)) if abs(n[1]) < 0.9 else np.array((1.0, 0.0, 0.0))
    b = np.cross(n, a)
    c = np.asarray(node["reference_position"], np.float64)
    ident = node["identity"]
    bore = 0.47 * size
    hub = 0.17 * size
    node.update(shape="rounded-loft", loft_normal=n.tolist(), loft_u=b.tolist(),
                loft_half_m=[0.5 * size, 0.5 * size], loft_radius_m=0.08 * size, loft_cap=True,
                loft_hole_m=[0.0, 0.0, bore, bore, bore], fan_detailed=True,
                loft_profile_m=[[0.0, -0.5 * depth], [0.0, 0.5 * depth]])
    out = [_box(f"{ident}.bore", c, (bore, bore, bore), "pvc-insulation", "fan-dress", shape="lathe",
                lathe_axis=n.tolist(), lathe_u=a.tolist(), lathe_segments=40,
                lathe_profile_m=[[0.5 * depth, bore], [-0.5 * depth, bore]]),
           _drum(f"{ident}.hub", c, n.tolist(), hub, 0.85 * depth, "pvc-insulation", "fan-dress"),
           _drum(f"{ident}.label", c + n * (0.425 * depth + 0.00005), n.tolist(), 0.8 * hub, 0.0001,
                 "white-enamel", "fan-dress")]
    span = bore - hub - 0.0008
    chord = 0.9 * math.pi * 2 * (hub + 0.5 * span) / BLADES
    rake = math.radians(32.0)
    for k in range(BLADES):
        th = 2 * math.pi * k / BLADES
        er = a * math.cos(th) + b * math.sin(th)
        et = -a * math.sin(th) + b * math.cos(th)
        t = et * math.cos(rake) + n * math.sin(rake)
        w = np.cross(er, t)
        at = c + er * (hub + 0.5 * span)
        out.append(_box(f"{ident}.blade_{k}", at, (0.5 * span, 0.5 * min(chord, depth / math.sin(rake) * 0.9), 0.0003),
                        "pvc-insulation", "fan-dress", box_axes=[er.tolist(), t.tolist(), w.tolist()]))
    # the struts holding the motor, on the fan's back face
    for k in range(3):
        th = 2 * math.pi * k / 3 + 0.3
        er = a * math.cos(th) + b * math.sin(th)
        out.append(_box(f"{ident}.strut_{k}", c - n * (0.5 * depth - 0.0006) + er * (0.5 * (hub + bore)),
                        (0.5 * (bore - hub), 0.0008, 0.0006), "pvc-insulation", "fan-dress",
                        box_axes=[er.tolist(), np.cross(n, er).tolist(), n.tolist()]))
    return out


def detailed_cooling(doc):
    """`doc` (a machine's graph) with every fan drawn as built. Idempotent."""
    from light_table_parts import _contact
    doc = copy.deepcopy(doc)
    added_nodes, added_edges = [], []
    for node in list(doc["nodes"]):
        if node.get("part_role") != "fan" or node.get("fan_detailed"):
            continue
        dress = _fan_dress(node)
        host = Machine(identity=node["identity"], label="fan dress", power="self-contained",
                       medium="mechanical", note="")
        host.parts = dress
        host.lines = [_contact(f"{node['identity']}.dress_{k}", dress[0].identity, p.identity)
                      for k, p in enumerate(dress[1:])]
        graph = host.build_graph()
        for added in graph["nodes"]:
            if node.get("placement") is not None:
                added["placement"] = node["placement"]
            added_nodes.append(added)
        added_edges += graph["edges"]
    doc["nodes"] = list(doc["nodes"]) + added_nodes
    doc["edges"] = list(doc.get("edges", [])) + added_edges
    return doc
