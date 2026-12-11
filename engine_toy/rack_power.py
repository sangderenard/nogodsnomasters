"""The rack's mains: a power strip, a cord to every instrument, one solved bus.

The strip is a zero-U outlet strip on the rack's rear right rail, outlets
facing back. Each instrument's IEC inlet (lab_instrument.power_inlet)
declares its load: nameplate watts at MAINS_V, taken as a resistive load,
and any secondary winding whose load is not constant (the receiver's meter
lamps, whose tungsten is a tenth of its hot resistance when cold). A power
cord is a Machine of its own, like a BNC patch cable: a plug at each end and
the cord between them hung by the same cable solver (relaxed_cable_route),
its copper's resistance from its routed length (dc_power.Conductor).

`rack_power_circuit` builds the bus as a circuit_graph.CircuitGraph: the
wall's line behind its source resistance, the strip's own cord, each
instrument's cord and its load, a switched-off instrument (its rocker OFF)
drawing nothing. `solve_rack_power` solves it at the mains frequency (the
loads are resistive, so the solution is the RMS one) and gives each
instrument its inlet volts and amps, and each declared winding its volts:
the value its law column takes (the receiver's `lamp_voltage_v`). It is a
slow, control-rate solve, not a per-sample one: it changes when a switch
does, or a lamp's resistance as its filament warms.
"""
from __future__ import annotations

import numpy as np

import lab_instrument as lab
from assembly_ports import PartPort
from circuit_graph import Branch, VoltageSource, assemble
from dc_power import Conductor
from hardware_construction import route_length_m
from light_table_cabling import relaxed_cable_route
from light_table_parts import _contact, _machine
from machines import Machine, MachineLine, MachinePart

#: the strip: its body, and an outlet's face (an IEC C13 socket)
STRIP_HALF = (0.022, None, 0.02)
OUTLET_HALF = (0.012, 0.008, 0.002)
#: a cord's plug with its strain relief: its body and how far it stands off the socket
PLUG_HALF, PLUG_LENGTH = (0.012, 0.009), 0.045
#: the cord: 18 AWG three-core, its radius
CORD_AWG, CORD_RADIUS = 18, 0.0035
#: the wall's branch circuit behind the strip (provisional): line volts, the
#: source resistance a 15 A branch circuit's wiring gives, and the strip's own cord
WALL_V, WALL_SOURCE_OHM, STRIP_CORD_M = lab.MAINS_V, 0.25, 3.0


def power_strip(height, outlets, *, x, z, bottom):
    """A zero-U outlet strip `height` tall with `outlets` IEC C13 sockets,
    standing on the rack's rear rail at (x, bottom, z), its outlets facing
    back (-z). Each outlet's port has role "mains-output"."""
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
        outlet.ports.append(PartPort(f"{outlet.identity}.mains", outlet.identity, "electrical-contact",
                                     np.asarray((x, y, face - OUTLET_HALF[2])),
                                     np.asarray((0.0, 0.0, -1.0)), 0.004, False,
                                     fluid="electricity", role="mains-output"))
        m.parts.append(outlet)
        m.lines.append(_contact(f"{identity}.body_holds_outlet_{k}", body.identity, outlet.identity))
    return m


def power_cord(identity, a, b, *, slack_fraction=0.2, floor_y=0.0, samples=32, boxes=()):
    """A power cord from strip outlet port `a` to instrument inlet port `b`
    (port records: identity, position, direction out of the panel, role
    "mains-output" / "mains-input"), routed when made like a patch cable,
    its copper's resistance from the routed length."""
    roles = [p.get("port_role", p.get("role")) for p in (a, b)]
    if roles != ["mains-output", "mains-input"]:
        raise ValueError(f"{identity}: a cord runs from a strip outlet to an instrument inlet, "
                         f"not {roles}")
    ends, parts = [], []
    for name, port, connector in (("a", a, "IEC-60320-C14"), ("b", b, "IEC-60320-C13")):
        at = np.asarray(port["position"], np.float64)
        out = np.asarray(port["direction"], np.float64)
        out = out / np.linalg.norm(out)
        ends.append(at + out * PLUG_LENGTH)
        parts.append(MachinePart(
            f"{identity}.plug_{name}", "structural-member", tuple(at + out * 0.5 * PLUG_LENGTH),
            (PLUG_HALF[0], PLUG_HALF[1], 0.5 * PLUG_LENGTH), mass_kg=0.03, material="pvc-insulation",
            part_role="power-plug", attributes={"connector": connector, "connected_to": port["identity"]}))
    route = relaxed_cable_route(ends[0], ends[1], slack_fraction=slack_fraction, samples=samples,
                                floor_y=floor_y, boxes=boxes)
    length = route_length_m(route) + 2 * PLUG_LENGTH
    copper = Conductor(identity=identity, awg=CORD_AWG, length_m=length, both_directions=True)
    run = MachineLine(f"{identity}.run", parts[0].identity, parts[1].identity,
                      constraint="flexible-cable", radius=CORD_RADIUS, circuit_identity=identity,
                      material="pvc-insulation",
                      attributes={"waypoints": [list(p) for p in route], "cable_length_m": length,
                                  "slack_fraction": slack_fraction, "cable": f"{CORD_AWG} AWG mains cord",
                                  "transport_domain": "mains-electrical", "routed": True,
                                  "resistance_ohm": copper.resistance_ohm,
                                  "connects": [a["identity"], b["identity"]]})
    return Machine(identity, "power cord", power="passive", medium="electrical", parts=parts,
                   lines=[run], note="An 18 AWG mains cord, IEC C14 to C13, hung as a catenary.")


def inlets(doc):
    """{placement: (inlet port, its declared mains load)} for every
    instrument in a composed document with a mains inlet."""
    found = {}
    for n in doc["nodes"]:
        load = n.get("mains_load")
        if load is None:
            continue
        port = next(p for p in n.get("ports", ()) if p.get("port_role", p.get("role")) == "mains-input")
        found[n["placement"]] = (port, load)
    return found


def cords(doc):
    """{placement: the cord line feeding it} in a composed document."""
    by_inlet = {placement: port["identity"] for placement, (port, _load) in inlets(doc).items()}
    found = {}
    for e in doc.get("edges", ()):
        if e.get("transport_domain") != "mains-electrical":
            continue
        for placement, inlet in by_inlet.items():
            if inlet in e.get("connects", ()):
                found[placement] = e
    return found


def _lamp_ohm(params, temperature_k):
    """The lamp law's filament resistance at `temperature_k`
    (incandescent_law: linear in temperature between cold and hot)."""
    cold, hot = params["lamp_resistance_cold_ohm"], params["lamp_resistance_hot_ohm"]
    ambient, rated = params["lamp_ambient_k"], params["lamp_rated_temperature_k"]
    return cold + (hot - cold) * min(1.0, max(0.0, (temperature_k - ambient) / (rated - ambient)))


def rack_power_circuit(doc, power=None, filament_k=None):
    """The rack's mains as a circuit: the wall (WALL_V behind
    WALL_SOURCE_OHM) through the strip's cord to the strip bus, each cord to
    its instrument's inlet, each switched-on instrument's load from inlet to
    neutral: its nameplate as a resistance, in parallel with each winding's
    lamps reflected through the winding's turns ratio. `power` is
    {placement: 0/1} (default all on); `filament_k` is {placement: the lamp
    law's filament temperature} for instruments with lamp windings (default
    cold). Returns (circuit, injections)."""
    import incandescent_law
    power = power or {}
    filament_k = filament_k or {}
    found, fed = inlets(doc), cords(doc)
    strip = Conductor(identity="strip_cord", awg=14, length_m=STRIP_CORD_M, both_directions=True)
    elements = [VoltageSource("wall", "neutral", "wall_line", emf_v=WALL_V,
                              internal_resistance_ohm=WALL_SOURCE_OHM),
                Branch("strip_cord", "wall_line", "bus", "resistor", strip.resistance_ohm)]
    for placement, (_port, load) in found.items():
        if placement not in fed:
            continue
        node = f"{placement}.inlet"
        elements.append(Branch(f"{placement}.cord", "bus", node, "resistor", fed[placement]["resistance_ohm"]))
        if not power.get(placement, 1):
            continue
        elements.append(Branch(f"{placement}.load", "neutral", node, "resistor",
                               load["volts"] ** 2 / load["rated_w"]))
        for w in load["windings"]:
            ratio = load["volts"] / w["volts"]
            lamp = _lamp_ohm(incandescent_law.PARAMS,
                             filament_k.get(placement, incandescent_law.PARAMS["lamp_ambient_k"]))
            elements.append(Branch(f"{placement}.{w['column']}", "neutral", node, "resistor",
                                   lamp / w["lamps"] * ratio ** 2))
    return assemble("rack-mains", elements, ports=("wall_line", "neutral"), label="rack mains")


def solve_rack_power(doc, power=None, filament_k=None):
    """Each instrument's supply from one solve of the rack's mains:
    {"bus_v", "wall_a", "instruments": {placement: {"on", "inlet_v",
    "inlet_a", "cord_drop_v", "columns": {column: volts}}}}. A
    switched-off instrument's columns are 0."""
    power = power or {}
    circuit, injections = rack_power_circuit(doc, power, filament_k)
    phi = circuit.solve(lab.MAINS_HZ, reference="neutral", injected=injections)
    v = {k: abs(x) for k, x in phi.items()}
    fed = cords(doc)
    out = {}
    for placement, (_port, load) in inlets(doc).items():
        if placement not in fed:
            continue
        on = bool(power.get(placement, 1))
        inlet_v = v[f"{placement}.inlet"]
        current = (v["bus"] - inlet_v) / fed[placement]["resistance_ohm"]
        out[placement] = {"on": on, "inlet_v": inlet_v, "inlet_a": current,
                          "cord_drop_v": v["bus"] - inlet_v,
                          "columns": {w["column"]: (inlet_v * w["volts"] / load["volts"]) if on else 0.0
                                      for w in load["windings"]}}
    strip_r = Conductor(identity="strip_cord", awg=14, length_m=STRIP_CORD_M,
                        both_directions=True).resistance_ohm
    return {"bus_v": v["bus"], "wall_a": (v["wall_line"] - v["bus"]) / strip_r, "instruments": out}


def cord_patches(doc, strip_doc_ports):
    """Which outlet feeds which inlet: the inlets by height, bottom up, each
    on the free outlet nearest its height. `strip_doc_ports` is the
    composed strip's outlet ports. Returns [(cord name, outlet, inlet)]."""
    free = sorted(strip_doc_ports, key=lambda p: p["position"][1])
    patches = []
    for placement, (port, _load) in sorted(inlets(doc).items(), key=lambda kv: kv[1][0]["position"][1]):
        outlet = min(free, key=lambda p: abs(p["position"][1] - port["position"][1]))
        free.remove(outlet)
        patches.append((f"cord_{placement}", outlet, port))
    return patches
