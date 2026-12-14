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

The instrument stands on four rubber feet on y = 0 (FOOT_HEIGHT tall, its
ground anchor at their soles), its bottom pan at y = FOOT_HEIGHT, its front
panel's face at z = `depth` and its front centred on x = 0; the front panel
is FRONT_HALF of the instrument's own choosing, centred FOOT_HEIGHT +
FRONT_HALF[1] up, and the case behind it is OVERHANG smaller at the top
and sides. A seat on the top is where another instrument's feet stand.
"""
from __future__ import annotations

import math

from light_table_parts import AXIS, _box_mass, _contact, _drum_mass
from machines import MachinePart

SHEET = 0.0012
BORDER, BORDER_RADIUS, OVERHANG, LIP_DEPTH = 0.008, 0.014, 0.003, 0.008
WRAPPER_BEND, FLANGE, SCREW_PITCH = 0.004, 0.012, 0.07
#: the case's screws (fasteners.THREADS): 6-32 pan heads
CASE_SCREW_THREAD = "6-32"
#: the raised bevel round a control area: tighter corners
CONTROL_BEVEL = dict(width=0.005, height=0.006, radius=0.003, outside=0.001)
FASCIA_PAINT = "black_matte_paint"
FASCIA_THICKNESS = 0.004
KNOB_RADIUS, KNOB_HEIGHT = 0.0075, 0.012
SCALE_RING = (KNOB_RADIUS + 0.0008, KNOB_RADIUS + 0.0028, 0.0006)


#: rubber feet under the bottom pan, inset from its corners
FOOT_RADIUS, FOOT_HEIGHT, FOOT_INSET = 0.009, 0.008, 0.025


def front_y(front_half):
    """The front panel's centre height for a front of `front_half`."""
    return FOOT_HEIGHT + front_half[1]


#: the mains end's clearance over the back panel's foot
MAINS_FOOT_CLEAR = 0.0015


def mains_y():
    """The height of a back's mains end (inlet and rocker on one centre
    line): as low as the inlet's flange sits on the back panel, so a top
    flange or lip never meets it."""
    return FOOT_HEIGHT + SHEET + INLET_HALF[1] + MAINS_FOOT_CLEAR


def clear_mains_top(m):
    """`m`'s back taken down BACK_STYLES until its top flange clears every
    part of its mains end (inlet, rocker, ground block), in place."""
    ends = [p for p in m.parts if p.part_role in ("power-inlet", "ground-terminal-block")
            or p.identity.endswith((".power_bezel", ".power_switch"))]
    for style in BACK_STYLES[1:]:
        tops = [p for p in m.parts if p.attributes.get("hull") == "wrapper-flange"
                and "_top" in p.identity.rsplit(".", 1)[-1]]
        if not any(abs(e.position[0] - t.position[0]) < e.half_extent_m[0] + t.half_extent_m[0]
                   and e.position[1] + e.half_extent_m[1] > t.position[1] - t.half_extent_m[1]
                   for e in ends for t in tops):
            return m
        set_back(m, style)
    return m


def case_half(front_half, depth):
    """The case body's half extents behind a front panel of `front_half`."""
    return (front_half[0] - OVERHANG, front_half[1] - 0.5 * OVERHANG, depth)


#: a 3.5-inch floppy drive's bezel on a panel, and its slot
DRIVE_HALF = (0.046, 0.011)
SLOT_HALF = (0.032, 0.0018)


def floppy_drive(identity, x, y, face_z, media):
    """A 3.5-inch floppy drive in a panel whose face is at `face_z`: its
    bezel (the region a page loads a file through: `media` = {"kind",
    "accepts", "setting", "label"}), slot, eject button and busy lamp.
    (parts, lines); parts[0] is the bezel, the part a fascia holds."""
    bezel = MachinePart(
        f"{identity}.disk_drive", "structural-member", (x, y, face_z + 0.0015),
        (*DRIVE_HALF, 0.0015), mass_kg=0.02, material="beige-wrinkle-paint", part_role="media-drive",
        attributes={"media": dict(media),
                    "shape": "rounded-loft", "loft_normal": list(AXIS), "loft_u": [1.0, 0.0, 0.0],
                    "loft_half_m": list(DRIVE_HALF), "loft_radius_m": 0.002,
                    "loft_profile_m": [[0.0, 0.0], [0.0015, 0.003], [0.003, 0.003]],
                    "loft_cap": True,
                    "loft_hole_m": [0.0, 0.003, SLOT_HALF[0], SLOT_HALF[1], 0.0008]})
    slot = MachinePart(
        f"{identity}.disk_slot", "structural-member", (x, y + 0.003, face_z + 0.0005),
        (*SLOT_HALF, 0.0005), mass_kg=0.001, material="black_matte_paint", part_role="structure")
    eject = MachinePart(
        f"{identity}.disk_eject", "structural-member",
        (x + DRIVE_HALF[0] - 0.009, y - 0.005, face_z + 0.0035), (0.005, 0.0022, 0.0015),
        mass_kg=0.001, material="white-enamel", part_role="structure")
    lamp = MachinePart(
        f"{identity}.disk_busy_lamp", "structural-member",
        (x - DRIVE_HALF[0] + 0.008, y - 0.005, face_z + 0.0033), (0.0018, 0.0018, 0.0012),
        mass_kg=0.0005, material="lamp-lens-green", part_role="indicator",
        attributes={"shape": "drum", "drum_axis": list(AXIS), "drum_radius_m": 0.0018,
                    "drum_length_m": 0.0024,
                    "indicator": {"column": "disk_led_level", "event": "disk_read"}})
    lines = [_contact(f"{identity}.disk_drive_holds_{p.identity.rsplit('.', 1)[1]}",
                      bezel.identity, p.identity) for p in (slot, eject, lamp)]
    return [bezel, slot, eject, lamp], lines


#: a latching push button's square cap
BUTTON_HALF = (0.0075, 0.0075, 0.003)


#: a small push button's cap, for a narrow column (two stacked where one would stand)
SMALL_BUTTON_HALF = (0.0055, 0.0045, 0.0025)


def push_button(identity, name, x, y, face_z, attributes, *, latched=False, half=BUTTON_HALF):
    """A latching push button on a panel whose face is at `face_z`: a white
    square cap that stands proud when out and sits in when latched; its
    `attributes` declare what it controls (control_role, law_column or
    setting, control_positions (out, in), label_region)."""
    travel = 0.0 if latched else 0.0015
    return MachinePart(f"{identity}.button_{name}", "structural-member",
                       (x, y, face_z + half[2] + travel), half,
                       mass_kg=_box_mass(half, 1200.0), material="white-enamel",
                       part_role="control-button",
                       attributes={"panel_mount":{"face":"front", "window_half_m":half[:2]}, **attributes})


def law_board(identity, front_half, depth, law, *, controls=()):
    """The instrument's circuit board: an FR4 card on standoffs over the
    bottom pan, carrying the instrument's law ({"module", "stages", "rows"},
    modular_assembly's vocabulary) and the law columns its panel sets."""
    hx, _hy, hz = case_half(front_half, depth)
    half = (0.85 * hx, 0.0008, 0.7 * hz)
    return MachinePart(f"{identity}.board", "structural-member",
                       (0.0, FOOT_HEIGHT + SHEET + 0.008 + half[1], -0.1 * hz), half,
                       mass_kg=_box_mass(half, 1850.0), material="fr4-laminate",
                       part_role="circuit-board", attributes={"law": law, "controls": list(controls)})


def hull(identity, front_half, depth, *, opening=None):
    """The folded-sheet case: [bottom pan, front panel, wrapper, back panel,
    flanges..., screws..., feet...]. `opening` = (x, y, half_w, half_h,
    radius) in the instrument's frame leaves a window through the front
    panel. The bottom pan carries the ground anchor at the feet's soles, the
    wrapper the stacking seat on its top (both structural mounts, so a
    stacked instrument's anchor mates the seat below)."""
    import numpy as np
    from assembly_ports import PartPort
    hx, hy, hz = case_half(front_half, depth)
    fx, fy = front_half
    base = FOOT_HEIGHT
    pan = MachinePart(f"{identity}.case", "structural-member", (0.0, base + 0.5 * SHEET, 0.0),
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
        loft["loft_hole_m"] = [x, y - base - fy, w, h, r]
    front = MachinePart(f"{identity}.front_panel", "structural-member", (0.0, base + fy, hz),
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
        f"{identity}.wrapper", "structural-member", (0.0, base, 0.5 * (back + front_z)),
        (hx, 2 * hy, 0.5 * (front_z - back)), mass_kg=_box_mass((hx + hy, SHEET, hz), 7850.0),
        material="beige-wrinkle-paint", part_role="structure",
        attributes={"hull": "wrapper", "shape": "folded-sheet", "sheet_path_m": [list(q) for q in path],
                    "sheet_thickness_m": SHEET, "sheet_axis": list(AXIS),
                    "sheet_half_length_m": 0.5 * (front_z - back),
                    "sheet_bends": [[1, 7, r, 90.0], [8, 14, r, 90.0]],
                    "sheet_u": [1.0, 0.0, 0.0], "sheet_v": [0.0, 1.0, 0.0]})
    plate = MachinePart(
        f"{identity}.back_panel", "structural-member", (0.0, base + hy, back + 0.001),
        (hx - SHEET, hy - SHEET, 0.001), mass_kg=_box_mass((hx, hy, 0.001), 2700.0),
        material="aluminium", part_role="structure", attributes={"hull": "back-panel"})
    z = back - 0.5 * SHEET
    flanges = [MachinePart(f"{identity}.wrapper_flange_{side}", "structural-member", centre, half,
                           mass_kg=_box_mass(half, 7850.0), material="beige-wrinkle-paint",
                           part_role="structure", attributes={"hull": "wrapper-flange"})
               for side, centre, half in (
                   ("top", (0.0, base + 2 * hy - 0.5 * FLANGE, z), (hx, 0.5 * FLANGE, 0.5 * SHEET)),
                   # down to the pan: no gap below for a screw to hang off
                   ("left", (-hx + 0.5 * FLANGE, base + SIDE_LO + 0.5 * (2 * hy - FLANGE - SIDE_LO), z),
                    (0.5 * FLANGE, 0.5 * (2 * hy - FLANGE - SIDE_LO), 0.5 * SHEET)),
                   ("right", (hx - 0.5 * FLANGE, base + SIDE_LO + 0.5 * (2 * hy - FLANGE - SIDE_LO), z),
                    (0.5 * FLANGE, 0.5 * (2 * hy - FLANGE - SIDE_LO), 0.5 * SHEET)))]
    # screws through the flanges into the back panel, round its edge
    head_z = back - SHEET - 0.001
    across = max(int((2 * hx - 2 * FLANGE) // SCREW_PITCH), 1)
    spots = [(-hx + FLANGE + (2 * hx - 2 * FLANGE) * k / across, 2 * hy - 0.5 * FLANGE)
             for k in range(across + 1)]
    spots += [(side * (hx - 0.5 * FLANGE), y) for side in (-1, 1) for y in side_screw_heights(hy)]
    import fasteners
    screws = [fasteners.fastener(f"{identity}.back_screw_{k}", (x, base + y, head_z + 0.001),
                                 (0.0, 0.0, -1.0), thread=CASE_SCREW_THREAD, head="pan",
                                 material="steel-plate", mass_kg=0.002,
                                 attributes={"hull": "wrapper-screw", "service_fastener": "cover"})
              for k, (x, y) in enumerate(spots)]
    feet = []
    for k, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        feet.append(MachinePart(
            f"{identity}.foot_{k}", "structural-member",
            (sx * (hx - FOOT_INSET), 0.5 * base, sz * (hz - FOOT_INSET)),
            (FOOT_RADIUS, 0.5 * base, FOOT_RADIUS), mass_kg=0.004, material="black_felt",
            part_role="foot", attributes={"shape": "drum", "drum_axis": [0.0, -1.0, 0.0],
                                          "drum_radius_m": FOOT_RADIUS, "drum_length_m": base}))
    pan.ports.append(PartPort(f"{pan.identity}.contact", pan.identity, "structural-mount",
                              np.zeros(3), np.array((0.0, -1.0, 0.0)), hz, True,
                              role="ground-anchor"))
    wrapper.ports.append(PartPort(f"{wrapper.identity}.stack_seat", wrapper.identity,
                                  "structural-mount", np.array((0.0, base + 2 * hy, 0.0)),
                                  np.array((0.0, 1.0, 0.0)), hz, True, role="instrument-seat"))
    return [pan, front, wrapper, plate, *flanges, *screws, *feet]


#: a side flange runs from the pan (its sheet) up to the top flange
SIDE_LO = SHEET
#: a case screw's head clear of a flange's end
SCREW_EDGE = 0.0045


def side_screw_heights(hy, *, pitch=SCREW_PITCH, lo=SIDE_LO + SCREW_EDGE, top=FLANGE + SCREW_EDGE, head=0.012):
    """Heights (above the case's base) for the screws down a side flange that
    runs from SIDE_LO to 2*hy - FLANGE: every screw's head wholly on the
    flange (SCREW_EDGE from each end), at most `pitch` apart, and one in the
    middle when the flange is too short for two heads."""
    hi = 2 * hy - top
    if hi - lo < head:
        return [0.5 * (lo + hi)]
    n = max(int((hi - lo) // pitch), 1)
    return [lo + (hi - lo) * k / n for k in range(n + 1)]


def control_strip(half_widths, *, row_half_height, label_band, gap=0.005, inset=0.005):
    """Lay a one-row control strip out centred on its panel.

    `half_widths` are the items' half widths left to right (an item's is the
    larger of its body's and its label's), `gap` the clear space between
    neighbours and `inset` between the outer ones and the panel's edge on
    every side. The row sits on the panel's centre line with a band of
    `label_band` below it for the labels and the same band above, so the
    row is centred both ways. Returns the panel's half extents and each
    item's centre x, measured from the panel's centre."""
    width = sum(2.0 * h for h in half_widths) + gap * (len(half_widths) - 1)
    xs, left = [], -0.5 * width
    for h in half_widths:
        xs.append(left + h)
        left += 2.0 * h + gap
    return (0.5 * width + inset, inset + label_band + row_half_height), xs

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
                                   "panel_mount":{"face":"front", "drill_m":.0062},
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


#: a slide fader (a linear-motion potentiometer, as on a graphic equaliser):
#: its travel, the slot's half width, the cap (half width, half length along
#: the travel, height above the face) and the scale's tick marks
FADER_TRAVEL = 0.045
FADER_SLOT_HALF_WIDTH = 0.0011
FADER_CAP = (0.0055, 0.0040, 0.009)
FADER_TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)
#: an item's half width in a row of faders: the cap's, and the scale beside the slot
FADER_HALF_WIDTH = FADER_CAP[0] + 0.004
#: its half height on the panel: half the travel and half the cap past each end
FADER_HALF_HEIGHT = 0.5 * FADER_TRAVEL + FADER_CAP[1] + 0.001


def fader(identity, name, x, y, face_z, attributes, *, travel=FADER_TRAVEL, position=0.5):
    """A vertical slide fader on a fascia whose face is at `face_z`, its
    travel centred on (x, y): (parts, lines). Its parts: the slot (a black
    anodised strip on the face), the white scale ticks to the slot's left
    (the middle one long: the centre detent, 0 dB on a band's level), the
    stem through the slot and the aluminium cap riding on it with a white
    index line across its top. `position` is the cap's place along the
    travel, 0 at the bottom and 1 at the top; `attributes` declare what it
    sets (control_role, setting or law_column...), as a knob's do. The cap
    declares `control_travel_m`, `control_axis` (the direction position 1
    lies) and `control_position`; rack_control_pose.pose_fader moves it."""
    if not 0.0 <= position <= 1.0:
        raise ValueError(f"{identity}.fader_{name}: position {position} is off its travel")
    half_slot = 0.5 * travel + 0.0015
    slot = MachinePart(f"{identity}.fader_slot_{name}", "structural-member", (x, y, face_z + 0.0002),
                       (FADER_SLOT_HALF_WIDTH, half_slot, 0.0002), mass_kg=0.0005,
                       material="black_anodize", part_role="fader-slot",
                       attributes={"panel_mount":{"face":"front", "window_half_m":(FADER_SLOT_HALF_WIDTH,half_slot)}})
    ticks = []
    for k, at in enumerate(FADER_TICKS):
        long = abs(at - 0.5) < 1e-9
        half = (0.0022 if long else 0.0014, 0.0003, 0.0002)
        ticks.append(MachinePart(
            f"{identity}.fader_tick_{name}_{k}", "structural-member",
            (x - FADER_CAP[0] - 0.0005 - half[0], y + (at - 0.5) * travel, face_z + 0.0002), half,
            mass_kg=0.00001, material="white-enamel", part_role="control-scale"))
    cy = y + (position - 0.5) * travel
    stem = MachinePart(f"{identity}.fader_stem_{name}", "structural-member",
                       (x, cy, face_z + 0.002), (0.0008, 0.0012, 0.002), mass_kg=0.0003,
                       material="black_anodize", part_role="fader-stem")
    cap_half = (FADER_CAP[0], FADER_CAP[1], 0.5 * (FADER_CAP[2] - 0.004))
    cap = MachinePart(f"{identity}.fader_{name}", "structural-member",
                      (x, cy, face_z + 0.004 + cap_half[2]), cap_half,
                      mass_kg=_box_mass(cap_half, 2700.0), material="aluminium",
                      part_role="control-fader",
                      attributes={"control_travel_m": travel, "control_axis": [0.0, 1.0, 0.0],
                                  "control_position": position, **attributes})
    index = MachinePart(f"{identity}.fader_index_{name}", "structural-member",
                        (x, cy, face_z + FADER_CAP[2] + 0.0002), (FADER_CAP[0] - 0.0006, 0.0004, 0.0002),
                        mass_kg=0.00001, material="white-enamel", part_role="fader-index",
                        attributes={"control_position": position})
    lines = [_contact(f"{identity}.fader_stem_carries_cap_{name}", stem.identity, cap.identity),
             _contact(f"{identity}.fader_cap_carries_index_{name}", cap.identity, index.identity),
             _contact(f"{identity}.fader_slot_guides_{name}", slot.identity, stem.identity),
             *(_contact(f"{identity}.fader_scale_{name}_{k}", slot.identity, t.identity)
               for k, t in enumerate(ticks))]
    return [slot, cap, stem, index, *ticks], lines


# ---------------------------------------------------------------------
#  PANEL CONNECTORS
# ---------------------------------------------------------------------
#: a panel BNC jack: the nickel-plated bushing and its insulator
BNC_RADIUS, BNC_LENGTH = 0.0048, 0.011
#: a binding post (ground): its knurled cap
POST_RADIUS, POST_LENGTH = 0.0055, 0.014
#: an IEC power inlet's moulded shell
INLET_HALF = (0.01525, 0.01125, 0.004)   # a snap-in C14's flange, 30.5 x 22.5 mm
def bnc_jack(identity, name, x, y, z, normal, *, label, carries, flow, label_region=None,
             closure="", delay_frames=0):
    """A panel BNC socket at (x, y, z) on a face whose outward normal is
    `normal` (+Z the front, -Z the back): its bushing, and its centre pin
    and shield as contacts a cable's plug lands on. `carries` names the
    signal (output, sync, ref, ext_trigger, z_axis...), `flow` "out" or
    "in". An input's `closure` names the column it reads with nothing
    plugged in (a switched jack normalled to another input). An input's
    `delay_frames` says it reads its cable that many frames late (a tape
    monitor's return, whose playback head trails its record head): a cable
    into it may close a loop of machines. Returns the part."""
    import numpy as np
    from assembly_ports import PartPort
    n = np.asarray(normal, np.float64)
    centre = np.asarray((x, y, z), np.float64) + n * 0.5 * BNC_LENGTH
    attrs = {"shape": "drum", "drum_axis": n.tolist(), "drum_radius_m": BNC_RADIUS,
             "drum_length_m": BNC_LENGTH, "connector": "BNC", "connector_gender": "female",
             "carries": carries, "connector_flow": flow, "control_label": label}
    if abs(n[2]) > .999:
        attrs["panel_mount"] = {"face":"front" if n[2]>0. else "back", "drill_m":2*BNC_RADIUS+.0002}
    if label_region is not None:
        attrs["label_region"] = label_region
    if closure:
        attrs["closure"] = closure
    if delay_frames:
        attrs["delay_frames"] = int(delay_frames)
    part = MachinePart(f"{identity}.{name}", "structural-member", tuple(centre),
                       (BNC_RADIUS, BNC_RADIUS, 0.5 * BNC_LENGTH),
                       mass_kg=_drum_mass(BNC_RADIUS, BNC_LENGTH, 8900.0), material="steel-plate",
                       part_role="bnc-jack", attributes=attrs)
    tip = centre + n * 0.5 * BNC_LENGTH
    for k, (contact, role) in enumerate((("centre", "bnc-centre"), ("shield", "bnc-shield"))):
        part.ports.append(PartPort(f"{part.identity}.{contact}", part.identity, "signal-contact",
                                   tip + np.array((0.0, 0.0006 * k, 0.0)), n, 0.0005, False,
                                   fluid="signal", role=role))
    return part


#: a panel RCA (phono) socket: its barrel's radius and how far it stands off
#: the panel (connector_bin.rca_jack, the detailed drawing)
RCA_RADIUS, RCA_LENGTH = 0.0042, 0.0085
#: the colour code of an RCA socket's insulator: audio left white, right red;
#: component video red, green, blue; composite (and its kin) yellow
RCA_COLOURS = {"left": "white", "right": "red", "r": "red", "g": "green", "b": "blue", "key": "black",
               "y": "yellow"}


def rca_jack(identity, name, x, y, z, normal, *, label, carries, flow, colour="black",
             label_region=None, closure="", delay_frames=0):
    """A panel RCA socket at (x, y, z) on a face whose outward normal is
    `normal`, the consumer twin of `bnc_jack`: its barrel, insulator in the
    socket's `colour`, and its centre and shell as contacts a plug lands on
    (roles "rca-centre", "rca-shield"). Returns the part."""
    import numpy as np
    from assembly_ports import PartPort
    n = np.asarray(normal, np.float64)
    centre = np.asarray((x, y, z), np.float64) + n * 0.5 * RCA_LENGTH
    attrs = {"shape": "drum", "drum_axis": n.tolist(), "drum_radius_m": RCA_RADIUS,
             "drum_length_m": RCA_LENGTH, "connector": "RCA", "connector_gender": "female",
             "carries": carries, "connector_flow": flow, "control_label": label, "rca_colour": colour}
    if abs(n[2]) > .999:
        attrs["panel_mount"] = {"face":"front" if n[2]>0. else "back", "drill_m":2*RCA_RADIUS+.0002}
    if label_region is not None:
        attrs["label_region"] = label_region
    if closure:
        attrs["closure"] = closure
    if delay_frames:
        attrs["delay_frames"] = int(delay_frames)
    part = MachinePart(f"{identity}.{name}", "structural-member", tuple(centre),
                       (RCA_RADIUS, RCA_RADIUS, 0.5 * RCA_LENGTH),
                       mass_kg=_drum_mass(RCA_RADIUS, RCA_LENGTH, 8900.0), material="gold-plate",
                       part_role="rca-jack", attributes=attrs)
    tip = centre + n * 0.5 * RCA_LENGTH
    for k, (contact, role) in enumerate((("centre", "rca-centre"), ("shield", "rca-shield"))):
        part.ports.append(PartPort(f"{part.identity}.{contact}", part.identity, "signal-contact",
                                   tip + np.array((0.0, 0.0006 * k, 0.0)), n, 0.0005, False,
                                   fluid="signal", role=role))
    return part


#: a pair of loudspeaker spring clips: each clip's block (connector_bin.
#: spring_terminal: 12 mm deep, 16 tall), the pair's spacing across, the
#: wire hole below each clip's centre
SPRING_CLIP_DEPTH, SPRING_PAIR_PITCH, SPRING_HOLE_DROP = 0.012, 0.014, 0.0045


def speaker_terminal(identity, name, x, y, z, normal, *, label, carries, flow, label_region=None):
    """A loudspeaker terminal on a face at z (outward `normal`): a red (+)
    and a black (-) spring clip side by side on a moulded plate, each a
    contact a bare wire end is pushed into (roles "speaker-plus",
    "speaker-minus"). The plate is the terminal (`carries`, `flow`); returns
    its parts, the plate first."""
    import numpy as np
    import connector_bin as cbin
    from assembly_ports import PartPort
    n = np.asarray(normal, np.float64)
    n /= np.linalg.norm(n)
    up = np.array((0.0, 1.0, 0.0))
    across = np.cross(up, n)
    face = np.asarray((x, y, z), np.float64)
    attrs = {"connector": "spring-clip", "connector_gender": "female", "carries": carries,
             "connector_flow": flow, "control_label": label, "face_normal": n.tolist()}
    if label_region is not None:
        attrs["label_region"] = label_region
    half = np.abs(across) * (SPRING_PAIR_PITCH + 0.0005) + np.abs(up) * 0.0105 + np.abs(n) * 0.001
    plate = MachinePart(f"{identity}.{name}", "structural-member", tuple(face + n * 0.001), tuple(half.tolist()),
                        mass_kg=0.004, material="black-nylon", part_role="speaker-terminal", attributes=attrs)
    parts = [plate]
    for sign, pole, colour in ((-1.0, "plus", "red"), (1.0, "minus", "black")):
        at = face + across * (0.5 * sign * SPRING_PAIR_PITCH) + n * (0.002 + SPRING_CLIP_DEPTH)
        clip = cbin.spring_terminal(f"{plate.identity}_{pole}", at, n, up, colour=colour)
        parts += clip
        hole = at - up * SPRING_HOLE_DROP
        plate.ports.append(PartPort(f"{plate.identity}.{pole}", plate.identity, "signal-contact", hole, n,
                                    0.0012, False, fluid="signal", role=f"speaker-{pole}"))
    return parts


#: the detailed BNC (`detailed_bnc`), its dimensions from a panel jack of the
#: 31-10 family, z out from the panel face, r from the axis: the hex nut
#: (7/16" across flats, 2.4 thick, its outer edge chamfered); the shell
#: (3/8" thread under the nut, the 9.5 mm bayonet sleeve, its mouth
#: chamfered, its bore down to the dielectric); the PTFE dielectric standing
#: in the bore, recessed from the mouth; the gold socket contact in it; the
#: two bayonet lugs on the sleeve
BNC_NUT_ACROSS_FLATS, BNC_NUT_THICK = 0.0111, 0.0024
BNC_SLEEVE_R, BNC_BORE_R, BNC_BORE_FLOOR = 0.00475, 0.0041, 0.0060
BNC_DIELECTRIC = (0.0033, 0.0060, 0.0090)          # radius, from z, to z
BNC_SOCKET = (0.00075, 0.00045, 0.0075, 0.0088)    # outer r, bore r, from z, to z
BNC_LUG = (0.0006, 0.0012, 0.0090)                  # radius, length, at z


def _bnc_frame(axis):
    import numpy as np
    n = np.asarray(axis, np.float64)
    n = n / np.linalg.norm(n)
    across = np.array((1.0, 0.0, 0.0)) if abs(n[0]) < 0.9 else np.array((0.0, 1.0, 0.0))
    u = across - n * float(across @ n)
    return n, u / np.linalg.norm(u)


def detailed_bnc(doc):
    """`doc` (a machine's graph) with every BNC jack drawn as the turned
    connector it is: its own node becomes the nickel shell (a lathe; its
    identity, ports and declarations unchanged, so cables and pages find it
    as before), and the hex nut, the PTFE dielectric, the gold socket
    contact and the two bayonet lugs are added beside it as nodes of their
    own (`<jack>.nut`, `.dielectric`, `.socket`, `.lug_<k>`). The simple
    drum `bnc_jack` builds stays the default; this is the photograph's."""
    import copy

    import numpy as np
    from machines import Machine
    doc = copy.deepcopy(doc)
    extra = []
    for node in doc["nodes"]:
        if node.get("part_role") == "rca-jack" and node.get("shape") != "lathe":
            extra += _detailed_rca(node)
            continue
        if node.get("part_role") == "spring-terminal" and not node.get("spring_detailed"):
            extra += _detailed_spring(node)
            continue
        if node.get("part_role") != "bnc-jack" or node.get("shape") == "lathe":
            continue
        n, u = _bnc_frame(node["drum_axis"])
        length = float(node["drum_length_m"])
        centre = np.asarray(node["reference_position"], np.float64)
        face = centre - n * 0.5 * length                # the panel's face on the axis
        b = BNC_BORE_R
        node.update(shape="lathe", lathe_axis=n.tolist(), lathe_u=u.tolist(),
                    lathe_segments=40, material="nickel-plate", lathe_profile_m=[
                        [z - 0.5 * length, r] for z, r in (
                            (0.0, 0.0), (0.0, 0.00476), (BNC_NUT_THICK, 0.00476),
                            (BNC_NUT_THICK, BNC_SLEEVE_R), (length - 0.0004, BNC_SLEEVE_R),
                            (length, BNC_SLEEVE_R - 0.0003), (length, b + 0.0001),
                            (length - 0.0003, b), (BNC_BORE_FLOOR, b), (BNC_BORE_FLOOR, 0.0))])
        ident = node["identity"]
        corner = BNC_NUT_ACROSS_FLATS / math.sqrt(3.0)
        lathe = lambda name, profile, material, segments=40, **kw: MachinePart(  # noqa: E731
            f"{ident}.{name}", "structural-member", tuple(face.tolist()),
            (corner, corner, 0.5 * BNC_NUT_THICK), mass_kg=0.001, material=material,
            part_role="bnc-dress", attributes={"shape": "lathe", "lathe_axis": n.tolist(),
                                               "lathe_u": u.tolist(), "lathe_segments": segments,
                                               "lathe_profile_m": profile, **kw})
        t, c = BNC_NUT_THICK, 0.0006
        dr, d0, d1 = BNC_DIELECTRIC
        so, si, s0, s1 = BNC_SOCKET
        parts = [
            lathe("nut", [[0.0, 0.00476], [0.0, corner - c], [c, corner], [t - c, corner],
                          [t, corner - c], [t, 0.00476], [0.0, 0.00476]], "nickel-plate",
                  segments=6, lathe_smooth=False, lathe_phase_deg=30.0),
            lathe("dielectric", [[d0, 0.0], [d0, dr], [d1 - 0.0002, dr], [d1, dr - 0.0002],
                                 [d1, so + 0.0001], [s0, so + 0.0001], [s0, 0.0]], "ptfe"),
            lathe("socket", [[s0, 0.0], [s0, so], [s1 - 0.0002, so], [s1, so - 0.00015],
                             [s1, si], [s0 + 0.0003, si], [s0 + 0.0003, 0.0]], "gold-plate",
                  segments=24)]
        lug_r, lug_len, lug_z = BNC_LUG
        for k, side in enumerate((-1.0, 1.0)):
            out = u * side
            at = face + n * lug_z + out * (BNC_SLEEVE_R + 0.5 * lug_len - 0.0002)
            parts.append(MachinePart(
                f"{ident}.lug_{k}", "structural-member", tuple(at.tolist()),
                (lug_r, lug_r, 0.5 * lug_len), mass_kg=0.0001, material="nickel-plate",
                part_role="bnc-dress",
                attributes={"shape": "drum", "drum_axis": out.tolist(), "drum_radius_m": lug_r,
                            "drum_length_m": lug_len}))
        host = Machine(identity=ident, label="BNC dress", power="self-contained",
                       medium="mechanical", note="")
        host.parts = parts
        host.lines = [_contact(f"{ident}.nut_on_{p.identity.rsplit('.', 1)[1]}",
                               parts[0].identity, p.identity) for p in parts[1:]]
        graph = host.build_graph()
        placement = node.get("placement")
        for added in graph["nodes"]:
            if placement is not None:
                added["placement"] = placement
            extra.append(added)
        doc["edges"] = list(doc.get("edges", [])) + list(graph["edges"])
    doc["nodes"] = list(doc["nodes"]) + extra
    return doc


def _detailed_rca(node):
    """An RCA socket's drum made its barrel, and the nodes of its coloured
    insulator, centre socket and nut (connector_bin.rca_jack)."""
    import numpy as np
    import connector_bin as cbin
    from machines import Machine
    n = np.asarray(node["drum_axis"], np.float64)
    length = float(node["drum_length_m"])
    centre = np.asarray(node["reference_position"], np.float64)
    face = centre - n * 0.5 * length
    ident = node["identity"]
    barrel, *dress = cbin.rca_jack(ident, face, n, colour=node.get("rca_colour", "black"))
    node.update(shape="lathe", lathe_axis=barrel.attributes["lathe_axis"], lathe_u=barrel.attributes["lathe_u"],
                lathe_segments=barrel.attributes["lathe_segments"], material=barrel.material,
                lathe_profile_m=[[z - 0.5 * length, r] for z, r in barrel.attributes["lathe_profile_m"]])
    host = Machine(identity=ident, label="RCA dress", power="self-contained", medium="mechanical", note="")
    host.parts = dress
    host.lines = [_contact(f"{ident}.dress_{k}", dress[0].identity, p.identity) for k, p in enumerate(dress[1:])]
    out = host.build_graph()["nodes"]
    for added in out:
        if node.get("placement") is not None:
            added["placement"] = node["placement"]
    return out


def _detailed_spring(node):
    """A loudspeaker spring clip's block (connector_bin.spring_terminal) and
    the nodes of what a close look shows: the push lever's finger ridges and
    its pivot pin, the spring-steel strip behind the lever that clamps the
    wire, and the brass clamp plate at the back of the wire hole."""
    import numpy as np
    import connector_bin as cbin
    from machines import Machine
    v, u, a = (np.asarray(x, np.float64) for x in node["box_axes"])
    block = np.asarray(node["reference_position"], np.float64)
    front = block + a * 0.006                       # the clip's front face (spring_terminal's `at`)
    ident = node["identity"]
    node["spring_detailed"] = True
    dress = [cbin._box(f"{ident}.ridge_{k}", front + a * 0.0062 + u * (0.0030 + 0.0016 * k),
                       (0.0040, 0.00035, 0.00035), [v, u, a], "black-nylon") for k in range(3)]
    dress.append(cbin._lathe(f"{ident}.pivot", front + u * 0.0072 - v * 0.0050, v,
                             [[0.0, 0.0], [0.0, 0.0006], [0.0100, 0.0006], [0.0100, 0.0]], "nickel-plate"))
    dress.append(cbin._box(f"{ident}.spring", front + a * 0.0030 + u * 0.0005 + v * 0.0049,
                           (0.00025, 0.0035, 0.0025), [v, u, a], "nickel-plate"))
    dress.append(cbin._box(f"{ident}.clamp", front + a * 0.0002 - u * 0.0045, (0.0010, 0.0006, 0.0001),
                           [v, u, a], "brass"))
    host = Machine(identity=ident, label="spring clip dress", power="self-contained", medium="mechanical", note="")
    host.parts = dress
    host.lines = [_contact(f"{ident}.dress_{k}", dress[0].identity, p.identity) for k, p in enumerate(dress[1:])]
    out = host.build_graph()["nodes"]
    for added in out:
        if node.get("placement") is not None:
            added["placement"] = node["placement"]
    return out


def with_detailed_bnc(machine):
    """`machine` with its BNC jacks detailed (`detailed_bnc`)."""
    from modular_assembly import AssembledMachine
    return AssembledMachine(machine.identity, machine.label, machine.note,
                            detailed_bnc(machine.build_graph()))


def binding_post(identity, name, x, y, z, *, label, label_region=None):
    """A ground binding post on the front face (+Z): a banana plug or a bare
    wire lands on it."""
    import numpy as np
    from assembly_ports import PartPort
    attrs = {"shape": "drum", "drum_axis": list(AXIS), "drum_radius_m": POST_RADIUS,
             "drum_length_m": POST_LENGTH, "connector": "binding-post", "carries": "ground",
             "control_label": label}
    if label_region is not None:
        attrs["label_region"] = label_region
    part = MachinePart(f"{identity}.{name}", "structural-member", (x, y, z + 0.5 * POST_LENGTH),
                       (POST_RADIUS, POST_RADIUS, 0.5 * POST_LENGTH),
                       mass_kg=_drum_mass(POST_RADIUS, POST_LENGTH, 1200.0), material="pvc-insulation",
                       part_role="ground-post", attributes=attrs)
    part.ports.append(PartPort(f"{part.identity}.post", part.identity, "signal-contact",
                               np.asarray((x, y, z + POST_LENGTH)), np.asarray(AXIS, np.float64),
                               0.002, False, fluid="signal", role="chassis-ground"))
    return part


# ---------------------------------------------------------------------
#  THE GROUND TERMINALS
# ---------------------------------------------------------------------
#: a powered instrument's ground on its back: a two-way barrier strip, its
#: CHASSIS screw green (bonded inside to the inlet's protective-earth pin,
#: never optional) and its COMMON screw (the signal circuits' common), a
#: link bar across the two when the common is bonded. The strip's base, a
#: screw's pitch and its pan head, and the link
GROUND_BLOCK_HALF = (0.0135, 0.0065, 0.0025)
GROUND_SCREW_PITCH = 0.014
#: how a common may stand to its chassis: the link fitted; lifted (the link
#: out, the lift network across: 100 ohm in parallel with 47 nF, as studio
#: gear's GND LIFT); floating (the link out, the common isolated: its
#: insulation's 10 Mohm and the isolation's 100 pF, as a floating-output
#: generator's)
GROUND_MODES = ("linked", "lifted", "floating")
GROUND_LINK_OHM, GROUND_LIFT_OHM, GROUND_LIFT_F = 0.002, 100.0, 47e-9
GROUND_FLOAT_OHM, GROUND_FLOAT_F = 1e7, 100e-12
#: the chassis's bond to its inlet's earth pin (the green/yellow lead inside)
GROUND_BOND_OHM = 0.005
#: the line filter's Y capacitance, line to chassis: what leaks to earth
GROUND_LEAKAGE_F = 2.2e-9
MAINS_HZ = 60.0


def ground_common_components(mode):
    """The components between a common and its chassis, for each ground
    mode: [(kind, value)] in circuit_graph's kinds, all in parallel."""
    if mode == "linked":
        return [("resistor", GROUND_LINK_OHM)]
    if mode == "lifted":
        return [("resistor", GROUND_LIFT_OHM), ("capacitor", GROUND_LIFT_F)]
    if mode == "floating":
        return [("resistor", GROUND_FLOAT_OHM), ("capacitor", GROUND_FLOAT_F)]
    raise ValueError(f"ground mode {mode!r}: one of {GROUND_MODES}")


def ground_common_admittance(mode, frequency_hz=MAINS_HZ):
    """The admittance between a common and its chassis (complex siemens)."""
    w = 2.0 * math.pi * frequency_hz
    return sum(complex(1.0 / v, 0.0) if kind == "resistor" else complex(0.0, w * v)
               for kind, v in ground_common_components(mode))


def set_ground_mode(m, mode):
    """Set `m`'s ground terminals (a Machine with its block fitted) to
    `mode`, in place: the declaration, and the link bar fitted or taken
    out."""
    base = next((p for p in m.parts if p.part_role == "ground-terminal-block"), None)
    if base is None:
        raise ValueError(f"{m.identity}: no ground terminals")
    if mode not in GROUND_MODES:
        raise ValueError(f"{m.identity}: ground mode {mode!r}: one of {GROUND_MODES}")
    link_id = f"{m.identity}.ground_link"
    m.parts = [p for p in m.parts if p.identity != link_id]
    m.lines = [ln for ln in m.lines if link_id not in (ln.a, ln.b)]
    base.attributes["ground_terminals"]["mode"] = mode
    if mode == "linked":
        hz = GROUND_BLOCK_HALF[2]
        parts, lines = ground_block(m.identity, base.position[0], base.position[1],
                                    base.position[2] + hz, mode="linked")
        m.parts += [p for p in parts if p.identity == link_id]
        m.lines += [ln for ln in lines if link_id in (ln.a, ln.b)]
    return m


#: the terminals' screws (fasteners): CHASSIS the green earth screw (UL's:
#: a 10-32 slotted hex washer head), COMMON a 6-32 binding head
GROUND_SCREWS = {"chassis": ("10-32", "hex-washer", "slot"), "common": ("6-32", "binding", "combo")}


def _ground_screw(identity, name, x, y, z, material):
    """A terminal screw on a face at z looking -z, its square clamp plate
    under it (and the link's room between): (plate, head)."""
    import fasteners
    plate = MachinePart(f"{identity}.ground_{name}_plate", "structural-member", (x, y, z - 0.0003),
                        (0.0042, 0.0042, 0.0003), mass_kg=0.0003, material="nickel-plate",
                        part_role="ground-terminal")
    thread, head_style, drive = GROUND_SCREWS[name]
    head = fasteners.fastener(f"{identity}.ground_{name}_screw", (x, y, z - 0.0012), (0.0, 0.0, -1.0),
                              thread=thread, head=head_style, drive=drive, material=material,
                              part_role="ground-terminal", mass_kg=0.0008)
    return plate, head


def ground_block(identity, x, y, back_z, *, mode="linked", leakage_f=GROUND_LEAKAGE_F):
    """The ground terminal block on a back face at z = back_z (looking -z),
    centred on (x, y): (parts, lines). CHASSIS (green, left seen from behind)
    and COMMON, each an electrical contact a strap or a lead lands on
    (roles "ground-chassis" and "ground-common"); with `mode` "linked" the
    link bar across them. The base declares `ground_terminals`: the mode,
    the bond to the inlet's earth, the line filter's leakage capacitance."""
    import numpy as np
    from assembly_ports import PartPort
    if mode not in GROUND_MODES:
        raise ValueError(f"{identity}: ground mode {mode!r}: one of {GROUND_MODES}")
    hx, hy, hz = GROUND_BLOCK_HALF
    base = MachinePart(f"{identity}.ground_block", "structural-member", (x, y, back_z - hz),
                       (hx, hy, hz), mass_kg=_box_mass((hx, hy, hz), 1400.0),
                       material="pvc-insulation", part_role="ground-terminal-block",
                       attributes={"control_label": "GROUND", "face_normal": [0.0, 0.0, -1.0],
                                   "ground_terminals": {
                                       "mode": mode, "bond_ohm": GROUND_BOND_OHM,
                                       "leakage_f": float(leakage_f),
                                       "labels": {"chassis": "CHASSIS", "common": "COMMON"}}})
    face = back_z - 2 * hz
    barrier = MachinePart(f"{identity}.ground_barrier", "structural-member",
                          (x, y, face - 0.0015), (0.0006, hy, 0.0015), mass_kg=0.0002,
                          material="pvc-insulation", part_role="structure")
    parts, lines = [base, barrier], [_contact(f"{identity}.ground_block_barrier", base.identity,
                                              barrier.identity)]
    # seen from behind the instrument's +x is to the left: CHASSIS outboard (+x)
    for name, dx, material, role in (("chassis", 0.5, "green-earth-screw", "ground-chassis"),
                                     ("common", -0.5, "nickel-plate", "ground-common")):
        sx = x + dx * GROUND_SCREW_PITCH
        plate, head = _ground_screw(identity, name, sx, y, face, material)
        head.ports.append(PartPort(f"{head.identity}.contact", head.identity, "electrical-contact",
                                   np.asarray((sx, y, head.position[2] - head.half_extent_m[2])),
                                   np.asarray((0.0, 0.0, -1.0)), 0.002, False,
                                   fluid="electricity", role=role))
        parts += [plate, head]
        lines += [_contact(f"{identity}.ground_block_holds_{name}", base.identity, plate.identity),
                  _contact(f"{identity}.ground_{name}_clamps", plate.identity, head.identity)]
    if mode == "linked":
        link = MachinePart(f"{identity}.ground_link", "structural-member", (x, y, face - 0.0009),
                           (0.5 * GROUND_SCREW_PITCH + 0.0035, 0.0022, 0.0003), mass_kg=0.0004,
                           material="nickel-plate", part_role="ground-link")
        parts.append(link)
        lines.append(_contact(f"{identity}.ground_link_across", f"{identity}.ground_chassis_plate",
                              link.identity))
    return parts, lines


def _rear_boxes(m, back_z):
    """The boxes (x0, x1, y0, y1) every part standing off the back takes."""
    out = []
    for p in m.parts:
        z0, z1 = p.position[2] - p.half_extent_m[2], p.position[2] + p.half_extent_m[2]
        if z1 > back_z + 0.0005 or p.attributes.get("hull"):
            continue
        out.append((p.position[0] - p.half_extent_m[0], p.position[0] + p.half_extent_m[0],
                    p.position[1] - p.half_extent_m[1], p.position[1] + p.half_extent_m[1]))
    return out


def fit_ground_block(m, *, mode="linked"):
    """Fit `m`'s ground terminal block on its back, beside its mains inlet,
    in place: the nearest spot (left of the rocker, then over or under the
    inlet, then further out) whose box clears every other part on the back
    by 3 mm and stays on the back panel. Nothing changes on a machine with
    no inlet (it is not mains powered) or with its block already fitted."""
    inlet = next((p for p in m.parts if p.part_role == "power-inlet"), None)
    if inlet is None or any(p.part_role == "ground-terminal-block" for p in m.parts):
        return m
    back_z = inlet.position[2] + inlet.half_extent_m[2]
    panel = next((p for p in m.parts if p.attributes.get("hull") == "back-panel"), None)
    hx, hy, _hz = GROUND_BLOCK_HALF
    if panel is not None:
        px, py = panel.position[0], panel.position[1]
        pw, ph = panel.half_extent_m[0] - 0.004, panel.half_extent_m[1] - 0.004
    boxes = _rear_boxes(m, back_z)
    ix, iy = inlet.position[0], inlet.position[1]
    candidates = []
    for ring in range(1, 9):
        for dx, dy in ((-ROCKER_OFFSET - 0.03, 0.0), (0.0, 0.022), (0.0, -0.022),
                       (-ROCKER_OFFSET, 0.022), (-ROCKER_OFFSET, -0.022), (-ROCKER_OFFSET - 0.06, 0.0)):
            candidates.append((ix + dx * (1 + 0.5 * (ring - 1)) if dx else ix,
                               iy + dy * (1 + 0.25 * (ring - 1)) if dy else iy))
    clear = 0.003
    for x, y in candidates:
        if panel is not None and (abs(x - px) + hx > pw or abs(y - py) + hy > ph):
            continue
        if all(x + hx + clear < b[0] or x - hx - clear > b[1] or
               y + hy + clear < b[2] or y - hy - clear > b[3] for b in boxes):
            parts, lines = ground_block(m.identity, x, y, back_z, mode=mode)
            case = m.parts[0]
            m.parts += parts
            m.lines += [*lines, _contact(f"{m.identity}.case_to_ground_block", case.identity,
                                         parts[0].identity)]
            return m
    raise ValueError(f"{m.identity}: no room on its back for the ground terminals")


# ---------------------------------------------------------------------
#  RACK FORM
# ---------------------------------------------------------------------
#: EIA-310 rack: one unit, the panel's width, a panel's clearance under its
#: units' height, the rails' hole spacing across, and the opening between them
RACK_U, RACK_PANEL_WIDTH, RACK_CLEARANCE = 0.04445, 0.4826, 0.0008
RACK_HOLE_SPAN, RACK_OPENING = 0.4651, 0.450
#: a hole's height in its unit (the outer two of three: 1/4" and 1 1/2")
RACK_HOLES = (0.00635, 0.0381)
#: the rack's screws (fasteners.THREADS): 10-32, the US rail thread (M6 on
#: European rails)
RACK_SCREW_THREAD = "10-32"
#: half-rack panels meet with this gap at the rack's centre line
HALF_RACK_GAP = 0.0008


def rack_form(m, *, units=None, width=1.0, side=None):
    """The instrument `m` in its rack form, changed in place and returned:
    no feet and no stacking seat; its front panel widened to the rack panel
    (`width` 1: 19 inches, ears both sides; 0.5: half a rack, one ear on
    `side` "left" or "right", meeting its neighbour at the centre line) and
    `units` rack units tall less the clearance (fewest that hold the
    instrument's own front, when not given). The case behind and everything
    on the panel keep their places: the panel grows round them, centred on
    the instrument's own front. Each ear carries a rack screw at the outer
    holes of its bottom and top unit, and a `rack-ear` mount at its lowest
    hole for a rack's rail to take. The panel declares `rack` = {units,
    width, side, origin_m}: origin_m, where the rack's centre line crosses
    the bottom of the panel's lowest unit on its face."""
    import numpy as np
    from assembly_ports import PartPort
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    fx, fy = front.attributes["loft_half_m"]
    cx, cy, cz = front.position
    need = math.ceil((2 * fy + RACK_CLEARANCE) / RACK_U - 1e-9)
    units = need if units is None else units
    if units < need:
        raise ValueError(f"{m.identity}: its front is {2 * fy * 1000:.1f} mm tall; {units}U "
                         f"holds {(units * RACK_U - RACK_CLEARANCE) * 1000:.1f} mm")
    if width not in (1.0, 0.5) or (width == 0.5) != (side in ("left", "right")):
        raise ValueError(f"{m.identity}: rack width {width!r} side {side!r}: a full panel, "
                         "or half a rack with its ear's side")
    body = max(abs(p.position[0]) + p.half_extent_m[0] for p in m.parts
               if p.attributes.get("hull") == "wrapper")
    room = 0.5 * RACK_OPENING if width == 1.0 else 0.25 * RACK_OPENING
    if body > room:
        raise ValueError(f"{m.identity}: its case is {2 * body * 1000:.1f} mm wide; "
                         f"the rack's {'' if width == 1.0 else 'half '}opening holds {2 * room * 1000:.1f}")
    # the rack's centre line in the instrument's frame: a half-rack case sits
    # in the middle of its half of the opening
    out = {"left": -1.0, "right": 1.0}.get(side, 0.0)
    centre_x = cx - out * 0.25 * RACK_OPENING
    if width == 1.0:
        half_w, panel_x = 0.5 * RACK_PANEL_WIDTH, centre_x
    else:
        half_w = 0.25 * RACK_PANEL_WIDTH - 0.5 * HALF_RACK_GAP
        panel_x = centre_x + out * (0.5 * HALF_RACK_GAP + half_w)
    half_h = 0.5 * (units * RACK_U - RACK_CLEARANCE)
    bottom = cy - half_h - 0.5 * RACK_CLEARANCE
    hole = front.attributes.get("loft_hole_m")
    if hole is not None:
        for h in (hole if isinstance(hole[0], list) else [hole]):   # one opening, or several
            h[0] -= panel_x - cx
    front.position = (panel_x, cy, cz)
    front.half_extent_m = (half_w, half_h, front.half_extent_m[2])
    front.attributes["loft_half_m"] = [half_w, half_h]
    front.attributes["rack"] = {"units": units, "width": width, "side": side,
                                "origin_m": [centre_x, bottom, cz],
                                "case_front_m": [cx, cy, fx, fy], "label": m.label}
    # no feet, and nothing stands on it or under it
    feet = {p.identity for p in m.parts if p.part_role == "foot"}
    m.parts = [p for p in m.parts if p.identity not in feet]
    m.lines = [line for line in m.lines if line.a not in feet and line.b not in feet]
    for p in m.parts:
        p.ports = [q for q in p.ports if q.role not in ("ground-anchor", "instrument-seat")]
    # the ears: a rack screw in a cup washer at each outer hole (the lowest
    # unit's bottom hole and the highest's top: EIA-310's holes stand
    # 1/4", 7/8" and 1 1/2" up each unit), the mount at the lowest
    import fasteners
    ears = (-1.0, 1.0) if width == 1.0 else (out,)
    for sign in ears:
        x = centre_x + sign * 0.5 * RACK_HOLE_SPAN
        name = "left" if sign < 0 else "right"
        for k, y in enumerate((bottom + RACK_HOLES[0], bottom + (units - 1) * RACK_U + RACK_HOLES[1])):
            screw = fasteners.fastener(f"{m.identity}.rack_screw_{name}_{k}", (x, y, cz + 0.001),
                                       AXIS, thread=RACK_SCREW_THREAD, head="oval",
                                       washer="cup", material="nickel-plate", mass_kg=0.004,
                                       attributes={"service_fastener": "rack"})
            m.parts.append(screw)
            m.lines.append(_contact(f"{m.identity}.rack_screw_{name}_{k}_in_ear", front.identity,
                                    screw.identity))
        front.ports.append(PartPort(f"{front.identity}.rack_ear_{name}", front.identity,
                                    "structural-mount", np.array((x, bottom + RACK_HOLES[0], cz)),
                                    np.array((0.0, 0.0, -1.0)), 0.003, True, role="rack-ear"))
    return m


def mounted(m, mount):
    """`m` as built (`mount` None: its own size, on its feet) or in its rack
    form (`mount` = rack_form's keywords, {} for the fewest units); a
    mains-powered one with its ground terminals on its back
    (fit_ground_block)."""
    fit_ground_block(m)
    return m if mount is None else rack_form(m, **mount)


#: a rocker power switch's black bezel and its paddle
ROCKER_HALF, PADDLE_HALF = (0.0105, 0.0075, 0.003), (0.0085, 0.0055, 0.003)
#: the rocker sits this far left of the inlet, both on the back panel
ROCKER_OFFSET = 0.032


#: the mains a bench instrument is rated for (North American line)
MAINS_V, MAINS_HZ = 120.0, 60.0


#: an inlet's law ports on its cord (mains_inlet_law, power_strip_law): the
#: admittance its laws present, out; its inlet volts, in, a frame late (the
#: loop instrument -> strip -> instrument is primed by it)
INLET_LAW_PORTS = ({"name": "admittance", "carries": "inlet_admittance_s", "flow": "out"},
                   {"name": "supply", "carries": "mains_inlet_v", "flow": "in", "delay_frames": 1})


def power_inlet(identity, x, y, depth, *, rated_w, winding_volts=None):
    """The back panel's mains: [IEC inlet, rocker bezel, rocker] with the
    rocker ROCKER_OFFSET left of the inlet (the back seen from behind).

    The inlet is the instrument's law port on the rack's circuit: it carries
    mains_inlet_law, which publishes the instrument's load on its cord
    (`rated_w`, its nameplate draw at MAINS_V, as a conductance, plus the load
    of a secondary winding of `winding_volts` reflected through its turns)
    and reads back its inlet volts (INLET_LAW_PORTS). A winding's load is
    published by the law it feeds (incandescent_law's lamp_port); its volts,
    `lamp_voltage_v`, by the inlet's `winding` stage."""
    return [_iec_inlet(identity, x, y, depth, rated_w, winding_volts),
            *power_switch(identity, x - ROCKER_OFFSET, y, depth)]


def power_switch(identity, x, y, depth):
    """A rocker power switch on the back panel (its face at z = -depth): its
    bezel and the paddle, a two-position control on the instrument's
    `power` setting. A host runs the instrument's laws only while it is ON;
    OFF, the instrument has no process and what it outputs is silence."""
    bezel = MachinePart(f"{identity}.power_bezel", "structural-member",
                        (x, y, -depth - ROCKER_HALF[2]), ROCKER_HALF, mass_kg=0.004,
                        material="black_matte_paint", part_role="structure",
                        attributes={"panel_mount":{"face":"back", "window_half_m":PADDLE_HALF[:2]}})
    paddle = MachinePart(f"{identity}.power_switch", "structural-member",
                         (x, y, -depth - 2 * ROCKER_HALF[2] - 0.5 * PADDLE_HALF[2]), PADDLE_HALF,
                         mass_kg=0.002, material="white-enamel", part_role="control-button",
                         attributes={"control_role": "power", "control_label": "POWER",
                                     "control_positions": ["OFF", "ON"], "setting": "power",
                                     "power_switch": True, "face_normal": [0.0, 0.0, -1.0]})
    return [bezel, paddle]


def _iec_inlet(identity, x, y, depth, rated_w, winding_volts):
    """The IEC power inlet on the back panel (its face at z = -depth)."""
    import numpy as np
    from assembly_ports import PartPort
    hx, hy, hz = INLET_HALF
    part = MachinePart(f"{identity}.power_inlet", "structural-member", (x, y, -depth - hz),
                       INLET_HALF, mass_kg=0.02, material="pvc-insulation", part_role="power-inlet",
                       attributes={"connector": "IEC-60320-C14", "control_label": "MAINS",
                                   "face_normal": [0.0, 0.0, -1.0],
                                   "panel_mount":{"face":"back", "window_half_m":(.01375,.010)},
                                   "law": {"module": "mains_inlet_law",
                                           "stages": ["inlet", *(["winding"] if winding_volts else [])],
                                           "rows": "sample",
                                           "parameters": {"mains_volts": MAINS_V, "mains_rated_w": float(rated_w),
                                                          "winding_volts": float(winding_volts or 0.0)}},
                                   "law_ports": [dict(p) for p in INLET_LAW_PORTS]})
    part.ports += mains_contacts(part.identity, x, y, -depth - 2 * hz, -1.0, "input")
    return part


#: where an IEC coupler's contacts sit on its face: line and neutral side by
#: side, protective earth between and above them
MAINS_CONTACT_AT = {"line": (0.007, 0.0), "neutral": (-0.007, 0.0), "protective-earth": (0.0, 0.004)}


def mains_contacts(part, x, y, face_z, facing, side):
    """An IEC coupler's line, neutral and protective-earth contacts on a face
    at z = face_z looking along z `facing` (+1 or -1): ports of kind
    "electrical-contact", role "mains-<side>-<core>" (`side` "input" for an
    instrument's inlet, "output" for an outlet), the ends a mains cord
    (light_table_cabling.mains_lead) connects."""
    import numpy as np
    from assembly_ports import PartPort
    from light_table_cabling import MAINS_CORES
    return [PartPort(f"{part}.{core}", part, "electrical-contact",
                     np.asarray((x + facing * -MAINS_CONTACT_AT[core][0], y + MAINS_CONTACT_AT[core][1], face_z)),
                     np.asarray((0.0, 0.0, facing)), 0.002, False, fluid="electricity",
                     role=f"mains-{side}-{core}")
            for core in MAINS_CORES]


# ---------------------------------------------------------------------
#  A SLIM BACK
# ---------------------------------------------------------------------
#: a slim back's top flange: two tabs this long at the ends, nothing between
SLIM_END_TAB = 0.030


def slim_back(m):
    """`m`'s back made slim, in place: the wrapper's top flange cut back to
    two end tabs (SLIM_END_TAB long) and the screws along its top kept only
    on them, so the middle of the back is clear to its top edge for
    connectors; the side flanges and their screws hold it as before. A valid
    build for a back too packed for the full flange (connector_grid reaches
    for it only then). The back panel says so (`back` "slim"). Idempotent."""
    panel = next((p for p in m.parts if p.attributes.get("hull") == "back-panel"), None)
    top = next((p for p in m.parts if p.attributes.get("hull") == "wrapper-flange"
                and p.identity.endswith("_top")), None)
    if panel is None or top is None or back_style(m) != "full":
        return m
    (tx, ty, tz), (thx, thy, thz) = top.position, top.half_extent_m
    m.parts.remove(top)
    tabs = []
    for side in (-1, 1):
        half = (0.5 * SLIM_END_TAB, thy, thz)
        tab = MachinePart(f"{top.identity}_{'left' if side < 0 else 'right'}", "structural-member",
                          (tx + side * (thx - 0.5 * SLIM_END_TAB), ty, tz), half,
                          mass_kg=_box_mass(half, 7850.0), material=top.material, part_role="structure",
                          attributes={**top.attributes})
        tabs.append(tab)
    inner = thx - SLIM_END_TAB
    # in place: a caller may hold the lists (`m.parts += rear_grid(m, ...)`)
    _drop(m, [top.identity] + [p.identity for p in m.parts if p.attributes.get("hull") == "wrapper-screw"
                               and abs(p.position[1] - ty) < thy and abs(p.position[0] - tx) < inner])
    _hold(m, tabs)
    panel.attributes["back"] = "slim"
    return m


# ---------------------------------------------------------------------
#  BACK STYLES, FROM ROOMY TO PACKED
# ---------------------------------------------------------------------
#: the ladder connector_grid climbs when a back is too packed: the full
#: folded flange; "slim" (end tabs); "lip" (a 2 mm top lip, screws down the
#: sides only); "bezel" (no rear flanges: the panel is the back, the shell
#: of top and sides screwed into tapped rails behind it)
BACK_STYLES = ("full", "slim", "lip", "bezel")
#: a lip back's top return: enough to square the shell, carrying no screw
LIP_TOP = 0.002
#: a bezel back's side rails: aluminium bar inside each side of the shell,
#: behind the panel (x width, z depth), tapped across for the shell's screws
RAIL_W, RAIL_D = 0.009, 0.014
#: the least thread engaged in a tapped aluminium hole, per major diameter
ENGAGE_PER_D = 1.5


def back_style(m):
    panel = next((p for p in m.parts if p.attributes.get("hull") == "back-panel"), None)
    return None if panel is None else panel.attributes.get("back", "full")


def _hold(m, parts):
    """`parts` added to `m`, each held by the case (its bottom pan)."""
    pan = next(p for p in m.parts if p.attributes.get("hull") == "bottom-pan")
    m.parts += parts
    m.lines += [_contact(f"{pan.identity}_to_{p.identity.rsplit('.', 1)[1]}", pan.identity, p.identity)
                for p in parts]


def _drop(m, gone):
    gone = set(gone)
    m.parts[:] = [p for p in m.parts if p.identity not in gone]
    m.lines[:] = [ln for ln in m.lines if ln.a not in gone and ln.b not in gone]


def _top_flange(m):
    return [p for p in m.parts if p.attributes.get("hull") == "wrapper-flange"
            and "_top" in p.identity.rsplit(".", 1)[-1]]


def lip_back(m):
    """`m`'s back with its top flange cut to a LIP_TOP lip the full width,
    carrying no screw: the shell is held by the side flanges' screws alone
    (a rack unit's cover meets no load that would lift it), so the whole
    width of the back is clear to within the lip. Idempotent, in place."""
    panel = next((p for p in m.parts if p.attributes.get("hull") == "back-panel"), None)
    tops = _top_flange(m)
    if panel is None or not tops or back_style(m) in ("lip", "bezel"):
        return m
    full = next((p for p in tops if p.identity.endswith("_top")), None)
    ident = full.identity if full else tops[0].identity.rsplit("_", 1)[0]
    (px, _py, _pz), (phx, phy, _phz) = panel.position, panel.half_extent_m
    t = tops[0]
    y_top = t.position[1] + t.half_extent_m[1]
    hx = max(abs(p.position[0]) + p.half_extent_m[0] for p in tops)
    band = (y_top - FLANGE - 1e-4, y_top + 1e-4)
    screws = [p.identity for p in m.parts if p.attributes.get("hull") == "wrapper-screw"
              and band[0] <= p.position[1] <= band[1] and abs(p.position[0]) < hx - FLANGE + 1e-4]
    _drop(m, [p.identity for p in tops] + screws)
    half = (hx, 0.5 * LIP_TOP, t.half_extent_m[2])
    _hold(m, [MachinePart(f"{ident}", "structural-member",
                          (px, y_top - 0.5 * LIP_TOP, t.position[2]), half,
                          mass_kg=_box_mass(half, 7850.0), material=t.material,
                          part_role="structure", attributes={**t.attributes, "lip": True})])
    panel.attributes["back"] = "lip"
    return m


def bezel_back(m, *, fix="sides", thread=CASE_SCREW_THREAD):
    """`m`'s back with no rear flange at all: the back panel is the whole
    back (a bezel the shell of top and sides closes over), the shell held by
    screws into two aluminium rails behind the panel, one inside each side,
    tapped to at least ENGAGE_PER_D thread diameters. `fix` "sides": the
    screws go in through the shell's sides; "bottom": the shell's sides
    wrap under the pan and the screws go up into the rails from below.
    Every connector region then runs edge to edge. The shell's screws are
    flat (countersunk) heads, flush in a dimple pressed into the sheet: a
    rack's support rails run along a unit's sides (and it slides on its
    bottom), so nothing there may stand proud to catch. Idempotent, in place."""
    import fasteners
    if fix not in ("sides", "bottom"):
        raise ValueError(f"bezel fix {fix!r}: 'sides' or 'bottom'")
    panel = next((p for p in m.parts if p.attributes.get("hull") == "back-panel"), None)
    wrapper = next((p for p in m.parts if p.attributes.get("hull") == "wrapper"), None)
    if panel is None or wrapper is None or back_style(m) == "bezel":
        return m
    ident = wrapper.identity.rsplit(".", 1)[0]
    _drop(m, [p.identity for p in m.parts if p.attributes.get("hull") in ("wrapper-flange", "wrapper-screw")])
    (px, py, pz), (phx, phy, phz) = panel.position, panel.half_extent_m
    hx = phx + SHEET
    base = py - phy - SHEET
    behind = pz + phz                                  # the panel's inner face
    d, _ = fasteners.spec(thread)
    # a flat head's top stands this far over its seat: seat it that far in
    sink = fasteners.envelope(thread, "flat")[1]
    rails, screws = [], []
    rail_hy = phy - SHEET                              # the pan below, the shell's top above
    for side, name in ((-1, "left"), (1, "right")):
        rx = side * (phx - 0.5 * RAIL_W)
        half = (0.5 * RAIL_W, rail_hy, 0.5 * RAIL_D)
        rail = MachinePart(f"{ident}.shell_rail_{name}", "structural-member",
                           (rx, py, behind + 0.5 * RAIL_D), half, mass_kg=_box_mass(half, 2700.0),
                           material="aluminium", part_role="structure",
                           attributes={"hull": "shell-rail", "tapped": thread})
        rails.append(rail)
        if fix == "sides":
            depth = RAIL_W - 0.001                     # tapped across the bar, not through
            ys = side_screw_heights(phy + SHEET, lo=SHEET + 0.006, top=SHEET + 0.006)
            for k, y in enumerate(ys):
                screws.append(fasteners.fastener(
                    f"{ident}.shell_screw_{name}_{k}", (side * (hx - sink), base + y, behind + 0.5 * RAIL_D),
                    (side, 0.0, 0.0), thread=thread, head="flat", material="steel-plate", mass_kg=0.002,
                    attributes={"hull": "shell-screw", "service_fastener": "cover",
                                "into": rail.identity, "tapped_depth_m": depth,
                                "engaged_m": depth - 0.0005, "min_engaged_m": ENGAGE_PER_D * d, "flush": True, "dimple": True}))
        else:
            depth = 2 * rail_hy - 0.002
            screws.append(fasteners.fastener(
                f"{ident}.shell_screw_{name}", (rx, base - SHEET + sink, behind + 0.5 * RAIL_D),
                (0.0, -1.0, 0.0), thread=thread, head="flat", material="steel-plate", mass_kg=0.002,
                attributes={"hull": "shell-screw", "service_fastener": "cover", "into": rail.identity,
                            "tapped_depth_m": min(depth, 0.010), "engaged_m": min(depth, 0.010) - 0.0005,
                            "min_engaged_m": ENGAGE_PER_D * d, "flush": True, "dimple": True}))
    if fix == "bottom":
        wrap = 0.014                                   # the sides' return under the pan
        radius = WRAPPER_BEND
        cy = -SHEET + radius
        right = [[hx-radius+radius*math.cos(math.radians(a)), cy+radius*math.sin(math.radians(a))]
                 for a in range(-90, 1, 15)]
        left = [[-hx+radius+radius*math.cos(math.radians(a)), cy+radius*math.sin(math.radians(a))]
                for a in range(180, 271, 15)]
        path = [[hx-wrap,-SHEET], *right, *wrapper.attributes["sheet_path_m"][1:-1],
                *left, [-hx+wrap,-SHEET]]
        wrapper.attributes["sheet_path_m"] = path
        wrapper.attributes["sheet_bends"] = [
            [1, len(right), radius, 90.],
            *[[first+len(right),last+len(right),r,angle]
              for first,last,r,angle in wrapper.attributes["sheet_bends"]],
            [len(path)-1-len(left), len(path)-2, radius, 90.],
        ]
    _hold(m, rails + screws)
    panel.attributes["back"] = "bezel"
    panel.attributes["shell_fix"] = fix
    return m


def set_back(m, style, **kw):
    """`m`'s back built in `style` (BACK_STYLES; going down the ladder only:
    a flange cut away is not put back)."""
    order = BACK_STYLES.index(style)
    if BACK_STYLES.index(back_style(m) or "full") >= order:
        return m
    if style == "slim":
        return slim_back(m)
    return {"lip": lip_back, "bezel": bezel_back}[style](m, **kw)


# ---------------------------------------------------------------------
#  SIDE TAPS FOR CHASSIS SLIDES
# ---------------------------------------------------------------------
#: chassis slides' lengths (inches): a case at least as deep as the
#: shortest takes the longest that fits, and taps for it down each side
SLIDE_LENGTHS_IN = (12, 14, 16, 18, 20, 22, 24, 26, 28)
#: the inner member's holes (provisional: slide makers each publish their
#: own; this one's first hole 1" behind the front, then every 3", the last
#: 1" short of the member's end), and their thread, in self-clinching nuts
#: pressed in from outside, flush there, their bodies inside
SLIDE_FIRST, SLIDE_PITCH, SLIDE_TAP_THREAD = 0.0254, 0.0762, "10-32"
CLINCH_NUT = (0.0045, 0.0028)              # body radius, length inside


def slide_length(case_depth):
    """The longest chassis slide (m) a case `case_depth` deep takes, or
    None when it is shorter than the shortest."""
    fits = [n * 0.0254 for n in SLIDE_LENGTHS_IN if n * 0.0254 <= case_depth]
    return fits[-1] if fits else None


def fit_slide_taps(m):
    """`m`'s sides tapped for chassis slides when its case is deep enough
    (slide_length), in place: down each side at the case's middle height,
    a flush self-clinching nut at every hole of the inner member's pattern.
    Returns the slide's length, or None (and nothing changes)."""
    pan = next((p for p in m.parts if p.attributes.get("hull") == "bottom-pan"), None)
    panel = next((p for p in m.parts if p.attributes.get("hull") == "back-panel"), None)
    if pan is None or panel is None or any(p.attributes.get("hull") == "wrapper-tap" for p in m.parts):
        return None
    z_front = pan.position[2] + pan.half_extent_m[2]
    z_back = panel.position[2] - panel.half_extent_m[2]
    length = slide_length(z_front - z_back)
    if length is None:
        return None
    hx = panel.half_extent_m[0] + SHEET
    y = panel.position[1]
    zs = []
    z = z_front - SLIDE_FIRST
    while z >= z_front - length + SLIDE_FIRST - 1e-9:
        zs.append(z)
        z -= SLIDE_PITCH
    d, _ = __import__("fasteners").spec(SLIDE_TAP_THREAD)
    parts = []
    for side, sign in (("left", -1.0), ("right", 1.0)):
        for k, z in enumerate(zs):
            mouth = MachinePart(f"{m.identity}.slide_tap_{side}_{k}", "structural-member",
                                (sign * (hx + 0.00005), y, z), (0.00005, 0.5 * d, 0.5 * d), mass_kg=1e-6,
                                material="black_matte_paint", part_role="slide-tap",
                                attributes={"hull": "wrapper-tap", "shape": "drum", "drum_axis": [sign, 0.0, 0.0],
                                            "drum_radius_m": 0.5 * d, "drum_length_m": 0.0001,
                                            "slide_tap": {"thread": SLIDE_TAP_THREAD, "slide_m": length}})
            r, l = CLINCH_NUT
            nut = MachinePart(f"{m.identity}.slide_nut_{side}_{k}", "structural-member",
                              (sign * (hx - SHEET - 0.5 * l), y, z), (0.5 * l, r, r), mass_kg=0.001,
                              material="steel-plate", part_role="slide-tap",
                              attributes={"hull": "wrapper-tap", "shape": "drum", "drum_axis": [-sign, 0.0, 0.0],
                                          "drum_radius_m": r, "drum_length_m": l})
            parts += [mouth, nut]
    _hold(m, parts)
    front = next((p for p in m.parts if p.attributes.get("hull") == "front-panel"), None)
    if front is not None and front.attributes.get("rack") is not None:
        front.attributes["rack"]["slides_m"] = length
    return length


# ---------------------------------------------------------------------
#  THE CASE ON OR OFF
# ---------------------------------------------------------------------
#: what comes off with the cover: the folded wrapper (sides and top), its
#: rear flanges and the screws through them into the back panel
COVER_HULLS = ("wrapper", "wrapper-flange", "wrapper-screw", "shell-screw", "wrapper-grille", "wrapper-tap")


def _unit_of(identity):
    """A part's unit: its placement in a composed bench or rack (the identity
    before its last '/'), or "" in a machine on its own."""
    return identity.rsplit("/", 1)[0] if "/" in identity else ""


def case_open(doc, units=None):
    """`doc` (a machine's graph) with the covers off: every unit's (or only
    `units`', placements as compose names them, "" for a machine on its own)
    wrapper, flanges and their screws lifted away, the panel, chassis and
    everything inside left standing. Nothing stops a unit running open: it
    costs the triangles of everything now in sight, and its air is no longer
    its own. Each opened unit's bottom pan says so (`air_volume` "shared": its
    interior is one volume with what it stands in, the rack or the room), and
    `doc["case_open"]` lists the opened units. Idempotent."""
    import copy
    doc = copy.deepcopy(doc)
    wanted = None if units is None else {str(u) for u in units}
    gone, opened = set(), set(doc.get("case_open", ()))
    for n in doc["nodes"]:
        unit = _unit_of(n["identity"])
        if wanted is not None and unit not in wanted:
            continue
        if n.get("hull") in COVER_HULLS:
            gone.add(n["identity"])
            opened.add(unit)
    # and what a detail pass hung on them (a screw's washer: identity under its own)
    gone |= {n["identity"] for n in doc["nodes"] if any(n["identity"].startswith(g + ".") for g in gone)}
    doc["nodes"] = [n for n in doc["nodes"] if n["identity"] not in gone]
    doc["edges"] = [e for e in doc.get("edges", []) if e.get("a") not in gone and e.get("b") not in gone]
    for n in doc["nodes"]:
        if n.get("hull") == "bottom-pan" and _unit_of(n["identity"]) in opened:
            n["air_volume"] = "shared"
    doc["case_open"] = sorted(opened)
    return doc


def case_state(doc):
    """Each unit with a case in `doc` -> "open" or "closed"."""
    units = {_unit_of(n["identity"]) for n in doc["nodes"] if n.get("hull") == "bottom-pan"}
    opened = set(doc.get("case_open", ()))
    return {u: "open" if u in opened else "closed" for u in sorted(units)}


def with_case_open(machine, units=None):
    """`machine` with its covers off (`case_open`)."""
    from modular_assembly import AssembledMachine
    return AssembledMachine(machine.identity, machine.label, machine.note,
                            case_open(machine.build_graph(), units))
