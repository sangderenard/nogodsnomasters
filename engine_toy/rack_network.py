"""The rack's network wiring: an RJ45 patch panel and the cables that bring every machine's port to the switch.

  patch_panel  1U of feed-through couplers (a keystone coupler a port: an RJ45 jack front and back), two groups
               of six with a write-on label over each port naming what its rear run comes from, and a rear
               cable-support bar.
  cabling      the composed rack's network cables, as racked_bench's `extras`: a blue run from each machine's
               port (network.FABRICATOR) round the rack's rear lane to its patch port's rear jack, and a short
               yellow cord from each patch port's front to the switch port under it. Cable factory cables with
               RJ45 plug ends; the harness's schema names which port each one joins.
"""
from __future__ import annotations

import numpy as np

import cable_factory as cf
import connector_bin as cbin
import network
import print_labels
import synth_rack_parts as srp
from light_table_scene import Placement

X, Y, Z = np.eye(3)
PORTS = 12
PITCH = 0.0178
GROUP_GAP = 0.016


def _port_x(k):
    """The patch port k's (0-based) x off the panel's centre: two groups of six."""
    group, i = divmod(k, 6)
    return (i - 2.5) * PITCH + (group - 0.5) * (6 * PITCH + GROUP_GAP)


def patch_panel(*, labels=None, name="patch-panel"):
    labels = list(labels or [])
    m, (cx, cy), face = srp.rack_chassis(name, "RJ45 patch panel", f"{PORTS} feed-through couplers", units=1,
                                         depth=0.03, rated_w=1.0)
    gone = {p.identity for p in m.parts
            if p.attributes.get("hull") != "front-panel" and not p.identity.startswith(f"{name}.rack_screw")}
    m.parts = [p for p in m.parts if p.identity not in gone]
    m.lines = [ln for ln in m.lines if ln.a not in gone and ln.b not in gone]
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    front.material = "black_anodize"
    for k in range(PORTS):
        x = cx + _port_x(k)
        jack = cbin.modular_jack(f"{name}.front_{k + 1}", (x, cy - 0.002, face), Z, Y, positions=8, leds=False)
        rear = cbin.modular_jack(f"{name}.rear_{k + 1}", (x, cy - 0.002, face - 0.024), -Z, Y, positions=8,
                                 leds=False)
        what = labels[k] if k < len(labels) else ""
        jack[0].attributes.update({"patch_port": {"number": k + 1, "side": "front", "rear_run": what}})
        rear[0].attributes.update({"patch_port": {"number": k + 1, "side": "rear", "rear_run": what}})
        m.parts += jack + rear
        m.parts.append(cbin._box(f"{name}.strip_{k + 1}", (x, cy + 0.0110, face + 0.0002), (0.0075, 0.0028, 0.0002),
                                 np.eye(3), "white-enamel", role="label-strip"))
        m.parts.append(print_labels.decal(f"{name}.num_{k + 1}", str(k + 1), (x - 0.0055, cy + 0.0110, face + 0.0005),
                                          X, Z, 0.0016, ink="pad-black"))
        if what:
            m.parts.append(print_labels.decal(f"{name}.label_{k + 1}", what[:6].upper(),
                                              (x + 0.0012, cy + 0.0110, face + 0.0005), X, Z, 0.0015,
                                              ink="pencil"))
    m.parts.append(cbin._box(f"{name}.support_bar", (cx, cy - 0.012, face - 0.060), (0.205, 0.002, 0.004), np.eye(3),
                             "black_anodize", role="cable-support"))
    for side in (-1.0, 1.0):
        m.parts.append(cbin._box(f"{name}.support_arm_{'l' if side < 0 else 'r'}", (cx + side * 0.205, cy - 0.012,
                                                                                   face - 0.032),
                                 (0.002, 0.002, 0.030), np.eye(3), "black_anodize"))
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["patch_panel"] = {"ports": PORTS, "labels": labels}
    return m


def _jack(doc, placement, ident_end):
    """(mouth point, outward axis) of the modular jack placed as `placement` whose identity ends `ident_end`."""
    nodes = {n["identity"]: n for n in doc["nodes"]}
    house = next(n for i, n in nodes.items() if i.startswith(f"{placement}/") and i.endswith(ident_end)
                 and n.get("part_role") == "modular-jack")
    centre = np.asarray(house["reference_position"], float)
    mouth = np.asarray(nodes[f"{house['identity']}.mouth"]["reference_position"], float)
    out = mouth - centre
    out /= np.linalg.norm(out)
    return mouth + out * 0.0001, out, house["identity"]


def cabling(doc, *, plan=network.FABRICATOR, panel="patch", switch="switch"):
    """The network cables of a composed rack: each planned machine port to its patch port's rear (in plan
    order), each patch port's front to the switch port of the same number."""
    cables = []
    rear = [_jack(doc, panel, f".rear_{k + 1}") for k in range(len(plan))]
    lane_z = min(float(n["reference_position"][2]) - float(n.get("body_half_extent_m", (0, 0, 0))[2])
                 for n in doc["nodes"] if n.get("hull") == "back-panel") - 0.06      # behind the deepest back
    for k, (machine, port, _host) in enumerate(plan):
        at, out, source = _jack(doc, machine, f".{port}")
        r_at, r_out, destination = rear[k]
        lane_x = 0.170 + 0.008 * k
        z = lane_z - 0.006 * k
        route = [at + out * 0.06, (lane_x, at[1], z), (lane_x, r_at[1] - 0.010, z),
                 (r_at[0], r_at[1] - 0.010, r_at[2] + r_out[2] * 0.05)]
        name = f"net_{machine}"
        cables.append(cf.build(cf.CableSpec(
            name, cf.Conductor(name, 24, "blue"),
            (cf.End("rj45-plug", tuple(at), tuple(out), f"{machine}.{port}",service_port=source),
             cf.End("rj45-plug", tuple(r_at), tuple(r_out), f"{panel}.rear_{k + 1}",service_port=destination)),
            route=route)))
        f_at, f_out, panel_port = _jack(doc, panel, f".front_{k + 1}")
        s_at, s_out, switch_port = _jack(doc, switch, f".port_{k + 1}")
        reach = 0.045 + 0.004 * k
        name = f"patch_{k + 1}"
        cables.append(cf.build(cf.CableSpec(
            name, cf.Conductor(name, 24, "yellow"),
            (cf.End("rj45-plug", tuple(f_at), tuple(f_out), f"{panel}.front_{k + 1}",service_port=panel_port),
             cf.End("rj45-plug", tuple(s_at), tuple(s_out), f"{switch}.port_{k + 1}",service_port=switch_port)),
            route=[f_at + f_out * reach + Y * 0.004, s_at + s_out * reach - Y * 0.004])))
    harness = cf.Harness("network_cables", cables)
    return [Placement("network_cables", harness.machine("Network cables"), (0.0, 0.0, 0.0))]


def peer_cable(doc, name, peer, port):
    """A local peer goes straight to a switch access jack."""
    a,an,source = _jack(doc,peer,".peer")
    b,bn,destination = _jack(doc,"switch",f".port_{port}")
    cable = cf.build(cf.CableSpec(name,cf.Conductor(name,24,"blue"),(
        cf.End("rj45-plug",tuple(a),tuple(an),f"{peer}.peer",service_port=source),
        cf.End("rj45-plug",tuple(b),tuple(bn),f"switch.port_{port}",service_port=destination)),
        route=[a+an*.052,b+bn*.050]))
    return Placement(name,cf.Harness(name,[cable]).machine("Printer Wi-Fi Ethernet peer"),(0.,0.,0.))


def labels(plan=network.FABRICATOR):
    return [m for m, _p, _h in plan]
