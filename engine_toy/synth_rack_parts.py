"""Machines built for the photographs, from the rack's own pieces: a band
splitter and combiner with slide faders, an FFT splitter and combiner beside
them, a matrix mixer, and a triple oscillator made of three tone generator
inserts stacked in 2U with a little matrix mixer packed to their right.

Every one is a rack-form lab instrument on a `rack_chassis`: the lab case
(lab_instrument.hull) in its rack form, its front panel's raised border
flattened to a narrow rolled rim, so a 2U panel keeps 82 mm of its 88 for
controls. Their controls are the bench's: knobs (lab_instrument.knob), BNCs,
and the slide fader (lab_instrument.fader).

Inserts. A machine's front is one or more inserts seated in the panel's
margin (modular_assembly.Fit on a `seat:<bay>` mount): the tone generator's
(tone_generator_parts.tone_cell) and the matrix mixer's (`matrix_cell`) are
inserts of their own, so a host takes them as they are. The fader units
build their control areas in place, as the bench's instruments do.

Laws. Each card declares the law module and stages it would run
({"module", "stages", "rows"}, modular_assembly's vocabulary). The tone
cell's is crt_tone_source; band_split, band_combine, fft_split,
fft_combine and matrix_mixer are not written yet: the machines are built and
photographed ahead of them.
"""
from __future__ import annotations

import connector_grid
import lab_instrument as lab
import modular_assembly as modular
import tone_generator_parts as tone
from light_table_parts import AXIS, _box_mass, _contact, _machine, _port
from machines import MachinePart

BACK = (0.0, 0.0, -1.0)
#: the flattened panel's rim: a 3 mm rolled edge 1.2 mm high
RIM = 0.003
RIM_PROFILE = [[0.0015, -lab.LIP_DEPTH], [0.0, -lab.LIP_DEPTH], [0.0, 0.0],
               [0.0012, 0.0012], [RIM, 0.0]]
#: the room a panel keeps inside its rim and the ears' screws, across
PANEL_ROOM_HALF_WIDTH = 0.5 * lab.RACK_OPENING - 0.002


def panel_room(units):
    """The half height a `units` tall flattened panel keeps inside its rim."""
    return 0.5 * (units * lab.RACK_U - lab.RACK_CLEARANCE) - RIM - 0.0005


#: how far a rack case's body stands in from its unit's edges, top and bottom
#: (m): an instrument's case leaves room round it; a FULL body (a UPS, a
#: battery pack: heavy, packed, nothing on its panel needing a margin) fills
#: its units but for the rack's clearance and a sheet's play
BODY_MARGIN, FULL_BODY_MARGIN = 0.006, 0.0012


def rack_chassis(identity, label, note, *, units, depth, law=None, rated_w=15.0,
                 supply="auto", cooling="auto", rack=True, full=False):
    """A rack-form lab case `units` tall and `depth` deep, its panel's border
    flattened to a rim: (machine, (panel centre x, y), panel face z). `law`
    puts the instrument's board over the bottom pan; the mains inlet is on the
    back at the right. Add the front's parts to the machine, centred on the
    panel's centre. `full`: the body fills its units (FULL_BODY_MARGIN)."""
    front_half = (PANEL_ROOM_HALF_WIDTH - 0.004,
                  0.5 * units * lab.RACK_U - (FULL_BODY_MARGIN if full else BODY_MARGIN))
    m = _machine(identity, label, note)
    case, *hull = lab.hull(identity, front_half, depth)
    m.parts = [case, *hull]
    if law is not None:
        m.parts.append(lab.law_board(identity, front_half, depth, law))
    hx, _hy, _hz = lab.case_half(front_half, depth)
    inlet = lab.power_inlet(identity, hx - 0.05, lab.mains_y(), depth, rated_w=rated_w)
    m.parts += inlet
    for part in m.parts[1:]:
        if part.part_role in ("foot",):
            continue
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    lab.fit_ground_block(m)
    if rack:                              # rack ears and its flattened rim; else a bench case on its feet
        lab.rack_form(m, units=units)
        lab.clear_mains_top(m)
        lab.fit_slide_taps(m)
    import cooling_parts
    cooling_parts.fit_power_and_cooling(m, supply=supply, cooling=cooling)
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    if rack:
        front.attributes["loft_profile_m"] = [list(q) for q in RIM_PROFILE]
    return m, (0.0, lab.front_y(front_half)), depth


#: what the mains end of a back holds (lab_instrument.mounted, fit_ground_block):
#: a BNC row stops this far short of the nearest of them
POWER_END_ROLES = ("power-inlet", "ground-terminal-block")
POWER_END_CLEAR = 0.014


def rear_row(identity, sockets, y, depth, *, left=-0.17, right=0.12, host=None):
    """BNCs on the back, left to right from `left` to `right` at height `y`:
    each (name, label, column, flow). Given the `host` machine, the row ends
    short of its mains end (its inlet, rocker and ground terminal block,
    fitted with the chassis), however far `right` asks."""
    if host is not None:
        ends = [p.position[0] - p.half_extent_m[0] for p in host.parts if p.part_role in POWER_END_ROLES]
        if ends:
            right = min(right, min(ends) - POWER_END_CLEAR)
    if len(sockets) > 1 and right <= left:
        raise ValueError(f"{identity}: no room on its back for {len(sockets)} BNCs left of its mains end")
    pitch = (right - left) / max(len(sockets) - 1, 1)
    return [lab.bnc_jack(identity, name, left + k * pitch, y, -depth, BACK, label=text,
                         carries=column, flow=flow)
            for k, (name, text, column, flow) in enumerate(sockets)]


def _label(x, y, face_z, half=tone.LABEL_HALF):
    return {"center_m": [x, y, face_z + 0.0002], "half_extent_m": list(half), "normal": list(AXIS)}


# ---------------------------------------------------------------------
#  THE MATRIX MIXER'S INSERT
# ---------------------------------------------------------------------
#: a matrix cell's knob pitch: the tone cell's row pitch, both ways
MATRIX_PITCH = 2.0 * (tone.ROW_HALF_HEIGHT + tone.CELL_PAD)


#: the OUT jacks' column: its pitch from the LEVEL column's edge
OUT_JACK_PITCH = 0.018


def matrix_width(cols, *, inputs=False, masters=True, pitch=MATRIX_PITCH):
    """The faceplate's width of a matrix cell (matrix_cell's arguments)."""
    left = (-pitch if inputs else 0.0) - 0.5 * pitch
    return _matrix_right(cols, masters, pitch) - left


def _matrix_right(cols, masters, pitch):
    if not masters:
        return (cols - 1) * pitch + 0.5 * pitch
    return cols * pitch + 0.5 * pitch + OUT_JACK_PITCH + 0.0005


def matrix_cell(rows, cols, bay="matrix", *, pitch=(MATRIX_PITCH, MATRIX_PITCH),
                heading=True, inputs=False, masters=True):
    """The matrix mixer's insert: a knob at every crossing of `rows` inputs
    and `cols` outputs on a faceplate, each the gain of input r into output c
    (law column gain_<r>_<c>, stepping by a factor), the mixing card behind.
    `heading` keeps a label band over the top row for the outputs' names;
    `inputs` puts an IN BNC at the left of each row (a standalone mixer's;
    a host that feeds the rows itself leaves them off). `masters` collects
    each output: to the right of the matrix a LEVEL column and an OUT column,
    row k holding output k's master level (law column level_<k>) and its OUT
    BNC, so a matrix has at least as many rows as outputs. Its frame: the top
    row's left knob at the origin on the faceplate's back, its face at
    z = CELL_PLATE; rows run down, columns right."""
    identity = "matrix-cell"
    m = _machine(identity, f"{rows}x{cols} matrix cell",
                 f"A {rows} by {cols} matrix mixer's insert: a gain knob at every crossing of an "
                 "input row and an output column, the mixing card behind.")
    px, py = pitch
    face = tone.CELL_PLATE
    edge = tone.ROW_HALF_HEIGHT + tone.CELL_PAD
    first = -px if inputs else 0.0
    if masters and cols > rows:
        raise ValueError(f"{identity}: {cols} outputs' masters need {cols} rows; it has {rows}")
    left, right = first - 0.5 * px, _matrix_right(cols, masters, px)
    top = edge + (tone.LABEL_BAND if heading else 0.0)
    bottom = -(rows - 1) * py - edge
    half = (0.5 * (right - left), 0.5 * (top - bottom), 0.5 * face)
    plate = MachinePart(f"{identity}.faceplate", "structural-member",
                        (0.5 * (left + right), 0.5 * (top + bottom), 0.5 * face), half,
                        mass_kg=_box_mass(half, 2700.0), material=lab.FASCIA_PAINT,
                        part_role="structure",
                        attributes={"insert": {"bay": bay, "rows": rows, "cols": cols}})
    _port(plate, "seat", "structural-mount", (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.004, role=f"seat:{bay}")
    card_half = (0.9 * half[0], 0.0008, 0.035)
    card = MachinePart(f"{identity}.card", "structural-member",
                       (plate.position[0], plate.position[1], -card_half[2] - 0.001), card_half,
                       mass_kg=0.03, material="fr4-laminate", part_role="circuit-board",
                       attributes={"law": {"module": "matrix_mixer" if (rows, cols) == (4, 4)
                                           else f"matrix_mixer_{rows}x{cols}", "stages": ["mix"],
                                           "rows": "sample", "inputs": rows, "outputs": cols},
                                   "controls": [*(f"gain_{r + 1}_{c + 1}" for r in range(rows)
                                                  for c in range(cols)),
                                                *((f"level_{c + 1}" for c in range(cols))
                                                  if masters else ())]})
    m.parts = [plate, card]
    m.lines = [_contact(f"{identity}.faceplate_holds_card", plate.identity, card.identity)]
    head_y = tone.ROW_HALF_HEIGHT + tone.LABEL_GAP + tone.LABEL_HALF[1]
    for r in range(rows):
        for c in range(cols):
            name = f"gain_{r + 1}_{c + 1}"
            region = {"label_region": _label(c * px, head_y, face)} if heading and r == 0 else {}
            parts, lines = lab.knob(identity, name, c * px, -r * py, face, {
                "control_role": name, "control_label": f"OUT {c + 1}" if r == 0 else "",
                "law_column": name, "control_step": 1.25, "control_multiplicative": True,
                **region}, angle_deg=-135.0 if r != c else 0.0)
            m.parts += parts
            m.lines += [*lines, _contact(f"{identity}.faceplate_holds_{name}", plate.identity,
                                         parts[0].identity)]
        if inputs:
            jack = lab.bnc_jack(identity, f"input_{r + 1}", first, -r * py, face, AXIS,
                                label=f"IN {r + 1}", carries=f"input_{r + 1}", flow="in",
                                label_region=_label(first, head_y, face, tone.SOCKET_LABEL_HALF)
                                if r == 0 else None)
            m.parts.append(jack)
            m.lines.append(_contact(f"{identity}.faceplate_holds_input_{r + 1}", plate.identity,
                                    jack.identity))
    if masters:
        lx = cols * px
        jx = lx + 0.5 * px + 0.5 * OUT_JACK_PITCH
        # a white rule between the matrix and its masters, top to bottom of the rows
        rule_half = (0.0004, 0.5 * (rows - 1) * py + edge - 0.001, 0.0002)
        rule = MachinePart(f"{identity}.master_rule", "structural-member",
                           (lx - 0.5 * px, -0.5 * (rows - 1) * py, face + 0.0002), rule_half,
                           mass_kg=0.00001, material="white-enamel", part_role="structure")
        m.parts.append(rule)
        m.lines.append(_contact(f"{identity}.faceplate_holds_master_rule", plate.identity,
                                rule.identity))
        for c in range(cols):
            name = f"level_{c + 1}"
            region = {"label_region": _label(lx, head_y, face)} if heading and c == 0 else {}
            parts, lines = lab.knob(identity, name, lx, -c * py, face, {
                "control_role": name, "control_label": f"LEVEL {c + 1}", "law_column": name,
                "control_step": 1.25, "control_multiplicative": True, **region}, angle_deg=0.0)
            jack = lab.bnc_jack(identity, f"output_{c + 1}", jx, -c * py, face, AXIS,
                                label=f"OUT {c + 1}", carries=f"output_{c + 1}", flow="out",
                                label_region=_label(jx, head_y, face, tone.SOCKET_LABEL_HALF)
                                if heading and c == 0 else None)
            m.parts += [*parts, jack]
            m.lines += [*lines, _contact(f"{identity}.faceplate_holds_{name}", plate.identity,
                                         parts[0].identity),
                        _contact(f"{identity}.faceplate_holds_output_{c + 1}", plate.identity,
                                 jack.identity)]
    return m


def matrix_mixer(*, rows=4, cols=4):
    """A standalone matrix mixer: a `rows` x `cols` matrix cell in a 3U case,
    an IN BNC at the head of each row, each output's LEVEL and OUT BNC in the
    column at its right."""
    units = 3
    host, (cx, cy), face = rack_chassis(
        "matrix-mixer", f"{rows}x{cols} matrix mixer",
        f"A {rows} by {cols} matrix mixer: each input on a row, each output a column, a gain "
        "knob at every crossing; each output's level and jack beside them.", units=units, depth=0.12, rated_w=10.0)
    block_h = (rows - 1) * MATRIX_PITCH + 2 * (tone.ROW_HALF_HEIGHT + tone.CELL_PAD) + tone.LABEL_BAND
    top_y = cy + 0.5 * block_h - tone.LABEL_BAND - tone.ROW_HALF_HEIGHT - tone.CELL_PAD
    width = matrix_width(cols, inputs=True)
    x0 = cx - 0.5 * width + 1.5 * MATRIX_PITCH      # the block, IN and OUT columns included, centred
    front = next(p for p in host.parts if p.attributes.get("hull") == "front-panel")
    _port(front, "matrix_seat", "structural-mount", (x0, top_y, face), AXIS, 0.004, role="seat:matrix")
    return modular.assemble("matrix-mixer", host.label, host.note, ("chassis", host),
                            [modular.Fit("matrix", matrix_cell(rows, cols, inputs=True),
                                         "matrix", "chassis")])


# ---------------------------------------------------------------------
#  THE TRIPLE OSCILLATOR
# ---------------------------------------------------------------------
#: the triple oscillator's CV OVERRIDE ports: each a DB-25 (cv_override), the controls on its pins in order
MATRIX_CV = tuple(f"matrix/knob_gain_{r}_{c}" for r in (1, 2, 3) for c in (1, 2, 3)) + \
    tuple(f"matrix/knob_level_{k}" for k in (1, 2, 3))
OSC_CV = tuple(f"osc_{k}/knob_{c}" for k in (1, 2, 3) for c in ("coarse", "fine", "am_depth", "fm_deviation", "wave"))
DB25_HALF = (0.5 * 0.05304, 0.5 * 0.01255)


def cv_plate_labels(controls):
    """A plate's jack legends for a port's controls: OSC1 CRS, G11, L2 ..."""
    short = {"coarse": "CRS", "fine": "FINE", "am_depth": "AM", "fm_deviation": "FM", "wave": "WAVE"}
    out = []
    for c in controls:
        insert, knob = c.split("/")
        name = knob.removeprefix("knob_")
        if insert == "matrix":
            out.append(("G" + name[5:].replace("_", "")) if name.startswith("gain_") else f"L{name[-1]}")
        else:
            out.append(f"{insert[-1]} {short[name]}")
    return out


def triple_oscillator(*, frequencies=(110.0, 220.0, 330.0), rack=True, live_lcd=False):
    """Three tone generator inserts stacked tight in 2U, the top one carrying
    the column labels, and a 3x3 matrix cell packed to their right, its rows
    beside the oscillators that feed them (the oscillators' OUTPUT normalled
    into their rows), each mix's LEVEL and OUT in the columns at its right;
    the 10 MHz reference on the back."""
    import lcd_digits
    identity = "triple-oscillator"
    host, (cx, cy), face = rack_chassis(
        identity, "Triple oscillator",
        "Three tone generator inserts stacked in 2U, one row each, and a three by three matrix "
        "mixer beside them: each oscillator's row of gains into three mixes, each mix's "
        "level and output at the right.",
        units=2, depth=0.14, rated_w=30.0, rack=rack)
    rows = [("osc_1", "above"), ("osc_2", None), ("osc_3", None)]
    heights = [tone.cell_half_height(labels) for _name, labels in rows]
    stack = sum(a + b for a, b in heights)
    room = panel_room(2)
    if stack > 2 * room:
        raise ValueError(f"{identity}: the cells stand {stack * 1000:.1f} mm; the panel keeps "
                         f"{2 * room * 1000:.1f}")
    gap = 0.001
    width = 2 * tone.FASCIA_HALF[0] + gap + matrix_width(3)
    if width > 2 * PANEL_ROOM_HALF_WIDTH:
        raise ValueError(f"{identity}: the row is {width * 1000:.1f} mm wide")
    left = cx - 0.5 * width
    tone_x = left + tone.FASCIA_HALF[0]
    front = next(p for p in host.parts if p.attributes.get("hull") == "front-panel")
    y = cy + 0.5 * stack
    centres = []
    for (name, _labels), (above, below) in zip(rows, heights):
        y -= above
        centres.append(y)
        _port(front, f"{name}_seat", "structural-mount", (tone_x, y, face), AXIS, 0.004,
              role=f"seat:{name}")
        y -= below
    mx = left + 2 * tone.FASCIA_HALF[0] + gap + 0.5 * MATRIX_PITCH
    _port(front, "matrix_seat", "structural-mount", (mx, centres[0], face), AXIS, 0.004,
          role="seat:matrix")
    host.parts += connector_grid.rear_grid(host, identity, [
        ("ref_input", "REF IN 10 MHz", "ref", "in"), ("ref_output", "REF OUT 10 MHz", "ref", "out")])
    # CV OVERRIDE: the matrix's twelve controls on one DB-25, the oscillators' fifteen on another
    import automation
    import cv_override
    back = automation._back(host)
    for port_name, label, controls in (("cv_matrix", "CV MATRIX", MATRIX_CV), ("cv_oscillators", "CV OSC", OSC_CV)):
        spot = automation._free_spot(host, back, half=DB25_HALF)
        if spot is None:
            raise ValueError(f"{identity}: no room on the back for {label}")
        parts = cv_override.port(f"{identity}.{port_name}", spot, controls=controls, label=label)
        host.parts += parts
        host.lines.append(_contact(f"{identity}.back_holds_{port_name}", back.identity, parts[0].identity))
    fits = []
    for (name, labels), f in zip(rows, frequencies):
        glyphs, kilo = lcd_digits.frequency_state(f)
        cell = _prefix_cell(tone.tone_cell(name, lcd_glyphs=glyphs, lcd_k=kilo, labels=labels, live_lcd=live_lcd), name,
                            {"frequency": float(f)})
        fits.append(modular.Fit(name, cell, name, "chassis"))
    matrix = matrix_cell(3, 3)
    card = next(p for p in matrix.parts if (p.attributes or {}).get("law"))
    # the board's traces: each oscillator's output is its matrix row's input
    card.attributes["law"]["traces"] = {f"input_{k}": f"osc_{k}_output" for k in (1, 2, 3)}
    fits.append(modular.Fit("matrix", matrix, "matrix", "chassis"))
    import synth_panel
    return synth_panel.fit(modular.assemble(identity, host.label, host.note, ("chassis", host), fits), facade="clip")


def _prefix_cell(cell, prefix, settings=()):
    """A cell whose chip runs as `<prefix>_<column>` (law_prefix): its law
    module, the columns its sockets carry and the settings its controls and
    readout name, and its own `settings` as its law's parameters."""
    for p in cell.parts:
        a = p.attributes or {}
        law = a.get("law")
        if law:
            law["module"] = f"{law['module']}__{prefix}"
            law["parameters"] = {**law.get("parameters", {}),
                                 **{f"{prefix}_{k}": v for k, v in dict(settings).items()}}
        if a.get("carries") not in (None, "ground"):
            a["carries"] = f"{prefix}_{a['carries']}"
        if a.get("setting"):
            a["setting"] = f"{prefix}_{a['setting']}"
        if isinstance(a.get("readout"), dict) and a["readout"].get("setting"):
            a["readout"]["setting"] = f"{prefix}_{a['readout']['setting']}"
    return cell


# ---------------------------------------------------------------------
#  THE FADER UNITS: band and FFT split and combine
# ---------------------------------------------------------------------
#: ten octave bands, ISO centres
BANDS = ("31", "63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k")
FADER_PITCH = 0.026
KNOB_ITEM = max(lab.SCALE_RING[1], tone.LABEL_HALF[0])


def fader_unit(identity, label, note, law, *, knobs, bands=BANDS, rear, units=2, depth=0.16,
               cap="aluminium", positions=None):
    """A rack unit whose front is a row of `knobs` (each (name, label, extra
    attributes, angle)) and a slide fader for each band, on one fascia in a
    bevel; `rear` its back BNCs (name, label, column, flow). A band's fader
    sets band_<k>'s level; `positions` where each stands (a curve to
    photograph). `cap` the faders' cap material."""
    host, (cx, cy), face = rack_chassis(identity, label, note, units=units, depth=depth, law=law,
                                        rated_w=20.0)
    room = panel_room(units)
    item_h = lab.FADER_HALF_HEIGHT
    fascia_half_h = item_h + 0.5 * tone.LABEL_BAND + 0.003   # the labels' band below the row
    if fascia_half_h + lab.CONTROL_BEVEL["width"] > room:
        raise ValueError(f"{identity}: its faders need {2 * fascia_half_h * 1000:.1f} mm")
    n_k = len(knobs)
    knob_pitch = 2 * KNOB_ITEM + 0.006
    width = n_k * knob_pitch + len(bands) * FADER_PITCH + 0.008
    fascia_half = (0.5 * width + 0.004, fascia_half_h)
    row_y = cy + 0.5 * tone.LABEL_BAND
    fascia, bevel = lab.control_area(identity, "fascia", (cx, row_y - 0.5 * tone.LABEL_BAND),
                                     fascia_half, face)
    fascia_face = face + lab.FASCIA_THICKNESS
    host.parts += [fascia, bevel]
    case = host.parts[0]
    host.lines += [_contact(f"{identity}.case_to_fascia", case.identity, fascia.identity),
                   _contact(f"{identity}.case_to_fascia_bevel", case.identity, bevel.identity)]
    x = cx - 0.5 * width + 0.5 * knob_pitch
    label_y = row_y - item_h - tone.LABEL_GAP - tone.LABEL_HALF[1]
    for name, text, extra, angle in knobs:
        parts, lines = lab.knob(identity, name, x, row_y, fascia_face, {
            "control_role": name, "control_label": text,
            "label_region": _label(x, label_y, fascia_face), **extra}, angle_deg=angle)
        host.parts += parts
        host.lines += [*lines, _contact(f"{identity}.fascia_holds_{name}", fascia.identity,
                                        parts[0].identity)]
        x += knob_pitch
    x += 0.008 - 0.5 * knob_pitch + 0.5 * FADER_PITCH
    positions = positions or [0.5] * len(bands)
    for k, (band, at) in enumerate(zip(bands, positions)):
        parts, lines = lab.fader(identity, f"band_{k + 1}", x, row_y, fascia_face, {
            "control_role": f"band_{k + 1}", "control_label": band,
            "law_column": f"band_{k + 1}_level", "control_taper": "decibel",
            "label_region": _label(x, label_y, fascia_face, tone.SOCKET_LABEL_HALF)},
            position=at)
        if cap != "aluminium":
            parts[1].material = cap
        host.parts += parts
        host.lines += [*lines, _contact(f"{identity}.fascia_holds_band_{k + 1}", fascia.identity,
                                        parts[0].identity)]
        x += FADER_PITCH
    host.parts += connector_grid.rear_grid(host, identity, rear)
    return host


def _band_rear(direction, bands=BANDS):
    """The back of a splitter ("out": IN, then a BAND OUT each) or a
    combiner ("in": a BAND IN each, then OUT)."""
    each = [(f"band_{k + 1}_{direction}put", f"{band} {direction.upper()}",
             f"band_{k + 1}", direction) for k, band in enumerate(bands)]
    if direction == "out":
        return [("input", "IN", "input", "in"), *each]
    return [*each, ("output", "OUT", "output", "out")]


SLOPES = ("12", "24", "48")
FFT_SIZES = ("256", "512", "1024", "2048", "4096", "8192")
WINDOWS = ("rect", "hann", "hamming", "blackman")
OVERLAPS = ("50", "75", "87.5")
#: a smile: the faders of an equaliser in its first photograph
SMILE = (0.82, 0.72, 0.6, 0.5, 0.42, 0.42, 0.5, 0.6, 0.72, 0.8)


def _switch(name, text, positions, sweep=90.0):
    return (name, text, {"control_positions": list(positions), "control_sweep_deg": sweep,
                         "law_column": name, "control_step": 1.0,
                         "control_multiplicative": False}, -0.5 * sweep)


def _level(name="level", text="LEVEL"):
    return (name, text, {"law_column": name, "control_step": 1.25,
                         "control_multiplicative": True}, 0.0)


def band_split(*, positions=None):
    """The band splitter: IN on the back divided by ten band passes into
    ten octave bands, each to its own BAND OUT, each band's level on a
    fader. It separates cleanly but does not reconstruct (band passes do
    not sum back to their input): fft_split is the perfectly
    reconstructing splitter."""
    m = fader_unit("band-split", "Band splitter",
                   "One input divided into ten octave bands by band passes of a chosen slope, "
                   "each band to its own output at its fader's level: clean separation, the bands "
                   "do not sum back to the input.",
                   {"module": "band_rows", "stages": ["crossover"], "rows": "sample",
                    "nodus_row": {"row": "band_rows.band_split_row", "batch": len(BANDS),
                                  "request": "band_rows.row_request('band_split_row')",
                                  "coefficient_row": "band_rows.row_request('iir_coefficients_row')",
                                  "work": "a lane a band: its band pass, order from SLOPE"}},
                   knobs=[_level("input_level", "INPUT"), _switch("slope", "SLOPE dB", SLOPES)],
                   rear=_band_rear("out"), positions=positions)
    return m


def fir_split(*, positions=None):
    """The linear-phase band splitter: IN on the back divided into ten
    octave bands by spectral-analyzer's perfectly reconstructing crossover
    tree (crossover.py) run sample by sample with linear-phase FIR low
    passes, each band to its own BAND OUT at its fader's level. It both
    separates cleanly and reconstructs: at unity faders the bands sum to
    the input exactly, band_rows.fir_latency() samples late."""
    m = fader_unit("fir-split", "Linear-phase band splitter",
                   "One input divided into ten octave bands by a linear-phase crossover tree: the "
                   "bands separate cleanly and sum back to the input exactly, a fixed delay late.",
                   {"module": "band_rows", "stages": ["crossover"], "rows": "sample",
                    "nodus_row": {"row": "band_rows.fir_split_row", "batch": 1,
                                  "request": "band_rows.row_request('fir_split_row')",
                                  "coefficient_row": "band_rows.row_request('fir_taps_row', crossover=j) for j in 0 .. 8",
                                  "work": "crossover.py's tree: a linear-phase FIR low pass a crossover, "
                                          "the high side the delayed input less it"}},
                   knobs=[_level("input_level", "INPUT")],
                   rear=_band_rear("out"), positions=positions)
    return m


def band_combine(*, positions=None):
    """The band combiner: ten BAND INs summed to OUT, each at its fader's
    level, and a master LEVEL."""
    return fader_unit("band-combine", "Band combiner",
                      "Ten band inputs summed to one output, each at its fader's level.",
                      {"module": "band_rows", "stages": ["sum"], "rows": "sample",
                       "nodus_row": {"row": "band_rows.band_combine_row", "batch": len(BANDS),
                                     "request": "band_rows.row_request('band_combine_row')",
                                     "work": "the band inputs at their faders, summed"}},
                      knobs=[_level(), _switch("phase", "PHASE", ("0", "180"), 60.0)],
                      rear=_band_rear("in"), positions=positions)


#: the FFT splitter's MODE switch: LINEAR, Nodus's fftfree (bins evenly spaced in Hz, grouped into the bands by
#: crossover.py's weights, a frame late); MUSICAL, spectral-analyzer's invertible constant-Q transform
#: (torch_nsgt.CQ_NSGT, bins spaced by the octave, a python chip, band_rows.MUSICAL_WINDOW / 2 frames late)
FFT_MODES = ("LINEAR", "MUSICAL")
#: the FFT splitter's spectrum history served on its network port: frames kept (newest last)
HISTORY_FRAMES = 256


def _network_and_serial(m, identity, *, history):
    """The back's LINK (an RJ45 and the network board behind it: PHY and REST chip, server_parts) and SERIAL (a
    DE-9, every band's frames), each at a free spot on the back as automation's port is placed. The REST
    manifest gains GET /history (`history`: what it serves) and GET /bands (the newest frame of every band)."""
    import automation
    import connector_bin as cbin
    import print_labels
    import server_parts
    back = automation._back(m)
    for name, label in (("link", "LINK"), ("serial", "SERIAL")):
        spot = automation._free_spot(m, back)
        if spot is None:
            raise ValueError(f"{identity}: no room on the back for {label}")
        x, y, face = spot
        if name == "link":
            m.parts += cbin.modular_jack(f"{identity}.link", (x, y, face), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0),
                                         positions=8)
            m.parts[-1].attributes.update({"control_label": "LINK", "link": {"carries": "spectrum history (REST)"}})
            server_parts.fit_network_board(m, "link", (x, y, face))
            man = m.attributes["rest_manifest"]
            man["endpoints"] += [
                {"method": "GET", "path": "/history", "type": "record", "from": "history.handle", **history},
                {"method": "GET", "path": "/bands", "type": "record", "from": "resynthesise.output"}]
        else:
            parts = cbin.dsub(f"{identity}.serial", (x, y, face), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="E",
                              gender="female", mount="panel")
            parts[0].attributes.update({"control_label": "SERIAL", "carries": "bands", "connector_flow": "out"})
            m.parts += parts
        m.parts.append(print_labels.decal(f"{identity}.{name}_label", label, (x, y - 0.014, face - 0.0001),
                                          (-1.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.0026, ink="pad-white"))
    return m


def fft_split(*, positions=None, bands_per_octave=1, history_frames=HISTORY_FRAMES):
    """The FFT splitter: IN transformed in frames of a chosen size, window
    and overlap; each band's bins, weighted by spectral-analyzer's
    perfectly reconstructing Linkwitz-Riley crossover (crossover.py) and at
    its level, resynthesised. At unity levels the bands sum to the input
    exactly, a frame late. `bands_per_octave` over ten octaves: up to
    band_rows.MAX_JACKED_BANDS bands each has a fader and a BAND OUT; past
    that the bands leave only by the SERIAL port and the LINK (network)
    port, their levels set over the network. LINK also serves a history
    window of the last `history_frames` spectra. Black caps: the digital
    pair."""
    import band_rows
    centres = band_rows.centres(bands_per_octave)
    n = len(centres)
    jacked = n <= band_rows.MAX_JACKED_BANDS
    labels = BANDS if bands_per_octave == 1 else tuple(band_rows.band_label(c) for c in centres)
    m = fader_unit("fft-split", "FFT band splitter",
                   f"One input transformed frame by frame; the bins of each of {n} bands, through a perfectly "
                   "reconstructing crossover at their level, resynthesised: the bands sum back to the input. "
                   + ("Each band has a fader and its own output; " if jacked else
                      "Too many bands for jacks: they leave by SERIAL and LINK, their levels set over LINK; ")
                   + f"LINK serves the last {history_frames} spectra. MODE: LINEAR (an FFT, bins evenly "
                   "spaced in Hz) or MUSICAL (a constant-Q transform, bins spaced by the octave); both "
                   "reconstruct exactly.",
                   {"module": "band_rows", "stages": ["analyse", "mask", "resynthesise"], "rows": "frame",
                    "nodus_row": {"row": "band_rows.fft_split_row",
                                  "around": ["nodus.fftfree forward",
                                             f"nodus.fftfree inverse, {n} lanes, overlap-add"],
                                  "request": f"band_rows.row_request('fft_split_row', "
                                             f"bands_per_octave={bands_per_octave})",
                                  "coefficient_row": "band_rows.row_request('crossover_weights_row')",
                                  "musical_chip": "band_rows:musical_split_chip",
                                  "work": f"each band's bins at its level, {n} spectra a frame; MODE picks "
                                          "the FFT's bands or the constant-Q chip's"},
                    "parameters": {"bands_per_octave": bands_per_octave, "bands": n,
                                   "history_frames": history_frames}},
                   knobs=[_switch("mode", "MODE", FFT_MODES, 60.0),
                          _switch("fft_size", "SIZE", FFT_SIZES, 150.0),
                          _switch("window", "WINDOW", WINDOWS, 90.0),
                          _switch("overlap", "OVERLAP %", OVERLAPS, 60.0)],
                   bands=labels if jacked else (),
                   rear=_band_rear("out", labels) if jacked else [("input", "IN", "input", "in")],
                   cap="black_anodize", positions=positions)
    return _network_and_serial(m, "fft-split", history={"frames": history_frames, "bands": n,
                                                        "of": "each band's magnitude spectrum, a frame a hop"})


def fft_combine(*, positions=None):
    """The FFT combiner: ten band inputs transformed, their spectra summed at
    their faders' levels, resynthesised by overlap-add to OUT."""
    return fader_unit("fft-combine", "FFT band combiner",
                      "Ten band inputs transformed, summed in the spectrum at their faders' "
                      "levels and resynthesised by overlap-add to one output.",
                      {"module": "band_rows", "stages": ["analyse", "sum", "resynthesise"], "rows": "frame",
                       "nodus_row": {"row": "band_rows.fft_combine_row",
                                     "around": ["nodus.fftfree forward, ten lanes", "nodus.fftfree inverse, overlap-add"],
                                     "request": "band_rows.row_request('fft_combine_row')",
                                     "work": "the ten spectra at their faders, summed"}},
                      knobs=[_switch("fft_size", "SIZE", FFT_SIZES, 150.0),
                             _switch("window", "WINDOW", WINDOWS, 90.0), _level()],
                      rear=_band_rear("in"), cap="black_anodize", positions=positions)


SYNTH_RACK_PARTS = {
    "tone-cell": tone.tone_cell,
    "matrix-cell/3x3": lambda: matrix_cell(3, 3),
    "matrix-mixer": matrix_mixer,
    "triple-oscillator": triple_oscillator,
    "band-split": band_split,
    "fft-split/third-octave": lambda: fft_split(bands_per_octave=3),
    "fir-split": fir_split,
    "band-combine": band_combine,
    "fft-split": fft_split,
    "fft-combine": fft_combine,
}


def synth_rack(*, units=24, cabled=False, remote_wall=False):
    """The new machines hung together in an open rack: the master
    clock, the step sequencer, the beat pattern machine, the MIDI interface, the arpeggiator, the triple oscillator, a graphic equaliser (the band splitter over the band
    combiner, the faders in a smile), the FFT pair, and the matrix mixer."""
    import crt_bench
    import clock_parts
    import sequencer_parts
    import beat_parts
    import arp_parts
    import midi_parts
    rows = [[("clock", clock_parts.master_clock())],
            [("sequencer", sequencer_parts.step_sequencer())],
            [("beats", beat_parts.beat_pattern())],
            [("midi", midi_parts.midi_interface())],
            [("arp", arp_parts.arpeggiator())],
            [("triple_osc", triple_oscillator())],
            [("band_split", band_split(positions=SMILE))],
            [("band_combine", band_combine())],
            [("fft_split", fft_split(positions=tuple(reversed(SMILE))))],
            [("fft_combine", fft_combine())],
            [("matrix", matrix_mixer())]]
    return crt_bench.racked_bench(
        "synth-rack", "Synth rack",
        "The master clock, the step sequencer, the beat pattern machine, the MIDI interface, the arpeggiator, the triple oscillator, the band and FFT splitters and combiners and a matrix mixer "
        f"in a {units}U rack.", units, rows, (), cabled=cabled, remote_wall=remote_wall,
        aux_strips=("wall",) if cabled else ())


SYNTH_RACK_PARTS["synth-rack"] = synth_rack

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("synth-rack", SYNTH_RACK_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
