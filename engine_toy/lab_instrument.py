"""The lab instrument's build: a folded sheet-metal case and panel knobs.

Shared by every bench instrument (oscilloscope_parts, tone_generator_parts):

  hull     an aluminium bottom pan, back panel and front panel; the front
           panel has a raised round-cornered border bevel and a lip folded
           back over the wrapper (top and sides, one folded sheet in beige
           wrinkle paint), whose flanges fold in at the back and are screwed
           round the back panel's edge. Each control area on the front is
           framed by a raised bevel with tighter corners, round a black
           fascia; an opening may be left behind a window (a screen).
  knob     an aluminium knob on a fascia, in a white scale ring, a white
           pointer raised on its top (pointer_angle_deg, 0 is twelve
           o'clock), joined to its knob by contact lines.

The instrument stands on y = 0 with its front panel's face at z =
`depth` and its front centred on x = 0; the front panel is FRONT_HALF of
the instrument's own choosing, and the case behind it is OVERHANG smaller
at the top and sides.
"""
from __future__ import annotations

import math

from light_table_parts import AXIS, _box_mass, _contact, _drum_mass
from machines import MachinePart

SHEET = 0.0012
BORDER, BORDER_RADIUS, OVERHANG, LIP_DEPTH = 0.008, 0.014, 0.003, 0.008
WRAPPER_BEND, FLANGE, SCREW_PITCH = 0.004, 0.012, 0.07
#: the raised bevel round a control area: tighter corners
CONTROL_BEVEL = dict(width=0.005, height=0.006, radius=0.003, outside=0.001)
FASCIA_PAINT = "black_matte_paint"
FASCIA_THICKNESS = 0.004
KNOB_RADIUS, KNOB_HEIGHT = 0.0075, 0.012
SCALE_RING = (KNOB_RADIUS + 0.0008, KNOB_RADIUS + 0.0028, 0.0006)


def case_half(front_half, depth):
    """The case body's half extents behind a front panel of `front_half`."""
    return (front_half[0] - OVERHANG, front_half[1] - 0.5 * OVERHANG, depth)


def hull(identity, front_half, depth, *, opening=None):
    """The folded-sheet case: [bottom pan, front panel, wrapper, back panel,
    flanges..., screws...]. `opening` = (x, y, half_w, half_h, radius) in the
    instrument's frame leaves a window through the front panel."""
    hx, hy, hz = case_half(front_half, depth)
    fx, fy = front_half
    pan = MachinePart(f"{identity}.case", "structural-member", (0.0, 0.5 * SHEET, 0.0),
                      (hx, 0.5 * SHEET, hz), mass_kg=_box_mass((hx, 0.5 * SHEET, hz), 2700.0),
                      material="aluminium", part_role="structure", attributes={"hull": "bottom-pan"})
    loft = {"hull": "front-panel", "shape": "rounded-loft", "loft_normal": list(AXIS),
            "loft_u": [1.0, 0.0, 0.0], "loft_half_m": [fx, fy], "loft_radius_m": BORDER_RADIUS,
            # lip back over the wrapper, out to the edge, up the border bevel and down
            "loft_profile_m": [[0.0015, -LIP_DEPTH], [0.0, -LIP_DEPTH], [0.0, 0.0],
                               [0.002, 0.003], [0.006, 0.003], [BORDER, 0.0]],
            "loft_cap": True}
    if opening is not None:
        x, y, w, h, r = opening
        loft["loft_hole_m"] = [x, y - fy, w, h, r]
    front = MachinePart(f"{identity}.front_panel", "structural-member", (0.0, fy, hz),
                        (fx, fy, 0.5 * LIP_DEPTH), mass_kg=_box_mass((fx, fy, 0.001), 2700.0),
                        material="aluminium", part_role="structure", attributes=loft)
    # the wrapper's section: up the right side, a bend, across the top, a
    # bend, down the left side (its outer surface; the sheet lies inside)
    r = WRAPPER_BEND
    path = [(hx, SHEET), (hx, 2 * hy - r)]
    path += [(hx - r + r * math.cos(math.radians(a)), 2 * hy - r + r * math.sin(math.radians(a)))
             for a in (15, 30, 45, 60, 75, 90)]
    path += [(-hx + r + r * math.cos(math.radians(a)), 2 * hy - r + r * math.sin(math.radians(a)))
             for a in (90, 105, 120, 135, 150, 165, 180)]
    path += [(-hx, SHEET)]
    back, front_z = -hz, hz - 0.001
    wrapper = MachinePart(
        f"{identity}.wrapper", "structural-member", (0.0, 0.0, 0.5 * (back + front_z)),
        (hx, 2 * hy, 0.5 * (front_z - back)), mass_kg=_box_mass((hx + hy, SHEET, hz), 7850.0),
        material="beige-wrinkle-paint", part_role="structure",
        attributes={"hull": "wrapper", "shape": "folded-sheet", "sheet_path_m": [list(q) for q in path],
                    "sheet_thickness_m": SHEET, "sheet_axis": list(AXIS),
                    "sheet_half_length_m": 0.5 * (front_z - back),
                    "sheet_u": [1.0, 0.0, 0.0], "sheet_v": [0.0, 1.0, 0.0]})
    plate = MachinePart(
        f"{identity}.back_panel", "structural-member", (0.0, hy, back + 0.001),
        (hx - SHEET, hy - SHEET, 0.001), mass_kg=_box_mass((hx, hy, 0.001), 2700.0),
        material="aluminium", part_role="structure", attributes={"hull": "back-panel"})
    z = back - 0.5 * SHEET
    flanges = [MachinePart(f"{identity}.wrapper_flange_{side}", "structural-member", centre, half,
                           mass_kg=_box_mass(half, 7850.0), material="beige-wrinkle-paint",
                           part_role="structure", attributes={"hull": "wrapper-flange"})
               for side, centre, half in (
                   ("top", (0.0, 2 * hy - 0.5 * FLANGE, z), (hx, 0.5 * FLANGE, 0.5 * SHEET)),
                   ("left", (-hx + 0.5 * FLANGE, hy, z), (0.5 * FLANGE, hy - FLANGE, 0.5 * SHEET)),
                   ("right", (hx - 0.5 * FLANGE, hy, z), (0.5 * FLANGE, hy - FLANGE, 0.5 * SHEET)))]
    # screws through the flanges into the back panel, round its edge
    head_z = back - SHEET - 0.001
    across = max(int((2 * hx - 2 * FLANGE) // SCREW_PITCH), 1)
    up = int((2 * hy - 2 * FLANGE) // SCREW_PITCH)
    spots = [(-hx + FLANGE + (2 * hx - 2 * FLANGE) * k / across, 2 * hy - 0.5 * FLANGE)
             for k in range(across + 1)]
    spots += [(side * (hx - 0.5 * FLANGE), FLANGE + (2 * hy - 3 * FLANGE) * k / max(up, 1))
              for side in (-1, 1) for k in range(up + 1)]
    screws = [MachinePart(f"{identity}.back_screw_{k}", "structural-member", (x, y, head_z),
                          (0.0035, 0.0035, 0.001), mass_kg=0.002, material="steel-plate",
                          part_role="fastener",
                          attributes={"shape": "drum", "drum_axis": [0.0, 0.0, -1.0],
                                      "drum_radius_m": 0.0035, "drum_length_m": 0.002})
              for k, (x, y) in enumerate(spots)]
    return [pan, front, wrapper, plate, *flanges, *screws]


def control_area(identity, name, centre_xy, half_xy, depth, *, thickness=FASCIA_THICKNESS):
    """A black fascia on the front panel and the raised tighter-cornered
    bevel framing it: (fascia, bevel). The fascia's face is at depth +
    thickness."""
    x, y = centre_xy
    hx, hy = half_xy
    fascia = MachinePart(f"{identity}.{name}", "structural-member", (x, y, depth + 0.5 * thickness),
                         (hx, hy, 0.5 * thickness), mass_kg=_box_mass((hx, hy, 0.5 * thickness), 2700.0),
                         material=FASCIA_PAINT, part_role="structure")
    b = CONTROL_BEVEL
    w, h = hx + b["outside"], hy + b["outside"]
    bevel = MachinePart(
        f"{identity}.{name}_bevel", "structural-member", (x, y, depth), (w, h, 0.5 * b["height"]),
        mass_kg=0.02, material="aluminium", part_role="structure",
        attributes={"hull": "control-bevel", "shape": "rounded-loft", "loft_normal": list(AXIS),
                    "loft_u": [1.0, 0.0, 0.0], "loft_half_m": [w, h], "loft_radius_m": b["radius"],
                    # up from the panel, across, down onto the fascia's face
                    "loft_profile_m": [[0.0, 0.0], [0.0015, b["height"]], [0.0035, b["height"]],
                                       [b["width"], thickness]]})
    return fascia, bevel


def knob(identity, name, x, y, face_z, attributes, *, angle_deg=0.0):
    """A panel knob on a fascia whose face is at `face_z`, in its white scale
    ring with its white pointer: (parts, lines). `attributes` declare what it
    controls (control_role, law_column...)."""
    part = MachinePart(f"{identity}.knob_{name}", "structural-member",
                       (x, y, face_z + 0.5 * KNOB_HEIGHT),
                       (KNOB_RADIUS, KNOB_RADIUS, 0.5 * KNOB_HEIGHT),
                       mass_kg=_drum_mass(KNOB_RADIUS, KNOB_HEIGHT, 2700.0), material="aluminium",
                       part_role="control-knob",
                       attributes={"shape": "drum", "drum_axis": list(AXIS),
                                   "drum_radius_m": KNOB_RADIUS, "drum_length_m": KNOB_HEIGHT,
                                   "pointer_angle_deg": angle_deg, **attributes})
    inner, outer, thick = SCALE_RING
    ring = MachinePart(f"{identity}.scale_{name}", "structural-member", (x, y, face_z + 0.5 * thick),
                       (outer, outer, 0.5 * thick), mass_kg=0.0005, material="white-enamel",
                       part_role="control-scale",
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": outer, "inner_radius_m": inner,
                                   "thickness_m": thick})
    a = math.radians(angle_deg)
    along, across = (math.sin(a), math.cos(a), 0.0), (math.cos(a), -math.sin(a), 0.0)
    reach = 0.5 * (0.15 + 0.9) * KNOB_RADIUS
    half = (0.0006, 0.5 * (0.9 - 0.15) * KNOB_RADIUS, 0.0004)
    pointer = MachinePart(f"{identity}.pointer_{name}", "structural-member",
                          (x + along[0] * reach, y + along[1] * reach,
                           face_z + KNOB_HEIGHT + half[2]), half, mass_kg=0.0001,
                          material="white-enamel", part_role="control-pointer",
                          attributes={"box_axes": [list(across), list(along), [0.0, 0.0, 1.0]],
                                      "pointer_angle_deg": angle_deg})
    # the pointer rides the knob; the scale ring is the knob's, on the fascia
    lines = [_contact(f"{identity}.knob_carries_pointer_{name}", part.identity, pointer.identity),
             _contact(f"{identity}.knob_scale_{name}", part.identity, ring.identity)]
    return [part, ring, pointer], lines
