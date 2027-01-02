"""Screws, nuts and washers, in real sizes: one parametric fastener, drawn
two ways.

A fastener is built simple: one drum the size of its head (and its washer),
a stand-in for a distant shot, a live view or a page's region, the way
`bnc_jack` draws a BNC. It carries its declaration, `fastener` (its thread,
head, drive, washer, the seat it sits on and the axis it points out along),
so `detailed_fasteners` can redraw it as the turned part it is for a close
photograph: the head a lathe of its real section, the drive recess, the
washer under it, the thread showing past a nut. The node keeps its identity,
ports and declarations; the details are added as nodes of their own
(`<screw>.washer`, `.drive_<k>`, `.shank`).

Sizes are real ones. THREADS: a thread's major diameter and pitch (Unified
numbered sizes and metric coarse). HEADS: each style's head diameter and
height as multiples of the major diameter, after ASME B18.6.3 (US machine
screws) and ISO 7045/7380/4762 (metric) - proportions, not a vendor's
drawing. One screw scaled across THREADS serves a terminal block (6-32
binding head), a case (6-32 pan), a rack ear (10-32 or M6 in a cup washer)
and an earth stud (1/4-20 with its nut and star washer).
"""

from __future__ import annotations

import copy
import math

from machines import Machine, MachinePart

INCH = 0.0254
#: thread -> (major diameter, pitch), metres
THREADS = {
    "4-40": (0.112 * INCH, INCH / 40), "6-32": (0.138 * INCH, INCH / 32),
    "8-32": (0.164 * INCH, INCH / 32), "10-32": (0.190 * INCH, INCH / 32),
    "12-24": (0.216 * INCH, INCH / 24), "1/4-20": (0.250 * INCH, INCH / 20),
    "3/8-16": (0.375 * INCH, INCH / 16),
    "M2": (0.002, 0.0004), "M3": (0.003, 0.0005), "M4": (0.004, 0.0007),
    "M5": (0.005, 0.0008), "M6": (0.006, 0.001),
    "M48x0.75": (0.048, 0.00075),  # optical accessory register
}
#: head style -> (head diameter, head height) per major diameter
HEADS = {
    "pan": (2.0, 0.70),         # B18.6.3 pan: #10 0.373 x 0.133
    "truss": (2.45, 0.55),      # wide, low dome: what holds a panel without marking it
    "oval": (1.95, 0.30),       # raised countersunk: the dome above the seat (the cone below)
    "binding": (2.0, 0.75),     # tall, flat-topped, undercut: a terminal screw
    "flat": (1.95, 0.0),        # countersunk, flush
    "socket": (1.5, 1.0),       # ISO 4762 socket cap
    "hex-washer": (2.2, 0.55),  # a flange with a hex on it
    "nut": (1.75, 0.85),        # a hex nut (across flats), on its own
    "set": (1.0, 0.0),          # a socket set screw: headless, its hex socket flush in its hole
}
DRIVES = ("phillips", "slot", "combo", "hex-socket", None)
#: washer -> (outer diameter, inner, thickness) per major diameter
WASHERS = {
    "flat": (2.3, 1.1, 0.16),
    "cup": (2.7, 1.1, 0.35),    # a finishing cup washer: a rack screw's, nylon or nickel
    "star": (2.1, 1.08, 0.12),  # external tooth lock washer: it bites through paint to bond
}
STAR_TEETH = 10
#: the drive's recess is drawn as shadow on the head
RECESS = "black_matte_paint"
#: how far a drawn recess stands proud of the head it is on
PROUD = 0.00002


def spec(thread):
    if thread not in THREADS:
        raise ValueError(f"thread {thread!r}: one of {sorted(THREADS)}")
    return THREADS[thread]


def hex_washer_flats(thread):
    """Width across the working flats of the external hex, above its flange."""
    return 1.5 * spec(thread)[0]


def envelope(thread, head, washer=None):
    """(radius, height above its seat) of a fastener's head and washer."""
    d, _ = spec(thread)
    hd, hk = HEADS[head]
    r, k = 0.5 * hd * d, hk * d
    if head in ("flat", "set"):
        k = 0.02 * d
    if washer is not None:
        wo, _wi, wt = WASHERS[washer]
        r, k = max(r, 0.5 * wo * d), k + wt * d
    return r, k


def fastener(identity, seat, axis, *, thread="10-32", head="pan", drive="phillips", washer=None,
             material="nickel-plate", washer_material=None, shank_m=0.0, part_role="fastener",
             mass_kg=None, attributes=None):
    """A screw (or `head` "nut") seated on a face at `seat`, pointing out of
    it along `axis`: its simple part, a drum the size of its head and washer,
    declaring `fastener` for `detailed_fasteners` (its seat is the drum's
    back face, its axis the drum's: both move with the machine). `shank_m`, the thread
    left showing behind the seat (drawn only in detail)."""
    import numpy as np
    if head not in HEADS:
        raise ValueError(f"{identity}: head {head!r}: one of {sorted(HEADS)}")
    if drive not in DRIVES:
        raise ValueError(f"{identity}: drive {drive!r}: one of {DRIVES}")
    if washer is not None and washer not in WASHERS:
        raise ValueError(f"{identity}: washer {washer!r}: one of {sorted(WASHERS)}")
    d, _ = spec(thread)
    n = np.asarray(axis, np.float64)
    n = n / np.linalg.norm(n)
    seat = np.asarray(seat, np.float64)
    r, k = envelope(thread, head, washer)
    centre = seat + n * 0.5 * k
    half = [r, r, r]
    for i in range(3):
        if abs(n[i]) > 0.9:
            half[i] = 0.5 * k
    if mass_kg is None:
        mass_kg = 7800.0 * math.pi * r * r * k * 0.6
    attrs = {"shape": "drum", "drum_axis": n.tolist(), "drum_radius_m": r, "drum_length_m": k,
             "fastener": {"thread": thread, "head": head, "drive": drive, "washer": washer,
                          "washer_material": washer_material or material,
                          "shank_m": float(shank_m)},
             **(attributes or {})}
    return MachinePart(identity, "structural-member", tuple(centre.tolist()), tuple(half),
                       mass_kg=mass_kg, material=material, part_role=part_role, attributes=attrs)


# ---------------------------------------------------------------------
#  DETAIL
# ---------------------------------------------------------------------
def _frame(n):
    import numpy as np
    across = np.array((1.0, 0.0, 0.0)) if abs(n[0]) < 0.9 else np.array((0.0, 1.0, 0.0))
    u = across - n * float(across @ n)
    return u / np.linalg.norm(u)


def head_profile(thread, head):
    """The head's section [(z, r), ...] from its seat (z = 0) up, traced for
    mesh_primitives.lathe_mesh, and the radius of its flat top (where a drive
    is cut), and its top's height."""
    d, _ = spec(thread)
    hd, hk = HEADS[head]
    R, k, s = 0.5 * hd * d, hk * d, 0.5 * d
    if head == "pan":
        return [(0, 0), (0, R), (0.45 * k, R), (0.8 * k, 0.86 * R), (k, 0.62 * R), (k, 0)], 0.6 * R, k
    if head == "truss":
        return [(0, 0), (0, R), (0.18 * k, R), (0.6 * k, 0.8 * R), (0.9 * k, 0.5 * R),
                (k, 0.3 * R), (k, 0)], 0.42 * R, k
    if head == "oval":
        # the cone sinks into its washer or countersink; the dome rises over it
        return [(-0.5 * R, 0), (-0.5 * R, s), (0, R), (0.35 * k, 0.9 * R), (0.75 * k, 0.6 * R),
                (k, 0.3 * R), (k, 0)], 0.4 * R, k
    if head == "binding":
        return [(0, 0), (0, 0.84 * R), (0.18 * k, R), (0.86 * k, R), (k, 0.9 * R), (k, 0)], 0.88 * R, k
    if head == "flat":
        t = 0.02 * d
        return [(-(R - s), 0), (-(R - s), s), (0, R), (t, R), (t, 0)], 0.95 * R, t
    if head == "socket":
        return [(0, 0), (0, R), (0.92 * k, R), (k, 0.92 * R), (k, 0)], 0.6 * R, k
    if head == "set":
        # the screw's end, sunk a hair below the surface it sits in: its thread's crest ring
        t = 0.02 * d
        return [(-0.3 * d, 0), (-0.3 * d, R), (t, R), (t, 0)], 0.95 * R, t
    if head == "hex-washer":
        t = 0.14 * d
        return [(0, 0), (0, R), (t, R), (t, 0)], 0.6 * R, k
    if head == "nut":
        return None, 0.0, k
    raise ValueError(head)


def thread_profile(thread, length):
    """A threaded shank's section from z = 0 back to -length: the crest and
    root rings at its pitch (a lathe draws them as rings, not a helix)."""
    d, p = spec(thread)
    major, minor = 0.5 * d, 0.5 * (d - 1.2269 * p)
    out = [(0.0, minor)]
    z = 0.0
    while z - p > -length:
        out += [(z - 0.25 * p, major), (z - 0.5 * p, major * 0.995), (z - 0.75 * p, minor)]
        z -= p
    out += [(-length + 0.15 * p, minor), (-length, 0.8 * minor), (-length, 0.0)]
    # traced from the seat back: reverse so it reads back -> out -> forward
    return [(z_, r_) for z_, r_ in reversed(out)] + [(0.0, 0.0)]


def _detail_one(node):
    """The nodes that dress one fastener node (and the node itself redrawn)."""
    import numpy as np
    f = node["fastener"]
    thread, head, drive, washer = f["thread"], f["head"], f["drive"], f["washer"]
    d, _p = spec(thread)
    # the drum's axis and centre: placed with the machine (compose turns them)
    n = np.asarray(node["drum_axis"], np.float64)
    n = n / np.linalg.norm(n)
    centre = np.asarray(node["reference_position"], np.float64)
    seat = centre - n * 0.5 * float(node["drum_length_m"])
    u = _frame(n)
    v = np.cross(n, u)
    ident = node["identity"]
    wt = WASHERS[washer][2] * d if washer else 0.0
    base = seat + n * wt                         # where the head seats
    off = float((base - centre) @ n)            # the head's profile, relative to the node's centre
    extra = []

    def lathe(name, at, profile, material, *, segments=32, **kw):
        r = max(abs(q[1]) for q in profile) or 0.001
        return MachinePart(f"{ident}.{name}", "structural-member", tuple(at.tolist()), (r, r, r),
                           mass_kg=0.0002, material=material, part_role="fastener-dress",
                           attributes={"shape": "lathe", "lathe_axis": n.tolist(),
                                       "lathe_u": u.tolist(), "lathe_segments": segments,
                                       "lathe_profile_m": [list(map(float, q)) for q in profile],
                                       **kw})

    def slab(name, at, along, length, width):
        half = np.abs(along) * 0.5 * length + np.abs(np.cross(n, along)) * 0.5 * width \
            + np.abs(n) * 0.00004
        return MachinePart(f"{ident}.{name}", "structural-member", tuple(at.tolist()),
                           tuple(np.maximum(half, 1e-5).tolist()), mass_kg=1e-6, material=RECESS,
                           part_role="fastener-dress")

    profile, top_r, top = head_profile(thread, head)
    if head == "nut":
        af = HEADS["nut"][0] * d
        corner, c = af / math.sqrt(3.0), 0.1 * d
        k = HEADS["nut"][1] * d
        node.update(shape="lathe", lathe_axis=n.tolist(), lathe_u=u.tolist(), lathe_segments=6,
                    lathe_smooth=False, lathe_phase_deg=30.0, lathe_profile_m=[
                        [z + off, r] for z, r in ((0, 0.55 * d), (0, corner - c), (c, corner),
                                                  (k - c, corner), (k, corner - c), (k, 0.55 * d),
                                                  (0, 0.55 * d))])
        # the bolt's thread through it, past its face
        shank = f["shank_m"] or 0.6 * d
        extra.append(lathe("shank", base + n * (k + shank), thread_profile(thread, k + shank),
                           node.get("material", "steel-plate"), segments=20))
    else:
        node.update(shape="lathe", lathe_axis=n.tolist(), lathe_u=u.tolist(), lathe_segments=36,
                    lathe_profile_m=[[z + off, r] for z, r in profile])
        if head == "socket":
            node["lathe_segments"] = 72
            node["lathe_lobes"] = [0.97 * 0.5 * HEADS["socket"][0] * d, 0.0]  # knurl flats
            node["lathe_smooth"] = False
        if head == "hex-washer":
            af = hex_washer_flats(thread)
            corner = af / math.sqrt(3.0)
            t = 0.14 * d
            extra.append(lathe("hex", base, [(t, 0), (t, corner), (top, corner), (top, 0)],
                               node.get("material"), segments=6, lathe_smooth=False,
                               lathe_phase_deg=30.0))
        if f["shank_m"] > 0:
            extra.append(lathe("shank", seat, thread_profile(thread, f["shank_m"]),
                               node.get("material", "steel-plate"), segments=20))
        # the drive, cut in the flat of its top
        face = base + n * (top + PROUD)
        if drive in ("phillips", "combo"):
            arm, w = min(1.05 * d, 2 * top_r), 0.2 * d
            extra += [slab("drive_0", face, u, arm, w), slab("drive_1", face, v, arm, w),
                      lathe("drive_2", face, [(0, 0), (0, 0.24 * d), (PROUD, 0.24 * d), (PROUD, 0)],
                            RECESS, segments=16)]
        if drive in ("slot", "combo"):
            extra.append(slab("drive_slot", face + n * PROUD, u, 2 * top_r, 0.16 * d))
        if drive == "hex-socket":
            af = 0.83 * d
            extra.append(lathe("drive_hex", face, [(0, 0), (0, af / math.sqrt(3.0)),
                                                   (PROUD, af / math.sqrt(3.0)), (PROUD, 0)],
                               RECESS, segments=6, lathe_smooth=False, lathe_phase_deg=30.0))
    if washer:
        wo, wi, wt_ = WASHERS[washer]
        ro, ri, t = 0.5 * wo * d, 0.5 * wi * d, wt_ * d
        material = f.get("washer_material") or node.get("material")
        if washer == "flat":
            prof = [(0, ri), (0, ro), (t, ro), (t, ri), (0, ri)]
            extra.append(lathe("washer", seat, prof, material, segments=36))
        elif washer == "cup":
            # dished: a raised rim round a cone the oval head sinks into
            prof = [(0, ri), (0, ro), (0.35 * t, ro), (t, 0.75 * ro), (t, 0.62 * ro),
                    (0.4 * t, ri + 0.1 * d), (0.4 * t, ri), (0, ri)]
            extra.append(lathe("washer", seat, prof, material, segments=36))
        else:
            prof = [(0, ri), (0, ro), (t, ro), (t, ri), (0, ri)]
            extra.append(lathe("washer", seat, prof, material, segments=2 * STAR_TEETH,
                               lathe_lobes=[0.5 * (ri + ro) + 0.1 * (ro - ri), 0.0],
                               lathe_smooth=False))
    return extra


def detailed_fasteners(doc):
    """`doc` (a machine's graph) with every declared fastener drawn as the
    turned part it is (see the module's note). Idempotent."""
    doc = copy.deepcopy(doc)
    added_nodes, added_edges = [], []
    from light_table_parts import _contact
    for node in doc["nodes"]:
        if not node.get("fastener") or node.get("shape") == "lathe":
            continue
        dress = _detail_one(node)
        if not dress:
            continue
        host = Machine(identity=node["identity"], label="fastener dress", power="self-contained",
                       medium="mechanical", note="")
        host.parts = dress
        host.lines = [_contact(f"{node['identity']}.dress_{k}", dress[0].identity, p.identity)
                      for k, p in enumerate(dress[1:])]
        graph = host.build_graph()
        for added in graph["nodes"]:
            if node.get("placement") is not None:
                added["placement"] = node["placement"]
            added_nodes.append(added)
        added_edges += graph["edges"]
    doc["nodes"] = list(doc["nodes"]) + added_nodes
    doc["edges"] = list(doc.get("edges", [])) + added_edges
    return doc


def detailed(doc):
    """`doc` with every fastener, every BNC, every knob and fader
    (panel_controls) and the mains inlet and rocker (mains_detail) detailed:
    the close-up's drawing."""
    import lab_instrument as lab
    import led_parts
    import mains_detail
    import panel_controls
    import cooling_parts
    return cooling_parts.detailed_cooling(led_parts.detailed_lights(mains_detail.detailed_mains(
        panel_controls.detailed_controls(detailed_fasteners(lab.detailed_bnc(doc))))))


def with_detail(machine):
    """`machine` drawn in detail (`detailed`)."""
    from modular_assembly import AssembledMachine
    return AssembledMachine(machine.identity, machine.label, machine.note,
                            detailed(machine.build_graph()))
