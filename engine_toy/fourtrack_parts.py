"""The cassette four-track: a 2U rack multitrack recording four mono tracks on a compact cassette, as a
Portastudio-style deck does, one transport running all four.

Its front: the cassette well (a smoked-glass door over the cassette: its shell, label, hubs and tape window),
then four track strips, each LEVEL and PAN with REC and PLAY under them (a lamp over each), then ALL REC,
ALL PLAY, MASTER and the RUN lamp. Its back, packed on the connector grid: IN 1-4, OUT 1-4 and MIX OUT L, R
(RCA, line level).

Its law is fourtrack_law: the cassette is its medium ("tape": four channels, one per track).
"""
import connector_bin as cbin
import connector_grid
import lab_instrument as lab
import led_parts
import synth_rack_parts as synth
import tone_generator_parts as tone
from fourtrack_law import TRACKS
from light_table_parts import _contact
from machines import MachinePart
from sequencer_parts import _cont

AXIS = (0.0, 0.0, 1.0)
#: a compact cassette (IEC 60094): 100.4 x 63.8 x 12 mm, standing in its well long side across
CASSETTE_HALF = (0.0502, 0.0319, 0.0060)
DOOR_HALF = (0.0545, 0.0345, 0.0015)
#: how far the well's door stands proud of the panel: the cassette's face sits just behind the glass
WELL_PROUD = 0.0080
HUB_PITCH = 0.0420                     # the two hubs' centres apart
HUB_R, HUB_HOLE_R = 0.0068, 0.0040
STRIP_PITCH = 0.056
#: the deck's LINK port (DA-15, the deck's own protocol, as decks' sync ports were): a mixer or another deck on
#: the far end. Two RS-422 pairs, one each way (the mixer's commands in: transport, locate, arm; the deck's status
#: out: tape position, run state, armed tracks), a clock pair (the sample clock, whichever end masters), and an
#: ID line the far end pulls low to say it is there.
LINK_PINOUT = {1: "frame ground", 2: "status out +", 3: "status out -", 4: "command in +", 5: "command in -",
               6: "clock +", 7: "clock -", 8: "signal ground", 9: "link present", 10: "signal ground",
               11: "spare", 12: "spare", 13: "spare", 14: "spare", 15: "frame ground"}

#: the link's wires, by name (the RS-422 frames' fields): the mixer's commands in, the deck's status out
LINK_COMMANDS = ("play", "stop", "arm", "locate", "locate_to")
LINK_STATUS = {"position": "position", "running": "run_lamp", "armed": "link_armed"}


def _box(identity, at, half, material, role="structure", **attrs):
    return MachinePart(identity, "structural-member", tuple(at), tuple(half), mass_kg=0.002,
                       material=material, part_role=role, attributes=dict(attrs))


def _drum(identity, at, radius, length, material, role="structure"):
    return MachinePart(identity, "structural-member", tuple(at), (radius, radius, 0.5 * length), mass_kg=0.001,
                       material=material, part_role=role,
                       attributes={"shape": "drum", "drum_axis": list(AXIS), "drum_radius_m": radius,
                                   "drum_length_m": length})


def cassette_well(identity, x, y, face_z):
    """The cassette well at (x, y) in a panel whose face is at `face_z`: the door (the region a page loads a
    tape through, role media-drive), the cassette seen through it, its eject key. (parts, lines)."""
    # the well: a black surround proud of the panel, the cassette in it, the smoked door over its front
    surround = _box(f"{identity}.tape_well", (x, y, face_z + 0.5 * WELL_PROUD),
                    (DOOR_HALF[0] + 0.002, DOOR_HALF[1] + 0.002, 0.5 * WELL_PROUD), "black_matte_paint")
    door = _box(f"{identity}.tape_door", (x, y, face_z + WELL_PROUD + DOOR_HALF[2]), DOOR_HALF, "smoked-glass",
                "media-drive",
                media={"kind": "compact-cassette", "accepts": ["audio"], "setting": "tape", "channels": TRACKS,
                       "label": "TAPE"})
    z = face_z + WELL_PROUD - CASSETTE_HALF[2] - 0.0012     # the cassette stands just behind the door
    shell = _box(f"{identity}.cassette_shell", (x, y, z), CASSETTE_HALF, "polypropylene-black")
    front = z + CASSETTE_HALF[2]
    label = _box(f"{identity}.cassette_label", (x, y + 0.006, front + 0.0002), (0.044, 0.016, 0.0002), "card-stock",
                 control_label="4 TRACK")
    window = _box(f"{identity}.cassette_window", (x, y + 0.006, front + 0.0004), (0.017, 0.0055, 0.0002),
                  "clear-polycarbonate")
    parts = [door, surround, shell, label, window]
    for side, dx in (("supply", -0.5 * HUB_PITCH), ("takeup", 0.5 * HUB_PITCH)):
        parts += [_drum(f"{identity}.hub_{side}", (x + dx, y + 0.006, front + 0.0005), HUB_R, 0.001, "white-enamel"),
                  _drum(f"{identity}.hub_{side}_hole", (x + dx, y + 0.006, front + 0.0011), HUB_HOLE_R, 0.0004,
                        "black_matte_paint")]
    # the tape's head opening along the cassette's lower edge
    parts.append(_box(f"{identity}.cassette_head_edge", (x, y - CASSETTE_HALF[1] + 0.004, front + 0.0002),
                      (0.032, 0.0035, 0.0002), "black_matte_paint"))
    eject = _box(f"{identity}.tape_eject", (x + DOOR_HALF[0] - 0.010, y - DOOR_HALF[1] - 0.0002,
                                            face_z + WELL_PROUD + 0.0015),
                 (0.0065, 0.0012, 0.0015), "white-enamel", control_label="EJECT")
    parts.append(eject)
    lines = [_contact(f"{identity}.tape_door_holds_{p.identity.rsplit('.', 1)[1]}", door.identity, p.identity)
             for p in parts[1:]]
    return parts, lines


def fourtrack(*, levels=(0.8,) * TRACKS, pans=(-0.6, 0.6, -0.2, 0.2), master=0.8, record=(), play=(),
              rack=True):
    """`levels` and `pans` per track; `record` and `play` the tracks (1 .. 4) latched, or "all"."""
    identity = "cassette-fourtrack"
    rec_all, play_all = record == "all", play == "all"
    params = {"master": float(master), "rec_all": float(rec_all), "play_all": float(play_all),
              **{f"level_{k}": float(levels[k - 1]) for k in range(1, TRACKS + 1)},
              **{f"pan_{k}": float(pans[k - 1]) for k in range(1, TRACKS + 1)},
              **{f"rec_{k}": float(not rec_all and k in record) for k in range(1, TRACKS + 1)},
              **{f"play_{k}": float(not play_all and k in play) for k in range(1, TRACKS + 1)}}
    law = {"module": "fourtrack_law", "stages": ["tracks", "mix"], "rows": "sample", "parameters": params}
    host, (cx, cy), face = synth.rack_chassis(
        identity, "Cassette four-track",
        "Four mono tracks on a compact cassette, one transport: each track's REC records its IN (and monitors "
        "it), its PLAY plays the tape; ALL REC and ALL PLAY take every track at once. OUT 1-4 and a stereo mix "
        "with each track's PAN on the back.",
        units=2, depth=0.24, law=law, rated_w=12.0, rack=rack)
    panel = host.parts[0].identity
    left = cx - synth.PANEL_ROOM_HALF_WIDTH
    well, well_lines = cassette_well(identity, left + 0.012 + DOOR_HALF[0], cy + 0.002, face)
    host.parts += well
    host.lines += [*well_lines, _contact(f"{identity}.panel_holds_tape_door", panel, well[0].identity)]

    knob_y, lamp_y, button_y = cy + 0.012, cy - 0.0095, cy - 0.020
    label_y = knob_y - lab.SCALE_RING[1] - tone.LABEL_GAP - tone.LABEL_HALF[1]
    button_label_y = button_y - lab.SMALL_BUTTON_HALF[1] - tone.LABEL_GAP - tone.LABEL_HALF[1]

    def knob(name, text, x, extra, angle):
        kp, kl = lab.knob(identity, name, x, knob_y, face, {
            "control_role": name, "control_label": text, "label_region": synth._label(x, label_y, face), **extra},
            angle_deg=angle)
        host.parts.extend(kp)
        host.lines.extend([*kl, _contact(f"{identity}.panel_holds_{name}", panel, kp[0].identity)])

    def button(name, text, x, positions, latched, lamp_column, colour, half=lab.SMALL_BUTTON_HALF):
        b = lab.push_button(identity, name, x, button_y, face, {
            "control_role": name, "control_label": text, "law_column": name, "control_step": 1.0,
            "control_multiplicative": False, "control_positions": positions,
            "label_region": synth._label(x, button_label_y, face)}, latched=latched, half=half)
        lamp = led_parts.led(identity, f"{name}_lamp", x, lamp_y, face, colour,
                             {"column": lamp_column, "threshold": 0.5})
        host.parts += [b, lamp]
        host.lines += [_contact(f"{identity}.panel_holds_{name}", panel, b.identity),
                       _contact(f"{identity}.panel_holds_{name}_lamp", panel, lamp.identity)]

    x0 = left + 0.024 + 2 * DOOR_HALF[0]
    for k in range(1, TRACKS + 1):
        a, b = x0 + 0.0145, x0 + 0.0425
        _n, _t, extra, angle = _cont(f"level_{k}", f"LEVEL {k}", 0.0, 1.0, params[f"level_{k}"])
        knob(f"level_{k}", f"LEVEL {k}", a, extra, angle)
        _n, _t, extra, angle = _cont(f"pan_{k}", f"PAN {k}", -1.0, 1.0, params[f"pan_{k}"])
        knob(f"pan_{k}", f"PAN {k}", b, extra, angle)
        button(f"rec_{k}", f"REC {k}", a, ["safe", "ready"], bool(params[f"rec_{k}"]), f"rec_lamp_{k}", "red")
        button(f"play_{k}", f"PLAY {k}", b, ["mute", "play"], bool(params[f"play_{k}"]), f"play_lamp_{k}",
               "green")
        x0 += STRIP_PITCH
    a, b = x0 + 0.012, x0 + 0.040
    button("rec_all", "ALL REC", a, ["safe", "ready"], rec_all, "run_lamp", "red", half=lab.BUTTON_HALF)
    button("play_all", "ALL PLAY", b, ["stop", "play"], play_all, "run_lamp", "green", half=lab.BUTTON_HALF)
    _n, _t, extra, angle = _cont("master", "MASTER", 0.0, 1.0, master)
    knob("master", "MASTER", a, extra, angle)
    run = led_parts.led(identity, "run", b, knob_y, face, "amber", {"column": "run_lamp", "threshold": 0.5},
                        label="RUN")
    host.parts.append(run)
    host.lines.append(_contact(f"{identity}.panel_holds_run_lamp", panel, run.identity))
    if b + lab.BUTTON_HALF[0] > cx + synth.PANEL_ROOM_HALF_WIDTH - 0.004:
        raise ValueError(f"{identity}: its front runs past the panel's edge")

    # the back, packed: each track's IN and OUT and the stereo mix on RCA, and the same connections again on BNC
    # (wired in parallel: either jack of a pair is the same input or output), then the LINK port
    sockets = []
    for kind, tag, title in (("rca", "", ""), ("bnc", "_bnc", " BNC")):
        colour = (lambda c: f"rca:{c}") if kind == "rca" else (lambda c: "bnc")
        sockets += [*((f"in_{k}_input{tag}", f"IN {k}", f"in_{k}", "in", f"TRACK IN{title}", colour("black"))
                      for k in range(1, TRACKS + 1)),
                    *((f"out_{k}_output{tag}", f"OUT {k}", f"out_{k}", "out", f"TRACK OUT{title}", colour("black"))
                      for k in range(1, TRACKS + 1)),
                    (f"mix_left_output{tag}", "L", "mix_left", "out", f"MIX OUT{title}", colour("white")),
                    (f"mix_right_output{tag}", "R", "mix_right", "out", f"MIX OUT{title}", colour("red"))]
    host.parts += connector_grid.rear_grid(host, identity, sockets, titled=True, dense=True)
    import automation
    back = automation._back(host)
    spot = automation._free_spot(host, back, half=(0.0196, 0.0064))
    if spot is None:
        raise ValueError(f"{identity}: no room on the back for its LINK port")
    lx, ly, lz = spot
    link = cbin.dsub(f"{identity}.link", (lx, ly, lz), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="A",
                     gender="female", mount="panel", pinout=LINK_PINOUT)
    link[0].part_role = "link-port"
    link[0].attributes.update({"control_label": "LINK", "protocol": "four-track link (proprietary, RS-422)",
                               "link": {"to": "mixer", "commands": ["play", "stop", "locate", "arm"],
                                        "status": ["position", "run_lamp", *(f"take_{k}_armed"
                                                                            for k in range(1, TRACKS + 1))]}})
    # the wires the link carries, by name: a mixer's deck port names the same wires
    link[0].attributes["law_ports"] = [
        *({"name": w, "carries": f"link_{w}", "flow": "in"} for w in LINK_COMMANDS),
        *({"name": w, "carries": c, "flow": "out"} for w, c in LINK_STATUS.items())]
    host.parts += link
    host.lines.append(_contact(f"{identity}.back_holds_link", back.identity, link[0].identity))
    # the tape's record head: the take, the columns a host writes to the cassette's four channels
    well[0].attributes["law_ports"] = [{"name": f"take_{k}", "carries": f"take_{k}", "flow": "out"}
                                       for k in range(1, TRACKS + 1)]
    import back_panel
    back_panel.fit(host)                                # the back's jacks on their board, its ribbon to the main board
    return host


FOURTRACK_PARTS = {"cassette-fourtrack": fourtrack}
