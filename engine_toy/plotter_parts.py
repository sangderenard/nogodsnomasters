"""The four-pen strip-chart recorder: a 3U unit whose whole front is its working mechanism behind glass.

Front: a glazed bay (a black bezel standing proud of the panel, the pane across it; the OBJ writer cuts no holes,
so the bay stands out from the panel rather than into it). In it, lit by four small incandescent lamps along its
top, the paper web runs from the supply spool on the right over the steel platen to the take-up spool on the left;
four voice-coil pens swing on arms from pivots at the right, their nibs staggered PEN_STAGGER_M along the paper and
their arms at four depths so they pass over one another across the whole chart; each pen is fed by a fine tube
from its own ink well (red, blue, green, black) above the pivots.
Back: IN 1 .. 4 on BNC; RANGE 1 .. 4 (recessed trimmers: the volts that swing a pen to the chart's edge); CHART
SPEED (a recessed two-way DIP: 5, 10, 25 or 50 mm/s); the mains end.

What runs it: plotter_law (the pens' voice coils, the arcs' compensation, each pen's delay to the common time
line, the paper's travel) and the pen delay row (plotter_rows.pen_delay_row, a Nodus row, the pens' four rings).
The paper itself is a display: its `chart` driver names the nib columns the page draws the ink from.
"""
import math

import numpy as np

import connector_bin as cbin
import connector_grid
import lab_instrument as lab
import panel_adjusters as adjusters
import plotter_law as pl
import plotter_rows
import synth_rack_parts as synth
from light_table_parts import _contact

INKS = ("red", "blue", "green", "black")
INK_MATERIAL = {c: f"cable-band-{c}" for c in INKS}
BAY_DEPTH = 0.026
PAPER_HALF_W = 0.040                 # 80 mm chart paper
NIB_X0 = 0.045                       # the first nib's x on the chart's centre line (m from the panel centre)
SPOOL_X = (-0.172, 0.170)            # take-up, supply
LAMP_XS = (-0.150, -0.090, -0.030, 0.030)
Z_AXIS = (0.0, 0.0, 1.0)
Y_AXIS = (0.0, 1.0, 0.0)
AXES = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]


def _drum(identity, at, axis, radius, length, material, role="structure", **attrs):
    from machines import MachinePart
    return MachinePart(identity, "structural-member", tuple(map(float, at)), (radius, radius, 0.5 * length),
                       mass_kg=0.002, material=material, part_role=role,
                       attributes={"shape": "drum", "drum_axis": list(axis), "drum_radius_m": radius,
                                   "drum_length_m": length, **attrs})


def strip_chart(*, volts=(2.0, -3.0, 4.0, -1.0), ranges_v=(5.0, 5.0, 5.0, 5.0), speed_mm_s=10.0, rack=True):
    """`volts` each pen's input for the photograph (it stands where that input puts it); `ranges_v` each pen's
    RANGE (the volts to the chart's edge); `speed_mm_s` one of plotter_law.SPEEDS_MM_S."""
    identity = "strip-chart"
    speed_i = pl.SPEEDS_MM_S.index(speed_mm_s)
    thetas = [math.asin(max(-pl.HALF_SPAN_M, min(pl.HALF_SPAN_M, pl.HALF_SPAN_M / r * v)) / pl.ARM_M)
              for v, r in zip(volts, ranges_v)]
    params = {"speed": speed_mm_s * 1e-3, "speed_select": float(speed_i),
              **{f"range_{k}": pl.HALF_SPAN_M / ranges_v[k - 1] for k in range(1, pl.PENS + 1)},
              **{f"theta_{k}": thetas[k - 1] for k in range(1, pl.PENS + 1)}}
    law = {"module": "plotter_law", "stages": ["pens"], "rows": "sample", "rate_hz": plotter_rows.RATE_HZ,
           "parameters": params,
           "nodus_row": {"row": "plotter_rows.pen_delay_row", "batch": pl.PENS,
                         "request": "plotter_rows.row_request(<dir>)", "rate_hz": plotter_rows.RATE_HZ,
                         "binds": {"sample": [f"in_{k}" for k in range(1, pl.PENS + 1)],
                                   "delay": [f"delay_{k}" for k in range(1, pl.PENS + 1)],
                                   "delayed": [f"delayed_{k}" for k in range(1, pl.PENS + 1)]},
                         "work": "each pen's ring of its input, read back its delay to the common time line"}}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Four-pen strip-chart recorder",
        "Four voice-coil pens write four inputs on a moving paper chart behind the glass: arcs compensated, the "
        "staggered nibs' traces lined up in time by each pen's delay, each pen as quick as a voice coil is.",
        units=3, depth=0.22, law=law, rated_w=25.0, rack=rack)
    panel = host.parts[0].identity
    room_hw, room_hh = synth.PANEL_ROOM_HALF_WIDTH - 0.010, 0.5 * 3 * lab.RACK_U - synth.BODY_MARGIN - 0.008
    bay_hw, bay_hh = room_hw - 0.006, room_hh - 0.004
    z0 = face                                            # the panel's face: the bay's back wall
    parts = []

    def box(name, at, half, material, role="structure", **attrs):
        parts.append(cbin._box(f"{identity}.{name}", at, half, AXES, material, role=role, **attrs))
        return parts[-1]

    # the bay: its back wall dark, a black bezel round it standing BAY_DEPTH proud, the pane across the front
    box("bay_back", (cx, cy, z0 + 0.0005), (bay_hw, bay_hh, 0.0005), "black_matte_paint")
    rim = 0.006
    for name, at, half in (("bezel_top", (cx, cy + bay_hh + 0.5 * rim, z0 + 0.5 * BAY_DEPTH), (bay_hw + rim, 0.5 * rim, 0.5 * BAY_DEPTH)),
                           ("bezel_bottom", (cx, cy - bay_hh - 0.5 * rim, z0 + 0.5 * BAY_DEPTH), (bay_hw + rim, 0.5 * rim, 0.5 * BAY_DEPTH)),
                           ("bezel_left", (cx - bay_hw - 0.5 * rim, cy, z0 + 0.5 * BAY_DEPTH), (0.5 * rim, bay_hh, 0.5 * BAY_DEPTH)),
                           ("bezel_right", (cx + bay_hw + 0.5 * rim, cy, z0 + 0.5 * BAY_DEPTH), (0.5 * rim, bay_hh, 0.5 * BAY_DEPTH))):
        box(name, at, half, "black_matte_paint")
    box("glass", (cx, cy, z0 + BAY_DEPTH - 0.0012), (bay_hw, bay_hh, 0.0012), "clear-glass", role="window")

    # the platen and the paper web over it, supply (right) to take-up (left)
    pz = z0 + 0.004
    box("platen", (cx - 0.005, cy, pz), (0.150, PAPER_HALF_W + 0.004, 0.0015), "steel-plate")
    paper_l, paper_r = cx + SPOOL_X[0] + 0.016, cx + SPOOL_X[1] - 0.012
    box("chart_paper", (0.5 * (paper_l + paper_r), cy, pz + 0.0018), (0.5 * (paper_r - paper_l), PAPER_HALF_W, 0.0002),
        "card-stock", role="chart-paper",
        chart={"kind": "strip-chart", "pens": [{"y": f"nib_y_{k}", "x": f"nib_x_{k}", "ink": INKS[k - 1]}
                                               for k in range(1, pl.PENS + 1)],
               "paper": "paper", "time_line_x_m": NIB_X0 + pl.LEAD_M, "half_span_m": pl.HALF_SPAN_M,
               "grid_mm": [1.0, 5.0], "scrolls": "left"})
    for side, x, radius in (("takeup", SPOOL_X[0], 0.016), ("supply", SPOOL_X[1], 0.012)):
        parts.append(_drum(f"{identity}.{side}_spool", (cx + x, cy, pz + 0.008), Y_AXIS, radius,
                           2 * PAPER_HALF_W, "card-stock", role="paper-spool"))
        parts.append(_drum(f"{identity}.{side}_core", (cx + x, cy, pz + 0.008), Y_AXIS, 0.006,
                           2 * PAPER_HALF_W + 0.008, "white-enamel"))
        for end in (1, -1):
            parts.append(_drum(f"{identity}.{side}_flange_{'top' if end > 0 else 'bottom'}",
                               (cx + x, cy + end * (PAPER_HALF_W + 0.0015), pz + 0.008), Y_AXIS, radius + 0.003,
                               0.0015, "black-nylon"))
    # the pens: each a voice coil at its pivot, an arm, a nib on the paper, a tube from its ink well
    for k in range(1, pl.PENS + 1):
        th = thetas[k - 1]
        nib_x0 = cx + NIB_X0 + (k - 1) * pl.PEN_STAGGER_M
        pivot = np.array([nib_x0 + pl.ARM_M, cy, pz + 0.006 + 0.0035 * k])
        nib = pivot + pl.ARM_M * np.array([-math.cos(th), math.sin(th), 0.0])
        parts.append(_drum(f"{identity}.coil_{k}", pivot + [0.0, 0.0, 0.0012], Z_AXIS, 0.0055, 0.0028,
                           "blackened_steel", role="voice-coil", pen=k, law_column=f"theta_{k}"))
        parts.append(_drum(f"{identity}.coil_{k}_winding", pivot + [0.0, 0.0, 0.0012], Z_AXIS, 0.0046, 0.0030,
                           "copper"))
        parts.append(cbin._tube(f"{identity}.arm_{k}", [pivot, nib], 0.0008, "steel-plate", role="pen-arm",
                                pen=k, pivot_m=pivot.tolist(), law_column=f"theta_{k}"))
        nib_tip = nib.copy(); nib_tip[2] = pz + 0.0022
        parts.append(cbin._tube(f"{identity}.pen_{k}", [nib, nib_tip], 0.0011, INK_MATERIAL[INKS[k - 1]],
                                role="pen", pen=k, ink=INKS[k - 1]))
        well = np.array([cx + 0.075 + 0.016 * (k - 1), cy + bay_hh - 0.010, z0 + 0.012])
        box(f"ink_well_{k}", well, (0.006, 0.0075, 0.0055), "clear-polycarbonate", role="ink-well", ink=INKS[k - 1])
        box(f"ink_{k}", well - [0.0, 0.0025, 0.0], (0.0052, 0.0045, 0.0048), INK_MATERIAL[INKS[k - 1]])
        bend = np.array([pivot[0] - 0.004, well[1] - 0.012, pivot[2] + 0.0015])
        parts.append(cbin._tube(f"{identity}.ink_tube_{k}",
                                [well - [0.0, 0.0075, 0.0], bend, pivot + [-0.004, 0.0, 0.0015], nib + [0.0, 0.0, 0.0015]],
                                0.0005, "clear-polycarbonate", role="ink-tube", ink=INKS[k - 1]))
    # the lamps: four small incandescent bulbs along the bay's top, lit while the recorder is on
    for j, x in enumerate(LAMP_XS):
        at = np.array([cx + x, cy + bay_hh - 0.006, z0 + 0.012])
        parts.append(cbin._lathe(f"{identity}.lamp_{j + 1}", tuple(at), (0.0, -1.0, 0.0),
                                 [[0.0, 0.0], [0.0, 0.0035], [0.004, 0.0045], [0.008, 0.003], [0.009, 0.0]],
                                 "clear-glass", role="emitter", segments=16,
                                 emitter={"profile": "tungsten_2700k", "light_group": f"{identity}.lamps",
                                          "column": "lamps_on"}))
        parts.append(_drum(f"{identity}.lamp_{j + 1}_base", at + [0.0, 0.002, 0.0], Y_AXIS, 0.0035, 0.004, "brass"))
    host.parts += parts
    host.lines += [_contact(f"{identity}.panel_holds_{p.identity.rsplit('.', 1)[1]}", panel, p.identity)
                   for p in parts]

    # the back: the four inputs, each pen's RANGE, the chart's speed
    sockets = [(f"in_{k}_input", f"IN {k}", f"in_{k}", "in", "PEN INPUTS", "bnc") for k in range(1, pl.PENS + 1)]
    host.parts += connector_grid.rear_grid(host, identity, sockets, titled=True)
    import automation
    back = automation._back(host)
    bx, by, bz = back.position
    bhx, bhy, bhz = back.half_extent_m
    out_z = bz - bhz
    for k in range(1, pl.PENS + 1):
        lo, hi = pl.HALF_SPAN_M / 20.0, pl.HALF_SPAN_M / 0.5
        at = (bx + bhx - 0.040 - 0.022 * (k - 1), by + bhy - 0.016, out_z)
        host.parts += adjusters.recessed_trimmer(f"{identity}.range_{k}", at, column=f"range_{k}",
                                                 label=f"RANGE {k}", minimum=lo, maximum=hi, units="m/V",
                                                 setting=(params[f"range_{k}"] - lo) / (hi - lo))
    host.parts += adjusters.recessed_dip(f"{identity}.speed", (bx + bhx - 0.040, by + bhy - 0.042, out_z),
                                         column="speed_select", label="CHART SPEED",
                                         bits=[(speed_i >> 0) & 1, (speed_i >> 1) & 1])
    return host


PLOTTER_PARTS = {"strip-chart": strip_chart}
