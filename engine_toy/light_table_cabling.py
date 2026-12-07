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
    route use the same arc length. With a support surface, the sag stops at it;
    any remaining slack bends sideways on the surface instead of disappearing
    through the table. Other obstacle contacts are not modeled here.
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

    horizontal = math.hypot(b[0]-a[0], b[2]-a[2])
    sideways = (-(b[2]-a[2])/horizontal, (b[0]-a[0])/horizontal) if horizontal else (1.0, 0.0)
    def path(sag, bend=0.0):
        points = []
        for i in range(samples+1):
            t = i/samples
            spread = bend * math.sin(math.pi*t)
            y = a[1]*(1-t)+b[1]*t-4*sag*t*(1-t)
            points.append((a[0]*(1-t)+b[0]*t+sideways[0]*spread,
                           max(floor_y, y) if floor_y is not None else y,
                           a[2]*(1-t)+b[2]*t+sideways[1]*spread))
        return tuple(points)

    if floor_y is None:
        limit = chord
        while route_length_m(path(limit)) < target:
            limit *= 2
    else:
        # The largest sag that leaves every sampled point on or above the
        # support. Beyond this point slack lies sideways on that surface.
        limit = min((a[1]*(1-t)+b[1]*t-floor_y)/(4*t*(1-t))
                    for t in (i/samples for i in range(1,samples)))
        limit = max(0.0, limit)
    if route_length_m(path(limit)) >= target:
        lo, hi = 0.0, limit
        for _ in range(55):
            mid = (lo+hi)/2
            if route_length_m(path(mid)) < target:lo = mid
            else:hi = mid
        points = path((lo+hi)/2)
    else:
        lo, hi = 0.0, max(chord*0.1, 1e-6)
        while route_length_m(path(limit, hi)) < target:hi *= 2
        for _ in range(55):
            mid = (lo+hi)/2
            if route_length_m(path(limit, mid)) < target:lo = mid
            else:hi = mid
        points = path(limit, (lo+hi)/2)
    return points


def laser_lead(identity, supply_ports, load_ports, *, slack_fraction=0.12,
               floor_y=None, temperature_c=20.0):
    """Make the actual two-core Machine cable between named electrical ports.

    Each endpoint is a mapping of ``positive`` and ``return`` to graph port
    records with world-space positions in metres. The cable keeps all four
    terminal identities; it does not pretend to solve the supply/diode circuit.
    """
    return _routed_lead(identity, supply_ports, load_ports, ("positive", "return"),
                        slack_fraction=slack_fraction, floor_y=floor_y,
                        temperature_c=temperature_c)


def pot_lead(identity, programmer_ports, pot_ports, *, slack_fraction=0.12,
             floor_y=None, temperature_c=20.0):
    """The three-core Machine cable from a programmer pot port to its wiper."""
    return _routed_lead(identity, programmer_ports, pot_ports,
                        ("reference", "wiper", "return"),
                        slack_fraction=slack_fraction, floor_y=floor_y,
                        temperature_c=temperature_c)


def pose_control_lead(identity, programmer_ports, mount_ports, *, slack_fraction=0.12,
                      floor_y=None, temperature_c=20.0):
    """One routed four-core Machine cable: supply pair and differential data pair."""
    return _routed_lead(identity, programmer_ports, mount_ports,
                        ("power-positive", "power-negative", "data-a", "data-b"),
                        slack_fraction=slack_fraction, floor_y=floor_y,
                        temperature_c=temperature_c,
                        service_identity="light-table.5v-control-data")


def _routed_lead(identity, source_ports, load_ports, roles, *, slack_fraction,
                 floor_y, temperature_c, service_identity="light-table.5vdc",
                 arrangement="dc-two-wire"):
    for end in (source_ports, load_ports):
        if set(end) != set(roles):
            raise ValueError(f"{identity}: lead needs {roles} contacts at both ends")
        for port in end.values():
            if port.get("kind") != "electrical-contact" or not port.get("identity") or len(port.get("position", ())) != 3:
                raise ValueError(f"{identity}: lead endpoints need named electrical contacts")
    midpoint = lambda end: tuple(sum(float(end[role]["position"][k]) for role in roles)/len(roles)  # noqa: E731
                                 for k in range(3))
    points = relaxed_cable_route(midpoint(source_ports), midpoint(load_ports),
                                 slack_fraction=slack_fraction, floor_y=floor_y)
    service = authored({"identity": service_identity, "arrangement": arrangement,
                        "line_voltage_v": 5.0, "frequency_hz": 0.0,
                        "line_neutral_voltage_v": None}, "electrical-service",
                       "Existing bench supply feeds the stage programmer")
    specimen = flexible_power(identity, "industrial", 20, roles, service)
    cable = build_cable(specimen, identity=identity, points=points,
                        preview_radius_m=0.002, temperature_c=temperature_c)
    for part, end in zip(cable.parts, (source_ports, load_ports)):
        first = part.ports[0]
        first.position = np.asarray(end[roles[0]]["position"], dtype=float)
        first.connected_to = end[roles[0]]["identity"]
        for role in roles[1:]:
            part.ports.append(PartPort(f"{part.identity}.{role}", part.identity,
                                       "electrical-cable-end",
                                       np.asarray(end[role]["position"], dtype=float),
                                       first.direction.copy(), first.radius_m, False,
                                       connected_to=end[role]["identity"],
                                       fluid="electricity"))
    return cable
