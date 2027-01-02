"""Seat the fixed mining head on the existing survey drone's nose collar."""

from copy import deepcopy

import numpy as np

from connector_bin import _lathe
from light_table_parts import _machine, _port
from light_table_scene import Placement, compose


def _seat(nodes, role):
    (node, port), = ((n, p) for n in nodes for p in n.get("ports", ())
                     if p.get("port_role") == role and p.get("kind") == "structural-mount")
    return node, port


def _mate(doc, identity, a, b):
    np.testing.assert_allclose(a["position"], b["position"], atol=1e-10, rtol=0)
    np.testing.assert_allclose(a["direction"], -np.asarray(b["direction"]), atol=1e-10, rtol=0)
    a["connected_to"], b["connected_to"] = b["identity"], a["identity"]
    doc["edges"].append(dict(identity=identity, a=a["part"], b=b["part"], a_port=a["identity"], b_port=b["identity"],
                             constraint="contact", in_view=False, radius=0.))


def fit(airframe, head):
    """Return a separately posed mining variant of the installed studio airframe.

    The supplied head's rear structural `head-seat` is at local origin and
    its aperture points in local +Z. The fold and other installation hardware
    authored on that Machine are carried in its same frame.
    """
    source = airframe.build_graph() if hasattr(airframe, "build_graph") else airframe
    doc = deepcopy(source)
    if "mining_fit" in doc:
        raise ValueError("The mining head is already seated")
    collar, = (n for n in doc["nodes"] if n["identity"].endswith("/forward.collar"))
    anchor = _seat((collar,), "survey-seat")[1]
    seat = np.asarray(anchor["position"], dtype=float)
    nose = np.asarray(anchor["direction"], dtype=float)
    across = np.cross((0., 1., 0.), nose)
    across /= np.linalg.norm(across)
    up = np.cross(nose, across)
    frame = np.stack((across, up, nose), axis=1)

    hardware = deepcopy(head)
    head_doc = hardware.build_graph()
    head_base, local_seat = _seat(head_doc["nodes"], "head-seat")
    np.testing.assert_allclose(local_seat["position"], (0., 0., 0.), atol=1e-10, rtol=0)
    np.testing.assert_allclose(local_seat["direction"], (0., 0., -1.), atol=1e-10, rtol=0)
    if any((n.get("joint") or {}).get("type") == "revolute" or n.get("part_role") == "tilt-ring"
           for n in head_doc["nodes"]):
        raise ValueError("The mining head requires a fixed optical mount")

    retired = {n["identity"] for n in doc["nodes"]
               if n.get("placement") == "forward" or n["identity"].startswith("craft/flightlight.")}
    if not retired:
        raise ValueError("Missing the original forward camera package")
    retired_ports = {p["identity"] for n in doc["nodes"] if n["identity"] in retired for p in n.get("ports", ())}
    doc["nodes"] = [n for n in doc["nodes"] if n["identity"] not in retired]
    doc["edges"] = [e for e in doc["edges"] if not ({e["a"], e["b"]} & retired)]
    for n in doc["nodes"]:
        for p in n.get("ports", ()):
            if p.get("connected_to") in retired_ports:
                p["connected_to"] = None
    if "wires" in doc:
        doc["wires"] = [w for w in doc["wires"] if not set(w.get("nodes", ())) & retired and
                        not {w.get("a_port"), w.get("b_port")} & retired_ports]

    # Take both mating radii from the original machined shape. Its existing
    # throat remains open across the four-millimetre load-spreading adapter.
    profile = collar["lathe_profile_m"]
    front = max(z for z, _ in profile)
    bore, shoulder = sorted({r for z, r in profile if np.isclose(z, front)})
    outer = max(r for _, r in head_base.get("lathe_profile_m", [(0., float(local_seat["radius_m"]))]))
    if outer <= bore or outer > max(r for _, r in profile) + 1e-9:
        raise ValueError("The mining ring does not seat within the existing collar envelope")
    depth = .004
    head_origin = seat + depth * nose
    clamp = _machine("mining-adapter", "Fixed mining-head adapter", "Annular shoulder on the original fixed collar")
    flare = (shoulder**2 + shoulder * outer + outer**2) / 3.
    mass = 2700. * np.pi * depth * (.5 * (flare + outer**2) - bore**2)
    part = _lathe("adapter", seat, nose, [(0., bore), (0., shoulder), (.5 * depth, outer),
                  (depth, outer), (depth, bore), (0., bore)], "black_anodize", role="mining-mount",
                  segments=64, mass_kg=mass)
    _port(part, "collar", "structural-mount", seat, -nose, anchor["radius_m"], role="collar-seat")
    _port(part, "ring", "structural-mount", head_origin, nose, outer, role="ring-seat")
    clamp.parts.append(part)
    assembly = compose((Placement("mining_mount", clamp, (0., 0., 0.)),
                        Placement("mining_head", hardware, tuple(head_origin), tuple(map(tuple, frame)))))
    mount_nodes = [n for n in assembly["nodes"] if n["placement"] == "mining_mount"]
    head_nodes = [n for n in assembly["nodes"] if n["placement"] == "mining_head"]
    _, rear = _seat(mount_nodes, "collar-seat")
    _, front_seat = _seat(mount_nodes, "ring-seat")
    ring, mount = _seat(head_nodes, "head-seat")
    for attr in ("nodes", "edges", "wires", "work_edges", "actions", "interaction_poses"):
        doc.setdefault(attr, []).extend(assembly.get(attr, []))
    _mate(doc, "mining_mount.collar", anchor, rear)
    _mate(doc, "mining_mount.head", front_seat, mount)
    doc.update(identity="mining-drone", label="Mining drone with fixed forward head", forward_optics=hardware.identity,
               mining_fit={"collar": collar["identity"], "head": ring["identity"],
                           "head_origin_m": head_origin.tolist(), "axis": nose.tolist(),
                           "outer_diameter_m": 2. * outer, "retired_forward_nodes": len(retired)})
    return doc
