"""The creature view: a rack unit that shows the world through the eyes of any living thing on the map, or its face.

  * Its card holds the Nodus row `SOURCE`. The walker's wire carries every body's place, so the card needs no wire to the
    creatures: `living` says which body each one is and where its eyes are in the body as modelled.
  * Its front is the menu: a lit button for each kind of living thing (the next of its kind at each press), then AUTO (by chance), EYES, FACE and NEXT, and the power.
  * It stands in a small rack behind the coop's service door. A Wi-Fi bridge on the rack and another on the map's service
    cabinet carry its cables; both belong to the coop's saved map and not to the blank level.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from math import pi

import numpy as np

import led_parts
import pcb
from fabricator import _label
from light_table_scene import Placement, yaw
from room_parts import _box

IDENTITY = "creature-view"
SOURCE = "nodus.studio.creature_eyes"
CRYSTAL = "20.000 MHz"
UNITS, BLANKS = 12, (4, 3, 1)
#: with nobody walking for IDLE_S it looks through a creature, each for STAY_S (least, most), by chance
IDLE_S, STAY_S = 20., (6., 24.)
#: the Player Camera's head it steers, and the video feed that shows that head
HEAD, SCREEN = 0, 1
MENU = ("automatic", "eyes", "face", "next")
#: a hen's eyes and the way she looks, as modelled (chicken_coop.hen): ahead of the beak's tip, so she is not in her own view
HEN_EYE, HEN_LOOK, HEN_FACE_M = (0., .392, .292), (0., 0., 1.), .62


def card(name, kinds):
    signal = lambda kind, meaning: pcb.Signal(kind, rate_hz=60., meaning=meaning)    # noqa: E731
    pins = [pcb.Pin("walker", "in", signal("f64", "the walker's eye and heading, then every body's place")),
            pcb.Pin("menu", "in", signal("i64", f"a press: 0 to 3 are {', '.join(MENU)}; 10 and on the next of one of {kinds} kinds; 100 and on one by its number")),
            pcb.Pin("screens", "in", signal("i64", "what each screen shows")),
            pcb.Pin("eyes", "out", signal("f64", "eye, direction and head of the Player Camera")),
            pcb.Pin("shell_selector", "out", signal("i64", "steps of the window's source")),
            pcb.Pin("faces", "out", signal("f64", "each living thing's eye, look, nod, speed, turning and rise"))]
    chip = pcb.Chip("creature_eyes", "nodus", tuple(pins), source=SOURCE, settings={"xtal": True, "clock": CRYSTAL})
    return pcb.Machine(name, [pcb.Board("card", [chip])],
                       [pcb.Connector(pin.name, f"creature_eyes.{pin.name}", kind="wifi") for pin in pins if pin.name != "menu"])


def creature_view(kinds):
    """The 2U unit. A button for each of `kinds` finds the next living thing of that kind, and the one after it when pressed again."""
    import synth_rack_parts as srp
    import server_parts

    m, (cx, cy), face = srp.rack_chassis(IDENTITY, "Creature view", "the world through any living thing's eyes", units=2,
                                         depth=.16, rated_w=9., full=True)

    def button(key, label, x, y, colour, **attributes):
        parts, lines = led_parts.lit_button(IDENTITY, key, x, y, face, colour,
                                            {"control_role": "button", "setting": key, "control_label": label, **attributes},
                                            {"column": f"{key}_lamp", "threshold": .5})
        m.parts += parts
        m.lines += lines
        m.parts.append(_label(f"{IDENTITY}.{key}_label", label, x, y - .0125, face, .0030))

    for k, name in enumerate(kinds):
        button(f"kind_{name}", name.upper(), cx - .175 + k * .040, cy + .018, "green", creature_view_control=f"kind {k}")
    for k, action in enumerate(MENU):
        button(action, {"automatic": "AUTO"}.get(action, action.upper()), cx - .175 + k * .040, cy - .016, "amber",
               creature_view_control=action)
    button("power", "POWER", cx + .180, cy, "red", power_switch=True, control_position="ON")
    m.parts.append(_box(f"{IDENTITY}.card", (-.110, cy - .012, face - .125), (.060, cy - .0104, face - .025), "fr4-laminate",
                        role="circuit-board", pcb_machine=asdict(card(IDENTITY, len(kinds))), creature_view=True))
    m.parts.append(_box(f"{IDENTITY}.card.Y1", (-.070, cy - .0104, face - .085), (-.059, cy - .0069, face - .0804),
                        "nickel-plate", role="pcb-component", component=CRYSTAL,
                        timing_crystal={"reference": "Y1", "frequency": CRYSTAL}))
    server_parts.fit_rj45(m)
    return m


def creature_rack(kinds):
    import crt_bench
    from fab_support import blank

    rows = [[(f"blank_{k}", blank(units, name=f"blank-{k}"))] for k, units in enumerate(BLANKS)]
    rows.append([("creature_view", creature_view(kinds))])
    return crt_bench.racked_bench("coop-service-rack", "Coop service rack", "The coop's own machines, behind its service door.",
                                  UNITS, rows, [], rack_style="open", keep_order=True, mau=False, binder=False, remote_wall=True)


def bridge(peer):
    from fabricator import printer_wifi_router

    m = printer_wifi_router()
    m.label, m.note = "Wi-Fi bridge", f"Ethernet to radio and back: its peer is on {peer}."
    return m


def placements(rack_at, cabinet_top, kinds):
    """The rack, its front to the west, and the two bridges: one on it, one on the map's service cabinet."""
    from rack_parts import rack_height

    x, y, z = rack_at
    turned = yaw(-pi / 2)
    return [Placement("coop_rack", creature_rack(kinds), (x, y, z), turned),
            Placement("coop_bridge", bridge("the map's service cabinet"), (x + .12, y + rack_height(UNITS) + .002, z - .16), turned),
            Placement("cabinet_bridge", bridge("the coop's service rack"), cabinet_top)]


def records(graph, living):
    """The map's lines for the machine that stands in `graph`: its card, and the living things: (name, kind, pose, the eye where the
    body is modelled, its look, how far off its face is seen)."""
    board, = (node["identity"] for node in graph["nodes"] if node.get("creature_view"))
    owner = board.rpartition("/")[0]
    line = [json.dumps("Coop service rack"), json.dumps(f"{owner}/card"), json.dumps("wifi"), IDLE_S, *STAY_S, HEAD, SCREEN]
    yield "map_creature_view " + " ".join(map(str, line))
    for name, kind, pose, eye, look, away in living:
        yield " ".join(map(str, ("map_living", json.dumps(name), kind, pose, *(f"{v:.9g}" for v in (*eye, *look)), away)))


def camera_head(owner, first):
    """The head as the package names it: until the card speaks it looks through the first creature."""
    _, _, _, eye, look, _ = first
    return {"owner": owner, "board": f"{owner}/card", "eye": list(map(float, eye)), "direction": list(map(float, look)),
            "circuit": {"boards": [{"chips": [{"source": "nodus.studio.camera.head"}]}]}}


# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("coop-rack", (IDENTITY,), make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                              made_by=manufacture.FABRICATOR["assembler"])
