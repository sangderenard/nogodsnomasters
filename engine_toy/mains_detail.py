"""The mains end of a back drawn as it is built: the detailed IEC inlet and
rocker power switch (`detailed_mains`, chained into fasteners.detailed).

The simple parts lab_instrument.power_inlet builds stay the default (two
boxes and a block); here each one's own node becomes its visible body,
identity, ports and declarations unchanged (a mains cord still finds the
inlet's contacts, the page still finds the POWER control), and the rest is
added beside it as nodes of its own:

  IEC 60320 C14 inlet, shrouded, snap-in
    the shroud (its node): the keyed opening -- a 24.5 x 16.5 mm recess,
    its two corners on the earth side chamfered -- standing out of the
    panel to the coupler's face; `.flange` round it on the panel; `.floor`
    at the recess's bottom; `.pin_line`, `.pin_neutral`, `.pin_earth`, the
    three nickel blades (earth the longer, making first); behind the panel
    `.body` with its two snap latches `.latch_<k>` and the three 6.3 mm
    quick-connect tabs `.tab_<core>` the harness pushes onto.

  rocker switch, snap-in (21 x 15 mm bezel)
    the bezel (its node): a moulded rounded frame, its rim rolled; the
    paddle (its node): a rocker with a dished top rocking along its long
    side, as the common 21 x 15 mm snap-in rockers do, tipped toward the
    half pressed -- "I" pressed is ON, "I" on the right seen from behind --
    with the marks `.mark_on` (a bar) and `.mark_off` (a ring) on its two
    halves; behind the panel `.body`, its latches and its two tabs.

The paddle reads its position from its node's `control_position` ("ON" or
"OFF"; ON when not set), so a posed or a lit-state page draws it the way it
is thrown."""
from __future__ import annotations

import copy
import math

import numpy as np

from machines import Machine, MachinePart

#: the C14's keyed recess (half width, half height, the chamfer on the
#: earth side's two corners), its shroud's wall, the flange round it
C14_RECESS = (0.01225, 0.00825, 0.0035)
C14_WALL, C14_FLANGE, C14_FLANGE_T = 0.0016, 0.0014, 0.0025
#: the blades: (half across, half along their length on the face, length);
#: the earth blade stands this much further out (it makes first)
C14_BLADE, C14_EARTH_LONGER = (0.0009, 0.002, 0.0054), 0.0012
#: the body behind the panel (half extents) and a quick-connect tab's
C14_BODY, QC_TAB = (0.0125, 0.0092, 0.0095), (0.0004, 0.00315, 0.004)
#: the rocker: the bezel's rim radius and roll, the opening, the paddle's
#: travel (its top's tilt each way) and dish
ROCKER_RADIUS, ROCKER_OPENING = 0.002, (0.0088, 0.0058, 0.0008)
PADDLE_TILT, PADDLE_DISH, PADDLE_THICK = 0.26, 12.0, 0.0045
ROCKER_BODY = (0.0098, 0.0068, 0.0085)


def _keyed_outline(hw, hh, c):
    """The C14 recess's outline, clockwise from the middle of its plain
    (line/neutral) side, the chamfers on the earth (+v) side: traced so a
    folded sheet's material lies outside it."""
    return [[0.0, -hh], [-hw, -hh], [-hw, hh - c], [-hw + c, hh], [hw - c, hh], [hw, hh - c],
            [hw, -hh], [0.0, -hh]]


def _part(identity, centre, half, material, role, mass=0.0005, **attrs):
    return MachinePart(identity, "structural-member", tuple(float(v) for v in centre),
                       tuple(float(v) for v in half), mass_kg=mass, material=material,
                       part_role=role, attributes=attrs)


def _back_frame(node):
    """(face point on the panel, outward normal) of a back-panel part: its
    `face_normal` (the back looks along -z), the panel's face behind it."""
    n = np.asarray(node.get("face_normal", (0.0, 0.0, -1.0)), np.float64)
    n = n / np.linalg.norm(n)
    centre = np.asarray(node["reference_position"], np.float64)
    half = np.asarray(node.get("body_half_extent_m") or node.get("half_extent_m"), np.float64)
    reach = float(np.abs(half @ np.abs(n)))
    return centre - n * reach, n, centre, half


def _inlet_dress(node):
    face, n, _centre, half = _back_frame(node)
    ident = node["identity"]
    # the facing frame: u across (x), v up (y), n out of the back
    u, v = np.array((1.0, 0.0, 0.0)), np.array((0.0, 1.0, 0.0))
    stand = 2.0 * float(np.abs(half @ np.abs(n)))      # the coupler's face, out from the panel
    hw, hh, c = C14_RECESS
    path = _keyed_outline(hw, hh, c)
    sheet = lambda centre, thick, half_len: {          # noqa: E731
        "shape": "folded-sheet", "sheet_path_m": path, "sheet_thickness_m": thick,
        "sheet_axis": n.tolist(), "sheet_half_length_m": half_len,
        "sheet_u": u.tolist(), "sheet_v": v.tolist()}
    node.update(sheet(None, C14_WALL, 0.5 * stand), material="pvc-insulation",
                mains_detailed=True)
    out = []
    out.append(_part(f"{ident}.flange", face + n * 0.5 * C14_FLANGE_T,
                     (hw + C14_FLANGE, hh + C14_FLANGE, 0.5 * C14_FLANGE_T), "pvc-insulation",
                     "mains-dress", **sheet(None, C14_WALL + C14_FLANGE, 0.5 * C14_FLANGE_T)))
    floor_t = 0.0008
    out.append(_part(f"{ident}.floor", face + n * (0.5 * floor_t + 0.0004), (hw, hh, 0.5 * floor_t),
                     "black_matte_paint", "mains-dress"))
    import lab_instrument as lab
    bx, by, bl = C14_BLADE
    for core, (cu, cv) in lab.MAINS_CONTACT_AT.items():
        length = bl + (C14_EARTH_LONGER if core == "protective-earth" else 0.0)
        length = min(length, stand - 0.0012)
        at = face + u * cu + v * cv + n * (0.0012 + 0.5 * length)
        name = {"line": "line", "neutral": "neutral", "protective-earth": "earth"}[core]
        out.append(_part(f"{ident}.pin_{name}", at, (bx, by, 0.5 * length), "nickel-plate", "mains-dress"))
    # behind the panel: the body, its latches, the quick-connect tabs
    panel_t = 0.002
    back = face - n * panel_t
    ex, ey, ez = C14_BODY
    body_c = back - n * ez
    out.append(_part(f"{ident}.body", body_c, (ex, ey, ez), "black_matte_paint", "mains-dress", mass=0.01))
    for k, side in enumerate((-1.0, 1.0)):
        out.append(_part(f"{ident}.latch_{k}", back - n * 0.002 + v * side * (ey + 0.0006),
                         (0.004, 0.0006, 0.002), "black_matte_paint", "mains-dress"))
    tx, ty, tz = QC_TAB
    for core, (cu, cv) in lab.MAINS_CONTACT_AT.items():
        name = {"line": "line", "neutral": "neutral", "protective-earth": "earth"}[core]
        out.append(_part(f"{ident}.tab_{name}", body_c - n * (ez + tz) + u * cu + v * cv,
                         (tx, ty, tz), "nickel-plate", "mains-dress"))
    return out


def _paddle_height(s, on):
    """The paddle's top over the panel at `s` (m along x from its middle;
    -x is the "I" half, on the right seen from behind): the pressed half
    low, the other proud, the whole dished."""
    tilt = PADDLE_TILT if on else -PADDLE_TILT
    return 0.0064 + tilt * s + PADDLE_DISH * s * s


def _rocker_dress(bezel, paddle):
    face, n, centre, half = _back_frame(bezel)
    out = []
    lift = float((centre - face) @ n)                  # the node stays put: heights from its centre
    hw, hh = float(half[0]), float(half[1])
    stand = 2.0 * float(np.abs(half @ np.abs(n)))
    ow, oh, orr = ROCKER_OPENING
    # the bezel: a rounded moulding rolled at its rim, open in the middle
    bezel.update(shape="rounded-loft", loft_normal=n.tolist(), loft_u=[-1.0, 0.0, 0.0],
                 loft_half_m=[hw, hh], loft_radius_m=ROCKER_RADIUS, loft_cap=True,
                 loft_hole_m=[0.0, 0.0, ow, oh, orr], material="black_matte_paint", mains_detailed=True,
                 loft_profile_m=[[i, h - lift] for i, h in (
                     (0.0, 0.0), (0.0, 0.55 * stand), (0.0004, 0.8 * stand),
                     (0.0011, stand), (min(hw - ow, hh - oh) - 0.0004, stand))])
    if paddle is None:
        return out
    on = str(paddle.get("control_position", "ON")).upper() != "OFF"
    ident = paddle["identity"]
    u, v = np.array((1.0, 0.0, 0.0)), np.array((0.0, 1.0, 0.0))
    xs = np.linspace(ow - 0.0003, -(ow - 0.0003), 15)  # traced +x to -x: the body lies panel-side
    centre = np.asarray(paddle["reference_position"], np.float64)
    rise = float((centre - face) @ n)
    px = float((centre - face) @ u)
    path = [[float(x) - px, _paddle_height(float(x), on) - rise] for x in xs]
    paddle.update(shape="folded-sheet", sheet_path_m=path, sheet_thickness_m=PADDLE_THICK,
                  sheet_axis=v.tolist(), sheet_half_length_m=oh - 0.0004,
                  sheet_u=u.tolist(), sheet_v=n.tolist(), material="pvc-insulation",
                  mains_detailed=True, control_position="ON" if on else "OFF")
    # the marks, lying on the paddle's top: a bar on the "I" half, a ring on "O"
    for name, x, shape in (("mark_on", -0.0045, "bar"), ("mark_off", 0.0045, "ring")):
        h = _paddle_height(x, on)
        slope = (PADDLE_TILT if on else -PADDLE_TILT) + 2 * PADDLE_DISH * x
        t = u + n * slope
        t = t / np.linalg.norm(t)
        up = n - u * slope
        up = up / np.linalg.norm(up)
        at = face + u * x + n * h + up * 0.00005
        if shape == "bar":
            out.append(_part(f"{ident}.{name}", at, (0.00028, 0.0013, 0.00005), "white-enamel",
                             "mains-dress", box_axes=[t.tolist(), v.tolist(), up.tolist()]))
        else:
            out.append(_part(f"{ident}.{name}", at, (0.0013, 0.0013, 0.00005), "white-enamel",
                             "mains-dress", shape="lathe", lathe_axis=up.tolist(), lathe_u=v.tolist(),
                             lathe_segments=28,
                             lathe_profile_m=[[0.0, 0.0009], [0.0, 0.0013], [0.0001, 0.0013],
                                              [0.0001, 0.0009], [0.0, 0.0009]]))
    # behind the panel: the switch body, its latches, its two tabs
    back = face - n * 0.002
    ex, ey, ez = ROCKER_BODY
    body_c = back - n * ez
    out.append(_part(f"{ident}.body", body_c, (ex, ey, ez), "black_matte_paint", "mains-dress", mass=0.006))
    for k, side in enumerate((-1.0, 1.0)):
        out.append(_part(f"{ident}.latch_{k}", back - n * 0.002 + u * side * (ex + 0.0006),
                         (0.0006, 0.0035, 0.002), "black_matte_paint", "mains-dress"))
    tx, ty, tz = QC_TAB
    for k, side in enumerate((-1.0, 1.0)):
        out.append(_part(f"{ident}.tab_{k}", body_c - n * (ez + tz) + u * side * 0.004,
                         (tx, ty, tz), "nickel-plate", "mains-dress"))
    return out


def detailed_mains(doc):
    """`doc` (a machine's graph) with every IEC inlet and rocker power switch
    drawn as built (see the module's note). Idempotent."""
    from light_table_parts import _contact
    doc = copy.deepcopy(doc)
    nodes = doc["nodes"]
    added_nodes, added_edges = [], []

    def add(anchor, dress):
        if not dress:
            return
        host = Machine(identity=anchor["identity"], label="mains dress", power="self-contained",
                       medium="mechanical", note="")
        host.parts = dress
        host.lines = [_contact(f"{anchor['identity']}.dress_{k}", dress[0].identity, p.identity)
                      for k, p in enumerate(dress[1:])]
        graph = host.build_graph()
        for added in graph["nodes"]:
            if anchor.get("placement") is not None:
                added["placement"] = anchor["placement"]
            added_nodes.append(added)
        added_edges.extend(graph["edges"])

    for node in list(nodes):
        if node.get("mains_detailed"):
            continue
        if node.get("part_role") == "power-inlet":
            add(node, _inlet_dress(node))
        elif node["identity"].endswith(".power_bezel"):
            stem = node["identity"][: -len(".power_bezel")]
            paddle = next((p for p in nodes if p["identity"] == f"{stem}.power_switch"
                           and not p.get("mains_detailed")), None)
            add(paddle or node, _rocker_dress(node, paddle))
    doc["nodes"] = nodes + added_nodes
    doc["edges"] = list(doc.get("edges", [])) + added_edges
    return doc
