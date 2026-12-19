"""The beat pattern machine: a 3U drum machine's trigger brain, eight tracks of sixteen steps, clocked by the master
clock, and an automation driver beside the step sequencer.

Its front: on the left, DIV, LENGTH and CLOCK IN; GRACE, ECHO and RESET IN; DECAY (the echo's height). Then each
track's row: a LEVEL and a PROB mini knob and its sixteen lit step buttons in groups of four (latched in: the step
strikes; lit: the step playing). Its back: the eight TRIG outputs in a group of BNCs, the DE-9 automation out and,
for each of its two lanes, the track and the channel on recessed DIP switches.

Its law is beat_law.
"""
import automation
import beat_law as bl
import connector_bin as cbin
import connector_grid
import flash_parts
import lab_instrument as lab
import led_parts
import panel_adjusters as adjusters
import synth_rack_parts as synth
import tone_generator_parts as tone
from automation import SONY_9PIN
from light_table_parts import _contact
from sequencer_parts import CHANNELS, PITCH, _cont, _sw

AXIS = (0.0, 0.0, 1.0)
ROW_PITCH = 0.0118
COL_PITCH = 0.0132
GROUP_GAP = 0.004
DIVS = {4: 0, 8: 1, 16: 2, 32: 3}
TRACK_COLOURS = ("red", "red", "amber", "amber", "green", "blue", "blue", "green")


def beat_pattern(*, pattern=None, levels=None, probs=None, div=16, length=16, grace=0.0, echo=0.0, decay=0.5,
                 lane_tracks=(1, 2), lane_channels=(0, 0), rack=True):
    """`pattern` {track 1..8: steps 0..15 struck}; `levels`, `probs` eight values 0..1; `div` 4, 8, 16 or 32;
    `grace`, `echo` the improv probabilities, `decay` the echo's height; `lane_tracks` the track (1..8) and
    `lane_channels` the channel (0 off) of each automation lane."""
    identity = "beat-pattern"
    pattern = dict(bl.DEFAULT_PATTERN if pattern is None else pattern)
    levels = list(levels or [0.8] * bl.TRACKS)
    probs = list(probs or [1.0] * bl.TRACKS)
    params = {"div": float(DIVS[div]), "length": float(length - 1), "p_grace": float(grace),
              "p_echo": float(echo), "echo_decay": float(decay),
              **{f"track_{t}_level": float(levels[t - 1]) for t in range(1, bl.TRACKS + 1)},
              **{f"track_{t}_prob": float(probs[t - 1]) for t in range(1, bl.TRACKS + 1)},
              **{f"track_{t}_step_{k + 1}": 1.0 if k in pattern.get(t, ()) else 0.0
                 for t in range(1, bl.TRACKS + 1) for k in range(bl.STEPS)},
              **{f"lane_{k + 1}_track_setting": float(lane_tracks[k] - 1) for k in range(bl.LANES)},
              **{f"lane_{k + 1}_channel_setting": float(lane_channels[k]) for k in range(bl.LANES)}}
    law = {"module": "beat_law", "stages": ["pattern", "triggers"], "rows": "sample", "parameters": params}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Beat pattern",
        "Eight tracks of sixteen trigger steps on the master clock, each with its level and probability, grace "
        "and echo ornaments after spectral-analyzer's improv engine; its lanes drive any machine's controls.",
        units=3, depth=0.14, law=law, rated_w=6.0, rack=rack)
    host.attributes = {**getattr(host, "attributes", {}), "automation_controller": {
        "protocol": "Sony 9-pin RS-422 (controller)", "lanes": bl.LANES, "channels": CHANNELS}}
    panel = host.parts[0].identity
    label_dy = lab.SCALE_RING[1] + tone.LABEL_GAP + tone.LABEL_HALF[1]

    def hold(parts, lines, name):
        host.parts.extend(parts)
        host.lines.extend([*lines, _contact(f"{identity}.panel_holds_{name}", panel, parts[0].identity)])

    def knob(name, text, extra, angle, x, y):
        kp, kl = lab.knob(identity, name, x, y, face, {
            "control_role": name, "control_label": text, "label_region": synth._label(x, y - label_dy, face),
            **extra}, angle_deg=angle)
        hold(kp, kl, name)

    # the settings: three columns, a jack under the first two
    left = cx - synth.PANEL_ROOM_HALF_WIDTH + 0.030
    cols = [[_sw("div", "DIV", ["1/4", "1/8", "1/16", "1/32"], DIVS[div], 120.0),
             _sw("length", "LENGTH", [str(k) for k in range(1, bl.STEPS + 1)], length - 1, 300.0)],
            [_cont("p_grace", "GRACE", 0.0, 1.0, grace), _cont("p_echo", "ECHO", 0.0, 1.0, echo)],
            [_cont("echo_decay", "DECAY", 0.0, 1.0, decay)]]
    for c, col in enumerate(cols):
        for r, item in enumerate(col):
            knob(*item, left + c * PITCH, cy + 0.040 - r * 0.040)
    for c, (name, text) in enumerate((("clock_in", "CLOCK IN"), ("reset_in", "RESET IN"))):
        host.parts.append(lab.bnc_jack(identity, name, left + c * PITCH, cy - 0.044, face, AXIS, label=text,
                                       carries=name, flow="in"))

    # the tracks: LEVEL and PROB mini knobs, then sixteen lit steps in groups of four
    kx = left + 3 * PITCH
    sx = kx + 2 * COL_PITCH + 0.006
    top = cy + 0.5 * (bl.TRACKS - 1) * ROW_PITCH - 0.004
    for t in range(1, bl.TRACKS + 1):
        y = top - (t - 1) * ROW_PITCH
        for j, (what, text, value) in enumerate((("level", "LEVEL", levels[t - 1]), ("prob", "PROB", probs[t - 1]))):
            name = f"track_{t}_{what}"
            parts = flash_parts.mini_knob(identity, name, kx + j * COL_PITCH, y, face, label=f"{text} {t}",
                                          value=float(value), span=(0.0, 1.0))
            # only the top row is titled (over its knob); the rows under it share the title
            if t == 1:
                parts[0].attributes["label_region"] = synth._label(kx + j * COL_PITCH, y + 0.0095, face)
            else:
                parts[0].attributes.pop("label_region")
            hold(parts, [], name)
        for k in range(bl.STEPS):
            x = sx + k * COL_PITCH + (k // 4) * GROUP_GAP
            name = f"track_{t}_step_{k + 1}"
            bp, blines = led_parts.rgb_step_button(identity, name, x, y, face,
                                              {"control_role": name, "control_label": f"{bl.NAMES[t - 1]} {k + 1}",
                                               "law_column": name, "control_positions": ["off", "on"],
                                               "latching": True, "latched": k in pattern.get(t, ())},
                                              track=t, step=k, colour=TRACK_COLOURS[t - 1])
            hold(bp, blines, name)
    right = sx + (bl.STEPS - 1) * COL_PITCH + 3 * GROUP_GAP + led_parts.LIT_CAP_HALF[0]
    if right > cx + synth.PANEL_ROOM_HALF_WIDTH - 0.004:
        raise ValueError(f"{identity}: its steps run {1000 * (right - cx - synth.PANEL_ROOM_HALF_WIDTH):.1f} mm "
                         "past the panel's room")

    # the back: the triggers in one group, then the automation out and each lane's track and channel
    host.parts += connector_grid.rear_grid(host, identity, [
        (f"trig_{t}_out", f"TRIG {t}", f"trig_{t}_out", "out", "TRIGGERS") for t in range(1, bl.TRACKS + 1)])
    back = automation._back(host)
    spot = automation._free_spot(host, back)
    if spot is None:
        raise ValueError("no room on the beat machine's back for its automation port")
    px, py, bz = spot
    port = cbin.dsub(f"{identity}.automation_out", (px, py, bz), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="E",
                     gender="male", mount="panel", pinout=SONY_9PIN)
    head = port[0]
    head.part_role = "automation-port"
    head.attributes.update({**automation._port_attributes(CHANNELS, "out"),
                            "protocol": "Sony 9-pin RS-422 (controller)", "control_label": "AUTOMATION OUT"})
    host.parts += port
    host.lines.append(_contact(f"{identity}.back_holds_automation_out", back.identity, head.identity))
    for k in range(bl.LANES):
        lane = "AB"[k]
        track_bits = [((lane_tracks[k] - 1) >> b) & 1 for b in range(3)]
        chan_bits = [(int(lane_channels[k]) >> b) & 1 for b in range(6)]
        host.parts += adjusters.recessed_dip(f"{identity}.lane_{k + 1}_track", (px + 0.010 + k * 0.026, py - 0.030, bz),
                                             column=f"lane_{k + 1}_track_setting", label=f"LANE {lane} TRK",
                                             bits=track_bits)
        host.parts += adjusters.recessed_dip(f"{identity}.lane_{k + 1}_channel", (px + 0.010 + k * 0.026, py - 0.056, bz),
                                             column=f"lane_{k + 1}_channel_setting", label=f"LANE {lane} CH",
                                             bits=chan_bits)
    return host


BEAT_PARTS = {"beat-pattern": beat_pattern}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("beat", BEAT_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
