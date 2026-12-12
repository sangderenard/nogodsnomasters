"""The half-width lab instruments: two side by side fill a tone generator's
width, so a pair stands as one more row on the stack.

  A/B switch      two channels, each a front switch passing its A or its B
                  input to its output (law crt_ab_switch). Every socket is
                  on the back, where there is room for six BNCs: IN A, IN B
                  and OUT for each channel.
  A/V sampler     a 3.5-inch floppy drive and a latching PLAY button on
                  the front: the bench's one file reader. The drive loads a
                  sound (setting "sample"), a picture, or a video (its
                  frames into "frame_store", its soundtrack into "sample"):
                  its `media` names both. On the back VIDEO OUT, L OUT,
                  R OUT and the mains inlet, and two-channel AM and FM
                  inputs, each R normalled to its L (law crt_sampler).
"""
from __future__ import annotations

import lab_instrument as lab
import tone_generator_parts as tone
from light_table_parts import AXIS, _contact, _machine

#: half a tone generator's front, less half the 2 mm gap between the pair; its height
FRONT_HALF = (0.5 * tone.FRONT_HALF[0] - 0.0005, tone.FRONT_HALF[1])
FASCIA_HALF = (FRONT_HALF[0] - tone.PANEL_MARGIN - lab.BORDER,
               FRONT_HALF[1] - tone.PANEL_MARGIN - lab.BORDER)
DEPTH = 0.12
FRONT_Y = lab.front_y(FRONT_HALF)
FACE_Z = DEPTH + lab.FASCIA_THICKNESS
#: the row's centre line, raised by half the label band so row and labels
#: are centred together
ROW_Y = FRONT_Y + 0.5 * tone.LABEL_BAND
BACK = (0.0, 0.0, -1.0)


def spread(half_widths, inset=tone.FASCIA_INSET):
    """The items' centre x, spread evenly across the fascia's width."""
    n = len(half_widths)
    gap = (2.0 * (FASCIA_HALF[0] - inset) - sum(2.0 * h for h in half_widths)) / max(n - 1, 1)
    if gap < 0.003:
        raise ValueError(f"{len(half_widths)} items do not fit a half-width panel")
    _half, xs = lab.control_strip(half_widths, row_half_height=0.0, label_band=0.0, gap=gap,
                                  inset=inset)
    return xs


def label_region(x, half=tone.LABEL_HALF, radius=lab.SCALE_RING[1]):
    return {"center_m": [x, ROW_Y - radius - tone.LABEL_GAP - half[1], FACE_Z + 0.0002],
            "half_extent_m": list(half), "normal": list(AXIS)}


def _at(region, dy):
    """A label region moved `dy` up."""
    c = list(region["center_m"])
    c[1] += dy
    return {**region, "center_m": c}


def _case(identity, label, note, law):
    m = _machine(identity, label, note)
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    m.parts = [case, *hull, fascia, bevel, lab.law_board(identity, FRONT_HALF, DEPTH, law)]
    return m, case, hull, fascia, bevel


def _rear(identity, sockets, *, mains, y=FRONT_Y):
    # `mains`: the instrument's nameplate watts (lab.power_inlet), or None for no inlet
    """A row of rear BNCs (name, label, column, flow[, closure]) left to
    right at height `y`, and the mains inlet at its right end."""
    hx, _hy, _hz = lab.case_half(FRONT_HALF, DEPTH)
    right = hx - (0.095 if mains is not None else 0.015)
    pitch = (right - (-hx + 0.015)) / max(len(sockets) - 1, 1)
    parts = [lab.bnc_jack(identity, name, -hx + 0.015 + k * pitch, y, -DEPTH, BACK,
                          label=label, carries=column, flow=flow, closure=closure)
             for k, (name, label, column, flow, *rest) in enumerate(sockets)
             for closure in [rest[0] if rest else ""]]
    if mains is not None:
        parts += lab.power_inlet(identity, hx - 0.025, y, DEPTH, rated_w=mains)
    return parts


def _finish(m, identity, case, hull, fascia, bevel, front, back):
    m.parts += [*front, *back]
    m.lines += [_contact(f"{identity}.fascia_holds_{p.identity.rsplit('.', 1)[1]}",
                         fascia.identity, p.identity) for p in front]
    for part in (*hull, *back, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return m


#: the A/B switch's throw and positions (select 0 A, 1 B)
AB_POSITIONS, AB_SWEEP_DEG = ("A", "B"), 60.0


def ab_switch(mount=None):
    """The two-channel A/B switch; in its rack form with `mount`."""
    identity = "ab-switch"
    m, case, hull, fascia, bevel = _case(
        identity, "A/B switch",
        "Two channels, each passing its A or its B input to its output; the sockets are "
        "on the back.", {"module": "crt_ab_switch", "stages": ["ab_switch"], "rows": "sample"})
    xs = spread([max(lab.SCALE_RING[1], tone.LABEL_HALF[0])] * 2)
    front = []
    for n, x in zip((1, 2), xs):
        parts, lines = lab.knob(identity, f"select_{n}", x, ROW_Y, FACE_Z, {
            "control_role": f"select_{n}", "control_label": f"CH{n} A/B",
            "law_column": f"select_{n}", "control_step": 1.0, "control_multiplicative": False,
            "control_positions": list(AB_POSITIONS), "control_sweep_deg": AB_SWEEP_DEG,
            "label_region": label_region(x)}, angle_deg=-0.5 * AB_SWEEP_DEG)
        front += parts
        m.lines += lines
    back = _rear(identity, [s for n in (1, 2) for s in (
        (f"in_a_{n}", f"CH{n} IN A", f"in_a_{n}", "in"),
        (f"in_b_{n}", f"CH{n} IN B", f"in_b_{n}", "in"),
        (f"out_{n}", f"CH{n} OUT", f"out_{n}", "out"))], mains=None)
    return lab.mounted(_finish(m, identity, case, hull, fascia, bevel, front, back), mount)


def stereo_sampler(mount=None, *, recording=False):
    """The A/V sampler: a floppy drive, PLAY and REC; in its rack form with
    `mount`. REC IN L and R (RCA) on the back record to the disk while REC
    is latched (`recording`)."""
    identity = "stereo-sampler"
    m, case, hull, fascia, bevel = _case(
        identity, "A/V sampler",
        "A sound, a picture or a video loaded from a floppy disk: the sound played out of "
        "L OUT and R OUT while PLAY is latched, looping; the picture out of VIDEO OUT. With REC latched, "
        "REC IN L and R record to the disk.",
        {"module": "crt_sampler", "stages": ["sampler", "led"], "rows": "sample",
         "parameters": {"rec": 1.0 if recording else 0.0}})
    xs = spread([lab.DRIVE_HALF[0], max(lab.BUTTON_HALF[0], tone.LABEL_HALF[0])])
    # PLAY and REC share the column right of the drive, REC above
    play_y, rec_y = ROW_Y - 0.011, ROW_Y + 0.012
    drive, drive_lines = lab.floppy_drive(identity, xs[0], ROW_Y, FACE_Z, {
        "kind": "floppy-3.5", "accepts": ["audio", "image", "video"], "setting": "sample",
        "picture": "frame_store", "label": "DISK"})
    play = lab.push_button(identity, "play", xs[1], play_y, FACE_Z, {
        "control_role": "play", "control_label": "PLAY", "law_column": "play",
        "control_step": 1.0, "control_multiplicative": False,
        "control_positions": ["stop", "play"],
        "label_region": _at(label_region(xs[1], radius=lab.BUTTON_HALF[1]), play_y - ROW_Y)})
    rec = lab.push_button(identity, "rec", xs[1], rec_y, FACE_Z, {
        "control_role": "rec", "control_label": "REC", "law_column": "rec",
        "control_step": 1.0, "control_multiplicative": False,
        "control_positions": ["standby", "record"],
        "label_region": _at(label_region(xs[1], radius=lab.BUTTON_HALF[1]), rec_y - ROW_Y)})
    # the drive's write head: the take, the columns a host writes to the disk's file
    drive[0].attributes["law_ports"] = [{"name": f"take_{c}", "carries": f"take_{c}", "flow": "out"}
                                        for c in ("left", "right")]
    m.parts += drive[1:]
    m.lines += drive_lines
    # the back: the sound out and the mains inlet; above them the video out
    # (R, G, B with sync on G, and KEY, the picture's alpha: crt_video); at
    # the top the AM and FM inputs, each R normalled to its L (nothing in R:
    # R reads L)
    back = [*_rear(identity, [("left_output", "L OUT", "left", "out"),
                              ("right_output", "R OUT", "right", "out")], mains=20.0,  # provisional nameplate
                   y=FRONT_Y - 0.025),
            *_rear(identity, [(f"video_{w}_output", f"VIDEO {label} OUT", f"video_{w}", "out")
                              for w, label in (("r", "R"), ("g", "G"), ("b", "B"), ("key", "KEY"))],
                   mains=None, y=FRONT_Y),
            *_rear(identity, [("am_left_input", "AM IN L", "am_left", "in"),
                              ("am_right_input", "AM IN R", "am_right", "in", "am_left"),
                              ("fm_left_input", "FM IN L", "fm_left", "in"),
                              ("fm_right_input", "FM IN R", "fm_right", "in", "fm_left")],
                   mains=None, y=FRONT_Y + 0.025)]
    # REC IN, line level on RCA (white L, red R), between the sound and video rows
    for k, (c, colour, label) in enumerate((("left", "white", "REC IN L"), ("right", "red", "REC IN R"))):
        back.append(lab.rca_jack(identity, f"rec_{c}_input", k * 0.0145, FRONT_Y - 0.0125, -DEPTH,
                                 BACK, label=label, carries=f"rec_{c}", flow="in", colour=colour,
                                 closure="rec_left" if c == "right" else ""))
    return lab.mounted(_finish(m, identity, case, hull, fascia, bevel, [drive[0], play, rec], back), mount)


HALF_WIDTH_PARTS = {"ab-switch": ab_switch, "stereo-sampler": stereo_sampler}
