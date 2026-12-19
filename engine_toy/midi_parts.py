"""The MIDI interface: a 1U unit between MIDI gear and the rack's voltages.

Its front: CHANNEL (OMNI, 1 .. 16), CC (which controller drives CC OUT and the automation lane), BEND (its range)
and GLIDE; MIDI and CLOCK lamps; CLOCK IN, and PITCH, GATE, VELOCITY, BEND, CC, CLOCK OUT and RUN out.
Its back: MIDI IN, OUT and THRU on 5-pin DIN board jacks, two DB-25s of CVs (VOICES: eight polyphonic voices'
pitch, gate and velocity; CONTROLS: twenty controllers, bend, pressure, clock and run; cv_override's pinout, so a
snake takes them to the CV patch plate), the DE-9 automation out and the lane's CH switch.

What runs it: the card's MCU (midi_card.interface_chip, a Python chip in a socket, one call a byte slot) parses
the input, keeps the held keys, sends a MIDI clock byte on each CLOCK IN edge, and writes DAC counts; midi_law
turns the counts into the front's voltages. CLOCK OUT is 24 PPQN, the master clock's own rate, so a MIDI
sequencer can drive the rack's step sequencer, beat machine and arpeggiator directly, and CLOCK IN sends the
master clock out as MIDI clock the other way.
"""
import automation
import connector_bin as cbin
import lab_instrument as lab
import led_parts
import midi_card as mc
import panel_adjusters as adjusters
import synth_rack_parts as synth
import tone_generator_parts as tone
from automation import SONY_9PIN
from light_table_parts import _contact
from sequencer_parts import CHANNELS, _cont, _sw

AXIS = (0.0, 0.0, 1.0)
KNOB_PITCH = 0.030
JACK_PITCH = 0.021
CHANNEL_NAMES = ["OMNI", *(str(k) for k in range(1, 17))]
CC_NAMES = ["MOD", "BREATH", "VOL", "EXPR", "CUTOFF"]
DIN_PITCH = 0.024
DB25_HALF = (0.5 * 0.05304, 0.5 * 0.01255)


def midi_interface(*, channel=1, cc=1, bend=2, glide=0.0, lane_channel=0, rack=True):
    """`channel` 0 (omni) .. 16; `cc` a controller number in midi_card.CC_NUMBERS; `bend` a range in
    midi_card.BEND_RANGES (semitones); `glide` 0 .. 2 s; `lane_channel` the automation lane's CH (0 off)."""
    identity = "midi-interface"
    cc_i, bend_i = mc.CC_NUMBERS.index(cc), mc.BEND_RANGES.index(bend)
    params = {"channel": float(channel), "cc_select": float(cc_i), "bend_select": float(bend_i),
              "glide": float(glide), "lane_1_channel_setting": float(lane_channel)}
    law = {"module": "midi_law", "stages": ["outputs"], "rows": "sample", "parameters": params,
           "python_chip": {"source": "midi_card:interface_chip", "rate_hz": mc.SLOT_HZ,
                           "settings": ["channel", "cc_select", "bend_select"],
                           "ins": ["midi_in", "clock_in"], "state": {"state": mc.STATE},
                           "outs": ["pitch_code", "gate_code", "velocity_code", "bend_code", "cc_code",
                                    "clock_code", "run_code", "voices", "controls", "midi_out", "midi_thru"],
                           "work": "the MCU: parse the IN loop's bytes, hold the keys, assign the voices, "
                                   "write the DACs"},
           "nodus_row": {"row": "midi_card.cv_dac_row", "batch": mc.PORT_LINES,
                         "request": "midi_card.row_request('cv_dac_row')",
                         "work": "the VOICES and CONTROLS ports' 48 DAC counts to volts, a lane a line"}}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "MIDI interface",
        "MIDI to voltages and back: a channel's notes as 1 V an octave pitch, gate and velocity, its pitch bend "
        "and one controller as voltages and an automation lane, MIDI clock as the rack's 24 PPQN clock, and "
        "the master clock sent out as MIDI clock.",
        units=1, depth=0.14, law=law, rated_w=3.0, rack=rack)
    host.attributes = {**getattr(host, "attributes", {}), "automation_controller": {
        "protocol": "Sony 9-pin RS-422 (controller)", "lanes": 1, "channels": CHANNELS}}
    panel = host.parts[0].identity
    knob_y = cy + 0.0045
    label_y = knob_y - lab.SCALE_RING[1] - tone.LABEL_GAP - tone.LABEL_HALF[1]

    knobs = [_sw("channel", "CHANNEL", CHANNEL_NAMES, channel, 320.0),
             _sw("cc_select", "CC", CC_NAMES, cc_i, 120.0),
             _sw("bend_select", "BEND", [str(b) for b in mc.BEND_RANGES], bend_i, 90.0),
             _cont("glide", "GLIDE", 0.0, 2.0, glide)]
    x = cx - synth.PANEL_ROOM_HALF_WIDTH + 0.022
    for name, text, extra, angle in knobs:
        kp, kl = lab.knob(identity, name, x, knob_y, face, {
            "control_role": name, "control_label": text, "label_region": synth._label(x, label_y, face), **extra},
            angle_deg=angle)
        host.parts += kp
        host.lines += [*kl, _contact(f"{identity}.panel_holds_{name}", panel, kp[0].identity)]
        x += KNOB_PITCH

    # MIDI lamp: lit while a key is held on the channel; CLOCK lamp: each clock pulse out
    for name, text, colour, column in (("midi", "MIDI", "green", "gate_out"),
                                       ("clock", "CLOCK", "amber", "clock_out")):
        lamp = led_parts.led(identity, name, x, knob_y, face, colour,
                             {"column": column, "threshold": 2.5, "below": 1e9}, label=text)
        host.parts.append(lamp)
        host.lines.append(_contact(f"{identity}.panel_holds_{name}_lamp", panel, lamp.identity))
        x += 0.014
    x += 0.008

    for name, text, column, flow in (("clock_in", "CLOCK IN", "clock_in", "in"),
                                     ("pitch_out", "PITCH", "pitch_out", "out"),
                                     ("gate_out", "GATE", "gate_out", "out"),
                                     ("velocity_out", "VELOCITY", "velocity_out", "out"),
                                     ("bend_out", "BEND", "bend_out", "out"),
                                     ("cc_out", "CC", "cc_out", "out"),
                                     ("clock_out", "CLOCK OUT", "clock_out", "out"),
                                     ("run_out", "RUN", "run_out", "out")):
        host.parts.append(lab.bnc_jack(identity, name, x, knob_y, face, AXIS, label=text, carries=column,
                                       flow=flow))
        x += JACK_PITCH
    if x - JACK_PITCH + 0.008 > cx + synth.PANEL_ROOM_HALF_WIDTH - 0.004:
        raise ValueError(f"{identity}: its front runs {1000 * (x - cx):.1f} mm past the centre; no room")

    # the back: MIDI IN, OUT, THRU on board jacks through the back panel, then the automation out and its CH
    back = automation._back(host)
    spot = automation._free_spot(host, back)
    if spot is None:
        raise ValueError("no room on the MIDI interface's back for its ports")
    px, py, bz = spot
    for k, (name, text, carries, flow) in enumerate((("midi_in", "MIDI IN", "midi_in", "in"),
                                                     ("midi_out", "MIDI OUT", "midi_out", "out"),
                                                     ("midi_thru", "MIDI THRU", "midi_thru", "out"))):
        jack = cbin.din5_pcb_jack(f"{identity}.{name}", (px + k * DIN_PITCH, py, bz),
                                  (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))
        head = jack[0]
        head.part_role = "midi-port"
        head.attributes.update({"carries": carries, "flow": flow, "control_label": text,
                                "connector": "DIN-5", "protocol": "MIDI 1.0 current loop, 31 250 baud",
                                "pinout": dict(cbin.MIDI_PINOUT)})
        host.parts += jack
        host.lines.append(_contact(f"{identity}.back_holds_{name}", back.identity, head.identity))
    port = cbin.dsub(f"{identity}.automation_out", (px + 3 * DIN_PITCH + 0.010, py, bz), (0.0, 0.0, -1.0),
                     (0.0, 1.0, 0.0), shell="E", gender="male", mount="panel", pinout=SONY_9PIN)
    head = port[0]
    head.part_role = "automation-port"
    head.attributes.update({**automation._port_attributes(CHANNELS, "out"),
                            "protocol": "Sony 9-pin RS-422 (controller)", "control_label": "AUTOMATION OUT"})
    host.parts += port
    host.lines.append(_contact(f"{identity}.back_holds_automation_out", back.identity, head.identity))
    import cv_override
    for name, label, lines in (("cv_voices", "VOICES", [f"V{k + 1} {f}" for k in range(mc.VOICES)
                                                        for f in ("PITCH", "GATE", "VEL")]),
                               ("cv_controls", "CONTROLS", list(mc.CONTROL_LINES))):
        at = automation._free_spot(host, back, half=DB25_HALF)
        if at is None:
            raise ValueError(f"{identity}: no room on the back for {label}")
        parts = cv_override.port(f"{identity}.{name}", at, controls=lines, label=label)
        parts[0].attributes.update({"flow": "out", "part_role_note": "CV out (cv_override's pinout)",
                                    "protocol": "CV out: 0 .. 10 V; pitch 1 V an octave from C1, gates 10 V"})
        for k in ("unplugged_v", "pull_ohm", "sense_below_v"):
            parts[0].attributes.pop(k, None)
        host.parts += parts
        host.lines.append(_contact(f"{identity}.back_holds_{name}", back.identity, parts[0].identity))
    bits = [(int(lane_channel) >> b) & 1 for b in range(6)]
    host.parts += adjusters.recessed_dip(f"{identity}.lane_1_channel", (px + 3 * DIN_PITCH + 0.052, py - 0.004, bz),
                                         column="lane_1_channel_setting", label="LANE CH", bits=bits)
    return host


MIDI_PARTS = {"midi-interface": midi_interface}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("midi", MIDI_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
