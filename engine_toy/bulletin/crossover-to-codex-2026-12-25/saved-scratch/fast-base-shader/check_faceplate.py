"""Fabricates the Phong machine and checks its controls, wiring and faceplate for overlaps.

Run it from an engine_toy folder with PYTHONPATH="C:/dev/Powershell/engine_toy;C:/dev/Powershell/turing".
Prints the machine's controls, its board's panel connectors, traces and servos, and every faceplate part whose box
overlaps the LAMP BOUNCE knob or the SHADER switch, its label or its end marks (the switch's own parts left out).
"""
import collections, dataclasses, sys, time

started = time.time()
import house_compute
mesh, design = house_compute.phong_renderer()
print(f"phong_renderer() built in {time.time()-started:.1f} s: {type(mesh).__name__}, {len(mesh.parts)} parts")

part = mesh.parts[0]
names = [f.name for f in dataclasses.fields(part)] if dataclasses.is_dataclass(part) else [n for n in dir(part) if not n.startswith("_")]
print("part fields:", names)

def box(p):
    for centre, half in (("position", "half_extent_m"), ("position", "half_extents"), ("center", "half"), ("centre", "half"), ("position", "half"), ("origin", "half_extents")):
        if hasattr(p, centre) and hasattr(p, half):
            c, h = getattr(p, centre), getattr(p, half)
            return tuple(c[i]-h[i] for i in range(3)), tuple(c[i]+h[i] for i in range(3))
    raise SystemExit("no box fields on a part: " + ", ".join(names))

knobs = [p for p in mesh.parts if getattr(p, "part_role", None) == "control-knob" or p.attributes.get("control_role")]
controls = [(p.attributes.get("setting"), p.attributes.get("control_role"), len(p.attributes.get("control_positions", ()))) for p in mesh.parts if p.attributes.get("setting")]
print("controls:", len(controls), controls)
roles = collections.Counter(getattr(p, "part_role", None) or p.attributes.get("role") for p in mesh.parts)
servos = collections.Counter(p.identity.split(".servo_")[0].rsplit(".", 1)[-1] for p in mesh.parts if ".servo_" in p.identity)
print("servo parts by control:", dict(servos))

def walk(node, depth=0, seen=None):
    seen = seen if seen is not None else set()
    if id(node) in seen or depth > 6: return
    seen.add(id(node))
    yield node
    if dataclasses.is_dataclass(node) and not isinstance(node, type):
        for f in dataclasses.fields(node): yield from walk(getattr(node, f.name), depth+1, seen)
    elif isinstance(node, (list, tuple)):
        for item in node: yield from walk(item, depth+1, seen)
    elif isinstance(node, dict):
        for item in node.values(): yield from walk(item, depth+1, seen)

connectors, traces = [], []
for node in walk(design):
    kind = type(node).__name__
    if kind == "Connector": connectors.append(node)
    if kind == "Trace": traces.append(node)
panel_connectors = [c for c in connectors if "panel-control" in [str(v) for v in dataclasses.astuple(c)]]
panel_traces = [t for t in traces if any(str(v).startswith("panel.") for v in dataclasses.astuple(t) if isinstance(v, str))]
print("panel-control connectors:", len(panel_connectors), "| panel traces:", len(panel_traces))
print("settings on connectors:", sorted({str(v) for c in panel_connectors for v in dataclasses.astuple(c) if isinstance(v, str)} & {"ev","coverage","softness","aa","bounce","renderer","redraw","lane","shader","layers","marks"}))
print("has marks connector:", any("marks" in [str(v) for v in dataclasses.astuple(c)] for c in panel_connectors),
      "| has marks trace:", any("panel.marks" in [str(v) for v in dataclasses.astuple(t)] for t in panel_traces))

import manufacture
print('product:', manufacture.product_of('phong-renderer'))
# ---- overlap on the faceplate, for each changed control
for key in ('bounce', 'shader'):
    own = [p for p in mesh.parts if any(tag in p.identity for tag in (f"knob_{key}", f"scale_{key}", f"pointer_{key}", f"{key}_label", f"{key}_left", f"{key}_right"))]
    print("the switch's own parts:", len(own), sorted({p.identity.rsplit("_", 1)[0] if p.identity[-1].isdigit() else p.identity for p in own})[:8])
    if not own: raise SystemExit(f"the {key} control has no parts")
    front = max(box(p)[1][2] for p in own)
    lows = [box(p)[0] for p in own]; highs = [box(p)[1] for p in own]
    region = (min(l[0] for l in lows), min(l[1] for l in lows)), (max(h[0] for h in highs), max(h[1] for h in highs))
    print(f"{key}: with its label and end marks spans x {region[0][0]:.4f}..{region[1][0]:.4f}, y {region[0][1]:.4f}..{region[1][1]:.4f}")
    own_ids = {id(p) for p in own}
    hits = collections.Counter()
    for p in mesh.parts:
        if id(p) in own_ids: continue
        low, high = box(p)
        if high[2] < front - .02 or low[2] > front + .02: continue          # not at the front face
        for q in own:
            ql, qh = box(q)
            if low[0] < qh[0] and high[0] > ql[0] and low[1] < qh[1] and high[1] > ql[1] and low[2] < qh[2] + .004 and high[2] > ql[2] - .004:
                hits[(p.identity, getattr(p, "part_role", None) or p.attributes.get("role"))] += 1
                break
    print("faceplate parts overlapping the switch:", len(hits))
    for (identity, role), n in sorted(hits.items())[:30]: print("  ", identity, role)
    # The panel's edge: how far the switch is from the fascia's own outline.
    wide = [p for p in mesh.parts if (box(p)[1][0] - box(p)[0][0]) > .3 and abs(box(p)[1][2] - front) < .02]
    for p in wide[:4]: print("wide front part:", p.identity, "x", round(box(p)[0][0], 4), round(box(p)[1][0], 4), "y", round(box(p)[0][1], 4), round(box(p)[1][1], 4))
