"""Rack UPSes: a battery string, the boards that charge it, condition the
line and invert it back to mains, and a front of big LED readouts.

THE RANGE (`MODELS`) runs by battery technology and capacity, the case's
height and depth following from what the battery takes:

  ups-1000-lfp   1U, 1000 VA: a lithium iron phosphate pack of 32700 cells,
                 16S2P (51.2 V, 12 Ah), lying flat; a high-frequency
                 inverter (ferrite transformers, no mains-frequency iron);
                 input protected by a panel fuse.
  ups-1500-vrla  2U, 1500 VA: four 12 V 9 Ah VRLA blocks in series (48 V),
                 lying on their sides, two by two; a low-frequency inverter
                 through a toroidal output transformer; a push-to-reset
                 input breaker; an external battery pack connector.
  ups-3000-vrla  3U, 3000 VA: eight 12 V 9 Ah VRLA blocks (96 V) standing,
                 four by two; a bigger toroid; a hydraulic-magnetic rocker
                 breaker on its 30 A twist-lock cord; C19s beside its C13s.

The batteries sit at the front left, behind the front panel, where a rack
UPS keeps them so they can be changed from the front; the display board
stands behind the readouts at the front right, the control board behind it.
At the back: the hardwired input cord (a UPS is fed from the wall, never
from a strip), its protection, the BACKED outlets (battery and conditioner),
two PASS-THROUGH outlets (surge only, straight from the input: what a strip
of loads that need no battery plugs into), the serial and network ports,
the external battery connector where it has one, and the rear exhaust fan.

THE BOARDS, each a board with its components, joined to the control board
by IDC ribbon cables (connector_bin.ribbon_cable):

  input & conditioner  EMI choke and X capacitors, MOVs, the input relay;
                       the AVR autotransformer and its two tap relays (the
                       line conditioner, switched by the AVR button);
  charger              a flyback transformer, its switch on a small
                       heatsink, the output choke and capacitors;
  inverter             MOSFETs bolted to a finned bar, the bulk capacitors,
                       the output transformer (or the HF ferrites);
  control              the microcontroller, the display driver, the outlet
                       group relays, the buzzer, the comms ports' headers;
  display              the readouts' LED modules, behind the window.

THE FRONT: the readouts (segment_display) in the colour chosen with the
DISPLAY button (blue, red or green): input and output volts and hertz,
load and battery percent, runtime minutes, a load bar and a battery bar,
and the status LEDs ONLINE, BATTERY, AVR, BYPASS and FAULT. MODE chooses
ONLINE (always on: double conversion, the inverter carries the load all
the time) or STANDBY (emergency: the load rides the conditioned line, the
inverter takes over when the line fails). AVR switches the conditioner.

What each model's numbers mean (`ratings`): its nominal and usable watt-
hours from dc_power's chemistries, its runtime at a load, its charger's
current. The circuit as chips, traces and ribbons is pcb_ups.
"""
from __future__ import annotations

import math

import numpy as np

import connector_bin as cbin
import cooling_parts as cool
import dc_power
import lab_instrument as lab
import led_parts
import segment_display as seg
import synth_rack_parts as srp
from machines import MachinePart

#: VRLA 12 V 9 Ah block (length, width, height over the terminals) and its
#: F2 tabs; a 32700 LiFePO4 cell (diameter, length), 3.2 V 6 Ah
VRLA_9AH = dict(volts=12.0, ah=9.0, size=(0.151, 0.065, 0.100), mass=2.7)
CELL_32700 = dict(volts=3.2, ah=6.0, d=0.0322, l=0.0705, mass=0.14)

MODELS = {
    "ups-1000-lfp": dict(units=1, depth=0.45, va=1000, watts=900, chemistry="lifepo4",
                         pack=dict(kind="cells", series=16, parallel=2, across=8, rows=4), bus_v=51.2,
                         inverter="high-frequency", efficiency=0.94, protection=("fuse", 12),
                         backed=("C13",) * 3, bypass=1, external_battery=True, plug=("NEMA-5-15P", 15),
                         digit_h=0.0095),
    "ups-1500-vrla": dict(units=2, depth=0.50, va=1500, watts=1350, chemistry="agm",
                          pack=dict(kind="blocks", count=4, across=2, rows=2, standing=False), bus_v=48.0,
                          inverter="low-frequency", efficiency=0.90, protection=("push", 15),
                          backed=("C13",) * 6, bypass=2, external_battery=True, plug=("NEMA-5-15P", 15),
                          digit_h=0.0125),
    "ups-3000-vrla": dict(units=3, depth=0.60, va=3000, watts=2700, chemistry="agm",
                          pack=dict(kind="blocks", count=8, across=4, rows=2, standing=True), bus_v=96.0,
                          inverter="low-frequency", efficiency=0.91, protection=("magnetic", 30),
                          backed=("C13",) * 6 + ("C19",) * 2, bypass=2, external_battery=True,
                          plug=("NEMA-L5-30P", 30), digit_h=0.0160),
}
MODES = ("ONLINE", "STANDBY")
#: a charger's current as a fraction of capacity (C-rate) by chemistry
CHARGE_C = {"agm": 0.10, "lifepo4": 0.30}


def ratings(model, load=0.5):
    """A model's numbers: nominal and usable Wh, the runtime (minutes) at
    `load` (a fraction of its watts), its charger's current and power."""
    spec = MODELS[model]
    chem = dc_power.CHEMISTRY_BY_KEY[spec["chemistry"]]
    pack = spec["pack"]
    ah = VRLA_9AH["ah"] if pack["kind"] == "blocks" else CELL_32700["ah"] * pack["parallel"]
    nominal = spec["bus_v"] * ah
    usable = nominal * chem.usable_depth
    draw = max(1e-9, spec["watts"] * load) / spec["efficiency"]
    amps = CHARGE_C[spec["chemistry"]] * ah
    return {"nominal_wh": nominal, "usable_wh": usable, "runtime_min": 60.0 * usable / draw, "pack_ah": ah,
            "charge_a": amps, "charge_w": amps * spec["bus_v"] * 1.15, "chemistry": chem.label}


# ---------------------------------------------------------------------
#  INSIDE
# ---------------------------------------------------------------------
def _batteries(ident, spec, room, x0, z_front):
    """The battery tray and string from (x0, ·, z_front) back: [parts], and
    the tray's (x0, x1, z0, z1)."""
    parts = []
    y = room["y0"] + 0.002
    pack = spec["pack"]
    if pack["kind"] == "blocks":
        L, W, H = VRLA_9AH["size"]
        # lying on its side: length across, height back, width up; standing: width across, length back
        sx, sz, sy = (W, L, H) if pack["standing"] else (L, H, W)
        pitch_x, pitch_z = sx + 0.006, sz + 0.008
        k = 0
        for r in range(pack["rows"]):
            for c in range(pack["across"]):
                cx = x0 + 0.003 + (c + 0.5) * pitch_x
                cz = z_front - (r + 0.5) * pitch_z
                parts.append(cool._box(f"{ident}.battery_{k}", (cx, y + 0.5 * sy, cz), (0.5 * sx, 0.5 * sy, 0.5 * sz),
                                       "vrla-case", "battery",
                                       battery={"chemistry": spec["chemistry"], "volts": VRLA_9AH["volts"],
                                                "ah": VRLA_9AH["ah"], "string_index": k}))
                # the lid's two F2 tabs, red + and black -, on the face toward the boards
                if pack["standing"]:
                    tab_at = [(cx - 0.018, y + sy + 0.003, cz - 0.04), (cx - 0.018, y + sy + 0.003, cz + 0.04)]
                else:
                    tab_at = [(cx - 0.045, y + 0.5 * sy, cz - 0.5 * sz - 0.003),
                              (cx + 0.045, y + 0.5 * sy, cz - 0.5 * sz - 0.003)]
                for j, (q, mat) in enumerate(zip(tab_at, ("cable-band-red", "black_matte_paint"))):
                    parts.append(cool._box(f"{ident}.battery_{k}_tab_{j}", q, (0.0032, 0.004, 0.003), "nickel-plate",
                                           "battery-terminal"))
                    parts.append(cool._box(f"{ident}.battery_{k}_boot_{j}", (q[0], q[1] + 0.003, q[2]),
                                           (0.0045, 0.0015, 0.0045), mat, "battery-terminal"))
                k += 1
        x1 = x0 + 0.006 + pack["across"] * pitch_x
        z1 = z_front - pack["rows"] * pitch_z
        top = y + sy
    else:
        # the cells in parallel groups of `parallel`, side by side in a row, every group facing the other way
        # from the last (its + end where the last had its -), so one nickel strip at a time joins a group's +
        # to the next's - in series: a row's groups zigzag end to end, and the last group of a row joins the
        # first of the next by a link down the row's end. A row holds whole groups.
        d, length = CELL_32700["d"], CELL_32700["l"]
        P, S = pack["parallel"], pack["series"]
        if pack["across"] % P or pack["across"] * pack["rows"] != P * S:
            raise ValueError(f"{ident}: {pack['rows']} rows of {pack['across']} cells is not {S}S{P}P in whole groups")
        per_row = pack["across"] // P
        pitch_x, pitch_z = d + 0.0010, length + 0.004
        cell_x = lambda c: x0 + 0.004 + (c + 0.5) * pitch_x                 # noqa: E731
        row_z = lambda r: z_front - 0.004 - (r + 0.5) * pitch_z            # noqa: E731
        k = 0
        for r in range(pack["rows"]):
            for c in range(pack["across"]):
                g = r * per_row + c // P
                parts.append(cool._drum(f"{ident}.cell_{k}", (cell_x(c), y + 0.5 * d, row_z(r)), (0.0, 0.0, 1.0),
                                        0.5 * d, length - 0.002, "lfp-sleeve", "battery",
                                        battery={"chemistry": "lifepo4", "volts": CELL_32700["volts"],
                                                 "ah": CELL_32700["ah"], "cell_index": k, "group": g,
                                                 "positive_end": 1.0 if g % 2 == 0 else -1.0}))
                k += 1

        def strip(name, r, c0, c1, end):
            """a nickel strip across cells c0..c1 of row r at its `end` (+1 the +z ends)."""
            xa, xb = cell_x(c0) - 0.5 * d, cell_x(c1) + 0.5 * d
            parts.append(cool._box(f"{ident}.strip_{name}", (0.5 * (xa + xb), y + 0.5 * d,
                                                              row_z(r) + end * (0.5 * length + 0.0002)),
                                   (0.5 * (xb - xa), 0.35 * d, 0.0002), "nickel-plate", "battery-terminal"))
        group_end = lambda g: 1.0 if g % 2 == 0 else -1.0                   # noqa: E731  (its + end)
        cells = lambda g: (g % per_row * P, g % per_row * P + P - 1)        # noqa: E731
        strip("negative_terminal", 0, *cells(0), -group_end(0))
        for g in range(S - 1):
            r, r2 = g // per_row, (g + 1) // per_row
            if r == r2:                     # the next group beside it: one strip over both, at g's + end
                strip(f"{g}_{g + 1}", r, cells(g)[0], cells(g + 1)[1], group_end(g))
            else:                           # down the row's end to the next row: a strip on each, and a link
                strip(f"{g}_out", r, *cells(g), group_end(g))
                strip(f"{g + 1}_in", r2, *cells(g + 1), group_end(g))
                lx = cell_x(pack["across"] - 1) + 0.5 * d + 0.0012
                za, zb = row_z(r) + group_end(g) * 0.5 * length, row_z(r2) + group_end(g) * 0.5 * length
                parts.append(cool._box(f"{ident}.link_{g}_{g + 1}", (lx, y + 0.5 * d, 0.5 * (za + zb)),
                                       (0.0008, 0.35 * d, 0.5 * abs(za - zb)), "nickel-plate", "battery-terminal"))
        last = S - 1
        strip("positive_terminal", last // per_row, *cells(last), group_end(last))
        # the pack's BMS board along its back
        parts.append(cool._box(f"{ident}.bms_board",
                               (x0 + 0.004 + 0.5 * pack["across"] * pitch_x, y + 0.5 * d,
                                z_front - 0.006 - pack["rows"] * pitch_z),
                               (0.5 * pack["across"] * pitch_x - 0.004, 0.45 * d, 0.0008), "fr4-laminate",
                               "circuit-board", board="battery-management"))
        x1 = x0 + 0.008 + pack["across"] * pitch_x
        z1 = z_front - 0.010 - pack["rows"] * pitch_z
        top = y + d
    # the tray: a folded steel pan under the string
    parts.insert(0, cool._box(f"{ident}.battery_tray", (0.5 * (x0 + x1), room["y0"] + 0.001, 0.5 * (z_front + z1)),
                              (0.5 * (x1 - x0), 0.001, 0.5 * (z_front - z1)), "steel-plate", "structure"))
    return parts, (x0, x1, z1, z_front), top


def _board(ident, name, x0, x1, z0, z1, room, **attrs):
    y = room["y0"] + 0.006
    return cool._box(f"{ident}.{name}_board", (0.5 * (x0 + x1), y, 0.5 * (z0 + z1)),
                     (0.5 * (x1 - x0), 0.0008, 0.5 * (z1 - z0)), "fr4-laminate", "circuit-board",
                     board=name, **attrs), y + 0.0008


def _cap(ident, name, x, top, z, r, h):
    """An upright electrolytic: its can and its top's vent cross."""
    return [cool._drum(f"{ident}.{name}", (x, top + 0.5 * h, z), (0.0, 1.0, 0.0), r, h, "black_anodize",
                       "component", component="electrolytic"),
            cool._drum(f"{ident}.{name}_top", (x, top + h + 0.0001, z), (0.0, 1.0, 0.0), 0.85 * r, 0.0002,
                       "aluminium", "component")]


def _toroid(ident, name, x, top, z, od, h, material="copper"):
    r = 0.5 * od
    return cool._box(f"{ident}.{name}", (x, top + 0.5 * h, z), (r, 0.5 * h, r), material, "transformer",
                     shape="lathe", lathe_axis=[0.0, 1.0, 0.0], lathe_u=[1.0, 0.0, 0.0], lathe_segments=36,
                     lathe_profile_m=[[-0.5 * h, 0.30 * r], [-0.5 * h, 0.85 * r], [-0.35 * h, r], [0.35 * h, r],
                                      [0.5 * h, 0.85 * r], [0.5 * h, 0.30 * r], [0.35 * h, 0.22 * r],
                                      [-0.35 * h, 0.22 * r], [-0.5 * h, 0.30 * r]])


def _ferrite(ident, name, x, top, z, size):
    """An EE ferrite transformer on its bobbin."""
    s = size
    return [cool._box(f"{ident}.{name}_bobbin", (x, top + 0.45 * s, z), (0.45 * s, 0.45 * s, 0.35 * s),
                      "black-nylon", "transformer"),
            cool._box(f"{ident}.{name}_core", (x, top + 0.5 * s, z), (0.5 * s, 0.5 * s, 0.16 * s),
                      "black_anodize", "transformer")]


def _relay(ident, name, x, top, z, size=0.010, colour="cable-band-blue"):
    return cool._box(f"{ident}.{name}", (x, top + 0.75 * size, z), (1.0 * size, 0.75 * size, 0.65 * size),
                     colour, "component", component="relay")


def _chip(ident, name, x, top, z, half, **attrs):
    return cool._box(f"{ident}.{name}", (x, top + 0.0007, z), (half[0], 0.0007, half[1]), "black_matte_paint",
                     "component", **attrs)


def _header(ident, name, x, top, z, pins):
    parts = cbin.idc_header(f"{ident}.{name}", (x, top, z), (1.0, 0.0, 0.0), pins=pins)
    mouth = np.array((x, top + cbin.IDC_HEIGHT, z))
    return parts, mouth


def _heatsink_bar(ident, name, x0, x1, top, z, height, fins=10):
    """A finned aluminium bar along x at z: its spine and fins standing back."""
    parts = [cool._box(f"{ident}.{name}", (0.5 * (x0 + x1), top + 0.5 * height, z), (0.5 * (x1 - x0), 0.5 * height, 0.002),
                       "aluminium", "heatsink")]
    for k in range(fins):
        fy = top + 0.004 + (height - 0.006) * k / max(fins - 1, 1)
        parts.append(cool._box(f"{ident}.{name}_fin_{k}", (0.5 * (x0 + x1), fy, z - 0.010),
                               (0.5 * (x1 - x0), 0.0006, 0.009), "aluminium", "heatsink"))
    return parts


# ---------------------------------------------------------------------
#  THE UPS
# ---------------------------------------------------------------------
def ups(model="ups-1500-vrla", *, mode="ONLINE", avr=True, colour="blue", load=0.42, battery=0.97,
        line_v=120.0, equipment_cards=False):
    """A rack UPS of `MODELS[model]`, built as set: `mode` ONLINE (always on)
    or STANDBY (emergency), `avr` its line conditioner, `colour` its
    readouts, showing `load` and `battery` (fractions) at `line_v`."""
    spec = MODELS[model]
    if mode not in MODES:
        raise ValueError(f"MODE is {MODES}")
    rate = ratings(model, load)
    ident = model
    units, depth = spec["units"], spec["depth"]
    chassis_units = max(units, 2) if equipment_cards else units
    if equipment_cards:
        depth += .100
    m, (cx, cy), face = srp.rack_chassis(
        ident, f"UPS {spec['va']} VA ({rate['chemistry']})",
        f"A {chassis_units}U rack UPS, {spec['va']} VA / {spec['watts']} W: {rate['chemistry']} at {spec['bus_v']:.0f} V, "
        f"{rate['nominal_wh']:.0f} Wh; a {spec['inverter']} inverter; ONLINE or STANDBY, a switchable line "
        "conditioner, big LED readouts in blue, red or green; backed and pass-through outlets on the back.",
        units=chassis_units, depth=0.5 * depth, rated_w=25.0, supply="smps",
        cooling="rear" if units > 1 else "heatsink",
        full=True)
    # The wall cord is captive. On the updated assembly the rear rocker isolates
    # utility input, and the front POWER button still switches the backed load.
    gone = {p.identity for p in m.parts if p.part_role == "power-inlet"
            or (not equipment_cards and p.identity.endswith((".power_bezel", ".power_switch")))
            or p.identity.rsplit(".", 1)[-1] in {
                "switch_header", "switch_line", "switch_common", "switch_ground", "switch_feed"}}
    inlet_at = next(p.position for p in m.parts if p.part_role == "power-inlet")
    m.parts = [p for p in m.parts if p.identity not in gone]
    m.lines = [ln for ln in m.lines if not any(g in str(vars(ln)) for g in gone)]
    room = cool.interior(m)
    hx = room["x"]
    back = room["z_back"]
    z_front = room["z_front"] - 0.004
    # ---- the battery string, front left
    batt, (bx0, bx1, bz0, bz1), _top = _batteries(ident, spec, room, -hx + 0.004, z_front)
    m.parts += batt
    supply = next(p for p in m.parts if p.part_role == "power-supply")
    sx0 = supply.position[0] - supply.half_extent_m[0]
    sz1 = supply.position[2] + supply.half_extent_m[2]
    # ---- the boards behind the batteries
    zb0, zb1 = back + (.112 if equipment_cards else .012), bz0 - .010
    span = sx0 - 0.006 - (-hx + 0.004)
    cols = {"inverter": 0.42, "charger": 0.22, "conditioner": 0.36}
    x = -hx + 0.004
    boards = {}
    headers = {}
    lift = room["y1"] - room["y0"]
    hcomp = lift - 0.012
    for name, share in cols.items():
        x1 = x + share * span - 0.004
        board, top = _board(ident, name, x, x1, zb0, zb1, room)
        m.parts.append(board)
        boards[name] = (x, x1, zb0, zb1, top)
        x = x1 + 0.004
    # inverter: the finned bar across its front with the MOSFETs bolted on, bulk caps, the transformer
    x0, x1, z0, z1, top = boards["inverter"]
    fets = 4 if spec["inverter"] == "high-frequency" else 8
    hs_h = min(0.040, hcomp)
    m.parts += _heatsink_bar(ident, "inverter_heatsink", x0 + 0.006, x1 - 0.006, top, z1 - 0.016, hs_h,
                             fins=6 if units == 1 else 10)
    for k in range(fets):
        fx = x0 + 0.012 + (x1 - x0 - 0.024) * (k + 0.5) / fets
        m.parts.append(cool._box(f"{ident}.mosfet_{k}", (fx, top + 0.009, z1 - 0.0125), (0.005, 0.0075, 0.0022),
                                 "black_matte_paint", "component", component="mosfet-to247"))
        m.parts.append(cool._box(f"{ident}.mosfet_{k}_tab", (fx, top + 0.011, z1 - 0.0145), (0.005, 0.0060, 0.0004),
                                 "nickel-plate", "component"))
    caps = 3 if units == 1 else 4
    cap_h = min(0.050, hcomp) if units > 1 else min(0.020, hcomp)
    cap_r = 0.009 if units == 1 else 0.0125
    for k in range(caps):
        m.parts += _cap(ident, f"bulk_cap_{k}", x0 + 0.016 + k * (2 * cap_r + 0.004), top, z1 - 0.045, cap_r, cap_h)
    if spec["inverter"] == "low-frequency":
        od = min(0.85 * (z1 - z0 - 0.07), 0.85 * (x1 - x0), 0.20)
        th = min(hcomp, 0.075)
        m.parts.append(_toroid(ident, "output_transformer", 0.5 * (x0 + x1), top, z0 + 0.5 * od + 0.008, od, th))
        m.parts[-1].attributes["transformer"] = {"kind": "toroid", "va": spec["va"], "role": "inverter output"}
    else:
        for k in range(2):
            m.parts += _ferrite(ident, f"hf_transformer_{k}", x0 + 0.030 + k * 0.040, top, z0 + 0.030,
                                min(0.026, hcomp))
        m.parts.append(_toroid(ident, "output_choke", x1 - 0.030, top, z0 + 0.030, 0.034, min(0.016, hcomp),
                               material="cable-band-yellow"))
    hp, mouth = _header(ident, "inverter_header", x0 + 0.5 * (x1 - x0), top, z1 - 0.030, 16)
    m.parts += hp
    headers["inverter"] = mouth
    # charger: flyback ferrite, its switch on a little heatsink, the choke, caps, a relay
    x0, x1, z0, z1, top = boards["charger"]
    m.parts += _ferrite(ident, "charger_flyback", 0.5 * (x0 + x1), top, z0 + 0.030, min(0.024, hcomp))
    m.parts += _heatsink_bar(ident, "charger_heatsink", x0 + 0.006, x0 + 0.030, top, z1 - 0.040, min(0.024, hcomp),
                             fins=4)
    m.parts.append(_toroid(ident, "charger_choke", x1 - 0.018, top, z1 - 0.060, 0.022, min(0.012, hcomp),
                           material="cable-band-yellow"))
    for k in range(2):
        m.parts += _cap(ident, f"charger_cap_{k}", x0 + 0.012 + 0.018 * k, top, z0 + 0.075, 0.006,
                        min(0.020, hcomp))
    m.parts.append(_relay(ident, "charger_relay", x1 - 0.015, top, z0 + 0.075))
    # its bridge rectifier (a GBU, standing) and its switch (a TO-220 on the little heatsink)
    m.parts.append(cool._box(f"{ident}.charger_bridge", (x0 + 0.050, top + 0.009, z0 + 0.012), (0.011, 0.009, 0.0018),
                             "black_matte_paint", "component", component="bridge-rectifier-gbu"))
    m.parts.append(cool._box(f"{ident}.charger_switch", (x0 + 0.018, top + 0.008, z1 - 0.044), (0.005, 0.0075, 0.0022),
                             "black_matte_paint", "component", component="mosfet-to220"))
    hp, mouth = _header(ident, "charger_header", 0.5 * (x0 + x1), top, z1 - 0.012, 10)
    m.parts += hp
    headers["charger"] = mouth
    # input & conditioner: EMI choke, X caps, MOVs, input relay; the AVR autotransformer and its tap relays
    x0, x1, z0, z1, top = boards["conditioner"]
    m.parts.append(_toroid(ident, "avr_autotransformer", x0 + 0.5 * min(x1 - x0, 0.11), top,
                           z1 - 0.5 * min(x1 - x0, 0.11) - 0.010, min(x1 - x0 - 0.01, 0.11), min(hcomp, 0.045)))
    m.parts[-1].attributes["transformer"] = {"kind": "autotransformer", "role": "AVR buck/boost",
                                             "taps": ["buck -12%", "through", "boost +12%"]}
    for k in range(2):
        m.parts.append(_relay(ident, f"avr_tap_relay_{k}", x1 - 0.016, top, z1 - 0.030 - 0.026 * k, 0.011))
    m.parts.append(_toroid(ident, "emi_choke", x0 + 0.020, top, z0 + 0.020, 0.026, min(0.014, hcomp),
                           material="black_anodize"))
    for k in range(2):
        m.parts.append(cool._box(f"{ident}.x_cap_{k}", (x0 + 0.045 + 0.016 * k, top + 0.008, z0 + 0.018),
                                 (0.006, 0.008, 0.0035), "cable-band-yellow", "component", component="x2-capacitor"))
    for k in range(3):
        m.parts.append(cool._drum(f"{ident}.mov_{k}", (x0 + 0.090 + 0.012 * k, top + 0.010, z0 + 0.016),
                                  (0.0, 0.0, 1.0), 0.0065, 0.004, "cable-band-blue", "component", component="mov"))
    m.parts.append(_relay(ident, "input_relay", x1 - 0.020, top, z0 + 0.022, 0.012, "black_matte_paint"))
    m.parts.append(_relay(ident, "transfer_relay", x1 - 0.020, top, z0 + 0.052, 0.012, "black_matte_paint"))
    hp, mouth = _header(ident, "conditioner_header", 0.5 * (x0 + x1), top, z0 + 0.045, 10)
    m.parts += hp
    headers["conditioner"] = mouth
    # ---- the control board: front right, right of the batteries, behind the display board
    cx0, cx1 = bx1 + 0.006, hx - 0.006
    cz1 = z_front - 0.022
    cz0 = max(sz1 + 0.006, bz0 - 0.002) if supply.position[2] > bz0 else bz0
    cz0 = max(cz0, sz1 + 0.006)
    ctrl, ctop = _board(ident, "control", cx0, cx1, cz0, cz1, room)
    m.parts.append(ctrl)
    mid_x = 0.5 * (cx0 + cx1)
    m.parts.append(_chip(ident, "mcu", mid_x, ctop, 0.5 * (cz0 + cz1), (0.007, 0.007), component="mcu-lqfp64"))
    m.parts.append(_chip(ident, "display_driver", mid_x, ctop, cz1 - 0.020, (0.0055, 0.0025),
                         component="led-matrix-driver"))
    m.parts.append(cool._drum(f"{ident}.crystal", (mid_x + 0.012, ctop + 0.0018, 0.5 * (cz0 + cz1)),
                              (1.0, 0.0, 0.0), 0.0018, 0.010, "nickel-plate", "component"))
    m.parts.append(cool._drum(f"{ident}.buzzer", (mid_x - 0.016, ctop + 0.004, 0.5 * (cz0 + cz1) + 0.010),
                              (0.0, 1.0, 0.0), 0.006, 0.008, "black_matte_paint", "component", component="buzzer"))
    groups = 2 if units > 1 else 1
    for k in range(groups):
        m.parts.append(_relay(ident, f"outlet_group_relay_{k}", mid_x - 0.012 + 0.024 * k, ctop, cz0 + 0.016, 0.010))
    ribbons_from = {}
    for k, name in enumerate(("inverter", "charger", "conditioner", "display")):
        pins = {"inverter": 16, "display": 16}.get(name, 10)
        z = cz0 + 0.040 + 0.024 * k
        hp, mouth = _header(ident, f"control_{name}_header", mid_x, ctop, min(z, cz1 - 0.030), pins)
        m.parts += hp
        ribbons_from[name] = (mouth, pins)
    # ---- the display board, standing behind the front panel at the right
    win_cx = 0.5 * (bx1 + hx) + 0.0
    dh = 2.0 * srp.panel_room(units) - 0.010
    m.parts.append(cool._box(f"{ident}.display_board", (win_cx, room["y0"] + 0.004 + 0.5 * min(dh, lift - 0.004),
                                                         z_front - 0.004),
                             (0.5 * (hx - bx1) - 0.010, 0.5 * min(dh, lift - 0.004), 0.0008), "fr4-laminate",
                             "circuit-board", board="display"))
    # its header on its foot, mouth up, under the control board's front edge
    hp, mouth = _header(ident, "display_header", win_cx, room["y0"] + 0.002, z_front - 0.014, 16)
    m.parts += hp
    headers["display"] = mouth
    # ---- the ribbons: control to each board
    for name, (a_at, pins) in ribbons_from.items():
        b_at = headers[name]
        lift_r = max(0.006, min(0.016, room["y1"] - max(a_at[1], b_at[1]) - 0.004))
        top_r = max(a_at[1], b_at[1]) + lift_r
        via = [(a_at[0], top_r, b_at[2])] if abs(a_at[2] - b_at[2]) > 0.02 and abs(a_at[0] - b_at[0]) > 0.02 else []
        m.parts += cbin.ribbon_cable(f"{ident}.ribbon_{name}", a_at, b_at, (1.0, 0.0, 0.0), pins=pins, lift=lift_r,
                                     via=via)
        m.parts[-1].attributes.setdefault("ribbon_route", {"from": "control", "to": name, "pins": pins})
    # ---- the battery harness: string to the inverter board, through an SB50 inside
    hx_b = 0.5 * (bx0 + bx1)
    y_h = room["y0"] + 0.012
    for k, mat in enumerate(("cable-band-red", "black_matte_paint")):
        p0 = (hx_b + (k - 0.5) * 0.04, y_h + 0.01, bz0 - 0.004)
        p1 = (hx_b + (k - 0.5) * 0.04, y_h + 0.01, boards["inverter"][3] + 0.010)
        p2 = (boards["inverter"][0] + 0.03 + 0.012 * k, boards["inverter"][4] + 0.004, boards["inverter"][3] - 0.004)
        m.parts.append(cbin._tube(f"{ident}.battery_lead_{k}", [p0, p1, p2], 0.0035, mat, sides=10,
                                  cable={"awg": 8, "role": "battery " + ("+" if k == 0 else "-")}))
    # ---- the front
    _front(m, ident, spec, rate, cx, cy, face, bx1, hx, mode=mode, avr=avr, colour=colour, load=load,
           battery=battery, line_v=line_v)
    # ---- the back
    _back(m, ident, spec, room, inlet_at, 0.5 * depth)
    power_board = next(part for part in m.parts if part.identity == f"{ident}.power_board")
    power_board.attributes.pop("switch_circuit", None)
    power_board.attributes["power_latch"] = cool.power_latch(m)
    if equipment_cards:
        gland = next(part for part in m.parts if part.part_role == "cable-gland")
        x, y, z = power_board.position
        hx, hy, hz = power_board.half_extent_m
        circuit, conductors = cool.switch_circuit(m, x + hx, z - hz, y + hy, inlet=gland)
        power_board.attributes["switch_circuit"] = circuit
        m.parts.extend(conductors)
    # ---- the power harnesses between the cord, the boards and the outlets
    import ups_harness
    ups_harness.fit(m, ident, room)
    # ---- the schematic: every component on the boards a part of this mesh
    import ups_schematic
    ups_schematic.annotate(m, model, spec)
    m.attributes = dict(getattr(m, "attributes", None) or {})
    m.attributes["ups"] = {"model": model, **{k: v for k, v in spec.items() if k != "pack"}, "pack": dict(spec["pack"]),
                           "ratings": rate, "mode": mode, "avr": bool(avr), "display_colour": colour}
    if equipment_cards:
        from ups_equipment import fit_cards

        fit_cards(m, room)
    return m


def _front(m, ident, spec, rate, cx, cy, face, bx1, hx, *, mode, avr, colour, load, battery, line_v):
    units = spec["units"]
    room_h = srp.panel_room(units)
    h = spec["digit_h"]
    pitch = (seg.WIDTH + 0.30) * h
    # the window over the readouts, right of centre; the status LEDs and buttons beside it
    pitch_f = 3 * (seg.WIDTH + 0.30) * h + 0.008      # a 3-digit readout and its gap
    w_x1 = hx - 0.075
    w_x0 = w_x1 - (5 if units == 1 else 3) * pitch_f - 0.016
    w_half = (0.5 * (w_x1 - w_x0), room_h - 0.006)
    w_c = (0.5 * (w_x0 + w_x1), cy)
    m.parts += seg.window(ident, w_c, w_half, face)
    fz = face + 0.0003
    out_v = line_v if not (avr and abs(line_v - 120.0) > 8) else 120.0
    runtime = min(999, int(round(rate["runtime_min"] * battery)))
    readouts = [("in_v", f"{line_v:3.0f}", "INPUT V", "input_v"), ("out_v", f"{out_v:3.0f}", "OUTPUT V", "output_v"),
                ("load", f"{load * 100:3.0f}", "LOAD %", "load_percent"),
                ("batt", f"{battery * 100:3.0f}", "BATT %", "battery_percent"),
                ("runtime", f"{runtime:3d}", "RUNTIME MIN", "runtime_min")]
    fw = pitch_f
    if units == 1:
        rows = [readouts]
        ys = [cy - 0.002]
    else:
        rows = [readouts[:2] + [("hz", "60", "Hz", "output_hz")], readouts[2:]]
        ys = [cy + 0.45 * w_half[1], cy - 0.10 * w_half[1]]
    for row, y in zip(rows, ys):
        x = w_x0 + 0.010 + 0.5 * pitch
        for name, text, label, column in row:
            m.parts += seg.field(ident, name, text, x, y, fz, height=h, colour=colour, column=column,
                                 fmt="{:3.0f}" if len(text) == 3 else "{:2.0f}", label=label)
            x += fw
    if units > 1:
        by = cy - 0.72 * w_half[1]
        blen = 0.5 * (w_x1 - w_x0) - 0.020
        m.parts += seg.bar(ident, "load_bar", load, w_x0 + 0.010, by, fz, cells=10, length=blen, height=0.0035,
                           colour=colour, column="load_percent", label="LOAD")
        m.parts += seg.bar(ident, "battery_bar", battery, w_x0 + 0.020 + blen, by, fz, cells=10, length=blen,
                           height=0.0035, colour=colour, column="battery_percent", label="BATTERY")
    # status LEDs in a column left of the window
    on_battery = False
    status = [("online", "green", mode == "ONLINE" and not on_battery), ("battery", "amber", on_battery),
              ("avr", "green", avr), ("bypass", "amber", False), ("fault", "red", False)]
    if units == 1:
        status = status[:3] + status[4:]
    sy0 = cy + room_h - 0.006
    step = (2 * room_h - 0.010) / max(len(status) - 1, 1) if units > 1 else 0.0
    for k, (name, col, on) in enumerate(status):
        y = sy0 - k * step if units > 1 else cy
        x = w_x0 - 0.010 if units > 1 else w_x0 - 0.008 - 0.009 * k
        led = led_parts.led(ident, f"status_{name}", x, y, face, col,
                            {"column": f"status_{name}", "threshold": 0.5}, label=name.upper())
        if not on:
            led.material = led_parts.DARK[led.material]
        m.parts.append(led)
    # the buttons, right of the window: POWER (lit), MODE, AVR, DISPLAY, TEST
    bx = w_x1 + 0.020
    parts, lines = led_parts.lit_button(ident, "power", bx, cy + 0.35 * room_h, face, "green",
                                        {"control_role": "power", "control_label": "POWER", "setting": "power",
                                         "control_positions": ["OFF", "ON"]},
                                        {"column": "powered", "threshold": 0.5})
    m.parts += parts
    m.lines += lines
    buttons = [("mode", "MODE", list(MODES), MODES.index(mode)), ("avr", "AVR", ["OFF", "ON"], int(bool(avr))),
               ("display", "DISPLAY", list(seg.COLOURS), seg.COLOURS.index(colour)),
               ("test", "TEST", ["", "TEST"], 0)]
    for k, (name, label, positions, value) in enumerate(buttons):
        if units == 1:
            x, y = bx + 0.016 + 0.012 * (k % 2), cy + (0.006 if k < 2 else -0.006)
        else:
            x, y = bx + 0.016 * (k % 2), cy - 0.15 * room_h - 0.016 * (k // 2)
        m.parts.append(lab.push_button(ident, name, x, y, face,
                                       {"control_role": name, "control_label": label, "law_column": name,
                                        "control_positions": positions, "control_value": value,
                                        "label_region": srp._label(x, y - 0.0075, face)},
                                       latched=bool(value) and name in ("mode", "avr")))
    # the battery door's grille over the batteries, left: a field of slots
    slots = 9 if units > 1 else 6
    gx0, gx1 = -hx + 0.030, w_x0 - 0.030
    for k in range(slots):
        gx = gx0 + (gx1 - gx0) * (k + 0.5) / slots
        m.parts.append(MachinePart(f"{ident}.front_slot_{k}", "structural-member", (gx, cy, face + 0.0001),
                                   (0.0018, room_h - 0.010, 0.0001), mass_kg=0.0001, material="black_matte_paint",
                                   part_role="vent-slot"))


def _back(m, ident, spec, room, inlet_at, half_depth):
    """The back, laid from its mains end (where the inlet was) across: the
    cord's gland, its protection, the pass-through outlets, the backed
    outlets, the comms ports, the external battery connector; stepping over
    whatever is already there (the ground block, the fan)."""
    back = -half_depth                  # a chassis is centred on its depth: its back at -half
    out = (0.0, 0.0, -1.0)
    occupied = []
    for p in m.parts:
        near = p.position[2] - p.half_extent_m[2] < back + 0.03
        if near and (p.attributes.get("back_keepout") or p.attributes.get("power_switch") or
                     p.identity.endswith(".power_bezel") or p.part_role in ("ground-terminal-block", "heatsink")
                     or p.identity.split(".")[-1].startswith(("ground", "fan", "heatsink"))):
            occupied.append((p.position[0] - p.half_extent_m[0] - 0.004, p.position[0] + p.half_extent_m[0] + 0.004,
                             p.position[1] - p.half_extent_m[1], p.position[1] + p.half_extent_m[1]))
    y_lo = room["y0"] + 0.004
    y_hi = room["y1"] - 0.004
    cy = 0.5 * (y_lo + y_hi)
    # lanes across the back: one in 1U, two in 2U, three in 3U; each its own cursor from the mains end
    n = spec["units"]
    lanes = [cy] if n == 1 else [y_hi - 0.017, y_lo + 0.017] if n == 2 else [y_hi - 0.018, cy, y_lo + 0.018]
    cursor = {y: inlet_at[0] + 0.012 for y in lanes}

    def place(width, height, lane=None):
        """(x, y) of the next free spot `width` x `height` in `lane` (else
        the lane with the most room left)."""
        best = None
        for y in ([lanes[lane]] if lane is not None else lanes):
            x1 = cursor[y]
            while True:
                x0 = x1 - width
                clash = [o for o in occupied if o[0] < x1 and o[1] > x0 and o[2] < y + 0.5 * height
                         and o[3] > y - 0.5 * height]
                if not clash:
                    break
                x1 = min(o[0] for o in clash) - 0.002
            if x1 - width >= -room["x"] + 0.004 and (best is None or x1 > best[0]):
                best = (x1, y)
        if best is None:
            raise ValueError(f"{ident}: the back is full ({width:.3f} x {height:.3f} m more)")
        x1, y = best
        cursor[y] = x1 - width - 0.004
        occupied.append((x1 - width, x1, y - 0.5 * height, y + 0.5 * height))
        return x1 - 0.5 * width, y

    plug, amps = spec["plug"]
    x, y = place(0.032, 0.032, lane=len(lanes) - 1)
    m.parts.append(cbin._lathe(f"{ident}.cord_gland", (x, y, back), out,
                               [[0.0, 0.0], [0.0, 0.0130], [0.004, 0.0130], [0.004, 0.0115], [0.014, 0.0100],
                                [0.020, 0.0090], [0.020, 0.0]], "black-nylon", role="cable-gland", segments=6,
                               control_label="INPUT", mains_input={"plug": plug, "amps": amps}))
    m.parts.append(cbin._lathe(f"{ident}.input_cord", (x, y, back - 0.020), out,
                               [[0.0, 0.0], [0.0, 0.0072 if amps > 15 else 0.0045], [0.060, 0.0072 if amps > 15 else 0.0045],
                                [0.060, 0.0]], "pvc-grey-light", role="mains-cord", segments=20))
    kind, rating = spec["protection"]
    if kind == "fuse":
        x, y = place(0.018, 0.018, lane=len(lanes) - 1)
        m.parts += cbin.panel_fuse_holder(f"{ident}.input_fuse", (x, y, back), out, rating_a=rating)
    elif kind == "push":
        x, y = place(0.018, 0.018, lane=len(lanes) - 1)
        m.parts += cbin.push_breaker(f"{ident}.input_breaker", (x, y, back), out, rating_a=rating)
    else:
        x, y = place(0.030, 0.046, lane=len(lanes) - 1)
        m.parts += cbin.magnetic_breaker(f"{ident}.input_breaker", (x, y, back), out, rating_a=rating)
    for k in range(spec["bypass"]):
        x, y = place(0.031, 0.026, lane=len(lanes) - 1)
        parts = cbin.iec_c13_outlet(f"{ident}.bypass_{k}", (x, y, back), out, side="ups-bypass",
                                    label="SURGE ONLY" if k == 0 else None)
        parts[0].attributes.update({"ups_outlet": {"group": "pass-through", "index": k, "backed": False}})
        m.parts += parts
    for k, kind_k in enumerate(spec["backed"]):
        w = 0.031 if kind_k == "C13" else 0.034
        try:
            x, y = place(w, 0.030, lane=0)                  # the backed outlets together along the top
        except ValueError:
            x, y = place(w, 0.030)
        maker = cbin.iec_c13_outlet if kind_k == "C13" else cbin.iec_c19_outlet
        group = k * (2 if spec["units"] > 1 else 1) // len(spec["backed"])
        parts = maker(f"{ident}.backed_{k}", (x, y, back), out, side="ups-output",
                      label=f"BATTERY {group + 1}" if k == 0 or group != (k - 1) * 2 // len(spec["backed"]) else None)
        parts[0].attributes.update({"ups_outlet": {"group": f"backed-{group + 1}", "index": k, "backed": True}})
        m.parts += parts
    # comms: serial (DE-9 female, the UPS's own end) and network
    if spec["units"] > 1:                         # 1U: the network card alone, serial over it
        x, y = place(0.034, 0.016)
        m.parts += cbin.dsub(f"{ident}.serial", (x, y, back), out, (0.0, 1.0, 0.0), shell="E", gender="female",
                             mount="panel")
    x, y = place(0.018, 0.016)
    m.parts += cbin.modular_jack(f"{ident}.network", (x, y, back), out, (0.0, 1.0, 0.0), positions=8)
    if spec["external_battery"]:
        x, y = place(0.030, 0.026)
        # panel mounted: its mating face flush with the back, its housing inside
        parts = cbin.anderson_sb50(f"{ident}.external_battery", (x, y, back), (0.0, 0.0, 1.0),
                                   colour="grey", cable=False)
        parts[0].attributes.update({"control_label": "EXT BATTERY", "dc_bus_v": spec["bus_v"]})
        m.parts += parts


UPS_PARTS = {name: (lambda name=name: ups(name)) for name in MODELS}
