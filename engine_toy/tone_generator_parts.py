"""A bench tone generator: one channel, a synthesized oscillator, its
liquid-crystal frequency readout, waveform switch, coarse and fine tuning
and output jack in one row. Built as a lab instrument (lab_instrument), a
Machine of its own, separate from the oscilloscope: a bench uses one per
channel, and a machine page links each by a cable from its output to a
scope input.

What it declares for a page. Its settings are its own, named here; which
page channel an instance drives is the instance's, not the instrument's:

  readout   an LCD window: `readout` = {"setting": "frequency",
            "integer_digits", "decimal_digits", "unit"}. A reflective panel,
            its segments drawn by the page.
  wave      a rotary switch on "waveform": `control_positions`, the
            waveforms in order, spread over `control_sweep_deg`; its
            pointer at the first.
  coarse    a detentless knob on the frequency's whole hertz; `fine` on its
            hundredths. Both turn the one setting: fine carries into the
            hertz going up through .99 and borrows going down through .00
            (`control_carry`), as on a synthesized signal generator.
  output    a BNC jack, `output_of` "tone".

Nothing here runs a law: the page's oscillator is the browser's.
"""
from __future__ import annotations

import numpy as np

import lab_instrument as lab
from assembly_ports import PartPort
from light_table_parts import AXIS, DOWN, _contact, _drum_mass, _machine, _port
from machines import MachinePart

#: the waveforms, as the page names them, in the switch's order
WAVES = ("sine", "square", "triangle", "sawtooth", "harmonic")
WAVE_SWEEP_DEG = 120.0
#: frequency readout: 00000.00 Hz (0.01 to 20000 Hz)
INTEGER_DIGITS, DECIMAL_DIGITS = 5, 2

PANEL_MARGIN = 0.023
FASCIA_INSET = 0.010
CELL_PITCH = 0.028
LABEL_HALF = (0.011, 0.0035)
LABEL_GAP = 0.002
READOUT_HALF = (0.040, 0.011)
READOUT_GAP = 0.008
JACK_RADIUS = 0.006
KNOB_CELL = 2 * lab.SCALE_RING[1] + LABEL_GAP + 2 * LABEL_HALF[1]
#: the row: inset, readout, gap, wave, coarse, fine, output, inset across;
#: a knob's cell (the knob and its label) up
FASCIA_HALF = (0.5 * (2 * FASCIA_INSET + 2 * READOUT_HALF[0] + READOUT_GAP + 4 * CELL_PITCH),
               0.5 * (2 * FASCIA_INSET + KNOB_CELL))
FRONT_HALF = (FASCIA_HALF[0] + PANEL_MARGIN + lab.BORDER,
              FASCIA_HALF[1] + PANEL_MARGIN + lab.BORDER)
DEPTH = 0.12
FRONT_Y = FRONT_HALF[1]
FACE_Z = DEPTH + lab.FASCIA_THICKNESS
#: the row's centre line: the knobs' centres, and the readout's and jack's
ROW_Y = FRONT_Y + FASCIA_HALF[1] - FASCIA_INSET - lab.SCALE_RING[1]


def cell_x(k):
    """The centre x of the k-th control cell (0 wave, 1 coarse, 2 fine, 3 output)."""
    return (-FASCIA_HALF[0] + FASCIA_INSET + 2 * READOUT_HALF[0] + READOUT_GAP
            + (k + 0.5) * CELL_PITCH)


def label_region(x, y, radius):
    """The region under a control (radius from its centre) kept for its label."""
    return {"center_m": [x, y - radius - LABEL_GAP - LABEL_HALF[1], FACE_Z + 0.0002],
            "half_extent_m": list(LABEL_HALF), "normal": list(AXIS)}


def tone_generator():
    """The one-channel tone generator."""
    identity = "tone-generator"
    m = _machine(identity, "Tone generator",
                 "A synthesized tone generator: a liquid-crystal frequency readout, waveform "
                 "switch, coarse and fine tuning and an output jack in one row.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, DEPTH, role="ground-anchor")
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    m.parts = [case, *hull, fascia, bevel]
    # ---- the readout: a reflective LCD under its glass, in a black bezel
    rx = -FASCIA_HALF[0] + FASCIA_INSET + READOUT_HALF[0]
    lcd = MachinePart(
        f"{identity}.readout", "structural-member", (rx, ROW_Y, FACE_Z + 0.0005),
        (*READOUT_HALF, 0.0005), mass_kg=0.004, material="lcd-reflector", part_role="readout",
        attributes={"readout": {"setting": "frequency", "integer_digits": INTEGER_DIGITS,
                                "decimal_digits": DECIMAL_DIGITS, "unit": "Hz",
                                "label": "FREQUENCY"}})
    glass = MachinePart(
        f"{identity}.readout_glass", "structural-member", (rx, ROW_Y, FACE_Z + 0.0015),
        (*READOUT_HALF, 0.0005), mass_kg=0.003, material="crt-glass", part_role="structure")
    rim_half = [READOUT_HALF[0] + 0.003, READOUT_HALF[1] + 0.003]
    rim = MachinePart(
        f"{identity}.readout_bezel", "structural-member", (rx, ROW_Y, FACE_Z), (*rim_half, 0.002),
        mass_kg=0.003, material="black_matte_paint", part_role="structure",
        attributes={"shape": "rounded-loft", "loft_normal": list(AXIS), "loft_u": [1.0, 0.0, 0.0],
                    "loft_half_m": rim_half, "loft_radius_m": 0.002,
                    "loft_profile_m": [[0.0, 0.0], [0.001, 0.002], [0.003, 0.002]]})
    m.parts += [lcd, glass, rim]
    m.lines += [_contact(f"{identity}.fascia_holds_readout", fascia.identity, rim.identity),
                _contact(f"{identity}.readout_stack", rim.identity, lcd.identity),
                _contact(f"{identity}.readout_cover", lcd.identity, glass.identity)]
    # ---- the knobs: waveform switch, coarse, fine
    knobs = (
        ("wave", "WAVE", {"control_positions": list(WAVES), "control_sweep_deg": WAVE_SWEEP_DEG,
                          "setting": "waveform"}, -0.5 * WAVE_SWEEP_DEG),
        ("coarse", "COARSE", {"control_step": 1.0, "control_carry": "fine", "setting": "frequency"}, 0.0),
        ("fine", "FINE", {"control_step": 0.01, "control_carry": "coarse", "setting": "frequency"}, 0.0))
    for c, (role, label, extra, angle) in enumerate(knobs):
        x = cell_x(c)
        parts, lines = lab.knob(identity, role, x, ROW_Y, FACE_Z, {
            "control_role": role, "control_label": label,
            "label_region": label_region(x, ROW_Y, lab.SCALE_RING[1]), **extra}, angle_deg=angle)
        m.parts += parts
        m.lines += [*lines, _contact(f"{identity}.fascia_holds_{role}", fascia.identity,
                                     parts[0].identity)]
    # ---- the output: a BNC jack, last in the row
    jx = cell_x(3)
    jack = MachinePart(
        f"{identity}.output", "structural-member", (jx, ROW_Y, FACE_Z + 0.006),
        (JACK_RADIUS, JACK_RADIUS, 0.006), mass_kg=_drum_mass(JACK_RADIUS, 0.012, 7850.0),
        material="steel-plate", part_role="signal-output",
        attributes={"shape": "drum", "drum_axis": list(AXIS), "drum_radius_m": JACK_RADIUS,
                    "drum_length_m": 0.012, "output_of": "tone", "control_label": "OUTPUT",
                    "label_region": label_region(jx, ROW_Y, lab.SCALE_RING[1])})
    for n_, (contact, role) in enumerate((("tip", "signal out"), ("sleeve", "signal ground"))):
        jack.ports.append(PartPort(
            f"{jack.identity}.{contact}", jack.identity, "signal-contact",
            np.asarray((jx + 0.001 * n_, ROW_Y, FACE_Z + 0.012)), np.asarray(AXIS, np.float64),
            0.0002, False, fluid="signal", role=role))
    m.parts.append(jack)
    m.lines.append(_contact(f"{identity}.fascia_holds_output", fascia.identity, jack.identity))
    for part in (*hull, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return m


TONE_GENERATOR_PARTS = {"tone-generator": tone_generator}
