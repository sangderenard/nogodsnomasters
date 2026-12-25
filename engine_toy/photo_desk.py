"""The Bright Studio's photo desk: a player stands at it and orders square-on photographs of any machine in the house.

  * DESK: a small top on four legs, its end to the studio's west wall towards the front, so whoever stands at it looks
    down the room at the set.
  * SERVER: a small case under it (photo-server) holding the card with two chips, both Nodus rows: `photo_desk`
    (`SOURCE`) and `studio_lights`, the levels of the studio's lamps from their own dials; its supply is cooling_parts' power bay behind the mains inlet, its cord in the studio's west wall
    receptacle (`install_cord`).
  * KEYS: eight push buttons in a row (`BUTTONS`), each wired to the chip's pin of its own setting.
  * SCREEN: the desk's monitor.

`survey` reads off the placed house what the desk's row needs of its studio: the free floor, the set, and the lens.
"""
from __future__ import annotations

from dataclasses import asdict

import numpy as np

import connector_bin as cbin
import lab_instrument as lab
import print_labels
from dyno_desk import readout
from light_table_parts import _machine
from light_table_scene import Placement, compose
from room_parts import _box

WIDTH, DEPTH, TOP = .80, .45, .74
END_GAP = .01           # the desk's end off the west wall
FROM_FRONT = 1.70       # the desk's rear edge back from the studio's front wall: before it, the player and the curtain
SOURCE = "nodus.studio.photo_desk"
CRYSTAL = "16 MHz"
RATED_W = 65.           # the server's nameplate draw
PIXELS = (960, 600)
ROOM = "photo_studio"
UNIT_MARGIN = .25       # a studio unit's middle off a wall, the paper, the curtain or this desk
# (setting, label), left to right
BUTTONS = (("prev", "PREV"), ("next", "NEXT"), ("rack", "RACK"), ("side", "SIDE"), ("place", "PLACE"),
           ("shoot", "SHOOT"), ("all", "ALL"), ("clear", "CLEAR"))


def photo_keys():
    """The keypad console: its case and the buttons in one row, each with its name under it."""
    identity = "photo-keys"
    m = _machine(identity, "Photo desk keys", "Orders the photo desk's photographs.")
    half, depth = (.19, .035), .055
    m.parts.extend(lab.hull(identity, half, depth))
    front = next(p for p in m.parts if p.identity.endswith(".front_panel"))
    y, face = front.position[1], front.position[2]
    for k, (name, label) in enumerate(BUTTONS):
        x = .045 * (k - .5 * (len(BUTTONS) - 1))
        m.parts.append(lab.push_button(identity, name, x, y + .006, face, {
            "control_role": "photo-command", "setting": name, "control_label": label,
            "control_positions": ["ready", "sent"], "photo_desk_control": name}))
        m.parts.append(print_labels.decal(f"{identity}.{name}_label", label, (x, y - .014, face + .0004),
                                          (1, 0, 0), (0, 0, 1), .006, ink="silkscreen"))
    return m


def server_card(name: str = "photo-server"):
    """The server's card: one board with the desk's Nodus row, each button on the pin of its setting, and the lamps'."""
    import pcb

    pins = tuple(pcb.Pin(button, "in", pcb.Signal("bool", rate_hz=60., meaning="pressed")) for button, _ in BUTTONS)
    chip = pcb.Chip("photo_desk", "nodus", pins, source=SOURCE, settings={"xtal": True, "clock": CRYSTAL})
    text = lambda meaning: pcb.Signal("bool", 4096, 1, 1., meaning)    # noqa: E731
    lamps = pcb.Chip("studio_lights", "nodus", (pcb.Pin("circuit_levels", "in", text("what each lamp's circuit delivers")),
                                                pcb.Pin("lamp_levels", "out", text("the light each lamp gives"))),
                     source="nodus.studio.lights", settings={"xtal": True, "clock": CRYSTAL})
    return pcb.Machine(name, [pcb.Board("card", [chip, lamps])],
                       [pcb.Connector(button, f"photo_desk.{button}", f"photo-keys.button_{button}", "panel-control")
                        for button, _ in BUTTONS])


def photo_server():
    """The server box: a case, its mains inlet and switch, the power bay behind them, and the card beside it."""
    from cooling_parts import fit_power

    identity = "photo-server"
    m = _machine(identity, "Photo desk server", "Holds the photo desk's card.")
    half, depth = (.15, .06), .12
    m.parts.extend(lab.hull(identity, half, depth))
    hx, hy, _ = lab.case_half(half, depth)
    m.parts.extend(lab.power_inlet(identity, hx - .03, lab.FOOT_HEIGHT + hy, depth, rated_w=RATED_W))
    fit_power(m)
    floor = lab.FOOT_HEIGHT + lab.SHEET + .008
    card = _box(f"{identity}.card", (-hx + .008, floor, -.05), (-hx + .074, floor + .0016, .07), "fr4-laminate",
                role="circuit-board", pcb_machine=asdict(server_card(identity)), photo_desk=True)
    m.parts.append(card)
    m.parts.append(_box(f"{identity}.card.Y1", (-hx + .02, floor + .0016, .04), (-hx + .031, floor + .0051, .0446),
                        "nickel-plate", role="pcb-component", component=CRYSTAL,
                        timing_crystal={"reference": "Y1", "frequency": CRYSTAL}))
    return m


def _moved(parts, offset):
    offset = np.asarray(offset, float)
    for part in parts:
        part.position = tuple((np.asarray(part.position, float) + offset).tolist())
        for port in part.ports:
            port.position = np.asarray(port.position, float) + offset
    return parts


def photo_desk():
    """The desk with its keys on it and its server under it, the rear left corner at the origin, the player at +z.

    One machine, so the card under the top and the buttons on it are one scope: the card's connectors name them."""
    m = _machine("photo-desk", "Photo desk", "Orders square-on photographs of the house's machines.")
    m.parts.extend((
        _box("photo-desk.top", (0, TOP - .03, 0), (WIDTH, TOP, DEPTH), "studio-oak"),
        _box("photo-desk.cable_tray", (.06, TOP - .13, .02), (WIDTH - .06, TOP - .115, .09), "galvanized-steel",
             role="cable-tray")))
    for i, (x, z) in enumerate(((.035, .035), (.035, DEPTH - .035), (WIDTH - .035, .035),
                                (WIDTH - .035, DEPTH - .035))):
        m.parts.append(_box(f"photo-desk.leg_{i}", (x - .02, 0, z - .02), (x + .02, TOP - .03, z + .02),
                            "galvanized-steel"))
    # the keys first: their front panel is the face the desk's controls are read on
    for machine, at in ((photo_keys(), (WIDTH / 2, TOP, .36)), (photo_server(), (WIDTH / 2, 0, .16))):
        m.parts.extend(_moved(machine.parts, at))
        m.lines.extend(machine.lines)
    return m


def placements(x, z):
    """The desk and its screen, the desk's rear left corner at (x, z) in the studio's frame."""
    return (
        Placement("photo_desk", photo_desk(), (x, 0, z)),
        Placement("photo_screen", readout("photo-screen", "Photo desk screen", {"photo_desk": True},
                                          width=.24, height=.15, pixels=PIXELS), (x + WIDTH / 2, TOP, z + .12)),
    )


def install_cord(document):
    """The server's mains cord, from its inlet to the studio's west wall receptacle, and the circuit it closes.

    Nothing to do in a house without the desk or without that receptacle (no house wiring)."""
    from rack_power import _route_cord

    nodes = {node["identity"]: node for node in document["nodes"]}
    inlet = nodes.get(f"{ROOM}/photo_desk/photo-server.power_inlet")
    socket = nodes.get(f"branch_wiring/{ROOM}_receptacle/recessed-box.socket_-1")
    if inlet is None or socket is None:
        return
    branch, = (row for row in document["house_electrical"]["branches"] if row["room"] == ROOM)
    out = np.asarray(branch["outlet_normal"], float)
    centre = np.asarray(socket["reference_position"], float)
    slot = np.asarray(nodes[socket["identity"] + ".slot_hot"]["reference_position"], float)
    face = centre + out * np.dot(slot - centre, out)
    back = np.array((0., 0., -1.))
    mouth = np.asarray(inlet["reference_position"], float) + back * inlet["body_half_extent_m"][2]
    machine = _machine("photo-cord", "Photo desk cord", "The photo server's cord to the studio's west wall.")
    machine.parts.extend(cbin.nema_plug("photo-cord.wall_plug", face, out))
    machine.parts.extend(cbin.iec_c13("photo-cord.socket", mouth, back))
    floor = document["rooms"][ROOM]["at_m"][1]
    cord = _route_cord("photo-cord.cord", mouth + back * (cbin.C13_NOSE_LEN + cbin.MAINS_GRIP_LEN +
                                                          cbin.MAINS_RELIEF_LEN),
                       face + out * .064, floor_y=floor + .0045, slack=.08)
    machine.parts.append(cord)
    for part in machine.parts:
        part.attributes["home_room"] = ROOM
    added = compose([Placement("photo_desk_cord", machine, (0, 0, 0))])
    document["nodes"].extend(added["nodes"])
    document["edges"].extend(added["edges"])
    document["edges"].extend({"identity": f"home-service/{ROOM}/photo_desk/{core}", "a": socket["identity"],
                              "b": inlet["identity"], "in_view": False, "constraint": "electrical-service",
                              "transport_domain": "electrical", "circuit_identity": branch["id"], "conductor": core,
                              "jacket": "photo_desk_cord/photo-cord.cord"}
                             for core in ("line", "neutral", "protective-earth"))


def _box_of(node):
    centre = np.asarray(node["reference_position"], float)
    extent = np.abs(np.asarray(node.get("box_axes", np.eye(3)), float)).T @ np.asarray(node["body_half_extent_m"], float)
    return centre - extent, centre + extent


def studio_floor(graph):
    """survey's "room" alone: the studio's free floor and set, from the placed house."""
    nodes = {node["identity"]: node for node in graph["nodes"]}

    def boxes(*prefixes):
        found = [_box_of(node) for name, node in nodes.items()
                 if name.startswith(prefixes) and "body_half_extent_m" in node]
        if not found:
            raise ValueError(f"The photo desk's studio has no {' or '.join(prefixes)}")
        return np.min([low for low, _ in found], axis=0), np.max([high for _, high in found], axis=0)

    room = graph["rooms"][ROOM]
    floor, height = float(room["at_m"][1]), float(room["size_m"][1])
    desk = boxes(f"{ROOM}/photo_desk/photo-desk.top")
    curtain = boxes(f"{ROOM}/bay_curtain/")
    top = boxes(f"{ROOM}/product_stage/product-stage.top")
    west = float(room["at_m"][0])
    east = west + float(room["size_m"][0])
    if any(name.startswith("studio_arch/studio-arch.pier_") for name in nodes):
        east = float(boxes("studio_arch/studio-arch.pier_")[0][0])
    left = float(desk[1][0]) + UNIT_MARGIN
    right = east - UNIT_MARGIN
    # the hung paper only: its floor run lies flat and is stood on
    back = float(_box_of(nodes[f"{ROOM}/shell/photo-studio-shell.sweep"])[1][2]) + UNIT_MARGIN
    front = float(curtain[0][2]) - UNIT_MARGIN
    stage = .5 * (top[0] + top[1])
    width, depth = float(top[1][0] - top[0][0]), float(top[1][2] - top[0][2])
    return {
        "floor": floor, "ceiling": floor + height, "left": left, "right": right, "back": back, "front": front,
        "stage_x": float(stage[0]), "stage_z": float(stage[2]), "table_height": float(top[1][1]) - floor,
        "table_width": width, "table_depth": depth,
        # the table waits in the front corner away from the desk, behind what the camera sees
        "aside_x": right - width / 2, "aside_z": front - depth / 2}


def survey(graph):
    """What the desk's row needs of its studio, from the placed house: {"room": photo_room's numbers, "lens":
    photo_lens's}, in the house's coordinates and metres (the lens in mm).

    The floor a unit's middle may stand on is a rectangle UNIT_MARGIN inside the desk's near end (west), the arch's
    piers (east), the hung paper (back) and the bay's curtain (front). The set is the stage table's top. The lens and
    gate are the studio heads' own: they look through the Camera instrument's optics (`camera_optics`), whose gate is
    the back it starts on."""
    result = {"room": studio_floor(graph)}
    optics = next((node["camera_optics"] for node in graph["nodes"] if node.get("camera_optics")), None)
    if optics:
        from examples.meowdoku.marble_camera_back import BACK_PRESETS      # turing's, as the packager reads it

        gate = BACK_PRESETS[optics["backs"][len(optics["backs"]) // 2]]
        result["lens"] = {"shortest_mm": float(min(optics["focal_mm"])), "longest_mm": float(max(optics["focal_mm"])),
                          "gate_width_mm": 1000. * gate[0], "gate_height_mm": 1000. * gate[1],
                          "nearest_m": float(min(optics["focus_m"]))}
    return result


def panel_screens(graph):
    """Every monitor glass that names what it shows: its face in the house, its pixels and whose picture it is."""
    screens = []
    for node in graph["nodes"]:
        if node.get("part_role") != "monitor-glass" or not node.get("monitor_shows"):
            continue
        right, up, normal = np.asarray(node.get("box_axes", np.eye(3)), float)
        half = node["body_half_extent_m"]
        centre = np.asarray(node["reference_position"], float) + normal * half[2]
        screens.append({"identity": node["identity"], "center": centre.tolist(), "right": right.tolist(),
                        "up": up.tolist(), "half": [float(half[0]), float(half[1])],
                        "pixels": list(node["monitor_pixels"]),
                        "shows": "photo_desk" if node["monitor_shows"].get("photo_desk")
                        else node["monitor_shows"].get("object", "")})
    return screens
