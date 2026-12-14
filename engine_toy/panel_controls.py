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

Behind the panel (PANEL_T, a rack panel's 3 mm) the detail draws what a
machine reference sees with the case off: each knob's pot body (a 9 mm pot's
steel cover on its black base, its three pins and two frame legs out of the
back, its anti-rotation tab in the panel; a 16 mm pot's crimped can on its
base with three solder lugs down), each fader's body (its steel channel
frame and black resin base the length of the travel and its end stops, five
pins out of the back, and the two black M3 screws through the panel into
its ends, either end of the slot, as a real slide pot is mounted).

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
#: a rack panel's thickness: what lies behind it starts this far in
PANEL_T = 0.003
#: a 9 mm pot's body (half across, half down, depth behind the panel) and
#: how far its centre sits below the shaft; its pins' pitch
POT9_BODY, POT9_DROP, PIN_PITCH = (0.00475, 0.0053, 0.0052), 0.0008, 0.0025
#: a 16 mm pot's can (radius, depth) and its base's thickness
POT16_CAN, POT16_BASE = (0.008, 0.0072), 0.0013
#: a slide pot's body beyond its travel at each end, its half width, depth;
#: its mounting screws' distance beyond the travel's end
FADER_BODY_END, FADER_BODY_HALF_W, FADER_BODY_DEPTH, FADER_SCREW_BEYOND = 0.0088, 0.0045, 0.0074, 0.0062
#: a D-shaft's flat: how far from the axis (6 mm shaft, 4.5 mm across the flat)
D_FLAT = 0.0015
SHAFT_BASE = 0.0052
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


def panel_frame(n):
    """(down, side) in a panel whose outward normal is `n`: down is the
    world's -y laid in the panel's plane, side completes the frame."""
    import numpy as np
    n = np.asarray(n, np.float64)
    n = n / np.linalg.norm(n)
    up = np.array((0.0, 1.0, 0.0))
    if abs(float(up @ n)) > 0.9:
        up = np.array((0.0, 0.0, -1.0))
    up = up - n * float(up @ n)
    down = -up / np.linalg.norm(up)
    return down, np.cross(n, down)


def pins(ident, at, n, across, count, *, pitch=PIN_PITCH, length=0.0035, half=(0.0004, 0.00015),
         material="nickel-plate"):
    """`count` pins in a row along `across`, centred on `at` (a face behind
    the panel), standing `length` straight back from it (along -n)."""
    import numpy as np
    out = []
    for k in range(count):
        c = at + across * (k - 0.5 * (count - 1)) * pitch - n * 0.5 * length
        out.append(_box(f"{ident}_{k}", c, [across, np.cross(n, across), n],
                        (half[0], half[1], 0.5 * length), material, role="interior"))
    return out


def _pot_body(ident, face, n, family):
    """The pot behind the panel (see the module's note)."""
    down, side = panel_frame(n)
    back = face - n * PANEL_T
    parts = [_box(f"{ident}.pot_antirotation", face - n * 0.0005 - down * 0.0045, [side, down, n],
                  (0.0006, 0.0003, 0.0008), "steel-plate", role="interior")]
    if family == "16mm":
        r, d = POT16_CAN
        parts.append(_lathe(f"{ident}.pot_can", back - n * d, n, side,
                            [(0, 0), (0, r - 0.0004), (0.0004, r), (d - 0.0006, r), (d, r - 0.0003), (d, 0)],
                            "nickel-plate", segments=40, role="interior"))
        parts.append(_lathe(f"{ident}.pot_base", back - n * (d + POT16_BASE), n, side,
                            [(0, 0), (0, r - 0.0002), (POT16_BASE, r - 0.0002), (POT16_BASE, 0)],
                            "black_matte_paint", segments=40, role="interior"))
        for k in range(3):
            parts.append(_box(f"{ident}.pot_lug_{k}", back - n * (d + 0.5 * POT16_BASE)
                              + side * (k - 1) * 0.005 + down * (r + 0.0018),
                              [side, down, n], (0.0012, 0.0024, 0.00015), "nickel-plate", role="interior"))
        return parts
    hw, hh, d = POT9_BODY
    centre = back + down * POT9_DROP
    parts.append(_box(f"{ident}.pot_cover", centre - n * 0.5 * (d - 0.0012), [side, down, n],
                      (hw, hh, 0.5 * (d - 0.0012)), "steel-plate", role="interior"))
    parts.append(_box(f"{ident}.pot_base", centre - n * (d - 0.0006), [side, down, n],
                      (hw - 0.0002, hh - 0.0002, 0.0006), "black_matte_paint", role="interior"))
    rear = centre - n * d
    parts += pins(f"{ident}.pot_pin", rear + down * (hh - 0.0015), n, side, 3)
    for k, sgn in enumerate((-1, 1)):
        parts.append(_box(f"{ident}.pot_leg_{k}", rear + side * sgn * (hw - 0.0003) - down * 0.0015
                          - n * 0.002, [side, down, n], (0.00015, 0.0010, 0.002), "steel-plate",
                          role="interior"))
    return parts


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


def knob_frame(doc, node):
    """Panel landing, outward axis and the key's orientation for a placed pot."""
    import numpy as np

    n,u = _frame(node["drum_axis"])
    face = np.asarray(node["reference_position"],np.float64) - n * float(node["drum_length_m"])*.5
    along,pointer = _pointer_direction(doc,node)
    return face,n,u if along is None else along,pointer


def pot_shaft(identity, face, axis, key_axis, height, diameter, kind):
    """The exposed end of the existing panel pot."""
    top = height-.003
    radius = diameter*.5
    options = ({"lathe_flat_m":D_FLAT} if kind == "D" else
               {"lathe_lobes":[radius-.00025,0.],"lathe_smooth":False})
    return _lathe(identity,face,axis,key_axis,
                  [(SHAFT_BASE,0.),(SHAFT_BASE,radius),(top-.0003,radius),
                   (top,radius-.0003),(top,0.)],"steel-plate",segments=36 if kind == "knurl18" else 32,**options)


def _knob_dress(doc, node):
    import numpy as np
    face,n,u,pointer = knob_frame(doc,node)
    R, H = float(node["drum_radius_m"]), float(node["drum_length_m"])
    centre = np.asarray(node["reference_position"], np.float64)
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
    # the flat faces the set screw: the knob's -v side, its frame's u turned
    flat_u = -v
    parts.append(pot_shaft(f"{ident}.pot_shaft",face,n,flat_u,H,shaft_d,kind))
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
    # ---- behind the panel: the pot's body
    parts += _pot_body(ident, face, n, "16mm" if node.get("pot", DEFAULT_POT).startswith("16mm") else "9mm")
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
    slot = next((s for s in doc["nodes"] if s["identity"] == f"{host}.fader_slot_{name}"), None)
    face = (float(slot["reference_position"][2]) - float(slot["body_half_extent_m"][2]) if slot is not None
            else None)
    if stem is not None:
        # the pot's tab: a stamped blade, thin across the slot, from inside
        # the pot's body behind the panel up into the cap
        sc = np.asarray(stem["reference_position"], np.float64)
        sh = stem["body_half_extent_m"]
        if face is None:
            face = sc[2] - sh[2]
        bottom = face - PANEL_T - 0.0025
        top = c[2] - hz + 0.002
        stem.update(material="nickel-plate", reference_position=[sc[0], sc[1], 0.5 * (bottom + top)],
                    body_half_extent_m=[0.00025, 0.0021, 0.5 * (top - bottom)])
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
    if slot is not None:
        parts += _fader_body(ident, np.asarray(slot["reference_position"], np.float64), face, axis, across, n,
                             float(node.get("control_travel_m", 0.06)))
    return parts


def _fader_body(ident, slot_c, face, axis, across, n, travel):
    """The slide pot behind the panel and its two mounting screws (see the
    module's note)."""
    import numpy as np
    centre = np.array((slot_c[0], slot_c[1], face)) - n * PANEL_T
    half_l = 0.5 * travel + FADER_BODY_END
    d = FADER_BODY_DEPTH
    parts = [_box(f"{ident}.pot_frame", centre - n * 0.5 * (d - 0.0016), [across, axis, n],
                  (FADER_BODY_HALF_W, half_l, 0.5 * (d - 0.0016)), "steel-plate", role="interior"),
             _box(f"{ident}.pot_base", centre - n * (d - 0.0008), [across, axis, n],
                  (FADER_BODY_HALF_W - 0.0003, half_l - 0.0004, 0.0008), "black_matte_paint", role="interior")]
    rear = centre - n * d
    # three pins at the bottom end (the track's two ends and its wiper's
    # collector), two at the top (a second track's, a dual-gang's ganged pair)
    parts += pins(f"{ident}.pot_pin_low", rear - axis * (half_l - 0.0025), n, across, 3)
    parts += pins(f"{ident}.pot_pin_high", rear + axis * (half_l - 0.0025), n, across, 2)
    for k, sgn in enumerate((-1, 1)):
        parts.append(fasteners.fastener(
            f"{ident}.mount_screw_{k}", np.array((slot_c[0], slot_c[1], face)) + axis * sgn
            * (0.5 * travel + FADER_SCREW_BEYOND), n, thread="M3", head="pan", drive="phillips",
            material="blackened_steel", part_role="control-dress", shank_m=PANEL_T + 0.003))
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
