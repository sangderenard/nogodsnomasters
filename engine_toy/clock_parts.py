"""The master clock: a 1U unit every other rhythm machine locks to.

Its front, left to right: the TEMPO readout (an LCD like the tone generator's, in BPM), then TEMPO, METER (2 .. 9
beats), SWING, POCKET, RUBATO (its shape) and AMOUNT, a lit RUN button (latched, green while running), RESET
(momentary), the BEAT and BAR lamps, and three BNC outputs: CLOCK, BEAT, BAR. Its back carries the distribution: four
more CLOCK outputs and BEAT, BAR, RUN and RESET, grouped on the connector grid.

Its law is clock_law: rhythm_tree.WarpCurve's warp of a straight bar position, and the pulses from it.
"""
import clock_law
import connector_bin as cbin  # noqa: F401  (the back's BNCs come through connector_grid)
import connector_grid
import lab_instrument as lab
import lcd_digits
import led_parts
import synth_rack_parts as synth
import tone_generator_parts as tone
from light_table_parts import _contact
from machines import MachinePart

AXIS = (0.0, 0.0, 1.0)
KNOB_PITCH = 0.030
METER_POSITIONS = [str(b) for b in clock_law.METERS]
SHAPE_POSITIONS = [x.upper() for x in clock_law.RUBATO_SHAPES]


def _tempo_glyphs(bpm):
    """The LCD's seven slots (five whole, two decimal), leading zeros blank: 120.00 is '  12000'."""
    text = f"{bpm:08.2f}".replace(".", "")
    whole = text[:5].lstrip("0").rjust(5)
    return whole + text[5:]


def master_clock(*, tempo=120.0, meter=4, swing=0.0, pocket=0.0, rubato="off", amount=0.0, running=True,
                 rack=True):
    identity = "master-clock"
    shape = clock_law.RUBATO_SHAPES.index(rubato)
    law = {"module": "clock_law", "stages": ["clock"], "rows": "sample",
           "parameters": {"tempo_bpm": float(tempo), "meter": float(clock_law.METERS.index(meter)),
                          "swing": float(swing), "pocket": float(pocket), "rubato_shape": float(shape),
                          "rubato_amount": float(amount), "run": 1.0 if running else 0.0}}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Master clock",
        "The rack's tempo: a straight bar warped by swing, pocket and rubato (rhythm_tree's warp), "
        "out as 24 PPQN clock, beat and bar gates, run and reset.",
        units=1, depth=0.12, law=law, rated_w=5.0, rack=rack)
    panel = host.parts[0].identity
    knob_y = cy + 0.0045
    label_y = knob_y - lab.SCALE_RING[1] - tone.LABEL_GAP - tone.LABEL_HALF[1]

    # the TEMPO readout
    rx = cx - 0.168
    half = tone.READOUT_HALF
    lcd = MachinePart(f"{identity}.readout", "structural-member", (rx, cy, face + 0.0005), (*half, 0.0005),
                      mass_kg=0.004, material="lcd-reflector", part_role="readout",
                      attributes={"readout": {"setting": "tempo_bpm", "law_column": "tempo_bpm",
                                              "integer_digits": 5, "decimal_digits": 2, "unit": "BPM",
                                              "label": "TEMPO"}})
    glass = MachinePart(f"{identity}.readout_glass", "structural-member", (rx, cy, face + 0.0020),
                        (*half, 0.00035), mass_kg=0.003, material="crt-glass", part_role="structure")
    rim_half = [half[0] + tone.BEZEL, half[1] + tone.BEZEL]
    rim = MachinePart(f"{identity}.readout_bezel", "structural-member", (rx, cy, face), (*rim_half, 0.002),
                      mass_kg=0.003, material="black_matte_paint", part_role="structure",
                      attributes={"shape": "rounded-loft", "loft_normal": list(AXIS), "loft_u": [1.0, 0.0, 0.0],
                                  "loft_half_m": rim_half, "loft_radius_m": 0.002,
                                  "loft_profile_m": [[0.0, 0.0], [0.001, 0.002], [0.003, 0.002]]})
    digits = lcd_digits.digit_parts(identity, rx, cy, face, _tempo_glyphs(tempo))
    host.parts += [lcd, glass, rim, *digits]
    host.lines += [_contact(f"{identity}.readout_holds_{p.identity.rsplit('.', 1)[1]}", lcd.identity, p.identity)
                   for p in digits]
    host.lines += [_contact(f"{identity}.panel_holds_readout", panel, rim.identity),
                   _contact(f"{identity}.readout_stack", rim.identity, lcd.identity),
                   _contact(f"{identity}.readout_cover", lcd.identity, glass.identity)]

    # the knobs
    lo, hi = clock_law.TEMPO_RANGE
    knobs = [("tempo_bpm", "TEMPO", {"law_column": "tempo_bpm", "control_step": 1.0, "control_range": [lo, hi]},
              -135.0 + 270.0 * (tempo - lo) / (hi - lo)),
             synth._switch("meter", "METER", METER_POSITIONS, 210.0),
             ("swing", "SWING", {"law_column": "swing", "control_step": 0.01, "control_range": [0.0, 0.5]},
              -135.0 + 270.0 * swing / 0.5),
             ("pocket", "POCKET", {"law_column": "pocket", "control_step": 0.01, "control_range": [-0.25, 0.25]},
              270.0 * pocket / 0.5),
             synth._switch("rubato_shape", "RUBATO", SHAPE_POSITIONS, 120.0),
             ("rubato_amount", "AMOUNT", {"law_column": "rubato_amount", "control_step": 0.01,
                                          "control_range": [0.0, 0.95]}, -135.0 + 270.0 * amount / 0.95)]
    x = rx + rim_half[0] + 0.006 + 0.5 * KNOB_PITCH
    for k, (name, text, extra, angle) in enumerate(knobs):
        if name == "meter":
            angle += extra["control_sweep_deg"] * clock_law.METERS.index(meter) / (len(clock_law.METERS) - 1)
        if name == "rubato_shape":
            angle += extra["control_sweep_deg"] * shape / (len(clock_law.RUBATO_SHAPES) - 1)
        kp, kl = lab.knob(identity, name, x, knob_y, face, {
            "control_role": name, "control_label": text, "label_region": synth._label(x, label_y, face), **extra},
            angle_deg=angle)
        host.parts += kp
        host.lines += [*kl, _contact(f"{identity}.panel_holds_{name}", panel, kp[0].identity)]
        x += KNOB_PITCH

    # RUN (lit, latched) and RESET (momentary)
    x += 0.004
    rp, rl = led_parts.lit_button(identity, "run", x, knob_y, face, "green",
                                  {"control_role": "run", "control_label": "RUN", "law_column": "run",
                                   "control_positions": ["stop", "run"], "latching": True,
                                   "label_region": synth._label(x, label_y, face)},
                                  {"column": "run_out", "threshold": 2.5})
    host.parts += rp
    host.lines += [*rl, _contact(f"{identity}.panel_holds_run", panel, rp[0].identity)]
    x += 0.022
    reset = lab.push_button(identity, "reset", x, knob_y, face,
                            {"control_role": "reset", "control_label": "RESET", "law_column": "reset",
                             "control_positions": ["out", "in"], "momentary": True,
                             "label_region": synth._label(x, label_y, face)})
    host.parts.append(reset)
    host.lines.append(_contact(f"{identity}.panel_holds_reset", panel, reset.identity))

    # the BEAT and BAR lamps, one over the other
    x += 0.018
    for name, colour, column, dy in (("beat", "green", "beat_out", 0.006), ("bar", "red", "bar_out", -0.006)):
        lamp = led_parts.led(identity, name, x, knob_y + dy, face, colour, {"column": column, "threshold": 2.5},
                             label=name.upper())
        host.parts.append(lamp)
        host.lines.append(_contact(f"{identity}.panel_holds_{name}_lamp", panel, lamp.identity))

    # the front outputs
    x += 0.020
    for name, text, column in (("clock_out", "CLOCK", "clock_out"), ("beat_out", "BEAT", "beat_out"),
                               ("bar_out", "BAR", "bar_out")):
        host.parts.append(lab.bnc_jack(identity, name, x, knob_y, face, AXIS, label=text, carries=column,
                                       flow="out"))
        x += 0.022
    if x - 0.011 > cx + synth.PANEL_ROOM_HALF_WIDTH - 0.004:
        raise ValueError(f"{identity}: its front runs {1000 * (x - cx):.1f} mm past the centre; no room")

    # the back: the clock's distribution
    rear = [*((f"clock_{k}", f"CLOCK {k}", "clock_out", "out", "CLOCK") for k in range(1, 5)),
            ("beat_rear", "BEAT", "beat_out", "out", "GATES"), ("bar_rear", "BAR", "bar_out", "out", "GATES"),
            ("run_rear", "RUN", "run_out", "out", "TRANSPORT"), ("reset_rear", "RESET", "reset_out", "out",
                                                                  "TRANSPORT")]
    host.parts += connector_grid.rear_grid(host, identity, rear)
    return host


CLOCK_PARTS = {"master-clock": master_clock}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("clock", CLOCK_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
