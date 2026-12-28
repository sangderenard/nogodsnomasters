"""The automator: a 2U unit that turns control voltages into automation.

Eight lanes across its front, each a BNC CV input with a CHANNEL switch
(which automation channel of the controlled machine it drives, 1..32, or
OFF) and a DEPTH knob (how far +-5 V swings that control along its travel).
Its back carries the controller end of the automation link: a DE-9 male
(the Sony 9-pin RS-422 pinout, controller side), cabled to the automation
port of the machine it drives. The automator itself has no servos: its
`automation` attribute is False, so automation.fit leaves it alone.

Its law is automator_law (lane value 0..1 and lane channel per lane).
"""
import connector_bin as cbin
import lab_instrument as lab
import synth_rack_parts as synth
import tone_generator_parts as tone
import automation
import automator_law
import panel_adjusters as adjusters
from automation import SONY_9PIN
from automator_law import CHANNELS, LANES
from light_table_parts import _contact

AXIS = (0.0, 0.0, 1.0)
LANE_PITCH = 0.052
CHANNEL_POSITIONS = ["OFF"] + [str(k) for k in range(1, CHANNELS + 1)]


def automator(*, channels=None, depths=None, slews=None, device_id=1, rack=True, outputs=1, remote_panel=False):
    """`channels` / `depths`: each lane's CHANNEL setting (0 is OFF) and DEPTH;
    `slews` each lane's rear SLEW trimmer (0..1 of its turns); `device_id`
    the rear ID DIP switch's setting."""
    channels = list(channels or [0] * LANES)
    depths = list(depths or [1.0] * LANES)
    slews = list(slews or [0.5] * LANES)
    identity = "automator"
    law = {"module": "automator_law", "stages": ["lanes"],
           "parameters": {**{f"lane_{k + 1}_channel_setting": float(channels[k]) for k in range(LANES)},
                          **{f"lane_{k + 1}_depth": float(depths[k]) for k in range(LANES)},
                          **{f"lane_{k + 1}_slew_setting": float(slews[k]) for k in range(LANES)},
                          "device_id": float(device_id)}}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Automator",
        "Eight CV lanes onto a machine's automation channels: each lane's CHANNEL "
        "switch picks the control, its DEPTH sets how far +-5 V moves it.",
        units=2, depth=0.12, law=law, rated_w=6.0, rack=rack)
    host.attributes = {**getattr(host, "attributes", {}), "automation": remote_panel,
                       "automation_controller": {"protocol": "Sony 9-pin RS-422 (controller)",
                                                 "lanes": LANES, "channels": CHANNELS}}
    x0 = -0.5 * LANES * LANE_PITCH
    knob_y = cy + 0.016
    label_y = knob_y - lab.KNOB_RADIUS - tone.LABEL_GAP - tone.LABEL_HALF[1] - 0.002
    for k in range(LANES):
        lane = k + 1
        lx = x0 + (k + 0.5) * LANE_PITCH
        name, text, extra, angle = synth._switch(f"lane_{lane}_channel_setting", f"CH {lane}",
                                                 CHANNEL_POSITIONS, 300.0)
        angle += extra["control_sweep_deg"] * channels[k] / (len(CHANNEL_POSITIONS) - 1)
        dname, dtext, dextra, dangle = synth._level(f"lane_{lane}_depth", "DEPTH")
        for nm, tx, ex, an, x in ((name, text, extra, angle, lx - 0.0115),
                                  (dname, dtext, dextra, dangle, lx + 0.0115)):
            kp, kl = lab.knob(identity, nm, x, knob_y, face, {
                "control_role": nm, "control_label": tx,
                "label_region": synth._label(x, label_y, face), **ex}, angle_deg=an)
            host.parts += kp
            host.lines += [*kl, _contact(f"{identity}.panel_holds_{nm}", host.parts[0].identity, kp[0].identity)]
        host.parts.append(lab.bnc_jack(identity, f"cv_{lane}", lx, cy - 0.022, face, AXIS,
                                       label=f"CV {lane}", carries=f"lane_{lane}_cv", flow="in"))
    # the controller end of the link, on the back where it is free
    back = automation._back(host)
    spot = automation._free_spot(host, back)
    if spot is None:
        raise ValueError("no room on the automator's back for its automation port")
    port_x, port_y, back_z = spot
    # the set-and-forget adjustments, on the back under the port: a SLEW
    # trimmer a lane, then the ID DIP switch, all recessed
    lo, hi = automator_law.SLEW_RANGE
    trim_y = port_y - 0.022
    pitch = 0.017
    for k in range(LANES):
        tx = port_x - 0.008 + k * pitch
        host.parts += adjusters.recessed_trimmer(
            f"{identity}.slew_{k + 1}", (tx, trim_y, back_z), column=f"lane_{k + 1}_slew_setting",
            label=f"SLEW {k + 1}", setting=slews[k], minimum=lo, maximum=hi, units="travel/s (log)")
    bits = [(device_id >> b) & 1 for b in range(8)]
    host.parts += adjusters.recessed_dip(f"{identity}.device_id",
                                         (port_x - 0.008 + LANES * pitch + 0.006, trim_y, back_z),
                                         column="device_id", label="ID", bits=bits)
    for index in range(outputs):
        name = "automation_out" if index == 0 else f"automation_out_{index + 1}"
        if index:
            spot = automation._free_spot(host, back)
            if spot is None:
                raise ValueError(f"No room on the Automator for output {index + 1}")
            port_x, port_y, back_z = spot
        port = cbin.dsub(f"{identity}.{name}", (port_x, port_y, back_z), (0., 0., -1.),
                        (0., 1., 0.), shell="E", gender="male", mount="panel", pinout=SONY_9PIN)
        head = port[0]
        head.part_role = "automation-port"
        head.attributes.update({**automation._port_attributes(CHANNELS, "out"),
                                "protocol": "Sony 9-pin RS-422 (controller)",
                                "control_label": "AUTOMATION OUT" if outputs == 1 else f"AUTOMATION OUT {index + 1}"})
        host.parts += port
        host.lines.append(_contact(f"{identity}.back_holds_{name}", back.identity, head.identity))
    return host


AUTOMATOR_PARTS = {"automator": automator}
