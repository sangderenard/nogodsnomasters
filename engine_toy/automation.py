"""Servo'd controls and the automation port: every control can be moved by
the machine itself, and a remote moves it through a serial port.

By default every knob, rotary switch and slide fader on a machine is the
motorised kind, as on an automated console:
  * a knob or a rotary switch turns on a motorised pot: a small DC gearmotor
    behind its pot, coupled through a slip clutch so a hand can still turn it
    (a switch's motor steps between its detents);
  * a fader is a motorised fader: a DC motor at the foot of its track
    driving the wiper by a belt, a touch-sense line on its cap's stem.
Each control is numbered as an automation channel (in the order of its
identity) and declares it, `automation_channel`.

A machine with controls carries an automation port on its back: a DE-9
female wired as the Sony 9-pin (RS-422) remote that VTRs and decks have taken
for decades: frame ground on 1 and 9, transmit A/B on 7 and 2, receive A/B on
3 and 8, the commons on 4 and 6. It declares its channels: each control, the
column it sets, its kind. An automator (automator.py) sends channel values
down a D-sub cable into it.

`fit` adds both to a built machine; it is idempotent, and a machine that
declares `automation: False` (the automator itself) is left alone. Machines
are fitted when a bench or rack composes them (light_table_scene.compose)
and when the catalogue builds them (studio_parts).
"""
from __future__ import annotations

import numpy as np

from machines import MachinePart

#: the roles that are controls a servo moves (a button's is a push solenoid)
CONTROL_ROLES = ("control-knob", "control-fader", "control-button")
#: a push solenoid behind a button: its frame's half extents
SOLENOID_HALF = (0.0060, 0.0050, 0.0090)
#: a gearmotor behind a pot: the can's radius and length, the gearbox's half
#: extents, how far behind the panel's face it starts
POT_MOTOR = (0.0062, 0.0200)
POT_GEARBOX = (0.0075, 0.0075, 0.0040)
POT_MOTOR_BEHIND = 0.0140
#: a motorised fader's motor at its track's foot, and its belt
FADER_MOTOR = (0.0055, 0.0150)
FADER_BELT_HALF = (0.0006, None, 0.0020)
#: the Sony 9-pin remote's pinout (the controlled machine's female)
SONY_9PIN = {1: "frame ground", 2: "transmit B", 3: "receive A", 4: "transmit common",
             5: "spare", 6: "receive common", 7: "transmit A", 8: "receive B", 9: "frame ground"}
#: the DE-9's flange (half extents across and up) and its clearance
PORT_HALF, PORT_CLEAR = (0.0157, 0.0064), 0.0015


def _drum(identity, centre, axis, radius, length, material, role, **attrs):
    axis = np.asarray(axis, float)
    half = np.abs(axis) * 0.5 * length + (1.0 - np.abs(axis)) * radius
    return MachinePart(identity, "structural-member", tuple(map(float, centre)), tuple(map(float, half)),
                       mass_kg=0.02, material=material, part_role=role,
                       attributes={"shape": "drum", "drum_axis": axis.tolist(), "drum_radius_m": radius,
                                   "drum_length_m": length, **attrs})


def _box(identity, centre, half, material, role, **attrs):
    return MachinePart(identity, "structural-member", tuple(map(float, centre)), tuple(map(float, half)),
                       mass_kg=0.005, material=material, part_role=role, attributes=dict(attrs))


def _knob_face(p):
    """A knob's panel face z (its drum stands on it, along +z)."""
    a = p.attributes
    return p.position[2] - 0.5 * a.get("drum_length_m", 2.0 * p.half_extent_m[2])


def servo_parts(control, channel):
    """The servo behind `control`: [MachinePart]."""
    ident, a = control.identity, control.attributes
    x, y, z = control.position
    if control.part_role == "control-fader":
        travel = float(a.get("control_travel_m", 0.06))
        face = z - control.half_extent_m[2] - 0.004
        foot = (x, y - (float(a.get("control_position", 0.5)) - 0.5) * travel - 0.5 * travel - 0.011,
                face - 0.010)
        r, length = FADER_MOTOR
        mid = y - (float(a.get("control_position", 0.5)) - 0.5) * travel
        return [_drum(f"{ident}.servo_motor", foot, (0.0, 0.0, -1.0), r, length, "steel-plate", "servo-motor",
                      servo="motorised-fader", automation_channel=channel),
                _box(f"{ident}.servo_belt", (x + 0.0045, mid, face - 0.006),
                     (FADER_BELT_HALF[0], 0.5 * travel + 0.008, FADER_BELT_HALF[2]), "black_matte_paint",
                     "servo-belt")]
    if control.part_role == "control-button":
        spec = a.get("button_spec")
        if spec is not None and spec["actuator"] != "solenoid":
            return []
        face = z - control.half_extent_m[2]
        return [_box(f"{ident}.servo_solenoid", (x, y, face - 0.012 - SOLENOID_HALF[2]), SOLENOID_HALF,
                     "steel-plate", "servo-solenoid", servo="push-solenoid", automation_channel=channel)]
    face = _knob_face(control)
    stepped = bool(a.get("control_positions"))
    gz = face - POT_MOTOR_BEHIND - POT_GEARBOX[2]
    r, length = POT_MOTOR
    return [_box(f"{ident}.servo_gearbox", (x, y, gz), POT_GEARBOX, "black_matte_paint", "servo-gearbox",
                 servo="stepper" if stepped else "motorised-pot", automation_channel=channel),
            _drum(f"{ident}.servo_motor", (x, y, gz - POT_GEARBOX[2] - 0.5 * length), (0.0, 0.0, -1.0), r,
                  length, "steel-plate", "servo-motor")]


def servo_kind(c):
    if c.part_role == "control-fader":
        return "motorised-fader"
    if c.part_role == "control-button":
        if c.attributes.get("button_spec", {}).get("actuator") == "logic":
            return "logic-button"
        return "push-solenoid"
    return "stepper" if c.attributes.get("control_positions") else "motorised-pot"


def automated(role, attrs):
    """Whether a control is one the automation moves: a knob, fader or
    switch on the panel, not the mains rocker (power stays a hand's)."""
    return (role in CONTROL_ROLES and attrs.get("control_role") != "power"
            and attrs.get("button_spec", {}).get("actuator") != "hand")


def controls(machine):
    """The machine's servo'd controls, in channel order."""
    return sorted((p for p in machine.parts if automated(p.part_role, p.attributes)), key=lambda p: p.identity)


def _back(machine):
    return next((p for p in machine.parts if p.attributes.get("hull") == "back-panel"), None)


def _free_spot(machine, back, half=None):
    """Where on the back a DE-9's flange (or a flange of `half` (x, y) extents)
    fits clear of everything already on it: (x, y) or None. Scans from the top
    left, as a panel layout would."""
    px, py, pz = back.position
    hx, hy, hz = back.half_extent_m
    face = pz - hz
    taken = []
    for p in machine.parts:
        if p is back or p.attributes.get("hull"):
            continue
        x, y, z = p.position
        ex, ey, ez = p.half_extent_m
        if z - ez < face + 0.0015 and z + ez > face - 0.08:     # on or through the back
            taken.append((x - ex, x + ex, y - ey, y + ey))
    hx_port, hy_port = half or PORT_HALF
    w, h = hx_port + PORT_CLEAR, hy_port + PORT_CLEAR
    x0, x1 = px - hx + 0.012 + w, px + hx - 0.012 - w
    y0, y1 = py - hy + 0.003 + h, py + hy - 0.004 - h
    if x1 < x0 or y1 < y0:
        return None
    for y in np.arange(y1, y0 - 1e-9, -0.001):
        for x in np.arange(x0, x1 + 1e-9, 0.002):
            if all(x + w <= a or x - w >= b or y + h <= c or y - h >= d for a, b, c, d in taken):
                return float(x), float(y), face
    return None


_SUSPENDED = [0]


class suspended:
    """While a product is assembled from its host and inserts, `fit` leaves
    the pieces alone; the assembly is fitted whole."""

    def __enter__(self):
        _SUSPENDED[0] += 1

    def __exit__(self, *_exc):
        _SUSPENDED[0] -= 1


def _control_name(identity):
    """A control's name on its machine's channel list: its own name, after
    the insert it sits in where it sits in one ("osc_3/knob_coarse")."""
    head, _, own = identity.rpartition(".")
    insert = head.rpartition("/")[0]
    return f"{insert}/{own}" if insert else own


def _assign_channels(law_nodes, channels):
    """Write each automated control's channel onto the chip that holds its
    setting as state (a law node listing it in `controls`): the chip's
    `chan_<setting>` parameter, read by its servo (servo_chip)."""
    by_column = {c["column"]: c["channel"] for c in channels if c.get("column")}
    for attrs in law_nodes:
        law = attrs.get("law")
        if not law or not attrs.get("controls"):
            continue
        params = law.setdefault("parameters", {})
        for col in attrs["controls"]:
            if col in by_column:
                params[f"chan_{col}"] = float(by_column[col])


def _port_attributes(channels, flow):
    """The DE-9's head: a socket whose in-row ports are the lanes."""
    import servo_chip
    return {"protocol": "Sony 9-pin RS-422", "channels": channels, "control_label": "AUTOMATION",
            "carries": "automation", "flow": flow, "connector_flow": flow,
            "law_ports": [{"name": n, "carries": n if flow == "in" else "send_" + n[len("lane_"):], "flow": flow}
                          for n, _f in servo_chip.lane_ports()]}


def fit(machine):
    """Servos behind every control and the automation port on the back:
    the machine, fitted in place. A machine with no controls, no back, or
    marked `automation: False` is returned as it is."""
    if _SUSPENDED[0]:
        return machine
    parts = getattr(machine, "parts", None)
    if parts is None and getattr(machine, "document", None) is not None:
        return _fit_assembly(machine)
    if parts is None or (getattr(machine, "attributes", None) or {}).get("automation") is False:
        return machine
    ctrls = controls(machine)
    # fitted once: a machine that was fitted carries its channels (compose may see it again), or has a
    # receiving port on its back (a controller's own OUT port, as a sequencer's, is not one)
    if not ctrls or "automation_channels" in (getattr(machine, "attributes", None) or {}) or \
            any(p.part_role == "automation-port" and p.attributes.get("flow") != "out" for p in parts):
        return machine
    channels = []
    from light_table_parts import _contact
    for k, c in enumerate(ctrls, start=1):
        c.attributes["automation_channel"] = k
        c.attributes["servo"] = servo_kind(c)
        servo = servo_parts(c, k)
        machine.parts += servo
        machine.lines.append(_contact(f"{c.identity}_servo_drives", servo[0].identity, c.identity))
        channels.append({"channel": k, "control": _control_name(c.identity),
                         "column": c.attributes.get("law_column") or c.attributes.get("control_role"),
                         "servo": c.attributes["servo"],
                         "positions": list(c.attributes.get("control_positions") or [])})
    back = _back(machine)
    spot = _free_spot(machine, back) if back is not None else None
    attrs = getattr(machine, "attributes", None)
    if attrs is None:
        machine.attributes = attrs = {}
    attrs["automation_channels"] = channels
    _assign_channels([p.attributes for p in machine.parts], channels)
    if spot is None:
        attrs["automation_port"] = "no room on the back"
        return machine
    import connector_bin as cbin
    x, y, face = spot
    ident = machine.parts[0].identity.split(".")[0]
    port = cbin.dsub(f"{ident}.automation", (x, y, face), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="E",
                     gender="female", mount="panel", pinout=SONY_9PIN)
    head = port[0]
    head.part_role = "automation-port"
    head.attributes.update(_port_attributes(channels, "in"))
    machine.parts += port
    machine.lines.append(_contact(f"{ident}.back_holds_automation", back.identity, head.identity))
    return machine


class _NodePart:
    """A graph node seen as a part (identity, role, position, half extents,
    attributes): what `fit` reads of a control in an assembly."""

    def __init__(self, node):
        self.node = node
        self.identity = node["identity"]
        self.part_role = node.get("part_role")
        self.position = tuple(node["reference_position"])
        self.half_extent_m = tuple(node.get("body_half_extent_m") or node.get("half_extent_m") or (0.0, 0.0, 0.0))
        self.attributes = node


def _fit_assembly(machine):
    """`fit` for an assembled machine (modular_assembly): its controls are
    its inserts' and its host's, its back is its host's; the servos and the
    port are built as parts and composed into its graph."""
    doc = machine.document
    if doc.get("automation") is False or any(n.get("part_role") == "automation-port" and n.get("flow") != "out" for n in doc["nodes"]):
        return machine
    ctrls = sorted((_NodePart(n) for n in doc["nodes"] if automated(n.get("part_role"), n)),
                   key=lambda p: p.identity)
    if not ctrls:
        return machine
    from machines import Machine
    from light_table_parts import _contact
    extra = Machine(identity=f"{machine.identity}.automation_fit", label="servos")
    extra.parts, extra.lines, channels = [], [], []
    for k, c in enumerate(ctrls, start=1):
        c.node["automation_channel"] = k
        c.node["servo"] = servo_kind(c)
        extra.parts += servo_parts(c, k)
        channels.append({"channel": k, "control": _control_name(c.identity),
                         "column": c.node.get("law_column") or c.node.get("control_role"),
                         "servo": c.node["servo"], "positions": list(c.node.get("control_positions") or [])})
    doc["automation_channels"] = channels
    _assign_channels(doc["nodes"], channels)
    back = next((n for n in doc["nodes"] if n.get("hull") == "back-panel"), None)
    if back is not None:
        host = Machine(identity="probe", label="")
        host.parts = [_NodePart(n) for n in doc["nodes"]]
        b = next(p for p in host.parts if p.node is back)
        b.attributes = {"hull": "back-panel"}
        for p in host.parts:
            if p is not b and p.node.get("hull"):
                p.attributes = {"hull": p.node["hull"]}
        spot = _free_spot(host, b)
        if spot is None:
            doc["automation_port"] = "no room on the back"
        else:
            import connector_bin as cbin
            x, y, face = spot
            root = back["identity"].rsplit(".", 1)[0]
            port = cbin.dsub(f"{root}.automation", (x, y, face), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="E",
                             gender="female", mount="panel", pinout=SONY_9PIN)
            port[0].part_role = "automation-port"
            port[0].attributes.update(_port_attributes(channels, "in"))
            extra.parts += port
    g = extra.build_graph()
    doc["nodes"] += g["nodes"]
    doc["edges"] = list(doc.get("edges", [])) + list(g.get("edges", []))
    return machine
