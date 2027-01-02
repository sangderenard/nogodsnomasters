"""Articulation: every part that moves, how, and the named actions that move it, in two standard forms.

JOINTS are URDF's (ROS's Unified Robot Description Format, the common description of an articulated
mechanism): a joint has a type (revolute, continuous, prismatic, fixed), a parent link, a child link, an
origin, an axis and limits. A link here is a set of the machine's parts that move together.

ACTIONS are glTF 2.0 animations (Khronos's asset format, read by every engine and DCC tool): a named clip whose
channels drive link nodes' translation (prismatic) or rotation (revolute, a quaternion) through keyframes,
LINEAR interpolation. Pull a drawer, open a door, tip a hopper, sweep a knob, press a button, scan a gantry,
mate a connector (a BNC: push home, then the quarter turn of its bayonet; an RJ45: push until the latch
clicks; a D-sub: push, then run its jackscrews in).

Where the motion comes from, in order:
  * a part's explicit `joint` attribute: {type, axis, origin_offset (from the part's own reference point, so it
    survives composing), limit_deg | limit_m, value_deg | value_m, action, parent (the part, earlier in the machine,
    whose joint carries this one)};
  * what parts already declare: `slide` (drawers, trays: prismatic out of the face), `hinge` (doors), a
    gantry's `axis` (beam and carriage, the carriage riding the beam), `control_role` knob / button;
  * a connector's family (MATING): a male end of a cable gets the joints of its mating sequence.
A joint's child link is its part and every part whose identity extends it ("drawer_2" moves "drawer_2_tray").

articulation(graph)  -> {"joints": [...], "actions": [...]} from a built graph (build_graph(), or a composed
                        doc), every origin in the graph's frame.
urdf(graph, name)    -> URDF XML; each link's visuals name its parts' meshes (meshes/<identity>.obj).
gltf(graph, name)    -> a glTF 2.0 document (dict): one node per link, its parts named in `extras`, every action
                        an animation, keyframes in an embedded buffer.
"""
from __future__ import annotations

import base64
import json
import struct
from xml.sax.saxutils import quoteattr

import numpy as np

#: a connector family's mating sequence, as it seats: (stage, joint type, travel m or turn deg, the plug parts
#: that move in that stage: "all" or a part-name suffix). Families as the parts name them; aliases below.
MATING = {
    "BNC": [("insert", "prismatic", 0.0095, "all"), ("lock", "revolute", 90.0, "sleeve")],
    "TNC": [("insert", "prismatic", 0.0080, "all"), ("thread", "continuous", 1440.0, "nut")],
    "SMA": [("insert", "prismatic", 0.0040, "all"), ("thread", "continuous", 1440.0, "nut")],
    "F": [("insert", "prismatic", 0.0050, "all"), ("thread", "continuous", 1800.0, "nut")],
    "RCA": [("insert", "prismatic", 0.0090, "all")],
    "8P": [("insert", "prismatic", 0.0135, "all"), ("latch", "revolute", -8.0, "latch")],
    "6P": [("insert", "prismatic", 0.0125, "all"), ("latch", "revolute", -8.0, "latch")],
    "4P": [("insert", "prismatic", 0.0110, "all"), ("latch", "revolute", -8.0, "latch")],
    "IEC-C13": [("insert", "prismatic", 0.0085, "all")],
    "IEC-C19": [("insert", "prismatic", 0.0095, "all")],
    "NEMA-5-15": [("insert", "prismatic", 0.0160, "all")],
    "D-sub": [("insert", "prismatic", 0.0060, "all"), ("jackscrews", "continuous", 1440.0, "jackscrew")],
    "IDC": [("insert", "prismatic", 0.0060, "all")],
    "banana-4mm": [("insert", "prismatic", 0.0150, "all")],
    "phone-6.35": [("insert", "prismatic", 0.0310, "all")],
    "phone-3.5": [("insert", "prismatic", 0.0140, "all")],
    "PC-sync": [("insert", "prismatic", 0.0040, "all")],
    "TOSLINK": [("insert", "prismatic", 0.0080, "all")],
    "LC": [("insert", "prismatic", 0.0060, "all"), ("latch", "revolute", -6.0, "latch")],
    "SC": [("insert", "prismatic", 0.0080, "all")],
    "ST": [("insert", "prismatic", 0.0070, "all"), ("lock", "revolute", 90.0, "sleeve")],
    "Anderson-SB50": [("insert", "prismatic", 0.0300, "all")],
    "ring-terminal": [("seat", "prismatic", 0.0040, "all"), ("screw", "continuous", 1080.0, "screw")],
    "SAE-post-clamp": [("seat", "prismatic", 0.0120, "all"), ("bolt", "continuous", 1440.0, "bolt")],
}
ALIASES = {"bnc": "BNC", "IEC-60320-C13": "IEC-C13", "IEC-60320-C14": "IEC-C13", "IEC C14": "IEC-C13",
           "IEC-C13/C14": "IEC-C13", "IEC-60320-C19": "IEC-C19", "NEMA-5-15P": "NEMA-5-15",
           "DE-9": "D-sub", "DA-15": "D-sub", "DB-25": "D-sub", "DC-37": "D-sub", "DD-50": "D-sub",
           "3.5mm": "phone-3.5", "6.35mm": "phone-6.35"}
#: how long a stage takes in an action (s)
STAGE_S = {"prismatic": 0.35, "revolute": 0.30, "continuous": 0.15}   # continuous: per turn


def family(connector):
    c = str(connector or "")
    if c in MATING:
        return c
    if c in ALIASES:
        return ALIASES[c]
    for k in MATING:
        if c.lower().startswith(k.lower()):
            return k
    if c.upper().startswith(("DE", "DA", "DB", "DC", "DD")) and "-" in c:
        return "D-sub"
    return None


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _children(nodes, ident, placement):
    """The part `ident` and every part extending its name (same placement)."""
    return [n["identity"] for n in nodes if n.get("placement") == placement and
            (n["identity"] == ident or n["identity"].startswith(ident + "_") or n["identity"].startswith(ident + "."))]


def _axis_of(node, default=(0.0, 0.0, 1.0)):
    if node.get("lathe_axis") is not None:
        return _unit(node["lathe_axis"])
    if node.get("box_axes") is not None:
        return _unit(np.asarray(node["box_axes"], float)[2])
    return _unit(default)


def articulation(graph):
    nodes = graph["nodes"]
    pos = {n["identity"]: np.asarray(n["reference_position"], float) for n in nodes}
    joints, claimed = [], set()

    def add(name, kind, ident, axis, origin, lower, upper, value, action, parent="base", parts=None, unit="m",
            steal=False):
        parts = parts or _children(nodes, ident, next(n.get("placement") for n in nodes if n["identity"] == ident))
        if steal:                                         # a deeper stage of a chain takes its parts from the ones above
            for jj in joints:
                jj["parts"] = [p for p in jj["parts"] if p not in parts]
        else:
            parts = [p for p in parts if p not in claimed]
        claimed.update(parts)
        joints.append({"name": name, "type": kind, "parent": parent, "child": f"{name}_link", "parts": parts,
                       "origin": [float(x) for x in origin], "axis": [float(x) for x in _unit(axis)],
                       "limit": {"lower": float(lower), "upper": float(upper)}, "value": float(value),
                       "unit": unit, "action": action})
        return joints[-1]

    # 1. explicit joints
    for n in nodes:
        j = n.get("joint")
        if not j:
            continue
        o = pos[n["identity"]] + np.asarray(j.get("origin_offset", (0.0, 0.0, 0.0)), float)
        carried = {}
        if under := j.get("parent"):
            under = under if under in pos else f"{n['placement']}/{under}"
            carried = {"parent": next(k["child"] for k in joints if k["name"] == under), "steal": True}
        if j["type"]=="continuous" and j.get("continuous_rotation"):
            # A rotor can carry whole mounted devices from other placements.
            carried["parts"] = [p["identity"] for p in nodes if p is n
                                or p.get("carrier")==n["identity"]]
        if "limit_deg" in j:
            lo, hi = np.radians(j["limit_deg"])
            add(n["identity"], j["type"], n["identity"], j["axis"], o, lo, hi, np.radians(j.get("value_deg", 0.0)),
                j.get("action", "move"), unit="rad", **carried)
        else:
            lo, hi = j["limit_m"]
            add(n["identity"], j["type"], n["identity"], j["axis"], o, lo, hi, j.get("value_m", 0.0),
                j.get("action", "move"), **carried)
    # 2. what parts declare
    for n in nodes:
        ident = n["identity"]
        if ident in claimed:
            continue
        if n.get("slide") and n.get("part_role") in ("drawer", "tray"):
            out = float(n["slide"].get("out_m", 0.0))
            add(ident, "prismatic", ident, (0.0, 0.0, 1.0), pos[ident] - (0.0, 0.0, out), 0.0, max(0.09, out), out,
                "pull")
        elif n.get("hinge"):
            h = n["hinge"]
            ax = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}[h.get("axis", "x")]
            hinge_part = next((m for m in nodes if m["identity"] == ident.rsplit(".", 1)[0] + ".hinge"), None)
            o = pos[hinge_part["identity"]] if hinge_part else pos[ident]
            lo, hi = np.radians(h.get("range_deg", [0.0, 90.0]))
            add(ident, "revolute", ident, ax, o, lo, hi, np.radians(h.get("open_deg", 0.0)), "open", unit="rad")
    beams = {}
    for n in nodes:                                       # gantries: the beam on the rails, the carriage on the beam
        a = n.get("axis") if isinstance(n.get("axis"), dict) else None
        if a and n.get("part_role") == "gantry-beam" and n["identity"] not in claimed:
            rail = next((m for m in nodes if m.get("placement") == n.get("placement") and
                         m.get("part_role") == "gantry-rail"), None)
            z0, z1 = rail["axis"]["travel_m"] if rail else (pos[n["identity"]][2] - 0.05, pos[n["identity"]][2] + 0.05)
            j = add(n["identity"], "prismatic", n["identity"], (0.0, 0.0, 1.0), pos[n["identity"]],
                    z0 - pos[n["identity"]][2], z1 - pos[n["identity"]][2], 0.0, "scan")
            beams[n.get("placement")] = j
    for n in nodes:
        a = n.get("axis") if isinstance(n.get("axis"), dict) else None
        if a and n.get("part_role") == "gantry-carriage" and n["identity"] not in claimed:
            pl = n.get("placement")
            stem = n["identity"].rsplit(".", 1)[0]
            rides = [m["identity"] for m in nodes if m.get("placement") == pl and m["identity"] not in claimed and
                     any(m["identity"].startswith(f"{stem}.{w}") for w in ("carriage", "head", "tool", "nozzle", "uv",
                                                                          "spool", "solder", "hotend", "iron"))]
            x0, x1 = a.get("travel_m", [pos[n["identity"]][0] - 0.05, pos[n["identity"]][0] + 0.05])
            parent = beams[pl]["child"] if pl in beams else "base"
            add(n["identity"], "prismatic", n["identity"], (1.0, 0.0, 0.0), pos[n["identity"]],
                x0 - pos[n["identity"]][0], x1 - pos[n["identity"]][0], 0.0, "scan", parent=parent, parts=rides)
    for n in nodes:                                       # controls
        ident = n["identity"]
        if ident in claimed:
            continue
        role = n.get("control_role")
        if role == "knob" or n.get("part_role") == "control-knob":
            add(ident, "revolute", ident, _axis_of(n), pos[ident], np.radians(-135.0), np.radians(135.0), 0.0,
                "sweep", unit="rad")
        elif role == "button" or n.get("part_role") == "control-button":
            add(ident, "prismatic", ident, -_axis_of(n), pos[ident], 0.0, 0.0015, 0.0, "press")
    # 3. the male ends of cables: their mating sequence along their axis
    for n in nodes:
        ident = n["identity"]
        if ident in claimed or n.get("connector_gender") != "male":
            continue
        fam = family(n.get("connector"))
        if fam is None:
            continue
        axis = _axis_of(n)                                # out of the panel: the plug seats moving against it
        stem = _children(nodes, ident, n.get("placement"))
        seated = pos[ident]
        parent = "base"
        for stage, kind, amount, moves in MATING[fam]:
            # the stage's own parts (a BNC's coupling sleeve); a plug drawn as one part turns whole
            parts = stem if moves == "all" else ([p for p in stem if moves in p.rsplit(".", 1)[-1]] or list(stem))
            name = f"{ident}:{stage}"
            if kind == "prismatic":
                # as built it is seated (value 0); the value is how far it stands off along its axis
                j = add(name, kind, ident, axis, seated, 0.0, amount, 0.0, "mate", parent=parent, parts=list(stem))
            else:
                turn = np.radians(amount)
                j = add(name, kind, ident, axis, seated, min(0.0, turn), max(0.0, turn), turn, "mate",
                        parent=parent, parts=parts, unit="rad", steal=True)
            j["connector"] = fam
            parent = j["child"]
    return {"joints": joints, "actions": actions(joints)}


def _strict(keys):
    """glTF wants each sampler's times strictly increasing: drop a key at the time of the one before it."""
    out = []
    for t, v in keys:
        if out and t <= out[-1][0] + 1e-9:
            out[-1] = (out[-1][0], v) if abs(out[-1][1] - v) < 1e-12 else out[-1]
            continue
        out.append((t, v))
    return out


def actions(joints):
    """The named clips: each joint's own action, and each connector's whole mating sequence as `mate`."""
    clips = {}
    for j in joints:
        lo, hi, kind = j["limit"]["lower"], j["limit"]["upper"], j["type"]
        if "connector" in j:
            continue
        if j["action"] in ("pull", "open", "tip", "swing"):
            keys = [(0.0, lo), (0.6, hi)]
        elif j["action"] == "sweep":
            keys = [(0.0, lo), (1.0, hi)]
        elif j["action"] == "press":
            keys = [(0.0, 0.0), (0.08, hi), (0.20, 0.0)]
        elif j["action"] == "scan":
            keys = [(0.0, lo), (2.0, hi), (4.0, lo)]
        else:
            keys = [(0.0, lo), (1.0, hi)]
        clips[f"{j['name']}:{j['action']}"] = {"name": f"{j['name']}:{j['action']}", "channels": {j["name"]: keys}}
    mating = {}
    for j in joints:                                      # a connector's stages one after another
        if "connector" in j:
            mating.setdefault(j["name"].rsplit(":", 1)[0], []).append(j)
    for plug, stages in mating.items():
        t, ch = 0.0, {}
        for j in stages:
            span = STAGE_S[j["type"]] * (max(1.0, abs(j["limit"]["upper"] - j["limit"]["lower"]) / (2 * np.pi))
                                         if j["type"] == "continuous" else 1.0)
            if j["type"] == "prismatic":                  # value is how far it stands off its seat
                ch[j["name"]] = [(0.0, j["limit"]["upper"]), (t, j["limit"]["upper"]), (t + span, 0.0)]
            else:
                end = j["limit"]["upper"] if j["limit"]["upper"] > 0 else j["limit"]["lower"]
                ch[j["name"]] = [(0.0, 0.0), (t, 0.0), (t + span, end)]
            t += span
        ch = {k: _strict(keys) for k, keys in ch.items()}
        clips[f"{plug}:mate"] = {"name": f"{plug}:mate", "channels": ch}
        clips[f"{plug}:unmate"] = {"name": f"{plug}:unmate",
                                   "channels": {k: [(t - tt, v) for tt, v in reversed(keys)] for k, keys in ch.items()}}
    return list(clips.values())


# ---------------------------------------------------------------------------------------------- URDF
def urdf(graph, name="machine"):
    art = articulation(graph)
    nodes = graph["nodes"]
    links = {"base": np.zeros(3)}
    for j in art["joints"]:
        links[j["child"]] = np.asarray(j["origin"])
    moving = {p for j in art["joints"] for p in j["parts"]}
    out = [f'<?xml version="1.0"?>', f'<robot name={quoteattr(name)}>']

    def link(lname, parts):
        o = links[lname]
        out.append(f'  <link name={quoteattr(lname)}>')
        for p in parts:
            out.append(f'    <visual name={quoteattr(p)}><origin xyz="{-o[0]:.6g} {-o[1]:.6g} {-o[2]:.6g}"/>'
                       f'<geometry><mesh filename={quoteattr("meshes/" + p + ".obj")}/></geometry></visual>')
        out.append('  </link>')

    link("base", [n["identity"] for n in nodes if n["identity"] not in moving])
    for j in art["joints"]:
        link(j["child"], j["parts"])
        o = np.asarray(j["origin"]) - links[j["parent"]]
        kind = j["type"]
        out.append(f'  <joint name={quoteattr(j["name"])} type="{kind}">')
        out.append(f'    <parent link={quoteattr(j["parent"])}/><child link={quoteattr(j["child"])}/>')
        out.append(f'    <origin xyz="{o[0]:.6g} {o[1]:.6g} {o[2]:.6g}" rpy="0 0 0"/>')
        out.append(f'    <axis xyz="{j["axis"][0]:.6g} {j["axis"][1]:.6g} {j["axis"][2]:.6g}"/>')
        if kind != "continuous":
            out.append(f'    <limit lower="{j["limit"]["lower"]:.6g}" upper="{j["limit"]["upper"]:.6g}" '
                       f'effort="10" velocity="1"/>')
        out.append('  </joint>')
    out.append('</robot>')
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------- glTF
def _quat(axis, angle):
    a = np.asarray(axis, float)
    s = np.sin(0.5 * angle)
    return [float(a[0] * s), float(a[1] * s), float(a[2] * s), float(np.cos(0.5 * angle))]


def gltf(graph, name="machine"):
    """A glTF 2.0 document: the link nodes (each joint's child, translated to its origin under its parent's
    node), every action an animation. The links' parts are listed in each node's extras: a mesh export attaches
    them by name."""
    art = articulation(graph)
    joints = {j["name"]: j for j in art["joints"]}
    blob, views, accessors = bytearray(), [], []

    def acc(values, kind, minmax=False):
        flat = [float(x) for v in values for x in (v if isinstance(v, (list, tuple)) else [v])]
        off = len(blob)
        blob.extend(struct.pack(f"<{len(flat)}f", *flat))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": 4 * len(flat)})
        a = {"bufferView": len(views) - 1, "componentType": 5126, "count": len(values), "type": kind}
        if minmax:
            a["min"], a["max"] = [min(flat)], [max(flat)]
        accessors.append(a)
        return len(accessors) - 1

    origins = {"base": np.zeros(3)}
    for j in art["joints"]:
        origins[j["child"]] = np.asarray(j["origin"])
    nodes = [{"name": "base", "children": [], "extras": {"parts": []}}]
    index = {"base": 0}
    for j in art["joints"]:
        index[j["child"]] = len(nodes)
        rest = (np.asarray(j["origin"]) - origins[j["parent"]]).tolist()
        nodes.append({"name": j["child"], "translation": rest, "children": [],
                      "extras": {"joint": j["name"], "type": j["type"], "axis": j["axis"], "limit": j["limit"],
                                 "parts": j["parts"]}})
    moving = {p for j in art["joints"] for p in j["parts"]}
    nodes[0]["extras"]["parts"] = [n["identity"] for n in graph["nodes"] if n["identity"] not in moving]
    for j in art["joints"]:
        nodes[index[j["parent"]]]["children"].append(index[j["child"]])
    anims = []
    for clip in art["actions"]:
        samplers, channels = [], []
        for jname, keys in clip["channels"].items():
            j = joints[jname]
            times = [k[0] for k in keys]
            rest = (np.asarray(j["origin"]) - origins[j["parent"]])
            if j["type"] == "prismatic":
                out = [(rest + np.asarray(j["axis"]) * v).tolist() for _t, v in keys]
                path, kind = "translation", "VEC3"
            else:
                out = [_quat(j["axis"], v) for _t, v in keys]
                path, kind = "rotation", "VEC4"
            samplers.append({"input": acc(times, "SCALAR", minmax=True), "output": acc(out, kind),
                             "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": index[j["child"]], "path": path}})
        anims.append({"name": clip["name"], "samplers": samplers, "channels": channels})
    return {"asset": {"version": "2.0", "generator": "engine_toy part_motion"},
            "scene": 0, "scenes": [{"name": name, "nodes": [0]}], "nodes": nodes, "animations": anims,
            "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(blob),
                         "uri": "data:application/octet-stream;base64," + base64.b64encode(bytes(blob)).decode()}]}


def write(graph, directory, name="machine"):
    """<name>.urdf and <name>.gltf in `directory`."""
    import os
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, f"{name}.urdf"), "w") as f:
        f.write(urdf(graph, name))
    with open(os.path.join(directory, f"{name}.gltf"), "w") as f:
        json.dump(gltf(graph, name), f)
