"""Recessed, set-and-forget adjusters: the controls a panel keeps out of
reach of knocks and hands, set with a screwdriver or a pen tip.

  recessed_trimmer  a multi-turn cermet trimmer (the 3296 size: a 9.5 mm
                    square body, 4.8 mm thick, 25 turns end to end) on a
                    small board behind the panel, its brass adjusting screw
                    5 mm back from a black nylon bushing in the panel's
                    access hole: a screwdriver reaches it, a finger does not.
                    Its slot turns with the setting (25 turns over the travel).
  recessed_dip      a DIP switch (2.54 mm pitch, red body, white rockers on
                    the 'ON' side as set) seen through a rectangular window
                    3 mm deep, set with a pen tip.

Drawn: the panels are drawn without holes, so each recess is drawn as a
well standing proud of the face (the trimmer's bushing WELL_M deep, the DIP's
window frame), its screw or rockers at the well's floor on the face; the
real depth behind the panel is recorded (`recessed_m`) for what reads it.

Both are controls (they carry law columns and labels) but never servo'd:
their roles are not automation.CONTROL_ROLES, so automation.fit leaves
them to the screwdriver. Each is built for any face: `out` the face's
outward normal, `up` the panel's up.
"""
import numpy as np

from connector_bin import _box, _lathe, _unit

TRIMMER_BODY = (0.0024, 0.00475, 0.00475)     # half: along, across, up (3296: 4.8 x 9.5 x 9.5 mm)
TRIMMER_TURNS = 25
RECESS_M = 0.005                                # the screw head's depth behind the panel face
WELL_M = 0.0016                                 # the drawn well: the bushing's height proud of the face
HOLE_R, BUSHING_R = 0.0017, 0.0032
DIP_PITCH = 0.00254
DIP_RECESS_M = 0.003


def _axes(out, up):
    a = _unit(out)
    v = _unit(np.asarray(up, float) - a * float(np.dot(up, a)))
    return a, np.cross(v, a), v


def recessed_trimmer(identity, at, out=(0.0, 0.0, -1.0), up=(0.0, 1.0, 0.0), *, column, label,
                     setting=0.5, minimum=0.0, maximum=1.0, units=""):
    """At `at` on a panel face whose outward normal is `out`: (parts).
    `setting` 0..1 of the trimmer's travel."""
    a, u, v = _axes(out, up)
    at = np.asarray(at, float)
    parts = []
    # the panel bushing: a black nylon ring standing 0.6 mm proud, its bore the access hole
    parts.append(_lathe(f"{identity}.bushing", at, a,
                        [(0.0, HOLE_R), (0.0, BUSHING_R), (WELL_M - 0.0003, BUSHING_R),
                         (WELL_M, BUSHING_R - 0.0004), (WELL_M, HOLE_R)], "black-nylon",
                        role="control-trimmer", control_role=column, law_column=column,
                        control_label=label, adjust="screwdriver", recessed_m=RECESS_M,
                        control_position=float(setting), control_range=[minimum, maximum],
                        control_units=units, control_turns=TRIMMER_TURNS,
                        label_region={"center_m": (at + v * (BUSHING_R + 0.0045) + a * 0.0002).tolist(),
                                      "half_extent_m": [0.006, 0.0022], "normal": a.tolist()}))
    # the bore's dark sleeve, down to the screw
    parts.append(_lathe(f"{identity}.bore", at, a, [(0.0, 0.0), (0.0, HOLE_R), (0.00005, HOLE_R),
                                                    (0.00005, 0.0)], "black-nylon", segments=20))
    # the trimmer: its body behind the screw, the screw head proud of it toward the hole
    body_c = at - a * (RECESS_M + 0.0004 + TRIMMER_BODY[0])
    parts.append(_box(f"{identity}.body", body_c, (TRIMMER_BODY[0], TRIMMER_BODY[1], TRIMMER_BODY[2]),
                      (a, u, v), "cable-band-blue", role="control-dress"))
    head = at + a * 0.00005                       # drawn at the well's floor (really RECESS_M behind)
    parts.append(_lathe(f"{identity}.screw", head, a, [(0.0, 0.0), (0.0, 0.00125), (0.00035, 0.00125),
                                                       (0.00045, 0.0011), (0.00045, 0.0)], "brass", segments=24))
    turn = 2 * np.pi * TRIMMER_TURNS * float(setting)
    slot_u = np.cos(turn) * u + np.sin(turn) * v
    parts.append(_box(f"{identity}.slot", head + a * 0.00046, (0.00003, 0.0011, 0.00018),
                      (a, slot_u, np.cross(a, slot_u)), "black-nylon", role="control-dress"))
    # its three pins down into a small board behind it
    board_c = body_c - a * (TRIMMER_BODY[0] + 0.0028) - v * 0.0
    parts.append(_box(f"{identity}.board", board_c, (0.0008, 0.0085, 0.0085), (a, u, v), "fr4-laminate",
                      role="control-dress"))
    for k in (-1, 0, 1):
        parts.append(_box(f"{identity}.pin_{k + 1}", body_c - a * (TRIMMER_BODY[0] + 0.0010) + u * k * 0.00254
                          - v * 0.0030, (0.0010, 0.00025, 0.00025), (a, u, v), "tinned-copper",
                          role="control-dress"))
    return parts


def recessed_dip(identity, at, out=(0.0, 0.0, -1.0), up=(0.0, 1.0, 0.0), *, column, label, bits):
    """A DIP switch of len(`bits`) positions in a window at `at`: (parts)."""
    a, u, v = _axes(out, up)
    at = np.asarray(at, float)
    n = len(bits)
    half_w = 0.5 * n * DIP_PITCH + 0.0012
    half_h = 0.0042
    parts = []
    # the window's frame: four black nylon bars round the opening
    frame = dict(role="control-dip", control_role=column, law_column=column, control_label=label,
                 adjust="pen tip", recessed_m=DIP_RECESS_M, control_positions=n,
                 control_bits=[int(b) for b in bits],
                 control_value=int(sum(int(b) << k for k, b in enumerate(bits))),
                 label_region={"center_m": (at + v * (half_h + 0.0045) + a * 0.0002).tolist(),
                               "half_extent_m": [half_w, 0.0022], "normal": a.tolist()})
    t, wall = 0.0009, 0.0006                       # the frame's bar width; half its height proud
    at = at + a * wall
    parts.append(_box(f"{identity}.window_top", at + v * (half_h + t), (wall, half_w + 2 * t, t),
                      (a, u, v), "black-nylon", **frame))
    for side, c in (("bottom", at - v * (half_h + t)), ("left", at - u * (half_w + t)),
                    ("right", at + u * (half_w + t))):
        h = (wall, half_w + 2 * t, t) if side == "bottom" else (wall, t, half_h)
        parts.append(_box(f"{identity}.window_{side}", c, h, (a, u, v), "black-nylon", role="control-dress"))
    # the switch body at the bottom of the recess, its rockers in a row
    body_c = at - a * (wall - 0.0002)              # drawn at the window's floor (really DIP_RECESS_M behind)
    parts.append(_box(f"{identity}.body", body_c, (0.0002, half_w, half_h), (a, u, v),
                      "cable-band-red", role="control-dress"))
    for k, b in enumerate(bits):
        x = (k - 0.5 * (n - 1)) * DIP_PITCH
        y = 0.0012 if b else -0.0012                   # ON is up
        parts.append(_box(f"{identity}.rocker_{k + 1}", body_c + a * 0.0004 + u * x + v * y,
                          (0.0002, 0.0006, 0.0010), (a, u, v), "white-enamel", role="control-dress"))
    return parts
