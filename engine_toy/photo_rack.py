"""The Bright Studio's photo rack: the sync and the power of the photographic lamps, and the cameras' link.

  * SYNC: the 2U sync distributor (flash_parts), an output for each flash head. Its card holds the Nodus row `SOURCE`: the
    photo desk's shutter goes through it, so the heads whose toggles are up fire and settle before the picture is taken.
    TEST fires them without a picture.
  * POWER: a 1U unit of eight lit switches, one for each lamp, in the order of the floor strip's outlets. A multicore
    takes the eight circuits to the strip (studio_cords), where the lamps are plugged in.
  * CAMERAS: the broadcast head's CCU and the camera Wi-Fi router (camera_link), on the fibre to PLAYER CAMERA.

It stands against the west wall between the set and the photo desk, its front to the room, its units at a player's hand.
"""
from __future__ import annotations

from dataclasses import asdict
from math import pi

import numpy as np

import connector_bin as cbin
from light_table_scene import Placement, yaw
from photo_desk import CRYSTAL, ROOM
from room_parts import _box

IDENTITY = "studio-photo-rack"
SOURCE = "nodus.studio.photo_sync"
UNITS, BLANKS = 16, (4, 4, 2)          # blanks under the units bring them to 0.6 .. 0.75 m
AT = (.79, 3.60)                       # the rack's front face and its middle, off the west wall and the front datum
#: the sync's outputs, in order: the flash heads, by their unit in studio_cords.LAMPS
FLASHES = ("ceiling", "fill", "kicker_left", "kicker_right", "stage")
FRESNELS = ("key_left", "key_right", "background")  # dimmer channels 1, 2, 3
MULTIPIN = "photo-power.multipin"
LOOM_RADIUS = .011                     # the multicore's jacket


def sync_card(name):
    """The sync's card: the shutter in and out, and every toggle and the TEST button on a pin of its own."""
    import pcb

    pressed = lambda meaning: pcb.Signal("bool", rate_hz=60., meaning=meaning)    # noqa: E731
    pins = [pcb.Pin("sync_in", "in", pressed("the shutter's order")), pcb.Pin("test", "in", pressed("pressed"))]
    pins += [pcb.Pin(f"out_{k + 1}", "out", pressed(f"fires the {unit} head")) for k, unit in enumerate(FLASHES)]
    chip = pcb.Chip("photo_sync", "nodus", tuple(pins), source=SOURCE, settings={"xtal": True, "clock": CRYSTAL})
    return pcb.Machine(name, [pcb.Board("card", [chip])],
                       [pcb.Connector(f"output_{k + 1}", f"photo_sync.out_{k + 1}", kind="controller")
                        for k in range(len(FLASHES))])


def photo_sync():
    """The sync distributor with its card, its toggles and TEST named for the rack's row."""
    from flash_parts import sync_distributor

    m = sync_distributor(outputs=len(FLASHES), rack=True)
    m.label = "Photo sync"
    for part in m.parts:
        name = part.identity.rsplit(".", 1)[-1]
        if name == "button_test":
            part.attributes["photo_rack_control"] = "test"
        elif name.startswith("out_") and name.endswith("_enabled"):
            part.attributes["photo_rack_control"] = name.removesuffix("_enabled")
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    y, z = front.position[1], front.position[2]
    card = _box(f"{m.identity}.card", (-.150, y + .012, z - .150), (.020, y + .0136, z - .040), "fr4-laminate",
                role="circuit-board", pcb_machine=asdict(sync_card(m.identity)), photo_rack=True)
    m.parts.append(card)
    m.parts.append(_box(f"{m.identity}.card.Y1", (-.110, y + .0136, z - .100), (-.099, y + .0171, z - .0954),
                        "nickel-plate", role="pcb-component", component=CRYSTAL,
                        timing_crystal={"reference": "Y1", "frequency": CRYSTAL}))
    return m


def photo_power():
    """The eight lamps' switches, and one multicore socket on the back for their circuits."""
    from fab_support import switched_pdu

    m = switched_pdu(name="photo-power", on=tuple(range(8)))
    m.label, m.note = "Photo power", "Eight lit switches, one for each photographic lamp."
    sockets = [p for p in m.parts if ".socket_" in p.identity]
    held = {p.identity for p in sockets}
    centre = np.mean([p.position for p in sockets if p.identity.count(".") == 1], axis=0)
    m.parts = [p for p in m.parts if p.identity not in held]
    m.lines = [line for line in m.lines if line.a not in held and line.b not in held]
    for part in m.parts:
        name = part.identity.rsplit(".", 1)[-1]
        if name.startswith("button_outlet_"):
            part.attributes["photo_rack_control"] = "lamp_" + name.removeprefix("button_outlet_")
    m.parts.append(cbin._lathe(MULTIPIN, centre, (0., 0., -1.),
                               [[0., 0.], [0., .0165], [.014, .0165], [.014, .0145], [.004, .0145], [.004, 0.]],
                               "nickel-plate", role="mains-multipin", circuits=8, amps=15.))
    return m


def photo_rack():
    import crt_bench
    from fab_support import blank
    from hot_light_parts import dimmer_pack

    import camera_link

    rows = [[(f"blank_{k}", blank(units, name=f"blank-{k}"))] for k, units in enumerate(BLANKS[:-1])]
    # the cameras' units take the upper blank's four: a 1U blank, the router, the broadcast head's CCU
    rows[-1:] = [[("blank_1", blank(1, name="blank-1"))], [("camera_router", camera_link.fibre_router())],
                 [("camera_ccu", camera_link.camera_ccu())]]
    rows += [[("photo_power", photo_power())], [("photo_sync", photo_sync())]]
    rows.append([("dimmer", dimmer_pack(levels=[.5, .5, .5, 0.], modes=[1, 1, 1, 0]))])
    return crt_bench.racked_bench(IDENTITY, "Photo rack", "The studio lamps' sync and power, and the cameras' CCU and router.", UNITS, rows, [],
                                  rack_style="open", keep_order=True, mau=False, binder=False, remote_wall=True)


def placement():
    x, z = AT
    return Placement("photo_rack", photo_rack(), (x, 0., z), yaw(pi / 2))


def survey(graph, lamps):
    """What the rack's row needs of the house: its card, and each switch's lamp (studio_property.studio_lamps) with the
    sync output that fires it, 0 for none. None in a house without the rack."""
    from studio_cords import LAMPS

    board = next((node["identity"] for node in graph["nodes"] if node.get("photo_rack")), None)
    if board is None:
        return None
    rows = []
    for unit, placed in LAMPS:
        scope = f"{ROOM}/{placed.removesuffix('_head')}"
        group, = (lamp["group"] for lamp in lamps if lamp["group"] in (scope, f"{scope}/modifier", f"{scope}_modifier"))
        rows.append({"group": group, "output": FLASHES.index(unit) + 1 if unit in FLASHES else 0})
    return {"board": board, "lamps": rows,
            "fresnel_channels": {f"{ROOM}/{lamp}": channel for channel, lamp in enumerate(FRESNELS, start=1)}}
