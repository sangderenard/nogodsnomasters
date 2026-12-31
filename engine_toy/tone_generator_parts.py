"""A bench tone generator: one channel, a synthesized oscillator, its
liquid-crystal frequency readout, waveform switch, coarse and fine tuning
and output jack in one row. Built as a lab instrument (lab_instrument), a
Machine of its own, separate from the oscilloscope: a bench uses one per
channel, and a machine page links each by a cable from its output to a
scope input.

What it declares for a page. Its settings are its own, named here; which
page channel an instance drives is the instance's, not the instrument's:

  readout   an illuminated LCD window: `readout` = {"setting": "frequency",
            "integer_digits", "decimal_digits", "unit"}. Its seven-segment
            numerals and Hz/k marks are physical parts under the cover glass.
  wave      a rotary switch on "waveform": `control_positions`, the
            waveforms in order, spread over `control_sweep_deg`; its
            pointer at the first.
  coarse    a detentless knob on the frequency's whole hertz; `fine` on its
            hundredths. Both turn the one setting: fine carries into the
            hertz going up through .99 and borrows going down through .00
            (`control_carry`), as on a synthesized signal generator.
  am, fm    the modulation depths: AM, the output's fractional change per
            volt at AM IN; FM, hertz per volt at FM IN (crt_tone_source).
  am in,    BNC inputs carrying "am_input" and "fm_input": another
  fm in     instrument's output patched in modulates this one.
  output    a BNC jack carrying "output"; SYNC, a BNC carrying "sync" (a
            square wave in step with the tone, for a scope's EXT TRIG). The
            ground is on the back, at the earth terminal block.
  back      REF IN and REF OUT, BNCs carrying the 10 MHz "ref" clock that
            locks generators to each other, and the mains inlet.

Its law is crt_tone_source (one per placement, its columns prefixed with
the placement's name); the page may play it with the browser's oscillator,
AM and FM on its gain and frequency.
"""
from __future__ import annotations

import lab_instrument as lab
import lcd_digits
from light_table_parts import AXIS, _box_mass, _contact, _machine, _port
from machines import MachinePart

#: the waveforms, as the page names them, in the switch's order
WAVES = ("sine", "square", "triangle", "sawtooth", "harmonic")
WAVE_SWEEP_DEG = 120.0
#: frequency readout: five large whole digits, two small fractional digits;
#: a separate k mark switches the fixed Hz legend to kHz from 1000 Hz.
INTEGER_DIGITS, DECIMAL_DIGITS = 5, 2

#: a small box: a narrow margin round one snug control strip
PANEL_MARGIN = 0.010
FASCIA_INSET = 0.005
LABEL_HALF = (0.010, 0.0032)
SOCKET_LABEL_HALF = (0.0085, 0.0032)
LABEL_GAP = 0.0015
#: the window holds the frequency alone: 00000.00 and its unit
READOUT_HALF = (0.034, 0.0085)
#: the readout's black bezel round its window
BEZEL = 0.003
#: the row: the readout, the wave, coarse and fine knobs, then OUTPUT and
#: SYNC; an item's width is the larger of its body's and its label's
ITEM_HALF_WIDTHS = (READOUT_HALF[0] + BEZEL,
                    *(max(lab.SCALE_RING[1], LABEL_HALF[0]),) * 5,
                    *(max(lab.BNC_RADIUS, SOCKET_LABEL_HALF[0]),) * 4)
ROW_HALF_HEIGHT = max(READOUT_HALF[1] + BEZEL, lab.SCALE_RING[1])
LABEL_BAND = LABEL_GAP + 2 * LABEL_HALF[1]
FASCIA_HALF, ITEM_X = lab.control_strip(ITEM_HALF_WIDTHS, row_half_height=ROW_HALF_HEIGHT,
                                        label_band=LABEL_BAND, inset=FASCIA_INSET)
FRONT_HALF = (FASCIA_HALF[0] + PANEL_MARGIN + lab.BORDER,
              FASCIA_HALF[1] + PANEL_MARGIN + lab.BORDER)
DEPTH = 0.09
FRONT_Y = lab.front_y(FRONT_HALF)
FACE_Z = DEPTH + lab.FASCIA_THICKNESS
#: the row's centre line: the panel's
ROW_Y = FRONT_Y


def cell_x(k):
    """The centre x of the k-th control cell: 0 wave, 1 coarse, 2 fine, 3 AM
    depth, 4 FM deviation, 5 AM IN, 6 FM IN, 7 output, 8 sync."""
    return ITEM_X[k + 1]


def label_region(x, y=None, radius=None, half=LABEL_HALF):
    """The region under a control kept for its label: every label in the row
    on one line, in the band below the row."""
    return {"center_m": [x, ROW_Y - ROW_HALF_HEIGHT - LABEL_GAP - half[1], FACE_Z + 0.0002],
            "half_extent_m": list(half), "normal": list(AXIS)}


def control_row(identity, fascia_id, ox, oy, face_z, *, lcd_glyphs=None, lcd_k=False,
                labels="below", live_lcd=False):
    """The generator's one control row on a fascia (`fascia_id`) whose face is
    at `face_z`, the row's centre at (ox, oy): the readout under its glass in
    its bezel, the five knobs, the AM and FM inputs, OUTPUT and SYNC, as
    (parts, lines). Shared by the generator (on its own fascia) and its insert
    (tone_cell, on a faceplate of its own). `labels`: "below" keeps each
    control's label region under it, "above" over it (the top cell of a
    stack, heading its columns); None keeps none (a host that stacks cells
    labels their columns once)."""
    if labels not in ("below", "above", None):
        raise ValueError(f"{identity}: labels {labels!r}: below, above or None")

    def label_region(x, y=None, radius=None, half=LABEL_HALF):
        if labels is None:
            return None
        dy = ROW_HALF_HEIGHT + LABEL_GAP + half[1]
        return {"center_m": [x, oy - dy if labels == "below" else oy + dy, face_z + 0.0002],
                "half_extent_m": list(half), "normal": list(AXIS)}

    def cell_x(k):
        return ox + ITEM_X[k + 1]

    parts, lines = [], []
    # ---- the readout: a lit LCD and its segments under glass in a black bezel
    rx = ox + ITEM_X[0]
    lcd = MachinePart(
        f"{identity}.readout", "structural-member", (rx, oy, face_z + 0.0005),
        (*READOUT_HALF, 0.0005), mass_kg=0.004, material="lcd-reflector", part_role="readout",
        attributes={"panel_mount":{"face":"front", "window_half_m":READOUT_HALF},
                    "readout": {"setting": "frequency", "integer_digits": INTEGER_DIGITS,
                                "decimal_digits": DECIMAL_DIGITS, "unit": "Hz",
                                "prefix_annunciator": {"symbol": "k",
                                                       "threshold_hz": 1000.0,
                                                       "scale": 1000.0},
                                "label": "FREQUENCY"}})
    glass = MachinePart(
        f"{identity}.readout_glass", "structural-member", (rx, oy, face_z + 0.0020),
        (*READOUT_HALF, 0.00035), mass_kg=0.003, material="crt-glass", part_role="structure")
    rim_half = [READOUT_HALF[0] + BEZEL, READOUT_HALF[1] + BEZEL]
    rim = MachinePart(
        f"{identity}.readout_bezel", "structural-member", (rx, oy, face_z), (*rim_half, 0.002),
        mass_kg=0.003, material="black_matte_paint", part_role="structure",
        attributes={"shape": "rounded-loft", "loft_normal": list(AXIS), "loft_u": [1.0, 0.0, 0.0],
                    "loft_half_m": rim_half, "loft_radius_m": 0.002,
                    "loft_profile_m": [[0.0, 0.0], [0.001, 0.002], [0.003, 0.002]]})
    glyphs = ("8" * lcd_digits.SLOT_COUNT if live_lcd else
              lcd_digits.frequency_glyphs(440.0) if lcd_glyphs is None else lcd_glyphs)
    segments = [*lcd_digits.digit_parts(identity, rx, oy, face_z, glyphs),
                *lcd_digits.unit_parts(identity, rx, oy, face_z, kilo=lcd_k or live_lcd)]
    if live_lcd:
        for segment in segments:
            attrs = segment.attributes
            if attrs.get("annunciator") == "k" or attrs.get("segment") in tuple("abcdefg"):
                attrs["tone_segment"] = True
    parts += [lcd, glass, rim, *segments]
    lines += [_contact(f"{identity}.readout_holds_{part.identity.rsplit('.', 1)[1]}",
                       lcd.identity, part.identity) for part in segments]
    lines += [_contact(f"{identity}.fascia_holds_readout", fascia_id, rim.identity),
              _contact(f"{identity}.readout_stack", rim.identity, lcd.identity),
              _contact(f"{identity}.readout_cover", lcd.identity, glass.identity)]
    # ---- the knobs: waveform switch, coarse, fine
    knobs = (
        ("wave", "WAVE", {"control_positions": list(WAVES), "control_sweep_deg": WAVE_SWEEP_DEG, "motor_selector": True,
                          "setting": "waveform"}, -0.5 * WAVE_SWEEP_DEG),
        ("coarse", "COARSE", {"control_step": 1.0, "control_carry": "fine", "setting": "frequency"}, 0.0),
        ("fine", "FINE", {"control_step": 0.01, "control_carry": "coarse", "setting": "frequency"}, 0.0),
        # the modulation depths: what a volt at AM IN or FM IN does (crt_tone_source)
        ("am_depth", "AM", {"control_step": 0.1, "setting": "am_depth"}, 0.0),
        ("fm_deviation", "FM", {"control_step": 10.0, "setting": "fm_deviation"}, 0.0))
    for c, (role, label, extra, angle) in enumerate(knobs):
        x = cell_x(c)
        region = label_region(x, oy, lab.SCALE_RING[1])
        knob, knob_lines = lab.knob(identity, role, x, oy, face_z, {
            "control_role": role, "control_label": label,
            **({"label_region": region} if region else {}), **extra}, angle_deg=angle)
        parts += knob
        lines += [*knob_lines, _contact(f"{identity}.fascia_holds_{role}", fascia_id,
                                        knob[0].identity)]
    # ---- the inputs and outputs, last in the row
    region = lambda k: label_region(cell_x(k), oy, lab.SCALE_RING[1], SOCKET_LABEL_HALF)  # noqa: E731
    am_in = lab.bnc_jack(identity, "am_input", cell_x(5), oy, face_z, AXIS, label="AM IN",
                         carries="am_input", flow="in", label_region=region(5))
    fm_in = lab.bnc_jack(identity, "fm_input", cell_x(6), oy, face_z, AXIS, label="FM IN",
                         carries="fm_input", flow="in", label_region=region(6))
    output = lab.bnc_jack(identity, "output", cell_x(7), oy, face_z, AXIS, label="OUTPUT",
                          carries="output", flow="out", label_region=region(7))
    sync = lab.bnc_jack(identity, "sync_output", cell_x(8), oy, face_z, AXIS, label="SYNC",
                        carries="sync", flow="out", label_region=region(8))
    sockets = (am_in, fm_in, output, sync)
    parts += sockets
    lines += [_contact(f"{identity}.fascia_holds_{p.identity.rsplit('.', 1)[1]}", fascia_id,
                       p.identity) for p in sockets]
    return parts, lines


def tone_generator(mount=None, *, lcd_glyphs=None, lcd_k=False, live_lcd=False):
    """The one-channel tone generator; in its rack form with `mount`
    (lab_instrument.mounted)."""
    identity = "tone-generator"
    m = _machine(identity, "Tone generator",
                 "A synthesized tone generator: a liquid-crystal frequency readout, waveform "
                 "switch, coarse and fine tuning and an output jack in one row.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    m.parts = [case, *hull, fascia, bevel,
               lab.law_board(identity, FRONT_HALF, DEPTH, {"module": "crt_tone_source",
                             "stages": ["oscillator"], "rows": "sample"})]
    parts, lines = control_row(identity, fascia.identity, 0.0, ROW_Y, FACE_Z,
                               lcd_glyphs=lcd_glyphs, lcd_k=lcd_k, live_lcd=live_lcd)
    m.parts += parts
    m.lines += lines
    from dataclasses import asdict
    from crt_tone_source import params
    from pcb import Board, Chip, Connector, Machine, Pin, Signal

    panel = tuple(part for part in parts if part.part_role == "control-knob")
    pins = tuple(Pin(part.attributes["control_role"], "in", Signal(
        element="i32", meaning="selector" if part.attributes.get("control_positions") else "encoder"))
        for part in panel)
    oscillator = Chip("oscillator", "sympy", pins, source="crt_tone_source.oscillator", settings=params())
    design = Machine(identity, [Board("main", [oscillator])], [
        Connector(pin.name, f"oscillator.{pin.name}", part.identity, "panel-control")
        for pin, part in zip(pins, panel, strict=True)], klass="realtime")
    board = next(part for part in m.parts if part.identity == f"{identity}.board")
    board.attributes["pcb_machine"] = asdict(design)
    # ---- the back: the reference clock in and out, the mains inlet
    hx, hy, _ = lab.case_half(FRONT_HALF, DEPTH)
    back = [lab.bnc_jack(identity, "ref_input", -0.05, FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                         label="REF IN 10 MHz", carries="ref", flow="in"),
            lab.bnc_jack(identity, "ref_output", -0.02, FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                         label="REF OUT 10 MHz", carries="ref", flow="out"),
            *lab.power_inlet(identity, hx - 0.05, FRONT_Y, DEPTH, rated_w=15.0)]  # provisional nameplate
    m.parts += back
    hull += back
    for part in (*hull, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return lab.mounted(m, mount)


#: the tone cell: its faceplate's thickness, the clear margin round its row,
#: and the depth of the card behind it
CELL_PLATE, CELL_PAD, CELL_CARD_DEPTH = 0.0025, 0.0005, 0.07


def cell_half_height(labels="below"):
    """(above, below) the row's centre line: how far a tone cell's faceplate
    reaches each way."""
    edge = ROW_HALF_HEIGHT + CELL_PAD
    return (edge + (LABEL_BAND if labels == "above" else 0.0),
            edge + (LABEL_BAND if labels == "below" else 0.0))


def tone_cell(bay="tone", *, lcd_glyphs=None, lcd_k=False, labels="below", live_lcd=False):
    """The generator's insert: its control row on a faceplate of its own, the
    oscillator card behind it carrying the law, seated on a host by its
    `seat:<bay>` mount (modular_assembly.Fit). The generator's front is this
    row in a margin of case; a host may stack cells as tight as their
    faceplates allow (`labels` None: no label band, the host labels the
    columns once). Its frame: the row's centre on the faceplate's back at the
    origin, its face at z = CELL_PLATE."""
    identity = "tone-cell"
    m = _machine(identity, "Tone cell",
                 "The tone generator's insert: a frequency readout, waveform switch, coarse and "
                 "fine tuning, AM and FM depth, AM IN, FM IN, OUTPUT and SYNC on one "
                 "faceplate, its oscillator card behind.")
    above, below = cell_half_height(labels)
    half = (FASCIA_HALF[0], 0.5 * (above + below), 0.5 * CELL_PLATE)
    plate = MachinePart(f"{identity}.faceplate", "structural-member",
                        (0.0, 0.5 * (above - below), 0.5 * CELL_PLATE), half,
                        mass_kg=_box_mass(half, 2700.0),
                        material=lab.FASCIA_PAINT, part_role="structure",
                        attributes={"insert": {"bay": bay, "above_m": above, "below_m": below}})
    _port(plate, "seat", "structural-mount", (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.004, role=f"seat:{bay}")
    card_half = (0.9 * FASCIA_HALF[0], 0.0008, 0.5 * CELL_CARD_DEPTH)
    card = MachinePart(f"{identity}.card", "structural-member", (0.0, 0.0, -card_half[2] - 0.001),
                       card_half, mass_kg=0.04, material="fr4-laminate", part_role="circuit-board",
                       attributes={"law": {"module": "crt_tone_source", "stages": ["oscillator"],
                                           "rows": "sample"}, "controls": []})
    parts, lines = control_row(identity, plate.identity, 0.0, 0.0, CELL_PLATE,
                               lcd_glyphs=lcd_glyphs, lcd_k=lcd_k, labels=labels, live_lcd=live_lcd)
    m.parts = [plate, card, *parts]
    m.lines = [*lines, _contact(f"{identity}.faceplate_holds_card", plate.identity, card.identity)]
    return m


TONE_GENERATOR_PARTS = {"tone-generator": tone_generator, "tone-cell": tone_cell}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("tone", TONE_GENERATOR_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
