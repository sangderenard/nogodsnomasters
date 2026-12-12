"""The tape-sync mixer: a 2U unit that runs four cassette four-tracks from one panel and mixes them.

Its front, left to right: the COUNTER (the SELECT deck's tape position, seconds, on an LCD like the clock's), then
a strip for each deck (LEVEL and PAN; PLAY, STOP and ARM with the deck's RUN and ARM lamps above them), then the
master section (SELECT, LOCATE TO and MASTER; ALL PLAY, ALL STOP and LOCATE).
Its back: a LINK socket for each deck (the four-track's own DA-15, its proprietary RS-422 link: the mixer's
commands out, the deck's position and lamps back, so a LINK cable is the only wire a deck's transport needs), each
deck's stereo mix in on BNC (from the deck's MIX OUT), and the mix out on BNC and RCA in parallel.
"""
import automation
import connector_bin as cbin
import connector_grid
import lab_instrument as lab
import lcd_digits
import led_parts
import synth_rack_parts as synth
import tape_mixer_law as law_
import tone_generator_parts as tone
from fourtrack_parts import LINK_COMMANDS, LINK_PINOUT, LINK_STATUS
from light_table_parts import _contact
from machines import MachinePart
from sequencer_parts import _cont, _sw

AXIS = (0.0, 0.0, 1.0)
DECKS = law_.DECKS
STRIP_PITCH = 0.062
LINK_HALF = (0.0196, 0.0064)


def _counter_glyphs(seconds):
    """The LCD's seven slots (five whole, two decimal), leading zeros blank."""
    text = f"{seconds:08.2f}".replace(".", "")
    return text[:5].lstrip("0").rjust(5) + text[5:]


def tape_mixer(*, levels=(0.8,) * DECKS, pans=(0.0,) * DECKS, master=0.8, select=1, locate_to=0.0, play=(),
               arm=(), all_play=False, rack=True):
    """`levels`, `pans` per deck; `play` and `arm` the decks (1 .. 4) latched; `select` the deck on the COUNTER;
    `locate_to` the LOCATE point (s)."""
    identity = "tape-mixer"
    params = {"master": float(master), "select": float(select), "locate_to": float(locate_to),
              "all_play": float(all_play),
              **{f"level_{d}": float(levels[d - 1]) for d in range(1, DECKS + 1)},
              **{f"pan_{d}": float(pans[d - 1]) for d in range(1, DECKS + 1)},
              **{f"play_{d}": float(d in play) for d in range(1, DECKS + 1)},
              **{f"arm_{d}": float(d in arm) for d in range(1, DECKS + 1)}}
    law = {"module": "tape_mixer_law", "stages": ["transport", "mix"], "rows": "sample", "parameters": params}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Tape-sync mixer",
        "Four cassette four-tracks run from one panel over their LINK cables (play, stop, arm, locate; their "
        "position and lamps back) and mixed: each deck's stereo mix in, its LEVEL and PAN, MIX out.",
        units=2, depth=0.20, law=law, rated_w=8.0, rack=rack)
    panel = host.parts[0].identity
    left = cx - synth.PANEL_ROOM_HALF_WIDTH
    knob_y, lamp_y, button_y = cy + 0.012, cy - 0.0095, cy - 0.020
    label_y = knob_y - lab.SCALE_RING[1] - tone.LABEL_GAP - tone.LABEL_HALF[1]
    button_label_y = button_y - lab.SMALL_BUTTON_HALF[1] - tone.LABEL_GAP - tone.LABEL_HALF[1]

    # the COUNTER
    rx, ry = left + 0.006 + tone.READOUT_HALF[0] + tone.BEZEL, cy + 0.004
    half = tone.READOUT_HALF
    lcd = MachinePart(f"{identity}.readout", "structural-member", (rx, ry, face + 0.0005), (*half, 0.0005),
                      mass_kg=0.004, material="lcd-reflector", part_role="readout",
                      attributes={"readout": {"setting": "counter", "law_column": "counter", "integer_digits": 5,
                                              "decimal_digits": 2, "unit": "s", "label": "COUNTER"}})
    glass = MachinePart(f"{identity}.readout_glass", "structural-member", (rx, ry, face + 0.0020),
                        (*half, 0.00035), mass_kg=0.003, material="crt-glass", part_role="structure")
    rim_half = [half[0] + tone.BEZEL, half[1] + tone.BEZEL]
    rim = MachinePart(f"{identity}.readout_bezel", "structural-member", (rx, ry, face), (*rim_half, 0.002),
                      mass_kg=0.003, material="black_matte_paint", part_role="structure",
                      attributes={"shape": "rounded-loft", "loft_normal": list(AXIS), "loft_u": [1.0, 0.0, 0.0],
                                  "loft_half_m": rim_half, "loft_radius_m": 0.002,
                                  "loft_profile_m": [[0.0, 0.0], [0.001, 0.002], [0.003, 0.002]]})
    digits = lcd_digits.digit_parts(identity, rx, ry, face, _counter_glyphs(0.0))
    host.parts += [lcd, glass, rim, *digits]
    host.lines += [_contact(f"{identity}.readout_holds_{p.identity.rsplit('.', 1)[1]}", lcd.identity, p.identity)
                   for p in digits]
    host.lines += [_contact(f"{identity}.panel_holds_readout", panel, rim.identity),
                   _contact(f"{identity}.readout_stack", rim.identity, lcd.identity),
                   _contact(f"{identity}.readout_cover", lcd.identity, glass.identity)]

    def knob(spec, x):
        name, text, extra, angle = spec
        kp, kl = lab.knob(identity, name, x, knob_y, face, {
            "control_role": name, "control_label": text, "label_region": synth._label(x, label_y, face), **extra},
            angle_deg=angle)
        host.parts.extend(kp)
        host.lines.extend([*kl, _contact(f"{identity}.panel_holds_{name}", panel, kp[0].identity)])

    def button(name, text, x, positions, latched, lamp=None):
        b = lab.push_button(identity, name, x, button_y, face, {
            "control_role": name, "control_label": text, "law_column": name, "control_step": 1.0,
            "control_multiplicative": False, "control_positions": positions,
            "label_region": synth._label(x, button_label_y, face)}, latched=latched, half=lab.SMALL_BUTTON_HALF)
        host.parts.append(b)
        host.lines.append(_contact(f"{identity}.panel_holds_{name}", panel, b.identity))
        if lamp:
            column, colour = lamp
            led = led_parts.led(identity, f"{name}_lamp", x, lamp_y, face, colour,
                                {"column": column, "threshold": 0.5})
            host.parts.append(led)
            host.lines.append(_contact(f"{identity}.panel_holds_{name}_lamp", panel, led.identity))

    x0 = left + 0.088
    for d in range(1, DECKS + 1):
        knob(_cont(f"level_{d}", f"LEVEL {d}", 0.0, 1.0, params[f"level_{d}"]), x0 + 0.016)
        knob(_cont(f"pan_{d}", f"PAN {d}", -1.0, 1.0, params[f"pan_{d}"]), x0 + 0.046)
        button(f"play_{d}", f"PLAY {d}", x0 + 0.010, ["stop", "play"], bool(params[f"play_{d}"]),
               (f"run_lamp_{d}", "green"))
        button(f"stop_{d}", f"STOP {d}", x0 + 0.031, ["", "stop"], False)
        button(f"arm_{d}", f"ARM {d}", x0 + 0.052, ["safe", "ready"], bool(params[f"arm_{d}"]),
               (f"arm_lamp_{d}", "red"))
        x0 += STRIP_PITCH
    a, b, c = x0 + 0.014, x0 + 0.042, x0 + 0.070
    knob(_sw("select", "SELECT", [str(d) for d in range(1, DECKS + 1)], select - 1, 90.0), a)
    knob(_cont("locate_to", "LOCATE TO", 0.0, 600.0, locate_to, step=1.0), b)
    knob(_cont("master", "MASTER", 0.0, 1.0, master), c)
    button("all_play", "ALL PLAY", a, ["stop", "play"], all_play)
    button("all_stop", "ALL STOP", b, ["", "stop"], False)
    button("locate", "LOCATE", c, ["", "locate"], False)
    if c + 0.012 > cx + synth.PANEL_ROOM_HALF_WIDTH:
        raise ValueError(f"{identity}: its front runs past the panel's edge")

    # the back: the four LINK sockets in a block above the mains end, then each deck's mix in and the mix out
    # (BNC and RCA in parallel) on the connector grid beside them
    back = automation._back(host)
    bx, by, bz = back.position
    bhx, bhy, bhz = back.half_extent_m
    face_z = bz - bhz
    for d in range(1, DECKS + 1):
        col, row = (d - 1) % 2, (d - 1) // 2
        spot = (bx + bhx - 0.048 - 0.050 * col, by + bhy - 0.016 - 0.018 * row, face_z - 0.0023)
        link = cbin.dsub(f"{identity}.link_{d}", spot, (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="A",
                         gender="female", mount="panel", pinout=LINK_PINOUT)
        link[0].part_role = "link-port"
        link[0].attributes.update({
            "control_label": f"LINK {d}", "protocol": "four-track link (proprietary, RS-422)",
            "label_region": {"center_m": [spot[0], spot[1] - 0.0095, face_z - 0.0002],
                             "half_extent_m": list(tone.LABEL_HALF), "normal": [0.0, 0.0, -1.0]},
            "law_ports": [*({"name": w, "carries": f"link_{d}_{w}", "flow": "out"} for w in LINK_COMMANDS),
                          # the deck's status arrives a frame late, as the link's serial frames do
                          *({"name": w, "carries": f"deck_{d}_{w}", "flow": "in", "delay_frames": 1}
                            for w in LINK_STATUS)]})
        host.parts += link
        host.lines.append(_contact(f"{identity}.back_holds_link_{d}", back.identity, link[0].identity))
    sockets = [*((f"deck_{d}_{side}_input", f"{d} {side[0].upper()}", f"deck_{d}_{side}", "in", "DECK IN", "bnc")
                 for d in range(1, DECKS + 1) for side in ("left", "right")),
               ("mix_left_output", "L", "mix_left", "out", "MIX OUT", "bnc"),
               ("mix_right_output", "R", "mix_right", "out", "MIX OUT", "bnc"),
               ("mix_left_output_rca", "L", "mix_left", "out", "MIX OUT RCA", "rca:white"),
               ("mix_right_output_rca", "R", "mix_right", "out", "MIX OUT RCA", "rca:red")]
    host.parts += connector_grid.rear_grid(host, identity, sockets, titled=True, dense=True)
    return host


TAPE_MIXER_PARTS = {"tape-mixer": tape_mixer}


def link_cable(doc, deck, mixer, d):
    """A LINK cable (cable_factory, DA-15 plugs both ends, the panels' opposite genders) from the four-track placed
    as `deck` to the tape mixer placed as `mixer`'s LINK `d`, run down behind the stack."""
    import numpy as np
    import cable_factory as cf
    from light_table_scene import Placement

    def mouth(placement, ident):
        node = next(n for n in doc["nodes"] if n.get("part_role") == "link-port"
                    and n["identity"].startswith(f"{placement}/") and n["identity"].endswith(ident))
        a = np.asarray(node["sheet_axis"], float)
        return np.asarray(node["reference_position"], float) - a * float(node["sheet_half_length_m"]), -a, \
            node["connector_gender"], node["identity"]

    other = {"male": "female", "female": "male"}
    a_at, a_out, a_g, a_id = mouth(deck, ".link")
    b_at, b_out, b_g, b_id = mouth(mixer, f".link_{d}")
    behind = min(a_at[2], b_at[2]) - 0.06 - 0.01 * d
    route = [a_at + a_out * 0.05, (a_at[0], a_at[1], behind), (b_at[0], b_at[1], behind), b_at + b_out * 0.05]
    name = f"link_{d}"
    cable = cf.build(cf.CableSpec(
        name, cf.Conductor(name, 24, "black"),
        (cf.End("da15-plug", tuple(a_at), tuple(a_out), f"{deck}.link", gender=other[a_g]),
         cf.End("da15-plug", tuple(b_at), tuple(b_out), f"{mixer}.link_{d}", gender=other[b_g])),
        route=[np.asarray(p, float) for p in route]))
    m = cf.Harness(name, [cable]).machine(f"LINK {d}")
    from machines import MachineLine
    # the run: the cable joins the two LINK connectors, so each wire they both name is one law wire
    m.lines.append(MachineLine(f"{name}.run", m.parts[0].identity, m.parts[-1].identity,
                               constraint="flexible-cable", radius=0.003, circuit_identity=name,
                               material="pvc-insulation",
                               attributes={"transport_domain": "signal-electrical", "cable": "LINK (DA-15)",
                                           "connects": [a_id, b_id]}))
    return Placement(name, m, (0.0, 0.0, 0.0))


def tape_bench(decks=2, cabled=True):
    """The tape mixer with `decks` cassette four-tracks stacked on it on a bench, each deck's LINK cabled to the
    mixer's LINK of its number and its MIX OUT patched into the mixer's DECK IN."""
    import fourtrack_parts
    from crt_bench import stacked_bench
    stack = [("mixer", tape_mixer(play=tuple(range(1, decks + 1)), rack=False))]
    stack += [(f"deck_{d}", fourtrack_parts.fourtrack(rack=False)) for d in range(1, decks + 1)]
    patches = [(f"deck_{d}_{side}", f"deck_{d}/cassette-fourtrack.mix_{side}_output_bnc.centre",
                f"mixer/tape-mixer.deck_{d}_{side}_input.centre", 0.4)
               for d in range(1, decks + 1) for side in ("left", "right")]
    return stacked_bench(
        "tape-bench", "Tape bench",
        f"The tape-sync mixer with {decks} cassette four-tracks on it: each deck's LINK cabled to the mixer, its "
        "stereo mix into the mixer's DECK IN.",
        stack, patches, cabled=cabled,
        extras=lambda doc: [link_cable(doc, f"deck_{d}", "mixer", d) for d in range(1, decks + 1)])


TAPE_MIXER_PARTS["tape-bench"] = tape_bench
