"""Hot lights: a rack dimmer pack and the tungsten fresnel it feeds.

The dimmer pack is a 2U four-channel forward-phase (triac) pack of the
portable-pack kind: per channel a manual fader, its output LED (lit by
the channel's RMS), a MODE knob (OFF, DIM, SWITCH: non-dim loads such as
a fan or a modelling-lamp circuit) and a 10 A push-to-reset breaker on
the front; on the back a NEMA 5-20R outlet per channel, DMX512 IN and
THRU on 5-pin XLR, the DMX start address on a recessed 9-way DIP, the
pack's load feed through a cable gland (a pack of 4 x 1.2 kW is wired to
its own 50 A feed, not to the rack's strip) and the control electronics'
IEC inlet.

The fresnel is a 650 W tungsten-halogen studio fresnel: a finned
lamphouse, its fresnel lens (rings stepped on a lathe), four barn doors,
a focus knob, the yoke and its lock knob, a stand spigot and the cord
with its in-line switch and NEMA 5-15 plug.
"""
from dataclasses import asdict
import math

import numpy as np

import connector_bin as cbin
import dimmer_law
import lab_instrument as lab
import led_parts
import panel_adjusters
import pcb_studio
import synth_rack_parts as srp
import tungsten_head_law
from light_table_parts import _contact, _machine

CHANNEL_PITCH = 0.074
MODES = ("off", "dim", "switch")


def dimmer_pack(*, channels=dimmer_law.CHANNELS, levels=None, modes=None, address=1):
    """The 2U dimmer pack; `levels` its faders' places (0..1), `modes` each
    channel's MODE (0 off, 1 dim, 2 switch), `address` its DMX start."""
    identity = "dimmer-pack"
    levels = list(levels or [0.0] * channels)
    modes = list(modes or [1] * channels)
    params = dimmer_law.params(channels)
    for k in range(1, channels + 1):
        params[f"ch_{k}_level"] = float(levels[k - 1])
        params[f"ch_{k}_mode"] = float(modes[k - 1])
    m, (cx, cy), face = srp.rack_chassis(
        identity, "Dimmer pack",
        f"{channels} x 1.2 kW forward-phase dimmers: a fader, output LED, MODE and breaker per channel "
        "on the front; an outlet per channel, DMX in and thru and the start address on the back.",
        units=2, depth=0.30, rated_w=12.0,
        law={"module": "dimmer_law", "stages": ["pack"], "rows": "step", "params": params})
    width = channels * CHANNEL_PITCH
    half = (0.5 * width + 0.006, srp.panel_room(2) - 0.002)
    fascia, bevel = lab.control_area(identity, "fascia", (cx - 0.04, cy), half, face)
    m.parts += [fascia, bevel]
    case = m.parts[0]
    m.lines += [_contact(f"{identity}.case_to_fascia", case.identity, fascia.identity),
                _contact(f"{identity}.case_to_fascia_bevel", case.identity, bevel.identity)]
    fz = face + lab.FASCIA_THICKNESS
    x0 = cx - 0.04 - 0.5 * width + 0.5 * CHANNEL_PITCH
    for k in range(1, channels + 1):
        x = x0 + (k - 1) * CHANNEL_PITCH
        parts, lines = lab.fader(identity, f"ch_{k}", x - 0.020, cy, fz, {
            "control_role": f"ch_{k}_level", "control_label": f"CH {k}", "law_column": f"ch_{k}_level"},
            position=levels[k - 1])
        m.parts += parts
        m.lines += [*lines, _contact(f"{identity}.fascia_holds_ch_{k}", fascia.identity, parts[0].identity)]
        m.parts.append(led_parts.led(identity, f"ch_{k}_out", x + 0.004, cy + 0.024, fz, "amber",
                                     {"column": f"ch_{k}_output_v", "threshold": 1.0,
                                      "brightness": {"column": f"ch_{k}_output_v", "full": dimmer_law.LINE_V}},
                                     label="OUT"))
        parts, lines = lab.knob(identity, f"ch_{k}_mode", x + 0.016, cy + 0.006, fz, {
            "control_role": f"ch_{k}_mode", "control_label": "MODE", "law_column": f"ch_{k}_mode",
            "control_positions": list(MODES), "control_sweep_deg": 90.0, "control_step": 1.0,
            "control_value": float(modes[k - 1]), "control_multiplicative": False},
            angle_deg=-45.0 + 45.0 * modes[k - 1])
        m.parts += parts
        m.lines += lines
        breaker = cbin.push_breaker(f"{identity}.breaker_{k}", (x + 0.016, cy - 0.022, fz), (0.0, 0.0, 1.0),
                                    rating_a=int(dimmer_law.BREAKER_A))
        reset = f"ch_{k}_breaker_reset"
        breaker[-1].part_role = "control-button"
        breaker[-1].attributes.update(control_label=f"RESET {k}", control_role=reset, law_column=reset)
        m.parts += breaker
    # the back: an outlet per channel, DMX in and thru, the address, the feed
    back = -0.30
    out = (0.0, 0.0, -1.0)
    xr = -0.19
    for k in range(1, channels + 1):
        rec = cbin.nema_receptacle(f"{identity}.out_{k}", (xr, cy, back), out, amps=20)
        rec[0].attributes.update({"port_role": "dimmer-output", "carries": f"ch_{k}_output_v",
                                  "flow": "out", "circuit": True, "control_label": f"CH {k}"})
        m.parts += rec
        xr += 0.036
    for name, gender, flow in (("dmx_in", "male", "in"), ("dmx_thru", "female", "out")):
        xl = cbin.xlr_jack(f"{identity}.{name}", (xr + 0.006, cy + 0.010, back), out, pins=5, gender=gender,
                           label=name.replace("_", " ").upper())
        xl[0].attributes.update({"port_role": "dmx", "flow": flow, "carries": "dmx_universe"})
        m.parts += xl
        xr += 0.030
    m.parts += panel_adjusters.recessed_dip(f"{identity}.address", (xr - 0.045, cy - 0.022, back), out,
                                            column="dmx_address", label="DMX ADDRESS",
                                            bits=[(address >> b) & 1 for b in range(9)])
    gland = cbin._lathe(f"{identity}.feed_gland", (0.12, cy - 0.012, back), out,
                        [[0.0, 0.0], [0.0, 0.0125], [0.004, 0.0125], [0.004, 0.0110], [0.014, 0.0095],
                         [0.020, 0.0090], [0.020, 0.0]], "black-nylon", role="cable-gland", segments=6,
                        control_label="FEED 50 A")
    cord = cbin._lathe(f"{identity}.feed_cord", (0.12, cy - 0.012, back - 0.020), out,
                       [[0.0, 0.0], [0.0, 0.0085], [0.060, 0.0085], [0.060, 0.0]], "black_matte_paint",
                       segments=20)
    m.parts += [gland, cord]
    board = next(part for part in m.parts if part.identity == f"{identity}.board")
    board.attributes["pcb_machine"] = asdict(pcb_studio.dimmer_board(m))
    import ic_parts
    pins = ic_parts.ROW_DIP_PINS
    position = (board.position[0],board.position[1]+board.half_extent_m[1],board.position[2])
    axis, normal = (1.,0.,0.), (0.,1.,0.)
    socket, seat = ic_parts.zif(f"{identity}.dimmer_socket",position,axis,normal,pins=24,locked=False)
    chip = ic_parts.dip(f"{identity}.dimmer_chip",ic_parts.seat_at(seat,pins),axis,normal,pins=pins,marking="ROW")
    socket[0].attributes["service_chip_socket"] = {"board":board.identity,"chip":chip[0].identity}
    m.parts.extend((*socket,*chip))
    m.lines.append(_contact(f"{identity}.socket_to_board",socket[0].identity,board.identity))
    return m


# ---------------------------------------------------------------------
#  THE FRESNEL
# ---------------------------------------------------------------------
HOUSE_R, HOUSE_L = 0.085, 0.20
LENS_R = 0.055


def fresnel(*, studio_light=None, label="FRESNEL 650", tilt_deg=0.0, flood=0.5):
    """A 650 W tungsten fresnel on its yoke, its lens facing +z, the yoke's
    spigot down. `studio_light` the Studio light it stands for."""
    identity = "fresnel"
    m = _machine(identity, label, "A 650 W tungsten-halogen fresnel: finned lamphouse, stepped lens, barn doors, "
                "focus knob, yoke and spigot, its cord switch and plug.")
    axis = (0.0, math.sin(math.radians(tilt_deg)), math.cos(math.radians(tilt_deg)))
    a = np.asarray(axis)
    centre = np.array([0.0, 0.0, 0.0])
    back = centre - a * 0.5 * HOUSE_L
    prof = [[0.0, 0.0], [0.0, HOUSE_R - 0.012], [0.010, HOUSE_R]]
    for k in range(10):                                    # the cooling fins round the lamphouse
        z = 0.022 + k * 0.012
        prof += [[z, HOUSE_R], [z + 0.002, HOUSE_R + 0.008], [z + 0.005, HOUSE_R + 0.008], [z + 0.007, HOUSE_R]]
    prof += [[HOUSE_L - 0.012, HOUSE_R], [HOUSE_L, HOUSE_R + 0.004], [HOUSE_L, LENS_R + 0.004],
             [HOUSE_L - 0.006, LENS_R + 0.004], [HOUSE_L - 0.006, 0.0]]
    law = {"module": "tungsten_head_law", "stages": ["lamp_port", "lamp", "beam"], "rows": "step",
           "params": {**tungsten_head_law.PARAMS, **({"studio_light": int(studio_light)}
                                                     if studio_light is not None else {})}}
    house = cbin._lathe(f"{identity}.lamphouse", tuple(back), axis, prof, "black_matte_paint",
                        role="housing", segments=48, mass_kg=4.2, law=law,
                        lamp={"watts": tungsten_head_law.RATED_W, "colour_k": tungsten_head_law.RATED_K,
                              **({"studio_light": int(studio_light)} if studio_light is not None else {})})
    m.parts.append(house)
    face = back + a * (HOUSE_L - 0.006)
    lens = [[0.0, 0.0]]
    for k, r in enumerate(np.linspace(LENS_R, 0.012, 7)):     # the fresnel's stepped rings, flat at the back
        lens += [[0.0, r], [0.003 + 0.0008 * k, r - 0.004]] if k < 6 else [[0.0, r], [0.008, 0.0]]
    lens = [[0.0, 0.0], [0.0, LENS_R]] + [[0.003 + 0.0009 * k, r]
                                         for k, r in enumerate(np.linspace(LENS_R - 0.004, 0.0, 8))]
    m.parts.append(cbin._lathe(f"{identity}.lens", tuple(face), axis, lens, "clear-glass", role="emitter",
                               segments=48, emitter={"profile": "tungsten_3200k", "light_group": f"{identity}.beam",
                                                     "column": "light_relative", "colour_column": "colour_k"}))
    m.parts.append(cbin._lathe(f"{identity}.lamp", tuple(face - a * 0.10), axis,
                               [[0.0, 0.0], [0.0, 0.006], [0.030, 0.006], [0.034, 0.0]], "clear-quartz",
                               segments=16, role="lamp"))
    # the barn doors: four leaves hinged on the front ring, opened to `flood`
    u = np.cross(a, [0.0, 1.0, 0.0]); u = u / np.linalg.norm(u)
    v = np.cross(u, a)
    ring = face + a * 0.006
    for name, d, w in (("top", v, u), ("bottom", -v, u), ("left", -u, v), ("right", u, v)):
        open_deg = 20.0 + 50.0 * flood
        n = d * math.cos(math.radians(open_deg)) + a * math.sin(math.radians(open_deg))
        root = ring + d * (HOUSE_R + 0.004)
        leaf_len = 0.10 if name in ("top", "bottom") else 0.07
        centre_leaf = root + n * 0.5 * leaf_len
        m.parts.append(cbin._box(f"{identity}.barn_door_{name}", centre_leaf,
                                 (0.5 * 2 * HOUSE_R * (1.0 if name in ("top", "bottom") else 0.8), 0.5 * leaf_len, 0.0008),
                                 [w, n, np.cross(w, n)], "black_matte_paint", role="barn-door"))
    # the focus knob on the lamphouse's side, the yoke and its lock knob, the spigot
    m.parts.append(cbin._lathe(f"{identity}.focus_knob", tuple(back + a * 0.05 - v * (HOUSE_R + 0.008)), -v,
                               [[0.0, 0.0], [0.0, 0.004], [0.010, 0.004], [0.010, 0.012], [0.026, 0.012],
                                [0.028, 0.0]], "black-nylon", segments=12, role="control-knob",
                               control_role="focus", control_value=float(flood)))
    # the dimmer, on the lamphouse's back: its dial in stops, down to off
    m.parts.append(cbin._lathe(f"{identity}.dimmer", tuple(back + v * 0.02), -a,
                               [[0.0, 0.0], [0.0, 0.004], [0.012, 0.004], [0.012, 0.014], [0.024, 0.014],
                                [0.026, 0.0]], "white-enamel", segments=12, role="control-knob",
                               control_role="dimmer", control_label="DIMMER", law_column="dimmer"))
    for side in (-1.0, 1.0):
        arm_top = centre + u * side * (HOUSE_R + 0.016)
        m.parts.append(cbin._box(f"{identity}.yoke_{'l' if side < 0 else 'r'}", arm_top - [0.0, 0.06, 0.0],
                                 (0.003, 0.075, 0.012), [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]),
                                                         np.array([0, 0, 1.0])], "black_anodize", role="yoke"))
        m.parts.append(cbin._lathe(f"{identity}.yoke_lock_{'l' if side < 0 else 'r'}", tuple(arm_top), u * side,
                                   [[0.0, 0.0], [0.0, 0.006], [0.008, 0.006], [0.008, 0.016], [0.020, 0.016],
                                    [0.022, 0.0]], "black-nylon", segments=10))
    bottom = centre - np.array([0.0, 0.135, 0.0])
    m.parts.append(cbin._box(f"{identity}.yoke_cross", bottom, (HOUSE_R + 0.019, 0.003, 0.012),
                             [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])],
                             "black_anodize", role="yoke"))
    m.parts.append(cbin._lathe(f"{identity}.spigot", tuple(bottom), (0.0, -1.0, 0.0),
                               [[0.0, 0.0], [0.0, 0.0140], [0.012, 0.0140], [0.012, 0.0080], [0.060, 0.0080],
                                [0.062, 0.0]], "aluminium", segments=24, role="stand-spigot"))
    # the cord leaves the lamphouse's back; its in-line switch and plug hang below
    cord_at = back - a * 0.004 - v * 0.03
    m.parts.append(cbin._lathe(f"{identity}.cord_gland", tuple(cord_at), -a,
                               [[0.0, 0.0], [0.0, 0.008], [0.018, 0.005], [0.018, 0.0]], "black-nylon",
                               segments=16))
    sw_at = cord_at - a * 0.06 - np.array([0.0, 0.10, 0.0])
    plug_at = cord_at - a * 0.10 - np.array([0.0, 0.25, 0.0])
    m.parts.append(cbin._tube(f"{identity}.cord", [cord_at - a * 0.018, cord_at - a * 0.05 - np.array([0, 0.03, 0]),
                                                  sw_at + np.array([0, 0.03, 0]), sw_at - np.array([0, 0.03, 0]),
                                                  plug_at + np.array([0, 0.05, 0])],
                              0.0045, "black_matte_paint", role="cord", sides=10))
    plug = cbin.nema_plug(f"{identity}.plug", tuple(cord_at - a * 0.10 - np.array([0.0, 0.25, 0.0])),
                          (0.0, 1.0, 0.0), up=tuple(-a))
    plug[0].attributes.update({"port_role": "lamp-input", "carries": "lamp_voltage_v", "flow": "in",
                               "circuit": True})
    m.parts += plug
    m.parts.append(cbin._box(f"{identity}.cord_switch", tuple(cord_at - a * 0.06 - np.array([0.0, 0.10, 0.0])),
                             (0.012, 0.030, 0.010), [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]),
                                                      np.array([0, 0, 1.0])], "black-nylon",
                             role="control-switch", control_role="lamp_switch", control_value=1.0))
    for p in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.house_to_{p.identity.rsplit('.', 1)[1]}", house.identity, p.identity))
    return m


HOT_LIGHT_PARTS = {
    "dimmer-pack": lambda: dimmer_pack(levels=[0.85, 0.6, 0.3, 1.0], modes=[1, 1, 1, 2], address=1),
    "fresnel": fresnel,
}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("studio-light", HOT_LIGHT_PARTS, make=manufacture.SUPPLIER, version="1", lot="vendor-stock-1", batch="0",
                               made_by="", source="purchased")
