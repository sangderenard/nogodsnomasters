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


def push_button(identity, name, x, y, face_z, attributes, *, latched=False):
    """A latching push button on a panel whose face is at `face_z`: a white
    square cap that stands proud when out and sits in when latched; its
    `attributes` declare what it controls (control_role, law_column or
    setting, control_positions (out, in), label_region)."""
    travel = 0.0 if latched else 0.0015
    return MachinePart(f"{identity}.button_{name}", "structural-member",
                       (x, y, face_z + BUTTON_HALF[2] + travel), BUTTON_HALF,
                       mass_kg=_box_mass(BUTTON_HALF, 1200.0), material="white-enamel",
                       part_role="control-button", attributes=dict(attributes))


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
                   ("left", (-hx + 0.5 * FLANGE, base + hy, z), (0.5 * FLANGE, hy - FLANGE, 0.5 * SHEET)),
                   ("right", (hx - 0.5 * FLANGE, base + hy, z), (0.5 * FLANGE, hy - FLANGE, 0.5 * SHEET)))]
    # screws through the flanges into the back panel, round its edge
    head_z = back - SHEET - 0.001
    across = max(int((2 * hx - 2 * FLANGE) // SCREW_PITCH), 1)
    up = int((2 * hy - 2 * FLANGE) // SCREW_PITCH)
    spots = [(-hx + FLANGE + (2 * hx - 2 * FLANGE) * k / across, 2 * hy - 0.5 * FLANGE)
             for k in range(across + 1)]
    spots += [(side * (hx - 0.5 * FLANGE), FLANGE + (2 * hy - 3 * FLANGE) * k / max(up, 1))
              for side in (-1, 1) for k in range(up + 1)]
    screws = [MachinePart(f"{identity}.back_screw_{k}", "structural-member", (x, base + y, head_z),
                          (0.0035, 0.0035, 0.001), mass_kg=0.002, material="steel-plate",
                          part_role="fastener",
                          attributes={"shape": "drum", "drum_axis": [0.0, 0.0, -1.0],
                                      "drum_radius_m": 0.0035, "drum_length_m": 0.002})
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
                       material="black_anodize", part_role="fader-slot")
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
INLET_HALF = (0.0135, 0.0105, 0.004)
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
#  RACK FORM
# ---------------------------------------------------------------------
#: EIA-310 rack: one unit, the panel's width, a panel's clearance under its
#: units' height, the rails' hole spacing across, and the opening between them
RACK_U, RACK_PANEL_WIDTH, RACK_CLEARANCE = 0.04445, 0.4826, 0.0008
RACK_HOLE_SPAN, RACK_OPENING = 0.4651, 0.450
#: a hole's height in its unit (the outer two of three: 1/4" and 1 1/2")
RACK_HOLES = (0.00635, 0.0381)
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
                                "origin_m": [centre_x, bottom, cz]}
    # no feet, and nothing stands on it or under it
    feet = {p.identity for p in m.parts if p.part_role == "foot"}
    m.parts = [p for p in m.parts if p.identity not in feet]
    m.lines = [line for line in m.lines if line.a not in feet and line.b not in feet]
    for p in m.parts:
        p.ports = [q for q in p.ports if q.role not in ("ground-anchor", "instrument-seat")]
    # the ears: a rack screw in a cup washer at each outer hole, the mount at the lowest
    ears = (-1.0, 1.0) if width == 1.0 else (out,)
    for sign in ears:
        x = centre_x + sign * 0.5 * RACK_HOLE_SPAN
        name = "left" if sign < 0 else "right"
        for k, y in enumerate((bottom + RACK_HOLES[0], bottom + (units - 1) * RACK_U + RACK_HOLES[1])):
            screw = MachinePart(f"{m.identity}.rack_screw_{name}_{k}", "structural-member",
                                (x, y, cz + 0.0025), (0.0045, 0.0045, 0.0015), mass_kg=0.004,
                                material="steel-plate", part_role="fastener",
                                attributes={"shape": "drum", "drum_axis": list(AXIS),
                                            "drum_radius_m": 0.0045, "drum_length_m": 0.003})
            m.parts.append(screw)
            m.lines.append(_contact(f"{m.identity}.rack_screw_{name}_{k}_in_ear", front.identity,
                                    screw.identity))
        front.ports.append(PartPort(f"{front.identity}.rack_ear_{name}", front.identity,
                                    "structural-mount", np.array((x, bottom + RACK_HOLES[0], cz)),
                                    np.array((0.0, 0.0, -1.0)), 0.003, True, role="rack-ear"))
    return m


def mounted(m, mount):
    """`m` as built (`mount` None: its own size, on its feet) or in its rack
    form (`mount` = rack_form's keywords, {} for the fewest units)."""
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
                        material="black_matte_paint", part_role="structure")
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
