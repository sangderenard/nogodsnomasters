"""Routed five-volt light-table leads in the existing Machine electrical graph.

The route is a uniform inextensible cable's catenary, lying on its support
where it reaches it. Its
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


def _bisect(f, lo, hi, *, steps=200):
    """The root of f between lo and hi, where f changes sign."""
    flo = f(lo)
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm < 0) == (flo < 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _catenary_parameter(span, height, length):
    """The catenary parameter a (horizontal tension over weight per length) of
    a cable `length` long hung across a horizontal `span` with a `height`
    difference: sqrt(L^2 - h^2) = 2 a sinh(span / 2a)."""
    want = math.sqrt(length * length - height * height)
    # in u = span / 2a: sinh(u) / u = want / span, increasing in u from 1
    ratio = want / span
    hi = 1.0
    while math.sinh(hi) / hi < ratio:
        hi *= 2.0
    u = _bisect(lambda u: math.sinh(u) / u - ratio, 1e-12, hi)
    return span / (2.0 * u)


def relaxed_cable_route(a, b, *, slack_fraction=0.12, samples=24, floor_y=None):
    """Return a hanging cable's centreline between two terminals, its length
    the chord's plus the authored slack.

    The cable is uniform, flexible and inextensible, so it hangs as a
    catenary in the vertical plane through its ends: its parameter comes from
    the span, the height difference and the length, and its lowest point
    lies toward the lower end. With a support surface (`floor_y`) the cable
    that would hang below it lies on it instead: two catenary arcs, each
    meeting the surface level at its touchdown, and the length between them
    lying straight along the span; when there is more cable than dropping
    straight down and running straight across takes, that floor run bows
    sideways on the surface (a circular arc). Ends on one vertical line hang
    as a fold. Points are evenly spaced along the cable, and the curve is
    solved for the length that makes the sampled polyline itself the
    authored length, so the electrical and the drawn route agree exactly.
    Other obstacle contacts are not modeled here.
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
    if slack_fraction == 0:
        return tuple(tuple(a[k] + (b[k] - a[k]) * i / samples for k in range(3))
                     for i in range(samples + 1))
    # the sampled chords are shorter than the arc: solve the arc's length so
    # the polyline is the target
    lo, hi = target, 1.5 * target
    while route_length_m(_cable_points(a, b, hi, samples, floor_y)) < target:
        hi = 2.0 * hi
    length = _bisect(lambda n: route_length_m(_cable_points(a, b, n, samples, floor_y)) - target,
                     lo, hi, steps=80)
    return _cable_points(a, b, length, samples, floor_y)


def _cable_points(a, b, length, samples, floor_y):
    """`samples + 1` points evenly along a cable `length` long between a and b."""
    span = math.hypot(b[0] - a[0], b[2] - a[2])
    rise = b[1] - a[1]
    # the vertical plane through the ends: along (horizontal), sideways on the floor
    along = ((b[0] - a[0]) / span, (b[2] - a[2]) / span) if span > 1e-12 else (1.0, 0.0)
    side = (-along[1], along[0])

    def lift(x, y, z=0.0):
        """A point (x along the span, height y, z sideways) to world."""
        return (a[0] + along[0] * x + side[0] * z, y, a[2] + along[1] * x + side[1] * z)

    pieces = []   # (length, f(s) -> point) in order along the cable
    if span <= 1e-12 or length * length - rise * rise <= 1e-18:
        # ends on one vertical line (or taut): straight down from each end to
        # the fold, or to the floor
        bottom = 0.5 * (a[1] + b[1] - length)
        lying = 0.0
        if floor_y is not None and bottom < floor_y:
            lying = length - (a[1] - floor_y) - (b[1] - floor_y)
            bottom = floor_y
        down, up = a[1] - bottom, b[1] - bottom
        pieces.append((down, lambda s: lift(0.0, a[1] - s)))
        if lying > 0:
            r = lying / (2.0 * math.pi)
            pieces.append((lying, lambda s: lift(r * math.sin(s / r), bottom,
                                                  r * (1.0 - math.cos(s / r)))))
        pieces.append((up, lambda s: lift(span, bottom + s)))
    else:
        c = _catenary_parameter(span, rise, length)
        # the vertex's x: the arc's height difference across the span is `rise`
        x0 = 0.5 * span - c * math.asinh(rise / (2.0 * c * math.sinh(0.5 * span / c)))
        low = a[1] + c * (math.cosh((min(max(x0, 0.0), span) - x0) / c) - math.cosh(x0 / c))
        if floor_y is None or low >= floor_y:
            s0 = c * math.sinh(-x0 / c)

            def free(s):
                x = x0 + c * math.asinh((s + s0) / c)
                return lift(x, a[1] + c * (math.cosh((x - x0) / c) - math.cosh(x0 / c)))
            pieces.append((length, free))
        else:
            h1, h2 = a[1] - floor_y, b[1] - floor_y
            straight = h1 + h2 + span   # dropping straight down and running across
            if length >= straight:
                # no tension: straight drops, the rest bowed sideways on the floor
                lying = length - h1 - h2
                pieces.append((h1, lambda s: lift(0.0, a[1] - s)))
                if lying - span > 1e-12:
                    # a circular arc of length `lying` across the chord `span`
                    k = lying / span
                    t = _bisect(lambda t: t / math.sin(t) - k, 1e-9, math.pi - 1e-12)
                    r = 0.5 * span / math.sin(t)
                    cy = -r * math.cos(t)   # the circle's centre, sideways

                    def bow(s, r=r, t=t, cy=cy):
                        phi = -t + s / r
                        return lift(0.5 * span + r * math.sin(phi), floor_y, cy + r * math.cos(phi))
                    pieces.append((lying, bow))
                else:
                    pieces.append((lying, lambda s: lift(s, floor_y)))
                pieces.append((h2, lambda s: lift(span, floor_y + s)))
            else:
                # two arcs whose vertices touch the floor, the rest lying along the span
                def arcs(c):
                    x1, x2 = c * math.acosh(1 + h1 / c), c * math.acosh(1 + h2 / c)
                    l1, l2 = math.sqrt(h1 * h1 + 2 * c * h1), math.sqrt(h2 * h2 + 2 * c * h2)
                    return x1, x2, l1, l2
                def excess(c):
                    x1, x2, l1, l2 = arcs(c)
                    return l1 + l2 + (span - x1 - x2) - length
                hi = c
                c = _bisect(excess, 1e-12, hi)
                x1, x2, l1, l2 = arcs(c)
                lie = span - x1 - x2
                pieces.append((l1, lambda s: (lambda x: lift(x, floor_y + c * (math.cosh((x - x1) / c) - 1)))(
                    x1 - c * math.asinh((l1 - s) / c))))
                if lie > 1e-12:
                    pieces.append((lie, lambda s: lift(x1 + s, floor_y)))
                pieces.append((l2, lambda s: (lambda x: lift(x, floor_y + c * (math.cosh((x - span + x2) / c) - 1)))(
                    span - x2 + c * math.asinh(s / c))))
    total = sum(n for n, _ in pieces)
    points = []
    for i in range(samples + 1):
        s = total * i / samples
        for n, f in pieces:
            if s <= n or f is pieces[-1][1]:
                points.append(tuple(float(v) for v in f(min(s, n))))
                break
            s -= n
    points[0], points[-1] = a, b
    return tuple(points)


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
