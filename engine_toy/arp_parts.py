"""The arpeggiator: a 1U unit playing spectral-analyzer's ArpeggioRule off the master clock, and the third
automation driver beside the step sequencer and the beat pattern machine.

Its front: ROOT, SCALE, PATTERN, OCTAVES, ACCENT, DIV and LEGATO; eight step lamps (the step playing); CLOCK IN,
RESET IN and ROOT IN (1 V an octave: the step sequencer's PITCH OUT leads the key), PITCH, GATE and VELOCITY out.
Its back: the DE-9 automation out and each lane's channel on a recessed DIP switch.

Its law is arp_law.
"""
import arp_law as al
import automation
import connector_bin as cbin
import lab_instrument as lab
import led_parts
import panel_adjusters as adjusters
import sequencer_law as sl
import synth_rack_parts as synth
import tone_generator_parts as tone
from automation import SONY_9PIN
from light_table_parts import _contact
from sequencer_parts import CHANNELS, _cont, _sw

AXIS = (0.0, 0.0, 1.0)
KNOB_PITCH = 0.029
JACK_PITCH = 0.021
LAMP_PITCH = 0.0055
DIVS = {4: 0, 8: 1, 16: 2, 32: 3}


def arpeggiator(*, root=9, scale="pentatonic_minor", pattern="UP-DOWN", octaves=2, accent="FLAT", div=8,
                legato=0.85, lane_channels=(0, 0), base_octave=4, rack=True):
    """`root` 0..11 (A = 9); `scale` from sequencer_law.SCALES; `pattern` from arp_law.PATTERNS; `accent` from
    arp_law.ACCENTS; `div` 4, 8, 16 or 32; `legato` 0.05..1; `lane_channels` each lane's CH (0 off)."""
    identity = "arpeggiator"
    patterns, accents = list(al.PATTERNS), list(al.ACCENTS)
    params = {"base_octave": float(base_octave), "root": float(root), "scale": float(sl.SCALES.index(scale)), "pattern": float(patterns.index(pattern)),
              "octaves": float(octaves - 1), "accent": float(accents.index(accent)), "div": float(DIVS[div]),
              "legato": float(legato),
              **{f"lane_{k + 1}_channel_setting": float(lane_channels[k]) for k in range(2)}}
    law = {"module": "arp_law", "stages": ["arpeggio", "voice"], "rows": "sample", "parameters": params}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Arpeggiator",
        "spectral-analyzer's ArpeggioRule on the master clock: a pattern of scale degrees over one to three "
        "octaves, its accent curve and legato; ROOT IN lets the step sequencer lead the key.",
        units=1, depth=0.12, law=law, rated_w=4.0, rack=rack)
    host.attributes = {**getattr(host, "attributes", {}), "automation_controller": {
        "protocol": "Sony 9-pin RS-422 (controller)", "lanes": 2, "channels": CHANNELS}}
    panel = host.parts[0].identity
    knob_y = cy + 0.0045
    label_y = knob_y - lab.SCALE_RING[1] - tone.LABEL_GAP - tone.LABEL_HALF[1]

    knobs = [_sw("base_octave", "OCTAVE", [f"C{k}" for k in range(8)], base_octave, 210.0),
             _sw("root", "ROOT", list(sl.NOTES), root, 330.0),
             _sw("scale", "SCALE", [x.replace("_", " ").upper() for x in sl.SCALES], sl.SCALES.index(scale), 300.0),
             _sw("pattern", "PATTERN", patterns, patterns.index(pattern), 150.0),
             _sw("octaves", "OCTAVES", ["1", "2", "3"], octaves - 1, 90.0),
             _sw("accent", "ACCENT", accents, accents.index(accent), 120.0),
             _sw("div", "DIV", ["1/4", "1/8", "1/16", "1/32"], DIVS[div], 120.0),
             _cont("legato", "LEGATO", 0.05, 1.0, legato)]
    x = cx - synth.PANEL_ROOM_HALF_WIDTH + 0.022
    for name, text, extra, angle in knobs:
        kp, kl = lab.knob(identity, name, x, knob_y, face, {
            "control_role": name, "control_label": text, "label_region": synth._label(x, label_y, face), **extra},
            angle_deg=angle)
        host.parts += kp
        host.lines += [*kl, _contact(f"{identity}.panel_holds_{name}", panel, kp[0].identity)]
        x += KNOB_PITCH

    # the eight step lamps, lit on the step playing
    x += 0.002
    for k in range(al.STEPS):
        lamp = led_parts.led(identity, f"step_{k + 1}", x + k * LAMP_PITCH, knob_y, face, "amber",
                             {"column": "played", "threshold": k - 0.5, "below": k + 0.5},
                             label=str(k + 1) if k in (0, al.STEPS - 1) else None)
        host.parts.append(lamp)
        host.lines.append(_contact(f"{identity}.panel_holds_step_{k + 1}_lamp", panel, lamp.identity))
    x += al.STEPS * LAMP_PITCH + 0.012

    for name, text, column, flow in (("clock_in", "CLOCK IN", "clock_in", "in"),
                                     ("reset_in", "RESET IN", "reset_in", "in"),
                                     ("root_in", "ROOT IN", "root_in", "in"),
                                     ("pitch_out", "PITCH", "pitch_out", "out"),
                                     ("gate_out", "GATE", "gate_out", "out"),
                                     ("velocity_out", "VELOCITY", "velocity_out", "out")):
        host.parts.append(lab.bnc_jack(identity, name, x, knob_y, face, AXIS, label=text, carries=column,
                                       flow=flow))
        x += JACK_PITCH
    if x - JACK_PITCH + 0.008 > cx + synth.PANEL_ROOM_HALF_WIDTH - 0.004:
        raise ValueError(f"{identity}: its front runs {1000 * (x - cx):.1f} mm past the centre; no room")

    # the back: the automation out and, beside it, each lane's CH switch
    back = automation._back(host)
    spot = automation._free_spot(host, back)
    if spot is None:
        raise ValueError("no room on the arpeggiator's back for its automation port")
    px, py, bz = spot
    port = cbin.dsub(f"{identity}.automation_out", (px, py, bz), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="E",
                     gender="male", mount="panel", pinout=SONY_9PIN)
    head = port[0]
    head.part_role = "automation-port"
    head.attributes.update({**automation._port_attributes(CHANNELS, "out"),
                            "protocol": "Sony 9-pin RS-422 (controller)", "control_label": "AUTOMATION OUT"})
    host.parts += port
    host.lines.append(_contact(f"{identity}.back_holds_automation_out", back.identity, head.identity))
    for k in range(2):
        bits = [(int(lane_channels[k]) >> b) & 1 for b in range(6)]
        host.parts += adjusters.recessed_dip(f"{identity}.lane_{k + 1}_channel",
                                             (px + 0.070 + k * 0.026, py - 0.004, bz),
                                             column=f"lane_{k + 1}_channel_setting",
                                             label=f"LANE {'AB'[k]} CH", bits=bits)
    return host


ARP_PARTS = {"arpeggiator": arpeggiator}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("arp", ARP_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
