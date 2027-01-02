"""The Machine Sim autopilot socket and its compiled feedback law."""
from __future__ import annotations

from functools import lru_cache

import pcb

import avatar_drone
import board_from_pcb
import board_layout

NAME = "drone-autopilot"
LAW = "drone_autopilot"
RATE = 60
RESERVED_CONTACTS = 8
TANKS = 3
CAMERAS = 6
STRUTS = 3
FUEL_MODES = ("Compressed gas", "Liquid propellant", "Steam", "Cold propellant")


@lru_cache(maxsize=1)
def equipment():
    body = avatar_drone.drone()
    thrusters = tuple((p.attributes["thruster_id"], tuple(p.attributes["thruster_axis"]))
                      for p in body.parts if p.attributes.get("thruster_id"))
    servos = tuple(p.identity.rpartition('.')[2] for p in body.parts
                   if p.part_role.startswith("grasper") and isinstance(p.attributes.get("joint"), dict))
    return thrusters, servos


def contacts():
    """Every name, direction and field position on the standard socket."""
    thrusters, servos = equipment()
    for index, (name, _) in enumerate(thrusters):
        for field, direction in (("throttle", "out"), ("flow", "in"), ("load", "in"),
                                 ("vector_x", "out"), ("vector_z", "out"),
                                 ("ignition", "out"), ("fuel_source", "out")):
            yield f"{name}_{field}", direction, field, index
    for count, bus, direction in ((TANKS, "tank_level", "in"), (CAMERAS, "camera_feed", "in"),
                                   (STRUTS, "landing_strut", "out")):
        for index in range(count):
            yield f"{bus}_{index + 1}", direction, bus, index
    for index, name in enumerate(servos):
        yield f"servo_{name}", "out", "arm_servo", index
    for name, direction in (("voltage", "in"), ("current", "in"), ("battery_charge", "in"), ("hose_motor", "out"),
                            ("raw", "out"), ("integrated", "out")):
        yield name, direction, name, None


def chip():
    pins = tuple(pcb.Pin(name, direction, pcb.Signal("f64", rate_hz=RATE,
                                                    frame=3 if field in {"raw", "integrated"} else 1, meaning=field))
                 for name, direction, field, _ in contacts())
    return pcb.Chip(NAME, "sympy", pins, source="drone_autopilot:PILOT_SOURCE")


def pinout():
    side, numbered = board_from_pcb.cpu_contacts(chip(), RESERVED_CONTACTS)
    functions = {name: (direction, field, index) for name, direction, field, index in contacts()}
    return {
        "standard": NAME, "side": side,
        "contacts": [dict(pad=number, name=name, direction=functions[name][0], field=functions[name][1],
                          element=functions[name][2]) if name in functions else dict(pad=number, name=name)
                     for name, number in numbered.items()],
        "optional": list(range(len(numbered) + 1, side * side + 1)),
        "fuel_modes": FUEL_MODES, "serial_triplets": ("raw", "integrated"),
    }


@lru_cache(maxsize=1)
def card():
    job = board_from_pcb.cpu_contact_card(chip(), RESERVED_CONTACTS)
    if job.unrouted:
        raise ValueError(f"The autopilot card has unrouted nets: {job.unrouted}")
    return job


def fabrication_key():
    return board_layout.fabrication_key(board_layout.fabrication_files(card()))


PILOT_SOURCE = '''
def drone_autopilot_row(position, velocity, target, memory, interval, armed):
    raw = target - position
    integrated = (memory + interval * raw).clamp(min=-1.5, max=1.5) * armed
    demand = (raw * 2.0 - velocity * 2.6 + integrated * 0.28) * armed
    return raw, integrated, demand
'''

LAWS = {LAW: (PILOT_SOURCE, {"position": (1, 3), "velocity": (1, 3), "target": (1, 3),
                            "memory": (1, 3), "interval": (1, 1), "armed": (1, 1)},
                          {"raw": (1, 3), "integrated": (1, 3), "demand": (1, 3)})}
