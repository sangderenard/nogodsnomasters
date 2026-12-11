"""The powered speaker cabinet: a lab-style folded-sheet bookshelf cabinet, a
woofer and a tweeter on a black baffle, a VOLUME knob, and on the back a line
INPUT BNC and the mains inlet (law crt_speaker).

Its height is a parameter: left out, the cabinet is as tall as its baffle needs
to hold the knob, the woofer and the tweeter with GAP between each and at the
top; a taller cabinet shares the extra height among those gaps.

Each cone declares what moves it (`driver` = {"band", "column"}: the band
detector's envelope, 0 .. 1 of full travel), and the woofer what the page
plays out of the computer's speaker on this cabinet's side (`audio` =
{"column", "channel"}): the cabinet is the bench's audio output.
"""
from __future__ import annotations

import lab_instrument as lab
from light_table_parts import AXIS, _contact, _drum_mass, _machine
from machines import MachinePart

#: the cabinet's front half width, its depth; the baffle's margin
HALF_WIDTH, DEPTH, MARGIN = 0.125, 0.22, 0.012
#: (band, cone radius, surround width), bottom up
DRIVERS = (("woofer", 0.078, 0.012), ("tweeter", 0.026, 0.006))
CONE_DEPTH, CAP_RADIUS = 0.006, 0.4
#: the volume knob's centre above the baffle's bottom; the space between the
#: knob, each driver and the baffle's top
KNOB_Y, GAP = 0.035, 0.015


def _baffle_layout(baffle_height=None):
    """The baffle's height and each driver's centre above its bottom: the
    least height that holds them, or `baffle_height` with the extra shared
    among the gaps."""
    knob_top = KNOB_Y + lab.SCALE_RING[1]
    outer = [radius + surround for _band, radius, surround in DRIVERS]
    least = knob_top + sum(2.0 * r for r in outer) + GAP * (len(outer) + 1)
    if baffle_height is None:
        baffle_height = least
    if baffle_height < least - 1e-12:
        raise ValueError(f"a speaker baffle needs {least:.4f} m; {baffle_height:.4f} m was asked")
    gap = GAP + (baffle_height - least) / (len(outer) + 1)
    centres, y = [], knob_top
    for r in outer:
        y += gap + r
        centres.append(y)
        y += r
    return baffle_height, centres


def speaker_cabinet(channel, height=None):
    """A powered speaker on `channel` ("left" or "right"), `height` metres
    tall (feet to top), or when left out as tall as its baffle needs."""
    identity = "speaker-cabinet"
    inset = MARGIN + lab.BORDER
    baffle_height, centres = _baffle_layout(None if height is None
                                            else height - lab.FOOT_HEIGHT - 2.0 * inset)
    front_half = (HALF_WIDTH, 0.5 * baffle_height + inset)
    m = _machine(identity, "Powered speaker",
                 "A two-way powered speaker: woofer and tweeter driven by a built-in "
                 "amplifier, cheap band detectors moving its cones.")
    case, *hull = lab.hull(identity, front_half, DEPTH)
    fy = lab.front_y(front_half)
    baffle_half = (front_half[0] - MARGIN - lab.BORDER, front_half[1] - MARGIN - lab.BORDER)
    baffle, bevel = lab.control_area(identity, "baffle", (0.0, fy), baffle_half, DEPTH)
    baffle.material = "black_felt"
    face_z = DEPTH + lab.FASCIA_THICKNESS
    m.parts = [case, *hull, baffle, bevel,
               lab.law_board(identity, front_half, DEPTH, {"module": "crt_speaker",
                             "stages": ["speaker"], "rows": "sample"})]
    bottom = fy - baffle_half[1]
    front = []
    for (band, radius, surround), centre in zip(DRIVERS, centres):
        y = bottom + centre
        ring = MachinePart(f"{identity}.{band}_surround", "structural-member",
                           (0.0, y, face_z + 0.002), (radius + surround, radius + surround, 0.002),
                           mass_kg=_drum_mass(radius + surround, 0.004, 1100.0),
                           material="pvc-insulation",
                           part_role="structure",
                           attributes={"shape": "drum", "drum_axis": list(AXIS),
                                       "drum_radius_m": radius + surround, "drum_length_m": 0.004})
        driver = {"band": band, "column": band}
        if band == "woofer":
            driver["audio"] = {"column": "drive", "channel": channel}
        cone = MachinePart(f"{identity}.{band}", "structural-member",
                           (0.0, y, face_z + 0.004 + 0.5 * CONE_DEPTH),
                           (radius, radius, 0.5 * CONE_DEPTH),
                           mass_kg=_drum_mass(radius, 0.0005, 700.0), material="black_matte_paint",
                           part_role="speaker-driver",
                           attributes={"shape": "drum", "drum_axis": list(AXIS),
                                       "drum_radius_m": radius, "drum_length_m": CONE_DEPTH,
                                       "driver": driver})
        cap = MachinePart(f"{identity}.{band}_dust_cap", "structural-member",
                          (0.0, y, face_z + 0.004 + CONE_DEPTH + 0.001),
                          (CAP_RADIUS * radius, CAP_RADIUS * radius, 0.001),
                          mass_kg=_drum_mass(CAP_RADIUS * radius, 0.002, 700.0),
                          material="pvc-insulation", part_role="structure",
                          attributes={"shape": "drum", "drum_axis": list(AXIS),
                                      "drum_radius_m": CAP_RADIUS * radius, "drum_length_m": 0.002})
        front += [ring, cone, cap]
        m.lines += [_contact(f"{identity}.{band}_in_surround", ring.identity, cone.identity),
                    _contact(f"{identity}.{band}_cap", cone.identity, cap.identity)]
    # the volume knob, under the woofer
    kx, ky = 0.0, bottom + KNOB_Y
    knob, knob_lines = lab.knob(identity, "volume", kx, ky, face_z, {
        "control_role": "volume", "control_label": "VOLUME", "law_column": "volume",
        "control_step": 1.25, "control_multiplicative": True,
        "label_region": {"center_m": [kx, ky - lab.SCALE_RING[1] - 0.0015 - 0.0032, face_z + 0.0002],
                         "half_extent_m": [0.012, 0.0032], "normal": list(AXIS)}})
    front += knob
    m.lines += knob_lines
    # the back: the line input, the mains inlet
    hx, _hy, _hz = lab.case_half(front_half, DEPTH)
    back = [lab.bnc_jack(identity, "input", 0.0, fy + 0.1, -DEPTH, (0.0, 0.0, -1.0),
                         label="INPUT", carries="input", flow="in"),
            *lab.power_inlet(identity, hx - 0.03, lab.FOOT_HEIGHT + 0.04, DEPTH,
                              rated_w=40.0)]  # provisional nameplate, idling
    m.parts += [*front, *back]
    m.lines += [_contact(f"{identity}.baffle_holds_{p.identity.rsplit('.', 1)[1]}",
                         baffle.identity, p.identity)
                for p in front if p.identity.endswith(("_surround", "knob_volume"))]
    for part in (*hull, *back, baffle, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    lab.fit_ground_block(m)
    return m
