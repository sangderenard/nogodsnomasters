"""Ducting: standard round flex duct, collars, an inline duct fan, a duct port with a backdraft flap.

SIZES are the nominal round duct sizes (the inside of the collar a duct slips over and clamps on). 4" is the
dryer-vent size: the fume extractor's collar, its flex duct, the inline fan's collars and the ceiling port.

flex_duct      aluminium foil flex duct along a path: its wall, the spiral wire showing as rings, a worm-drive
               clamp over the collar at each end it meets.
inline_fan     a mixed-flow inline duct fan: a round body between two collars, a mounting bracket, its cord
               and a speed controller on the cord. Declares `duct_fan` (size, flow, the duct it is in).
duct_port      a wall or ceiling port: a flanged plate, its collar, four screws, a gravity backdraft flap
               (articulated: it swings open on the flow).
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin

INCH = 0.0254
#: nominal round duct sizes: name -> collar outside diameter (m)
SIZES = {'2"': 2 * INCH, '3"': 3 * INCH, '4"': 4 * INCH, '5"': 5 * INCH, '6"': 6 * INCH, '8"': 8 * INCH}
#: flex duct: the wall's thickness and the wire's pitch
FLEX_WALL, FLEX_PITCH = 0.0015, 0.025
#: inline fans by size: (body diameter, body length, flow m3/s at free air, watts)
INLINE_FANS = {'4"': (0.170, 0.230, 0.0896, 18.0), '6"': (0.230, 0.270, 0.190, 40.0)}


def _frame(axis):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    up = np.array([0.0, 1.0, 0.0]) if abs(a[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(up, a)
    u /= np.linalg.norm(u)
    return u, np.cross(a, u), a


def radius(size):
    return 0.5 * SIZES[size]


def fit_vent(m, *, name="vent", size='2"', at=None, label="VENT", from_right=0.062):
    """A sequenced extraction vent on `m`'s back: a small fan in the back panel pulling the machine's own air out
    through a collar a duct slips over, toward the fume extractor's inlet. The fan is a control (`setting`
    vent, a switch: PUT /controls/vent on its REST manifest), so the job turns it on only for the steps that need
    it: a bath left to vent all the time would evaporate. Fit before the machine's RJ45 (its manifest)."""
    import connector_grid
    import cooling_parts
    import print_labels
    (x0, x1, y0, y1), back = connector_grid.back_region(m)
    x, y = at if at is not None else (x1 - from_right, y1 - 0.034)
    fan_size = 0.040 if SIZES[size] < 0.06 else 0.060
    fan = cooling_parts.fan(m.identity, name, (x, y, back + 0.012), (0.0, 0.0, -1.0), fan_size)
    fan[0].attributes.update({"setting": name, "control_role": "switch", "control_label": label,
                              "vent": {"size": size, "sequenced": True,
                                       "note": "on only for the steps that make fumes"}})
    m.parts += fan
    m.parts.append(collar(f"{m.identity}.{name}_collar", (x, y, back), (0.0, 0.0, -1.0), size, length=0.030))
    m.parts[-1].attributes["duct_collar"] = {"size": size, "vent": name, "flow": "out"}
    m.parts.append(print_labels.decal(f"{m.identity}.{name}_label", label, (x, y - radius(size) - 0.007, back - 0.0001),
                                      (-1.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.0024, ink="pad-white"))
    # the vent draws from the work bed, not the electronics bay it sits in: a sealed duct from the fan's inner
    # face forward through the bay's bulkhead, flanged where it opens onto the work area. The bay keeps its own
    # big fan, which cools the boards and the supply in clean air.
    bulk = next((p for p in m.parts if p.identity == f"{m.identity}.bulkhead"), None)
    if bulk is not None:
        z0 = fan[0].position[2] + fan[0].half_extent_m[2]
        z1 = bulk.position[2] + bulk.half_extent_m[2]
        r = 0.5 * fan_size - 0.002
        m.parts.append(cbin._lathe(f"{m.identity}.{name}_duct", (x, y, z0), (0.0, 0.0, 1.0),
                                   [(0.0, r - 0.0006), (0.0, r), (z1 - z0, r), (z1 - z0, r - 0.0006)], "aluminium",
                                   role="vent-duct", vent_duct={"from": "work bed", "to": name, "sealed": True}))
        m.parts.append(cbin._lathe(f"{m.identity}.{name}_bulkhead_flange", (x, y, z1), (0.0, 0.0, 1.0),
                                   [(0.0, r - 0.0006), (0.0, r + 0.006), (0.0012, r + 0.006), (0.0012, r - 0.0006)],
                                   "aluminium", role="vent-duct"))
        fan[0].attributes["vent"]["draws"] = "work bed (ducted through the bulkhead)"
        cooler = next((p for p in m.parts if p.identity == f"{m.identity}.fan"), None)
        if cooler is not None:
            cooler.attributes = dict(cooler.attributes or {})
            cooler.attributes["cools"] = "electronics bay: boards and supply, sealed from the work bed's fumes"
    return fan[0]


def clamp(identity, at, axis, size):
    """A worm-drive hose clamp around a duct over a collar at `at`."""
    r = radius(size) + FLEX_WALL + 0.0006
    u, v, a = _frame(axis)
    band = cbin._lathe(identity, tuple(at), tuple(a), [(-0.0063, r), (0.0063, r), (0.0063, r + 0.0006),
                                                       (-0.0063, r + 0.0006)], "nickel-plate", role="hose-clamp")
    housing = cbin._box(f"{identity}_screw", tuple(np.asarray(at) + v * (r + 0.004)), (0.006, 0.0035, 0.007),
                        np.array([u, v, a]), "nickel-plate", role="hose-clamp")
    return [band, housing]


def collar(identity, at, axis, size, length=0.035, material="aluminium"):
    """A plain collar (a duct slips over it) from `at` along `axis`."""
    r = radius(size)
    return cbin._lathe(identity, tuple(at), tuple(np.asarray(axis, float) / np.linalg.norm(axis)),
                       [(0.0, r), (length, r), (length, r - 0.0008), (0.0, r - 0.0008)], material,
                       role="duct-collar", duct_collar={"size": size})


def flex_duct(identity, points, size='4"', *, clamps=(True, True)):
    """Foil flex duct through `points` (its centreline, ends over collars): its wall and the wire's rings."""
    pts = [np.asarray(p, float) for p in points]
    r = radius(size) + FLEX_WALL
    parts = [cbin._tube(identity, [tuple(p) for p in pts], r, "aluminium", role="duct", sides=28,
                        duct={"size": size, "kind": "flex-foil", "length_m": float(sum(
                            np.linalg.norm(b - a) for a, b in zip(pts, pts[1:])))})]
    k = 0
    for a, b in zip(pts, pts[1:]):                        # the wire, a ring every pitch along each run
        d = b - a
        n = int(np.linalg.norm(d) // FLEX_PITCH)
        for j in range(1, n):
            p = a + d * (j / n)
            parts.append(cbin._lathe(f"{identity}_rib_{k}", tuple(p), tuple(d / np.linalg.norm(d)),
                                     [(-0.0012, r + 0.0010), (0.0012, r + 0.0010)], "aluminium", role="duct-rib"))
            k += 1
    for end, (p, q) in (("a", (pts[0], pts[1])), ("b", (pts[-1], pts[-2]))):
        if clamps[0 if end == "a" else 1]:
            axis = (q - p) / np.linalg.norm(q - p)
            parts += clamp(f"{identity}_clamp_{end}", p + axis * 0.012, axis, size)
    return parts


def inline_fan(identity, at, axis, size='4"', *, speed=0.7, printed_adapter=False):
    """A mixed-flow inline duct fan centred at `at`, blowing along `axis`: its body, its two collars (inlet,
    outlet), the mounting bracket, its cord and speed controller. Returns (parts, inlet point, outlet point)."""
    body_d, body_l, flow, watts = INLINE_FANS[size]
    u, v, a = _frame(axis)
    at = np.asarray(at, float)
    R = 0.5 * body_d
    prof = [(-0.5 * body_l, radius(size) + 0.004), (-0.5 * body_l + 0.030, R), (0.5 * body_l - 0.030, R),
            (0.5 * body_l, radius(size) + 0.004)]
    parts = [cbin._lathe(identity, tuple(at), tuple(a), prof, "black_matte_paint", role="duct-fan",
                         duct_fan={"size": size, "flow_m3_s": flow * speed, "free_air_m3_s": flow, "watts": watts,
                                   "speed": speed})]
    parts.append(cbin._lathe(f"{identity}_seam", tuple(at), tuple(a), [(-0.004, R + 0.0015), (0.004, R + 0.0015)],
                             "black_anodize"))
    inlet = at - a * (0.5 * body_l + 0.030)
    outlet = at + a * (0.5 * body_l + 0.030)
    parts.append(collar(f"{identity}_inlet", at - a * (0.5 * body_l), -a, size, length=0.030))
    parts.append(collar(f"{identity}_outlet", at + a * (0.5 * body_l), a, size, length=0.030))
    # the mounting bracket: a strap round the body and a foot plate
    parts.append(cbin._lathe(f"{identity}_strap", tuple(at), tuple(a), [(-0.012, R + 0.0016), (0.012, R + 0.0016),
                                                                       (0.012, R + 0.0030), (-0.012, R + 0.0030)],
                             "steel-plate", role="bracket"))
    foot = at - v * (R + 0.004)
    if printed_adapter:
        from printed_parts import PARTS

        profile = PARTS["fan-bracket"]
        foot_part = profile.mesh(f"{identity}_foot", tuple(foot))
        foot_part.part_role = "bracket"
        axes = np.array([a, v, -u])
        attrs = foot_part.attributes
        attrs["panel_corners_m"] = (np.asarray(attrs["panel_corners_m"]) @ axes).tolist()
        attrs["panel_holes_m"] = [(np.asarray(loop) @ axes).tolist() for loop in attrs["panel_holes_m"]]
        attrs["keyed_u"], attrs["keyed_axis"] = a.tolist(), v.tolist()
        foot_part.half_extent_m = tuple(np.abs(axes).T @ foot_part.half_extent_m)
        parts.append(foot_part)
    else:
        parts.append(cbin._box(f"{identity}_foot", tuple(foot), (0.040, 0.0015, 0.030), np.array([a, v, u]),
                               "steel-plate", role="bracket"))
    # the cord out of the body and the speed controller on it
    c0 = at + u * R
    c1 = c0 + u * 0.08 - v * 0.05
    parts.append(cbin._tube(f"{identity}_cord", [tuple(c0), tuple(c1), tuple(c1 - v * 0.15)], 0.0030,
                            "black-nylon", role="mains-cord"))
    parts.append(cbin._box(f"{identity}_controller", tuple(c1 - v * 0.05), (0.020, 0.032, 0.012),
                           np.array([u, v, a]), "black_matte_paint", role="speed-controller"))
    parts.append(cbin._lathe(f"{identity}_controller_knob", tuple(c1 - v * 0.05 + u * 0.012), tuple(u),
                             [(0.0, 0.009), (0.010, 0.009), (0.012, 0.0)], "black-nylon", role="control-knob",
                             control_role="knob", setting="fan_speed", control_label="SPEED"))
    return parts, inlet, outlet


def duct_port(identity, at, normal, size='4"', *, flap_open_deg=30.0):
    """A port through a wall or ceiling at `at`, its collar along `normal` (the side a duct comes from): the
    flange plate, four screws, the collar and the backdraft flap behind it."""
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    u, v, _ = _frame(n)
    at = np.asarray(at, float)
    r = radius(size)
    half = r + 0.022
    # the flange: a square plate round the hole, four strips
    w = 0.5 * (half - r)
    parts = [cbin._box(identity, tuple(at + v * (r + w)), (half, w, 0.0010), np.array([u, v, n]), "aluminium",
                       role="duct-port", duct_port={"size": size, "flap": "gravity backdraft"})]
    parts.append(cbin._box(f"{identity}_flange_b", tuple(at - v * (r + w)), (half, w, 0.0010), np.array([u, v, n]),
                           "aluminium"))
    for side, s_ in (("l", -1.0), ("r", 1.0)):
        parts.append(cbin._box(f"{identity}_flange_{side}", tuple(at + u * s_ * (r + w)), (w, r, 0.0010),
                               np.array([u, v, n]), "aluminium"))
    for k, (su, sv) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        s = at + (u * su + v * sv) * (half - 0.010) + n * 0.0010
        parts.append(cbin._lathe(f"{identity}_screw_{k}", tuple(s), tuple(n),
                                 [(0.0, 0.0035), (0.0015, 0.0030), (0.0020, 0.0)], "nickel-plate", role="screw"))
    parts.append(collar(f"{identity}_collar", at, n, size, length=0.040))
    # the flap: a disc hinged at its top edge just behind the plate, swung open by the flow
    a = np.radians(flap_open_deg)
    hinge = at - n * 0.004 + v * (r - 0.002)
    disc_n = np.cos(a) * n - np.sin(a) * v               # swung about u, away from the collar (the flow's way)
    disc_c = hinge - (r - 0.004) * (np.cos(a) * v + np.sin(a) * n)
    parts.append(cbin._lathe(f"{identity}_flap", tuple(disc_c), tuple(disc_n), [(0.0, r - 0.004), (0.0008, r - 0.004),
                                                                              (0.0008, 0.0)],
                             "aluminium", role="backdraft-flap",
                             joint={"type": "revolute", "axis": u.tolist(), "origin_offset": (hinge - disc_c).tolist(),
                                    "limit_deg": [0.0, 85.0], "value_deg": flap_open_deg, "action": "swing"}))
    return parts


def fume_run(doc, *, collar_of="fume", ceiling_m=0.75, size='4"', placement="fume_ducting",
             printed_adapter=False):
    """The fume extractor's duct in a composed rack: from its back collar out past the deepest unit, up the
    back of the rack into an inline fan standing above the rack's top, on up to a ceiling port `ceiling_m`
    over the top. [Placement]."""
    from crt_bench import _machine
    from light_table_scene import Placement
    nodes = doc["nodes"]
    col = next(n for n in nodes if n.get("placement") == collar_of and n.get("duct_collar"))
    axis = np.asarray(col["lathe_axis"], float)
    start = np.asarray(col["reference_position"], float)
    # the collar's open end: its lathe runs 0..length along its axis from the reference point
    end = start + axis * 0.035
    backs = [n["reference_position"][2] - n["body_half_extent_m"][2] for n in nodes
             if n.get("hull") == "back-panel"]
    top = max(n["reference_position"][1] + n["body_half_extent_m"][1] for n in nodes if n.get("placement") == "rack")
    z = min(backs) - 0.08
    x = end[0]
    body_l = INLINE_FANS[size][1]
    fan_at = np.array([x, top + 0.06 + 0.030 + 0.5 * body_l, z])
    fan, inlet, outlet = inline_fan("fume_fan", fan_at, (0.0, 1.0, 0.0), size,
                                    printed_adapter=printed_adapter)
    ceiling = top + ceiling_m
    port = duct_port("ceiling_port", (x, ceiling, z), (0.0, -1.0, 0.0), size)
    port_end = np.array([x, ceiling - 0.040, z])
    parts = flex_duct("fume_duct", [end, (x, end[1], z + 0.06), (x, end[1] + 0.06, z), inlet], size)
    # the hoods: each machine's sequenced vent to one of the extractor's inlets, in lanes nearer the rack
    vents = sorted((n for n in nodes if (n.get("duct_collar") or {}).get("flow") == "out"),
                   key=lambda n: -n["reference_position"][1])
    inlets = sorted((n for n in nodes if n.get("placement") == collar_of and
                     (n.get("duct_collar") or {}).get("flow") == "in"), key=lambda n: n["reference_position"][0])
    lane0 = min(backs) - 0.035
    for k, (v, i) in enumerate(zip(vents, inlets)):
        a_ = np.asarray(v["reference_position"]) - np.array([0.0, 0.0, 0.030])
        b_ = np.asarray(i["reference_position"]) - np.array([0.0, 0.0, 0.030])
        zl = lane0 - 0.004
        s_ = i["duct_collar"]["size"]
        parts += flex_duct(f"hood_duct_{k}", [a_, (a_[0], a_[1], zl + 0.03), (a_[0], a_[1] - 0.03 * np.sign(a_[1] - b_[1]), zl),
                                             (a_[0], b_[1], zl), (b_[0], b_[1], zl), (b_[0], b_[1], b_[2] - 0.02), b_], s_)
    parts += flex_duct("fume_duct_up", [outlet, port_end], size)
    m = _machine("fume_ducting", "Fume ducting", f"{size} flex duct from the fume extractor through an inline fan "
                 "to a ceiling port.")
    m.parts = parts + fan + port
    return [Placement(placement, m, (0.0, 0.0, 0.0))]
