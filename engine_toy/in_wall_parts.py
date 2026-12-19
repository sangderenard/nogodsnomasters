"""Recessed electrical boxes, device mounts and NM-B wiring for Machine Sim."""
import numpy as np

import connector_bin as cbin
from cable_bake import smooth
from light_table_parts import _machine, _port
from light_table_scene import Placement, compose, port_landing
from modular_assembly import AssembledMachine
from room_parts import _box

BOX_WIDTH, BOX_HEIGHT, BOX_DEPTH = .056, .094, .066
CONDUCTORS = ("line", "neutral", "equipment_ground")
STOCK = {14: (.0044, .00215, "cable-band-white"),
         12: (.0051, .00240, "cable-band-yellow")}


def recessed_box(*, cover="duplex", entries=("top", "bottom"), stud_side=1):
    """A single-gang stud box. Origin is the finished wall plane at the opening."""
    if cover not in (None, "blank", "duplex", "gfci") or stud_side not in (-1, 1):
        raise ValueError("Invalid box cover or stud side")
    if len(set(entries)) != len(entries) or set(entries) - {"top", "bottom"}:
        raise ValueError("Box entries must be distinct top or bottom clamps")
    m = _machine("recessed-box", "Blue single-gang wall box", "Recessed box with NM cable clamps and device seat.")
    w, h, d = BOX_WIDTH/2, BOX_HEIGHT/2, BOX_DEPTH
    t, opening = .0024, .007
    plastic = "box-blue-pvc"

    def slab(name, low, high, material=plastic, **attributes):
        part = _box(f"{m.identity}.{name}", low, high, material, **attributes)
        m.parts.append(part)
        return part

    back = slab("back", (-w,-h,-d), (w,h,-d+t), role="junction-box",
                box={"kind": "single-gang", "mount": "stud-side", "cover": cover})
    _port(back, "seat", "wall-box", (0,0,0), (0,0,1), w, role="finished-wall-seat")
    for s in (-1, 1):
        lo, hi = sorted((s*w, s*(w-t)))
        slab(f"side_{s}", (lo,-h,-d+t), (hi,h,0))
        side = "top" if s == 1 else "bottom"
        a, b = sorted((s*h, s*(h-t)))
        spans = ((-w,-opening),(opening,w)) if side in entries else ((-w,w),)
        for i, (x0,x1) in enumerate(spans):
            slab(f"{side}_{i}", (x0,a,-d+t), (x1,b,0))
        if side in entries:
            clamp = slab(f"clamp_{side}", (-opening,a,-d+t), (opening,b,-.048), role="cable-clamp")
            _port(clamp, "nm", "nm-b-jacket", (0,s*h,-.042), (0,s,0), opening,
                  role=f"nm-entry-{side}")
    a,b = sorted((stud_side*w, stud_side*(w+.015)))
    for sign in (-1, 1):
        y = sign*(h-.011)
        slab(f"nail_ear_{sign}", (a,y-.007,-.051), (b,y+.007,-.040))
    if cover == "blank":
        slab("blank", (-.035,-.058,.001), (.035,.058,.006), "ivory-nylon", role="box-cover")
    if cover in ("duplex","gfci"):
        for side in (-1, 1):
            m.parts += cbin.nema_receptacle(f"{m.identity}.socket_{side}", (0,side*.020,.002),
                                            (0,0,1), (1,0,0), amps=15)
        for side in (-1, 1):
            x0, x1 = sorted((side*.023, side*.035))
            y0, y1 = sorted((side*.040, side*.058))
            slab(f"plate_side_{side}", (x0,-.040,0), (x1,.040,.004), "ivory-nylon")
            slab(f"plate_end_{side}", (-.035,y0,0), (.035,y1,.004), "ivory-nylon")
        slab("plate_bridge", (-.023,-.003,0), (.023,.003,.004), "ivory-nylon")
        if cover=="gfci":
            for label,dx,colour in (("test",-.011,"black-nylon"),("reset",.011,"cable-band-red")):
                slab(label,(dx-.009,-.003,.004),(dx+.009,.003,.009),colour,role="gfci-"+label)
    for i, conductor in enumerate(CONDUCTORS):
        x = (i-1)*.013
        lug = slab(f"terminal_{conductor}", (x-.003,-.006,-.032), (x+.003,.006,-.025),
                   "brass", role="wiring-terminal", circuit=conductor)
        for side in entries:
            s = 1 if side == "top" else -1
            _port(lug, side, "branch-conductor", (x,s*.006,-.028), (0,s,0), .002,
                  role=f"{side}-{conductor}")
    m.document = {"opening_m": [BOX_WIDTH,BOX_HEIGHT], "depth_m": BOX_DEPTH, "entries": list(entries)}
    return m


def nm_b_cable(points, *, awg=12, normal=(0,0,1)):
    """An oval-jacketed two-conductor NM-B run with a bare bond conductor."""
    wide, thin, material = STOCK[awg]
    route = np.asarray(points, float)
    if (route.ndim != 2 or route.shape[1] != 3 or len(route) < 2 or not np.isfinite(route).all()
            or np.any(np.linalg.norm(np.diff(route, axis=0), axis=1) < 1e-8)):
        raise ValueError("An NM-B route needs a finite sequence of distinct waypoints")
    centreline = smooth(route, .006) if len(route) > 2 else route
    m = _machine("nm-b", f"{awg}/2 NM-B with ground", "Flat residential branch-circuit cable.")
    jacket = cbin._tube("nm-b.jacket", centreline, wide, material, sides=20, role="nm-b-jacket",
                        sweep_section_ratio=thin/wide, sweep_section_normal=list(normal),
                        cable={"kind":"NM-B", "awg":awg, "conductors":list(CONDUCTORS)})
    for label, at, away in (("entry", route[0], route[0]-route[1]),
                            ("exit", route[-1], route[-1]-route[-2])):
        _port(jacket, label, "nm-b-jacket", at, away/np.linalg.norm(away), wide, role=f"nm-{label}")
    m.parts.append(jacket)
    return m


def in_wall_branch(*, separation=1.35, awg=12):
    """Two recessed devices in one stud bay. The route lands on their actual entry ports."""
    if separation <= BOX_HEIGHT+.10:
        raise ValueError("The branch needs open space between its two box clamps")
    lower = recessed_box(entries=("top",))
    upper = recessed_box(cover="blank", entries=("bottom",))
    lo = Placement("receptacle", lower, (0,0,0))
    hi = Placement("junction", upper, (0,separation,0))
    h = BOX_HEIGHT/2
    a = np.array((0,h,-.042))
    b = np.array((0,separation-h,-.042))
    span = b[1]-a[1]
    lead, bend, bow = min(.065,.17*span), min(.21,.32*span), min(.076,.25*span)
    route = [a,a+[0,lead,0],(-bow,a[1]+bend,-.042),(-bow,b[1]-bend,-.042),b-[0,lead,0],b]
    wire = nm_b_cable(route, awg=awg)
    at = port_landing(wire, "nm-entry", a)
    terminations = _machine("nm-terminations", "NM-B terminations", "Stripped tails from clamps to device lugs.")
    for side, base_y, sign in (("receptacle",0,1), ("junction",separation,-1)):
        for i, (conductor, material) in enumerate(zip(CONDUCTORS, ("pvc-insulation","cable-band-white","copper"))):
            x = (i-1)*.013
            terminations.parts.append(cbin._tube(f"nm-terminations.{side}_{conductor}",
                [(0,base_y+sign*h,-.042),(x,base_y+sign*.026,-.042),(x,base_y+sign*.006,-.028)],
                .0011 if conductor == "equipment_ground" else .0016, material, sides=12, role="branch-conductor"))
    doc = compose((lo,hi,Placement("cable",wire,at), Placement("tails",terminations,(0,0,0))))
    nodes = {n["identity"]: n for n in doc["nodes"]}
    cable_id = "cable/nm-b.jacket"
    for placement, clamp in (("receptacle","top"), ("junction","bottom")):
        doc["edges"].append({"identity":f"{placement}/nm-clamp", "a":f"{placement}/recessed-box.clamp_{clamp}",
                             "b":cable_id, "constraint":"rigid-distance", "in_view":False})
    for conductor in CONDUCTORS:
        a_id = f"junction/recessed-box.terminal_{conductor}"
        b_id = f"receptacle/recessed-box.terminal_{conductor}"
        doc["edges"].append({"identity":f"branch/{conductor}", "a":a_id, "b":b_id,
                             "constraint":"flexible-cable", "in_view":False, "awg":awg,
                             "circuit_identity":conductor, "transport_domain":"electrical", "jacket":cable_id})
        for side, terminal in (("junction",a_id), ("receptacle",b_id)):
            nodes[f"tails/nm-terminations.{side}_{conductor}"]["terminal"] = terminal
    doc.update(identity="in-wall-branch", label="NM-B receptacle branch", automation=False)
    return AssembledMachine("in-wall-branch", doc["label"], "A recessed box-to-receptacle circuit.", doc)


IN_WALL_PARTS = {
    "recessed-box": recessed_box,
    "recessed-junction": lambda: recessed_box(cover="blank"),
    "nm-b-12-2": lambda: nm_b_cable(((0,0,0), (0,.45,0))),
    "in-wall-branch": in_wall_branch,
}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("in-wall", IN_WALL_PARTS, make=manufacture.SUPPLIER, version="1", lot="vendor-stock-1", batch="0",
                               made_by="", source="purchased")
