"""The step sequencer: a 3U unit, sixteen steps of pitch and gate, clocked by the master clock, and an automation
driver: its two lanes go down a DE-9 (controller side) to any machine's automation port.

Its front: on the left, CLOCK IN and RESET IN, PITCH OUT and GATE OUT, and two rows of settings: ROOT, SCALE,
OCTAVES, LENGTH, DIV; GATE (the gate's length), DOUBLE-BACK, SUBVERT, CHROMATIC, MODAL (spectral-analyzer's
SequenceProbabilities). On the right, the steps in two rows of eight: each a PITCH knob over a lit gate button
(latched in: the step sounds; lit: the step playing). Its back: the DE-9 automation out and each lane's channel on a recessed DIP switch.

Its law is sequencer_law.
"""
import automation
import panel_adjusters as adjusters
import connector_bin as cbin
import lab_instrument as lab
import led_parts
import sequencer_law as sl
import synth_rack_parts as synth
import tone_generator_parts as tone
from automation import SONY_9PIN
from light_table_parts import _contact

AXIS = (0.0, 0.0, 1.0)
PITCH = 0.030
STEP_PITCH = 0.031
LANES = 2
CHANNELS = 32
CHANNEL_POSITIONS = ["OFF"] + [str(k) for k in range(1, CHANNELS + 1)]


def _cont(name, text, lo, hi, value, step=0.01):
    return (name, text, {"law_column": name, "control_step": step, "control_range": [lo, hi]},
            -135.0 + 270.0 * (value - lo) / (hi - lo))


def _sw(name, text, positions, value, sweep=270.0):
    n, t, extra, angle = synth._switch(name, text, positions, sweep)
    return n, t, extra, angle + sweep * value / max(len(positions) - 1, 1)


def step_sequencer(*, pitches=None, gates=None, root=0, scale="aeolian", octaves=2, length=16, div=16,
                   gate_length=0.5, probabilities=(0.0, 0.0, 0.0, 0.0), lane_channels=(0, 0), base_octave=2, rack=True):
    """`pitches` sixteen knob travels 0..1; `gates` sixteen booleans; `div` 4, 8, 16 or 32 (the step's note);
    `probabilities` (double-back, subversion, chromatic, modal); `lane_channels` each lane's CH (0 off)."""
    identity = "step-sequencer"
    pitches = list(pitches or [0.5] * sl.STEPS)
    gates = list(gates or [True] * sl.STEPS)
    div_index = {4: 0, 8: 1, 16: 2, 32: 3}[div]
    params = {"base_octave": float(base_octave), "root": float(root), "scale": float(sl.SCALES.index(scale)), "octaves": float(octaves - 1),
              "length": float(length - 1), "div": float(div_index), "gate_length": float(gate_length),
              "p_double_back": probabilities[0], "p_subversion": probabilities[1],
              "p_chromatic": probabilities[2], "p_modal": probabilities[3],
              **{f"lane_{k + 1}_channel_setting": float(lane_channels[k]) for k in range(LANES)},
              **{f"step_{k + 1}_pitch": float(pitches[k]) for k in range(sl.STEPS)},
              **{f"step_{k + 1}_gate": 1.0 if gates[k] else 0.0 for k in range(sl.STEPS)}}
    law = {"module": "sequencer_law", "stages": ["sequence", "voice"], "rows": "sample", "parameters": params}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Step sequencer",
        "Sixteen steps of pitch and gate on the master clock, with spectral-analyzer's sequence probabilities; "
        "its two automation lanes drive any machine's controls.",
        units=3, depth=0.14, law=law, rated_w=6.0, rack=rack)
    host.attributes = {**getattr(host, "attributes", {}), "automation_controller": {
        "protocol": "Sony 9-pin RS-422 (controller)", "lanes": LANES, "channels": CHANNELS}}
    panel = host.parts[0].identity
    label_dy = lab.SCALE_RING[1] + tone.LABEL_GAP + tone.LABEL_HALF[1]

    def knob(name, text, extra, angle, x, y):
        kp, kl = lab.knob(identity, name, x, y, face, {
            "control_role": name, "control_label": text, "label_region": synth._label(x, y - label_dy, face),
            **extra}, angle_deg=angle)
        host.parts.extend(kp)
        host.lines.extend([*kl, _contact(f"{identity}.panel_holds_{name}", panel, kp[0].identity)])

    # the settings, two rows of five, and the jacks under them
    left = cx - synth.PANEL_ROOM_HALF_WIDTH + 0.030
    rows = [[_sw("root", "ROOT", list(sl.NOTES), root, 330.0),
             _sw("scale", "SCALE", [x.replace("_", " ").upper() for x in sl.SCALES], sl.SCALES.index(scale), 300.0),
             _sw("octaves", "OCTAVES", ["1", "2", "3"], octaves - 1, 90.0),
             _sw("length", "LENGTH", [str(k) for k in range(1, sl.STEPS + 1)], length - 1, 300.0),
             _sw("div", "DIV", ["1/4", "1/8", "1/16", "1/32"], div_index, 120.0),
             _sw("base_octave", "OCTAVE", [f"C{k}" for k in range(8)], base_octave, 210.0)],
            [_cont("gate_length", "GATE", 0.05, 1.0, gate_length),
             _cont("p_double_back", "DOUBLE-BACK", 0.0, 1.0, probabilities[0]),
             _cont("p_subversion", "SUBVERT", 0.0, 1.0, probabilities[1]),
             _cont("p_chromatic", "CHROMATIC", 0.0, 1.0, probabilities[2]),
             _cont("p_modal", "MODAL", 0.0, 1.0, probabilities[3])]]
    for r, row in enumerate(rows):
        y = cy + 0.040 - r * 0.040
        for k, item in enumerate(row):
            knob(*item, left + k * PITCH, y)
    jack_y = cy - 0.044
    for k, (name, text, column, flow) in enumerate((("clock_in", "CLOCK IN", "clock_in", "in"),
                                                   ("reset_in", "RESET IN", "reset_in", "in"),
                                                   ("pitch_out", "PITCH", "pitch_out", "out"),
                                                   ("gate_out", "GATE", "gate_out", "out"))):
        host.parts.append(lab.bnc_jack(identity, name, left + k * PITCH + (0.008 if k > 1 else 0.0), jack_y, face,
                                       AXIS, label=text, carries=column, flow=flow))

    # the steps: two rows of eight, a PITCH knob over its lit gate button
    x0 = left + 5 * PITCH + 0.012
    for k in range(sl.STEPS):
        col, row = k % 8, k // 8
        x = x0 + (col + 0.5) * STEP_PITCH
        y = cy + 0.040 - row * 0.058
        knob(f"step_{k + 1}_pitch", f"{k + 1}", {"law_column": f"step_{k + 1}_pitch", "control_step": 0.01,
                                                 "control_range": [0.0, 1.0]},
             -135.0 + 270.0 * pitches[k], x, y)
        by = y - label_dy - tone.LABEL_HALF[1] - 0.008
        bp, bl = led_parts.lit_button(identity, f"step_{k + 1}_gate", x, by, face, "amber",
                                      {"control_role": f"step_{k + 1}_gate", "control_label": f"GATE {k + 1}",
                                       "law_column": f"step_{k + 1}_gate", "control_positions": ["off", "on"],
                                       "latching": True, "latched": bool(gates[k])},
                                      {"column": "played", "threshold": k - 0.5, "below": k + 0.5})
        host.parts.extend(bp)
        host.lines.extend([*bl, _contact(f"{identity}.panel_holds_step_{k + 1}_gate", panel, bp[0].identity)])
    right = x0 + 8 * STEP_PITCH
    if right > cx + synth.PANEL_ROOM_HALF_WIDTH - 0.004:
        raise ValueError(f"{identity}: its steps run {1000 * (right - cx - synth.PANEL_ROOM_HALF_WIDTH):.1f} mm "
                         "past the panel's room")

    # the back: the automation out (controller side) and each lane's CH switch
    back = automation._back(host)
    spot = automation._free_spot(host, back)
    if spot is None:
        raise ValueError("no room on the sequencer's back for its automation port")
    px, py, bz = spot
    port = cbin.dsub(f"{identity}.automation_out", (px, py, bz), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="E",
                     gender="male", mount="panel", pinout=SONY_9PIN)
    head = port[0]
    head.part_role = "automation-port"
    head.attributes.update({**automation._port_attributes(CHANNELS, "out"),
                            "protocol": "Sony 9-pin RS-422 (controller)", "control_label": "AUTOMATION OUT"})
    host.parts += port
    host.lines.append(_contact(f"{identity}.back_holds_automation_out", back.identity, head.identity))
    for k in range(LANES):                # each lane's channel on a recessed DIP switch (binary, 0 off)
        bits = [(int(lane_channels[k]) >> b) & 1 for b in range(6)]
        host.parts += adjusters.recessed_dip(f"{identity}.lane_{k + 1}_channel", (px + 0.010 + k * 0.026, py - 0.030, bz),
                                             column=f"lane_{k + 1}_channel_setting",
                                             label=f"LANE {'AB'[k]} CH", bits=bits)
    return host


SEQUENCER_PARTS = {"step-sequencer": step_sequencer}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("sequencer", SEQUENCER_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
