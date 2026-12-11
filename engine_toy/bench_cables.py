"""Bench patch cables: a cable given its two terminals solves its own route.

`bnc_cable` takes the two panel sockets it plugs into (their centre-pin
ports, as a placed instrument's graph gives them: identity, position,
direction out of the panel), puts a plug on each, and hangs the coax
between the plugs' tails as a uniform inextensible cable
(light_table_cabling.relaxed_cable_route: a catenary, lying on the bench
where it reaches it, draped over the machines' and other plugs' boxes it
meets), its length the straight distance plus the cable's slack. Each plug leaves its socket straight along the socket's axis (a BNC
plug and its strain relief are rigid), so the route starts where the strain
relief ends.

The cable is a Machine of its own: two plug parts, connected to the sockets'
contact identities, and the run between them as a signal path whose
waypoints are the solved route and whose length is that route's.
"""
from __future__ import annotations

import numpy as np

from light_table_cabling import relaxed_cable_route
from hardware_construction import route_length_m
from machines import Machine, MachineLine, MachinePart

#: a BNC plug with its strain relief: body radius and how far it stands off the socket
PLUG_RADIUS, PLUG_LENGTH, RELIEF_LENGTH = 0.0065, 0.024, 0.018
#: RG-58 coax
COAX_RADIUS = 0.0025


def plug_box(port):
    """The axis-aligned box a plug in socket `port` occupies: an obstacle for
    every other cable."""
    at = np.asarray(port["position"], np.float64)
    out = np.asarray(port["direction"], np.float64)
    out = out / np.linalg.norm(out)
    tail = at + out * (PLUG_LENGTH + RELIEF_LENGTH)
    pad = PLUG_RADIUS * np.sqrt(np.clip(1.0 - out * out, 0.0, 1.0))
    return (np.minimum(at, tail) - pad).tolist(), (np.maximum(at, tail) + pad).tolist()


def machine_box(doc, placement=None):
    """The axis-aligned box round a machine's bodies (one placement's, in a
    composed document): an obstacle a cable drapes over or hangs beside."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for n in doc["nodes"]:
        if placement is not None and n.get("placement") != placement:
            continue
        c = np.asarray(n["reference_position"], np.float64)
        h = np.asarray(n.get("body_half_extent_m", (0, 0, 0)), np.float64)
        lo, hi = np.minimum(lo, c - h), np.maximum(hi, c + h)
    return lo.tolist(), hi.tolist()


def bnc_cable(identity, a, b, *, slack_fraction=0.15, floor_y=0.0, samples=48, boxes=(), baked=False,
              tolerance_m=0.0002):
    """A BNC patch cable from socket port `a` to socket port `b` (each a port
    record: identity, position, direction out of its panel, role
    "bnc-centre"), routed when made, draped over any of `boxes` (machine
    and other plugs' boxes, plug_box / machine_box) its hanging route meets."""
    ends = []
    for name, port in (("a", a), ("b", b)):
        if port.get("port_role", port.get("role")) != "bnc-centre":
            raise ValueError(f"{identity}: end {name} is not a BNC socket's centre pin "
                             f"({port.get('identity')})")
        at = np.asarray(port["position"], np.float64)
        out = np.asarray(port["direction"], np.float64)
        out = out / np.linalg.norm(out)
        ends.append((name, port, at, out, at + out * (PLUG_LENGTH + RELIEF_LENGTH)))
    tails = [e[4] for e in ends]
    route = relaxed_cable_route(tails[0], tails[1], slack_fraction=slack_fraction,
                                samples=samples, floor_y=floor_y, boxes=boxes)
    if baked:
        return _baked_bnc_cable(identity, a, b, ends, route_length_m(route), slack_fraction=slack_fraction,
                                floor_y=floor_y, boxes=boxes, tolerance_m=tolerance_m)
    parts = []
    for name, port, at, out, tail in ends:
        centre = at + out * 0.5 * (PLUG_LENGTH + RELIEF_LENGTH)
        parts.append(MachinePart(
            f"{identity}.plug_{name}", "structural-member", tuple(centre),
            (PLUG_RADIUS, PLUG_RADIUS, 0.5 * (PLUG_LENGTH + RELIEF_LENGTH)), mass_kg=0.012,
            material="steel-plate", part_role="bnc-plug",
            attributes={"shape": "drum", "drum_axis": out.tolist(), "drum_radius_m": PLUG_RADIUS,
                        "drum_length_m": PLUG_LENGTH + RELIEF_LENGTH, "connector": "BNC",
                        "connector_gender": "male", "connected_to": port["identity"]}))
    length = route_length_m(route)
    run = MachineLine(f"{identity}.run", parts[0].identity, parts[1].identity,
                      constraint="flexible-cable", radius=COAX_RADIUS, circuit_identity=identity,
                      material="pvc-insulation",
                      attributes={"waypoints": [list(p) for p in route], "cable_length_m": length,
                                  "slack_fraction": slack_fraction, "cable": "RG-58 coax",
                                  "transport_domain": "signal-electrical", "routed": True,
                                  "connects": [a["identity"], b["identity"]]})
    return Machine(identity, "BNC patch cable", power="passive", medium="electrical", parts=parts,
                   lines=[run], note="RG-58 coax between two BNC plugs, hung as a catenary.")


def _baked_bnc_cable(identity, a, b, ends, length, *, slack_fraction, floor_y, boxes, tolerance_m):
    """The same cable at its rest (cable_bake): turned plugs with their
    knurled sleeves and ribbed boots, the jacket swept along the rested
    centreline, cut to `tolerance_m` (the reference is kept beside it, for a
    live cable to settle towards). The run between the plugs is the same
    circuit; the jacket draws it."""
    import cable_bake as cb
    parts = []
    tails = []
    for name, port, at, out, _ in ends:
        plug = cb.bnc_plug_parts(f"{identity}.plug_{name}", at, out, COAX_RADIUS,
                                 connected_to=port["identity"])
        parts += plug
        tails.append((at + out * cb.BOOT[1], out))
    (ta, oa), (tb, ob) = tails
    rested, report = cb.baked(ta, oa, tb, ob, length, cable="RG-58", floor_y=floor_y, boxes=boxes)
    line, sides, err = cb.reduce(rested, COAX_RADIUS, tolerance_m)
    centre = line.mean(axis=0)
    half = np.maximum(0.5 * (line.max(axis=0) - line.min(axis=0)), COAX_RADIUS)
    jacket = MachinePart(
        f"{identity}.jacket", "structural-member", tuple(centre.tolist()), tuple(half.tolist()),
        mass_kg=cb.CABLES["RG-58"]["kg_per_m"] * length, material="pvc-insulation", part_role="cable-jacket",
        attributes={"shape": "swept-tube", "sweep_points_m": (line - centre).tolist(),
                    "sweep_radius_m": COAX_RADIUS, "sweep_sides": sides, "sweep_error_m": err,
                    "rested_points_m": rested.tolist(), "rest": report, "in_view": True})
    parts.append(jacket)
    run = MachineLine(f"{identity}.run", parts[0].identity, parts[3].identity,
                      constraint="flexible-cable", radius=COAX_RADIUS, circuit_identity=identity,
                      material="pvc-insulation",
                      attributes={"waypoints": rested.tolist(), "cable_length_m": length,
                                  "slack_fraction": slack_fraction, "cable": "RG-58 coax",
                                  "transport_domain": "signal-electrical", "routed": True, "baked": True,
                                  "drawn_by": jacket.identity,
                                  "connects": [a["identity"], b["identity"]]})
    return Machine(identity, "BNC patch cable", power="passive", medium="electrical", parts=parts,
                   lines=[run], note="RG-58 coax between two BNC plugs, relaxed to its rest and baked.")
