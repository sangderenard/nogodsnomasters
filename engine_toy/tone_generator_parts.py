"""A bench tone generator: two channels, each a synthesized oscillator with a
liquid-crystal frequency readout, a waveform switch, coarse and fine tuning,
and an output jack. Built as a lab instrument (lab_instrument), a Machine of
its own, separate from the oscilloscope: on a machine page the two are
linked by a cable from an output jack to a scope input.

What it declares for a page (the oscilloscope page's test tone, which this
instrument is the panel of):

  readout   an LCD window: `readout` = {"setting": the page setting it shows
            (freq0, freq1), "integer_digits", "decimal_digits", "unit"}. A
            reflective panel: grey-green, its segments drawn by the page.
  wave      a rotary switch: `control_positions`, the waveforms in order,
            spread over `control_sweep_deg`; its pointer at the first.
  coarse    a detentless knob on the frequency's whole hertz; `fine` on its
            hundredths. Both turn the one setting: fine carries into the
            hertz going up through .99 and borrows going down through .00
            (`control_carry`), as on a synthesized signal generator.
  output    a BNC jack, `output_of` its channel.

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
CHANNELS = (("ch1", "CH1", "freq0", "wave0"), ("ch2", "CH2", "freq1", "wave1"))
#: frequency readout: 00000.00 Hz (0.01 to 20000 Hz)
INTEGER_DIGITS, DECIMAL_DIGITS = 5, 2

PANEL_MARGIN = 0.023
FASCIA_INSET = 0.010
CELL_PITCH = 0.028
LABEL_HALF = (0.011, 0.0035)
LABEL_GAP = 0.002
READOUT_HALF = (0.040, 0.011)
READOUT_GAP = 0.010
JACK_RADIUS = 0.006
KNOB_CELL = 2 * lab.SCALE_RING[1] + LABEL_GAP + 2 * LABEL_HALF[1]
JACK_CELL = 2 * JACK_RADIUS + LABEL_GAP + 2 * LABEL_HALF[1]
#: each channel's fascia: three knob columns; readout, knobs, jack down
FASCIA_HALF = (0.5 * 3 * CELL_PITCH + FASCIA_INSET,
               0.5 * (2 * FASCIA_INSET + 2 * READOUT_HALF[1] + READOUT_GAP + KNOB_CELL
                      + READOUT_GAP + JACK_CELL))
FRONT_HALF = (0.5 * (3 * PANEL_MARGIN + 4 * FASCIA_HALF[0]) + lab.BORDER,
              FASCIA_HALF[1] + PANEL_MARGIN + lab.BORDER)
DEPTH = 0.12
FRONT_Y = FRONT_HALF[1]
FACE_Z = DEPTH + lab.FASCIA_THICKNESS


def fascia_x(k):
    """The centre x of channel k's fascia."""
    return -FRONT_HALF[0] + lab.BORDER + PANEL_MARGIN + FASCIA_HALF[0] \
        + k * (2 * FASCIA_HALF[0] + PANEL_MARGIN)


def label_region(x, y, radius):
    """The region under a control (radius from its centre) kept for its label."""
    return {"center_m": [x, y - radius - LABEL_GAP - LABEL_HALF[1], FACE_Z + 0.0002],
            "half_extent_m": list(LABEL_HALF), "normal": list(AXIS)}


def tone_generator():
    """The two-channel tone generator."""
    identity = "tone-generator"
    m = _machine(identity, "Tone generator",
                 "A two-channel synthesized tone generator: a liquid-crystal frequency readout, "
                 "waveform switch, coarse and fine tuning and an output jack on each channel.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, DEPTH, role="ground-anchor")
    m.parts = [case, *hull]
    for k, (ch, name, freq, wave) in enumerate(CHANNELS):
        x0 = fascia_x(k)
        fascia, bevel = lab.control_area(identity, f"{ch}_fascia", (x0, FRONT_Y), FASCIA_HALF, DEPTH)
        m.parts += [fascia, bevel]
        top = FRONT_Y + FASCIA_HALF[1] - FASCIA_INSET
        # ---- the readout: a reflective LCD under its glass, in a black bezel
        ry = top - READOUT_HALF[1]
        lcd = MachinePart(
            f"{identity}.{ch}_readout", "structural-member", (x0, ry, FACE_Z + 0.0005),
            (*READOUT_HALF, 0.0005), mass_kg=0.004, material="lcd-reflector",
            part_role="readout",
            attributes={"readout": {"setting": freq, "integer_digits": INTEGER_DIGITS,
                                    "decimal_digits": DECIMAL_DIGITS, "unit": "Hz",
                                    "label": f"{name} frequency"}})
        glass = MachinePart(
            f"{identity}.{ch}_readout_glass", "structural-member", (x0, ry, FACE_Z + 0.0015),
            (*READOUT_HALF, 0.0005), mass_kg=0.003, material="crt-glass", part_role="structure")
        rim = MachinePart(
            f"{identity}.{ch}_readout_bezel", "structural-member", (x0, ry, FACE_Z),
            (READOUT_HALF[0] + 0.003, READOUT_HALF[1] + 0.003, 0.002), mass_kg=0.003,
            material="black_matte_paint", part_role="structure",
            attributes={"shape": "rounded-loft", "loft_normal": list(AXIS),
                        "loft_u": [1.0, 0.0, 0.0],
                        "loft_half_m": [READOUT_HALF[0] + 0.003, READOUT_HALF[1] + 0.003],
                        "loft_radius_m": 0.002,
                        "loft_profile_m": [[0.0, 0.0], [0.001, 0.002], [0.003, 0.002]]})
        m.parts += [lcd, glass, rim]
        m.lines += [_contact(f"{identity}.{ch}_fascia_holds_readout", fascia.identity, rim.identity),
                    _contact(f"{identity}.{ch}_readout_stack", rim.identity, lcd.identity),
                    _contact(f"{identity}.{ch}_readout_cover", lcd.identity, glass.identity)]
        # ---- the knobs: waveform switch, coarse, fine
        ky = ry - READOUT_HALF[1] - READOUT_GAP - lab.SCALE_RING[1]
        knobs = (
            ("wave", "WAVE", {"control_positions": list(WAVES), "control_sweep_deg": WAVE_SWEEP_DEG,
                              "setting": wave}, -0.5 * WAVE_SWEEP_DEG),
            ("coarse", "COARSE", {"control_step": 1.0, "control_carry": "fine", "setting": freq}, 0.0),
            ("fine", "FINE", {"control_step": 0.01, "control_carry": "coarse", "setting": freq}, 0.0))
        for c, (role, label, extra, angle) in enumerate(knobs):
            x = x0 + (c - 1) * CELL_PITCH
            parts, lines = lab.knob(identity, f"{ch}_{role}", x, ky, FACE_Z, {
                "control_role": f"{ch}_{role}", "control_label": f"{name} {label}",
                "label_region": label_region(x, ky, lab.SCALE_RING[1]), **extra},
                angle_deg=angle)
            m.parts += parts
            m.lines += [*lines, _contact(f"{identity}.{ch}_fascia_holds_{role}", fascia.identity,
                                         parts[0].identity)]
        # ---- the output: a BNC jack, bottom right of the channel
        jy = FRONT_Y - FASCIA_HALF[1] + FASCIA_INSET + 2 * LABEL_HALF[1] + LABEL_GAP + JACK_RADIUS
        jx = x0 + CELL_PITCH
        jack = MachinePart(
            f"{identity}.{ch}_output", "structural-member", (jx, jy, FACE_Z + 0.006),
            (JACK_RADIUS, JACK_RADIUS, 0.006), mass_kg=_drum_mass(JACK_RADIUS, 0.012, 7850.0),
            material="steel-plate", part_role="signal-output",
            attributes={"shape": "drum", "drum_axis": list(AXIS), "drum_radius_m": JACK_RADIUS,
                        "drum_length_m": 0.012, "output_of": ch, "control_label": f"{name} OUTPUT",
                        "label_region": label_region(jx, jy, JACK_RADIUS)})
        for n_, (contact, role) in enumerate((("tip", "signal out"), ("sleeve", "signal ground"))):
            jack.ports.append(PartPort(
                f"{jack.identity}.{contact}", jack.identity, "signal-contact",
                np.asarray((jx + 0.001 * n_, jy, FACE_Z + 0.012)), np.asarray(AXIS, np.float64),
                0.0002, False, fluid="signal", role=role))
        m.parts.append(jack)
        m.lines.append(_contact(f"{identity}.{ch}_fascia_holds_output", fascia.identity, jack.identity))
    for part in m.parts[1:]:
        if part.identity.endswith(("_fascia", "_bevel")) or part.attributes.get("hull"):
            m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                    case.identity, part.identity))
    return m


TONE_GENERATOR_PARTS = {"tone-generator": tone_generator}
