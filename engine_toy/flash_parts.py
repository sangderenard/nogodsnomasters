"""Studio flash hardware: sync connectors, a sync distributor, and the monolight head.

Flash sync is a contact closure, not a signal: a camera's X contact (or a test button) shorts the flash's trigger
line to its common, and the flash fires on that edge. So a sync line is a `bool` on the board (pcb.Signal
"bool"), its connectors the ones flash sync really uses:

  PC sync (Prontor-Compur)  the camera's and the pack's socket: a 3 mm post with a centre contact; the cord's
                            plug a sleeve that slips over it, a 1 mm pin in its middle.
  3.5 mm mono phone         the studio standard on packs, monolights and radio receivers (connector_bin).
  BNC (rear, ANALYSIS)      not a sync connector: a scope tap that carries the sync line's own waveform (c128),
                            for when the trigger circuit itself is the thing studied. Most flashes draw next to
                            nothing on the sync line (a low-voltage trigger), so this is an option, off by default.

A radio receiver or transmitter is set to its channel by a DIP switch (four bits, sixteen channels): the same
setting writes the mesh's rockers and the board's channel, so a photo and the radio link cannot disagree.

  sync_distributor(outputs=4..8)   a desk box: PC and 3.5 mm sync IN, a TEST button, and per output a 3.5 mm
                                   jack, an ON toggle, a READY-to-fire LED and a channel DIP for its radio relay;
                                   the panel lays itself out from the output count.
  monolight(studio_light=k)        a self-contained head (pack and tube in one body): the rear panel carries the
                                   POWER knob (stops below full), MODEL switch, TEST button, READY lamp, 3.5 mm sync,
                                   optical slave cell and the radio channel DIP; the front a reflector, flash tube
                                   and modelling lamp. You walk up to the light and dial it in there.
"""
from __future__ import annotations

import math

import numpy as np

import connector_bin as cbin
import lab_instrument as lab
import led_parts
import panel_adjusters as adjusters
import synth_rack_parts as synth
import tone_generator_parts as tone
from light_table_parts import _contact, _machine
from machines import MachinePart

AXIS = (0.0, 0.0, 1.0)
CHANNEL_BITS = 4                   # sixteen radio channels


def channel_bits(channel):
    if not 1 <= channel <= 2 ** CHANNEL_BITS:
        raise ValueError(f"radio channel {channel} is not 1 .. {2 ** CHANNEL_BITS}")
    return [((channel - 1) >> b) & 1 for b in range(CHANNEL_BITS)]


# ---------------------------------------------------------------------
#  PC SYNC (Prontor-Compur)
# ---------------------------------------------------------------------
def pc_sync_socket(identity, at, axis):
    """The PC socket: a 3 mm nickel post proud of the panel, a 1 mm insulated centre contact down its bore,
    its threaded collar and nut on the face."""
    return [cbin._lathe(f"{identity}", at, axis,
                        [[0.0, 0.0011], [0.0, 0.0015], [0.0045, 0.0015], [0.0048, 0.0013], [0.0048, 0.0011]],
                        "nickel-plate", role="pc-sync-socket", connector="PC-sync", connector_gender="female"),
            cbin._lathe(f"{identity}.insulator", at, axis,
                        [[0.0005, 0.0], [0.0005, 0.0011], [0.0040, 0.0011], [0.0040, 0.0]], "black-nylon"),
            cbin._lathe(f"{identity}.contact", at, axis,
                        [[0.0005, 0.00025], [0.0040, 0.00025], [0.0040, 0.0], [0.0005, 0.0]], "gold-plate"),
            cbin._lathe(f"{identity}.collar", at, axis,
                        [[0.0, 0.0015], [0.0, 0.0034], [0.0012, 0.0034], [0.0016, 0.0024], [0.0016, 0.0015]],
                        "nickel-plate", segments=6, lathe_smooth=False)]


def pc_sync_plug(identity, at, axis):
    """The PC cord plug: a split sleeve that grips the socket's post, the 1 mm centre pin, the moulded body."""
    return [cbin._lathe(f"{identity}", at, axis,
                        [[0.0, 0.0015], [0.0, 0.0019], [0.0045, 0.0019], [0.0045, 0.0015]],
                        "nickel-plate", segments=24, lathe_lobes=[0.0017, 0.9], role="pc-sync-plug",
                        connector="PC-sync", connector_gender="male"),
            cbin._lathe(f"{identity}.pin", at, axis,
                        [[0.0008, 0.0], [0.0008, 0.0005], [0.0045, 0.0005], [0.0045, 0.0]], "gold-plate"),
            cbin._lathe(f"{identity}.body", at, axis,
                        [[0.0045, 0.0], [0.0045, 0.0032], [0.0060, 0.0036], [0.0180, 0.0036], [0.0230, 0.0018],
                         [0.0260, 0.0016], [0.0260, 0.0]], "black-nylon", segments=32)]


def sync_jack_35(identity, x, y, face, label, column, flow, axis=AXIS):
    """A 3.5 mm mono sync jack in a panel: its parts, the head part carrying the sync column."""
    parts = cbin.phone_jack(identity, (x, y, face), axis, size="3.5mm", poles=2)
    parts[0].attributes.update({"control_label": label, "carries": column, "flow": flow, "signal": "bool",
                                "label_region": synth._label(x, y - 0.0085, face)})
    parts[0].part_role = "sync-jack"
    return parts


def _toggle(identity, name, x, y, face, on, label):
    """A miniature bat-handle toggle: its bushing and nut, the bat tilted up for ON."""
    at = np.array([x, y, face])
    lean = math.radians(18 if on else -18)
    tip = at + np.array([0.0, math.sin(lean), math.cos(lean)]) * 0.011
    return [cbin._lathe(f"{identity}.{name}", at, AXIS, [[0.0, 0.0], [0.0, 0.0030], [0.0040, 0.0030],
                                                         [0.0040, 0.0]], "nickel-plate", role="control-button",
                        control_role=name, control_label=label, control_positions=["OFF", "ON"],
                        control_value=int(bool(on)), law_column=name,
                        label_region=synth._label(x, y - 0.0095, face)),
            cbin._lathe(f"{identity}.{name}_nut", at, AXIS, [[0.0, 0.0030], [0.0, 0.0050], [0.0015, 0.0050],
                                                             [0.0015, 0.0030]], "nickel-plate", segments=6,
                        lathe_smooth=False),
            cbin._tube(f"{identity}.{name}_bat", [at + np.array([0, 0, 0.004]), tip], 0.0011, "nickel-plate",
                       role="control-dress", sides=12)]


# ---------------------------------------------------------------------
#  THE SYNC DISTRIBUTOR
# ---------------------------------------------------------------------
COLUMN_PITCH = 0.036
#: an output's DELAY mini knob (ms, the main flash after the sync edge) and its FLASHES knob, detents 1, 2, 3:
#: the main flash alone, or led by one or two low-power PRE-FLASHES (a metering pre-flash for automatic
#: exposure, or a red-eye burst that closes the subject's pupils before the main flash), not equal strobes
DELAY_MS = (0.0, 100.0)
FLASH_COUNTS = (1, 2, 3)
PRE_FLASH = {"lead_ms": 60.0, "spacing_ms": 40.0, "power_stops": -5.0, "uses": ("metering", "red-eye")}
MINI_R = 0.0048


def mini_knob(identity, name, x, y, face, *, label, value, positions=None, span=None, sweep=270.0):
    """A small knurled knob with a white pointer line: `positions` for a detented switch, `span` (lo, hi) for a
    continuous setting."""
    if positions is not None:
        frac = positions.index(value) / max(len(positions) - 1, 1)
        attrs = {"control_positions": list(positions), "control_step": 1.0}
    else:
        frac = (value - span[0]) / (span[1] - span[0])
        attrs = {"control_range": list(span)}
    angle = math.radians(-0.5 * sweep + sweep * frac)
    at = np.array([x, y, face])
    knob = cbin._lathe(f"{identity}.{name}", at, AXIS,
                       [[0.0, 0.0], [0.0, MINI_R], [0.007, MINI_R * 0.95], [0.009, MINI_R * 0.8], [0.009, 0.0]],
                       "black-nylon", segments=36, lathe_lobes=[MINI_R - 0.0003, 0.95], role="control-knob",
                       control_role=name, control_label=label, law_column=name, control_value=value,
                       control_sweep_deg=sweep, label_region=synth._label(x, y - MINI_R - 0.0045, face), **attrs)
    d = np.array([math.sin(angle), math.cos(angle), 0.0])
    side = np.array([math.cos(angle), -math.sin(angle), 0.0])
    line = cbin._box(f"{identity}.{name}_pointer", at + np.array([0, 0, 0.0091]) + d * 0.0026,
                     (0.00045, 0.0021, 0.0002), [side, d, np.array(AXIS)], "white-enamel", role="control-dress")
    return [knob, line]


def sync_distributor(*, outputs=4, channels=None, enabled=None, delays_ms=None, flashes=None,
                     analysis_tap=False, rack=False, in_channel=1):
    """A desk sync distributor of `outputs` (4..8) outputs, each relayed by radio on its own channel too.
    `channels`: each output's radio channel (1..16); `enabled`: each output's ON toggle; `analysis_tap` fits
    the rear BNC that carries the sync line's waveform to a scope. `rack`: the 2U rack form, its
    controls on the front and its output jacks on the back (wired once to the studio's sync runs).
    `in_channel`: the channel its built-in receiver listens on (a camera's transmitter), set by the DIP under
    the input column; its wired IN jacks stay."""
    if not 2 <= outputs <= 8:
        raise ValueError("a sync distributor has 2 .. 8 outputs")
    channels = list(channels or range(1, outputs + 1))
    enabled = list(enabled or [True] * outputs)
    delays_ms = list(delays_ms or [0.0] * outputs)
    flashes = list(flashes or [1] * outputs)
    identity = "sync-distributor"
    width = 0.5 * (outputs + 2) * COLUMN_PITCH + 0.012          # an input column, a test column, the outputs
    front_half = (width, 0.046)
    depth = 0.075
    law = {"module": "sync_rows", "stages": ["sync"],
           "nodus_row": {"row": "sync_rows.sync_row", "batch": outputs,
                         "request": f"sync_rows.row_request(batch={outputs})",
                         "work": "a lane an output: its contact, pre-flash, FIRED and ARMED"},
           "parameters": {**{f"out_{k + 1}_enabled": float(enabled[k]) for k in range(outputs)},
                          **{f"out_{k + 1}_channel": float(channels[k]) for k in range(outputs)},
                          **{f"out_{k + 1}_delay_ms": float(delays_ms[k]) for k in range(outputs)},
                          **{f"out_{k + 1}_flashes": float(flashes[k]) for k in range(outputs)},
                          "in_channel": float(in_channel)}}
    note = ("Fans one camera sync out to several flashes, each output wired on its 3.5 mm jack and relayed "
            "by radio on the channel its DIP switch sets.")
    if rack:
        identity = "sync-distributor-rack"
        depth = 0.20
        m, (cx, cy), face = synth.rack_chassis(identity, f"Rack sync distributor ({outputs} out)", note,
                                               units=2, depth=depth, law=law, rated_w=6.0)
        x0 = cx - 0.5 * (outputs + 2) * COLUMN_PITCH + 0.5 * COLUMN_PITCH
    else:
        m = _machine(identity, f"Sync distributor ({outputs} out)", note)
        case, *hull = lab.hull(identity, front_half, depth)
        m.parts = [case, *hull, lab.law_board(identity, front_half, depth, law)]
        for part in m.parts[1:]:
            if part.part_role != "foot":
                m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                        case.identity, part.identity))
        face, cy = depth, lab.front_y(front_half)
        x0 = -width + 0.012 + 0.5 * COLUMN_PITCH
    # the input column: PC above, 3.5 mm below
    m.parts += pc_sync_socket(f"{identity}.sync_in_pc", (x0, cy + 0.018, face), AXIS)
    m.parts[-4].attributes.update({"control_label": "IN", "carries": "sync_in", "flow": "in", "signal": "bool",
                                   "label_region": synth._label(x0, cy + 0.030, face)})
    m.parts += sync_jack_35(f"{identity}.sync_in", x0, cy - 0.010, face, "IN 3.5", "sync_in", "in")
    m.parts += adjusters.recessed_dip(f"{identity}.in_channel", (x0, cy - 0.030, face), AXIS,
                                      column="in_channel", label=f"RX CH {in_channel}",
                                      bits=channel_bits(in_channel))
    # the test column: a push button and the armed LED
    tx = x0 + COLUMN_PITCH
    m.parts.append(lab.push_button(identity, "test", tx, cy + 0.006, face,
                                   {"control_role": "test", "control_label": "TEST", "law_column": "test",
                                    "label_region": synth._label(tx, cy - 0.006, face)}))
    m.parts.append(led_parts.led(identity, "armed", tx, cy + 0.020, face, "green",
                                 {"column": "armed", "on_above": 0.5}, label="ARMED"))
    # the outputs: a column each, laid out from the count
    for k in range(outputs):
        n = k + 1
        x = x0 + (k + 2) * COLUMN_PITCH
        m.parts += _toggle(identity, f"out_{n}_enabled", x - 0.004, cy + 0.028, face, enabled[k], f"OUT {n}")
        m.parts.append(led_parts.led(identity, f"out_{n}", x + 0.010, cy + 0.028, face, "red",
                                     {"column": f"out_{n}_fired", "on_above": 0.5}))
        m.parts += mini_knob(identity, f"out_{n}_delay_ms", x - 0.0075, cy + 0.012, face, label="DELAY",
                             value=float(delays_ms[k]), span=DELAY_MS)
        m.parts += mini_knob(identity, f"out_{n}_flashes", x + 0.0075, cy + 0.012, face, label="PRE",
                             value=int(flashes[k]), positions=FLASH_COUNTS, sweep=60.0)
        m.parts[-2].attributes["pre_flash"] = dict(PRE_FLASH)
        if rack:                                      # the outputs wired from the back, mirrored left to right
            m.parts += sync_jack_35(f"{identity}.out_{n}", -x, cy, -depth, f"OUT {n}", f"out_{n}", "out",
                                    axis=(0.0, 0.0, -1.0))
        else:
            m.parts += sync_jack_35(f"{identity}.out_{n}", x, cy - 0.010, face, f"{n}", f"out_{n}", "out")
        m.parts += adjusters.recessed_dip(f"{identity}.out_{n}_channel", (x, cy - 0.030, face), AXIS,
                                          column=f"out_{n}_channel", label=f"CH {channels[k]}",
                                          bits=channel_bits(channels[k]))
    # the radio: a stub antenna on the back, right; the optional analysis tap on the back, left
    hx = 0.17 if rack else lab.case_half(front_half, depth)[0]
    m.parts.append(cbin._lathe(f"{identity}.antenna", (-hx + 0.015 if rack else hx - 0.015, cy + 0.020 if rack
                                                       else cy + 0.006, -depth), (0.0, 0.0, -1.0),
                               [[0.0, 0.0], [0.0, 0.0040], [0.0080, 0.0040], [0.0090, 0.0030], [0.0450, 0.0026],
                                [0.0470, 0.0], ], "black-nylon", role="antenna", radio="transmitter",
                               channels=channels))
    # the receiver's own antenna, at the back's other end (rack) or beside the transmitter's (desk)
    m.parts.append(_stub_antenna(f"{identity}.rx_antenna", (hx - 0.015 if rack else hx - 0.040,
                                                            cy + 0.020 if rack else cy + 0.006, -depth),
                                 (0.0, 0.0, -1.0), radio="receiver", channel=in_channel, carries="sync_in"))
    if analysis_tap:
        m.parts.append(lab.bnc_jack(identity, "analysis", -hx + 0.02, cy, -depth, (0.0, 0.0, -1.0),
                                    label="ANALYSIS", carries="sync_waveform", flow="out"))
    return m


# ---------------------------------------------------------------------
#  RADIO: THE RECEIVER DONGLE AND THE CAMERA'S TRANSMITTER
# ---------------------------------------------------------------------
def _stub_antenna(identity, at, axis, **attrs):
    """A 47 mm rubber stub antenna on its swivel boss, along `axis` from `at`."""
    return cbin._lathe(identity, at, axis, [[0.0, 0.0], [0.0, 0.0040], [0.0080, 0.0040], [0.0090, 0.0030],
                                            [0.0450, 0.0026], [0.0470, 0.0]], "black-nylon", role="antenna",
                       **attrs)


def _case(identity, half, centre, axes=((1.0, 0, 0), (0, 1.0, 0), (0, 0, 1.0))):
    return cbin._box(identity, centre, half, [np.asarray(a, float) for a in axes], "black-nylon",
                     role="housing", mass_kg=0.03)


RX_HALF = (0.0140, 0.0200, 0.0080)      # a receiver dongle's case: 28 x 40 x 16 mm


def radio_receiver(*, channel=1):
    """A receiver dongle: a 3.5 mm mono plug straight out of its foot, for a light (or anything with a 3.5 mm
    sync IN) that has no receiver of its own; it closes the plug's contact when it hears its channel. Its
    channel DIP and pairing LED on its face, its stub antenna out of its top. The plug points down (-y)."""
    identity = "radio-receiver"
    m = _machine(identity, f"Radio receiver (CH {channel})",
                 "Plugs into a 3.5 mm sync IN and fires it when it hears the camera's transmitter on its channel.")
    hx, hy, hz = RX_HALF
    case = _case(identity, RX_HALF, (0.0, hy, 0.0))
    case.attributes.update({"radio": "receiver", "channel": channel})
    m.parts.append(case)
    plug = [p for p in cbin.phone_plug(f"{identity}.plug", (0.0, -cbin.PHONE["3.5mm"]["pin"], 0.0), (0.0, 1.0, 0.0),
                                       size="3.5mm", poles=2)
            if not p.identity.endswith((".handle", ".spring"))]
    plug[0].attributes.update({"carries": "sync_out", "flow": "out", "signal": "bool", "control_label": "SYNC"})
    m.parts += plug
    face = hz
    m.parts += adjusters.recessed_dip(f"{identity}.channel", (0.0, hy - 0.004, face), AXIS, column="channel",
                                      label=f"CH {channel}", bits=channel_bits(channel))
    m.parts.append(led_parts.led(identity, "link", 0.0, hy + 0.010, face, "green",
                                 {"column": "fired", "on_above": 0.5}, label="LINK"))
    m.parts.append(_stub_antenna(f"{identity}.antenna", (hx - 0.005, 2 * hy, 0.0), (0.0, 1.0, 0.0),
                                 radio="receiver", channel=channel))
    for part in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[-1]}", case.identity,
                                part.identity))
    return m


#: the ISO 518 hot-shoe foot: 18 mm wide, 2 mm rails, 18 mm deep; its centre contact the X sync
SHOE_FOOT = (0.0090, 0.0010, 0.0090)
TX_HALF = (0.0200, 0.0175, 0.0150)      # a transmitter's case: 40 x 35 x 30 mm


def _shoe_contacts(identity):
    _, fy, _ = SHOE_FOOT
    return [
        cbin._box(f"{identity}.foot", (0.0, fy, 0.0), SHOE_FOOT, np.eye(3), "nickel-plate",
                  role="hot-shoe-foot", connector="hot-shoe-ISO518", connector_gender="male",
                  carries="sync_in", flow="in", signal="bool"),
        cbin._lathe(f"{identity}.x_contact", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                    [[0.0, 0.0], [0.0, 0.0012], [0.0006, 0.0012], [0.0006, 0.0]], "gold-plate"),
    ]


def radio_transmitter(*, channel=1):
    """The camera's transmitter: it sits in the camera's hot shoe on its ISO 518 foot, the shoe's centre contact
    (the camera's X sync) keying it, and sends on its channel to the sync distributor's receiver (or straight to
    a light's). Its TEST button and LED on the face toward the photographer (+z; the lens looks along -z), its DIP on its side, its stub
    antenna out of its top. The foot's underside is at y = 0."""
    identity = "radio-transmitter"
    m = _machine(identity, f"Radio transmitter (CH {channel})",
                 "Rides the camera's hot shoe and sends its X sync by radio on its channel.")
    _, fy, _ = SHOE_FOOT
    hx, hy, hz = TX_HALF
    foot, pin = _shoe_contacts(identity)
    stem = cbin._box(f"{identity}.stem", (0.0, 2 * fy + 0.003, 0.0), (0.0070, 0.0030, 0.0070),
                     [np.array((1.0, 0, 0)), np.array((0, 1.0, 0)), np.array((0, 0, 1.0))], "black-nylon")
    y0 = 2 * fy + 0.006
    case = _case(identity, TX_HALF, (0.0, y0 + hy, 0.0))
    case.attributes.update({"radio": "transmitter", "channel": channel})
    m.parts += [case, foot, pin, stem]
    face = hz
    m.parts.append(lab.push_button(identity, "test", -0.006, y0 + hy - 0.004, face,
                                   {"control_role": "test", "control_label": "TEST", "law_column": "test"}))
    m.parts.append(led_parts.led(identity, "sent", 0.010, y0 + hy - 0.004, face, "red",
                                 {"column": "sent", "on_above": 0.5}, label="TX"))
    m.parts += adjusters.recessed_dip(f"{identity}.channel", (hx, y0 + hy, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                      column="channel", label=f"CH {channel}", bits=channel_bits(channel))
    m.parts.append(_stub_antenna(f"{identity}.antenna", (hx - 0.006, y0 + 2 * hy, 0.0), (0.0, 1.0, 0.0),
                                 radio="transmitter", channel=channel))
    for part in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[-1]}", case.identity,
                                part.identity))
    return m


# ---------------------------------------------------------------------
#  THE MONOLIGHT
# ---------------------------------------------------------------------
BODY_R, BODY_L = 0.068, 0.22            # the cylindrical body
REFLECTOR = (0.090, 0.11)               # a 7 in standard reflector's rim radius and depth


def monolight(*, studio_light=0, power_stops=0.0, model=True, channel=1, slave=False, label="Monolight"):
    """A self-contained flash head: body along +z toward its front; the rear panel at z = 0 facing -z."""
    identity = f"monolight-{studio_light}"
    law = {"module": "flash_pack_law", "stages": ["pack"],
           "parameters": {"power_stops": float(power_stops), "model": float(bool(model)),
                          "channel": float(channel), "slave": float(bool(slave)),
                          "studio_light": float(studio_light)}}
    m = _machine(identity, label,
                 "A self-contained studio flash: capacitor bank, charger and tube in one body, dialled in at its "
                 "rear panel; it fires on its sync jack, its radio channel or (SLAVE) another flash's light.")
    out = (0.0, 0.0, 1.0)
    back = np.array([0.0, 0.0, -1.0])
    # the body: a rolled aluminium can with a rear bezel and a front ring
    m.parts.append(cbin._lathe(f"{identity}", (0.0, 0.0, 0.0), out,
                               [[0.0, 0.0], [0.0, BODY_R - 0.004], [0.004, BODY_R], [BODY_L - 0.006, BODY_R],
                                [BODY_L, BODY_R - 0.003], [BODY_L, 0.0]], "black_anodize", segments=64,
                               role="housing", law=law))
    # the front: a speed ring, the reflector bowl, the tube round the modelling lamp, the glass dome
    z = BODY_L
    m.parts.append(cbin._lathe(f"{identity}.speed_ring", (0, 0, z), out,
                               [[0.0, 0.050], [0.0, BODY_R], [0.012, BODY_R], [0.012, 0.050]], "steel-plate",
                               segments=48))
    rim, deep = REFLECTOR
    # a spun bowl 1 mm thick: out along its inside face to a rolled rim, back along its outside
    inner = [[deep * t, 0.056 + (rim - 0.056) * t ** 0.7] for t in np.linspace(0, 1, 13)]
    outer = [[zz - 0.0006, rr + 0.0010] for zz, rr in reversed(inner)]
    bowl = inner + [[deep, rim + 0.0025], [deep - 0.0015, rim + 0.0030]] + outer + [[0.0, 0.0570]]
    m.parts.append(cbin._lathe(f"{identity}.reflector", (0, 0, z + 0.012), out, bowl,
                               "aluminum_mirror", segments=64, role="reflector"))
    lamp_z = z + 0.012
    m.parts.append(cbin._lathe(f"{identity}.modelling_lamp", (0, 0, lamp_z), out,
                               [[0.0, 0.0], [0.0, 0.010], [0.020, 0.014], [0.046, 0.016], [0.060, 0.010],
                                [0.066, 0.0]], "frosted-glass", role="modelling-lamp",
                               lamp={"watts": 250, "on": bool(model)}))
    ring = [np.array([math.cos(a) * 0.030, math.sin(a) * 0.030, lamp_z + 0.022])
            for a in np.linspace(0.25, 2 * math.pi - 0.25, 28)]
    m.parts.append(cbin._tube(f"{identity}.flash_tube", ring, 0.0035, "clear-quartz", role="flash-tube", sides=14,
                              flash_tube={"arc_m": 0.18, "bore_m": 0.007, "fill": "xenon 450 torr",
                                          "studio_light": studio_light}))
    for k, end in enumerate((ring[0], ring[-1])):
        m.parts.append(cbin._tube(f"{identity}.tube_lead_{k + 1}", [end, end - np.array([0, 0, 0.020])], 0.0008,
                                  "nickel-plate", sides=6))
    m.parts.append(cbin._lathe(f"{identity}.dome", (0, 0, lamp_z), out,
                               [[0.0, 0.0], [0.0, 0.045], [0.040, 0.045], [0.072, 0.030], [0.082, 0.0]],
                               "clear-glass", segments=48, role="glass-dome"))
    # the rear panel at z = 0, facing back: its controls laid out on a 100 mm square
    face = -0.0005
    rp = lambda x, y: (x, y, face)  # noqa: E731
    m.parts.append(cbin._lathe(f"{identity}.rear_bezel", (0, 0, 0), tuple(back),
                               [[0.0, 0.0], [0.0, BODY_R - 0.002], [0.003, BODY_R - 0.002], [0.003, 0.0]],
                               "black_matte_paint", segments=64, role="control-panel"))
    panel = {"normal": back.tolist()}

    def label(x, y):
        return {"center_m": [x, y, face - 0.0035], "half_extent_m": list(tone.LABEL_HALF), **panel}
    k = cbin._lathe(f"{identity}.power", rp(-0.020, 0.018), tuple(back),
                    [[0.0, 0.0], [0.0, 0.012], [0.004, 0.0125], [0.016, 0.011], [0.018, 0.009], [0.018, 0.0]],
                    "black-nylon", segments=40, lathe_lobes=[0.0118, 0.94], role="control-knob", control_role="power",
                    control_label="POWER", law_column="power_stops", control_value=float(power_stops),
                    control_range=[-6.0, 0.0], control_step=0.1, label_region=label(-0.020, -0.002))
    m.parts.append(k)
    pointer = math.radians(-135 + 270 * (power_stops + 6.0) / 6.0)
    m.parts.append(cbin._box(f"{identity}.power_pointer",
                             np.array(rp(-0.020, 0.018)) + back * 0.0182
                             + np.array([math.sin(pointer), math.cos(pointer), 0.0]) * 0.007,
                             (0.0003, 0.0008, 0.0045), [back, np.array([math.cos(pointer), -math.sin(pointer), 0.0]),
                                                        np.array([math.sin(pointer), math.cos(pointer), 0.0])],
                             "white-enamel", role="control-dress"))
    bp = cbin._lathe(f"{identity}.test", rp(0.022, 0.024), tuple(back),
                     [[0.0, 0.0], [0.0, 0.0060], [0.0040, 0.0060], [0.0048, 0.0052], [0.0048, 0.0]],
                     "white-enamel", role="control", control_role="test", control_label="TEST", law_column="test",
                     label_region=label(0.022, 0.014))
    m.parts.append(bp)
    m.parts.append(led_parts.led(identity, "ready", 0.022, 0.036, face - 0.0005, "amber",
                                 {"column": "ready", "on_above": 0.5}, label="READY"))
    m.parts[-1].attributes["drum_axis"] = back.tolist()
    m.parts += _rear_toggle(identity, "model", rp(0.040, 0.024), model, "MODEL", label(0.040, 0.012))
    m.parts += [p for p in cbin.phone_jack(f"{identity}.sync", rp(-0.028, -0.030), tuple(back), size="3.5mm",
                                           poles=2)]
    m.parts[-6].attributes.update({"control_label": "SYNC", "carries": "trigger", "flow": "in", "signal": "bool",
                                   "label_region": label(-0.028, -0.042)})
    m.parts[-6].part_role = "sync-jack"
    m.parts.append(cbin._lathe(f"{identity}.slave_cell", rp(0.000, -0.030), tuple(back),
                               [[0.0, 0.0], [0.0, 0.0045], [0.0020, 0.0045], [0.0026, 0.0030], [0.0026, 0.0]],
                               "led-lens-red", role="slave-cell", control_label="SLAVE",
                               slave={"enabled": bool(slave)}, label_region=label(0.000, -0.042)))
    m.parts += _rear_toggle(identity, "slave", rp(0.000, -0.016), slave, "", None)
    m.parts += adjusters.recessed_dip(f"{identity}.channel", rp(0.030, -0.030), tuple(back), (0.0, 1.0, 0.0),
                                      column="channel", label=f"CH {channel}", bits=channel_bits(channel))
    # the mains: an IEC inlet low on the rear, below the panel; the yoke and its stand spigot
    m.parts.append(cbin._box(f"{identity}.inlet", rp(0.0, -0.052) + back * 0.004, (0.004, 0.0125, 0.0080),
                             [back, np.array([1.0, 0, 0]), np.array([0, 1.0, 0])], "black-nylon",
                             role="power-inlet", connector="IEC C14"))
    m.parts.append(cbin._tube(f"{identity}.yoke",
                              [np.array([-BODY_R - 0.012, 0.0, 0.10]), np.array([-BODY_R - 0.012, -0.11, 0.10]),
                               np.array([BODY_R + 0.012, -0.11, 0.10]), np.array([BODY_R + 0.012, 0.0, 0.10])],
                              0.006, "black_anodize", role="yoke", sides=12))
    m.parts.append(cbin._lathe(f"{identity}.spigot", (0.0, -0.11, 0.10), (0.0, -1.0, 0.0),
                               [[0.0, 0.0], [0.0, 0.014], [0.012, 0.014], [0.012, 0.0080], [0.060, 0.0080],
                                [0.060, 0.0]], "steel-plate", segments=32, role="stand-spigot"))
    for p in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.body_holds_{p.identity.rsplit('.', 1)[1]}", m.parts[0].identity,
                                p.identity))
    return m


def _rear_toggle(identity, name, at, on, text, region):
    at = np.asarray(at, float)
    back = np.array([0.0, 0.0, -1.0])
    lean = math.radians(18 if on else -18)
    tip = at + np.array([0.0, math.sin(lean), -math.cos(lean)]) * 0.010
    attrs = {"control_role": name, "control_positions": ["OFF", "ON"], "control_value": int(bool(on)),
             "law_column": name}
    if text:
        attrs.update(control_label=text, label_region=region)
    return [cbin._lathe(f"{identity}.{name}", at, tuple(back), [[0.0, 0.0], [0.0, 0.0030], [0.0035, 0.0030],
                                                                 [0.0035, 0.0]], "nickel-plate", role="control",
                        **attrs),
            cbin._tube(f"{identity}.{name}_bat", [at + back * 0.0035, tip], 0.0010, "nickel-plate",
                       role="control-dress", sides=12)]


def camera_flash(*, channel=1, power_stops=-4., yaw_deg=0., tilt_deg=0., snoot=False):
    """Battery flash using the low-power range of the existing xenon pack law."""
    from dataclasses import asdict
    from light_table_scene import yaw
    from pcb_studio import monolight_board

    if not (-6. <= power_stops <= -4. and -180. <= yaw_deg <= 180. and -15. <= tilt_deg <= 90.):
        raise ValueError("Camera flash power, swivel or tilt is outside its stops")
    bits = channel_bits(channel)
    name = "camera-flash"
    m = _machine(name, "Camera flash", "Shoe, PC sync and radio inputs with a swivelling bounce head.")
    law = {"module": "flash_pack_law", "stages": ["pack"],
           "parameters": {"power_stops": float(power_stops), "model": 0., "slave": 0.,
                          "channel": float(channel), "studio_light": 0.}}
    body = _case(name, (.033, .038, .022), (0., .044, 0.))
    body.attributes.update(law=law, battery_powered=True)
    pc = pc_sync_socket(name + ".pc_sync", (-.033, .034, .004), (-1., 0., 0.))
    pc[0].attributes.update(carries="trigger", flow="in", signal="bool")
    m.parts.extend([body, *_shoe_contacts(name), *pc,
                    _stub_antenna(name + ".antenna", (.028, .077, .008), (0., 1., 0.),
                                  radio="receiver", channel=channel)])
    m.parts += adjusters.recessed_dip(name + ".channel", (.033, .040, 0.), (1., 0., 0.), (0., 1., 0.),
                                      column="channel", label=f"CH {channel}", bits=bits)
    tilt = math.radians(tilt_deg)
    c, s = math.cos(tilt), math.sin(tilt)
    turn = np.asarray(yaw(math.radians(yaw_deg))) @ np.array(((1., 0., 0.), (0., c, -s), (0., s, c)))
    pivot = np.array((0., .094, 0.))
    direction = (turn @ (0., 0., -1.)).tolist()
    head = cbin._box(name + ".head", pivot + turn @ (0., 0., -.021), (.034, .016, .029),
                     turn.T, "black-nylon", role="flash-head", yaw_deg=yaw_deg, tilt_deg=tilt_deg)
    m.parts.extend([
        cbin._box(name + ".swivel", (0., .082, 0.), (.018, .008, .015), np.eye(3), "black_anodize"),
        head,
        cbin._box(name + ".window", pivot + turn @ (0., 0., -.050), (.028, .012, .0015),
                  turn.T, "frosted-glass", role="flash-window",
                  studio_exposure={"role": name, "profile": "xenon_flash", "direction": direction,
                                   "power": 2. ** (power_stops + 4.), "cone": [.99, .93] if snoot else [.93, .48]}),
    ])
    if snoot:
        for edge, at, half in (
            ("top", (0., .015, -.080), (.035, .002, .030)),
            ("bottom", (0., -.015, -.080), (.035, .002, .030)),
            ("left", (-.033, 0., -.080), (.002, .013, .030)),
            ("right", (.033, 0., -.080), (.002, .013, .030)),
        ):
            m.parts.append(cbin._box(name + ".snoot_" + edge, pivot + turn @ at, half,
                                    turn.T, "black_matte_paint", role="snoot"))
    board = monolight_board(m)
    m.parts.append(cbin._box(name + ".sync_board", (0., .031, .008), (.026, .001, .014), np.eye(3),
                            "fr4-laminate", role="circuit-board", pcb_machine=asdict(board)))
    for part in m.parts[1:]:
        parent = head if part.identity.startswith(name + ".snoot") or part.identity == name + ".window" else body
        m.lines.append(_contact(part.identity + ".mount", parent.identity, part.identity))
    return m


FLASH_PARTS = {
    "sync-distributor": sync_distributor,
    "sync-distributor-8": lambda: sync_distributor(outputs=8, channels=[1, 2, 3, 4, 9, 10, 11, 12],
                                                   enabled=[True] * 6 + [False, False],
                                                   delays_ms=[0, 0, 5, 10, 20, 40, 60, 100],
                                                   flashes=[1, 1, 1, 2, 2, 3, 1, 1], analysis_tap=True),
    "monolight": monolight,
    "camera-flash": camera_flash,
    "radio-receiver": radio_receiver,
    "radio-transmitter": radio_transmitter,
}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare("studio-light/monolight", make=manufacture.SUPPLIER, model="monolight", version="1",
                    lot="vendor-stock-1", batch="vendor-run-1", classes=("monolight-*",), source="purchased")
