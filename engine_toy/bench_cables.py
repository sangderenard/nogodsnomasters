"""Bench patch cables: a cable given its two terminals solves its own route.

`bnc_cable` takes the two panel sockets it plugs into (their centre-pin
ports, as a placed instrument's graph gives them: identity, position,
direction out of the panel), puts a plug on each, and hangs the coax
between the plugs' tails as a uniform inextensible cable
(light_table_cabling.relaxed_cable_route: a catenary, lying on the bench
where it reaches it, draped over the machines' and other plugs' boxes it
meets), its length the straight distance plus the cable's slack. Each plug leaves its socket straight along the socket's axis (a BNC
plug and its strain relief are rigid), so the route starts where the strain
relief ends.

The cable is a Machine of its own: two plug parts, connected to the sockets'
contact identities, and the run between them as a signal path whose
waypoints are the solved route and whose length is that route's.
"""
from __future__ import annotations

import numpy as np

from light_table_cabling import relaxed_cable_route
from hardware_construction import route_length_m
from machines import Machine, MachineLine, MachinePart

#: a BNC plug with its strain relief: body radius and how far it stands off the socket
PLUG_RADIUS, PLUG_LENGTH, RELIEF_LENGTH = 0.0065, 0.024, 0.018
#: RG-58 coax
COAX_RADIUS = 0.0025

#: the colour bands cables are dealt from, in dealing order: the resistor
#: colour code, black (unseen on a black jacket) and the dull ones last
BAND_COLOURS = ("red", "orange", "yellow", "green", "blue", "violet", "white", "grey", "brown", "black")
#: a band: a PVC sleeve on the boot's root, this long, this proud of the plug
BAND_LENGTH, BAND_PROUD = 0.005, 0.0004
#: a cord label: 3/4" masking tape wrapped round the jacket this far up the
#: cable from the boot, folded on itself into a flag this long
TAPE_WIDTH, TAPE_THICK, TAPE_FROM_BOOT, FLAG_LENGTH = 0.019, 0.00015, 0.05, 0.032


#: patch cable stock lengths (feet, as sold), and the allowance a dressed
#: cable is given over its route: the bends out of each plug and a service loop
STOCK_LENGTHS_FT = (1, 2, 3, 4, 6, 10, 15, 25)
SERVICE_M = 0.12


def stock_length(route_m):
    """The shortest stock cable that covers a route `route_m` long with its
    service allowance (m)."""
    need = route_m + SERVICE_M
    for ft in STOCK_LENGTHS_FT:
        if ft * 0.3048 >= need:
            return ft * 0.3048
    raise ValueError(f"no stock cable covers {need:.2f} m (longest {STOCK_LENGTHS_FT[-1]} ft)")


def band_colour(index):
    """The `index`th cable's band colour: dealt through BAND_COLOURS."""
    return BAND_COLOURS[index % len(BAND_COLOURS)]


def jack_name(port_identity):
    """A jack's name for a cord label: its machine's placement and the jack,
    e.g. "SCOPE CH1" for scope/drive/scope_amplifier.ch1_jack.centre."""
    placement = port_identity.split("/")[0]
    jack = port_identity.rsplit(".", 2)[-2] if port_identity.count(".") >= 2 else port_identity
    jack = jack.replace("_jack", "").replace("_", " ")
    if placement == "patch_panel":                    # a coupler: its number, front or back alike
        return f"PATCH {jack.split()[-1]}"
    return f"{placement.replace('_', ' ')} {jack}".upper()


def _along(points, s):
    """The point `s` along a polyline from its first point, and the tangent."""
    p = np.asarray(points, np.float64)
    seg = np.diff(p, axis=0)
    ln = np.linalg.norm(seg, axis=1)
    acc = np.concatenate([[0.0], np.cumsum(ln)])
    i = int(np.clip(np.searchsorted(acc, s) - 1, 0, len(seg) - 1))
    t = (s - acc[i]) / max(ln[i], 1e-12)
    return p[i] + seg[i] * np.clip(t, 0.0, 1.0), seg[i] / max(ln[i], 1e-12)


def cord_label(identity, line, label_of, *, toward=(0.0, 0.0, 1.0)):
    """A masking-tape flag on the cable whose centreline `line` starts at a
    plug's boot: tape wrapped round the jacket TAPE_FROM_BOOT up it and
    folded on itself into a flag standing off it (as near `toward`, the
    side it is read from, as the cable allows): [wrap, flag] MachineParts.
    The text is the cable's own, held once on its run (`label_of`, the
    run's cord_label): both ends' flags name it and the face it is written
    on (label_face_m), never a copy of it."""
    at, t = _along(line, TAPE_FROM_BOOT)
    side = np.asarray(toward, np.float64) - t * float(np.dot(toward, t))
    if np.linalg.norm(side) < 1e-6:
        side = np.cross(t, (0.0, 1.0, 0.0))
    side = side / np.linalg.norm(side)
    r = COAX_RADIUS + TAPE_THICK
    wrap = MachinePart(
        f"{identity}.wrap", "structural-member", tuple(at.tolist()), (r, r, 0.5 * TAPE_WIDTH), mass_kg=0.0003,
        material="masking-tape", part_role="cord-label-wrap",
        attributes={"shape": "drum", "drum_axis": t.tolist(), "drum_radius_m": r, "drum_length_m": TAPE_WIDTH})
    centre = at + side * (r + 0.5 * FLAG_LENGTH)
    normal = np.cross(t, side)
    flag = MachinePart(
        f"{identity}", "structural-member", tuple(centre.tolist()),
        (0.5 * FLAG_LENGTH, 0.5 * TAPE_WIDTH, TAPE_THICK), mass_kg=0.0002, material="masking-tape",
        part_role="cord-label",
        attributes={"box_axes": [side.tolist(), t.tolist(), normal.tolist()], "label_of": label_of,
                    "label_face_m": {"centre": (centre + normal * TAPE_THICK).tolist(), "normal": normal.tolist(),
                                     "up": t.tolist(), "half_m": [0.5 * FLAG_LENGTH, 0.5 * TAPE_WIDTH]}})
    return [wrap, flag]


def plug_box(port):
    """The axis-aligned box a plug in socket `port` occupies: an obstacle for
    every other cable."""
    at = np.asarray(port["position"], np.float64)
    out = np.asarray(port["direction"], np.float64)
    out = out / np.linalg.norm(out)
    tail = at + out * (PLUG_LENGTH + RELIEF_LENGTH)
    pad = PLUG_RADIUS * np.sqrt(np.clip(1.0 - out * out, 0.0, 1.0))
    return (np.minimum(at, tail) - pad).tolist(), (np.maximum(at, tail) + pad).tolist()


def machine_box(doc, placement=None):
    """The axis-aligned box round a machine's bodies (one placement's, in a
    composed document): an obstacle a cable drapes over or hangs beside."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for n in doc["nodes"]:
        if placement is not None and n.get("placement") != placement:
            continue
        c = np.asarray(n["reference_position"], np.float64)
        h = np.asarray(n.get("body_half_extent_m", (0, 0, 0)), np.float64)
        lo, hi = np.minimum(lo, c - h), np.maximum(hi, c + h)
    return lo.tolist(), hi.tolist()


def _through(tails, via, *, slack_fraction, samples, floor_y, boxes):
    """A route from tails[0] to tails[1] passing each of `via` (points, in
    order): the hanging routes between them, joined."""
    stops = [np.asarray(tails[0], np.float64), *(np.asarray(p, np.float64) for p, _d in via),
             np.asarray(tails[1], np.float64)]
    route = []
    for p, q in zip(stops, stops[1:]):
        seg = relaxed_cable_route(p, q, slack_fraction=slack_fraction, samples=max(8, samples // len(stops)),
                                  floor_y=floor_y, boxes=boxes)
        route += [list(x) for x in (seg if not route else seg[1:])]
    return route


def bnc_cable(identity, a, b, *, slack_fraction=0.15, floor_y=0.0, samples=48, boxes=(), baked=False,
              tolerance_m=0.0002, band=None, label=None, length=None, via=()):
    """A BNC patch cable from socket port `a` to socket port `b` (each a port
    record: identity, position, direction out of its panel, role
    "bnc-centre"), routed when made, draped over any of `boxes` (machine
    and other plugs' boxes, plug_box / machine_box) its hanging route meets.
    `band`: a BAND_COLOURS colour for the band on both plugs (None, none);
    `label`: the cable's cord label, written once on its run and flagged in
    masking tape near both plugs (None, no tape). `length`: None, the route
    with `slack_fraction`; "stock", the shortest stock length covering the
    route (stock_length; a baked cable's default); or metres. `via`: points
    the cable must pass, each (point, the direction it passes in, a toward
    b): a rack's brush panel, round a rack's corner."""
    ends = []
    for name, port in (("a", a), ("b", b)):
        if port.get("port_role", port.get("role")) != "bnc-centre":
            raise ValueError(f"{identity}: end {name} is not a BNC socket's centre pin "
                             f"({port.get('identity')})")
        at = np.asarray(port["position"], np.float64)
        out = np.asarray(port["direction"], np.float64)
        out = out / np.linalg.norm(out)
        ends.append((name, port, at, out, at + out * (PLUG_LENGTH + RELIEF_LENGTH)))
    tails = [e[4] for e in ends]
    route = _through(tails, via, slack_fraction=slack_fraction, samples=samples, floor_y=floor_y, boxes=boxes)
    if band is not None and band not in BAND_COLOURS:
        raise ValueError(f"{identity}: band {band!r}: one of {BAND_COLOURS}")
    if baked:
        if length is None or length == "stock":
            run_m = stock_length(route_length_m(_through(tails, via, slack_fraction=0.0, samples=samples,
                                                         floor_y=floor_y, boxes=boxes)))
        else:
            run_m = float(length)
        return _baked_bnc_cable(identity, a, b, ends, run_m, slack_fraction=slack_fraction,
                                floor_y=floor_y, boxes=boxes, tolerance_m=tolerance_m, band=band, label=label,
                                via=via)
    parts = []
    for name, port, at, out, tail in ends:
        centre = at + out * 0.5 * (PLUG_LENGTH + RELIEF_LENGTH)
        parts.append(MachinePart(
            f"{identity}.plug_{name}", "structural-member", tuple(centre),
            (PLUG_RADIUS, PLUG_RADIUS, 0.5 * (PLUG_LENGTH + RELIEF_LENGTH)), mass_kg=0.012,
            material="steel-plate", part_role="bnc-plug",
            attributes={"shape": "drum", "drum_axis": out.tolist(), "drum_radius_m": PLUG_RADIUS,
                        "drum_length_m": PLUG_LENGTH + RELIEF_LENGTH, "connector": "BNC",
                        "connector_gender": "male", "connected_to": port["identity"]}))
        if band is not None:
            parts.append(MachinePart(
                f"{identity}.plug_{name}.band", "structural-member",
                tuple((at + out * (PLUG_LENGTH + 0.5 * BAND_LENGTH)).tolist()),
                (PLUG_RADIUS + BAND_PROUD,) * 2 + (0.5 * BAND_LENGTH,), mass_kg=0.0005,
                material=f"cable-band-{band}", part_role="cable-band",
                attributes={"shape": "drum", "drum_axis": out.tolist(),
                            "drum_radius_m": PLUG_RADIUS + BAND_PROUD, "drum_length_m": BAND_LENGTH}))
    length = route_length_m(route)
    if label is not None:
        for name, line in (("a", route), ("b", route[::-1])):
            parts += cord_label(f"{identity}.label_{name}", line, f"{identity}.run")
    run = MachineLine(f"{identity}.run", f"{identity}.plug_a", f"{identity}.plug_b",
                      constraint="flexible-cable", radius=COAX_RADIUS, circuit_identity=identity,
                      material="pvc-insulation",
                      attributes={"waypoints": [list(p) for p in route], "cable_length_m": length,
                                  "band": band, "cord_label": label,
                                  "slack_fraction": slack_fraction, "cable": "RG-58 coax",
                                  "transport_domain": "signal-electrical", "routed": True,
                                  "connects": [a["identity"], b["identity"]]})
    return Machine(identity, "BNC patch cable", power="passive", medium="electrical", parts=parts,
                   lines=[run], note="RG-58 coax between two BNC plugs, hung as a catenary.")


def _relax_via(ta, oa, tb, ob, length, via, *, floor_y, boxes):
    """cable_bake.baked from (ta, oa) to (tb, ob) through `via`: each stretch
    between stops relaxed on its own (the stop held, the cable passing it in
    its direction), the length shared by the stretches' straight lengths;
    the stretches joined, their reports merged (the worst of each)."""
    import cable_bake as cb
    if not via:
        return cb.baked(ta, oa, tb, ob, length, cable="RG-58", floor_y=floor_y, boxes=boxes)
    stops = [(np.asarray(ta, float), np.asarray(oa, float))]
    stops += [(np.asarray(p, float), np.asarray(d, float) / np.linalg.norm(d)) for p, d in via]
    stops.append((np.asarray(tb, float), -np.asarray(ob, float)))   # the b end's travel: into its plug
    chords = [np.linalg.norm(q[0] - p[0]) for p, q in zip(stops, stops[1:])]
    total = sum(chords)
    pts, reports = [], []
    for k, ((p, dp), (q, dq)) in enumerate(zip(stops, stops[1:])):
        seg_len = float(max(length * chords[k] / total, chords[k] * 1.02))
        rested, rep_ = cb.baked(p, dp, q, -dq, seg_len, cable="RG-58", floor_y=floor_y, boxes=boxes)
        pts += list(rested if not pts else rested[1:])
        reports.append(rep_)
    report = dict(reports[0])
    for key in ("min_bend_radius_m", "lowest_m"):
        if all(key in r for r in reports):
            report[key] = min(r[key] for r in reports)
    for key in ("iterations", "rounds"):
        if all(isinstance(r.get(key), (int, float)) for r in reports):
            report[key] = sum(r[key] for r in reports)
    report["converged"] = all(r.get("converged", True) for r in reports)
    report["via"] = [list(map(float, p)) for p, _d in via]
    return np.asarray(pts), report


def _baked_bnc_cable(identity, a, b, ends, length, *, slack_fraction, floor_y, boxes, tolerance_m, band, label,
                     via=()):
    """The same cable at its rest (cable_bake): turned plugs with their
    knurled sleeves and ribbed boots, the jacket swept along the rested
    centreline, cut to `tolerance_m` (the reference is kept beside it, for a
    live cable to settle towards). The run between the plugs is the same
    circuit; the jacket draws it."""
    import cable_bake as cb
    # straight plugs first; an end whose rest bends tighter than the cable's
    # minimum radius near its plug takes a right-angle plug instead, its arm
    # leaving the way the cable was going, and the cable is relaxed again
    elbows = {}
    for _ in range(3):
        tails = []
        for name, port, at, out, _ in ends:
            if name in elbows:
                tails.append((cb.elbow_tail(at, out, elbows[name]), elbows[name]))
            else:
                tails.append((at + out * cb.BOOT[1], out))
        (ta, oa), (tb, ob) = tails
        rested, report = _relax_via(ta, oa, tb, ob, length, via, floor_y=floor_y, boxes=boxes)
        tight = [name for name, r in zip(("a", "b"), cb.end_bend_radii(rested))
                 if r < cb.min_bend_radius("RG-58") and name not in elbows]
        if not tight:
            break
        for name in tight:
            i = 0 if name == "a" else -1
            j = min(int(cb.END_CHECK_M / max(report["link_m"], 1e-9)), len(rested) - 1)
            far = rested[j] if name == "a" else rested[-1 - j]
            _n, _p, at, out, _t = next(e for e in ends if e[0] == name)
            # dressed down, as a rack's right-angle plugs are; toward the far
            # end where the socket itself faces up or down
            toward = (0.0, -1.0, 0.0) if abs(out[1]) < 0.7 else np.asarray(far) - np.asarray(rested[i])
            elbows[name] = cb.elbow_exit(out, toward)
    parts = []
    for name, port, at, out, _ in ends:
        if name in elbows:
            parts += cb.bnc_elbow_parts(f"{identity}.plug_{name}", at, out, elbows[name], COAX_RADIUS,
                                        connected_to=port["identity"], band=band)
        else:
            parts += cb.bnc_plug_parts(f"{identity}.plug_{name}", at, out, COAX_RADIUS,
                                       connected_to=port["identity"], band=band)
    report["elbows"] = sorted(elbows)
    for name in ("a", "b"):
        # the flexible relief carrying on from the boot over the cable
        rl, rr = cb.relief_line(rested, COAX_RADIUS, from_end=name)
        rc = rl.mean(axis=0)
        parts.append(MachinePart(
            f"{identity}.plug_{name}.relief", "structural-member", tuple(rc.tolist()),
            tuple(np.maximum(0.5 * (rl.max(axis=0) - rl.min(axis=0)), float(rr.max())).tolist()),
            mass_kg=0.002, material="pvc-insulation", part_role="bnc-plug-dress",
            attributes={"shape": "swept-tube", "sweep_points_m": (rl - rc).tolist(),
                        "sweep_radius_m": float(rr.max()), "sweep_radii_m": rr.tolist(), "sweep_sides": 24}))
    line, sides, err = cb.reduce(rested, COAX_RADIUS, tolerance_m)
    centre = line.mean(axis=0)
    half = np.maximum(0.5 * (line.max(axis=0) - line.min(axis=0)), COAX_RADIUS)
    jacket = MachinePart(
        f"{identity}.jacket", "structural-member", tuple(centre.tolist()), tuple(half.tolist()),
        mass_kg=cb.CABLES["RG-58"]["kg_per_m"] * length, material="pvc-insulation", part_role="cable-jacket",
        attributes={"shape": "swept-tube", "sweep_points_m": (line - centre).tolist(),
                    "sweep_radius_m": COAX_RADIUS, "sweep_sides": sides, "sweep_error_m": err,
                    "rested_points_m": rested.tolist(), "rest": report, "in_view": True})
    parts.append(jacket)
    if label is not None:
        for name, pts in (("a", rested), ("b", rested[::-1])):
            parts += cord_label(f"{identity}.label_{name}", pts, f"{identity}.run")
    run = MachineLine(f"{identity}.run", f"{identity}.plug_a", f"{identity}.plug_b",
                      constraint="flexible-cable", radius=COAX_RADIUS, circuit_identity=identity,
                      material="pvc-insulation",
                      attributes={"waypoints": rested.tolist(), "cable_length_m": length,
                                  "slack_fraction": slack_fraction, "cable": "RG-58 coax",
                                  "stock_length_ft": round(length / 0.3048, 2),
                                  "transport_domain": "signal-electrical", "routed": True, "baked": True,
                                  "band": band, "cord_label": label,
                                  "drawn_by": jacket.identity,
                                  "connects": [a["identity"], b["identity"]]})
    return Machine(identity, "BNC patch cable", power="passive", medium="electrical", parts=parts,
                   lines=[run], note="RG-58 coax between two BNC plugs, relaxed to its rest and baked.")
