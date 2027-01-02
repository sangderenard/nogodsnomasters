"""Unpowered graph and Fabricator inspection of the survey drone harness."""
import csv
from collections import Counter,defaultdict
import json
from pathlib import Path

import numpy as np

from drone_instruments import LOADS, LOAD_PINS, CHANNELS, card, interfaces, orders
from drone_inventory import location, manifest
from drone_looms import schedule
from graph_columns import structural
from structure_native import linear_spring_joints


def inspect_lower(doc):
    """Trace pickup to the matching lower-board solder land through the fitted loom."""
    rows = doc["feedback"]["looms"]["lower"]
    nodes = {n["identity"]: n for n in doc["nodes"]}
    ports = {p["identity"]: p for n in nodes.values() for p in n.get("ports", ())}
    paths = defaultdict(set)
    lines = {}
    for edge in doc["edges"]:
        if edge["constraint"] != "electrical" or not edge.get("a_port") or not edge.get("b_port"):
            continue
        a, b = edge["a_port"], edge["b_port"]
        paths[a].add(b)
        paths[b].add(a)
        lines[edge["identity"]] = edge
    contacts = {r["destination"] for r in rows}
    signals = {(r["station"], r["signal"]) for r in rows}
    expected = {(n, s) for group, count in (("A", 8), ("L", 3)) for i in range(1, count + 1)
                for n in (group + str(i),) for s in ("wiper", "winding+", "winding-")}
    if len(rows) != len(expected) or signals != expected or len(contacts) != len(rows):
        raise ValueError("Incomplete or shared carousel harness conductors")
    for row in rows:
        end = row["destination"]
        seen, stack = set(), [row["source"]]
        while stack:
            p = stack.pop()
            if p not in seen:
                seen.add(p)
                stack.extend(paths[p] - seen)
        socket, pin = end.rsplit(".", 1)
        land = lines.get(f"{socket}.wire_{pin}")
        cable = nodes[row["route"]]
        if (seen & contacts != {end} or row["socket"] not in seen or row["pickup"] not in seen
                or land is None or land["b_port"] != end or land["a_port"] not in seen):
            raise ValueError(f"Open or crossed lower conductor {row['station']} {row['signal']}")
        function = land["circuit_identity"].rsplit(".", 1)[1]
        role = row["signal"]
        if role == "wiper":
            valid = int(pin) in (2, 5, 8) and function.endswith("_feedback")
        else:
            valid = function == f"M{(int(pin) + 1) // 2}{role[-1]}"
        if not valid:
            raise ValueError(f"Lower conductor {end} lands on the wrong fabricated net {function}")
        for port_id, part_id in ((row["socket"], row["socket"].rsplit(".", 1)[0]), (end, socket),
                                 (land["a_port"], land["a"])):
            if ports[port_id]["part"] != part_id:
                raise ValueError(f"Lower conductor has no physical endpoint {port_id}")
        np.testing.assert_allclose(ports[end]["position"], ports[row["socket"]]["position"], atol=1e-10)
        path = np.asarray(cable["reference_position"]) + cable["sweep_points_m"]
        np.testing.assert_allclose(path[[0, -1]], [ports[row[k]]["position"] for k in ("pickup", "socket")], atol=1e-10)
        np.testing.assert_allclose(np.linalg.norm(np.diff(path, axis=0), axis=1).sum(), row["length_m"], atol=1e-10)
    return dict(conductors=len(rows), wipers=11, winding_pairs=11,
                mated_idc=len({row["socket"].rsplit(".", 1)[0] for row in rows}), clearance=lower_clearance(doc, nodes))


def lower_clearance(doc, nodes, rows=None):
    """Screen installed jacket sections against the actual static shell and card triangles."""
    from scipy.spatial import cKDTree

    from engine_rays import ray_triangle_columns
    from vehicle_mesh import _node_solid_geometry

    role = {"drone-hull", "service-hatch", "grasper-carrier", "brush-support", "deck-frame", "pcb"}
    solids = [n for n in nodes.values() if n.get("part_role") in role and n.get("in_view") is not False
              and n.get("placement") in {"craft", "carousel"}]
    meshes = []
    for node in solids:
        tri = _node_solid_geometry(node)[0].reshape(-1, 3, 3)
        if len(tri):
            meshes.append((node["identity"], tri.min(axis=(0, 1)), tri.max(axis=(0, 1)),
                           tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]))
    witnesses = []
    jackets = []
    if rows is None:
        rows = doc["feedback"]["looms"]["lower"]
    for row in rows:
        cable = nodes[row["route"]]
        path = np.asarray(cable["reference_position"]) + cable["sweep_points_m"]
        radius = cable["sweep_radius_m"]
        samples = np.vstack([np.linspace(a, b, int(np.ceil(np.linalg.norm(b - a) / .0004)) + 1)
                             for a, b in zip(path[:-1], path[1:])])
        jackets.append((row["route"], radius, samples, cKDTree(samples)))
        hits = {}
        for a, b in zip(path[:-1], path[1:]):
            length = np.linalg.norm(b - a)
            along = (b - a) / length
            across = np.cross(along, np.eye(3)[np.argmin(np.abs(along))])
            across /= np.linalg.norm(across)
            up = np.cross(along, across)
            low, high = np.minimum(a, b) - radius, np.maximum(a, b) + radius
            for identity, lo, hi, v, e1, e2 in meshes:
                if identity in hits or np.any(hi < low) or np.any(lo > high):
                    continue
                for offset in (np.zeros(3), radius * across, -radius * across, radius * up, -radius * up):
                    t, mask = ray_triangle_columns(v, e1, e2, a + offset, along, 1e-8)
                    t = t[mask & (t < length)]
                    if len(t):
                        hits[identity] = (a + offset + t.min() * along).tolist()
                        break
        witnesses.extend(dict(route=row["route"], obstacle=identity, point_m=point)
                         for identity, point in hits.items())
    overlaps = []
    for i, (left, ra, points, _) in enumerate(jackets):
        for right, rb, _, tree in jackets[i + 1:]:
            distance, _ = tree.query(points)
            j = int(distance.argmin())
            gap = float(distance[j] - ra - rb)
            if gap < 0.:
                overlaps.append(dict(routes=[left, right], gap_m=gap, point_m=points[j].tolist()))
    return dict(method="centre and four jacket generators against stopped-pose solids",
                screened_solids=len(meshes), blocked_routes=len({w["route"] for w in witnesses}), witnesses=witnesses,
                jacket_packing=dict(sample_step_m=.0004, overlapping_pairs=len(overlaps), witnesses=overlaps))


def inspect(doc):
    """Check connectivity without a frame solve, electrical tick or camera exposure."""
    nodes = {n["identity"]:n for n in doc["nodes"]}
    edges = {e["identity"]:e for e in doc["edges"]}
    ports = {p["identity"]:p for n in doc["nodes"] for p in n.get("ports",())}
    f = doc["feedback"]
    if set(f["loads"])!=set(LOADS) or len(f["arms"])!=8 or len(f["legs"])!=3:
        raise ValueError("Incomplete instrumentation")
    if set(orders().values()) & set(manifest()) or len(set(orders().values()))!=len(orders()):
        raise ValueError("Card collision")
    webs = {doc["edges"][int(i)]["identity"] for i in structural(doc)}
    dampers = {e["identity"] for e in linear_spring_joints(doc)}
    parents = defaultdict(set)
    neighbors = defaultdict(set)
    for e in doc["edges"]:
        if e.get("circuit_identity")=="structure":
            parents[e["b"]].add(e["a"])
        if ".feedback." not in e["identity"] or e["constraint"]!="electrical":
            continue
        for s in ("a","b"):
            if ports[e[s+"_port"]]["part"]!=e[s]:
                raise ValueError("Lead is on the wrong part "+e["identity"])
        a,b = e["a_port"],e["b_port"]
        neighbors[a].add(b)
        neighbors[b].add(a)

    def trace(port):
        seen,todo = set(),[port]
        while todo:
            p = todo.pop()
            if p not in seen:
                seen.add(p)
                todo.extend(neighbors[p]-seen)
        return seen

    def ribbon(rec):
        end = rec["pins"]
        for pin,p in enumerate(end,1):
            wire = edges[rec["identity"]+f".wire{pin}"]
            if wire["b_port"]!=p or wire["conductor"]!=pin:
                raise ValueError("Conductor crosses at "+p)

    conditioner = card("load")
    pads = {int(p):net for net,connections in conditioner.design.nets.items()
            for ref,p in connections if ref=="JB"}
    if [pads[i] for i in range(1,21)]!=list(LOAD_PINS):
        raise ValueError("Reversed conditioner landing")
    bridge_count = 0
    for key,row in f["loads"].items():
        lead = f["looms"]["bridges"][key]
        ribbon(lead)
        if parents[row["load"]]!={row["live"]} or parents[row["fixed"]]!= {row["support"]}:
            raise ValueError("Unexpected load support "+key)
        ends = set(lead["pins"])
        for i,port in enumerate(row["pins"]):
            expected = {i} if i<16 else ({16,18} if i%2==0 else {17,19})
            if trace(port)&ends!={lead["pins"][j] for j in expected}:
                raise ValueError(f"{key} open or crossed bridge pair {i+1}")
        for q,s in enumerate(row["stations"]):
            web = edges[s["member"]]
            if s["member"] not in webs or [nodes[web[j]]["solver_condensed_into"] for j in ("a","b")]!=[row["support"],row["load"]]:
                raise ValueError("Inactive load path "+s["member"])
            axis = np.asarray(nodes[web["b"]]["reference_position"])-nodes[web["a"]]["reference_position"]
            np.testing.assert_allclose(axis,np.array(s["axial"])*web["rest_length"],atol=1.e-12)
            np.testing.assert_allclose(np.cross(web["section_up"],s["axial"]),s["tangent"],atol=1.e-12)
            for channel in s["channels"]:
                i = CHANNELS.index(channel)*2
                bank = [n for n in nodes.values() if n.get("gauge",{}).get("member")==s["member"]
                        and n["gauge"]["channel"]==channel]
                if len(bank)!=4:
                    raise ValueError("Incomplete Wheatstone bridge "+channel)
                bridge_count += 1
                for g in bank:
                    j = int(g["identity"][-1])-1
                    expected = ((16,i+1),(i+1,17),(16,i),(i,17))[j]
                    for p,target in zip(g["ports"],expected,strict=True):
                        if row["pins"][target] not in trace(p["identity"]):
                            raise ValueError("Open foil bond "+p["identity"])
    for rec in f["legs"].values():
        if rec["damper"] not in dampers:
            raise ValueError("Strut has no independent damping")
    for bundle in f["looms"]["servos"].values():
        cable = bundle["position"]
        ribbon(cable)
        for i,axis in enumerate(bundle["connections"]):
            rec = {**f["arms"],**f["legs"]}[axis["axis"]]
            for j,p in enumerate(rec["feedback"]):
                expected = {cable["pins"][4*i+j]}
                if axis["axis"].startswith("A") and j!=1:
                    expected = set(cable["pins"][j::4])
                if trace(p)&set(cable["pins"])!=expected:
                    raise ValueError("Crossed position loom "+p)
            for p,dst in zip(rec["winding"],axis["winding"],strict=True):
                if trace(p)&set(rec["winding"]+axis["winding"])!={p,dst}:
                    raise ValueError("Bad winding pair "+p)
    roles = Counter(n.get("part_role") for n in nodes.values() if ".feedback." in n["identity"])
    lower = {"lower": inspect_lower(doc)} if "lower" in f["looms"] else {}
    original_ribbons = len(f["looms"]["bridges"]) + len(f["looms"]["servos"])
    return dict(webs=roles["metering-web"],bridges=bridge_count,foils=roles["bonded-strain-gauge"],
                guides=roles["landing-guide-bushing"],dampers=len(f["legs"]),motors=len(f["arms"])+len(f["legs"]),
                ribbons=original_ribbons,conductors=sum("conductor" in e for e in edges.values()
                         if ".feedback." in e["identity"]),positions=len(list(interfaces())),
                orders={tag:location(bay) for tag,bay in orders().items()}, **lower)


def export(doc,directory):
    out = Path(directory)
    out.mkdir(exist_ok=True,parents=True)
    info = inspect(doc)
    with (out/"harness.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("station","signal","from","to","termination"))
        writer.writerows(schedule(doc["feedback"]))
    (out/"inspection.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
    return info

