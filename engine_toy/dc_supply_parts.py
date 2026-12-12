"""A generic DC bench / rack power supply: one to three independent
channels, each a constant-voltage source with a current limit (CV/CC), the
kind every lab bench and rack carries.

Its face reads like the UPS's: each channel's output VOLTS and AMPS in big
seven-segment LEDs behind one smoked window (segment_display), CV and CC
lamps beside them, a VOLTS knob and a CURRENT (limit) knob under them, a lit
OUTPUT button, and the channel's red (+) and black (-) binding posts.

What it declares, per channel k (1-based):
  settings (the page and the circuit read them)  ch{k}_volts, ch{k}_current_limit, ch{k}_output
  readouts (what the powered circuit's law reports back)  ch{k}_volts_out, ch{k}_amps_out, ch{k}_cv, ch{k}_cc
  posts: ports "dc-{k}-positive" / "dc-{k}-negative", the + post carrying `supply_volts` and
  `output_enabled` and `current_limit` (the circuit it feeds reads its source from there)

The supply has no law of its own: a channel is the source node of whatever
circuit its posts are wired into (the light table's drive law takes its volts
and output switch, light_table_scene.wire_drive), and that circuit's law
writes the channel's readouts. `feed` names the channel wired to the light
table's bench feed: its posts take the roles the table's cabling looks for
("supply-positive", "supply-negative").

`dc_supply(rack=True)` is the 2U rack form, `rack=False` the same case on
its feet for a bench. A high-voltage supply (a HeNe tube's 1.5-2 kV run,
~10 kV strike) is a different machine, not a setting of this one.
"""
from __future__ import annotations

import numpy as np

import lab_instrument as lab
import led_parts
import segment_display as seg
import synth_rack_parts as srp
from assembly_ports import PartPort

#: a channel's ranges: (max volts, max amps) by model
RANGES = {"30V-3A": (30.0, 3.0), "15V-5A": (15.0, 5.0), "60V-1A": (60.0, 1.0)}
DIGIT_H = 0.0095
KNOB_SWEEP = 300.0
#: a switching regulator's efficiency, and what the front panel and fan draw beside the outputs
EFFICIENCY, OVERHEAD_W = 0.85, 15.0


def _knob_angle(value, top):
    return KNOB_SWEEP * (min(max(value / top, 0.0), 1.0) - 0.5)


def _post(identity, name, x, y, face, *, polarity, carries, label, role, attrs=None):
    post = lab.binding_post(identity, name, x, y, face, label=label,
                            label_region=srp._label(x, y - 0.0095, face, half=(0.0045, 0.0028)))
    post.part_role = "binding-post"
    post.material = "cable-band-red" if polarity == "positive" else "black-nylon"
    post.attributes.update({"carries": carries, "connector_flow": "out", "polarity": polarity, **(attrs or {})})
    post.ports[:] = [PartPort(f"{post.identity}.post", post.identity, "electrical-contact",
                              np.asarray((x, y, face + lab.POST_LENGTH)), np.asarray(lab.AXIS, float), 0.002,
                              False, fluid="", role=role)]
    return post


def dc_supply(*, channels=2, model="30V-3A", volts=(5.0, 12.0, 5.0), current_limit=(1.0, 1.0, 1.0),
              outputs=(True, True, True), colour="red", rack=True, feed=None):
    """The supply, `channels` (1..3) of `model`'s range, each set to its
    `volts`, `current_limit` and OUTPUT on/off; the readouts show the set
    volts and no load until a circuit's law writes them. `feed`: the channel
    wired to the light table's bench feed, or None."""
    if not 1 <= channels <= 3:
        raise ValueError("a DC supply has 1 .. 3 channels")
    if model not in RANGES:
        raise ValueError(f"model is one of {sorted(RANGES)}")
    if feed is not None and not 1 <= feed <= channels:
        raise ValueError(f"feed channel {feed} is not 1 .. {channels}")
    top_v, top_a = RANGES[model]
    identity = f"dc-supply-{channels}ch"
    note = (f"A {channels}-channel {model} DC supply, constant voltage with a current limit per channel; each "
            "channel the source of the circuit its binding posts feed.")
    rated = OVERHEAD_W + channels * top_v * top_a / EFFICIENCY
    for units in (2, 3):              # 2U unless its transformer needs the 3U case
        try:
            m, (cx, cy), face = srp.rack_chassis(identity, f"DC power supply ({channels} x {model})", note,
                                                 units=units, depth=0.30, rated_w=rated, rack=rack)
            break
        except ValueError:
            if units == 3:
                raise
    room = srp.panel_room(units)
    column = 2.0 * (srp.PANEL_ROOM_HALF_WIDTH - 0.010) / 3.0
    x0 = cx - 0.5 * channels * column + 0.5 * column
    pitch = (seg.WIDTH + 0.30) * DIGIT_H
    fz = face + 0.0003
    for k in range(1, channels + 1):
        x = x0 + (k - 1) * column
        v, a, on = float(volts[k - 1]), float(current_limit[k - 1]), bool(outputs[k - 1])
        if not (0.0 <= v <= top_v and 0.0 < a <= top_a):
            raise ValueError(f"channel {k}: {v} V, {a} A is outside {model}")
        # the readouts: VOLTS and AMPS behind one window across the top of the column
        w_half = (2 * 4 * pitch * 0.5 + 0.010, 0.5 * DIGIT_H + 0.0085)
        w_c = (x - 0.012, cy + room - w_half[1] - 0.001)
        m.parts += [p for p in seg.window(f"{identity}.ch{k}", w_c, w_half, face)]
        y = w_c[1] - 0.002
        m.parts += seg.field(identity, f"ch{k}_volts", f"{v:05.2f}".replace(".", "")[:4], w_c[0] - w_half[0] + 0.006
                             + 0.5 * pitch, y, fz, height=DIGIT_H, colour=colour, column=f"ch{k}_volts_out",
                             fmt="{:05.2f}", label=f"CH{k} VOLTS", dot_at=1)
        m.parts += seg.field(identity, f"ch{k}_amps", "0000", w_c[0] + 0.004 + 0.5 * pitch, y, fz, height=DIGIT_H,
                             colour=colour, column=f"ch{k}_amps_out", fmt="{:5.3f}", label="AMPS", dot_at=0)
        # CV / CC lamps right of the window
        lx = w_c[0] + w_half[0] + 0.009
        for name, lamp_y, lit in (("cv", w_c[1] + 0.005, on), ("cc", w_c[1] - 0.006, False)):
            led = led_parts.led(identity, f"ch{k}_{name}", lx, lamp_y, face, "green" if name == "cv" else "red",
                                {"column": f"ch{k}_{name}", "on_above": 0.5}, label=name.upper())
            if not lit:
                led.material = led_parts.DARK[led.material]
            m.parts.append(led)
        # the knobs under the window: VOLTS and CURRENT (limit)
        ky = cy - room + 0.019
        for name, kx, value, top, label in (("volts", x - 0.044, v, top_v, "VOLTS"),
                                            ("current_limit", x - 0.016, a, top_a, "CURRENT")):
            parts, lines = lab.knob(identity, f"ch{k}_{name}", kx, ky, face,
                                    {"control_role": f"ch{k}_{name}", "control_label": label,
                                     "setting": f"ch{k}_{name}", "control_range": [0.0, top],
                                     "control_value": value, "control_sweep_deg": KNOB_SWEEP,
                                     "label_region": srp._label(kx, ky - 0.0135, face)},
                                    angle_deg=_knob_angle(value, top))
            m.parts += parts
            m.lines += lines
        # OUTPUT, lit when on, and the posts
        bx = x + 0.014
        parts, lines = led_parts.lit_button(identity, f"ch{k}_output", bx, ky + 0.004, face, "green",
                                            {"control_role": f"ch{k}_output", "control_label": "OUTPUT",
                                             "setting": f"ch{k}_output", "control_positions": ["OFF", "ON"],
                                             "control_value": int(on),
                                             "label_region": srp._label(bx, ky - 0.0135, face,
                                                                        half=(0.0070, 0.0028))},
                                            {"column": f"ch{k}_output", "threshold": 0.5})
        if not on:
            parts[2].material = led_parts.DARK.get(parts[2].material, parts[2].material)
        m.parts += parts
        m.lines += lines
        source = {"supply_volts": v, "output_enabled": on, "supply_channel": k, "current_limit": a}
        for name, px, polarity, label in (("pos", x + 0.034, "positive", "+"), ("neg", x + 0.052, "negative", "-")):
            role = (f"supply-{polarity}" if feed == k else f"dc-{k}-{polarity}")
            m.parts.append(_post(identity, f"ch{k}_{name}", px, ky + 0.004, face, polarity=polarity,
                                 carries=f"dc_{k}", label=label, role=role,
                                 attrs=source if polarity == "positive" else None))
    m.attributes = {**(getattr(m, "attributes", None) or {}), "dc_channels": channels, "dc_model": model,
                    "rack_units": units}
    return m


DC_SUPPLY_PARTS = {
    "dc-supply-1ch": lambda: dc_supply(channels=1, volts=(5.0,)),
    "dc-supply-2ch": lambda: dc_supply(channels=2),
    "dc-supply-3ch": lambda: dc_supply(channels=3, model="60V-1A", volts=(5.0, 12.0, 48.0)),
    "dc-supply-2ch/bench": lambda: dc_supply(channels=2, rack=False),
}
