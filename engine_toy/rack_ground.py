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
its own its shields meet at). `wire_ground` solves it with circuit_graph at
mains frequency for unit current into each chassis and writes the transfer
impedances into ground_law's parameters on the strip's earth bus: the
static solve the "ground" rows read. Change a mode (`set_ground_mode`) or a
strap and wire again.
"""
from __future__ import annotations

import math

import numpy as np

import lab_instrument as lab
import power_strip_law
from circuit_graph import Branch, CircuitGraph, CurrentSource, assemble
from ground_law import NODES, OUTLETS
from light_table_cabling import _routed_lead, authored
from rack_power import _copper, plugged

#: the strip's own cord to the wall: 2 m of 14 AWG, its earth core
STRIP_CORD_EARTH_OHM = 2.0 * 0.00828
#: a strap's and the bond's gauge
STRAP_AWG = 12
#: a patch cable's shield: RG-58/U braid, about 16 mohm a metre, and the
#: two mated BNC shells
COAX_SHIELD_OHM_PER_M, BNC_SHELL_OHM = 0.0161, 0.002
#: what keeps an isolated node defined: its insulation to the room
INSULATION_OHM = 1e12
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


def earth_straps(doc, boxes=()):
    """[(name, routed strap)] for every strap patch."""
    return [(name, _routed_lead(name, {"protective-earth": a}, {"protective-earth": b},
                                ("protective-earth",), slack_fraction=0.18, floor_y=None,
                                temperature_c=20.0, service=_service(), sector="home",
                                awg=STRAP_AWG, preview_radius_m=0.0022, boxes=boxes))
            for name, a, b in strap_patches(doc)]


def earth_bond(doc, boxes=()):
    """(name, routed lead) from the bar's main stud to the strip's earth
    screw, or None if the rack has no bar or no strip."""
    ports = _ports(doc)
    stud = next((p for p in ports.values() if _role(p) == "rack-earth-stud"), None)
    strip = next((p for p in ports.values() if _role(p) == "strip-earth"), None)
    if stud is None or strip is None:
        return None
    return ("earth_bond", _routed_lead("earth_bond", {"protective-earth": stud},
                                       {"protective-earth": strip}, ("protective-earth",),
                                       slack_fraction=0.25, floor_y=None, temperature_c=20.0,
                                       service=_service(), sector="home", awg=STRAP_AWG,
                                       preview_radius_m=0.0022, boxes=boxes))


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
    out = []
    for e in doc.get("edges", ()):
        if e.get("cable") != "RG-58 coax" or not e.get("connects"):
            continue
        a, b = (part_of[c].split("/", 1)[0] for c in e["connects"])
        ohm = COAX_SHIELD_OHM_PER_M * float(e.get("cable_length_m", 1.0)) + 2 * BNC_SHELL_OHM
        out.append((e["identity"].split("/", 1)[0], a, b, ohm))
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
    nodes = {n for e in elements for n in (e.tail, e.head)} - {REFERENCE}
    elements += [Branch(f"{n}.insulation", n, REFERENCE, "resistor", INSULATION_OHM) for n in sorted(nodes)]
    circuit, _ = assemble("rack-earth", elements)
    return circuit, injections, slots


def _slot_node(name, slots):
    """A ground_law node name -> the circuit's node (None: no instrument)."""
    if name in ("rack_bar", "strip_earth"):
        return name
    kind, k = name.rsplit("_", 1)
    pl = slots.get(int(k))
    return f"{kind}@{pl}" if pl is not None else None


def transfer(doc):
    """({law node: {k: complex ohms}}, slots, circuit): the potential at
    every ground_law node per ampere into chassis k."""
    circuit, _inj, slots = earth_circuit(doc)
    have = set(circuit.nodes)
    out = {n: {} for n in NODES}
    for k, pl in slots.items():
        src = f"chassis@{pl}"
        if src not in have:
            continue
        phi = circuit.solve(lab.MAINS_HZ, reference=REFERENCE, injected={src: 1.0 + 0j})
        for n in NODES:
            node = _slot_node(n, slots)
            if node is not None and node in phi:
                out[n][k] = complex(phi[node])
    return out, slots, circuit


def ground_law_node(doc):
    return next((n for n in doc["nodes"] if (n.get("law") or {}).get("module") == "ground_law"), None)


def wire_ground(doc):
    """Solve the rack's earth and write it into ground_law's parameters on
    the strip's earth bus (in place); returns that node, or None."""
    node = ground_law_node(doc)
    if node is None:
        return None
    z, slots, _ = transfer(doc)
    params = node["law"].setdefault("parameters", {})
    w = 2.0 * math.pi * lab.MAINS_HZ
    blocks = ground_blocks(doc)
    for k in range(OUTLETS):
        pl = slots.get(k)
        leak = blocks[pl]["ground_terminals"]["leakage_f"] if pl in blocks else 0.0
        params[f"chassis_{k}_leak_s"] = w * leak
        for n in NODES:
            v = z[n].get(k, 0j)
            params[f"z_{n}_{k}_re"], params[f"z_{n}_{k}_im"] = v.real, v.imag
    node["law"]["slots"] = {str(k): pl for k, pl in slots.items()}
    return node


def solve_earth(doc, faults=None, outlet_v=None):
    """The reference: every node's potential (complex volts) solved directly
    from the network with its sources (what the compiled law must give)."""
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


def set_ground_mode(doc, placement, mode):
    """Set one placed instrument's ground mode in an assembled rack's graph
    (in place) and re-solve: its block's declaration, its link bar shown
    only when linked (a link taken out is kept, out of view, in the
    instrument's spares)."""
    if mode not in lab.GROUND_MODES:
        raise ValueError(f"ground mode {mode!r}: one of {lab.GROUND_MODES}")
    block = ground_blocks(doc).get(placement)
    if block is None:
        raise ValueError(f"{placement}: no ground terminals")
    block["ground_terminals"]["mode"] = mode
    for n in doc["nodes"]:
        if n.get("placement") == placement and n.get("part_role") == "ground-link":
            n["in_view"] = mode == "linked"
    wire_ground(doc)
    return doc


def unstrap(doc, placement):
    """Take one instrument's strap off (in place) and re-solve: its earth
    then is its cord's alone."""
    prefix = f"earth_strap_{placement}/"
    doc["nodes"] = [n for n in doc["nodes"] if not n["identity"].startswith(prefix)]
    doc["edges"] = [e for e in doc["edges"] if not e["identity"].startswith(prefix)]
    wire_ground(doc)
    return doc
