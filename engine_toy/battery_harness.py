"""A home-made 48 V string: four car batteries on a tray beside a rack, in
series on post clamps, and the harness to its UPS's external battery port.

The harness (cable_factory): three short jumpers, each a 6 AWG cable from
one battery's + post to the next one's - post, both clamps' barrels aiming
back and the cable looping between them; the + lead from the string's last
+ post through a 60 A MIDI fuse within a hand's width of the post; the -
lead from the first - post; both leads behind the rack and in at its open
back to one grey SB50 housing mated on the UPS's EXT BATTERY port.

`bank_and_harness(doc)` places it all from where the rack's ports are (a
racked_bench `extras`). `ExternalString` / `ExternalPacks` are what the UPS's
port sees: groups of batteries in parallel, each its cells (one batched
battery_cells.CellBank) plus its copper (the harness's schema).
`pack_cables(doc, n)` cables racked expansion packs (battery_pack) to the
port, chained.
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


def _housing(doc, house):
    """An SB50 housing on a back panel: (its face centre, its outward axis, {"+": (contact identity, face
    point), "-": ...})."""
    nodes = {n["identity"]: n for n in doc["nodes"]}
    axis = np.asarray(house["keyed_axis"], float)           # into the machine
    face = np.asarray(house["reference_position"], float) - axis * 0.5 * cbin.SB50["length"]
    contacts = {}
    for k, polarity in ((1, "+"), (0, "-")):                # the red-lead side is +
        ident = f"{house['identity']}.contact_{k}"
        c = np.asarray(nodes[ident]["reference_position"], float)
        c = c - axis * (c - face) @ axis                    # onto the face
        contacts[polarity] = (ident, c)
    return face, -axis, contacts


def _port(doc):
    """The UPS's EXT BATTERY housing in the rack (as _housing)."""
    house = next((n for n in doc["nodes"] if n["identity"].endswith(".external_battery")
                  and n.get("part_role") == "dc-connector"), None)
    if house is None:
        raise ValueError("the rack has no UPS with an external battery port")
    return _housing(doc, house)


def last_open_port(doc):
    """The SB50 a new battery goes on: the last racked pack's CHAIN if packs are chained on the UPS, else the
    UPS's own EXT BATTERY housing."""
    packs = sorted({n["identity"].split("/")[0] for n in doc["nodes"]
                    if n.get("part_role") == "dc-connector" and n["identity"].startswith("pack_")})
    if packs:
        return next(n for n in doc["nodes"] if n.get("part_role") == "dc-connector"
                    and n["identity"].startswith(f"{packs[-1]}/") and n["identity"].endswith(".sb50_1"))
    return None


def bank_and_harness(doc, *, count=4, gauge=6, fuse=60, port=None):
    """The placements: the tray and its batteries to the rack's right on the floor, the harness. `port`: the
    SB50 housing node the harness plugs into (last_open_port), or the UPS's EXT BATTERY."""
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
    face, out_axis, contacts = _port(doc) if port is None else _housing(doc, port)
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


class ExternalBatteries:
    """PROTOTYPE: what is on a UPS's EXT BATTERY port (ups_circuit.UPS(external=...)): groups in parallel,
    each batteries in series and the copper between them and the port (cells, cables and contacts from the
    harness's schema). All the batteries' cells are rows of one CellBank (the batched cell law). source() is
    what the port sees: (open circuit, ohms); draw(amps, dt) shares the port's current among the groups by
    their open circuits and resistances, and steps every cell by its group's current (+ discharging)."""

    def __init__(self, groups, soc=1.0):
        self.groups = [dict(g) for g in groups]           # {"batteries": [(name, kind)], "ohm": copper}
        self.bank = battery_cells.CellBank()
        for g in self.groups:
            for name, kind in g["batteries"]:
                self.bank.add(name, battery_cells.BATTERIES[kind], soc)

    def _group(self, g):
        v = sum(self.bank.open_circuit(n) for n, _k in g["batteries"])
        r = sum(battery_cells.BATTERIES[k].r_ohm for _n, k in g["batteries"]) + g["ohm"]
        return v, r

    def source(self):
        vr = [self._group(g) for g in self.groups]
        conductance = sum(1.0 / r for _v, r in vr)
        return float(sum(v / r for v, r in vr) / conductance), float(1.0 / conductance)

    def draw(self, amps, dt):
        vr = [self._group(g) for g in self.groups]
        conductance = sum(1.0 / r for _v, r in vr)
        port = (sum(v / r for v, r in vr) - amps) / conductance
        currents = {}
        for g, (v, r) in zip(self.groups, vr):
            for name, _k in g["batteries"]:
                currents[name] = (v - port) / r
        self.bank.step(currents, dt)
        return currents


def copper(schema, cables=None):
    """A harness's copper and contacts (ohm), all its cables' elements or those named."""
    return sum(e["ohm"] for c in schema["cables"] if cables is None or c["name"] in cables for e in c["elements"])


def ExternalString(schema, count=4, kind="car-group-31", soc=1.0):
    """The car battery string: one group, `count` batteries in series, the harness's copper."""
    return ExternalBatteries([{"batteries": [(f"battery_{k}", kind) for k in range(count)],
                               "ohm": copper(schema)}], soc)


def ExternalPacks(schema, models, soc=1.0):
    """Rack packs chained on the port: pack k's group is its battery and every cable between it and the UPS
    (pack_cable_0 .. pack_cable_k)."""
    return ExternalBatteries([{"batteries": [(f"pack_{k}", model)],
                               "ohm": copper(schema, {f"pack_cable_{j}" for j in range(k + 1)})}
                              for k, model in enumerate(models)], soc)


def pack_cables(doc, count, *, gauge=6):
    """The SB50 jumper cables of `count` racked packs (placed "pack_0".."pack_{count-1}"): the UPS's port to
    pack 0's TO UPS, each pack's CHAIN to the next one's TO UPS. Each a red and a black conductor with an SB50
    housing mated at each end, looping out behind the rack."""
    houses = {n["identity"]: n for n in doc["nodes"] if n.get("part_role") == "dc-connector"}

    def pack_house(k, index):
        return next(n for i, n in houses.items() if i.startswith(f"pack_{k}/") and i.endswith(f".sb50_{index}"))

    ends = [(_port(doc), pack_house(0, 0))] + [(_housing(doc, pack_house(k - 1, 1)), pack_house(k, 0))
                                              for k in range(1, count)]
    cables, plugs = [], []
    for k, (a, house_b) in enumerate(ends):
        b = _housing(doc, house_b)
        name = f"pack_cable_{k}"
        for side, (face, axis, _c) in (("a", a), ("b", b)):
            plugs += cbin.anderson_sb50(f"{name}.sb50_{side}", face, axis, colour="grey", gauge_awg=gauge,
                                        cable=False)
        for polarity, colour, lift in (("+", "red", 0.0), ("-", "black", 0.012)):
            la = a[2][polarity][1] + a[1] * cbin.SB50["length"]
            lb = b[2][polarity][1] + b[1] * cbin.SB50["length"]
            out = 0.09 + lift
            route = [la + a[1] * out, lb + b[1] * out]
            cables.append(cf.build(cf.CableSpec(
                f"{name}{'+' if polarity == '+' else '-'}", cf.Conductor(name, gauge, colour),
                (cf.End("sb50-contact", tuple(la), tuple(a[1]), a[2][polarity][0], polarity),
                 cf.End("sb50-contact", tuple(lb), tuple(b[1]), b[2][polarity][0], polarity)),
                route=route)))
            cables[-1].schema["name"] = name                # both conductors are the one cable's
    harness = cf.Harness("pack_cables", cables, connectors=plugs)
    return [Placement("pack_cables", harness.machine("Battery pack cables"), (0.0, 0.0, 0.0))]


def harness_schema(doc_or_machine):
    """The harness's schema off a composed rack (its battery_harness machine's record)."""
    for n in doc_or_machine.build_graph()["nodes"] if hasattr(doc_or_machine, "build_graph") else doc_or_machine["nodes"]:
        h = n.get("harness_schema")
        if isinstance(h, dict):
            return h
    raise ValueError("no battery harness here")
