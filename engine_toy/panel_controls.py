"""Knobs on real pots, fader caps on real tabs: the controls drawn in detail.

A knob is built simple (lab_instrument.knob: a drum, its scale ring and its
pointer). It declares the potentiometer it sits on, `pot` (POTS), and its
style, `knob_style` (KNOB_STYLES); `detailed_controls` redraws it as the
turned knob on that pot for a close photograph, its identity, ports and
declarations unchanged (as lab_instrument.detailed_bnc does a BNC):

  the pot     its threaded bushing through the panel (M7 x 0.75, the 9 mm
              pot's), its hex nut and washer, and its shaft: a 6 mm D-shaft
              (one flat) or a 6 mm 18-tooth knurled shaft
  the knob    its body keyed to the shaft (a D-bore, or splines), a skirt
              counterbored over the nut, a knurled grip, a chamfered top
              with the pointer inlaid across it and a white line down the
              skirt; on a D-shaft, the set screw in its boss in the skirt (a
              socket set screw, fasteners' "set"), the side the flat faces

A fader (lab_instrument.fader) declares its `fader_pot`; in detail its stem
is the pot's stamped steel tab up through the slot, its cap a moulded body
with ribs across its top and a slot underneath that grips the tab.

Everything is placed from the posed parts (the pointer's direction is the
knob's angle), so a knob or fader posed with rack_control_pose and then
detailed shows its pose.
"""
from __future__ import annotations

import copy
import math

import fasteners
from machines import Machine, MachinePart

#: pot -> (shaft diameter, shaft kind, bushing thread diameter, nut across
#: flats, nut thickness, set screw thread or None)
POTS = {
    "9mm-6D": (0.006, "D", 0.007, 0.010, 0.002, "M3"),
    "9mm-6K18": (0.006, "knurl18", 0.007, 0.010, 0.002, None),
    "16mm-6D": (0.006, "D", 0.007, 0.010, 0.002, "M3"),
}
DEFAULT_POT = "9mm-6D"
#: a D-shaft's flat: how far from the axis (6 mm shaft, 4.5 mm across the flat)
D_FLAT = 0.0015
KNOB_STYLES = ("skirted", "fluted")
GRIP_TEETH = 36
FLUTES = 12


def _frame(n):
    import numpy as np
    n = np.asarray(n, np.float64)
    n = n / np.linalg.norm(n)
    across = np.array((1.0, 0.0, 0.0)) if abs(n[0]) < 0.9 else np.array((0.0, 1.0, 0.0))
    u = across - n * float(across @ n)
    return n, u / np.linalg.norm(u)


def _lathe(ident, at, n, u, profile, material, *, segments=40, role="control-dress", **kw):
    r = max(q[1] for q in profile) or 0.001
    return MachinePart(ident, "structural-member", tuple(at.tolist()), (r, r, r), mass_kg=0.0005,
                       material=material, part_role=role,
                       attributes={"shape": "lathe", "lathe_axis": n.tolist(), "lathe_u": u.tolist(),
                                   "lathe_segments": segments,
                                   "lathe_profile_m": [[float(z), float(r_)] for z, r_ in profile], **kw})


def _box(ident, centre, axes, half, material, role="control-dress"):
    return MachinePart(ident, "structural-member", tuple(centre.tolist()), tuple(half), mass_kg=0.0001,
                       material=material, part_role=role,
                       attributes={"box_axes": [list(map(float, a)) for a in axes]})


def _pointer_direction(doc, knob):
    """The unit vector, in the panel's plane, the knob points (its pointer's
    long axis, from the knob's centre out)."""
    import numpy as np
    pid = knob["identity"].replace(".knob_", ".pointer_")
    pointer = next((n for n in doc["nodes"] if n["identity"] == pid), None)
    centre = np.asarray(knob["reference_position"], np.float64)
    if pointer is None:
        return None, None
    along = np.asarray(pointer["box_axes"][1], np.float64)
    out = np.asarray(pointer["reference_position"], np.float64) - centre
    if float(out @ along) < 0.0:
        along = -along
    return along / np.linalg.norm(along), pointer


def _knob_dress(doc, node):
    import numpy as np
    n, _u = _frame(node["drum_axis"])
    R, H = float(node["drum_radius_m"]), float(node["drum_length_m"])
    centre = np.asarray(node["reference_position"], np.float64)
    face = centre - n * 0.5 * H
    along, pointer = _pointer_direction(doc, node)
    if along is None:
        along = _u
    u = along                                   # the knob's frame turns with it: u is its pointer
    v = np.cross(n, u)
    shaft_d, kind, bush_d, nut_af, nut_t, set_thread = POTS[node.get("pot", DEFAULT_POT)]
    style = node.get("knob_style", "skirted")
    ident = node["identity"]
    gap = 0.0006                                # the knob's skirt clears the panel
    sr = 0.5 * shaft_d
    parts = []
    # ---- the pot: bushing, washer, nut, shaft (all under the knob)
    bush_r = 0.5 * bush_d
    parts.append(_lathe(f"{ident}.pot_bushing", face, n, u,
                        [(0, 0), (0, bush_r), (0.0048, bush_r), (0.0052, bush_r - 0.0003), (0.0052, sr + 0.0002),
                         (0.002, sr + 0.0002), (0.002, 0)], "nickel-plate", segments=28))
    parts.append(_lathe(f"{ident}.pot_washer", face, n, u,
                        [(0, bush_r + 0.0002), (0, 0.0058), (0.0005, 0.0058), (0.0005, bush_r + 0.0002),
                         (0, bush_r + 0.0002)], "nickel-plate", segments=28))
    corner, c = nut_af / math.sqrt(3.0), 0.0004
    parts.append(_lathe(f"{ident}.pot_nut", face + n * 0.0005, n, u,
                        [(0, bush_r), (0, corner - c), (c, corner), (nut_t - c, corner), (nut_t, corner - c),
                         (nut_t, bush_r), (0, bush_r)], "nickel-plate", segments=6, lathe_smooth=False,
                        lathe_phase_deg=30.0))
    shaft_top = H - 0.003
    shaft_kw = ({"lathe_flat_m": D_FLAT} if kind == "D" else
                {"lathe_lobes": [sr - 0.00025, 0.0], "lathe_smooth": False})
    # the flat faces the set screw: the knob's -v side, its frame's u turned
    flat_u = -v
    parts.append(_lathe(f"{ident}.pot_shaft", face, n, flat_u,
                        [(0.0052, 0), (0.0052, sr), (shaft_top - 0.0003, sr), (shaft_top, sr - 0.0003),
                         (shaft_top, 0)], "steel-plate",
                        segments=36 if kind == "knurl18" else 32, **shaft_kw))
    # ---- the knob: its body (the node itself), keyed bore, skirt, grip
    cb_r, cb_h = corner + 0.0004, nut_t + 0.0012          # the counterbore over the nut
    bore_top = shaft_top + 0.0001
    if style == "skirted":
        skirt_h, body_r = 0.0032, R - 0.0012
        profile = [(bore_top, 0), (bore_top, sr), (cb_h + gap, sr), (cb_h + gap, cb_r), (gap, cb_r),
                   (gap, R), (gap + skirt_h - 0.0004, R), (gap + skirt_h, R - 0.0004),
                   (gap + skirt_h, body_r), (H - 0.0009, body_r), (H, body_r - 0.0009),
                   (H, 0)]
        grip = _lathe(f"{ident}.grip", face, n, u,
                      [(gap + skirt_h + 0.0006, body_r - 0.0002), (gap + skirt_h + 0.0006, body_r + 0.00035),
                       (H - 0.0016, body_r + 0.00035), (H - 0.0016, body_r - 0.0002),
                       (gap + skirt_h + 0.0006, body_r - 0.0002)],
                      node.get("material", "aluminium"), segments=2 * GRIP_TEETH,
                      lathe_lobes=[body_r, 0.0], lathe_smooth=False)
        parts.append(grip)
    else:                                       # fluted: one body, flutes the whole height
        body_r = R - 0.0012
        profile = [(bore_top, 0), (bore_top, sr), (cb_h + gap, sr), (cb_h + gap, cb_r), (gap, cb_r),
                   (gap, R), (H - 0.0012, R - 0.0004), (H, R - 0.0016), (H, 0)]
        node["lathe_lobes"] = [R - 0.0012, 0.0]
        node["lathe_smooth"] = False
    off = float((face - centre) @ n)
    node.update(shape="lathe", lathe_axis=n.tolist(), lathe_u=flat_u.tolist(),
                lathe_segments=2 * FLUTES * 3 if style == "fluted" else 48,
                lathe_profile_m=[[z + off, r] for z, r in profile])
    # the pointer, inlaid on the top: moved to the knob's real top
    if pointer is not None:
        top = H + 0.00015
        rt = body_r - 0.0012 if style == "skirted" else R - 0.002   # the flat of the top
        pointer["reference_position"] = (face + n * top + u * 0.55 * rt).tolist()
        pointer["body_half_extent_m"] = [0.0005, 0.42 * rt, 0.00015]
    # the white line down the skirt, under the pointer
    if style == "skirted":
        parts.append(_box(f"{ident}.skirt_line", face + n * (gap + 0.5 * skirt_h) + u * (R + 0.00005),
                          [v, n, u], (0.00045, 0.5 * skirt_h - 0.0004, 0.00006), "white-enamel"))
    # ---- the set screw, through the skirt onto the shaft's flat
    if kind == "D" and set_thread:
        boss_r = 0.5 * fasteners.THREADS[set_thread][0] + 0.0006
        z = gap + 0.45 * skirt_h if style == "skirted" else 0.4 * H
        base, top = body_r - 0.0002, R + 0.0005
        parts.append(_lathe(f"{ident}.set_boss", face + n * z + flat_u * base, flat_u, n,
                            [(0, 0), (0, boss_r), (top - base - 0.0003, boss_r),
                             (top - base, boss_r - 0.0003), (top - base, 0)],
                            node.get("material", "aluminium"), segments=24))
        screw = fasteners.fastener(f"{ident}.set_screw", face + n * z + flat_u * top, flat_u,
                                   thread=set_thread, head="set", drive="hex-socket",
                                   material="blackened_steel", part_role="control-dress")
        parts.append(screw)
    return parts


def _fader_dress(doc, node):
    import numpy as np
    ident = node["identity"]
    name = ident.rsplit(".fader_", 1)[1]
    host = ident.rsplit(".fader_", 1)[0]
    stem = next((s for s in doc["nodes"] if s["identity"] == f"{host}.fader_stem_{name}"), None)
    c = np.asarray(node["reference_position"], np.float64)
    hx, hy, hz = node["body_half_extent_m"]
    axis = np.asarray(node.get("control_axis", [0, 1, 0]), np.float64)
    n = np.array((0.0, 0.0, 1.0))
    across = np.cross(axis, n)
    parts = []
    if stem is not None:
        # the pot's tab: a stamped blade, thin across the slot, up into the cap
        sc = np.asarray(stem["reference_position"], np.float64)
        sh = stem["body_half_extent_m"]
        face = sc[2] - sh[2]
        top = c[2] - hz + 0.002
        stem.update(material="nickel-plate", reference_position=[sc[0], sc[1], 0.5 * (face + top)],
                    body_half_extent_m=[0.00025, 0.0021, 0.5 * (top - face)])
        stem.pop("shape", None)
    # the cap: its body (the node) a little narrower, ribs across its top, a
    # skirt flare at its foot, the slot underneath gripping the tab
    ribs = 5
    for k in range(ribs):
        y = (k - 0.5 * (ribs - 1)) * (2 * hy / (ribs + 0.5))
        parts.append(_box(f"{ident}.rib_{k}", c + axis * y + n * (hz + 0.00035),
                          [across, axis, n], (hx - 0.0004, 0.00045, 0.00035), node.get("material", "aluminium")))
    parts.append(_box(f"{ident}.foot", c - n * (hz - 0.0004), [across, axis, n],
                      (hx + 0.0004, hy + 0.0004, 0.0004), node.get("material", "aluminium")))
    parts.append(_box(f"{ident}.tab_slot", c - n * (hz + 0.00002), [across, axis, n],
                      (0.0004, 0.0024, 0.00002), "black_matte_paint"))
    # the index line sits on the ribs
    index = next((s for s in doc["nodes"] if s["identity"] == f"{host}.fader_index_{name}"), None)
    if index is not None:
        p = np.asarray(index["reference_position"], np.float64)
        index["reference_position"] = [p[0], p[1], c[2] + hz + 0.00075]
    return parts


def detailed_controls(doc):
    """`doc` (a machine's graph) with every knob drawn on its pot and every
    fader cap on its tab (see the module's note). Idempotent."""
    from light_table_parts import _contact
    doc = copy.deepcopy(doc)
    added_nodes, added_edges = [], []
    for node in list(doc["nodes"]):
        role = node.get("part_role")
        if node.get("shape") == "lathe" or node.get("control_detailed"):
            continue
        if role == "control-knob" and node.get("shape") == "drum":
            dress = _knob_dress(doc, node)
        elif role == "control-fader":
            dress = _fader_dress(doc, node)
        else:
            continue
        node["control_detailed"] = True
        dress = [p for p in dress if p is not None]
        if not dress:
            continue
        host = Machine(identity=node["identity"], label="control dress", power="self-contained",
                       medium="mechanical", note="")
        host.parts = dress
        host.lines = [_contact(f"{node['identity']}.dress_{k}", dress[0].identity, p.identity)
                      for k, p in enumerate(dress[1:])]
        graph = fasteners.detailed_fasteners(host.build_graph())
        for added in graph["nodes"]:
            if node.get("placement") is not None:
                added["placement"] = node["placement"]
            added_nodes.append(added)
        added_edges += graph["edges"]
    doc["nodes"] = list(doc["nodes"]) + added_nodes
    doc["edges"] = list(doc.get("edges", [])) + added_edges
    return doc
