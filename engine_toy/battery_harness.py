"""A home-made 48 V string: four car batteries on a tray beside a rack, in
series on post clamps, and the harness to its UPS's external battery port.

The harness (cable_factory): three short jumpers, each a 6 AWG cable from
one battery's + post to the next one's - post, both clamps' barrels aiming
back and the cable looping between them; the + lead from the string's last
+ post through a 60 A MIDI fuse within a hand's width of the post; the -
lead from the first - post; both leads behind the rack and in at its open
back to one grey SB50 housing mated on the UPS's EXT BATTERY port.

`bank_and_harness(doc)` places it all from where the rack's ports are (a
racked_bench `extras`). `string_source(harness, bank)` is what the string
looks like from the UPS's port: its open-circuit volts and its resistance,
cells (battery_cells.CellBank) plus copper (the harness's schema).
"""
from __future__ import annotations

import numpy as np

import battery_cells
import cable_factory as cf
import car_battery as cb
import connector_bin as cbin
from light_table_scene import Placement

#: the clear space between the rack's side and the tray, the run's height
#: behind the rack, its distance behind the rack's back
GAP, RUN_Y, BEHIND = 0.06, 0.10, 0.05
#: a battery turned end for end: its posts toward the rack's back
TURNED = ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0))


def _box(doc):
    pts = np.array([n["reference_position"] for n in doc["nodes"]])
    half = np.array([n.get("body_half_extent_m", (0, 0, 0)) for n in doc["nodes"]])
    return (pts - half).min(axis=0), (pts + half).max(axis=0)


def _port(doc):
    """The UPS's EXT BATTERY housing in the rack: (its face centre, its outward axis, {"+": contact, "-":
    contact} identities and face points)."""
    nodes = {n["identity"]: n for n in doc["nodes"]}
    house = next((n for n in doc["nodes"] if n["identity"].endswith(".external_battery")
                  and n.get("part_role") == "dc-connector"), None)
    if house is None:
        raise ValueError("the rack has no UPS with an external battery port")
    axis = np.asarray(house["keyed_axis"], float)           # into the UPS
    face = np.asarray(house["reference_position"], float) - axis * 0.5 * cbin.SB50["length"]
    contacts = {}
    for k, polarity in ((1, "+"), (0, "-")):                # the panel's red-lead side is +
        ident = f"{house['identity']}.contact_{k}"
        c = np.asarray(nodes[ident]["reference_position"], float)
        c = c - axis * (c - face) @ axis                    # onto the face
        contacts[polarity] = (ident, c)
    return face, -axis, contacts


def bank_and_harness(doc, *, count=4, gauge=6, fuse=60):
    """The placements: the tray and its batteries to the rack's right on the floor, the harness."""
    lo, hi = _box(doc)
    tray, batteries = cb.battery_bank(count)
    span = (count - 1) * cb.PITCH + cb.WIDTH + 0.024
    centre = np.array((hi[0] + GAP + 0.5 * span, 0.0, lo[2] + 0.5 * cb.LENGTH + 0.04))
    out = [Placement("battery_tray", tray, tuple(centre.tolist()))]
    flip = np.asarray(TURNED)
    posts = []
    for name, battery, offset in batteries:
        at = centre + offset
        out.append(Placement(name, battery, tuple(at.tolist()), rotation=TURNED))
        local = cb.post_points()
        posts.append({p: flip @ local[p] + at for p in local})
    back = lo[2] - BEHIND
    rear = np.array((0.0, 0.0, -1.0))
    cables = []
    for k in range(count - 1):                              # the jumpers: k's + to k+1's -
        a, b = posts[k]["+"], posts[k + 1]["-"]
        mid = 0.5 * (a + b) + np.array((0.0, 0.030, -0.055))
        cables.append(cf.build(cf.CableSpec(
            f"jumper_{k}", cf.Conductor("jumper", gauge, "black"),
            (cf.End("post-clamp", tuple(a), tuple(a + rear), f"battery_{k}/battery-{k}.plus.terminal", "+"),
             cf.End("post-clamp", tuple(b), tuple(b + rear), f"battery_{k + 1}/battery-{k + 1}.minus.terminal", "-")),
            route=[mid])))
    face, out_axis, contacts = _port(doc)
    leave = {p: c + out_axis * cbin.SB50["length"] for p, (_i, c) in contacts.items()}
    for polarity, post, colour, lift in (("-", posts[0]["-"], "black", 0.0), ("+", posts[-1]["+"], "red", 0.014)):
        name = "lead_plus" if polarity == "+" else "lead_minus"
        k = 0 if polarity == "-" else count - 1
        tail = leave[polarity]
        route = [post + np.array((0.0, -0.06, -0.12)), np.array((post[0], RUN_Y + lift, back - lift)),
                 np.array((tail[0], RUN_Y + lift, back - lift)), tail + out_axis * 0.06 + (0.0, 0.0, 0.0)]
        cables.append(cf.build(cf.CableSpec(
            name, cf.Conductor(name, gauge, colour),
            (cf.End("post-clamp", tuple(post), tuple(post + rear),
                    f"battery_{k}/battery-{k}.{'plus' if polarity == '+' else 'minus'}.terminal", polarity),
             cf.End("sb50-contact", tuple(tail), tuple(out_axis), contacts[polarity][0], polarity)),
            route=route, inlines=[cf.Inline("midi-fuse", 0.10, fuse)] if polarity == "+" else [])))
    # the harness's own SB50, mated face to face on the port
    plug = cbin.anderson_sb50("harness.sb50", face, out_axis, colour="grey", gauge_awg=gauge, cable=False)
    harness = cf.Harness("battery_harness", cables, connectors=plug)
    out.append(Placement("battery_harness", harness.machine("48 V battery harness"), (0.0, 0.0, 0.0)))
    return out


def string_source(schema: dict, bank: battery_cells.CellBank, count=4):
    """The string as the UPS's port sees it: (open-circuit volts, series resistance): each battery's open
    circuit and internal resistance from the cell law's state, the harness's copper and contacts (its schema,
    as the harness machine carries it)."""
    names = [f"battery_{k}" for k in range(count)]
    ocv = sum(bank.open_circuit(n) for n in names)
    cells = sum(b.r_ohm for n, b, _first, _rows in bank.batteries if n in names)
    copper = sum(e["ohm"] for c in schema["cables"] for e in c["elements"])
    return float(ocv), float(cells + copper)


class ExternalString:
    """PROTOTYPE: the string on a UPS's EXT BATTERY port (ups_circuit.UPS(external=...)): its batteries' cells
    in one CellBank (the batched cell law), its harness's schema. source() is what the port sees; draw(amps,
    dt) steps every cell by the string's current (+ discharging)."""

    def __init__(self, schema: dict, count=4, kind="car-group-31", soc=1.0):
        self.schema, self.count = schema, count
        self.bank = battery_cells.CellBank()
        for k in range(count):
            self.bank.add(f"battery_{k}", battery_cells.BATTERIES[kind], soc)

    def source(self):
        return string_source(self.schema, self.bank, self.count)

    def draw(self, amps, dt):
        self.bank.step({f"battery_{k}": amps for k in range(self.count)}, dt)


def harness_schema(doc_or_machine):
    """The harness's schema off a composed rack (its battery_harness machine's record)."""
    for n in doc_or_machine.build_graph()["nodes"] if hasattr(doc_or_machine, "build_graph") else doc_or_machine["nodes"]:
        h = n.get("harness_schema")
        if isinstance(h, dict):
            return h
    raise ValueError("no battery harness here")
