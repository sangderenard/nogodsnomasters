"""Routed five-volt light-table leads in the existing Machine electrical graph.

The route is a simple gravity-sagging, inextensible cable approximation. Its
sampled length, rather than endpoint distance, is the copper length supplied
to electrical_hardware.build_cable. The programmer/supply/load circuit must
still connect these declared terminals before any laser gain is derived from
voltage or current.
"""

from __future__ import annotations

import math

import numpy as np

from assembly_ports import PartPort
from electrical_hardware import build_cable
from hardware_catalogue import flexible_power
from hardware_construction import authored, route_length_m


def relaxed_cable_route(a, b, *, slack_fraction=0.12, samples=24, floor_y=None):
    """Return a downward relaxed centreline with the requested free length.

    A parabolic sag is the small-sag form of a hanging cable. Bisection chooses
    its depth from the cable's authored slack, so the electrical and visual
    route use the same arc length. Contact with a floor or obstacle is not
    solved here; a route that crosses the declared floor is refused.
    """
    a, b = tuple(float(v) for v in a), tuple(float(v) for v in b)
    if len(a) != 3 or len(b) != 3 or not all(map(math.isfinite, a + b)):
        raise ValueError("Cable endpoints need finite XYZ metres")
    if not math.isfinite(slack_fraction) or not 0 <= slack_fraction <= 1:
        raise ValueError("Cable slack fraction must be 0..1")
    if isinstance(samples, bool) or not isinstance(samples, int) or not 4 <= samples <= 128:
        raise ValueError("Cable samples must be 4..128")
    if floor_y is not None and (not math.isfinite(floor_y) or min(a[1], b[1]) < floor_y):
        raise ValueError("Cable endpoints must be above the finite floor")
    chord = math.dist(a, b)
    if chord <= 0:
        raise ValueError("Cable endpoints must be separate")
    target = chord * (1 + slack_fraction)

    def path(sag):
        return tuple(tuple(a[k] * (1-t) + b[k] * t - (4*sag*t*(1-t) if k == 1 else 0)
                           for k in range(3)) for t in (i/samples for i in range(samples+1)))

    lo, hi = 0.0, chord
    while route_length_m(path(hi)) < target:
        hi *= 2
    for _ in range(55):
        mid = (lo+hi)/2
        if route_length_m(path(mid)) < target:
            lo = mid
        else:
            hi = mid
    points = path((lo+hi)/2)
    if floor_y is not None and min(p[1] for p in points) < floor_y:
        raise ValueError("Cable slack reaches the floor; route needs a supported contact point")
    return points


def laser_lead(identity, supply_ports, load_ports, *, slack_fraction=0.12,
               floor_y=None, temperature_c=20.0):
    """Make the actual two-core Machine cable between named electrical ports.

    Each endpoint is a mapping of ``positive`` and ``return`` to graph port
    records with world-space positions in metres. The cable keeps all four
    terminal identities; it does not pretend to solve the supply/diode circuit.
    """
    for end in (supply_ports, load_ports):
        if set(end) != {"positive", "return"}:
            raise ValueError("Laser lead needs positive and return contacts at both ends")
        for port in end.values():
            if port.get("kind") != "electrical-contact" or not port.get("identity") or len(port.get("position", ())) != 3:
                raise ValueError("Laser lead endpoints need named electrical contacts")
    midpoint = lambda end: tuple((float(end["positive"]["position"][k]) +  # noqa: E731
                                  float(end["return"]["position"][k]))/2 for k in range(3))
    points = relaxed_cable_route(midpoint(supply_ports), midpoint(load_ports),
                                 slack_fraction=slack_fraction, floor_y=floor_y)
    service = authored({"identity": "light-table.5vdc", "arrangement": "dc-two-wire",
                        "line_voltage_v": 5.0, "frequency_hz": 0.0,
                        "line_neutral_voltage_v": None}, "electrical-service",
                       "Existing bench supply feeds the stage programmer")
    specimen = flexible_power(identity, "industrial", 20, ("positive", "return"), service)
    cable = build_cable(specimen, identity=identity, points=points,
                        preview_radius_m=0.002, temperature_c=temperature_c)
    for part, end in zip(cable.parts, (supply_ports, load_ports)):
        positive = part.ports[0]
        positive.position = np.asarray(end["positive"]["position"], dtype=float)
        positive.connected_to = end["positive"]["identity"]
        part.ports.append(PartPort(f"{part.identity}.return", part.identity,
                                   "electrical-cable-end",
                                   np.asarray(end["return"]["position"], dtype=float),
                                   positive.direction.copy(), positive.radius_m, False,
                                   connected_to=end["return"]["identity"],
                                   fluid="electricity"))
    return cable
