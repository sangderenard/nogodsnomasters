"""The raster scan generator: an RGB video signal in (crt_video), X, Y and Z
out, so a lab scope in X-Y mode with its Z axis driven becomes a picture
monitor, and a colour tube's three guns run from the one scan. It holds no
picture: whatever drives R, G and B IN (the A/V sampler, through the
receiver) is the picture; it separates the sync and locks its
ramps to it (crt_raster_source). An external instrument like the tone
generator (lab_instrument), not a board in the scope: the scope's deflection
is its plates, which take any waveform; a TV set keeps its video board inside
because its yoke runs at one line rate.

What it declares for a page:

  knobs     SIZE X and SIZE Y, the ramps' amplitudes; CONTRAST, the white
            level on Z; H HOLD, the line ramp's free-running period;
            CHANNEL, what Z OUT carries for a mono tube (Y, the luma, or R,
            G or B); SCAN, RUN or OFF (OFF: a pass-through, the inputs straight to X OUT
            and Y OUT). Each knob's `law_column` is the crt_raster_source
            column it sets.
  inputs    X IN and Y IN, summed into X OUT and Y OUT (a tone generator
            patched in moves the picture); on the back, R, G and B IN.
  outputs   X OUT, Y OUT, Z OUT and SYNC BNCs in the row (the ground is the earth block on the back);
            on the back, Z R, Z G and Z B OUT (a colour tube's three guns),
            REF IN and REF OUT (the 10 MHz clock: on a bench
            the raster source is the lead, its frame timing the one the
            generators lock to) and the mains inlet.
"""
from __future__ import annotations

import crt_video
import lab_instrument as lab
import tone_generator_parts as tone
from light_table_parts import AXIS, _contact, _machine
from machines import MachinePart

PANEL_MARGIN = tone.PANEL_MARGIN
FASCIA_INSET = tone.FASCIA_INSET
LABEL_HALF, SOCKET_LABEL_HALF, LABEL_GAP = tone.LABEL_HALF, tone.SOCKET_LABEL_HALF, tone.LABEL_GAP
#: the knobs (SIZE X, SIZE Y, CONTRAST, H HOLD, CHANNEL, SCAN), then the
#: sockets
KNOBS = (("size_x", "SIZE X", "raster_x_amplitude", 0.05, False),
         ("size_y", "SIZE Y", "raster_y_amplitude", 0.05, False),
         ("contrast", "CONTRAST", "raster_z_white", 0.5, False),
         ("h_hold", "H HOLD", "raster_line_period", 1.01, True),
         ("channel", "CHANNEL", "raster_channel", 1.0, False),
         ("scan", "SCAN", "raster_scan", 1.0, False))
#: the switches: their positions (the column's 0, 1, ...), throw, and where
#: the pointer starts
SWITCHES = {"scan": (("off", "run"), 60.0, 1), "channel": (("Y", "R", "G", "B"), 90.0, 0)}
#: the summing inputs, before the outputs
INPUTS = (("x_input", "X IN", "raster_x_input"), ("y_input", "Y IN", "raster_y_input"))
WIRE_LABEL = {"r": "R", "g": "G", "b": "B"}
#: the back: the video in and the colour guns' Z out
BACK_SOCKETS = (*((f"video_{c}", f"{WIRE_LABEL[c]} IN", f"raster_video_{c}", "in") for c in crt_video.COLOURS),
                *((f"z_{c}_output", f"Z {WIRE_LABEL[c]} OUT", f"raster_z_{c}", "out") for c in crt_video.COLOURS))
OUTPUTS = (("x_output", "X OUT", "raster_x"), ("y_output", "Y OUT", "raster_y"),
           ("z_output", "Z OUT", "raster_z"), ("sync_output", "SYNC", "raster_sync"))
#: the row: the knobs, then the sockets; an item's width is the larger of
#: its body's and its label's
ITEM_HALF_WIDTHS = (*(max(lab.SCALE_RING[1], LABEL_HALF[0]),) * len(KNOBS),
                    *(max(lab.BNC_RADIUS, SOCKET_LABEL_HALF[0]),)
                    * (len(INPUTS) + len(OUTPUTS)))
ROW_HALF_HEIGHT = lab.SCALE_RING[1]
FASCIA_HALF, ITEM_X = lab.control_strip(ITEM_HALF_WIDTHS, row_half_height=ROW_HALF_HEIGHT,
                                        label_band=tone.LABEL_BAND, inset=FASCIA_INSET)
FRONT_HALF = (FASCIA_HALF[0] + PANEL_MARGIN + lab.BORDER,
              FASCIA_HALF[1] + PANEL_MARGIN + lab.BORDER)
DEPTH = 0.16
FRONT_Y = lab.front_y(FRONT_HALF)
FACE_Z = DEPTH + lab.FASCIA_THICKNESS
ROW_Y = FRONT_Y


def cell_x(k):
    """The centre x of the k-th item: the knobs, then the sockets."""
    return ITEM_X[k]


def label_region(x, half=LABEL_HALF):
    return {"center_m": [x, ROW_Y - ROW_HALF_HEIGHT - LABEL_GAP - half[1], FACE_Z + 0.0002],
            "half_extent_m": list(half), "normal": list(AXIS)}


def raster_source(mount=None):
    """The raster scan generator; in its rack form with `mount`
    (lab_instrument.mounted)."""
    identity = "raster-source"
    m = _machine(identity, "Raster scan generator",
                 "An RGB video signal in, locked to its sync and played out as X and Y ramps "
                 "and Z for a lab scope's X-Y inputs and Z axis, or a colour tube's three guns.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    m.parts = [case, *hull, fascia, bevel,
               lab.law_board(identity, FRONT_HALF, DEPTH, {"module": "crt_raster_source",
                             "stages": ["raster_scan"], "rows": "sample"})]
    # ---- the knobs
    for c, (role, label, column, step, multiplicative) in enumerate(KNOBS):
        x = cell_x(c)
        # SCAN and CHANNEL are switches, SCAN's pointer on RUN, CHANNEL's on Y
        positions, sweep, start = SWITCHES.get(role, ((), 0.0, 0))
        switch = {"control_positions": list(positions), "control_sweep_deg": sweep} if positions else {}
        start_deg = (start / (len(positions) - 1) - 0.5) * sweep if positions else 0.0
        parts, lines = lab.knob(identity, role, x, ROW_Y, FACE_Z, {
            "control_role": role, "control_label": label, "law_column": column,
            "control_step": step, "control_multiplicative": multiplicative,
            "label_region": label_region(x), **switch},
            angle_deg=start_deg)
        m.parts += parts
        m.lines += [*lines, _contact(f"{identity}.fascia_holds_{role}", fascia.identity,
                                     parts[0].identity)]
    # ---- the inputs and outputs
    sockets = []
    for k, (name, label, column, flow) in enumerate(
            [(*i, "in") for i in INPUTS] + [(*o, "out") for o in OUTPUTS]):
        x = cell_x(len(KNOBS) + k)
        sockets.append(lab.bnc_jack(identity, name, x, ROW_Y, FACE_Z, AXIS, label=label,
                                    carries=column, flow=flow,
                                    label_region=label_region(x, SOCKET_LABEL_HALF)))
    m.parts += sockets
    m.lines += [_contact(f"{identity}.fascia_holds_{p.identity.rsplit('.', 1)[1]}", fascia.identity,
                         p.identity) for p in sockets]
    # ---- the back: the video in, the guns' Z out, the reference clock, the mains inlet
    hx, _hy, _ = lab.case_half(FRONT_HALF, DEPTH)
    back_x = [-hx + 0.03 + 0.025 * k for k in range(len(BACK_SOCKETS) + 3)]
    back = [lab.bnc_jack(identity, name, back_x[k], FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                         label=label, carries=column, flow=flow)
            for k, (name, label, column, flow) in enumerate(BACK_SOCKETS)]
    back += [lab.bnc_jack(identity, "ref_input", back_x[-2], FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                          label="REF IN 10 MHz", carries="ref", flow="in"),
             lab.bnc_jack(identity, "ref_output", back_x[-1], FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                          label="REF OUT 10 MHz", carries="ref", flow="out"),
             *lab.power_inlet(identity, hx - 0.05, FRONT_Y, DEPTH, rated_w=25.0)]  # provisional nameplate
    m.parts += back
    hull += back
    for part in (*hull, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return lab.mounted(m, mount)


RASTER_SOURCE_PARTS = {"raster-source": raster_source}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("raster", RASTER_SOURCE_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
