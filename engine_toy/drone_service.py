"""Open the survey drone on the diagnostic level's existing disassembly table."""
from copy import deepcopy
from pathlib import Path
import json
import numpy as np
from card_diagnostic_bench import disassembly_table,probe_targets
from light_table_scene import Placement,compose
from modular_assembly import AssembledMachine
from drone_thruster_pack import _turn
from vehicle_mesh import _node_solid_geometry


def open_station(instrument,carousel):
    """A docked body, removed hatch and actual soldered flight card. Keep all remating data."""
    source = instrument.document
    if not source["dock_connected"] or source["cargo_cars"] or not probe_targets(source):
        raise ValueError("Use fixture(service=True) directly on the short stand")
    deck = disassembly_table()
    top, = (p for p in deck.machine.parts if p.identity=="utility-bench.top")
    at = np.asarray(deck.at_m)+top.position
    at[1] += top.half_extent_m[1]
    hw,_,hd = top.half_extent_m
    groups = {"body":[],"card":[],"cover":[]}
    owners = {}
    board, = (p for p in source["nodes"] if p["identity"].endswith(".flight_card"))
    for p in source["nodes"]:
        name = p["identity"]
        key = "body"
        if name==board["identity"] or name.startswith(board["identity"]+"."):
            key = "card"
        if name.endswith((".service_hatch",".service_hatch_latch",".service_hatch_handle")):
            key = "cover"
        owners[name] = key
        groups[key].append(p)
    separate,parts = [],{}
    for key,group in groups.items():
        records = deepcopy(source) if key=="body" else dict(schema=source["schema"],machine=True)
        records.update(identity=key,label=key,nodes=deepcopy(group),edges=[])
        parts[key] = records
    for e in source["edges"]:
        a,b = owners[e["a"]],owners[e["b"]]
        if a!=b:
            separate.append(e)
        else:
            parts[a]["edges"].append(e)
    if any(e.get("constraint")=="electrical" and e.get("circuit_identity")!="drone-bus" for e in separate):
        raise ValueError("Unexpected harness across the service cut")
    parts["carousel"] = deepcopy(carousel)
    # The carousel is an independent Fabricator pickup. It is not fitted in this hull.
    x,y,_ = np.eye(3)
    layout = {"body":(-.245,0.,_turn(y,-90.)),"card":(.500,.211,_turn(x,90.)),
              "cover":(.295,.204,_turn(x,90.)),"carousel":(.437,-.090,np.eye(3))}
    put = []
    limits = {}
    for key,(u,v,rotation) in layout.items():
        doc = parts[key]
        lo,hi = [],[]
        for n in doc["nodes"]:
            if n.get("in_view",True) and n["kind"]!="print":
                vertices = _node_solid_geometry(n)[0]@rotation.T
                if len(vertices):
                    lo.append(vertices.min(0))
                    hi.append(vertices.max(0))
        low,high = np.min(lo,axis=0),np.max(hi,axis=0)
        shift = np.array([u,0.,v])-.5*(low+high)
        shift[1] = -low[1]
        left,right = (low+shift)[[0,2]],(high+shift)[[0,2]]
        if np.any(left<[-hw,-hd]) or np.any(right>[hw,hd]):
            raise ValueError(f"{key} extends off worktop: {left} {right}")
        for name,(a,b) in limits.items():
            if (left<b).all() and (right>a).all():
                raise ValueError(f"{key} overlaps {name}: {left} {right}, {a} {b}")
        limits[key] = left,right
        put.append(Placement(key,AssembledMachine(doc["identity"],doc["label"],"",doc),
                             tuple(at+shift),tuple(map(tuple,rotation))))
    doc = compose(put)
    doc.update(identity="survey-service",label="Drone service workpieces",
               service_disconnects=separate)
    if len(probe_targets(doc))!=len(probe_targets(source)):
        raise ValueError("Service placement lost contacts")
    return doc


def save(instrument,carousel_path,out):
    carousel = json.loads(Path(carousel_path).read_text(encoding="utf-8"))
    doc = open_station(instrument,carousel)
    Path(out).write_text(json.dumps(doc,separators=(",",":")),encoding="utf-8")
    return doc

