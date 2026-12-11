"""The rack's mains: a power strip, a cord to every instrument, one solved bus.

The strip is a zero-U outlet strip on the rack's rear right rail, outlets
facing back. Each instrument's IEC inlet (lab_instrument.power_inlet)
declares its load: nameplate watts at MAINS_V, taken as a resistive load,
and any secondary winding whose load is not constant (the receiver's meter
lamps, whose tungsten is a tenth of its hot resistance when cold). Inlets and
outlets carry line, neutral and protective-earth contacts
(lab_instrument.mains_contacts); a cord between them is MachineSim's routed
three-core Machine cable (light_table_cabling.mains_lead over
electrical_hardware.build_cable), its conductors' copper resistance from its
routed length.

`rack_power_circuit` reads those conductor records into one
circuit_graph.CircuitGraph, as light_table_scene.programmed_drive_circuit
does for the light table: the wall's line behind its source resistance, the
strip's own cord, each cord's line and neutral copper and each switched-on
instrument's load between its inlet's line and neutral (a switched-off
instrument, its rocker OFF, draws nothing). `solve_rack_power` solves it
with that existing solver at the mains frequency (the loads are resistive,
so the solution is the RMS one) and gives each instrument its inlet volts
and amps, and each declared winding its volts: the value its law column
takes (the receiver's `lamp_voltage_v`). It is a control-rate solve, made
when a switch changes or a lamp's resistance does as its filament warms.
"""
from __future__ import annotations

import numpy as np

import lab_instrument as lab
from circuit_graph import Branch, VoltageSource, assemble
from dc_power import Conductor
from light_table_cabling import MAINS_CORES, mains_lead
from light_table_parts import _contact, _machine
from machines import MachinePart

#: the strip: its body, and an outlet's face (an IEC C13 socket)
STRIP_HALF = (0.022, None, 0.02)
OUTLET_HALF = (0.012, 0.008, 0.002)
#: the wall's branch circuit behind the strip (provisional): line volts, the
#: source resistance a 15 A branch circuit's wiring gives, and the strip's own cord
WALL_V, WALL_SOURCE_OHM, STRIP_CORD_M, STRIP_CORD_AWG = lab.MAINS_V, 0.25, 3.0, 14


def power_strip(height, outlets, *, x, z, bottom):
    """A zero-U outlet strip `height` tall with `outlets` IEC C13 sockets,
    standing on the rack's rear rail at (x, bottom, z), its outlets facing
    back (-z), each with its line, neutral and earth contacts
    (lab_instrument.mains_contacts, side "output")."""
    identity = "power-strip"
    m = _machine(identity, f"{outlets}-outlet power strip",
                 "A zero-U outlet strip on the rack's rear right rail: IEC C13 outlets facing "
                 "the back, its own cord to the wall.")
    hx, _, hz = STRIP_HALF
    body = MachinePart(f"{identity}.body", "structural-member", (x, bottom + 0.5 * height, z),
                       (hx, 0.5 * height, hz), mass_kg=1.2, material="black_matte_paint",
                       part_role="structure")
    m.parts = [body]
    pitch = height / outlets
    for k in range(outlets):
        y = bottom + (k + 0.5) * pitch
        face = z - hz - OUTLET_HALF[2]
        outlet = MachinePart(f"{identity}.outlet_{k}", "structural-member", (x, y, face), OUTLET_HALF,
                             mass_kg=0.01, material="pvc-insulation", part_role="power-outlet",
                             attributes={"connector": "IEC-60320-C13", "face_normal": [0.0, 0.0, -1.0]})
        outlet.ports += lab.mains_contacts(outlet.identity, x, y, face - OUTLET_HALF[2], -1.0, "output")
        m.parts.append(outlet)
        m.lines.append(_contact(f"{identity}.body_holds_outlet_{k}", body.identity, outlet.identity))
    return m


def _role(port):
    return port.get("port_role", port.get("role"))


def _ends(ports, side):
    """{part: {core: port}} for every coupler's `side` contacts in `ports`."""
    roles = {f"mains-{side}-{core}": core for core in MAINS_CORES}
    found = {}
    for p in ports:
        core = roles.get(_role(p))
        if core is not None:
            found.setdefault(p["part"], {})[core] = p
    return found


def inlets(doc):
    """{placement: (its inlet's contacts {core: port}, its declared mains
    load)} for every instrument in a composed document with a mains inlet."""
    found = {}
    for n in doc["nodes"]:
        load = n.get("mains_load")
        if load is None:
            continue
        contacts = _ends(n.get("ports", ()), "input")[n["identity"]]
        found[n["placement"]] = (contacts, load)
    return found


def outlets(doc):
    """[{core: port}] for every strip outlet in a composed document."""
    return list(_ends([p for n in doc["nodes"] for p in n.get("ports", ())], "output").values())


def cord_patches(doc):
    """Which outlet feeds which inlet: the inlets by height, bottom up, each
    on the free outlet nearest its height. Returns [(cord name, outlet
    contacts, inlet contacts)]."""
    free = sorted(outlets(doc), key=lambda o: o["line"]["position"][1])
    patches = []
    for placement, (contacts, _load) in sorted(inlets(doc).items(),
                                               key=lambda kv: kv[1][0]["line"]["position"][1]):
        outlet = min(free, key=lambda o: abs(o["line"]["position"][1] - contacts["line"]["position"][1]))
        free.remove(outlet)
        patches.append((f"cord_{placement}", outlet, contacts))
    return patches


def power_cords(doc, boxes=()):
    """A routed mains cord (light_table_cabling.mains_lead) for every patch."""
    return [(name, mains_lead(name, outlet, inlet, boxes=boxes)) for name, outlet, inlet in cord_patches(doc)]


def cords(doc):
    """{placement: the cord's electrical run} in a composed document: the
    run whose conductors end on that instrument's inlet contacts."""
    by_line = {contacts["line"]["identity"]: placement for placement, (contacts, _l) in inlets(doc).items()}
    ends = {}
    for n in doc["nodes"]:
        for p in n.get("ports", ()):
            if p.get("connected_to") in by_line:
                ends[n["identity"]] = by_line[p["connected_to"]]
    found = {}
    for e in doc.get("edges", ()):
        if e.get("transport_domain") != "electrical" or not e.get("conductors"):
            continue
        for end in (e["a"], e["b"]):
            if end in ends:
                found[ends[end]] = e
    return found


def _copper(run, core):
    conductor = next(c for c in run["conductors"] if c["role"] == core)
    return float(conductor["resistance_ohm"])


def _lamp_ohm(params, temperature_k):
    """The lamp law's filament resistance at `temperature_k`
    (incandescent_law: linear in temperature between cold and hot)."""
    cold, hot = params["lamp_resistance_cold_ohm"], params["lamp_resistance_hot_ohm"]
    ambient, rated = params["lamp_ambient_k"], params["lamp_rated_temperature_k"]
    return cold + (hot - cold) * min(1.0, max(0.0, (temperature_k - ambient) / (rated - ambient)))


def rack_power_circuit(doc, power=None, filament_k=None):
    """The rack's mains as one circuit_graph circuit from the placed
    Machine conductors: the wall (WALL_V behind WALL_SOURCE_OHM) through the
    strip's cord to the strip's line and neutral buses, each cord's line and
    neutral copper to its instrument's inlet, each switched-on instrument's
    load across its inlet: its nameplate as a resistance, in parallel with
    each winding's lamps reflected through the winding's turns ratio.
    `power` is {placement: 0/1} (default all on); `filament_k` is
    {placement: the lamp law's filament temperature} (default cold).
    Returns (circuit, injections)."""
    import incandescent_law
    power = power or {}
    filament_k = filament_k or {}
    found, fed = inlets(doc), cords(doc)
    strip = Conductor(identity="strip_cord", awg=STRIP_CORD_AWG, length_m=STRIP_CORD_M,
                      both_directions=False).resistance_ohm
    elements = [VoltageSource("wall", "wall_neutral", "wall_line", emf_v=WALL_V,
                              internal_resistance_ohm=WALL_SOURCE_OHM),
                Branch("strip_cord.line", "wall_line", "strip_line", "resistor", strip),
                Branch("strip_cord.neutral", "strip_neutral", "wall_neutral", "resistor", strip)]
    for placement, (_contacts, load) in found.items():
        if placement not in fed:
            continue
        run = fed[placement]
        line, neutral = f"{placement}.line", f"{placement}.neutral"
        elements += [Branch(f"{placement}.cord.line", "strip_line", line, "resistor", _copper(run, "line")),
                     Branch(f"{placement}.cord.neutral", neutral, "strip_neutral", "resistor",
                            _copper(run, "neutral"))]
        if not power.get(placement, 1):
            continue
        elements.append(Branch(f"{placement}.load", neutral, line, "resistor",
                               load["volts"] ** 2 / load["rated_w"]))
        for w in load["windings"]:
            ratio = load["volts"] / w["volts"]
            lamp = _lamp_ohm(incandescent_law.PARAMS,
                             filament_k.get(placement, incandescent_law.PARAMS["lamp_ambient_k"]))
            elements.append(Branch(f"{placement}.{w['column']}", neutral, line, "resistor",
                                   lamp / w["lamps"] * ratio ** 2))
    return assemble("rack-mains", elements, ports=("wall_line", "wall_neutral"), label="rack mains")


def solve_rack_power(doc, power=None, filament_k=None):
    """Each instrument's supply from one solve of the rack's mains:
    {"strip_v", "wall_a", "instruments": {placement: {"on", "inlet_v",
    "inlet_a", "cord_drop_v", "columns": {column: volts}}}}. A
    switched-off instrument's columns are 0."""
    power = power or {}
    circuit, injections = rack_power_circuit(doc, power, filament_k)
    phi = circuit.solve(lab.MAINS_HZ, reference="wall_neutral", injected=injections)
    fed = cords(doc)
    strip_v = abs(phi["strip_line"] - phi["strip_neutral"])
    out = {}
    for placement, (_contacts, load) in inlets(doc).items():
        if placement not in fed:
            continue
        on = bool(power.get(placement, 1))
        inlet_v = abs(phi[f"{placement}.line"] - phi[f"{placement}.neutral"])
        current = abs(phi["strip_line"] - phi[f"{placement}.line"]) / _copper(fed[placement], "line")
        out[placement] = {"on": on, "inlet_v": inlet_v, "inlet_a": current,
                          "cord_drop_v": strip_v - inlet_v,
                          "columns": {w["column"]: (inlet_v * w["volts"] / load["volts"]) if on else 0.0
                                      for w in load["windings"]}}
    strip = Conductor(identity="strip_cord", awg=STRIP_CORD_AWG, length_m=STRIP_CORD_M,
                      both_directions=False).resistance_ohm
    return {"strip_v": strip_v, "wall_a": abs(phi["wall_line"] - phi["strip_line"]) / strip,
            "instruments": out}
