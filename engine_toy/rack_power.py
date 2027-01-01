"""The rack's mains: a power strip, a cord to every instrument, one circuit.

The strip is a zero-U outlet strip on the rack's rear right rail, outlets
facing back, and a circuit board: its law is its circuit's nodal solve
(power_strip_law over circuit_law), compiled like every other law. Inlets and
outlets carry line, neutral and protective-earth contacts
(lab_instrument.mains_contacts); a cord between them is MachineSim's routed
three-core Machine cable (light_table_cabling.mains_lead over
electrical_hardware.build_cable), its conductors' copper resistance from its
routed length, which `wire_strip` writes into the strip law's parameters for
the outlet the cord is plugged into.

Each instrument's inlet is its law port on that circuit (mains_inlet_law):
the cord carries its load's admittance to the strip's outlet and the
outlet's volts back (bench_laws' law ports), so the strip's solve and the
instruments' laws meet on the cord. `solve_rack_power` is the reference the
compiled law is checked against: the same circuit built from the placed
conductors with circuit_graph and solved by its own solver, each load's
admittance evaluated from the laws that publish it.
"""
from __future__ import annotations

import collections
import sympy as sp

import lab_instrument as lab
import power_strip_law
from circuit_graph import Branch, VoltageSource, assemble
from light_table_cabling import MAINS_CORES, mains_lead
from light_table_parts import _contact, _machine
from machines import MachinePart

#: the strip: its body, and an outlet's face (an IEC C13 socket)
STRIP_HALF = (0.022, None, 0.02)
OUTLET_HALF = (0.012, 0.008, 0.002)


def outlet_law_ports(k):
    """Outlet `k`'s law ports on its cord: the plugged-in load's admittance
    in, the outlet's volts out (power_strip_law's columns)."""
    return [{"name": "admittance", "carries": f"outlet_{k}_admittance_s", "flow": "in"},
            {"name": "supply", "carries": f"outlet_{k}_v", "flow": "out"}]


def power_strip(height, *, x, z, bottom, identity="power-strip", law=True, side="output"):
    """A zero-U outlet strip `height` tall with power_strip_law.OUTLETS IEC
    C13 sockets, standing on the rack's rear rail at (x, bottom, z), its
    outlets facing back (-z), each with its line, neutral and earth contacts
    (lab_instrument.mains_contacts, side `side`) and its law ports; its
    body carries the strip's circuit law. An added strip (`law` False, its
    contacts' side "aux-output") is hardware only: outlets for what is
    plugged into it by hand, kept off the rack's instrument cords."""
    outlets = power_strip_law.OUTLETS
    m = _machine(identity, f"{outlets}-outlet power strip",
                 "A zero-U outlet strip on the rack's rear right rail: IEC C13 outlets facing "
                 "the back, its own cord to the wall; its circuit is its law.")
    hx, _, hz = STRIP_HALF
    body = MachinePart(f"{identity}.body", "structural-member", (x, bottom + 0.5 * height, z),
                       (hx, 0.5 * height, hz), mass_kg=1.2, material="black_matte_paint",
                       part_role="circuit-board",
                       attributes={"instrument": True,
                                   **({"law": {"module": "power_strip_law", "stages": ["mains"], "rows": "frame",
                                               "parameters": {}}} if law else {"strip": {"added": True}})})
    m.parts = [body]
    pitch = height / outlets
    for k in range(outlets):
        y = bottom + (k + 0.5) * pitch
        face = z - hz - OUTLET_HALF[2]
        outlet = MachinePart(f"{identity}.outlet_{k}", "structural-member", (x, y, face), OUTLET_HALF,
                             mass_kg=0.01, material="pvc-insulation", part_role="power-outlet",
                             attributes={"connector": "IEC-60320-C13", "face_normal": [0.0, 0.0, -1.0],
                                         "outlet": k, **({"law_ports": outlet_law_ports(k)} if law else {})})
        outlet.ports += lab.mains_contacts(outlet.identity, x, y, face - OUTLET_HALF[2], -1.0, side)
        m.parts.append(outlet)
        m.lines.append(_contact(f"{identity}.body_holds_outlet_{k}", body.identity, outlet.identity))
    # its earth bus's terminal: a green screw at its foot, the end the rack's
    # earth lead lands on (rack_ground)
    import fasteners
    import numpy as np
    from assembly_ports import PartPort
    screw = fasteners.fastener(f"{identity}.earth_screw", (x, bottom + 0.012, z - hz), (0.0, 0.0, -1.0),
                               thread="10-32", head="hex-washer", drive="slot",
                               material="green-earth-screw", part_role="ground-terminal")
    _r, k = fasteners.envelope("10-32", "hex-washer")
    screw.ports.append(PartPort(f"{screw.identity}.contact", screw.identity, "electrical-contact",
                                np.array((x, bottom + 0.012, z - hz - k)), np.array((0.0, 0.0, -1.0)),
                                0.002, False, fluid="electricity", role="strip-earth"))
    if not law:                       # an added strip: its outlets and its earth screw, no circuit of its own
        m.parts.append(screw)
        m.lines.append(_contact(f"{identity}.body_holds_earth_screw", body.identity, screw.identity))
        return m
    # the earth bus inside the body: its law is the rack's earth network
    # (ground_law), a table of its own on its own rows, "ground", so the
    # earth runs at its own pace beside the mains frame and never holds it
    bus = MachinePart(f"{identity}.earth_bus", "structural-member", (x, bottom + 0.5 * height, z),
                      (0.003, 0.5 * height - 0.004, 0.001), mass_kg=0.05, material="copper",
                      part_role="circuit-board",
                      attributes={"in_view": False,
                                  "law": {"module": "ground_law", "stages": ["earth"],
                                          "rows": "frame", "parameters": {}}})
    m.parts += [screw, bus]
    m.lines += [_contact(f"{identity}.body_holds_earth_screw", body.identity, screw.identity),
                _contact(f"{identity}.earth_bus_to_screw", bus.identity, screw.identity)]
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


def _inlet_nodes(doc):
    """{placement: the inlet node} for every instrument with a mains inlet."""
    found = [n for n in doc["nodes"] if (n.get("law") or {}).get("module") == "mains_inlet_law"]
    held = collections.Counter(n["placement"] for n in found)
    # Nested equipment that shares one outer placement has separate inlets, each named by its own place in it.
    return {n["placement"] if held[n["placement"]] == 1 else n["identity"].rpartition("/")[0]: n for n in found}


def inlets(doc):
    """{placement: its inlet's contacts {core: port}}."""
    return {p: _ends(n.get("ports", ()), "input")[n["identity"]] for p, n in _inlet_nodes(doc).items()}


def outlets(doc):
    """[(outlet index, {core: port})] for every strip outlet."""
    nodes = {n["identity"]: n for n in doc["nodes"]}
    ends = _ends([p for n in doc["nodes"] for p in n.get("ports", ())], "output")
    return [(nodes[part]["outlet"], contacts) for part, contacts in ends.items()]


def cord_patches(doc, aux_loads=None):
    """Which outlet feeds which inlet: the inlets by height, bottom up, each
    on the free outlet nearest its height. [(cord name, outlet contacts,
    inlet contacts)]."""
    aux_loads = aux_loads or {}
    banks = {bank: f"aux_strip_{bank}" for bank in set(aux_loads.values())}
    auxiliary_parts = {node["identity"] for node in doc["nodes"] if node["placement"] in banks.values()}
    primary = sorted((c for _k, c in outlets(doc) if c["line"]["part"] not in auxiliary_parts),
                     key=lambda o: o["line"]["position"][1])
    found = inlets(doc)
    if aux_loads.keys()-found.keys():
        raise ValueError("An auxiliary strip load has no placed mains inlet")
    primary_loads = len(found)-len(aux_loads)
    if primary_loads > len(primary):
        raise ValueError(f"{primary_loads} inlets for {len(primary)} outlets")
    auxiliary = {}
    for bank, placement in banks.items():
        ports = [port for node in doc["nodes"] if node["placement"] == placement
                 for port in node.get("ports", ())]
        auxiliary[bank] = list({**_ends(ports, "aux-output"), **_ends(ports, "output")}.values())
    patches = []
    for placement, contacts in sorted(found.items(), key=lambda kv: kv[1]["line"]["position"][1]):
        bank = aux_loads.get(placement)
        free = primary if bank is None else auxiliary[bank]
        if not free:
            raise ValueError(f"No free power outlet for {placement} on auxiliary strip {bank}")
        outlet = min(free, key=lambda o: abs(o["line"]["position"][1] - contacts["line"]["position"][1]))
        free.remove(outlet)
        patches.append((f"cord_{placement}", outlet, contacts))
    return patches


#: a moulded mains end's reach from its mating face to its relief's tip
#: (connector_bin): the C14 plug on the strip's outlet, the C13 connector in
#: the instrument's inlet
C14_REACH = 0.0095 + 0.026 + 0.028
C13_REACH = 0.0085 + 0.026 + 0.028


def _face(contacts):
    """(the contacts' middle, the face's outward normal) of a coupler."""
    import numpy as np
    mid = np.mean([np.asarray(p["position"], float) for p in contacts.values()], axis=0)
    n = np.asarray(contacts["line"].get("direction") or (0.0, 0.0, -1.0), float)
    return mid, n / np.linalg.norm(n)


def _moved(contacts, offset):
    """The contacts' records with their positions moved by `offset` (the
    cord's end, at its plug's relief): identity kept, so the cord still
    lands on these contacts."""
    out = {}
    for core, port in contacts.items():
        q = dict(port)
        q["position"] = [float(a + b) for a, b in zip(port["position"], offset)]
        out[core] = q
    return out


def power_cords(doc, boxes=(), *, aux_loads=None, cord_name=None, patches=None):
    """A routed mains cord (light_table_cabling.mains_lead) for every patch,
    its ends moulded: an IEC C14 plug pushed home over the strip's C13
    outlet and a C13 connector home in the instrument's C14 inlet
    (connector_bin), the cord leaving each from its relief's tip."""
    import connector_bin as cbin
    out = []
    for name, outlet, inlet in cord_patches(doc, aux_loads) if patches is None else patches:
        if cord_name is not None:
            name = cord_name(name)
        (om, on), (im, inn) = _face(outlet), _face(inlet)
        mouth = om - on * cbin.C14_HOME                 # the shroud's rim on the strip's face
        face = im - inn * cbin.C13_HOME                 # the nose's face inside the inlet's shroud
        cord = mains_lead(name, _moved(outlet, mouth + on * C14_REACH - om),
                          _moved(inlet, face + inn * C13_REACH - im), boxes=boxes)
        for line in cord.lines:
            line.material = "pvc-grey-light"          # a light grey PVC jacket
        plug = cbin.iec_c13(f"{name}.plug_inlet", face, inn)
        plug[0].attributes.update(connected_to=inlet["line"]["identity"],
                                  service_connector="power", direction=inn.tolist(),
                                  service_point_m=(face+inn*(C13_REACH-.012)).tolist())
        cord.parts += plug
        source = cbin.iec_c14_plug(f"{name}.plug_strip", mouth, on)
        source[0].attributes.update(connected_to=outlet["line"]["identity"],
                                    service_connector="power-outlet",direction=on.tolist(),
                                    service_point_m=(mouth+on*(C14_REACH-.012)).tolist())
        cord.parts += source
        out.append((name, cord))
    return out


#: the strip's own protection and supply: a 15 A push-to-reset breaker on its
#: face (a branch circuit's continuous load is held to 80 % of it), its cord
#: to the wall, 14 AWG three-core ending in a NEMA 5-15 plug
STRIP_BREAKER_A, CONTINUOUS_FRACTION = 15.0, 0.8


def strip_supply(strip_doc_nodes, *, floor_y=0.0, run_m=0.6, prefix="power-strip", ceiling=None,
                 remote_wall=False):
    """The strip's breaker and its cord to the wall: [MachinePart]. The
    breaker sits on the strip's face above its outlets; the cord leaves the
    strip's foot, drops to the floor and runs `run_m` back, its NEMA 5-15P
    lying where a wall receptacle would take it. `prefix`: the strip's identity (an added strip's)."""
    import numpy as np
    import connector_bin as cbin
    from light_table_cabling import relaxed_cable_route
    body = next(n for n in strip_doc_nodes if n["identity"].endswith(f"{prefix}.body"))
    c = np.asarray(body["reference_position"], float)
    h = np.asarray(body.get("body_half_extent_m") or body.get("half_extent_m"), float)
    face = c[2] - h[2]
    parts = cbin.push_breaker(f"{prefix}.breaker", (c[0], c[1] + h[1] - 0.025, face), (0.0, 0.0, -1.0),
                              rating_a=STRIP_BREAKER_A)
    if remote_wall:
        return parts
    foot = np.array((c[0], c[1] - h[1] - 0.004, c[2]))
    if ceiling is not None:
        return parts + overhead_feed(prefix,foot,ceiling,amps=15,inlet=body["identity"])
    plug_at = np.array((c[0], floor_y + 0.016, c[2] - run_m))
    tail = plug_at + np.array((0.0, 0.0, 0.0640))        # the plug's relief tip, toward the strip
    points = relaxed_cable_route(tuple(foot), tuple(tail), slack_fraction=0.15, floor_y=floor_y)
    parts += cbin.nema_plug(f"{prefix}.wall_plug", plug_at, (0.0, 0.0, 1.0), amps=15)
    p = np.asarray(points, float)
    mid = p.mean(axis=0)
    from machines import MachinePart
    parts.append(MachinePart(f"{prefix}.wall_cord", "structural-member", tuple(mid.tolist()),
                             tuple(np.maximum(0.5 * (p.max(0) - p.min(0)), 0.0045).tolist()), mass_kg=0.2,
                             material="pvc-grey-light", part_role="mains-cord",
                             attributes={"shape": "swept-tube", "sweep_points_m": (p - mid).tolist(),
                                         "sweep_radius_m": 0.0045, "sweep_sides": 12,
                                         "cable": "SJT 14/3", "plug": "NEMA-5-15P"}))
    return parts


def ups_outlets(doc):
    """[(node, {core: port}, backed)] for every UPS outlet in `doc`: its
    flange node (attributes `ups_outlet`), its face's contacts, and whether
    the battery backs it (else it is a pass-through: surge only)."""
    out = []
    for n in doc["nodes"]:
        spec = n.get("ups_outlet")
        if spec is None:
            continue
        contacts = {}
        for q in n.get("ports", ()):
            role = q.get("port_role", q.get("role", ""))
            if role.startswith("mains-ups-"):
                contacts[role.rsplit("-", 1)[-1] if not role.endswith("earth") else "protective-earth"] = q
        out.append((n, contacts, bool(spec["backed"])))
    return out


def _route_cord(name, start, plug_tail, *, radius=0.0045, floor_y=0.0, slack=0.15, cable="SJT 14/3"):
    import numpy as np
    from light_table_cabling import relaxed_cable_route
    from machines import MachinePart
    p = np.asarray(relaxed_cable_route(tuple(start), tuple(plug_tail), slack_fraction=slack, floor_y=floor_y), float)
    mid = p.mean(axis=0)
    return MachinePart(name, "structural-member", tuple(mid.tolist()),
                       tuple(np.maximum(0.5 * (p.max(0) - p.min(0)), radius).tolist()), mass_kg=0.2,
                       material="pvc-grey-light", part_role="mains-cord",
                       attributes={"shape": "swept-tube", "sweep_points_m": (p - mid).tolist(), "sweep_radius_m": radius,
                                   "sweep_sides": 12, "cable": cable})


def overhead_feed(prefix, start, ceiling, *, amps, inlet):
    """A downward-facing receptacle and its cord, kept behind the rack on a ceiling drop."""
    import numpy as np
    import connector_bin as cbin

    if amps > 20:
        raise ValueError("This ceiling-drop receptacle supports the NEMA 5 rack feeds")
    x, _, z = start
    down, back = (0.,-1.,0.), (0.,0.,-1.)
    face = np.array((x,ceiling-.16,z-.11))
    ceiling_point = (face[0],ceiling,face[2])
    junction = cbin._box(f"{prefix}.ceiling_box",face+(0.,.032,0.),(.047,.029,.047),np.eye(3),
                         "galvanized-steel",role="junction-box",service="electrical")
    conduit = cbin._tube(f"{prefix}.ceiling_conduit",[ceiling_point,face+(0.,.060,0.)],.011,
                         "galvanized-steel",role="power-conduit",service="electrical")
    parts = cbin.nema_receptacle(f"{prefix}.ceiling_outlet",face,down,back,amps=amps)
    plug = cbin.nema_plug(f"{prefix}.ceiling_plug",face,down,back,amps=amps)
    cord = _route_cord(f"{prefix}.wall_cord",start,face+(0.,-.064,0.),slack=.05)
    cord.attributes.update({"plug":f"NEMA-5-{amps}P","fed_from":f"{prefix}.ceiling_outlet"})
    conduit.attributes["rack_ceiling_feed"] = {"outlet":parts[0].identity, "inlet":inlet,
                                                 "cord":cord.identity, "conduit":conduit.identity}
    return [junction,conduit,*parts,*plug,cord]


def strip_feed(strip_doc_nodes, outlet, *, prefix="power-strip", breaker=True):
    """A strip's breaker and its cord into a UPS `outlet` (a ups_outlets
    entry) instead of the wall: [MachinePart]. The cord leaves the strip's
    foot and ends in a C14 plug pushed home in the outlet."""
    import numpy as np
    import connector_bin as cbin
    body = next(n for n in strip_doc_nodes if n["identity"].endswith(".body"))
    c = np.asarray(body["reference_position"], float)
    h = np.asarray(body.get("body_half_extent_m") or body.get("half_extent_m"), float)
    parts = []
    if breaker:
        parts += cbin.push_breaker(f"{prefix}.breaker", (c[0], c[1] + h[1] - 0.025, c[2] - h[2]), (0.0, 0.0, -1.0),
                                   rating_a=STRIP_BREAKER_A)
    node, contacts, backed = outlet
    mid = np.mean([np.asarray(q["position"], float) for q in contacts.values()], axis=0)
    n = np.asarray(node.get("face_normal") or (0.0, 0.0, -1.0), float)
    mouth = mid - n * cbin.C14_HOME
    parts += cbin.iec_c14_plug(f"{prefix}.ups_plug", mouth, n)
    tail = mouth + n * C14_REACH
    foot = np.array((c[0], c[1] - h[1] - 0.004, c[2]))
    cord = _route_cord(f"{prefix}.ups_cord", foot, tail, floor_y=min(foot[1], tail[1]) - 0.08)
    cord.attributes.update({"plug": "IEC-60320-C14", "fed_from": node["identity"], "backed": backed})
    return parts + [cord]


def ups_wall_cord(ups_nodes, *, floor_y=0.0, run_m=0.7, ceiling=None):
    """A UPS's own cord from its gland to the wall: [MachinePart], its plug
    the one the UPS declares (NEMA 5-15P, or an L5-30P for a 30 A unit)
    lying on the floor behind the rack where a wall receptacle takes it."""
    import numpy as np
    import connector_bin as cbin
    gland = next(n for n in ups_nodes if n.get("mains_input"))
    plug, amps = gland["mains_input"]["plug"], gland["mains_input"]["amps"]
    c = np.asarray(gland["reference_position"], float)
    start = c + np.array((0.0, 0.0, -0.022))
    prefix = gland["identity"].rsplit(".", 1)[0]
    if ceiling is not None:
        return overhead_feed(prefix,start,ceiling,amps=amps,inlet=gland["identity"])
    plug_at = np.array((c[0], floor_y + 0.024, c[2] - run_m))
    if plug.startswith("NEMA-L5"):
        parts = cbin.nema_locking_plug(f"{prefix}.wall_plug", plug_at, (0.0, 0.0, 1.0), amps=amps)
        tail = plug_at + np.array((0.0, 0.0, 0.082))
        radius = 0.0068
    else:
        parts = cbin.nema_plug(f"{prefix}.wall_plug", plug_at, (0.0, 0.0, 1.0), amps=amps)
        tail = plug_at + np.array((0.0, 0.0, 0.0640))
        radius = 0.0045
    cord = _route_cord(f"{prefix}.wall_cord", start, tail, radius=radius, floor_y=floor_y,
                       cable="SJT 10/3" if amps > 15 else "SJT 14/3")
    cord.attributes.update({"plug": plug, "amps": amps})
    return parts + [cord]


def power_budget(doc):
    """What the rack draws on the strip's breaker: {instrument: nameplate
    watts}, their sum, the amps at the mains volts, and the fraction of the
    breaker's continuous rating that is."""
    rated = {p: float(n["law"]["parameters"]["mains_rated_w"]) for p, n in _inlet_nodes(doc).items()}
    total = sum(rated.values())
    amps = total / lab.MAINS_V
    return {"instruments_w": rated, "total_w": total, "amps": amps, "breaker_a": STRIP_BREAKER_A,
            "continuous_a": STRIP_BREAKER_A * CONTINUOUS_FRACTION,
            "load_fraction": amps / (STRIP_BREAKER_A * CONTINUOUS_FRACTION)}


def plugged(doc, *, strip=None):
    """{placement: (outlet index, the cord's electrical run)}: the outlet
    each instrument's cord is plugged into, from the cords' terminal
    connections."""
    inlet_part = {c["line"]["part"]: p for p, c in inlets(doc).items()}
    outlet_of = {c["line"]["part"]: k for k, c in outlets(doc)
                 if strip is None or c["line"]["part"].rsplit("/",1)[0]==strip}
    contact_part = {q["identity"]: q["part"] for n in doc["nodes"] for q in n.get("ports", ())}
    end_parts = {}
    for n in doc["nodes"]:
        for q in n.get("ports", ()):
            if q.get("connected_to") in contact_part:
                end_parts.setdefault(n["identity"], set()).add(contact_part[q["connected_to"]])
    found = {}
    for e in doc.get("edges", ()):
        if e.get("transport_domain") != "electrical" or not e.get("conductors"):
            continue
        parts = end_parts.get(e["a"], set()) | end_parts.get(e["b"], set())
        placement = next((inlet_part[p] for p in parts if p in inlet_part), None)
        k = next((outlet_of[p] for p in parts if p in outlet_of), None)
        if placement is not None and k is not None:
            found[placement] = (k, e)
    return found


def _copper(run, core):
    conductor = next(c for c in run["conductors"] if c["role"] == core)
    return float(conductor["resistance_ohm"])


def wire_strip(doc):
    """Write each plugged cord's line and neutral copper into the strip
    law's parameters for its outlet (in place); returns the strip node."""
    strips = [n for n in doc["nodes"] if (n.get("law") or {}).get("module") == "power_strip_law"]
    for strip in strips:
        params = strip["law"].setdefault("parameters", {})
        for _placement, (k, run) in plugged(doc,strip=strip["identity"].rsplit("/",1)[0]).items():
            params[f"outlet_{k}_line_ohm"] = _copper(run, "line")
            params[f"outlet_{k}_neutral_ohm"] = _copper(run, "neutral")
    return strips[0]


def _law_value(module, stage, column, values):
    """Evaluate one law equation's right-hand side at `values`."""
    import importlib
    eq = next(e for e in importlib.import_module(module).stage_laws()[stage] if str(e.lhs) == column)
    return float(eq.rhs.subs({sp.Symbol(k, real=True): v for k, v in values.items()}))


def inlet_admittance(inlet_law, filament_k=None):
    """The admittance an inlet's laws publish (mains_inlet_law's `inlet`),
    its winding's load from incandescent_law's lamp_port at `filament_k`."""
    import incandescent_law
    import mains_inlet_law
    values = {**mains_inlet_law.PARAMS, **inlet_law["parameters"]}
    if "winding" in inlet_law["stages"]:
        lamp = {**incandescent_law.PARAMS, "lamp_count": 2.0}
        if filament_k is not None:
            lamp["filament_temperature_k"] = filament_k
        values["winding_admittance_s"] = _law_value("incandescent_law", "lamp_port", "winding_admittance_s", lamp)
    return _law_value("mains_inlet_law", "inlet", "inlet_admittance_s", values)


def rack_power_circuit(doc, power=None, filament_k=None):
    """The reference circuit, from the placed conductors: the strip law's
    wall and strip cord, each plugged cord's line and neutral copper, each
    switched-on instrument's published admittance across its inlet.
    `power` {placement: 0/1} (default on); `filament_k` {placement: K}."""
    power, filament_k = power or {}, filament_k or {}
    p = {**power_strip_law.PARAMS, **wire_strip(doc)["law"]["parameters"]}
    elements = [VoltageSource("wall", "wall_neutral", "wall_line", emf_v=p["wall_v"],
                              internal_resistance_ohm=p["wall_ohm"]),
                Branch("strip_cord.line", "wall_line", "strip_line", "resistor", p["strip_line_ohm"]),
                Branch("strip_cord.neutral", "strip_neutral", "wall_neutral", "resistor", p["strip_neutral_ohm"])]
    nodes = _inlet_nodes(doc)
    for placement, (k, run) in plugged(doc).items():
        line, neutral = f"{placement}.line", f"{placement}.neutral"
        elements += [Branch(f"{placement}.cord.line", "strip_line", line, "resistor", _copper(run, "line")),
                     Branch(f"{placement}.cord.neutral", neutral, "strip_neutral", "resistor",
                            _copper(run, "neutral"))]
        if power.get(placement, 1):
            g = inlet_admittance(nodes[placement]["law"], filament_k.get(placement))
            elements.append(Branch(f"{placement}.load", neutral, line, "conductance", g))
    return assemble("rack-mains", elements, ports=("wall_line", "wall_neutral"), label="rack mains")


def solve_rack_power(doc, power=None, filament_k=None):
    """{"strip_v", "instruments": {placement: {"outlet", "inlet_v"}}} from
    circuit_graph's solve of the reference circuit."""
    circuit, injections = rack_power_circuit(doc, power, filament_k)
    phi = circuit.solve(0.0, reference="wall_neutral", injected=injections)
    out = {placement: {"outlet": k, "inlet_v": (phi[f"{placement}.line"] - phi[f"{placement}.neutral"]).real}
           for placement, (k, _run) in plugged(doc).items()}
    return {"strip_v": (phi["strip_line"] - phi["strip_neutral"]).real, "instruments": out}
