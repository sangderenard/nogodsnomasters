"""A light-table experiment: placed parts, the wires between their ports, and
the drive circuit stepped by the dt system.

Each part is an ordinary machine graph authored in its own frame (Y up,
optical axis +Z, standing on Y = 0). A `Placement` puts it on the table by a
rotation about the part's origin and a translation (a part turned on the
table about Y still stands on its contact face); the composed document is
one graph whose nodes keep their
part's identity under the placement's name, so engine_mesh draws the whole
table at once and every declaration (ports, emitters, optics, apertures,
context spheres) is carried into the table frame.

Wires are graph edges from one port to another. The original table route
lies along the tabletop; the relaxed route sags between the contact directions
and refuses an unsupported floor crossing. Each segment is a tube. A wire names the circuit it
belongs to and its conductor; the drive circuit is built from those wires
and the parts' declared ratings and is stepped by the dt system
(`GraphBuilder.round` + `MetaLoopRunner.run_round`, the `dt_benchmark`
cascade). Its solved diode current is the emitter's gain.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np

from light_table_parts import KIT, kit

#: attribute keys holding a point in the part frame
_POINT_KEYS = ("fixture_centre_m", "face_center_m", "service_point_m", "vertex_m", "flat_m", "image_point_m",
               "centre_m", "center_m")
#: attribute keys holding several points
_POINTS_KEYS = ("vertices_m",)
#: attribute keys holding several offsets from the node's own centre: turned, not moved
_OFFSETS_KEYS = ("panel_corners_m", "sweep_points_m")
#: attribute keys holding a direction in the part frame
_VECTOR_KEYS = ("contact_normal", "direction", "axis", "annulus_axis", "drum_axis", "optical_axis", "face_normal",
                "tangent", "joint_axis", "lathe_axis", "lathe_u", "keyed_axis", "keyed_u",
                "loft_normal", "loft_u", "sheet_axis", "sheet_u", "sheet_v", "ring_axis", "flow_axis",
                "port_direction", "origin_offset", "sweep_section_normal",
                "sheet_mesh_u", "sheet_mesh_v", "sheet_mesh_n", "card_offset_m", "centroid_offset_m", "aperture_offset_m", "ruled_axis")
# These records use an unqualified centre and their own frame directions.
_PRINT_FRAME_VECTORS = {"label_region": ("normal",), "label_face_m": ("normal", "up"), "print": ("u", "v")}


@dataclass(frozen=True)
class Placement:
    name: str
    machine: object
    at_m: tuple[float, float, float]
    #: the part's rotation about its own origin (3 x 3, part frame -> table frame)
    rotation: tuple | None = None

    def matrix(self) -> np.ndarray:
        r = np.eye(3) if self.rotation is None else np.asarray(self.rotation, np.float64)
        if not (np.allclose(r.T @ r, np.eye(3), atol=1e-12) and np.linalg.det(r) > 0.0):
            raise ValueError(f"placement {self.name}: the rotation is not a proper rotation")
        return r


def yaw(radians: float) -> tuple:
    """A turn about +Y (the table's up) by `radians`, +Z toward +X."""
    c, s = math.cos(radians), math.sin(radians)
    return ((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c))


def port_landing(machine, port_role: str, target_m, rotation=None) -> tuple[float, float, float]:
    """The placement that lands `machine`'s port of that role on `target_m`
    (a point in the table frame), the part turned by `rotation`: where a part
    goes follows from what it must meet on the table."""
    ports = [p for n in machine.build_graph()["nodes"] for p in n.get("ports", ())
             if p["port_role"] == port_role]
    if len(ports) != 1:
        raise ValueError(f"{machine.identity} has {len(ports)} ports of role {port_role!r}")
    r = np.eye(3) if rotation is None else np.asarray(rotation, np.float64)
    q = r @ np.asarray(ports[0]["position"], np.float64)
    return tuple(float(t) - float(v) for t, v in zip(target_m, q))


def placed_point(doc, identity: str, key: str):
    """A point attribute of a placed node, in the table frame."""
    node = next(n for n in doc["nodes"] if n["identity"] == identity)
    return list(node[key])


def _placed(value, rotation, offset):
    """Every declared point and direction of a node's attributes, carried by
    the placement: points rotated about the part origin and moved, directions
    rotated."""
    point = lambda v: (rotation @ np.asarray(v, np.float64) + offset).tolist()
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            vec = isinstance(v, (list, tuple)) and len(v) == 3 and all(
                isinstance(x, (int, float)) for x in v)
            if k in _PRINT_FRAME_VECTORS and isinstance(v, dict):
                out[k] = _placed(v, rotation, offset)
                if "centre" in v:
                    out[k]["centre"] = point(v["centre"])
                for axis in _PRINT_FRAME_VECTORS[k]:
                    if axis in v:
                        out[k][axis] = (rotation @ np.asarray(v[axis], np.float64)).tolist()
            elif k == "optic" and isinstance(v, dict) and "normal" in v:
                out[k] = _placed(v, rotation, offset)
                out[k]["normal"] = (rotation @ np.asarray(v["normal"], np.float64)).tolist()
            elif k in _POINT_KEYS and vec:
                out[k] = point(v)
            elif k in _VECTOR_KEYS and vec:
                out[k] = (rotation @ np.asarray(v, np.float64)).tolist()
            elif k in _POINTS_KEYS:
                out[k] = [point(q) for q in v]
            elif k in _OFFSETS_KEYS:
                out[k] = [(rotation @ np.asarray(q, np.float64)).tolist() for q in v]
            elif k == "panel_holes_m":
                out[k] = [(np.asarray(loop,np.float64) @ rotation.T).tolist() for loop in v]
            else:
                out[k] = _placed(v, rotation, offset)
        return out
    if isinstance(value, list):
        return [_placed(v, rotation, offset) for v in value]
    return value


def compose(placements, wires=()) -> dict:
    """One graph for the whole table, in the table frame."""
    nodes, edges, ports = [], [], {}
    actions, interaction_poses, work_edges, nested_wires = [], [], [], []
    pose_signals, transform_targets = [], {}
    import automation
    for pl in placements:
        automation.fit(pl.machine)            # servo'd controls and the automation port, by default
        g = pl.machine.build_graph()
        off = np.asarray(pl.at_m, np.float64)
        rot = pl.matrix()
        turned = not np.allclose(rot, np.eye(3))
        rename = {n["identity"]: f"{pl.name}/{n['identity']}" for n in g["nodes"]}
        local_ports = {p["identity"] for n in g["nodes"] for p in n.get("ports", ())}
        for action in g.get("actions", ()):
            identity, destination = action["identity"], action["destination"]
            owner = action.get("owner")
            actions.append({**action,"identity":f"{pl.name}/{identity}",
                            "destination":rename.get(destination,destination),
                            "owner":f"{pl.name}/{owner}" if owner else pl.name})
        for pose in g.get("interaction_poses", ()):
            # A hold pose is relative to its owning hand, not the world frame.
            owner = pose.get("owner")
            interaction_poses.append({**copy.deepcopy(pose),
                                      "owner": f"{pl.name}/{owner}" if owner else pl.name})
        for signal in g.get("pose_signals", ()):
            pose_signals.append({**copy.deepcopy(signal), "target": f"{pl.name}/{signal['target']}",
                                 "wire": f"{pl.name}/{signal['wire']}"})
        transform_targets.update({f"{pl.name}/{role}": f"{pl.name}/{target}"
                                  for role, target in g.get("transform_targets", {}).items()})
        for edge in g.get("work_edges", ()):
            work_edges.append({**copy.deepcopy(edge), "identity": f"{pl.name}/{edge['identity']}",
                               "owner": rename[edge["owner"]]})
        for wire in g.get("wires", ()):
            nested_wires.append({**copy.deepcopy(wire), "identity": f"{pl.name}/{wire['identity']}",
                                 "a_port": f"{pl.name}/{wire['a_port']}", "b_port": f"{pl.name}/{wire['b_port']}",
                                 "nodes": [rename[name] for name in wire.get("nodes", ())]})
        for n in g["nodes"]:
            ports_in = n.pop("ports", None)
            source_harness = n.get("rear_harness")
            route_recipe = source_harness.get("recipe") if source_harness else None
            n = _placed(copy.deepcopy(n), rot, off)
            n["identity"] = rename[n["identity"]]
            # A placed harness may already be plugged in inside a composite.
            # Move only references owned by that composite along with it.
            target = n.get("connected_to")
            if isinstance(target, str) and (target in rename or target in local_ports):
                n["connected_to"] = f"{pl.name}/{target}"
            for contact in n.get("induction_contacts",{}).values():
                for key,value in contact.items():
                    if value in rename or value in local_ports:
                        contact[key]=f"{pl.name}/{value}"
            for key in ("terminal","carrier","service_parent"):
                if isinstance(n.get(key),str) and n[key] in rename:
                    n[key]=rename[n[key]]
            # A joint's parent names a part of the same composite: either its full identity there or one relative to
            # the node's own placement inside it (part_motion's two forms). Nested, it becomes the full new identity.
            if isinstance(n.get("joint"), dict) and isinstance(under := n["joint"].get("parent"), str):
                inner = f"{n['placement']}/{under}" if n.get("placement") else None
                if under in rename:
                    n["joint"]["parent"] = rename[under]
                elif inner in rename:
                    n["joint"]["parent"] = rename[inner]
            if harness := n.get("rear_harness"):
                harness["lead"] = f"{pl.name}/{harness['lead']}"
                for key in ("plates","revised"):
                    harness[key] = [f"{pl.name}/{plate}" for plate in harness[key]]
                if route_recipe:
                    harness["recipe"] = {**route_recipe,
                        "origin":(rot @ route_recipe["origin"]+off).tolist(),
                        "axes":(np.asarray(route_recipe["axes"]) @ rot.T).tolist()}
            n["reference_position"] = (rot @ np.asarray(n["reference_position"], np.float64)
                                       + off).tolist()
            if turned and (n.get("engine_bay") or (n.get("shape") is None and n.get("drawn_by") is None)):
                # A box or an engine bay carries its local axes into the assembly.
                axes = np.asarray(n.get("box_axes", np.eye(3)), np.float64)
                n["box_axes"] = (axes @ rot.T).tolist()
            if ports_in is not None:
                n["ports"] = []
                for p in ports_in:
                    p = dict(p)
                    p["identity"] = f"{pl.name}/{p['identity']}"
                    p["part"] = n["identity"]
                    if p.get("connected_to") in local_ports:
                        p["connected_to"] = f"{pl.name}/{p['connected_to']}"
                    p["position"] = (rot @ np.asarray(p["position"], np.float64) + off).tolist()
                    p["direction"] = (rot @ np.asarray(p["direction"], np.float64)).tolist()
                    if p.get("joint_axis") is not None:
                        p["joint_axis"] = (rot @ np.asarray(p["joint_axis"], np.float64)).tolist()
                    ports[p["identity"]] = p
                    n["ports"].append(p)
            n["placement"] = pl.name
            nodes.append(n)
        for e in g["edges"]:
            e = copy.deepcopy(e)
            # Edge endpoints are placed nodes. The intermediate route is in
            # the very same local frame, including a rack nested in a room.
            if "waypoints" in e:
                e["waypoints"] = [(rot @ np.asarray(q, np.float64) + off).tolist()
                                  for q in e["waypoints"]]
            e["identity"] = f"{pl.name}/{e['identity']}"
            e["a"], e["b"] = rename[e["a"]], rename[e["b"]]
            for end in ("a_port", "b_port"):
                if e.get(end) in local_ports:
                    e[end] = f"{pl.name}/{e[end]}"
            if "contact_axis" in e:
                e["contact_axis"] = (rot @ np.asarray(e["contact_axis"],float)).tolist()
            if e.get("rotor") in rename:
                e["rotor"] = rename[e["rotor"]]
            if isinstance(e.get("conductor"),str) and e["conductor"] in rename:
                e["conductor"] = rename[e["conductor"]]
            if "jacket" in e:
                e["jacket"] = rename[e["jacket"]]
            edges.append(e)
    doc = {"schema": "engine-toy-drivetrain-graph-v1", "identity": "light-table", "machine": True,
           "label": "light table", "nodes": nodes, "edges": edges, "work_edges": work_edges,
           "actions": actions, "interaction_poses": interaction_poses, "wires": nested_wires}
    if pose_signals:
        doc["pose_signals"] = pose_signals
    if transform_targets:
        doc["transform_targets"] = transform_targets
    for w in wires:
        route_wire(doc, ports, w)
    return doc


def compose_programmed_lasers(placements, laser_channels, *, pot_channels=None,
                              floor_y_m=None, slack_fraction=0.12) -> dict:
    """Place the bench feed and each programmer-to-laser Machine cable.

    ``placements`` names the existing ``supply`` and ``programmer`` machines
    and each laser module. ``laser_channels`` maps zero-based programmer
    channel numbers to those laser placement names. Every cable is built by
    ``light_table_cabling.laser_lead`` from the placed Machine ports; its graph
    retains the copper conductors, connected terminal identities, sagged
    route and measured resistance when composed with the hardware.
    """
    from light_table_cabling import laser_lead, pot_lead

    placements = tuple(placements)
    if len({p.name for p in placements}) != len(placements):
        raise ValueError("Programmed table placements need unique names")
    if not isinstance(laser_channels, dict) or not laser_channels or len(laser_channels) > 4:
        raise ValueError("Provide one to four programmer channel-to-laser placements")
    if any(isinstance(k, bool) or not isinstance(k, int) or k < 0 or k > 3
           for k in laser_channels):
        raise ValueError("Programmer channels are numbered zero to three")
    if len(set(laser_channels.values())) != len(laser_channels):
        raise ValueError("Each programmer channel needs a separate laser placement")
    pot_channels = dict(pot_channels or {})
    if not set(pot_channels).issubset(laser_channels) or len(set(pot_channels.values())) != len(pot_channels):
        raise ValueError("Each connected remote pot needs one laser channel and its own placement")
    base = compose(placements)
    ports = {}
    driven = {"supply", "programmer", *laser_channels.values(), *pot_channels.values()}
    for node in base["nodes"]:
        if node["placement"] not in driven:
            continue  # unrelated hardware can have repeated roles, e.g. rack ears
        for port in node.get("ports", ()):
            key = (node["placement"], port["port_role"])
            if key in ports:
                raise ValueError(f"Duplicate electrical port role {key}")
            ports[key] = port

    def pair(name, positive, negative):
        result = {role: ports.get((name, port_role))
                  for role, port_role in (("positive", positive), ("return", negative))}
        if any(port is None or port["kind"] != "electrical-contact"
               for port in result.values()):
            raise ValueError(f"{name}: missing named electrical contacts")
        return result

    supply = pair("supply", "supply-positive", "supply-negative")
    feed = pair("programmer", "supply-input-positive", "supply-input-negative")
    cables = [Placement("bench-feed", laser_lead("bench-feed", supply, feed,
                        slack_fraction=slack_fraction, floor_y=floor_y_m), (0, 0, 0))]
    for channel, laser in sorted(laser_channels.items()):
        output = pair("programmer", f"laser-{channel}-positive",
                      f"laser-{channel}-negative")
        load = pair(laser, "drive-positive", "drive-negative")
        name = f"laser-{channel}-lead"
        cables.append(Placement(name, laser_lead(name, output, load,
                      slack_fraction=slack_fraction, floor_y=floor_y_m), (0, 0, 0)))
    for channel, pot in sorted(pot_channels.items()):
        def contacts(placement, prefix):
            result = {role: ports.get((placement, f"{prefix}{role}"))
                      for role in ("reference", "wiper", "return")}
            if any(port is None or port["kind"] != "electrical-contact"
                   for port in result.values()):
                raise ValueError(f"{placement}: missing three remote-pot contacts")
            return result
        name = f"pot-{channel}-lead"
        cables.append(Placement(name, pot_lead(name,
                      contacts("programmer", f"pot-{channel}-"),
                      contacts(pot, "pot-"), slack_fraction=slack_fraction,
                      floor_y=floor_y_m), (0, 0, 0)))
    doc = compose((*placements, *cables))
    doc["programmed_lasers"] = dict(sorted(laser_channels.items()))
    doc["programmed_pots"] = dict(sorted(pot_channels.items()))
    return doc


def compose_programmed_poses(placements, targets, knobs, *, floor_y_m=None,
                             slack_fraction=0.12) -> dict:
    """Route the bench feed and placed controller's direct data leads to mounts.

    The data payload is a commanded pose on each measured Machine cable; the
    mechanical motion remains the receiving part's declared joint motion.
    """
    from light_table_cabling import laser_lead, pose_control_lead

    placements = tuple(placements)
    by_name = {placement.name: placement for placement in placements}
    controller_name = "controller" if "controller" in by_name else "programmer"
    if len(by_name) != len(placements) or not {"supply", controller_name} <= by_name.keys():
        raise ValueError("Pose control needs distinct supply and controller placements")
    if (by_name["supply"].machine.identity != "bench-supply" or
            by_name[controller_name].machine.identity not in
            {"optical-transform-controller", "stage-programmer"}):
        raise ValueError("Pose control needs the Machine bench supply and optical transform controller")
    if not isinstance(targets, dict) or not targets or not set(targets) <= {"laser", "gimbal", "post"}:
        raise ValueError("Optical transform control needs a laser, gimbal or post target")
    if not isinstance(knobs, dict) or set(knobs) != {"gimbal-yaw", "gimbal-pitch", "post-height"} or any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or
            not math.isfinite(value) or not 0 <= value <= 1 for value in knobs.values()):
        raise ValueError("Pose mixer needs three finite knob fractions from zero to one")
    expected = {"laser": "laser-module", "gimbal": "gimbal-mount", "post": "post-mount"}
    for role, name in targets.items():
        if name not in by_name or not by_name[name].machine.identity.startswith(expected[role]):
            raise ValueError(f"Pose control {role} needs its placed Machine mount")
    base = compose(placements)
    ports = {(node["placement"], port["port_role"]): port
             for node in base["nodes"] for port in node.get("ports", ())}

    def contacts(placement, prefix, roles):
        result = {role: ports.get((placement, f"{prefix}{role}")) for role in roles}
        if any(port is None or port["kind"] != "electrical-contact" for port in result.values()):
            raise ValueError(f"{placement}: missing Machine control contacts")
        return result

    source = {"positive": ports.get(("supply", "supply-positive")),
              "return": ports.get(("supply", "supply-negative"))}
    load = {"positive": ports.get((controller_name, "supply-input-positive")),
            "return": ports.get((controller_name, "supply-input-negative"))}
    if any(port is None or port["kind"] != "electrical-contact"
           for port in (*source.values(), *load.values())):
        raise ValueError("Pose mixer needs a wired bench feed")
    feed = laser_lead("bench-feed", source, load,
                      slack_fraction=slack_fraction, floor_y=floor_y_m)
    cables = [Placement("bench-feed", feed, (0, 0, 0))]
    if "laser" in targets:
        def laser_pair(name, positive, negative):
            result = {role: ports.get((name, port_role)) for role, port_role in
                      (("positive", positive), ("return", negative))}
            if any(port is None or port["kind"] != "electrical-contact"
                   for port in result.values()):
                raise ValueError(f"{name}: missing Machine laser contacts")
            return result
        lead = laser_lead("transform-laser-lead",
                          laser_pair(controller_name, "laser-positive", "laser-negative"),
                          laser_pair(targets["laser"], "drive-positive", "drive-negative"),
                          slack_fraction=slack_fraction, floor_y=floor_y_m)
        cables.append(Placement("transform-laser-lead", lead, (0, 0, 0)))
    roles = ("power-positive", "power-negative", "data-a", "data-b")
    for role, name in sorted(targets.items()):
        if role == "laser":
            continue
        identity = f"pose-{role}-lead"
        cable = pose_control_lead(identity,
                                  contacts(controller_name, f"pose-{role}-", roles),
                                  contacts(name, "control-", roles),
                                  slack_fraction=slack_fraction, floor_y=floor_y_m)
        cables.append(Placement(identity, cable, (0, 0, 0)))
    doc = compose((*placements, *cables))
    if not next(node.get("output_enabled", True) for node in doc["nodes"]
                if node.get("placement") == "supply" and "supply_volts" in node):
        doc["pose_signals"] = []
        return doc
    signals = []
    if "gimbal" in targets:
        for knob, field, low, high in (("gimbal-yaw", "jointYaw", -180., 180.),
                                       ("gimbal-pitch", "jointPitch", -90., 90.)):
            signals.append({"wire": "pose-gimbal-lead", "target": targets["gimbal"],
                            "knob": knob, "field": field, "fraction": float(knobs[knob]),
                            "value": low + (high - low) * knobs[knob], "unit": "degree"})
    if "post" in targets:
        target = by_name[targets["post"]].machine.build_graph()
        travel = [node["travel_m"] for node in target["nodes"] if node.get("motion_group") == "height"]
        if len(travel) != 1 or len(travel[0]) != 2:
            raise ValueError("The controlled post has no declared slider travel")
        low, high = travel[0]
        signals.append({"wire": "pose-post-lead", "target": targets["post"],
                        "knob": "post-height", "field": "jointHeightM",
                        "fraction": float(knobs["post-height"]),
                        "value": low + (high - low) * knobs["post-height"], "unit": "m"})
    doc["pose_signals"] = signals
    doc["transform_targets"] = dict(targets)
    return doc


@dataclass(frozen=True)
class Wire:
    identity: str
    a_port: str               # "<placement>/<port identity>"
    b_port: str
    circuit: str
    awg: int = KIT["hookup_wire_awg"][0]
    lay_y_m: float = 0.002    # the height it lies along the table at
    routing: str = "table"     # table | relaxed
    slack_fraction: float = 0.12


def route_wire(doc, ports, wire: Wire) -> None:
    """Connect ports with visible graph edges and measured copper length."""
    from dc_power import AWG_MM2
    a, b = ports[wire.a_port], ports[wire.b_port]
    pa, pb = np.asarray(a["position"], float), np.asarray(b["position"], float)
    da, db = np.asarray(a["direction"], float), np.asarray(b["direction"], float)
    lead = 0.01
    qa, qb = pa + lead * da, pb + lead * db
    if wire.routing == "table":
        points = [pa, qa, np.array([qa[0], wire.lay_y_m, qa[2]]),
                  np.array([qb[0], wire.lay_y_m, qb[2]]), qb, pb]
    elif wire.routing == "relaxed":
        from light_table_cabling import relaxed_cable_route
        centre = relaxed_cable_route(qa, qb, slack_fraction=wire.slack_fraction,
                                     floor_y=wire.lay_y_m)
        points = [pa, *[np.asarray(p) for p in centre], pb]
    else:
        raise ValueError(f"{wire.identity}: unknown cable routing {wire.routing!r}")
    core_r = math.sqrt(AWG_MM2[wire.awg] * 1e-6 / math.pi)
    radius = core_r + 0.6e-3                 # insulation over the core (estimate)
    names = []
    for k, p in enumerate(points):
        ident = f"wire/{wire.identity}/{k}"
        doc["nodes"].append({"identity": ident, "kind": "electrical-junction",
                             "reference_position": p.tolist(), "body_half_extent_m": [radius] * 3,
                             "mass_kg": 0.0, "mass_in_total": False, "material": "pvc-insulation",
                             "in_view": False, "render_primitive": False})
        names.append(ident)
    length = 0.0
    for k in range(len(names) - 1):
        seg = float(np.linalg.norm(points[k + 1] - points[k]))
        if seg < 1e-9:
            continue
        length += seg
        doc["edges"].append({"identity": f"wire/{wire.identity}/seg{k}", "a": names[k],
                             "b": names[k + 1], "constraint": "flexible-cable", "radius": radius,
                             "circuit_identity": wire.circuit, "material": "pvc-insulation",
                             "in_view": True, "transport_domain": "electrical",
                             "awg": wire.awg})
    doc["wires"].append({"identity": wire.identity, "a_port": wire.a_port, "b_port": wire.b_port,
                         "circuit": wire.circuit, "awg": wire.awg, "length_m": length,
                         "routing": wire.routing, "nodes": names})


# ---------------------------------------------------------------------
#  THE DRIVE CIRCUIT
# ---------------------------------------------------------------------
def drive_circuit(doc, circuit: str):
    """Supply -> + wire -> module (load with its decoupling capacitor) ->
    - wire -> supply return, from the wires the table declares."""
    from circuit_graph import Branch, CircuitGraph
    from dc_power import Conductor
    wires = {w["identity"]: w for w in doc["wires"] if w["circuit"] == circuit}
    pos = next(w for w in wires.values() if "positive" in w["a_port"])
    neg = next(w for w in wires.values() if "negative" in w["a_port"])

    def r(w):
        return Conductor(identity=w["identity"], awg=w["awg"], length_m=w["length_m"],
                         both_directions=False).resistance_ohm

    v = kit("cps_supply_v")
    i_op = kit("cps_supply_current_a")
    # The incidence is DEC d0: a branch's voltage is phi(head) - phi(tail) and
    # its current G * v. The module's branches run head = module_pos, so their
    # voltage and current read as the module's forward drive.
    branches = (
        Branch("supply_source", "supply", "jack_pos", "resistor", 0.01),   # estimate: output resistance
        Branch("wire_pos", "jack_pos", "module_pos", "resistor", r(pos)),
        Branch("module_load", "module_neg", "module_pos", "resistor", v / i_op),
        Branch("module_decoupling", "module_neg", "module_pos", "capacitor", 10e-6),  # estimate
        Branch("wire_neg", "module_neg", "gnd", "resistor", r(neg)),
    )
    return CircuitGraph(circuit, branches, ports=("supply", "gnd"), label="laser drive")


def programmed_drive_circuit(doc, pot_fractions, remote_pot_fractions=None):
    """One 5 V circuit with a shared feed and a switched current-regulated
    output for each connected laser. Cable resistance comes from the placed
    Machine conductors, including the common bench lead. The pot is the
    programmer's requested fraction of nominal optical gain (0..1); its
    effective series resistance is the current regulator's DC equivalent.
    Three channels draw through the same feed, so the circuit solver includes
    their common voltage drop rather than solving three isolated supplies.
    """
    from circuit_graph import Branch, CircuitGraph

    channels = doc.get("programmed_lasers")
    if not isinstance(channels, dict) or not channels or set(pot_fractions) != set(channels):
        raise ValueError("Pot settings must name every wired programmer channel")
    supply = next((n["supply_volts"] for n in doc["nodes"] if n.get("placement") == "supply"
                   and "supply_volts" in n), None)
    if not isinstance(supply, (int, float)) or not math.isfinite(supply) or supply <= 0:
        raise ValueError("The programmed table needs a positive placed bench supply")
    runs = {e["identity"]: e for e in doc["edges"]
            if e.get("constraint") == "insulated-copper-wire"}

    def resistance(name, role):
        run = runs.get(f"{name}/{name}.run")
        if run is None or run.get("transport_domain") != "electrical":
            raise ValueError(f"{name}: missing Machine electrical cable")
        core = next((c for c in run.get("conductors", ()) if c.get("role") == role), None)
        if core is None or not math.isfinite(core["resistance_ohm"]) or core["resistance_ohm"] <= 0:
            raise ValueError(f"{name}: missing {role} copper resistance")
        return core["resistance_ohm"]

    remote_pots = doc.get("programmed_pots", {})
    if remote_pot_fractions is not None and set(remote_pot_fractions) != set(remote_pots):
        raise ValueError("Remote pot settings must name every wired convenience pot")

    def remote_fraction(channel):
        placement = remote_pots[channel]
        pot = next((n for n in doc["nodes"] if n.get("placement") == placement
                    and "pot_resistance_ohm" in n), None)
        if pot is None:
            raise ValueError(f"Remote pot {placement} has no placed resistor")
        setting = (pot["pot_fraction"] if remote_pot_fractions is None
                   else remote_pot_fractions[channel])
        if isinstance(setting, bool) or not isinstance(setting, (int, float)) or not math.isfinite(setting) or not 0 <= setting <= 1:
            raise ValueError(f"Remote pot {placement} setting must be 0..1")
        total = pot["pot_resistance_ohm"]
        sense = next((n["pot_sense_input_ohm"] for n in doc["nodes"]
                      if n.get("placement") == "programmer" and "pot_sense_input_ohm" in n), None)
        if not isinstance(sense, (int, float)) or not math.isfinite(sense) or sense <= 0:
            raise ValueError("Programmer needs a finite pot-sense impedance")
        name = f"pot-{channel}-lead"
        divider = CircuitGraph(f"remote_pot_{channel}", (
            Branch("reference_copper", "supply", "pot_top", "resistor", resistance(name, "reference")),
            Branch("upper_track", "pot_top", "pot_wiper", "resistor", max(1e-6, total*(1-setting))),
            Branch("lower_track", "pot_wiper", "pot_bottom", "resistor", max(1e-6, total*setting)),
            Branch("return_copper", "pot_bottom", "gnd", "resistor", resistance(name, "return")),
            Branch("wiper_copper", "pot_wiper", "sense", "resistor", resistance(name, "wiper")),
            Branch("sense_input", "sense", "gnd", "resistor", sense),
        ), ports=("supply", "gnd"), label="three-wire remote laser pot")
        potential = divider.solve(0, reference="gnd", driven={"supply": 1.0})
        return max(0.0, min(1.0, float(potential["sense"].real)))

    feed_pos = resistance("bench-feed", "positive")
    feed_neg = resistance("bench-feed", "return")
    source_r = 0.01  # bench supply's estimated output resistance, as in drive_circuit
    module_r = kit("cps_supply_v") / kit("cps_supply_current_a")
    branches = [Branch("supply_source", "supply", "jack_pos", "resistor", source_r),
                Branch("bench_pos", "jack_pos", "bus_pos", "resistor", feed_pos),
                Branch("bench_neg", "bus_neg", "gnd", "resistor", feed_neg)]
    for channel in sorted(channels):
        fraction = pot_fractions[channel]
        if isinstance(fraction, bool) or not isinstance(fraction, (int, float)) or not math.isfinite(fraction) or not 0 <= fraction <= 1:
            raise ValueError(f"Laser {channel} pot must be a fraction from 0 to 1")
        if channel in remote_pots:
            fraction *= remote_fraction(channel)
        pos = resistance(f"laser-{channel}-lead", "positive")
        neg = resistance(f"laser-{channel}-lead", "return")
        if fraction == 0:
            control_r = 1e9  # open switch, with finite leakage for the MNA matrix
        else:
            target_i = kit("cps_supply_current_a") * (
                kit("cps_threshold_fraction") + fraction * (1-kit("cps_threshold_fraction")))
            control_r = max(0.01, supply / target_i -
                            (source_r + feed_pos + feed_neg + pos + neg + module_r))
        output = f"output_{channel}"
        module_pos, module_neg = f"module_pos_{channel}", f"module_neg_{channel}"
        branches.extend((
            Branch(f"controller_{channel}", "bus_pos", output, "resistor", control_r),
            Branch(f"laser_pos_{channel}", output, module_pos, "resistor", pos),
            Branch(f"module_load_{channel}", module_neg, module_pos, "resistor", module_r),
            Branch(f"module_decoupling_{channel}", module_neg, module_pos, "capacitor", 10e-6),
            Branch(f"laser_neg_{channel}", module_neg, "bus_neg", "resistor", neg),
        ))
    return CircuitGraph("programmed_lasers", tuple(branches), ports=("supply", "gnd"),
                        label="bench-supplied stage programmer and laser outputs")


def wire_drive(doc, pot_fractions=None, remote_pot_fractions=None):
    """Write the composed programmed table into the programmer's drive law
    (light_table_drive_law) in place, as rack_power.wire_strip writes the
    strip's: the placed supply's volts and output switch, each routed cable's
    copper, which channels have a laser lead and a remote pot, each pot's
    track and setting, and the programmer's pot-sense input. `pot_fractions`
    (channel -> 0..1, the programmer's settings) and `remote_pot_fractions`
    (channel -> the remote pot's wiper) override the placed values. Returns
    the programmer's console node, its law's parameters filled."""
    channels = doc.get("programmed_lasers")
    if not isinstance(channels, dict) or not channels:
        raise ValueError("wire_drive needs a composed programmed table")
    console = next(n for n in doc["nodes"] if n.get("placement") == "programmer"
                   and (n.get("law") or {}).get("module") == "light_table_drive_law")
    supply = next(n for n in doc["nodes"] if n.get("placement") == "supply" and "supply_volts" in n)
    runs = {e["identity"]: e for e in doc["edges"] if e.get("constraint") == "insulated-copper-wire"}

    def copper(name, role):
        run = runs.get(f"{name}/{name}.run")
        if run is None or run.get("transport_domain") != "electrical":
            raise ValueError(f"{name}: missing Machine electrical cable")
        core = next((c for c in run.get("conductors", ()) if c.get("role") == role), None)
        if core is None or not math.isfinite(core["resistance_ohm"]) or core["resistance_ohm"] <= 0:
            raise ValueError(f"{name}: missing {role} copper resistance")
        return float(core["resistance_ohm"])

    params = console["law"].setdefault("parameters", {})
    params.update(supply_v=float(supply["supply_volts"]),
                  output_enabled=1.0 if supply.get("output_enabled", True) else 0.0,
                  current_limit=float(supply.get("current_limit", 1e6)),
                  feed_positive_ohm=copper("bench-feed", "positive"),
                  feed_return_ohm=copper("bench-feed", "return"),
                  pot_sense_ohm=float(console["pot_sense_input_ohm"]))
    for channel in channels:
        name = f"laser-{channel}-lead"
        params.update({f"laser_{channel}_fitted": 1.0,
                       f"laser_{channel}_positive_ohm": copper(name, "positive"),
                       f"laser_{channel}_return_ohm": copper(name, "return")})
        if pot_fractions is not None:
            params[f"laser_{channel}_fraction"] = float(pot_fractions[channel])
    for channel, placement in doc.get("programmed_pots", {}).items():
        pot = next(n for n in doc["nodes"] if n.get("placement") == placement and "pot_resistance_ohm" in n)
        name = f"pot-{channel}-lead"
        setting = pot["pot_fraction"] if remote_pot_fractions is None else remote_pot_fractions[channel]
        params.update({f"pot_{channel}_fitted": 1.0, f"pot_{channel}_setting": float(setting),
                       f"pot_{channel}_total_ohm": float(pot["pot_resistance_ohm"]),
                       f"pot_{channel}_reference_ohm": copper(name, "reference"),
                       f"pot_{channel}_wiper_ohm": copper(name, "wiper"),
                       f"pot_{channel}_return_ohm": copper(name, "return")})
    return console


def laser_gain(current_a: float) -> float:
    """Optical power over nominal: zero below the lasing threshold, linear to
    the nominal operating current (estimates in KIT)."""
    i_op = kit("cps_supply_current_a")
    i_th = kit("cps_threshold_fraction") * i_op
    return max(0.0, (float(current_a) - i_th) / (i_op - i_th))


def run_drive(doc, circuit: str, *, seconds: float, switch_on_s: float = 0.0,
              dt: float = 2e-6, stops=(), graph=None, member_placements=(),
              current_branches=None, supply_volts=None):
    """Step the drive circuit through the dt system to `seconds`.

    `stops`: times at which a round must end (an exposure's time samples), so the
    state there is the dt system's own, not an interpolation between rounds.
    Returns the engine and a per-round log of (t, module current, gain)."""
    import graph_physics  # noqa: F401  (puts turing on sys.path)
    from circuit_graph import CircuitEngine
    from src.common.dt_system.dt_controller import STController, Targets
    from src.common.dt_system.dt_graph import GraphBuilder, MetaLoopRunner
    from src.common.dt_system.engine_api import EngineRegistration
    from src.common.dt_system.state_table import StateTable

    supply = (next(n for n in doc["nodes"] if "supply_volts" in n)["supply_volts"]
              if supply_volts is None else supply_volts)
    if not isinstance(supply, (int, float)) or not math.isfinite(supply) or supply <= 0:
        raise ValueError("Drive supply voltage must be positive and finite")
    engine = CircuitEngine(graph if graph is not None else drive_circuit(doc, circuit), reference="gnd",
                           driven={"supply": lambda t: supply if t >= switch_on_s else 0.0})
    ctrl = STController(dt_min=1e-9)
    targets = Targets(cfl=1.0, div_max=1.0, mass_max=1.0)
    gb = GraphBuilder(ctrl=ctrl, targets=targets, dx=0.1)
    table = StateTable()
    # The circuit's identities are the scene bodies it runs through: the
    # supply, the wire junctions and the part whose contacts it lands on.
    wired = {w["identity"] for w in doc["wires"] if w["circuit"] == circuit}
    landed = {p.split("/", 1)[0] for w in doc["wires"] if w["circuit"] == circuit
              for p in (w["a_port"], w["b_port"])}
    members = [n for n in doc["nodes"]
               if (n["identity"].startswith("wire/") and n["identity"].split("/")[1] in wired)
               or (n.get("placement") in landed and any(
                   p.get("kind") == "electrical-contact" for p in n.get("ports", ())))
               or n.get("placement") in member_placements]
    engine.register(table, lambda n: {"pos": tuple(float(v) for v in n["reference_position"]),
                                      "mass": float(n.get("mass_kg", 0.0))},
                    members, group_label=circuit)
    regs = [EngineRegistration(name=circuit, engine=engine, targets=targets, dx=0.1,
                               localize=True)]
    runner = MetaLoopRunner(state_table=table)
    log = []
    stops = sorted(float(t) for t in stops)
    if stops and not (0.0 < stops[0] and stops[-1] <= seconds):
        raise ValueError("drive stops lie in (0, seconds]")
    while engine.world_time < seconds - 1e-15:
        ahead = [t for t in stops if t > engine.world_time + 1e-15]
        until = min(seconds, ahead[0]) if ahead else seconds
        node = gb.round(dt=min(dt, until - engine.world_time), engines=regs, state_table=table)
        runner.run_round(node, state_table=table)
        if current_branches is None:
            i = engine.state["module_load"][1]
            log.append((engine.world_time, i, laser_gain(i)))
        else:
            currents = {channel: engine.state[branch][1]
                        for channel, branch in current_branches.items()}
            log.append((engine.world_time, currents,
                        {channel: laser_gain(i) for channel, i in currents.items()}))
    return engine, log


def programmed_state_at_tick(placements, laser_channels, pot_fractions, *,
                             pot_channels=None, remote_pot_fractions=None,
                             floor_y_m=None, slack_fraction=0.12):
    """Resolve the current Machine placement and pot settings for one Studio
    exposure tick. The caller supplies the present scene on every tick; cable
    lengths, shared supply drop, currents and laser emitter gains are recomputed
    from those values before rays sample this state. No initial-state gain is
    frozen across the exposure.
    """
    doc = compose_programmed_lasers(placements, laser_channels,pot_channels=pot_channels,
                                    floor_y_m=floor_y_m,
                                    slack_fraction=slack_fraction)
    currents, gains = programmed_steady_gains(doc, pot_fractions, remote_pot_fractions)
    sync_programmed_emitters(doc, gains)
    return doc, currents, gains


def programmed_steady_gains(doc, pot_fractions, remote_pot_fractions=None):
    """Solve the settled DC programmer network without marching capacitor
    transients across a long photographic exposure. The same CircuitGraph
    and Machine cable resistances feed the timed dt route below.
    """
    circuit = programmed_drive_circuit(doc, pot_fractions, remote_pot_fractions)
    supply = next(n["supply_volts"] for n in doc["nodes"]
                  if n.get("placement") == "supply" and "supply_volts" in n)
    enabled = next(n.get("output_enabled", True) for n in doc["nodes"]
                   if n.get("placement") == "supply" and "supply_volts" in n)
    potentials = circuit.solve(0, reference="gnd", driven={"supply": supply if enabled else 0.})
    currents = {}
    for channel in doc["programmed_lasers"]:
        branch = next(b for b in circuit.branches
                      if b.identity == f"module_load_{channel}")
        current = ((potentials[branch.head] - potentials[branch.tail]) /
                   branch.value).real
        currents[channel] = current
    return currents, {channel: laser_gain(current)
                      for channel, current in currents.items()}


def run_programmed_table(doc, pot_fractions, *, seconds: float,
                         switch_on_s: float = 0.0, dt: float = 2e-6, stops=(),
                         remote_pot_fractions=None):
    """Step all connected programmer channels through the existing dt runner.

    The returned log carries one solved current and optical gain per channel
    at each round. A disconnected or switched-off channel cannot emit light.
    """
    graph = programmed_drive_circuit(doc, pot_fractions, remote_pot_fractions)
    channels = doc["programmed_lasers"]
    members = {"supply", "programmer", "bench-feed"}
    members.update(channels.values())
    members.update(f"laser-{channel}-lead" for channel in channels)
    members.update(doc.get("programmed_pots", {}).values())
    members.update(f"pot-{channel}-lead" for channel in doc.get("programmed_pots", {}))
    supply = next(n["supply_volts"] for n in doc["nodes"]
                  if n.get("placement") == "supply" and "supply_volts" in n)
    enabled = next(n.get("output_enabled", True) for n in doc["nodes"]
                   if n.get("placement") == "supply" and "supply_volts" in n)
    return run_drive(doc, "programmed_lasers", seconds=seconds,
                     switch_on_s=switch_on_s if enabled else float("inf"), dt=dt, stops=stops, graph=graph,
                     member_placements=members,
                     current_branches={channel: f"module_load_{channel}"
                                       for channel in channels}, supply_volts=supply)


def sync_programmed_emitters(doc, gains) -> None:
    """Put each solved channel gain on its own placed laser emitter."""
    channels = doc.get("programmed_lasers", {})
    if set(gains) != set(channels):
        raise ValueError("Gain results must name every wired programmer channel")
    by_name = {name: channel for channel, name in channels.items()}
    found = set()
    for node in doc["nodes"]:
        emitter = node.get("pump_emitter") or node.get("emitter")
        name = node.get("placement")
        if emitter and emitter.get("electrical") == "drive" and name in by_name:
            channel = by_name[name]
            emitter["gain"] = float(gains[channel])
            emitter["circuit"] = f"programmed_lasers:{channel}"
            found.add(channel)
    if found != set(channels):
        raise ValueError("A wired laser has no electrical emitter")


def sync_emitters(doc, circuit: str, gain: float) -> None:
    """Write the circuit's gain onto every emitter the circuit drives: the
    driven emitters of the placements its wires land on."""
    landed = {p.split("/", 1)[0] for w in doc["wires"] if w["circuit"] == circuit
              for p in (w["a_port"], w["b_port"])}
    for n in doc["nodes"]:
        e = n.get("emitter")
        if e and e.get("electrical") == "drive" and n.get("placement") in landed:
            e["gain"] = float(gain)
            e["circuit"] = circuit
