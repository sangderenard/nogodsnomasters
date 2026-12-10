"""A raster video source: a frame store loaded from a floppy disk and the
scan generator that plays it out as X, Y and Z, so a lab scope in X-Y mode
with its Z axis driven becomes a picture monitor. An external instrument
like the tone generator (lab_instrument), not a board in the scope: the
scope's deflection is its plates, which take any waveform; a TV set keeps
its video board inside because its yoke runs at one line rate.

What it declares for a page:

  disk      a 3.5-inch floppy drive: `media` = {"kind", "accepts", "setting",
            "label"}. The page loads a picture file through it into the
            frame store (`setting` "frame_store"), the law's `raster_video`
            lookup (crt_raster_source).
  knobs     SIZE X and SIZE Y, the ramps' amplitudes; CONTRAST, the white
            level on Z; RATE, the pixel rate; SCAN, RUN or OFF (OFF: a
            pass-through, the inputs straight to X OUT and Y OUT). Each knob's `law_column` is
            the crt_raster_source column it sets.
  inputs    X IN and Y IN, summed into X OUT and Y OUT (a tone generator
            patched in moves the picture).
  outputs   X OUT, Y OUT, Z OUT and SYNC BNCs and a GND post in the row;
            on the back, REF IN and REF OUT (the 10 MHz clock: on a bench
            the raster source is the lead, its frame timing the one the
            generators lock to) and the mains inlet.
"""
from __future__ import annotations

import lab_instrument as lab
import tone_generator_parts as tone
from light_table_parts import AXIS, _contact, _machine
from machines import MachinePart

PANEL_MARGIN = tone.PANEL_MARGIN
FASCIA_INSET = tone.FASCIA_INSET
LABEL_HALF, SOCKET_LABEL_HALF, LABEL_GAP = tone.LABEL_HALF, tone.SOCKET_LABEL_HALF, tone.LABEL_GAP
DRIVE_HALF = lab.DRIVE_HALF
#: the knobs (SIZE X, SIZE Y, CONTRAST, RATE), then X, Y, Z, SYNC and GND
KNOBS = (("size_x", "SIZE X", "raster_x_amplitude", 0.05, False),
         ("size_y", "SIZE Y", "raster_y_amplitude", 0.05, False),
         ("contrast", "CONTRAST", "raster_z_white", 0.5, False),
         ("rate", "RATE", "raster_pixel_rate", 1.25, True),
         ("scan", "SCAN", "raster_scan", 1.0, False))
#: the SCAN switch's positions (raster_scan 0, 1) and its throw
SCAN_POSITIONS, SCAN_SWEEP_DEG = ("off", "run"), 60.0
#: the summing inputs, before the outputs
INPUTS = (("x_input", "X IN", "raster_x_input"), ("y_input", "Y IN", "raster_y_input"))
OUTPUTS = (("x_output", "X OUT", "raster_x"), ("y_output", "Y OUT", "raster_y"),
           ("z_output", "Z OUT", "raster_z"), ("sync_output", "SYNC", "raster_sync"))
#: the row: the drive, the knobs, the outputs, GND; an item's width is the
#: larger of its body's and its label's
ITEM_HALF_WIDTHS = (DRIVE_HALF[0],
                    *(max(lab.SCALE_RING[1], LABEL_HALF[0]),) * len(KNOBS),
                    *(max(lab.BNC_RADIUS, lab.POST_RADIUS, SOCKET_LABEL_HALF[0]),)
                    * (len(INPUTS) + len(OUTPUTS) + 1))
ROW_HALF_HEIGHT = max(DRIVE_HALF[1], lab.SCALE_RING[1])
FASCIA_HALF, ITEM_X = lab.control_strip(ITEM_HALF_WIDTHS, row_half_height=ROW_HALF_HEIGHT,
                                        label_band=tone.LABEL_BAND, inset=FASCIA_INSET)
FRONT_HALF = (FASCIA_HALF[0] + PANEL_MARGIN + lab.BORDER,
              FASCIA_HALF[1] + PANEL_MARGIN + lab.BORDER)
DEPTH = 0.16
FRONT_Y = lab.front_y(FRONT_HALF)
FACE_Z = DEPTH + lab.FASCIA_THICKNESS
ROW_Y = FRONT_Y


def cell_x(k):
    """The centre x of the k-th item after the drive: the knobs, the outputs, GND."""
    return ITEM_X[k + 1]


def label_region(x, half=LABEL_HALF):
    return {"center_m": [x, ROW_Y - ROW_HALF_HEIGHT - LABEL_GAP - half[1], FACE_Z + 0.0002],
            "half_extent_m": list(half), "normal": list(AXIS)}


def raster_source(mount=None):
    """The raster video source; in its rack form with `mount`
    (lab_instrument.mounted)."""
    identity = "raster-source"
    m = _machine(identity, "Raster video source",
                 "A frame store loaded from a floppy disk, played out as X, Y and Z ramps "
                 "for a lab scope's X-Y inputs and Z axis.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    m.parts = [case, *hull, fascia, bevel,
               lab.law_board(identity, FRONT_HALF, DEPTH, {"module": "crt_raster_source",
                             "stages": ["raster_scan"], "rows": "sample"})]
    # ---- the floppy drive: its bezel, the slot, the eject button, the busy lamp
    drive, drive_lines = lab.floppy_drive(identity, ITEM_X[0], ROW_Y, FACE_Z, {
        "kind": "floppy-3.5", "accepts": ["image", "video"], "setting": "frame_store", "label": "DISK"})
    m.parts += drive
    m.lines += [_contact(f"{identity}.fascia_holds_disk_drive", fascia.identity, drive[0].identity),
                *drive_lines]
    # ---- the knobs
    for c, (role, label, column, step, multiplicative) in enumerate(KNOBS):
        x = cell_x(c)
        # SCAN is a two-position switch, its pointer on RUN
        switch = ({"control_positions": list(SCAN_POSITIONS), "control_sweep_deg": SCAN_SWEEP_DEG}
                  if role == "scan" else {})
        parts, lines = lab.knob(identity, role, x, ROW_Y, FACE_Z, {
            "control_role": role, "control_label": label, "law_column": column,
            "control_step": step, "control_multiplicative": multiplicative,
            "label_region": label_region(x), **switch},
            angle_deg=0.5 * SCAN_SWEEP_DEG if role == "scan" else 0.0)
        m.parts += parts
        m.lines += [*lines, _contact(f"{identity}.fascia_holds_{role}", fascia.identity,
                                     parts[0].identity)]
    # ---- the outputs and the ground post
    sockets = []
    for k, (name, label, column, flow) in enumerate(
            [(*i, "in") for i in INPUTS] + [(*o, "out") for o in OUTPUTS]):
        x = cell_x(len(KNOBS) + k)
        sockets.append(lab.bnc_jack(identity, name, x, ROW_Y, FACE_Z, AXIS, label=label,
                                    carries=column, flow=flow,
                                    label_region=label_region(x, SOCKET_LABEL_HALF)))
    x = cell_x(len(KNOBS) + len(INPUTS) + len(OUTPUTS))
    sockets.append(lab.binding_post(identity, "ground_post", x, ROW_Y, FACE_Z, label="GND",
                                    label_region=label_region(x, SOCKET_LABEL_HALF)))
    m.parts += sockets
    m.lines += [_contact(f"{identity}.fascia_holds_{p.identity.rsplit('.', 1)[1]}", fascia.identity,
                         p.identity) for p in sockets]
    # ---- the back: the reference clock in, the mains inlet
    hx, _hy, _ = lab.case_half(FRONT_HALF, DEPTH)
    back = [lab.bnc_jack(identity, "ref_input", -0.05, FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                         label="REF IN 10 MHz", carries="ref", flow="in"),
            lab.bnc_jack(identity, "ref_output", -0.02, FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                         label="REF OUT 10 MHz", carries="ref", flow="out"),
            *lab.power_inlet(identity, hx - 0.05, FRONT_Y, DEPTH)]
    m.parts += back
    hull += back
    for part in (*hull, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return lab.mounted(m, mount)


RASTER_SOURCE_PARTS = {"raster-source": raster_source}
