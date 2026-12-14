"""The rack's earth: the straps and leads that bond it, and its solve.

Every mains-powered instrument has its ground terminals on its back
(lab_instrument.ground_block): a green CHASSIS screw, bonded inside to its
inlet's earth pin and never optional, and a COMMON screw, its signal
circuits' common, which its ground mode joins to the chassis (linked by
default; lifted or floating as studio gear and floating-output generators
offer). The rack has an earth bar on its rear right rail
(rack_parts.earth_bar), a tap at every unit and a main stud at its foot.

Assembled with its cables (crt_bench.racked_bench), the rack is bonded by
default: a green/yellow 12 AWG strap from every instrument's CHASSIS screw
to the bar's tap nearest it (`earth_straps`), and a lead from the bar's
main stud to the strip's earth screw (`earth_bond`), both routed Machine
cables whose copper comes from their routed length.

`earth_circuit` is then the network, from the placed conductors: wall earth
(the reference), the strip's own cord's earth core, the strip's earth bus,
the bond, the bar, each chassis on its cord's earth core (plus its internal
bond) and its strap, each common on its chassis through its mode's
components, every patch cable's shield between the commons it joins (an
instrument with no ground terminals, the passive A/B switch, is a node of
its own its shields meet at).

The running rack solves that network itself: ground_law is the network as
a compiled nodal law, every admittance a column. `wire_ground` only writes
the columns' values from the placed conductors when the rack is assembled
(slot k is the instrument on outlet k); `set_ground_mode`, `unstrap` and
`unpatch` change values, as a user flipping a mode or pulling a strap or a
cable does at run time. `solve_earth` solves the network directly with
circuit_graph: the reference the compiled law is checked against.
"""
from __future__ import annotations

import math

import numpy as np

import ground_law
import lab_instrument as lab
import power_strip_law
from circuit_graph import Branch, assemble
from light_table_cabling import _routed_lead, authored
from rack_power import _copper, plugged

#: the strip's own cord to the wall: 2 m of 14 AWG, its earth core
STRIP_CORD_EARTH_OHM = 2.0 * 0.00828
#: a strap's and the bond's gauge
STRAP_AWG = 12
#: a patch cable's shield: RG-58/U braid, about 16 mohm a metre, and the
#: two mated BNC shells
COAX_SHIELD_OHM_PER_M, BNC_SHELL_OHM = 0.0161, 0.002
#: two chassis closer than this (their extents' gap) sit touching: their stray capacitance couples them
TOUCHING_M = 0.006
#: a screw terminal's contact
TERMINAL_OHM = 0.0005
REFERENCE = "wall_earth"


def _ports(doc):
    return {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}


def _role(port):
    return port.get("port_role", port.get("role"))


def _service():
    # the earth conductor of the rack's single-phase service: it carries no
    # load current
    return authored({"identity": "rack.mains", "arrangement": "single-phase",
                     "line_voltage_v": 120.0, "frequency_hz": 60.0, "line_neutral_voltage_v": 120.0},
                    "electrical-service", "The rack's protective earth, bonding its frame and chassis")


def ground_blocks(doc):
    """{placement: block node} of every instrument's ground terminals."""
    return {n["placement"]: n for n in doc["nodes"] if n.get("part_role") == "ground-terminal-block"
            and n.get("placement")}


def strap_patches(doc):
    """[(strap name, chassis contact, tap contact)]: each instrument's
    CHASSIS screw to the bar's tap nearest it in height."""
    ports = _ports(doc)
    taps = [p for p in ports.values() if _role(p) == "rack-ground"]
    if not taps:
        return []
    out = []
    for p in ports.values():
        if _role(p) != "ground-chassis":
            continue
        placement = p["identity"].split("/", 1)[0]
        tap = min(taps, key=lambda t: abs(t["position"][1] - p["position"][1]))
        out.append((f"earth_strap_{placement}", p, tap))
    return out


#: an earth lead's ends: insulated ring lugs for its gauge (12 AWG: yellow,
#: 12-10), sat on the panel under each screw's head, the wire leaving the
#: lug's barrel along the panel toward the lead's other end
LUG_GAUGE = "12-10"
LUG_REACH = 0.0026 + 0.0045 + 0.0100      # past the stud's hole to the barrel's end (connector_bin)


def _lugged(identity, port, toward, stud="#10"):
    """The ring lug on `port` (a screw's contact) and the port as the wire
    leaves its barrel: (lug parts, moved port)."""
    import connector_bin as cbin
    n = np.asarray(port["direction"], np.float64)
    n /= np.linalg.norm(n)
    at = np.asarray(port["position"], np.float64)
    d = np.asarray(toward, np.float64) - at
    a = d - n * float(d @ n)                        # along the panel, toward the far end
    if np.linalg.norm(a) < 1e-9:
        a = np.cross(n, (1.0, 0.0, 0.0)) if abs(n[0]) < 0.9 else np.cross(n, (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    seat = at - n * 0.0010                          # under the head, on its washer
    parts = cbin.ring_terminal(identity, seat, a, n, gauge=LUG_GAUGE, stud=stud)
    moved = dict(port, position=tuple((seat + a * (cbin.STUDS[stud] + LUG_REACH) + n * 0.0003).tolist()))
    return parts, moved



def _earth_lead(name, a, b, *, slack_fraction, boxes):
    """A green earth lead from screw contact `a` to `b`, ring-lugged both ends."""
    stud = lambda p: "1/4" if _role(p) == "rack-earth-stud" else "#10"     # noqa: E731
    lug_a, a2 = _lugged(f"{name}.lug_a", a, b["position"], stud(a))
    lug_b, b2 = _lugged(f"{name}.lug_b", b, a["position"], stud(b))
    lead = _routed_lead(name, {"protective-earth": a2}, {"protective-earth": b2}, ("protective-earth",),
                        slack_fraction=slack_fraction, floor_y=None, temperature_c=20.0,
                        service=_service(), sector="home", awg=STRAP_AWG, preview_radius_m=0.0022,
                        boxes=boxes)
    for line in lead.lines:
        line.material = "pvc-green"
    if _role(a) == "ground-chassis":
        lug_a[0].attributes.update(connected_to=a["identity"], service_connector="earth",
                                   direction=list(a["direction"]))
    lead.parts += [*lug_a, *lug_b]
    return lead


def earth_straps(doc, boxes=()):
    """[(name, routed strap)] for every strap patch."""
    return [(name, _earth_lead(name, a, b, slack_fraction=0.18, boxes=boxes))
            for name, a, b in strap_patches(doc)]


def earth_bond(doc, boxes=()):
    """(name, routed lead) from the bar's main stud to the strip's earth
    screw, or None if the rack has no bar or no strip."""
    ports = _ports(doc)
    stud = next((p for p in ports.values() if _role(p) == "rack-earth-stud"), None)
    strip = next((p for p in ports.values() if _role(p) == "strip-earth"), None)
    if stud is None or strip is None:
        return None
    return ("earth_bond", _earth_lead("earth_bond", stud, strip, slack_fraction=0.25, boxes=boxes))


def _lead_ohm(doc, name):
    """A routed lead's earth copper, from its placed run, or None."""
    for e in doc.get("edges", ()):
        if e["identity"].startswith(f"{name}/") and e.get("conductors"):
            return _copper(e, "protective-earth")
    return None


def _shield_runs(doc):
    """[(cable name, placement a, placement b, shield ohm)] for every BNC
    patch cable, from the sockets its run connects."""
    part_of = {p["identity"]: p["part"] for n in doc["nodes"] for p in n.get("ports", ())}
    nodes = {n["identity"]: n for n in doc["nodes"]}
    runs = []
    for e in doc.get("edges", ()):
        if e.get("cable") != "RG-58 coax" or not e.get("connects"):
            continue
        jacks = [part_of[c] for c in e["connects"]]
        ohm = COAX_SHIELD_OHM_PER_M * float(e.get("cable_length_m", 1.0)) + 2 * BNC_SHELL_OHM
        runs.append([e["identity"].split("/", 1)[0], jacks, ohm])
    # a patch panel's couplers are isolated feed-throughs: the two cables on
    # a coupler's front and back are one shield from instrument to instrument
    at = {j: r for r in runs for j in r[1]}
    out, done = [], set()
    for r in runs:
        if id(r) in done:
            continue
        name, (a, b), ohm = r
        chain = [r]
        for side in (0, 1):
            j = (a, b)[side]
            for _ in range(8):
                twin = (nodes.get(j) or {}).get("feeds_through")
                if not twin:
                    break
                other = at.get(j.rsplit(".", 1)[0] + "." + twin)
                if other is None or other in chain:
                    j = None
                    break
                chain.append(other)
                j = next(x for x in other[1] if x != j.rsplit(".", 1)[0] + "." + twin)
            if side == 0:
                a = j
            else:
                b = j
        for c in chain:
            done.add(id(c))
        if a is None or b is None:
            continue
        out.append((name, a.split("/", 1)[0], b.split("/", 1)[0], sum(c[2] for c in chain) + 2 * BNC_SHELL_OHM * (len(chain) - 1)))
    return out


def _extent(doc, placement):
    """a placement's chassis extent (lo, hi) from its parts."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for n in doc["nodes"]:
        if n.get("placement") == placement and "body_half_extent_m" in n:
            p, h = np.asarray(n["reference_position"], float), np.asarray(n["body_half_extent_m"], float)
            lo, hi = np.minimum(lo, p - h), np.maximum(hi, p + h)
    return lo, hi


def neighbours(doc, placements):
    """the pairs of `placements` whose chassis sit touching (a unit above another in the rack): their gap in y
    under TOUCHING_M and their footprints overlapping in x and z."""
    ext = {pl: _extent(doc, pl) for pl in placements}
    out = set()
    pls = sorted(placements)
    for i, a in enumerate(pls):
        for b in pls[i + 1:]:
            (la, ha), (lb, hb) = ext[a], ext[b]
            gap = max(lb[1] - ha[1], la[1] - hb[1])
            if gap < TOUCHING_M and min(ha[0], hb[0]) > max(la[0], lb[0]) and min(ha[2], hb[2]) > max(la[2], lb[2]):
                out.add((a, b))
    return out


def earth_circuit(doc, faults=None, outlet_v=None):
    """(circuit, injections, slots): the rack's earth network from the
    placed conductors (see the module's note). `slots` {outlet k:
    placement}; the injections are the leakage and faults at `outlet_v`
    {k: volts} (power_strip_law's wall volts by default) and `faults`
    {placement: amps}, phase-referenced to the line."""
    faults = faults or {}
    blocks = ground_blocks(doc)
    cords = plugged(doc)
    slots = {k: pl for pl, (k, _run) in cords.items()}
    w = 2.0 * math.pi * lab.MAINS_HZ
    elements = [Branch("strip_cord_earth", REFERENCE, "strip_earth", "resistor", STRIP_CORD_EARTH_OHM)]
    bond = _lead_ohm(doc, "earth_bond")
    if bond is not None:
        elements.append(Branch("earth_bond", "strip_earth", "rack_bar", "resistor", bond + 2 * TERMINAL_OHM))
    chassis = lambda pl: f"chassis@{pl}"   # noqa: E731
    common = lambda pl: f"common@{pl}"     # noqa: E731
    injections = {}
    v_default = power_strip_law.PARAMS["wall_v"]
    for pl, block in blocks.items():
        terms = block["ground_terminals"]
        if pl in cords:
            k, run = cords[pl]
            elements.append(Branch(f"{pl}.cord_earth", chassis(pl), "strip_earth", "resistor",
                                   _copper(run, "protective-earth") + terms["bond_ohm"]))
            v = (outlet_v or {}).get(k, v_default)
            injections[chassis(pl)] = injections.get(chassis(pl), 0j) + 1j * w * terms["leakage_f"] * v
            # the Y-capacitor's own admittance to the line's reference (earth): its Norton form
            elements.append(Branch(f"{pl}.y_capacitor", chassis(pl), REFERENCE, "capacitor", terms["leakage_f"]))
        strap = _lead_ohm(doc, f"earth_strap_{pl}")
        if strap is not None:
            elements.append(Branch(f"{pl}.strap", chassis(pl), "rack_bar", "resistor",
                                   strap + 2 * TERMINAL_OHM))
        for j, (kind, value) in enumerate(lab.ground_common_components(terms["mode"])):
            elements.append(Branch(f"{pl}.common_{j}", common(pl), chassis(pl), kind, value))
        if pl in faults:
            injections[chassis(pl)] = injections.get(chassis(pl), 0j) + complex(faults[pl])
    for name, a, b, ohm in _shield_runs(doc):
        ends = [common(p) if p in blocks else f"shells@{p}" for p in (a, b)]
        if ends[0] != ends[1]:
            elements.append(Branch(f"{name}.shield", ends[0], ends[1], "resistor", ohm))
    # what couples them to the room: each chassis's and passive box's stray capacitance to earth, the frame's
    # to the floor, and two touching chassis's to each other (ground_law's STRAY_F, JUNCTION_F, RACK_F, NEIGHBOUR_F)
    nodes = {n for e in elements for n in (e.tail, e.head)} - {REFERENCE}
    for n in sorted(nodes):
        if n.startswith("chassis@"):
            elements.append(Branch(f"{n}.stray", n, REFERENCE, "capacitor", ground_law.STRAY_F))
        elif n.startswith("shells@"):
            elements.append(Branch(f"{n}.stray", n, REFERENCE, "capacitor", ground_law.JUNCTION_F))
        elif n == "rack_bar":
            elements.append(Branch("rack_frame.stray", n, REFERENCE, "capacitor", ground_law.RACK_F))
    for a, b in sorted(neighbours(doc, [pl for pl in blocks if chassis(pl) in nodes])):
        elements.append(Branch(f"{a}__{b}.stray", chassis(a), chassis(b), "capacitor", ground_law.NEIGHBOUR_F))
    circuit, _ = assemble("rack-earth", elements)
    return circuit, injections, slots


def ground_law_node(doc):
    return next((n for n in doc["nodes"] if (n.get("law") or {}).get("module") == "ground_law"), None)


def slots_of(doc):
    """({outlet k: placement}, {junction j: placement}): which instrument
    each of ground_law's chassis/common and junction nodes is."""
    blocks = ground_blocks(doc)
    slots = {k: pl for pl, (k, _run) in plugged(doc).items() if pl in blocks}
    passive = sorted({p for _n, a, b, _o in _shield_runs(doc) for p in (a, b) if p not in blocks})
    if len(passive) > ground_law.JUNCTIONS:
        raise ValueError(f"{len(passive)} instruments without ground terminals carry shields; "
                         f"ground_law has {ground_law.JUNCTIONS} junctions")
    return slots, dict(enumerate(passive))


def _law_node_name(placement, slots, junctions):
    for k, pl in slots.items():
        if pl == placement:
            return f"common_{k}"
    for j, pl in junctions.items():
        if pl == placement:
            return f"junction_{j}"
    return None


def wire_ground(doc):
    """Write the rack's earth network's values into ground_law's columns on
    the strip's earth bus (in place), from the placed conductors: each
    cord's earth copper and inside bond, each strap's copper (fitted), the
    bond lead's, each instrument's ground mode and leakage, each patched
    cable's shield. Values only: the law solves the network itself, every
    ground row. Returns that node, or None."""
    node = ground_law_node(doc)
    if node is None:
        return None
    params = node["law"].setdefault("parameters", {})
    params.update({k: v for k, v in ground_law.PARAMS.items() if k not in params})
    slots, junctions = slots_of(doc)
    blocks, cords = ground_blocks(doc), plugged(doc)
    w = 2.0 * math.pi * lab.MAINS_HZ
    params["strip_cord_earth_s"] = 1.0 / STRIP_CORD_EARTH_OHM
    bond = _lead_ohm(doc, "earth_bond")
    params["earth_bond_s"] = 0.0 if bond is None else 1.0 / (bond + 2 * TERMINAL_OHM)
    for k in range(ground_law.OUTLETS):
        pl = slots.get(k)
        terms = blocks[pl]["ground_terminals"] if pl else None
        strap = _lead_ohm(doc, f"earth_strap_{pl}") if pl else None
        params[f"outlet_{k}_earth_s"] = (1.0 / (_copper(cords[pl][1], "protective-earth") + terms["bond_ohm"])
                                         if pl else 0.0)
        params[f"strap_{k}_s"] = 0.0 if strap is None else 1.0 / (strap + 2 * TERMINAL_OHM)
        params[f"strap_{k}_fitted"] = 0.0 if strap is None else 1.0
        params[f"chassis_{k}_mode"] = float(lab.GROUND_MODES.index(terms["mode"])) if pl else 0.0
        params[f"chassis_{k}_leak_s"] = w * terms["leakage_f"] if pl else 0.0
        params[f"chassis_{k}_fitted"] = 1.0 if pl else 0.0
    for j in range(ground_law.JUNCTIONS):
        params[f"junction_{j}_fitted"] = 1.0 if j in junctions else 0.0
    touching = neighbours(doc, list(slots.values()))
    for a, b in ground_law.NEIGHBOURS:
        pa, pb = slots.get(a), slots.get(b)
        params[f"chassis_{a}__chassis_{b}_fitted"] = 1.0 if pa and pb and tuple(sorted((pa, pb))) in touching else 0.0
    for a, b in ground_law.PAIRS:
        params[f"shield_{a}__{b}_s"] = 0.0
    for _name, a, b, ohm in _shield_runs(doc):
        na, nb = (_law_node_name(p, slots, junctions) for p in (a, b))
        if na is None or nb is None or na == nb:
            continue
        pair = tuple(sorted((na, nb), key=ground_law.SHIELD_NODES.index))
        params[f"shield_{pair[0]}__{pair[1]}_s"] += 1.0 / ohm
    node["law"]["slots"] = {str(k): pl for k, pl in slots.items()}
    node["law"]["junctions"] = {str(j): pl for j, pl in junctions.items()}
    # units with ground terminals not plugged into the strip's outlets (fed from an auxiliary strip or the UPS):
    # their earth runs through that feed's own cord, which this network does not yet hold; named, not dropped
    node["law"]["unmodelled"] = sorted(pl for pl in blocks if pl not in slots.values())
    return node


def solve_earth(doc, faults=None, outlet_v=None):
    """The reference: every node's potential (complex volts) solved directly
    from the placed network with its sources (what the compiled law must
    give), by circuit_graph."""
    circuit, injections, _slots = earth_circuit(doc, faults, outlet_v)
    return circuit.solve(lab.MAINS_HZ, reference=REFERENCE, injected=injections)


def cable_hum(doc, outlet_v=None):
    """{patch cable: RMS volts}: the ground-loop voltage each cable's shield
    carries between the commons it joins (what rides on its signal)."""
    phi = solve_earth(doc, outlet_v=outlet_v)
    blocks = ground_blocks(doc)
    node = lambda p: f"common@{p}" if p in blocks else f"shells@{p}"  # noqa: E731
    return {name: abs(phi.get(node(a), 0j) - phi.get(node(b), 0j))
            for name, a, b, _ohm in _shield_runs(doc)}


def _slot(doc, placement):
    node = ground_law_node(doc)
    k = next((int(k) for k, pl in node["law"]["slots"].items() if pl == placement), None)
    if k is None:
        raise ValueError(f"{placement}: not on the rack's earth")
    return node["law"]["parameters"], k


def set_ground_mode(doc, placement, mode):
    """Flip one placed instrument's ground mode (in place): the value of its
    column `chassis_<k>_mode`, which is all the running law needs, and its
    block's declaration and link bar in view (what the reference reads and
    the photograph shows)."""
    if mode not in lab.GROUND_MODES:
        raise ValueError(f"ground mode {mode!r}: one of {lab.GROUND_MODES}")
    params, k = _slot(doc, placement)
    params[f"chassis_{k}_mode"] = float(lab.GROUND_MODES.index(mode))
    ground_blocks(doc)[placement]["ground_terminals"]["mode"] = mode
    for n in doc["nodes"]:
        if n.get("placement") == placement and n.get("part_role") == "ground-link":
            n["in_view"] = mode == "linked"
    return doc


def unstrap(doc, placement):
    """Take one instrument's strap off (in place): `strap_<k>_fitted` 0, and
    the strap out of the graph."""
    params, k = _slot(doc, placement)
    params[f"strap_{k}_fitted"] = 0.0
    prefix = f"earth_strap_{placement}/"
    doc["nodes"] = [n for n in doc["nodes"] if not n["identity"].startswith(prefix)]
    doc["edges"] = [e for e in doc["edges"] if not e["identity"].startswith(prefix)]
    return doc


def unpatch(doc, cable):
    """Take one patch cable out (in place): its shield's conductance off its
    pair's column, and the cable out of the graph."""
    node = ground_law_node(doc)
    slots = {int(k): pl for k, pl in node["law"]["slots"].items()}
    junctions = {int(j): pl for j, pl in node["law"]["junctions"].items()}
    for name, a, b, ohm in _shield_runs(doc):
        if name != cable:
            continue
        na, nb = (_law_node_name(p, slots, junctions) for p in (a, b))
        if na is not None and nb is not None and na != nb:
            pair = tuple(sorted((na, nb), key=ground_law.SHIELD_NODES.index))
            column = f"shield_{pair[0]}__{pair[1]}_s"
            node["law"]["parameters"][column] = max(0.0, node["law"]["parameters"][column] - 1.0 / ohm)
    prefix = f"{cable}/"
    doc["nodes"] = [n for n in doc["nodes"] if not n["identity"].startswith(prefix)]
    doc["edges"] = [e for e in doc["edges"] if not e["identity"].startswith(prefix)]
    return doc
