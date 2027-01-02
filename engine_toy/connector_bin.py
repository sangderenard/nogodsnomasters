"""A parts bin of connectors, cable side and panel side, male and female,
drawn as built to their real dimensions: for fun, and as the stock the
machines can be fitted from.

Every builder returns a list of MachineParts and takes where the part's
mating face is (`at`) and the axis it mates along: for a cable connector
`axis` runs from its mating end back toward its cable; for a panel one it
is the panel's outward normal, `at` on the panel's front face. Parts that
are not round take `up`, the direction their top faces.

    phone_plug / phone_jack    1/4" and 3.5 mm, TS (mono) and TRS (stereo)
    rca_plug / rca_jack        RCA (phono), with its colour ring
    banana_plug / banana_jack  4 mm, the plug stackable
    modular_plug / modular_jack  8P8C (RJ45, data) and 6P (RJ11, telephone)
    ring_terminal / spade_terminal  insulated crimp lugs, coloured by gauge
    wire_end                   bare wire for a screw: a neat closed loop or a
                               bent hook, tinned or bare, solid or stranded
    spring_terminal            a loudspeaker's push clip
    molex                      a pin-header housing engine: any family, rows,
                               columns, gender and pinout (molex docstring)

`parts_bin()` lays one of each out on a tray, the panel parts on a plate.
"""
from __future__ import annotations

import math

import numpy as np

from machines import MachinePart

IN = 0.0254


def _unit(v):
    v = np.asarray(v, np.float64)
    return v / np.linalg.norm(v)


def _across(axis, up=None):
    """A unit vector across `axis` (toward `up` where given)."""
    axis = _unit(axis)
    ref = np.asarray(up if up is not None else ((0.0, 1.0, 0.0) if abs(axis[1]) < 0.9 else (1.0, 0.0, 0.0)),
                     np.float64)
    u = ref - axis * float(np.dot(ref, axis))
    return _unit(u)


def _lathe(identity, at, axis, profile, material, role="connector-dress", segments=40, **attrs):
    """A turned part: `profile` [(z, r), ...] in metres, z along `axis` from
    `at`, traced from the axis at the back, out, forward and in."""
    at, axis = np.asarray(at, np.float64), _unit(axis)
    rmax = max(r for _z, r in profile)
    zs = [z for z, _r in profile]
    return MachinePart(identity, "structural-member", tuple(at.tolist()), (rmax, rmax, 0.5 * (max(zs) - min(zs))),
                       mass_kg=attrs.pop("mass_kg", 0.002), material=material, part_role=role,
                       attributes={"shape": "lathe", "lathe_axis": axis.tolist(), "lathe_u": _across(axis).tolist(),
                                   "lathe_segments": segments, "lathe_profile_m": [list(q) for q in profile],
                                   **attrs})


def _box(identity, centre, half, axes, material, role="connector-dress", **attrs):
    """A box with half extents `half` along the rows of `axes`."""
    return MachinePart(identity, "structural-member", tuple(np.asarray(centre, np.float64).tolist()), tuple(half),
                       mass_kg=attrs.pop("mass_kg", 0.001), material=material, part_role=role,
                       attributes={"box_axes": [list(map(float, a)) for a in axes], **attrs})


def _tube(identity, points, radius, material, role="connector-wire", sides=10, **attrs):
    """A wire swept along `points` (the drawing cable_bake.cable_mesh does)."""
    p = np.asarray(points, np.float64)
    c = p.mean(axis=0)
    half = np.maximum(0.5 * (p.max(axis=0) - p.min(axis=0)), radius)
    return MachinePart(identity, "structural-member", tuple(c.tolist()), tuple(half.tolist()), mass_kg=0.0005,
                       material=material, part_role=role,
                       attributes={"shape": "swept-tube", "sweep_points_m": (p - c).tolist(),
                                   "sweep_radius_m": radius, "sweep_sides": sides, **attrs})


def _frame(axis, up=None):
    """(along, up, side) for a part mating along `axis`."""
    a = _unit(axis)
    u = _across(a, up)
    return a, u, np.cross(a, u)


# ---------------------------------------------------------------------
#  PHONE PLUGS AND JACKS: 1/4" (6.35 mm) and 3.5 mm, TS and TRS
# ---------------------------------------------------------------------
#: the plug's contacts along it from the tip (fractions of the 1/4" pin's
#: 30.5 mm, which the 3.5 mm plug shares at its 14 mm): tip, its neck
#: groove, the insulators, the ring (TRS) and the sleeve
PHONE = {"1/4": {"r": 0.003175, "pin": 0.0305, "handle_r": 0.0060, "handle": 0.036},
         "3.5mm": {"r": 0.00175, "pin": 0.0140, "handle_r": 0.0032, "handle": 0.020}}


def phone_plug(identity, at, axis, *, size="1/4", poles=2, handle="nickel-plate"):
    """A phone plug, `poles` 2 (TS, mono) or 3 (TRS, stereo): its tip
    rounded over a neck groove, black insulators between the contacts, the
    sleeve back to the handle, and a straight barrel handle with a spring
    strain relief."""
    d = PHONE[size]
    r, pin = d["r"], d["pin"]
    s = pin / 0.0305
    tip_end, groove = 0.0070 * s, (0.0050 * s, 0.0062 * s)
    ins = 0.0016 * s
    parts = [_lathe(f"{identity}", at, axis,
                    [[0.0, 0.0], [0.0, 0.35 * r], [0.0008 * s, 0.85 * r], [0.0020 * s, r], [groove[0], r],
                     [groove[0] + 0.0003 * s, 0.75 * r], [groove[1], 0.75 * r], [groove[1] + 0.0003 * s, r],
                     [tip_end, r], [tip_end, 0.0]],
                    "nickel-plate", role="phone-plug", connector=f"phone-{size}",
                    connector_gender="male", poles=poles)]
    z = tip_end
    contacts = ["ring", "sleeve"] if poles == 3 else ["sleeve"]
    for k, name in enumerate(contacts):
        parts.append(_lathe(f"{identity}.insulator_{k + 1}", at, axis,
                            [[z, 0.0], [z, 0.97 * r], [z + ins, 0.97 * r], [z + ins, 0.0]], "black-nylon"))
        z += ins
        end = pin if name == "sleeve" else z + 0.0053 * s
        parts.append(_lathe(f"{identity}.{name}", at, axis, [[z, 0.0], [z, r], [end, r], [end, 0.0]],
                            "nickel-plate"))
        z = end
    hr, hl = d["handle_r"], d["handle"]
    parts.append(_lathe(f"{identity}.handle", at, axis,
                        [[pin, 0.0], [pin, 0.8 * hr], [pin + 0.0015 * s, hr], [pin + hl - 0.002 * s, hr],
                         [pin + hl, 0.75 * hr], [pin + hl, 0.0]], handle, segments=48,
                        lathe_lobes=[hr - 0.0002, 0.97] if size == "1/4" else None))
    # the strain relief: a close-wound spring, ridged
    z0, z1 = pin + hl, pin + hl + 0.6 * hl
    prof = [[z0, 0.0]]
    turns = 10
    for k in range(turns):
        za, zb = z0 + (z1 - z0) * k / turns, z0 + (z1 - z0) * (k + 1) / turns
        rr = 0.55 * hr - 0.25 * hr * k / turns
        prof += [[za, rr - 0.0002], [0.5 * (za + zb), rr], [zb, rr - 0.0002]]
    prof += [[z1, 0.0]]
    parts.append(_lathe(f"{identity}.spring", at, axis, prof, "steel-plate"))
    return parts


def phone_jack(identity, at, axis, *, size="1/4", poles=3):
    """A panel phone jack: the threaded bushing through the panel with its
    washer and hex nut on the front, the bore the plug goes into, and the
    open frame behind the panel with its spring contacts."""
    d = PHONE[size]
    r = d["r"]
    a, u, v = _frame(axis)
    at = np.asarray(at, np.float64)
    bush_r = 0.0048 if size == "1/4" else 0.0030       # 3/8"-32 or M6 bushing
    nut_flat = 0.0064 if size == "1/4" else 0.0040
    parts = [_lathe(f"{identity}", at, a,
                    [[0.0, r * 1.02], [0.0, bush_r], [0.0045, bush_r], [0.0052, bush_r - 0.0004],
                     [0.0052, r * 1.02]], "nickel-plate", role="phone-jack", connector=f"phone-{size}",
                    connector_gender="female", poles=poles),
             _lathe(f"{identity}.washer", at, a, [[0.0, bush_r], [0.0, bush_r + 0.002], [0.0006, bush_r + 0.002],
                                                   [0.0006, bush_r]], "nickel-plate"),
             _lathe(f"{identity}.nut", at, a, [[0.0006, bush_r], [0.0006, nut_flat / math.cos(math.pi / 6)],
                                               [0.0030, nut_flat / math.cos(math.pi / 6)], [0.0030, bush_r]],
                    "nickel-plate", segments=6, lathe_smooth=False)]
    # behind the panel: a phenolic-and-steel frame, the contact springs on it
    depth = 1.6 * d["pin"]
    parts.append(_box(f"{identity}.frame", at - a * (0.5 * depth + 0.0015), (0.002, 0.6 * depth, 0.5 * depth),
                      [v, u, a], "steel-plate"))
    for k in range(poles):
        parts.append(_box(f"{identity}.spring_{k + 1}", at - a * (0.4 * depth) + v * (0.004 + 0.0015 * k),
                          (0.0003, 0.002, 0.42 * depth), [v, u, a], "brass"))
    return parts


# ---------------------------------------------------------------------
#  RCA (PHONO)
# ---------------------------------------------------------------------
RCA_COLOURS = ("red", "white", "yellow", "black")


def rca_plug(identity, at, axis, *, colour="red"):
    """An RCA plug: the centre pin, the split shell that grips the jack's
    barrel, the body and its colour ring."""
    parts = [_lathe(f"{identity}", at, axis,
                    [[0.0, 0.0], [0.0, 0.0009], [0.0006, 0.0016], [0.0092, 0.0016], [0.0092, 0.0]],
                    "gold-plate", role="rca-plug", connector="RCA", connector_gender="male"),
             _lathe(f"{identity}.shell", at, axis,
                    [[0.0025, 0.0042], [0.0025, 0.0046], [0.0030, 0.0048], [0.0098, 0.0048], [0.0098, 0.0042]],
                    "gold-plate", segments=24, lathe_lobes=[0.0045, 0.88]),
             _lathe(f"{identity}.insulator", at, axis, [[0.0080, 0.0016], [0.0080, 0.0042], [0.0098, 0.0042],
                                                        [0.0098, 0.0016]], "ptfe"),
             _lathe(f"{identity}.body", at, axis,
                    [[0.0098, 0.0], [0.0098, 0.0052], [0.0104, 0.0058], [0.0330, 0.0058], [0.0360, 0.0042],
                     [0.0400, 0.0034], [0.0400, 0.0]], "nickel-plate", segments=48)]
    parts.append(_lathe(f"{identity}.band", at, axis, [[0.0300, 0.0057], [0.0300, 0.0062], [0.0335, 0.0062],
                                                       [0.0335, 0.0057]], f"cable-band-{colour}"))
    return parts


def rca_jack(identity, at, axis, *, colour="red"):
    """A panel RCA jack: the barrel standing off the panel, its centre
    socket in a coloured insulator, the bushing's nut and its washer."""
    return [_lathe(f"{identity}", at, axis,
                   [[0.0, 0.0034], [0.0, 0.0042], [0.0080, 0.0042], [0.0085, 0.0038], [0.0085, 0.0034]],
                   "gold-plate", role="rca-jack", connector="RCA", connector_gender="female"),
            _lathe(f"{identity}.insulator", at, axis, [[0.0, 0.0010], [0.0, 0.0034], [0.0070, 0.0034],
                                                       [0.0070, 0.0010]], f"cable-band-{colour}"),
            _lathe(f"{identity}.socket", at, axis, [[0.0, 0.0006], [0.0, 0.0010], [0.0068, 0.0010],
                                                    [0.0068, 0.0006]], "gold-plate"),
            _lathe(f"{identity}.nut", at, axis, [[0.0, 0.0042], [0.0, 0.0065], [0.0025, 0.0065], [0.0025, 0.0042]],
                   "nickel-plate", segments=6, lathe_smooth=False)]


# ---------------------------------------------------------------------
#  BANANA
# ---------------------------------------------------------------------
def banana_plug(identity, at, axis, *, colour="red"):
    """A 4 mm stackable banana plug: the sprung pin, bulging where its leaf
    spring grips, the collar, the insulated body and the socket in its back
    another plug stacks into."""
    pin = [[0.0, 0.0], [0.0, 0.0011], [0.0010, 0.0017], [0.0040, 0.00215], [0.0120, 0.00215],
           [0.0160, 0.00195], [0.0190, 0.0020], [0.0190, 0.0]]
    return [_lathe(f"{identity}", at, axis, pin, "nickel-plate", role="banana-plug", connector="banana-4mm",
                   connector_gender="male", segments=24, lathe_lobes=[0.0021, 0.93]),
            _lathe(f"{identity}.collar", at, axis, [[0.0190, 0.0], [0.0190, 0.0034], [0.0215, 0.0034],
                                                    [0.0215, 0.0]], "nickel-plate"),
            _lathe(f"{identity}.body", at, axis,
                   [[0.0215, 0.0020], [0.0215, 0.0040], [0.0225, 0.0045], [0.0420, 0.0045], [0.0440, 0.0040],
                    [0.0440, 0.0020]], f"cable-band-{colour}", segments=48),
            _lathe(f"{identity}.stack_socket", at, axis, [[0.0300, 0.0], [0.0300, 0.0020], [0.0441, 0.0020],
                                                          [0.0441, 0.0]], "nickel-plate")]


def banana_jack(identity, at, axis, *, colour="red"):
    """A panel 4 mm banana socket: its insulated shoulder in the panel's
    colour code, the socket's mouth, and the nut behind."""
    return [_lathe(f"{identity}", at, axis,
                   [[0.0, 0.0020], [0.0, 0.0050], [0.0060, 0.0050], [0.0068, 0.0042], [0.0068, 0.0020]],
                   f"cable-band-{colour}", role="banana-jack", connector="banana-4mm", connector_gender="female"),
            _lathe(f"{identity}.socket", at, axis, [[-0.0150, 0.0020], [-0.0150, 0.0026], [0.0066, 0.0026],
                                                    [0.0066, 0.0020]], "nickel-plate"),
            _lathe(f"{identity}.nut", at, axis, [[-0.0060, 0.0026], [-0.0060, 0.0050], [-0.0030, 0.0050],
                                                 [-0.0030, 0.0026]], "nickel-plate", segments=6, lathe_smooth=False)]


# ---------------------------------------------------------------------
#  MODULAR (RJ45 data, RJ11 telephone)
# ---------------------------------------------------------------------
#: positions -> (plug width, contacts fitted by default)
MODULAR = {8: (0.01168, 8), 6: (0.00965, 4), 4: (0.00770, 4)}
MODULAR_HEIGHT, MODULAR_LENGTH = 0.0066, 0.0210


def modular_plug(identity, at, axis, up, *, positions=8, contacts=None, boot="grey"):
    """A modular plug (8P8C, RJ45; 6P4C, RJ11): its clear body, the gold
    contact blades across its nose, the latch springing off its top and a
    moulded boot."""
    a, u, v = _frame(axis, up)
    w, fitted = MODULAR[positions]
    contacts = fitted if contacts is None else contacts
    at = np.asarray(at, np.float64)
    h, L = MODULAR_HEIGHT, MODULAR_LENGTH
    parts = [_box(f"{identity}", at + a * (0.5 * L), (0.5 * w, 0.5 * h, 0.5 * L), [v, u, a], "clear-polycarbonate",
                  role="modular-plug", connector=f"{positions}P{contacts}C", connector_gender="male")]
    pitch = 0.001016 if positions == 8 else 0.001016
    first = -(positions - 1) * 0.5 * pitch
    lo = (positions - contacts) // 2
    for k in range(lo, lo + contacts):
        parts.append(_box(f"{identity}.contact_{k + 1}", at + a * 0.0025 + u * (0.5 * h - 0.0003) + v * (first + k * pitch),
                          (0.00015, 0.0004, 0.0020), [v, u, a], "gold-plate"))
    # the latch: a tongue rising from the nose back over the body
    tilt = math.radians(14)
    la = _unit(a * math.cos(tilt) + u * math.sin(tilt))
    lu = np.cross(v, la)
    parts.append(_box(f"{identity}.latch", at + a * 0.010 + u * (0.5 * h + 0.0011), (0.0022, 0.0004, 0.0075),
                      [v, lu, la], "clear-polycarbonate"))
    parts.append(_box(f"{identity}.boot", at + a * (L + 0.008), (0.5 * w + 0.0006, 0.5 * h + 0.0006, 0.008),
                      [v, u, a], f"cable-band-{boot}"))
    return parts


def modular_jack(identity, at, axis, up, *, positions=8, leds=True):
    """A panel modular jack: the shielded housing with its opening (walls
    round a dark mouth), the contact fingers, and the two LEDs a data port
    carries."""
    a, u, v = _frame(axis, up)
    w, _ = MODULAR[positions]
    at = np.asarray(at, np.float64)
    W, H, D = w + 0.0045, 0.0135, 0.0210
    wall = 0.0012
    parts = [_box(f"{identity}", at - a * (0.5 * D), (0.5 * W, 0.5 * H, 0.5 * D), [v, u, a], "nickel-plate",
                  role="modular-jack", connector=f"{positions}P", connector_gender="female")]
    mouth = (0.5 * w + 0.0002, 0.5 * MODULAR_HEIGHT + 0.0005)
    parts.append(_box(f"{identity}.mouth", at - a * 0.0001, (mouth[0], mouth[1], 0.0002), [v, u, a], "black-nylon"))
    parts.append(_box(f"{identity}.latch_slot", at - a * 0.0001 + u * (mouth[1] + 0.0010), (0.0024, 0.0010, 0.0002),
                      [v, u, a], "black-nylon"))
    if leds:
        for side, mat in ((-1, "led-lens-green-off"), (1, "led-lens-amber-off")):
            parts.append(_box(f"{identity}.led_{'left' if side < 0 else 'right'}",
                              at + v * side * (0.5 * W - 0.0022) - u * (0.5 * H - 0.0018), (0.0012, 0.0009, 0.0004),
                              [v, u, a], mat))
    del wall
    return parts


# ---------------------------------------------------------------------
#  IBM DATA CONNECTOR (IBM Cabling System Type 1, Token Ring)
# ---------------------------------------------------------------------
#: the connector's square face, its body behind the face, and the raised half (the tongue) that makes it
#: hermaphroditic: any two mate face to face, one turned half a turn
IBM_DC = {"face": 0.0330, "nose": 0.0040, "body": 0.0270, "tongue": 0.0030, "relief": 0.0260}


def _ibm_face(identity, face, a, u, v, material):
    """The mating face, `face` its centre and `a` pointing back into the body:
    the nose, the tongue on its upper half with the two pairs' gold contacts
    across it, the two shorting bars in the recess under it (they close the
    ring when nothing is plugged in), and the locking sleeve's side latches."""
    W, n, t = IBM_DC["face"], IBM_DC["nose"], IBM_DC["tongue"]
    parts = [_box(f"{identity}.nose", face + a * (0.5 * n), (0.5 * W - 0.0020, 0.5 * W - 0.0020, 0.5 * n), [v, u, a],
                  material),
             _box(f"{identity}.tongue", face - a * (0.5 * t) + u * (0.25 * W - 0.0005),
                  (0.5 * W - 0.0045, 0.25 * W - 0.0015, 0.5 * t), [v, u, a], material)]
    for k, (dv, mat) in enumerate(((-0.0090, "gold-plate"), (-0.0035, "gold-plate"), (0.0035, "gold-plate"),
                                   (0.0090, "gold-plate"))):
        parts.append(_box(f"{identity}.contact_{k + 1}", face - a * (t + 0.0002) + u * (0.25 * W - 0.0005) + v * dv,
                          (0.0011, 0.0024, 0.0003), [v, u, a], mat))
    for k, dv in enumerate((-0.0062, 0.0062)):
        parts.append(_box(f"{identity}.shorting_bar_{k + 1}", face - a * 0.0003 - u * (0.25 * W - 0.0010) + v * dv,
                          (0.0042, 0.0006, 0.0003), [v, u, a], "nickel-plate"))
    for side in (-1, 1):
        parts.append(_box(f"{identity}.latch_{'left' if side < 0 else 'right'}",
                          face + a * 0.0030 + v * side * (0.5 * W + 0.0010), (0.0010, 0.0090, 0.0050), [v, u, a],
                          material))
    return parts


def ibm_data_connector(identity, at, axis, up, *, mount="cable", colour="black", flange=True, relief=None):
    """The IBM Data Connector: a square hermaphroditic connector, any two of
    which mate (one turned over), its four contacts in two pairs and two
    shorting bars that close the ring behind an unplugged port.
    `mount` "cable": `at` its face, `axis` back into its cable, with the
    moulded strain relief behind it; "panel": `at` on the panel's front face,
    `axis` the panel's outward normal, the face standing proud of a square
    flange held by two screws (`flange` False: set straight into a housing, as
    a hub's ports are). `relief` the cable's strain relief length (a cramped
    run takes a short one)."""
    material = {"black": "black-nylon", "ivory": "ivory-nylon"}[colour]
    at = np.asarray(at, np.float64)
    W, n, L = IBM_DC["face"], IBM_DC["nose"], IBM_DC["body"]
    if mount == "cable":
        a, u, v = _frame(axis, up)
        face = at
    elif mount == "panel":
        out, u, v = _frame(axis, up)
        a = -out
        face = at + out * 0.0080
    else:
        raise ValueError(f"an IBM Data Connector mounts on a cable or a panel, not {mount!r}")
    parts = [_box(f"{identity}", face + a * (n + 0.5 * L), (0.5 * W, 0.5 * W, 0.5 * L), [v, u, a], material,
                  role="ibm-data-connector", connector="IBM-DC", connector_gender="hermaphroditic",
                  connector_mount=mount)]
    parts += _ibm_face(identity, face, a, u, v, material)
    parts.append(_box(f"{identity}.release", face + a * (n + 0.0060) + u * (0.5 * W + 0.0006), (0.0050, 0.0006, 0.0040),
                      [v, u, a], "nickel-plate"))
    if mount == "cable":
        R = IBM_DC["relief"] if relief is None else relief
        parts.append(_lathe(f"{identity}.relief", face + a * (n + L), a,
                            [[0.0, 0.0], [0.0, 0.0095], [0.4 * R, 0.0080], [R, 0.0050], [R, 0.0]], material,
                            segments=24))
    elif flange:
        F = 0.5 * W + 0.0070
        parts.append(_box(f"{identity}.flange", at + out * 0.0012, (F, F, 0.0012), [v, u, out], "beige-wrinkle-paint"))
        for side in (-1, 1):
            parts.append(_lathe(f"{identity}.screw_{'left' if side < 0 else 'right'}",
                                at + out * 0.0024 + v * side * (F - 0.0040), out,
                                [[0.0, 0.0], [0.0, 0.0023], [0.0012, 0.0021], [0.0016, 0.0], ], "nickel-plate",
                                segments=16))
    return parts


# ---------------------------------------------------------------------
#  CRIMP LUGS
# ---------------------------------------------------------------------
#: insulation colour by wire gauge, as every maker codes it
LUG_GAUGE = {"22-18": ("red", 0.0018), "16-14": ("blue", 0.0023), "12-10": ("yellow", 0.0030)}
STUDS = {"#6": 0.0036, "#8": 0.0042, "#10": 0.0050, "1/4": 0.0066}


def _lug_barrel(identity, at, a, gauge):
    colour, r = LUG_GAUGE[gauge]
    return [_lathe(f"{identity}.barrel", at, a, [[0.0, r], [0.0, r + 0.0012], [0.0080, r + 0.0012],
                                                [0.0100, r + 0.0006], [0.0100, r]], f"cable-band-{colour}",
                   segments=32),
            _lathe(f"{identity}.ferrule", at, a, [[-0.0010, r - 0.0004], [-0.0010, r], [0.0080, r], [0.0080, r - 0.0004]],
                   "tinned-copper")]


def ring_terminal(identity, at, axis, up, *, gauge="22-18", stud="#8"):
    """An insulated ring lug: the vinyl sleeve over its crimp barrel and
    the tinned tongue with its hole for the stud; `at` is the stud's centre,
    `axis` from it back to the wire."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    hole = STUDS[stud]
    ro = hole + 0.0026
    t = 0.0008
    parts = [MachinePart(f"{identity}", "structural-member", tuple(at.tolist()), (ro, t, ro), mass_kg=0.001,
                         material="tinned-copper", part_role="ring-terminal",
                         attributes={"shape": "annulus", "annulus_axis": u.tolist(), "outer_radius_m": ro,
                                     "inner_radius_m": 0.5 * hole + 0.0002, "thickness_m": t, "draw_segments": 40,
                                     "connector": f"ring-{stud}", "connector_gender": "male"})]
    parts.append(_box(f"{identity}.neck", at + a * (ro + 0.002), (0.6 * ro, 0.5 * t, 0.0025), [v, u, a], "tinned-copper"))
    parts += _lug_barrel(identity, at + a * (ro + 0.0045), a, gauge)
    return parts


def spade_terminal(identity, at, axis, up, *, gauge="16-14", stud="#8"):
    """An insulated spade (fork) lug: two tines either side of the stud, the
    neck and the barrel."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    gap = 0.5 * STUDS[stud] + 0.0003
    t, tine, L = 0.0008, 0.0016, 0.0085
    parts = [_box(f"{identity}", at + a * (0.5 * L - 0.003) + v * (gap + 0.5 * tine), (0.5 * tine, 0.5 * t, 0.5 * L),
                  [v, u, a], "tinned-copper", role="spade-terminal", connector=f"spade-{stud}", connector_gender="male"),
             _box(f"{identity}.tine_2", at + a * (0.5 * L - 0.003) - v * (gap + 0.5 * tine), (0.5 * tine, 0.5 * t, 0.5 * L),
                  [v, u, a], "tinned-copper"),
             _box(f"{identity}.neck", at + a * (L - 0.003 + 0.002), (gap + tine, 0.5 * t, 0.002), [v, u, a],
                  "tinned-copper")]
    parts += _lug_barrel(identity, at + a * (L + 0.001), a, gauge)
    return parts


# ---------------------------------------------------------------------
#  BARE WIRE UNDER A SCREW, AND THE SPEAKER CLIP
# ---------------------------------------------------------------------
def _wire_path(kind, screw_r, lead):
    """The centreline of a wire end in its own (x along the lead, back
    toward the cable; y across) plane: a closed loop wrapped clockwise round
    the screw (as it is laid, so tightening draws it in) or an open hook."""
    if kind == "loop":
        sweep, r = 2 * math.pi * 0.95, screw_r + 0.0006
    else:
        sweep, r = math.pi * 1.25, screw_r + 0.0010
    # the lead comes in along -x, meeting the screw's circle tangentially,
    # and carries straight on into the curl: clockwise seen from the screw's
    # head (y is across, so that the turn is toward -y)
    n = int(round(lead / 0.001))
    pts = [[lead - k * 0.001, 0.0] for k in range(n + 1)]
    for k in range(1, 41):
        th = sweep * k / 40
        pts.append([-r * math.sin(th), r * (math.cos(th) - 1.0)])
    # the screw's centre at the origin
    return np.array(pts) + np.array([0.0, r])


def wire_end(identity, at, axis, up, *, kind="loop", finish="tinned", strands="solid", screw="#8",
             gauge_r=0.0008, lead=0.012):
    """A wire's stripped end ready for a screw terminal: `kind` "loop" (bent
    neatly round, closed) or "hook" (an open curl); `finish` "tinned" or
    "bare" copper; `strands` "solid" or "twisted" (seven strands twisted
    round each other). `at` is the screw's centre, the loop in the plane
    across `up`; `axis` the way the wire leaves."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    plane = _wire_path(kind, 0.5 * STUDS[screw], lead)
    line = at[None] + plane[:, :1] * a[None] + plane[:, 1:2] * v[None]
    material = "tinned-copper" if finish == "tinned" else "copper"
    if strands == "solid":
        return [_tube(f"{identity}", line, gauge_r, material, role="wire-end", kind=kind, finish=finish,
                      strands=strands)]
    import cable_bake
    t, n = cable_bake.frames(line)
    b = np.cross(t, n)
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    lay = 0.006                               # one twist every 6 mm
    rs = gauge_r / 3.0
    parts = [_tube(f"{identity}", line, rs, material, role="wire-end", kind=kind, finish=finish, strands=strands)]
    for k in range(6):
        ph = 2 * math.pi * (k / 6 + s / lay)
        helix = line + 2 * rs * (np.cos(ph)[:, None] * n + np.sin(ph)[:, None] * b)
        parts.append(_tube(f"{identity}.strand_{k + 1}", helix, rs, material, sides=8))
    return parts


def spring_terminal(identity, at, axis, up, *, colour="red"):
    """A loudspeaker's spring clip: a moulded block, its push lever (press
    it and the clip's hole opens, the wire goes in, let go and the spring
    clamps it) in the speaker's colour code."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    return [_box(f"{identity}", at - a * 0.006, (0.006, 0.008, 0.006), [v, u, a], "black-nylon",
                 role="spring-terminal", connector="spring-clip", connector_gender="female"),
            _box(f"{identity}.lever", at + a * 0.003 + u * 0.003, (0.0045, 0.0050, 0.003), [v, u, a],
                 f"cable-band-{colour}"),
            _lathe(f"{identity}.hole", at + u * (-0.0045), a, [[-0.0001, 0.0], [-0.0001, 0.0012], [0.0001, 0.0012],
                                                                [0.0001, 0.0]], "black-nylon")]


# ---------------------------------------------------------------------
#  THE PIN-HEADER HOUSING ENGINE
# ---------------------------------------------------------------------
#: each family's pitch, cavity, wall and latch, from the makers' drawings
MOLEX_FAMILIES = {
    "MX150-sealed": {"pitch": .0035, "cavity": .0021, "wall": .0014, "depth": .025,
                     "latch": "hook", "rows": (1,2), "pin_r": .00055, "square_pins": False,
                     "sealed": True},
    "KK-254": {"pitch": 0.00254, "cavity": 0.0016, "wall": 0.0006, "depth": 0.0145, "latch": "ramp",
               "rows": (1,), "pin_r": 0.00032, "square_pins": True},
    "Micro-Fit-3.0": {"pitch": 0.0030, "cavity": 0.0021, "wall": 0.0006, "depth": 0.0100, "latch": "hook",
                      "rows": (1, 2), "pin_r": 0.00040, "square_pins": False},
    "Mini-Fit-Jr": {"pitch": 0.0042, "cavity": 0.0030, "wall": 0.0008, "depth": 0.0136, "latch": "hook",
                    "rows": (1, 2), "pin_r": 0.00055, "square_pins": False},
    "8981": {"pitch": 0.00508, "cavity": 0.0034, "wall": 0.0010, "depth": 0.0150, "latch": None,
             "rows": (1,), "pin_r": 0.00080, "square_pins": False, "chamfer": True},
}


def molex(identity, at, axis, up, *, family="Mini-Fit-Jr", rows=2, cols=4, gender="female", pinout=None,
          material="natural-nylon", wire_lead=0.03, side=None):
    """A pin-header housing of `family` with `rows` x `cols` cavities.
    `gender` "female" (the cable's receptacle: sockets in cavities) or
    "male" (the header: pins in a shroud). `pinout`: a list, row by row,
    one entry per cavity: None for an empty cavity, else a dict with any of
    "wire" (a BAND_COLOURS colour, or a list of them for a stripe; a cable
    side draws the wire leaving the back), "key" ("square" or "d", the
    polarising shape Mini-Fit and Micro-Fit cavities take), "label" (the
    signal). Default: every cavity fitted, black wires, square cavities.
    `side` "cable" or "board": where the housing lives (default: a female
    on a cable, a male on a board); a cable-side male (an extension's plug)
    has its wires leaving its back like a female's.
    The housing's latch is the family's own; KK's friction ramp, the 8981's
    chamfered corners."""
    fam = MOLEX_FAMILIES[family]
    if rows not in fam["rows"]:
        raise ValueError(f"{identity}: {family} comes in {fam['rows']} rows, not {rows}")
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    p, cav, wall, depth = fam["pitch"], fam["cavity"], fam["wall"], fam["depth"]
    count = rows * cols
    pinout = [{} for _ in range(count)] if pinout is None else list(pinout)
    if len(pinout) != count:
        raise ValueError(f"{identity}: a {rows}x{cols} housing has {count} cavities, the pinout {len(pinout)}")
    W = cols * p + 2 * wall
    H = rows * p + 2 * wall
    parts = [_box(f"{identity}", at + a * (0.5 * depth), (0.5 * W, 0.5 * H, 0.5 * depth), [v, u, a], material,
                  role="pin-housing", connector=f"{family} {rows}x{cols}", connector_gender=gender,
                  pinout=[dict(q) if q else None for q in pinout])]
    if fam.get("sealed"):
        parts[0].attributes.update(outdoor_rated=True,gasket="silicone",sealed_mated_pair=True)
        for direction,size in ((u,H),(v,W)):
            for sign in (-1,1):
                transverse=([W*.5,.00065,.0016] if direction is u else [.00065,H*.5,.0016])
                parts.append(_box(f"{identity}.seal_{len(parts)}",at+a*.002+direction*(sign*size*.49),
                                  transverse,[v,u,a],"black-nylon",role="connector-perimeter-seal"))
    if fam.get("chamfer"):
        for side in (-1, 1):
            corner = _unit(u + v * side)
            parts.append(_box(f"{identity}.chamfer_{'l' if side < 0 else 'r'}",
                              at + a * (0.5 * depth) + u * (0.5 * H) + v * side * (0.5 * W),
                              (0.0012, 0.0012, 0.5 * depth + 0.0001), [np.cross(a, corner), corner, a], material))
    # the latch: Mini-Fit and Micro-Fit a hooked arm over the top; KK a ramp
    if fam["latch"] == "hook":
        parts.append(_box(f"{identity}.latch_arm", at + a * (0.55 * depth) + u * (0.5 * H + 0.0008),
                          (0.0018, 0.0005, 0.42 * depth), [v, u, a], material))
        parts.append(_box(f"{identity}.latch_hook", at + a * (0.22 * depth) + u * (0.5 * H + 0.0016),
                          (0.0018, 0.0008, 0.0010), [v, u, a], material))
    elif fam["latch"] == "ramp":
        parts.append(_box(f"{identity}.ramp", at + a * (0.3 * depth) + u * (0.5 * H + 0.0004),
                          (0.5 * W - wall, 0.0004, 0.15 * depth), [v, u, a], material))
    lives = side or ("cable" if gender == "female" else "board")
    for k, cell in enumerate(pinout):
        rr, cc = divmod(k, cols)
        c = at + v * ((cc - 0.5 * (cols - 1)) * p) + u * ((0.5 * (rows - 1) - rr) * p)
        key = (cell or {}).get("key", "square")
        mouth = (0.5 * cav, 0.5 * cav)
        parts.append(_box(f"{identity}.cavity_{k + 1}", c - a * 0.0001, (mouth[0], mouth[1], 0.0002), [v, u, a],
                          "black-nylon", key=key))
        if key == "d":
            # the D: two corners of the cavity filled
            for side in (-1, 1):
                parts.append(_box(f"{identity}.key_{k + 1}_{'l' if side < 0 else 'r'}",
                                  c + u * (0.5 * cav - 0.0004) + v * side * (0.5 * cav - 0.0004) - a * 0.00005,
                                  (0.0004, 0.0004, 0.00025), [v, u, a], material))
        if not cell and cell is not None:
            cell = {}
        if cell is None:
            continue
        if gender == "male":
            pr = fam["pin_r"]
            if fam["square_pins"]:
                parts.append(_box(f"{identity}.pin_{k + 1}", c - a * 0.003, (pr, pr, 0.006), [v, u, a], "gold-plate"))
            else:
                parts.append(_lathe(f"{identity}.pin_{k + 1}", c, -a, [[-0.0060, 0.0], [-0.0060, pr], [0.0030, pr],
                                                                        [0.0036, 0.6 * pr], [0.0036, 0.0]],
                                    "tinned-copper", segments=12))
        else:
            parts.append(_box(f"{identity}.socket_{k + 1}", c + a * 0.003, (0.36 * cav, 0.36 * cav, 0.0025),
                              [v, u, a], "tinned-copper"))
        if lives == "cable":
            wire = cell.get("wire", "black")
            stripe = wire if isinstance(wire, str) else wire[0]
            back = c + a * depth
            line = [back + a * (wire_lead * t) - u * (0.004 * t * t) for t in np.linspace(0.0, 1.0, 12)]
            parts.append(_tube(f"{identity}.wire_{k + 1}", line, 0.42 * p, f"cable-band-{stripe}",
                               signal=cell.get("label")))
    return parts


#: the pinouts every PC builder knows, for the bin
PINOUTS = {
    "drive-power": ("8981", 1, 4, [{"wire": "yellow", "label": "+12V"}, {"wire": "black", "label": "GND"},
                                   {"wire": "black", "label": "GND"}, {"wire": "red", "label": "+5V"}]),
    "pcie-6": ("Mini-Fit-Jr", 2, 3, [{"wire": "yellow", "label": "+12V"}, {"wire": "yellow", "label": "+12V"},
                                     {"wire": "yellow", "label": "+12V", "key": "d"},
                                     {"wire": "black", "label": "GND", "key": "d"}, {"wire": "black", "label": "SENSE"},
                                     {"wire": "black", "label": "GND"}]),
    "fan-3": ("KK-254", 1, 3, [{"wire": "black", "label": "GND"}, {"wire": "red", "label": "+12V"},
                               {"wire": "yellow", "label": "TACH"}]),
}


# ---------------------------------------------------------------------
#  THE BIN
# ---------------------------------------------------------------------
def parts_bin():
    """One of everything on a tray, cable parts in rows, panel parts on an
    aluminium plate at the back."""
    from light_table_parts import _machine
    m = _machine("connector-bin", "Connector bin", "A parts bin of connectors, as built.")
    parts = [MachinePart("connector-bin.tray", "structural-member", (0.0, -0.002, 0.0), (0.17, 0.002, 0.12),
                         mass_kg=0.4, material="black_matte_paint", part_role="tray")]
    axis, up = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    y = 0.009
    # (pitch along the row, items): each row spaced for its longest part
    rows = [
        (0.15, [lambda n, at: phone_plug(n, at, axis, size="1/4", poles=2),
                lambda n, at: phone_plug(n, at, axis, size="1/4", poles=3)]),
        (0.075, [lambda n, at: phone_plug(n, at, axis, size="3.5mm", poles=2),
                 lambda n, at: phone_plug(n, at, axis, size="3.5mm", poles=3),
                 lambda n, at: rca_plug(n, at, axis, colour="red"),
                 lambda n, at: rca_plug(n, at, axis, colour="white")]),
        (0.075, [lambda n, at: banana_plug(n, at, axis, colour="red"),
                 lambda n, at: banana_plug(n, at, axis, colour="black"),
                 lambda n, at: modular_plug(n, at, axis, up, positions=8),
                 lambda n, at: modular_plug(n, at, axis, up, positions=6, boot="white")]),
        (0.05, [lambda n, at: ring_terminal(n, at, axis, up, gauge="22-18"),
                lambda n, at: spade_terminal(n, at, axis, up, gauge="16-14"),
                lambda n, at: wire_end(n, at, axis, up, kind="loop", finish="tinned", strands="solid"),
                lambda n, at: wire_end(n, at, axis, up, kind="hook", finish="bare", strands="solid"),
                lambda n, at: wire_end(n, at, axis, up, kind="loop", finish="bare", strands="twisted"),
                lambda n, at: wire_end(n, at, axis, up, kind="hook", finish="tinned", strands="twisted")]),
        (0.075, [lambda n, at, k=k: molex(n, at, axis, up, family=PINOUTS[k][0], rows=PINOUTS[k][1],
                                          cols=PINOUTS[k][2], pinout=PINOUTS[k][3]) for k in PINOUTS]
         + [lambda n, at: molex(n, at, axis, up, family="Micro-Fit-3.0", rows=2, cols=2, gender="male")]),
    ]
    for r, (pitch, row) in enumerate(rows):
        for c, build in enumerate(row):
            at = (-0.14 + c * pitch, y, 0.09 - r * 0.038)
            parts += build(f"connector-bin.item_{r + 1}_{c + 1}", at)
    # the panel parts on a plate standing at the back
    plate_z = -0.105
    parts.append(MachinePart("connector-bin.plate", "structural-member", (0.0, 0.04, plate_z - 0.001),
                             (0.15, 0.04, 0.001), mass_kg=0.2, material="aluminium", part_role="panel"))
    face = (0.0, 0.0, 1.0)
    panel = [lambda n, at: phone_jack(n, at, face, size="1/4"), lambda n, at: phone_jack(n, at, face, size="3.5mm"),
             lambda n, at: rca_jack(n, at, face, colour="red"), lambda n, at: rca_jack(n, at, face, colour="white"),
             lambda n, at: banana_jack(n, at, face, colour="red"), lambda n, at: banana_jack(n, at, face, colour="black"),
             lambda n, at: modular_jack(n, at, face, up, positions=8),
             lambda n, at: modular_jack(n, at, face, up, positions=6, leds=False),
             lambda n, at: spring_terminal(n, at, face, up, colour="red"),
             lambda n, at: spring_terminal(n, at, face, up, colour="black"),
             lambda n, at: molex(n, at, face, up, family="Mini-Fit-Jr", rows=2, cols=4, gender="male")]
    for k, build in enumerate(panel):
        at = (-0.125 + (k % 6) * 0.05, 0.058 - (k // 6) * 0.035, plate_z)
        parts += build(f"connector-bin.panel_{k + 1}", at)
    m.parts = parts
    return m


CONNECTOR_PARTS = {"connector-bin": parts_bin}


# ---------------------------------------------------------------------
#  INLINE FEMALES (extensions, Y leads) AND PCB MOUNTS
# ---------------------------------------------------------------------
def _pcb_pins(identity, at, a, u, v, spots, *, length=0.0035, r=0.0004, board_at=None):
    """Solder pins down out of a part through a board: `spots` (along a,
    across v) on the part's underside `board_at` (its height along u)."""
    parts = []
    for k, (da, dv) in enumerate(spots):
        c = at + a * da + v * dv + u * (board_at - 0.5 * length)
        parts.append(_box(f"{identity}.pin_{k + 1}", c, (r, 0.5 * length, r), [v, u, a], "tinned-copper",
                          role="pcb-pin"))
    return parts


def _bnc_front(identity, at, a, u, *, role, mount):
    """The BNC female's front, the same on every mount (the panel jack's
    dimensions, lab_instrument's 31-10 figures): the bayonet sleeve with
    its chamfered mouth and bore, the PTFE dielectric recessed in it, the
    gold socket contact, the two bayonet lugs. `at` the mouth's base (the
    panel face, or the shoulder of an inline body), `a` out of the mouth."""
    import lab_instrument as lab
    L = lab.BNC_LENGTH
    sr, b, floor = lab.BNC_SLEEVE_R, lab.BNC_BORE_R, lab.BNC_BORE_FLOOR
    dr, d0, d1 = lab.BNC_DIELECTRIC
    so, si, s0, s1 = lab.BNC_SOCKET
    parts = [_lathe(identity, at, a, [[0.0, 0.0], [0.0, sr], [L - 0.0004, sr], [L, sr - 0.0003], [L, b + 0.0001],
                                      [L - 0.0003, b], [floor, b], [floor, 0.0]], "nickel-plate", role=role,
                    connector="BNC", connector_gender="female", mount=mount),
             _lathe(f"{identity}.dielectric", at, a, [[d0, 0.0], [d0, dr], [d1 - 0.0002, dr], [d1, dr - 0.0002],
                                                      [d1, so + 0.0001], [s0, so + 0.0001], [s0, 0.0]], "ptfe"),
             _lathe(f"{identity}.socket", at, a, [[s0, 0.0], [s0, so], [s1 - 0.0002, so], [s1, so - 0.00015],
                                                  [s1, si], [s0 + 0.0003, si], [s0 + 0.0003, 0.0]], "gold-plate",
                    segments=24)]
    lug_r, lug_len, lug_z = lab.BNC_LUG
    for side in (-1, 1):
        c = np.asarray(at, np.float64) + a * lug_z + u * side * (sr - 0.0002)
        parts.append(_lathe(f"{identity}.lug_{'l' if side < 0 else 'r'}", c, u * side,
                            [[0.0, 0.0], [0.0, lug_r], [lug_len, lug_r], [lug_len, 0.0]], "nickel-plate",
                            segments=12))
    return parts


def bnc_panel_jack(identity, at, axis, up=None):
    """The panel BNC as the bench draws it in detail (`lab.detailed_bnc`):
    the hex nut on the panel, the sleeve, dielectric, socket and lugs.
    `axis` the panel's outward normal."""
    import lab_instrument as lab
    a = _unit(axis)
    u = _across(a, up)
    at = np.asarray(at, np.float64)
    t, c = lab.BNC_NUT_THICK, 0.0006
    corner = lab.BNC_NUT_ACROSS_FLATS / math.sqrt(3.0)
    parts = _bnc_front(identity, at, a, u, role="bnc-jack", mount="panel")
    parts.append(_lathe(f"{identity}.nut", at, a, [[0.0, 0.00476], [0.0, corner - c], [c, corner], [t - c, corner],
                                                  [t, corner - c], [t, 0.00476], [0.0, 0.00476]], "nickel-plate",
                        segments=6, lathe_smooth=False, lathe_phase_deg=30.0))
    return parts


def bnc_cable_jack(identity, at, axis, *, band=None):
    """A BNC female on a cable (an extension's far end, a Y lead's tail):
    the same front as the panel jack, its knurled body behind (where a
    panel jack has its nut), the crimp ferrule and the boot the plugs
    share. `at` the mouth, `axis` from it back into the cable."""
    import cable_bake as cb
    import lab_instrument as lab
    a = _unit(axis)
    u = _across(a)
    at = np.asarray(at, np.float64)
    L = lab.BNC_LENGTH
    base = at + a * L                                       # the front's base, its mouth at `at`
    parts = _bnc_front(identity, base, -a, u, role="bnc-cable-jack", mount="inline")
    body = [[0.0, 0.0], [0.0, 0.0056], [0.0005, 0.0060], [0.0120, 0.0060], [0.0125, 0.0050], [0.0140, 0.0042],
            [0.0140, 0.0]]
    parts.append(_lathe(f"{identity}.body", base, a, body, "nickel-plate", segments=48,
                        lathe_lobes=[0.0057, 0.96]))            # a knurled grip
    ferrule = base + a * 0.0140
    parts.append(_lathe(f"{identity}.ferrule", ferrule, a, [[0.0, 0.0], [0.0, 0.0040], [0.0080, 0.0040],
                                                           [0.0080, 0.0]], "nickel-plate"))
    o0, o1, ro = 0.0060, cb.BOOT[1], cb.BOOT[2]
    parts.append(_lathe(f"{identity}.boot", ferrule, a, [[o0, 0.0], [o0, ro], [o0 + 0.002, ro],
                                                         [o1, 0.0028], [o1, 0.0]], "pvc-insulation"))
    if band:
        parts.append(_lathe(f"{identity}.band", ferrule, a, [[o0 + 0.0022, ro - 0.0002], [o0 + 0.0022, ro + 0.0004],
                                                             [o0 + 0.0072, ro + 0.0002], [o0 + 0.0072, ro - 0.0002]],
                            f"cable-band-{band}"))
    return parts


def phone_cable_jack(identity, at, axis, *, size="1/4", poles=3):
    """An inline phone socket on a cable (an extension or a Y lead's
    tail): a barrel like the plug's handle, its nose an insulated mouth."""
    d = PHONE[size]
    hr, hl = d["handle_r"], d["handle"]
    r = d["r"]
    return [_lathe(f"{identity}", at, axis,
                   [[0.0, 1.05 * r], [0.0, 0.85 * hr], [0.0015, hr], [hl, hr], [hl + 0.002, 0.7 * hr],
                    [hl + 0.002, 1.05 * r]], "nickel-plate", role="phone-cable-jack", connector=f"phone-{size}",
                   connector_gender="female", poles=poles, segments=48),
            _lathe(f"{identity}.mouth", at, axis, [[-0.0003, r * 1.02], [-0.0003, 0.8 * hr], [0.0020, 0.8 * hr],
                                                   [0.0020, r * 1.02]], "black-nylon"),
            _lathe(f"{identity}.boot", at, axis, [[hl + 0.002, 0.0], [hl + 0.002, 0.6 * hr], [hl + 0.6 * hl, 0.35 * hr],
                                                  [hl + 0.6 * hl, 0.0]], "pvc-insulation")]


def rca_cable_jack(identity, at, axis, *, colour="red"):
    """An inline RCA socket: the barrel, its coloured insulator and socket,
    a body and boot like the plug's."""
    return [_lathe(f"{identity}", at, axis,
                   [[0.0, 0.0034], [0.0, 0.0042], [0.0090, 0.0042], [0.0095, 0.0058], [0.0330, 0.0058],
                    [0.0400, 0.0034]], "nickel-plate", role="rca-cable-jack", connector="RCA",
                   connector_gender="female", segments=48),
            _lathe(f"{identity}.insulator", at, axis, [[-0.0002, 0.0010], [-0.0002, 0.0034], [0.0070, 0.0034],
                                                       [0.0070, 0.0010]], f"cable-band-{colour}"),
            _lathe(f"{identity}.socket", at, axis, [[-0.0002, 0.0006], [-0.0002, 0.0010], [0.0068, 0.0010],
                                                    [0.0068, 0.0006]], "gold-plate")]


def banana_cable_jack(identity, at, axis, *, colour="red"):
    """An inline 4 mm banana socket: an insulated sleeve round the socket."""
    return [_lathe(f"{identity}", at, axis,
                   [[0.0, 0.0020], [0.0, 0.0042], [0.0010, 0.0046], [0.0360, 0.0046], [0.0400, 0.0030],
                    [0.0400, 0.0020]], f"cable-band-{colour}", role="banana-cable-jack", connector="banana-4mm",
                   connector_gender="female", segments=48),
            _lathe(f"{identity}.socket", at, axis, [[0.0002, 0.0020], [0.0002, 0.0026], [0.0200, 0.0026],
                                                    [0.0200, 0.0020]], "nickel-plate")]


def modular_coupler(identity, at, axis, up, *, positions=8):
    """An inline modular coupler: a female mouth at each end of a short
    body (two cables joined straight through)."""
    a, u, v = _frame(axis, up)
    w, _ = MODULAR[positions]
    at = np.asarray(at, np.float64)
    W, H, D = w + 0.0040, 0.0120, 0.0300
    parts = [_box(f"{identity}", at + a * (0.5 * D), (0.5 * W, 0.5 * H, 0.5 * D), [v, u, a], "black-nylon",
                  role="modular-coupler", connector=f"{positions}P", connector_gender="female")]
    for end, z in (("front", -0.0001), ("back", D + 0.0001)):
        parts.append(_box(f"{identity}.mouth_{end}", at + a * z, (0.5 * w + 0.0002, 0.5 * MODULAR_HEIGHT + 0.0005, 0.0002),
                          [v, u, a], "pvc-insulation"))
    return parts


def phone_pcb_jack(identity, at, axis, up, *, size="3.5mm", poles=3):
    """A board-mount phone jack (the 3.5 mm PJ-320 style): its barrel through
    the faceplate, a rectangular body behind on the board, solder pins down."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    d = PHONE[size]
    bw, bh, bl = (0.006, 0.005, 0.012) if size == "3.5mm" else (0.016, 0.014, 0.025)
    parts = [_lathe(f"{identity}", at, a, [[0.0, d["r"] * 1.02], [0.0, d["r"] + 0.0010], [0.0025, d["r"] + 0.0010],
                                          [0.0025, d["r"] * 1.02]], "black-nylon", role="phone-pcb-jack",
                    connector=f"phone-{size}", connector_gender="female", poles=poles),
             _box(f"{identity}.body", at - a * (0.0015 + 0.5 * bl) - u * (0.5 * bh - d["r"] - 0.001),
                  (0.5 * bw, 0.5 * bh, 0.5 * bl), [v, u, a], "black-nylon")]
    board = -(bh - d["r"] - 0.001)
    spots = [(-0.003 - 0.003 * k, (0.5 * bw - 0.0005) * (1 if k % 2 else -1)) for k in range(poles + 1)]
    parts += _pcb_pins(identity, at, a, u, v, spots, board_at=board)
    return parts


def rca_pcb_jack(identity, at, axis, up, *, colour="red"):
    """A board-mount RCA jack: the barrel and its coloured insulator in
    front, the moulded body on the board, two pins and a ground tab down."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    parts = rca_jack(identity, at, a, colour=colour)[:3]
    parts.append(_box(f"{identity}.body", at - a * 0.0065 - u * 0.0015, (0.005, 0.0065, 0.0065), [v, u, a],
                      f"cable-band-{colour}" if colour == "black" else "black-nylon"))
    parts += _pcb_pins(identity, at, a, u, v, [(-0.003, 0.0), (-0.010, 0.0025), (-0.010, -0.0025)], board_at=-0.008)
    return parts


def bnc_pcb_jack(identity, at, axis, up):
    """A right-angle board-mount BNC: the panel jack's front through the
    faceplate (with its nut), its square body on the board behind, the
    centre pin and four ground legs down. `axis` the panel's outward
    normal."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    parts = bnc_panel_jack(identity, at, a, u)
    parts[0].attributes["role_mount"] = "pcb"
    parts.append(_box(f"{identity}.body", at - a * 0.0090 - u * 0.0010, (0.0072, 0.0072, 0.0075), [v, u, a],
                      "nickel-plate"))
    spots = [(-0.0090, 0.0)] + [(-0.0090 + da, dv) for da in (-0.005, 0.005) for dv in (-0.005, 0.005)]
    parts += _pcb_pins(identity, at, a, u, v, spots, board_at=-0.0082, r=0.0006)
    return parts


def modular_pcb_jack(identity, at, axis, up, *, positions=8, leds=True):
    """A board-mount modular jack: the panel jack's housing and mouth with
    its contact pins and two plastic pegs down into the board."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    parts = modular_jack(identity, at, a, u, positions=positions, leds=leds)
    pitch = 0.00127
    spots = [(-0.012 - 0.0025 * (k % 2), (k - 0.5 * (positions - 1)) * pitch) for k in range(positions)]
    parts += _pcb_pins(identity, at, a, u, v, spots, board_at=-0.00675, r=0.00025)
    return parts


# ---------------------------------------------------------------------
#  OPTICAL: TOSLINK (S/PDIF optical) AND FIBRE (LC, SC, ST)
# ---------------------------------------------------------------------
#: a fibre plug's housing colour says what fibre it carries (TIA-598)
FIBRE_COLOURS = {"multimode": "fibre-beige", "om3": "fibre-aqua", "singlemode": "cable-band-blue",
                 "apc": "cable-band-green"}


def toslink_plug(identity, at, axis, up, *, jacket="black"):
    """A TOSLINK (JIS F05) plug: the 2.5 mm ferrule with the fibre's polished
    end, the keyed housing (its two top corners cut away, so it only goes
    in one way up) and the boot. `axis` from the tip back."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    parts = [_lathe(f"{identity}", at, a, [[0.0, 0.0], [0.0, 0.0011], [0.0004, 0.00125], [0.0050, 0.00125],
                                          [0.0050, 0.0]], "black-nylon", role="toslink-plug", connector="TOSLINK",
                    connector_gender="male"),
             _lathe(f"{identity}.fibre", at - a * 0.00005, a, [[0.0, 0.0], [0.0, 0.0005], [0.0002, 0.0005],
                                                              [0.0002, 0.0]], "clear-polycarbonate")]
    W, H, L = 0.0070, 0.0062, 0.0150
    c = at + a * (0.0050 + 0.5 * L)
    parts.append(_box(f"{identity}.housing", c - u * 0.0006, (0.5 * W, 0.5 * H - 0.0006, 0.5 * L), [v, u, a],
                      "black-nylon"))
    parts.append(_box(f"{identity}.key", c + u * (0.5 * H - 0.0006), (0.5 * W - 0.0013, 0.0006, 0.5 * L), [v, u, a],
                      "black-nylon"))
    o = 0.0050 + L
    parts.append(_lathe(f"{identity}.boot", at, a, [[o, 0.0], [o, 0.0032], [o + 0.002, 0.0030], [o + 0.020, 0.0024],
                                                    [o + 0.020, 0.0]], "pvc-insulation"))
    return parts


def toslink_jack(identity, at, axis, up, *, lit=True, shutter=False):
    """A TOSLINK receptacle (the Toshiba TOTX/TORX style that sits behind a
    faceplate): a black housing with a keyed square port. A transmitter's
    LED is at the back of the port and glows red while it sends: `lit`
    picks the glowing or the dark lens. `shutter`: the spring flap some
    jacks have, shut over an empty port. `axis` the panel's outward normal."""
    a, u, v = _frame(-np.asarray(axis, np.float64), up)
    at = np.asarray(at, np.float64)
    W, H, D = 0.0100, 0.0095, 0.0140
    pw, ph = 0.0072, 0.0064                                  # the port, a little bigger than the plug
    wall_x, wall_y = 0.5 * (W - pw), 0.5 * (H - ph)
    # the port's nose stands `depth` out of the panel's cutout, the housing
    # behind; the port's floor (and the LED's lens in it) at the panel face
    depth = 0.0040
    parts = [_box(f"{identity}", at + a * 0.5 * D, (0.5 * W, 0.5 * H, 0.5 * D),
                  [v, u, a], "black-nylon", role="toslink-jack", connector="TOSLINK", connector_gender="female"),
             _box(f"{identity}.floor", at - a * 0.00005, (0.5 * pw, 0.5 * ph, 0.00005), [v, u, a], "black-nylon")]
    at = at - a * depth                                      # from here on: the nose's mouth
    for side in (-1, 1):                                      # the port's walls
        parts.append(_box(f"{identity}.wall_{'l' if side < 0 else 'r'}", at + a * (0.5 * depth) + v * side * (0.5 * W - 0.5 * wall_x),
                          (0.5 * wall_x, 0.5 * H, 0.5 * depth), [v, u, a], "black-nylon"))
        parts.append(_box(f"{identity}.wall_{'b' if side < 0 else 't'}", at + a * (0.5 * depth) + u * side * (0.5 * H - 0.5 * wall_y),
                          (0.5 * pw, 0.5 * wall_y, 0.5 * depth), [v, u, a], "black-nylon"))
    for side in (-1, 1):                                      # the key: the port's top corners filled
        parts.append(_box(f"{identity}.key_{'l' if side < 0 else 'r'}",
                          at + a * (0.5 * depth) + u * (0.5 * ph - 0.0006) + v * side * (0.5 * pw - 0.00065),
                          (0.00065, 0.0006, 0.5 * depth), [v, u, a], "black-nylon"))
    parts.append(_lathe(f"{identity}.lens", at + a * (depth - 0.00015), -a,
                        [[0.0, 0.0], [0.0, 0.0011], [0.0004, 0.0011], [0.0004, 0.0]],
                        "led-lens-red" if lit else "led-lens-red-off", role="toslink-emitter",
                        light_group=f"{identity}.lens"))
    if shutter:
        parts.append(_box(f"{identity}.shutter", at + a * 0.0006, (0.5 * pw - 0.0002, 0.5 * ph - 0.0002, 0.0002),
                          [v, u, a], "black-nylon"))
    return parts


def _ferrule(identity, at, a, r, reach):
    return [_lathe(f"{identity}.ferrule", at, a, [[0.0, 0.0], [0.0, 0.8 * r], [0.0003, r], [reach, r], [reach, 0.0]],
                   "ptfe"),
            _lathe(f"{identity}.fibre", at - a * 0.00003, a, [[0.0, 0.0], [0.0, 0.0000625 * 4], [0.0001, 0.00025],
                                                              [0.0001, 0.0]], "clear-polycarbonate")]


def lc_plug(identity, at, axis, up, *, fibre="om3", duplex=False):
    """An LC plug: the 1.25 mm zirconia ferrule, the 4.5 mm square housing
    in the fibre's colour, its latch lever on top, the boot; `duplex` two
    side by side under one clip (6.25 mm apart, as the duplex standard)."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    col = FIBRE_COLOURS[fibre]
    parts = []
    offs = (-0.003125, 0.003125) if duplex else (0.0,)
    for k, dv in enumerate(offs):
        n = f"{identity}" if k == 0 else f"{identity}.b"
        p0 = at + v * dv
        parts += [_box(n, p0 + a * (0.0025 + 0.0060), (0.00225, 0.00225, 0.0060), [v, u, a], col,
                       role="lc-plug", connector="LC", connector_gender="male", fibre=fibre,
                       duplex=bool(duplex))] if k == 0 else [
            _box(n, p0 + a * (0.0025 + 0.0060), (0.00225, 0.00225, 0.0060), [v, u, a], col)]
        parts += _ferrule(n, p0, a, 0.000625, 0.0030)
        lever = [p0 + u * (0.00225 + 0.0002 + 0.0016 * t) + a * (0.0045 + 0.010 * t) for t in np.linspace(0, 1, 6)]
        parts.append(_tube(f"{n}.latch", lever, 0.0005, col, role="connector-dress", sides=6))
        parts.append(_lathe(f"{n}.boot", p0, a, [[0.0145, 0.0], [0.0145, 0.0021], [0.0300, 0.0013], [0.0300, 0.0]],
                            col))
    if duplex:
        parts.append(_box(f"{identity}.clip", at + a * 0.0130 + u * 0.0030, (0.0055, 0.0006, 0.0030), [v, u, a], col))
    return parts


def sc_plug(identity, at, axis, up, *, fibre="singlemode"):
    """An SC plug: the push-pull square housing (9.0 by 7.4 mm) in the fibre's
    colour, the inner body showing at the front, the 2.5 mm ferrule."""
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    col = FIBRE_COLOURS[fibre]
    parts = [_box(f"{identity}", at + a * (0.0040 + 0.0120), (0.0045, 0.0037, 0.0120), [v, u, a], col,
                  role="sc-plug", connector="SC", connector_gender="male", fibre=fibre),
             _box(f"{identity}.key", at + a * (0.0040 + 0.0120) + u * 0.0039, (0.0012, 0.0003, 0.0100), [v, u, a], col)]
    parts += _ferrule(identity, at, a, 0.00125, 0.0045)
    parts.append(_lathe(f"{identity}.boot", at, a, [[0.0280, 0.0], [0.0280, 0.0030], [0.0500, 0.0016],
                                                    [0.0500, 0.0]], col))
    return parts


def st_plug(identity, at, axis, *, fibre="multimode"):
    """An ST plug: the 2.5 mm ferrule standing out of a nickel bayonet
    collar with its slot, a key on the body and the boot."""
    at = np.asarray(at, np.float64)
    a = _unit(axis)
    col = FIBRE_COLOURS[fibre]
    parts = _ferrule(identity, at, a, 0.00125, 0.0080)
    parts.insert(0, _lathe(f"{identity}", at, a, [[0.0050, 0.0018], [0.0050, 0.0040], [0.0060, 0.0044],
                                                 [0.0140, 0.0044], [0.0145, 0.0030], [0.0145, 0.0018]],
                           "nickel-plate", role="st-plug", connector="ST", connector_gender="male", fibre=fibre,
                           segments=36))
    parts.append(_lathe(f"{identity}.boot", at, a, [[0.0145, 0.0], [0.0145, 0.0030], [0.0350, 0.0016],
                                                    [0.0350, 0.0]], col))
    return parts


def lc_adapter(identity, at, axis, up, *, fibre="om3", duplex=True, caps=True):
    """An LC bulkhead adapter as fitted to a panel: a square body in the
    fibre's colour with a port each side, its flange against the panel,
    a split zirconia sleeve inside each port; `caps` a dust cap in the
    front ports (fibre light is infrared, so a live port does not glow).
    `axis` the panel's outward normal."""
    a, u, v = _frame(-np.asarray(axis, np.float64), up)
    at = np.asarray(at, np.float64)
    col = FIBRE_COLOURS[fibre]
    W = 0.0094 if duplex else 0.0050
    parts = [_box(f"{identity}", at + a * 0.0080, (0.5 * W + 0.0005, 0.0027, 0.0090), [v, u, a], col,
                  role="lc-adapter", connector="LC", connector_gender="female", duplex=bool(duplex), fibre=fibre),
             _box(f"{identity}.flange", at - a * 0.0004, (0.5 * W + 0.0030, 0.0040, 0.0004), [v, u, a], col)]
    for k, dv in enumerate((-0.003125, 0.003125) if duplex else (0.0,)):
        parts.append(_box(f"{identity}.port_{k + 1}", at - a * 0.0001 + v * dv, (0.0021, 0.0021, 0.0002), [v, u, a],
                          "black-nylon" if not caps else "pvc-insulation"))
    return parts


# ---------------------------------------------------------------------
#  SMPTE 304M: the broadcast camera's hybrid fibre connector
# ---------------------------------------------------------------------
#: SMPTE 304M (LEMO 3K.93C outline, dimensions as the catalogue drawings, rounded): two single-mode fibre contacts
#: and four copper contacts (two power, two low-voltage control) in one keyed push-pull shell. The camera's
#: receptacle carries male contacts, the camera control unit's female; a SMPTE 311M cable is female at its
#: camera end and male at its CCU end.
SMPTE_304M_CONTACTS = ("fibre_1", "fibre_2", "power_1", "power_2", "control_1", "control_2")
SMPTE_304M_PLUG_LENGTH = 0.092
SMPTE_304M_PLUG_RADIUS = 0.0158
SMPTE_311M_JACKET_M = 0.0046


def _smpte_contacts(identity, at, a, u, v, gender, depth):
    """Two fibre contacts across the key's diameter, four copper contacts round them."""
    parts = []
    for k, dv in enumerate((-0.0042, 0.0042)):
        p0 = at + a * depth + v * dv
        parts += _ferrule(f"{identity}.fibre_{k + 1}", p0, -a if gender == "male" else a, 0.0008, 0.0040)
    for k, ang in enumerate((math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4)):
        name = ("power_1", "power_2", "control_1", "control_2")[k]
        p0 = at + a * depth + 0.0075 * (u * math.sin(ang) + v * math.cos(ang))
        profile = [[0.0, 0.0], [0.0, 0.0006], [0.0060, 0.0006], [0.0060, 0.0]] if gender == "male" else \
                  [[0.0, 0.0010], [0.0, 0.0014], [0.0060, 0.0014], [0.0060, 0.0010]]
        parts.append(_lathe(f"{identity}.{name}", p0, -a if gender == "male" else a, profile, "gold-plate",
                            segments=12))
    return parts


def smpte_304m_receptacle(identity, at, axis, up, *, gender):
    """A panel SMPTE 304M receptacle: square flange on the panel at `at`, `axis` the panel's outward normal,
    the shell standing out of it with its key on `up`, the contacts recessed inside."""
    if gender not in ("male", "female"):
        raise ValueError("A SMPTE 304M receptacle is male (camera) or female (CCU)")
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    parts = [_lathe(f"{identity}", at, a, [[0.0, 0.0105], [0.0, 0.0122], [0.0185, 0.0122], [0.0190, 0.0115],
                                          [0.0190, 0.0105]], "nickel-plate", role="smpte-receptacle",
                    connector="SMPTE-304M", connector_gender=gender, contacts=list(SMPTE_304M_CONTACTS),
                    fibre="singlemode", segments=40),
             _box(f"{identity}.flange", at + a * 0.0010, (0.0180, 0.0180, 0.0010), [v, u, a], "nickel-plate"),
             _box(f"{identity}.key", at + a * 0.0120 + u * 0.0108, (0.0012, 0.0006, 0.0060), [v, u, a],
                  "nickel-plate"),
             _lathe(f"{identity}.insert", at, a, [[0.0, 0.0], [0.0, 0.0105], [0.0080, 0.0105], [0.0080, 0.0]],
                    "black-nylon", segments=32)]
    parts += _smpte_contacts(identity, at, a, u, v, gender, 0.0080)
    return parts


def smpte_304m_plug(identity, at, axis, up, *, gender):
    """A SMPTE 304M cable plug mated with the receptacle whose shell mouth is at `at`, `axis` out of it: the
    knurled coupling sleeve over the shell, the body tapering to the 311M cable's boot."""
    if gender not in ("male", "female"):
        raise ValueError("A SMPTE 304M plug is male (CCU end) or female (camera end)")
    a, u, v = _frame(axis, up)
    at = np.asarray(at, np.float64)
    r, cable = SMPTE_304M_PLUG_RADIUS, SMPTE_311M_JACKET_M
    parts = [_lathe(f"{identity}", at - a * 0.0185, a,
                    [[0.0, 0.0124], [0.0, r], [0.0400, r], [0.0440, 0.0130], [0.0600, 0.0110],
                     [0.0600, 0.0124]], "nickel-plate", role="smpte-plug", connector="SMPTE-304M",
                    connector_gender=gender, contacts=list(SMPTE_304M_CONTACTS), fibre="singlemode", segments=40),
             _lathe(f"{identity}.grip", at + a * 0.0050, a,
                    [[0.0, 0.0], [0.0, r + 0.0004], [0.0160, r + 0.0004], [0.0160, 0.0]], "elastomer",
                    segments=40),
             _lathe(f"{identity}.boot", at + a * 0.0415, a,
                    [[0.0, 0.0], [0.0, 0.0108], [0.0300, cable + 0.0012], [SMPTE_304M_PLUG_LENGTH - 0.0600,
                     cable + 0.0010], [SMPTE_304M_PLUG_LENGTH - 0.0600, 0.0]], "elastomer", segments=32)]
    parts += _smpte_contacts(identity, at - a * 0.0185, a, u, v, gender, 0.0010)
    return parts


# ---------------------------------------------------------------------
#  D-SUBMINIATURE: any shell, either density, either gender, any mount
# ---------------------------------------------------------------------
#: shell: the male shell's inside width across its top (the female shell
#: fits it), its inside height, the flange's width and height, and the
#: mounting holes' spacing (MIL-DTL-24308)
DSUB_SHELLS = {
    "E": dict(w=0.01692, h=0.00793, flange=(0.03081, 0.01255), holes=0.02499),
    "A": dict(w=0.02525, h=0.00793, flange=(0.03914, 0.01255), holes=0.03332),
    "B": dict(w=0.03896, h=0.00793, flange=(0.05304, 0.01255), holes=0.04704),
    "C": dict(w=0.05542, h=0.00793, flange=(0.06932, 0.01255), holes=0.06350),
    "D": dict(w=0.05281, h=0.01067, flange=(0.06693, 0.01400), holes=0.06111),
}
#: contacts per row, top row first: standard density (2.77 mm pitch, rows
#: 2.84 apart) and high density (2.29 mm, rows 1.98 apart; the "HD" shells
#: a VGA port is)
DSUB_ROWS = {"standard": {"E": (5, 4), "A": (8, 7), "B": (13, 12), "C": (19, 18), "D": (17, 16, 17)},
             "high": {"E": (5, 5, 5), "A": (9, 9, 8), "B": (15, 15, 14), "C": (22, 21, 21), "D": (26, 26, 26)}}
DSUB_PITCH = {"standard": (0.00277, 0.00284), "high": (0.00229, 0.00198)}
DSUB_SLANT = math.radians(10.0)          # the D's sides lean in 10 degrees
DSUB_WALL = 0.0004


def dvi_d_panel(identity, at, axis, up):
    """Panel-mounted DVI-D dual-link receptacle with 24 sockets and the blade slot."""
    along, vertical, across = _frame(axis, up)
    at = np.asarray(at)
    frame = (across, vertical, along)
    parts = [
        _box(f"{identity}.flange", at+.0008*along, (.0185, .0067, .0008), frame,
             "stainless-sheet", role="connector-flange", connector="DVI-D",
             connector_gender="female", mount="panel"),
        _box(f"{identity}.housing", at+.0023*along, (.0128, .0045, .0015), frame,
             "stainless-sheet", role="connector-shell"),
        _box(f"{identity}.insert", at+.0039*along, (.0119, .0037, .00015), frame,
             "ivory-nylon", role="connector-insulator"),
    ]
    for row in range(3):
        for col in range(8):
            centre = at+.0041*along+(col-4.75)*.00175*across+(1-row)*.00175*vertical
            pin = row*8+col+1
            parts.append(_box(f"{identity}.socket_{pin}", centre, (.00032, .00032, .00010), frame,
                              "black_matte_paint", role="connector-contact", pin=pin))
    parts.append(_box(f"{identity}.blade", at+.0041*along+.0093*across, (.00025, .00205, .00010),
                     frame, "black_matte_paint", role="connector-contact", pin="blade"))
    for side, sign in (("left", -1), ("right", 1)):
        parts.append(_lathe(f"{identity}.jack_{side}", at+sign*.0156*across+.0016*along, along,
                            [(0, 0), (0, .0023), (.0032, .0023), (.0032, .0011)],
                            "stainless-sheet", role="connector-jackscrew"))
    return parts


def dsub_name(shell, density="standard"):
    """The usual name: DE-9, DA-15, DB-25, DC-37, DD-50; DE-15 HD and so on."""
    n = sum(DSUB_ROWS[density][shell])
    return f"D{shell}-{n}" + (" HD" if density == "high" else "")


def _d_path(w, h, r=0.0009, grow=0.0):
    """The D outline in (across, up): top `w` wide, sides leaning in by the
    slant, corners rounded `r`; counter-clockwise, closed."""
    w, h = w + 2 * grow, h + 2 * grow
    t = math.tan(DSUB_SLANT)
    tl, tr = np.array([-0.5 * w, 0.5 * h]), np.array([0.5 * w, 0.5 * h])
    br, bl = np.array([0.5 * w - h * t, -0.5 * h]), np.array([-0.5 * w + h * t, -0.5 * h])
    corners = [bl, br, tr, tl]
    pts = []
    for k, c in enumerate(corners):
        p, nx = corners[k - 1], corners[(k + 1) % 4]
        d0, d1 = (c - p) / np.linalg.norm(c - p), (nx - c) / np.linalg.norm(nx - c)
        a0, a1 = c - d0 * r, c + d1 * r
        for s in np.linspace(0.0, 1.0, 5):                  # a quadratic round across the corner
            pts.append(list((1 - s) ** 2 * a0 + 2 * (1 - s) * s * c + s * s * a1))
    pts.append(pts[0])
    return pts


def _d_sheet(identity, at, a, u, v, w, h, length, material, *, grow=0.0, thickness=DSUB_WALL, **attrs):
    node = _box(identity, at + a * (0.5 * length), (0.5 * w, 0.5 * h, 0.5 * length), [v, u, a], material, **attrs)
    node.attributes.update({"shape": "folded-sheet", "sheet_path_m": _d_path(w, h, grow=grow),
                            "sheet_thickness_m": thickness, "sheet_axis": list(a), "sheet_half_length_m": 0.5 * length,
                            "sheet_u": list(v), "sheet_v": list(u)})
    node.attributes.pop("box_axes", None)
    return node


def _d_fill(identity, at, a, u, v, w, h, length, material, bands=4):
    """A solid D (an insert, a female's mating face) as stacked bands, each
    as wide as the D at its middle."""
    t = math.tan(DSUB_SLANT)
    out = []
    for k in range(bands):
        y0 = -0.5 * h + h * (k + 0.5) / bands
        wk = w - 2 * (0.5 * h - y0) * t
        out.append(_box(f"{identity}.band_{k + 1}", at + a * (0.5 * length) + u * y0,
                        (0.5 * wk, 0.5 * h / bands, 0.5 * length), [v, u, a], material))
    return out


def dsub_contacts(shell, density="standard"):
    """Each contact's number and its (across, up) spot on the face, seen
    from the male's mating side: pin 1 top left, rows offset half a pitch."""
    rows = DSUB_ROWS[density][shell]
    px, py = DSUB_PITCH[density]
    out, k = [], 0
    for r, count in enumerate(rows):
        y = (0.5 * (len(rows) - 1) - r) * py
        x0 = -0.5 * (count - 1) * px
        for c in range(count):
            k += 1
            out.append((k, x0 + c * px, y))
    return out


def dsub(identity, at, axis, up, *, shell="E", density="standard", gender="male", mount="cable",
         hood="grey", pinout=None, screws="jack"):
    """A D-subminiature connector of any shell and density.

    `gender` male (pins in a D shell) or female (sockets in a D insert that
    goes into the male's shell). `mount`:
      * "cable": the plug or socket on a cable: a moulded hood behind the
        flange, its thumbscrews through the flange holes, a strain relief;
        a female on a cable is the inline female an extension ends in;
      * "panel": flange against a faceplate, 4-40 hex jackscrews (`screws`
        "jack") in the holes, solder cups behind;
      * "pcb": a right-angle board connector: a metal bracket and board
        locks below, the contacts turning down into the board.
    `pinout` maps contact numbers to a signal name (each its own wire
    colour on a cable). On a cable `at` is the mating face and `axis` runs
    from it back into the cable; on a panel or a board `at` is the panel's
    front face and `axis` its outward normal (the shell stands out of the
    cutout, the flange behind a 1.5 mm panel), as every panel part here."""
    if shell not in DSUB_SHELLS:
        raise ValueError(f"D-sub shell {shell!r} is not one of {sorted(DSUB_SHELLS)}")
    if gender not in ("male", "female") or mount not in ("cable", "panel", "pcb"):
        raise ValueError("gender is male or female; mount is cable, panel or pcb")
    at = np.asarray(at, np.float64)
    if mount == "cable":
        a, u, v = _frame(axis, up)
    else:
        a, u, v = _frame(-np.asarray(axis, np.float64), up)
        at = at - a * ((0.0060 if gender == "male" else 0.0055) - 0.0015)
    s = DSUB_SHELLS[shell]
    w, h = s["w"], s["h"]
    fw, fh = s["flange"]
    shell_len = 0.0060
    name = dsub_name(shell, density)
    pinout = dict(pinout or {})
    # the flange sits shell_len back from the male's mouth; a female's
    # shell stands a little shorter, its insert flush with its mouth
    flange_at = at + a * (shell_len if gender == "male" else 0.0055)
    parts = []
    head = dict(role="dsub", connector=name, connector_gender=gender, mount=mount,
                contacts=sum(DSUB_ROWS[density][shell]), pinout={str(k): v_ for k, v_ in pinout.items()})
    if gender == "male":
        parts.append(_d_sheet(identity, at, a, u, v, w, h, shell_len, "nickel-plate", grow=DSUB_WALL, **head))
        parts += _d_fill(f"{identity}.insert", at + a * (shell_len - 0.0012), a, u, v, w, h, 0.0012, "black-nylon")
        for k, x, y in dsub_contacts(shell, density):
            r = 0.00051 if density == "standard" else 0.00038
            parts.append(_lathe(f"{identity}.pin_{k}", at + a * 0.0008 + v * x + u * y, a,
                                [[0.0, 0.0], [0.0, 0.7 * r], [0.0003, r], [shell_len - 0.0008 - 0.0012, r],
                                 [shell_len - 0.0008 - 0.0012, 0.0]], "gold-plate", segments=10))
    else:
        wi, hi = w - 2 * DSUB_WALL - 0.0002, h - 2 * DSUB_WALL - 0.0002
        parts.append(_d_sheet(identity, at, a, u, v, wi, hi, 0.0055, "nickel-plate", grow=0.0, **head))
        parts += _d_fill(f"{identity}.insert", at, a, u, v, wi - 2 * DSUB_WALL, hi - 2 * DSUB_WALL, 0.0055,
                         "black-nylon")
        for k, x, y in dsub_contacts(shell, density):
            x = -x                                           # a female's face is the male's mirrored
            r = 0.00055 if density == "standard" else 0.00042
            parts.append(_lathe(f"{identity}.socket_{k}", at - a * 0.00005 + v * x + u * y, a,
                                [[0.0, 0.6 * r], [0.0, r], [0.0003, r], [0.0003, 0.6 * r]], "gold-plate",
                                segments=10))
    # the flange, with its two holes (a clear ring round each)
    parts.append(_box(f"{identity}.flange", flange_at + a * 0.0005, (0.5 * fw, 0.5 * fh, 0.0005), [v, u, a],
                      "nickel-plate"))
    holes = [flange_at + v * side * 0.5 * s["holes"] for side in (-1, 1)]
    back = flange_at + a * 0.0010
    if mount == "panel":
        for k, p in enumerate(holes):                       # 4-40 hex jackscrews standing proud of the panel side
            parts.append(_lathe(f"{identity}.jackscrew_{k + 1}", p - a * 0.0048, a,
                                [[0.0, 0.0012], [0.0, 0.0024], [0.0048, 0.0024], [0.0048, 0.0012]],
                                "nickel-plate", segments=6))
        parts += _d_fill(f"{identity}.body", back, a, u, v, w - 0.002, h - 0.001, 0.0045, "black-nylon", bands=3)
        for k, x, y in dsub_contacts(shell, density):        # the solder cups out of the back
            x = x if gender == "male" else -x
            parts.append(_lathe(f"{identity}.cup_{k}", back + a * 0.0045 + v * x + u * y, a,
                                [[0.0, 0.0], [0.0, 0.0005], [0.0030, 0.0005], [0.0030, 0.0]], "gold-plate",
                                segments=8))
    elif mount == "cable":
        L = 0.030 + 0.25 * fw                               # a hood long enough to dress the wires
        hood_m = {"grey": "pvc-insulation", "black": "black-nylon", "metal": "nickel-plate"}[hood]
        parts.append(_box(f"{identity}.hood", back + a * (0.25 * L), (0.5 * fw - 0.0005, 0.5 * fh + 0.0010, 0.25 * L),
                          [v, u, a], hood_m))
        parts.append(_box(f"{identity}.hood_tail", back + a * (0.75 * L), (0.30 * fw, 0.5 * fh, 0.25 * L),
                          [v, u, a], hood_m))
        for k, p in enumerate(holes):                       # thumbscrews: knurled heads behind, threads through
            parts.append(_lathe(f"{identity}.thumbscrew_{k + 1}", p, a,
                                [[-0.0030, 0.0], [-0.0030, 0.0012], [0.0015, 0.0012], [0.0015, 0.0035],
                                 [0.0090, 0.0035], [0.0090, 0.0]], "nickel-plate", segments=16))
        cable_at = back + a * L
        parts.append(_lathe(f"{identity}.strain_relief", cable_at, a,
                            [[0.0, 0.0], [0.0, 0.0050], [0.0150, 0.0035], [0.0150, 0.0]], hood_m))
        parts.append(_tube(f"{identity}.cable", [cable_at + a * (0.015 + 0.04 * t) - u * 0.01 * t * t
                                                  for t in np.linspace(0, 1, 10)], 0.0030, "pvc-insulation"))
        for k, sig in sorted(pinout.items()):               # the cable carries each named contact
            parts[-1].attributes.setdefault("signals", {})[str(k)] = sig
    else:                                                   # pcb, right-angle
        dy = 0.5 * fh + 0.0010
        parts += _d_fill(f"{identity}.body", back, a, u, v, w - 0.002, h - 0.001, 0.0080, "black-nylon", bands=3)
        parts.append(_box(f"{identity}.bracket", back + a * 0.0045 - u * (dy - 0.0005),
                          (0.5 * fw, 0.0004, 0.0045), [v, u, a], "nickel-plate"))
        for k, p in enumerate(holes):
            parts.append(_lathe(f"{identity}.boardlock_{k + 1}", p + a * 0.0045 - u * dy, -u,
                                [[0.0, 0.0], [0.0, 0.0012], [0.0030, 0.0008], [0.0030, 0.0]], "nickel-plate", segments=8))
        for k, x, y in dsub_contacts(shell, density):        # each contact out the back and down to the board
            x = x if gender == "male" else -x
            run = 0.0080 + (y + 0.5 * h) * 0.9
            line = [back + v * x + u * y + a * (0.0080 + (run - 0.0080) * t) for t in np.linspace(0, 1, 3)]
            line += [line[-1] - u * (y + dy + 0.0030) * t for t in np.linspace(0.2, 1, 3)]
            parts.append(_tube(f"{identity}.lead_{k}", line, 0.0003, "tinned-copper", sides=6))
    return parts


def sc_adapter(identity, at, axis, up, *, fibre="singlemode", cap=True):
    """An SC bulkhead adapter on a panel: its square body in the fibre's
    colour through the cutout, the flange with its two screw ears in front,
    a dust cap in the port. `axis` the panel's outward normal."""
    a, u, v = _frame(-np.asarray(axis, np.float64), up)
    at = np.asarray(at, np.float64)
    col = FIBRE_COLOURS[fibre]
    return [_box(f"{identity}", at + a * 0.0100, (0.0063, 0.0052, 0.0130), [v, u, a], col, role="sc-adapter",
                 connector="SC", connector_gender="female", fibre=fibre),
            _box(f"{identity}.flange", at - a * 0.0005, (0.0125, 0.0052, 0.0005), [v, u, a], col),
            _box(f"{identity}.port", at - a * 0.0011, (0.0046, 0.0038, 0.0001), [v, u, a],
                 "pvc-insulation" if cap else "black-nylon")]


def st_adapter(identity, at, axis, *, fibre="multimode"):
    """An ST bulkhead adapter: a nickel barrel through the panel, its
    bayonet nose with the two lugs a plug's collar locks on, a hex nut
    behind. `axis` the panel's outward normal."""
    a = _unit(axis)
    at = np.asarray(at, np.float64)
    u = _across(a)
    parts = [_lathe(f"{identity}", at, a, [[0.0, 0.0013], [0.0, 0.0040], [0.0015, 0.0040], [0.0015, 0.0030],
                                          [0.0090, 0.0030], [0.0090, 0.0013]], "nickel-plate", role="st-adapter",
                    connector="ST", connector_gender="female", fibre=fibre, segments=36),
             _lathe(f"{identity}.nut", at - a * 0.0040, a, [[0.0, 0.0030], [0.0, 0.0055], [0.0025, 0.0055],
                                                            [0.0025, 0.0030]], "nickel-plate", segments=6)]
    for side in (-1, 1):
        parts.append(_lathe(f"{identity}.lug_{'l' if side < 0 else 'r'}", at + a * 0.0060 + u * side * 0.0030,
                            u * side, [[0.0, 0.0], [0.0, 0.0005], [0.0010, 0.0005], [0.0010, 0.0]], "nickel-plate",
                            segments=10))
    return parts


# ---------------------------------------------------------------------
#  ADAPTERS, PADS AND CHOKES BETWEEN LAB AND AUDIO GEAR
# ---------------------------------------------------------------------
#: a BNC-female-to-RCA-male adapter, z from the RCA pin's tip: the RCA
#: plug's pin and split shell, a hex flat to turn it by, the knurled body,
#: the BNC female's front from ADAPTER_BNC_BASE (its mouth facing on along
#: the axis); a pad is the same with its body lengthened to hold the
#: resistors (and a stated loss)
ADAPTER_HEX, ADAPTER_BNC_BASE, PAD_EXTRA = (0.0098, 0.0130), 0.0200, 0.0160


def _rca_nose(identity, at, axis, role, **attrs):
    """An RCA plug's pin and gripping shell, the front of an adapter."""
    return [_lathe(f"{identity}", at, axis,
                   [[0.0, 0.0], [0.0, 0.0009], [0.0006, 0.0016], [0.0092, 0.0016], [0.0092, 0.0]],
                   "gold-plate", role=role, connector="RCA", connector_gender="male", **attrs),
            _lathe(f"{identity}.shell", at, axis,
                   [[0.0025, 0.0042], [0.0025, 0.0046], [0.0030, 0.0048], [0.0098, 0.0048], [0.0098, 0.0042]],
                   "gold-plate", segments=24, lathe_lobes=[0.0045, 0.88]),
            _lathe(f"{identity}.insulator", at, axis, [[0.0080, 0.0016], [0.0080, 0.0042], [0.0098, 0.0042],
                                                       [0.0098, 0.0016]], "ptfe")]


def bnc_rca_adapter(identity, at, axis, *, pad_db=None):
    """A BNC female to RCA male adapter (lab coax onto an audio socket): the
    RCA nose at `at` (its pin's tip) running along `axis`, a hex flat and a
    knurled body, the BNC female's front at its far end, its mouth facing on
    along `axis`. With `pad_db`, an inline attenuator: the body lengthened
    over its resistor network, its loss marked (a 20 dB pad takes a lab
    generator's volts down to line level)."""
    a = _unit(axis)
    u = _across(a)
    at = np.asarray(at, np.float64)
    extra = PAD_EXTRA if pad_db else 0.0
    parts = _rca_nose(identity, at, a, "bnc-rca-adapter", adapter=["RCA-male", "BNC-female"],
                      **({"pad_db": float(pad_db)} if pad_db else {}))
    h0, h1 = ADAPTER_HEX
    flat = 0.0064 / math.cos(math.pi / 6)
    parts.append(_lathe(f"{identity}.hex", at, a, [[h0, 0.0], [h0, flat], [h1, flat], [h1, 0.0]], "nickel-plate",
                        segments=6, lathe_smooth=False, lathe_phase_deg=30.0))
    base = ADAPTER_BNC_BASE + extra
    parts.append(_lathe(f"{identity}.body", at, a, [[h1, 0.0], [h1, 0.0050], [h1 + 0.0005, 0.0054],
                                                    [base - 0.0005, 0.0054], [base, 0.0050], [base, 0.0]],
                        "nickel-plate", segments=48, lathe_lobes=[0.0052, 0.96]))
    if pad_db:
        parts.append(_lathe(f"{identity}.pad_band", at, a, [[h1 + 0.004, 0.0053], [h1 + 0.004, 0.0057],
                                                            [h1 + 0.004 + 0.006, 0.0057], [h1 + 0.004 + 0.006, 0.0053]],
                            "cable-band-blue"))
    parts += _bnc_front(f"{identity}.bnc", at + a * base, a, u, role="connector-dress", mount="inline")
    return parts


def adapter_reach(pad_db=None):
    """From an adapter's RCA pin tip to its BNC socket's contact (the mouth)."""
    import lab_instrument as lab
    return ADAPTER_BNC_BASE + (PAD_EXTRA if pad_db else 0.0) + lab.BNC_LENGTH


#: a clamp-on (split) ferrite core for a cable: its length, the core's outer
#: radius over a cable of radius r, the hinged polypropylene case around it
FERRITE_LENGTH, FERRITE_WALL = 0.032, 0.0040


def ferrite_clamp(identity, at, axis, cable_radius):
    """A snap-on ferrite choke round a cable at `at` (its middle), along
    `axis`: the grey hinged case, its latch, the ferrite's dark ends showing
    at each end round the cable. It damps common-mode RF on the shield (a
    part to fit where a run picks up hum or radiates, not by default)."""
    a = _unit(axis)
    u, v = _across(a), np.cross(a, _across(a))
    at = np.asarray(at, np.float64)
    L, w = FERRITE_LENGTH, FERRITE_WALL
    ri, ro = cable_radius + 0.0003, cable_radius + 0.0003 + w
    start = at - a * (0.5 * L)
    case_r = ro + 0.0015
    parts = [_lathe(f"{identity}", start, a,
                    [[0.0, ri + 0.0002], [0.0, case_r - 0.0008], [0.0008, case_r], [L - 0.0008, case_r],
                     [L, case_r - 0.0008], [L, ri + 0.0002]], "cable-band-grey", role="ferrite-clamp", segments=24,
                    choke={"kind": "split-ferrite", "impedance_ohm_at_100mhz": 200.0, "cable_od_m": 2 * cable_radius}),
             _lathe(f"{identity}.core", start, a, [[-0.0003, ri], [-0.0003, ro], [L + 0.0003, ro], [L + 0.0003, ri]],
                    "black_matte_paint", segments=24)]
    parts.append(_box(f"{identity}.latch", at + u * (case_r + 0.0010), (0.0040, 0.0012, 0.0060), [v, u, a],
                      "cable-band-grey"))
    parts.append(_box(f"{identity}.hinge", at - u * (case_r + 0.0006), (0.0020, 0.0008, 0.5 * L - 0.002), [v, u, a],
                      "cable-band-grey"))
    return parts


# ---------------------------------------------------------------------
#  MAINS: IEC 60320 cord ends, NEMA plugs and receptacles, IEC 60309
#  pin-and-sleeve, MIL Class L; the strip's push-to-reset breaker
# ---------------------------------------------------------------------
#: where a mains coupler's three contacts sit on its face (u across, v toward
#: the earth side): lab_instrument.MAINS_CONTACT_AT's figures
MAINS_CONTACT_AT = {"line": (0.007, 0.0), "neutral": (-0.007, 0.0), "protective-earth": (0.0, 0.004)}
#: a C13 connector's nose (it goes into a C14 inlet's 24.5 x 16.5 mm
#: recess): half width, half height, the earth side's chamfer, the other
#: corners' softening, and how far it reaches into the recess
C13_NOSE, C13_NOSE_LEN = (0.0120, 0.0080, 0.0033, 0.0006), 0.0085
#: a C14 plug's shroud (it goes over a C13 outlet): the recess, its wall,
#: its depth; the blades (half across, half along, length) and the earth's
C14_SHROUD, C14_SHROUD_WALL, C14_SHROUD_DEPTH = (0.01225, 0.00825, 0.0035), 0.0016, 0.0095
C14_PLUG_BLADE, C14_PLUG_EARTH_LONGER = (0.0009, 0.0020, 0.0070), 0.0008
#: how far each sits home: a C13's face this deep into its inlet's shroud,
#: a C14's shroud this far over its outlet's face
C13_HOME, C14_HOME = 0.0065, 0.0040
#: a moulded mains end's grip and relief, behind its nose or shroud
MAINS_GRIP_LEN, MAINS_RELIEF_LEN = 0.026, 0.028


def _uv(axis, up):
    """(a, u, v) with u x v = -a: u across, v toward `up`, the convention
    mains_detail's keyed C14 outline is traced in."""
    a = _unit(axis)
    up = np.asarray(up, np.float64)
    v = _unit(up - a * float(np.dot(up, a)))
    return a, np.cross(a, v), v


def _keyed(identity, at, a, u, stations, material, role="connector-dress", **attrs):
    """A moulded body lofted through keyed outlines (mesh_primitives.
    keyed_loft_mesh): stations (along a, half width, half height, top
    chamfer, bottom chamfer)."""
    at = np.asarray(at, np.float64)
    zs = [q[0] for q in stations]
    mid = 0.5 * (min(zs) + max(zs))
    v = np.cross(u, a)
    half = (np.abs(u) * max(q[1] for q in stations) + np.abs(v) * max(q[2] for q in stations)
            + np.abs(a) * 0.5 * (max(zs) - min(zs)))             # its reach along the world's axes
    return MachinePart(identity, "structural-member", tuple((at + a * mid).tolist()), tuple(half.tolist()),
                       mass_kg=attrs.pop("mass_kg", 0.004), material=material, part_role=role,
                       attributes={"shape": "keyed-loft", "keyed_axis": a.tolist(), "keyed_u": u.tolist(),
                                   "keyed_stations_m": [[float(q[0] - mid), *map(float, q[1:])] for q in stations],
                                   **attrs})


def _grip(z0, hw, hh, ct, cb, ribs=4, length=MAINS_GRIP_LEN, tail=(0.0075, 0.0068)):
    """A moulded grip's stations from `z0`: a lip, `ribs` finger ridges
    along its sides, and its taper to the relief's root."""
    out = [(z0, hw, hh, ct, cb), (z0 + 0.0015, hw + 0.0007, hh + 0.0007, ct + 0.0002, cb + 0.0002)]
    rib_span = 0.6 * length
    for k in range(2 * ribs):
        z = z0 + 0.0025 + rib_span * (k + 0.5) / (2 * ribs)
        g = 0.0004 if k % 2 == 0 else 0.0
        out.append((z, hw + 0.0003 + g, hh + 0.0003 + g, ct + 0.0002, cb + 0.0002))
    out += [(z0 + 0.0025 + rib_span + 0.002, hw + 0.0002, hh + 0.0002, ct, cb),
            (z0 + length, tail[0], tail[1], 0.0025, 0.0025)]
    return out


def _mains_relief(identity, at, a, z0, r0=0.0060, r1=0.0042, length=MAINS_RELIEF_LEN, material="pvc-grey-light"):
    """A moulded mains cord relief: a ribbed taper from the grip to the cord."""
    prof = [[z0, 0.0], [z0, r0]]
    for k in range(7):
        z = z0 + length * (k + 0.5) / 7
        r = r0 + (r1 - r0) * (k + 0.5) / 7
        prof += [[z - 0.0012, r], [z, r + 0.00045], [z + 0.0012, r]]
    prof += [[z0 + length, r1], [z0 + length, 0.0]]
    return _lathe(f"{identity}.relief", at, a, prof, material, segments=24)


def iec_c13(identity, at, axis, up=(0.0, 1.0, 0.0), *, material="pvc-grey-light"):
    """An IEC 60320 C13 connector: the cord-end socket that goes into an
    instrument's C14 inlet. `at` its mating face, `axis` back into its
    cord; the nose keyed by its chamfered earth side (toward `up`), the
    three socket slots in its face, a ribbed grip and a moulded relief."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    hw, hh, ct, cb = C13_NOSE
    parts = [_keyed(identity, at, a, u, [(0.0, hw, hh, ct, cb), (C13_NOSE_LEN, hw, hh, ct, cb)], material,
                    role="mains-plug", connector="IEC-60320-C13", connector_gender="female")]
    parts.append(_keyed(f"{identity}.grip", at, a, u, _grip(C13_NOSE_LEN, hw + 0.0018, hh + 0.0020, ct + 0.0008,
                                                             cb + 0.0014), material))
    for core, (cu, cv) in MAINS_CONTACT_AT.items():
        parts.append(_box(f"{identity}.slot_{core}", at + u * cu + v * cv - a * 0.00008, (0.0011, 0.0024, 0.0001),
                          [u, v, a], "black_matte_paint"))
    parts.append(_mains_relief(identity, at, a, C13_NOSE_LEN + MAINS_GRIP_LEN))
    return parts


def iec_c14_plug(identity, at, axis, up=(0.0, 1.0, 0.0), *, material="pvc-grey-light"):
    """An IEC 60320 C14 plug: the cord end that goes into a strip's C13
    outlet. `at` its shroud's mouth, `axis` back into its cord: the keyed
    shroud, three nickel blades standing in it (earth the longer), the grip
    and the relief."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    from mains_detail import _keyed_outline
    hw, hh, c = C14_SHROUD
    shroud = MachinePart(identity, "structural-member", tuple((at + a * 0.5 * C14_SHROUD_DEPTH).tolist()),
                         tuple((np.abs(u) * (hw + C14_SHROUD_WALL) + np.abs(v) * (hh + C14_SHROUD_WALL)
                                + np.abs(a) * 0.5 * C14_SHROUD_DEPTH).tolist()), mass_kg=0.004,
                         material=material, part_role="mains-plug",
                         attributes={"shape": "folded-sheet", "sheet_path_m": _keyed_outline(hw, hh, c),
                                     "sheet_thickness_m": C14_SHROUD_WALL, "sheet_axis": (-a).tolist(),
                                     "sheet_half_length_m": 0.5 * C14_SHROUD_DEPTH,
                                     "sheet_u": u.tolist(), "sheet_v": v.tolist(),
                                     "connector": "IEC-60320-C14", "connector_gender": "male"})
    W = C14_SHROUD_WALL
    parts = [shroud,
             _keyed(f"{identity}.grip", at, a, u, _grip(C14_SHROUD_DEPTH, hw + W, hh + W, c + 0.6 * W, 0.0008),
                    material)]
    bx, by, bl = C14_PLUG_BLADE
    for core, (cu, cv) in MAINS_CONTACT_AT.items():
        length = bl + (C14_PLUG_EARTH_LONGER if core == "protective-earth" else 0.0)
        parts.append(_box(f"{identity}.blade_{core}", at + u * cu + v * cv + a * (C14_SHROUD_DEPTH - 0.5 * length),
                          (bx, by, 0.5 * length), [u, v, a], "nickel-plate"))
    parts.append(_mains_relief(identity, at, a, C14_SHROUD_DEPTH + MAINS_GRIP_LEN))
    return parts


#: NEMA 5 blades (ANSI C73): the flat blades' spacing, width, thickness and
#: length; the round earth pin's diameter, length and drop below the blades
NEMA_BLADE_SPACING, NEMA_BLADE = 0.0127, (0.00635, 0.0015, 0.0159)
NEMA_NEUTRAL_15, NEMA_EARTH = 0.0079, (0.0047, 0.0187, 0.0119)


def nema_plug(identity, at, axis, up=(0.0, 1.0, 0.0), *, amps=15, material="pvc-grey-light"):
    """A NEMA 5-15P (or, `amps` 20, a 5-20P: its neutral blade turned
    across) moulded plug: `at` its face, `axis` back into its cord. Hot
    blade narrow, neutral wide (polarised), the round earth pin below."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    stations = [(0.0, 0.0170, 0.0145, 0.0045, 0.0045), (0.0015, 0.0178, 0.0153, 0.0048, 0.0048)]
    stations += _grip(0.0040, 0.0178, 0.0153, 0.0048, 0.0048, ribs=3, length=0.026, tail=(0.0072, 0.0068))[1:]
    parts = [_keyed(identity, at, a, u, stations, material, role="mains-plug",
                    connector=f"NEMA-5-{amps}P", connector_gender="male")]
    w, t, length = NEMA_BLADE
    top = 0.0035
    for side, name in ((1.0, "hot"), (-1.0, "neutral")):
        centre = at + u * side * 0.5 * NEMA_BLADE_SPACING + v * top - a * 0.5 * length
        if name == "neutral" and amps == 20:          # the 5-20P's neutral lies across (its T slot's foot)
            parts.append(_box(f"{identity}.blade_{name}", centre, (0.5 * w, 0.5 * t, 0.5 * length), [u, v, a],
                              "brass"))
        else:
            ww = NEMA_NEUTRAL_15 if name == "neutral" else w
            parts.append(_box(f"{identity}.blade_{name}", centre, (0.5 * t, 0.5 * ww, 0.5 * length), [u, v, a],
                              "brass"))
        parts.append(_lathe(f"{identity}.blade_{name}_hole", centre - a * (0.5 * length - 0.0035), u,
                            [[-0.5 * t - 0.0001, 0.0], [-0.5 * t - 0.0001, 0.0016], [0.5 * t + 0.0001, 0.0016],
                             [0.5 * t + 0.0001, 0.0]], "black_matte_paint", segments=12))
    d, el, drop = NEMA_EARTH
    r = 0.5 * d
    parts.append(_lathe(f"{identity}.earth_pin", at + v * (top - drop), -a,
                        [[0.0, 0.0], [0.0, r], [el - r, r], [el - 0.4 * r, 0.75 * r], [el, 0.0]], "brass", segments=16))
    parts.append(_mains_relief(identity, at, a, 0.0040 + 0.026, r0=0.0062, r1=0.0045))
    return parts


def nema_receptacle(identity, at, axis, up=(0.0, 1.0, 0.0), *, amps=20, material="ivory-nylon"):
    """A NEMA 5-20R (or 5-15R) single receptacle on a panel: `at` its face,
    `axis` out of the panel. The moulded face, its two blade slots (the
    neutral a T on a 5-20R), the round earth hole below, the brass yoke's
    ears and their screws."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    parts = [_keyed(identity, at, a, u, [(0.0, 0.0175, 0.0205, 0.0035, 0.0035),
                                           (0.0045, 0.0175, 0.0205, 0.0035, 0.0035),
                                           (0.0060, 0.0165, 0.0195, 0.0030, 0.0030)], material,
                    role="mains-receptacle", connector=f"NEMA-5-{amps}R", connector_gender="female")]
    face = at + a * 0.0060
    w, t, _length = NEMA_BLADE
    top = 0.0045
    dark = lambda name, c, half: _box(f"{identity}.{name}", c + a * 0.00008, half, [u, v, a], "black_matte_paint")  # noqa: E731
    parts.append(dark("slot_hot", face + u * 0.5 * NEMA_BLADE_SPACING + v * top, (0.0010, 0.0037, 0.0001)))
    parts.append(dark("slot_neutral", face - u * 0.5 * NEMA_BLADE_SPACING + v * top,
                      (0.0010, 0.0044 if amps == 15 else 0.0037, 0.0001)))
    if amps == 20:
        parts.append(dark("slot_neutral_t", face - u * 0.5 * NEMA_BLADE_SPACING + v * (top - 0.0030),
                          (0.0037, 0.0010, 0.0001)))
    parts.append(_lathe(f"{identity}.earth_hole", face + v * (top - NEMA_EARTH[2]) + a * 0.00008, a,
                        [[-0.0001, 0.0], [-0.0001, 0.0028], [0.0, 0.0028], [0.0, 0.0]], "black_matte_paint",
                        segments=16))
    for side in (1.0, -1.0):
        ear = at + v * side * 0.0270
        parts.append(_box(f"{identity}.yoke_{'top' if side > 0 else 'bottom'}", ear + a * 0.0004,
                          (0.0090, 0.0060, 0.0004), [u, v, a], "brass"))
        parts.append(_lathe(f"{identity}.yoke_screw_{'top' if side > 0 else 'bottom'}", ear + a * 0.0008, a,
                            [[0.0, 0.0], [0.0, 0.0028], [0.0010, 0.0026], [0.0016, 0.0], ], "brass", segments=16))
    return parts


#: IEC 60309 pin-and-sleeve, the 60 A size (a 3P+E): the sleeve's
#: radius, the pins' pitch circle, the line pins' and the earth's radii;
#: the colour code is by voltage (red 380-480 V, blue 200-250 V)
IEC60309 = {"sleeve_r": 0.0300, "pitch_r": 0.0190, "pin_r": 0.0040, "earth_r": 0.0050, "pin_len": 0.030}
IEC60309_COLOUR = {480: "cable-band-red", 400: "cable-band-red", 240: "cable-band-blue", 230: "cable-band-blue",
                   125: "cable-band-yellow"}


def _clock(h, r):
    """A point `r` out at clock hour `h` (12 up) on a pin-and-sleeve face."""
    t = math.radians(90.0 - 30.0 * h)
    return r * math.cos(t), r * math.sin(t)


def iec60309_plug(identity, at, axis, up=(0.0, 1.0, 0.0), *, volts=480, clock=7):
    """An IEC 60309 3P+E pin-and-sleeve plug: `at` its sleeve's mouth,
    `axis` back into its cord. The sleeve in the voltage's colour, three
    line pins on a pitch circle and the larger earth pin at `clock` hours
    (the key that keeps voltages apart), the coupling ring, the body and
    the cable gland."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    g, col = IEC60309, IEC60309_COLOUR.get(volts, "cable-band-red")
    R, L, floor = g["sleeve_r"], 0.040, 0.032
    parts = [_lathe(identity, at, a, [[0.0, R - 0.0025], [0.0, R], [L, R], [L, 0.0], [floor, 0.0],
                                     [floor, R - 0.0025]], col, role="mains-plug", segments=40,
                    connector=f"IEC-60309-3P+E-{clock}h", connector_gender="male")]
    parts.append(_lathe(f"{identity}.ring", at + a * 0.018, a,
                        [[0.0, 0.0], [0.0, R + 0.0030], [0.0025, R + 0.0042], [0.0140, R + 0.0042],
                         [0.0165, R + 0.0030], [0.0165, 0.0]], "black-nylon", segments=48,
                        lathe_lobes=[R + 0.0036, 0.96]))
    parts.append(_lathe(f"{identity}.body", at + a * L, a,
                        [[0.0, 0.0], [0.0, R + 0.0010], [0.045, R - 0.0020], [0.055, 0.016], [0.055, 0.0]], col,
                        segments=40))
    parts.append(_lathe(f"{identity}.gland", at + a * (L + 0.055), a,
                        [[0.0, 0.0], [0.0, 0.0140], [0.006, 0.0140], [0.008, 0.0120], [0.022, 0.0105],
                         [0.022, 0.0]], "black-nylon", segments=6))
    lines = [h for h in (1, 5, 9, 11, 3, 7) if h != clock][:3]
    for k, h in enumerate(lines + [clock]):
        x, y = _clock(h, g["pitch_r"])
        r = g["earth_r"] if h == clock else g["pin_r"]
        reach = floor - 0.004                                 # the tips stand back inside the sleeve
        parts.append(_lathe(f"{identity}.pin_{'earth' if h == clock else k + 1}", at + u * x + v * y + a * floor, -a,
                            [[0.0, 0.0], [0.0, r], [reach - r, r], [reach - 0.4 * r, 0.75 * r], [reach, 0.0]],
                            "brass", segments=16))
    parts.append(_box(f"{identity}.key", at + v * (R - 0.0010) + a * 0.003, (0.0020, 0.0010, 0.003), [u, v, a], col))
    return parts


def iec60309_receptacle(identity, at, axis, up=(0.0, 1.0, 0.0), *, volts=480, clock=7):
    """An IEC 60309 3P+E panel receptacle: `at` on the panel, `axis` out of
    it. A square mounting flange with four screws, the barrel in the
    voltage's colour, its hinged lid (shut: it springs closed when no plug
    is in), the socket tubes inside on the plug's pitch circle with
    the earth socket at `clock`."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    g, col = IEC60309, IEC60309_COLOUR.get(volts, "cable-band-red")
    R = g["sleeve_r"] - 0.0030                       # the plug's sleeve goes over the barrel
    side = 0.046
    parts = [_keyed(identity, at, a, u, [(0.0, side, side, 0.006, 0.006), (0.0060, side, side, 0.006, 0.006),
                                         (0.0080, side - 0.002, side - 0.002, 0.005, 0.005)], col,
                    role="mains-receptacle", connector=f"IEC-60309-3P+E-{clock}h", connector_gender="female")]
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(_lathe(f"{identity}.screw_{'l' if sx < 0 else 'r'}{'b' if sy < 0 else 't'}",
                                at + u * sx * (side - 0.0060) + v * sy * (side - 0.0060) + a * 0.0080, a,
                                [[0.0, 0.0], [0.0, 0.0030], [0.0012, 0.0027], [0.0016, 0.0]], "nickel-plate",
                                segments=16))
    base = at + a * 0.0080
    parts.append(_lathe(f"{identity}.barrel", base, a, [[0.0, 0.0], [0.0, R + 0.0040], [0.004, R + 0.0040],
                                                         [0.006, R], [0.034, R], [0.034, R - 0.0030],
                                                         [0.010, R - 0.0030], [0.010, 0.0]], col, segments=40))
    floor = base + a * 0.010
    for k, h in enumerate([h for h in (1, 5, 9, 11, 3, 7) if h != clock][:3] + [clock]):
        x, y = _clock(h, g["pitch_r"])
        r = (g["earth_r"] if h == clock else g["pin_r"]) + 0.0015
        parts.append(_lathe(f"{identity}.socket_{'earth' if h == clock else k + 1}", floor + u * x + v * y, a,
                            [[0.0, 0.0], [0.0, r], [0.006, r], [0.006, r - 0.0012], [0.001, r - 0.0012],
                             [0.001, 0.0]], "black-nylon", segments=16))
    hinge = base + a * 0.034 + v * (R + 0.0040)
    parts.append(_lathe(f"{identity}.lid", base + a * 0.0355 + v * 0.0, a,
                        [[0.0, 0.0], [0.0, R + 0.0050], [0.004, R + 0.0050], [0.006, R + 0.0010],
                         [0.006, 0.0]], col, segments=40))
    parts.append(_box(f"{identity}.hinge", hinge + a * 0.0015, (0.0110, 0.0025, 0.0030), [u, v, a], col))
    return parts


#: MIL-DTL-22992 Class L, shell 32: the receptacle flange's side and screw
#: spacing (p.468 S and R), the barrel's radius and depths
CLASS_L = {"flange": 2.625 * 0.0254, "holes": 2.062 * 0.0254, "hole_d": 0.209 * 0.0254,
           "barrel_r": 0.0270, "front": 2.188 * 0.0254, "rear": 1.376 * 0.0254}
#: its insert's five contacts (hardware_catalogue.class_l_32_12's layout):
#: (letter, x, y, contact size: "4" power, "6N" earth)
CLASS_L_CONTACTS = (("A", -0.010, 0.013, 4), ("N", 0.010, 0.013, 4), ("B", 0.015, -0.007, 4),
                    ("C", -0.015, -0.007, 4), ("G", 0.0, -0.019, 6))


def class_l_receptacle(identity, at, axis, up=(0.0, 1.0, 0.0)):
    """A Class L shell-32 wall receptacle: `at` on the panel, `axis` out.
    The square flange (2.625 in) with four screws on a 2.062 in square,
    the olive drab barrel with its double-stub coupling thread, the insert
    with its five sockets (A, N, B, C and the earth G), the dust cap's
    chain lug."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    c = CLASS_L
    s = 0.5 * c["flange"]
    parts = [_keyed(identity, at, a, u, [(0.0, s, s, 0.004, 0.004), (0.0032, s, s, 0.004, 0.004)],
                    "olive-drab-anodise", role="mains-receptacle", connector="MIL-DTL-22992-Class-L-32-12",
                    connector_gender="female")]
    h = 0.5 * c["holes"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(_lathe(f"{identity}.screw_{'l' if sx < 0 else 'r'}{'b' if sy < 0 else 't'}",
                                at + u * sx * h + v * sy * h + a * 0.0032, a,
                                [[0.0, 0.0], [0.0, 0.5 * c["hole_d"] + 0.0014], [0.0018, 0.5 * c["hole_d"] + 0.0010],
                                 [0.0022, 0.0]], "nickel-plate", segments=16))
    R, front = c["barrel_r"], c["front"] - 0.0032
    prof = [[0.0, 0.0], [0.0, R + 0.0020], [0.004, R + 0.0020], [0.004, R]]
    for k in range(6):                                          # the double-stub thread's crests
        z = 0.010 + k * 0.0042
        prof += [[z, R], [z + 0.0010, R + 0.0011], [z + 0.0021, R + 0.0011], [z + 0.0031, R]]
    prof += [[front, R], [front, R - 0.0030], [0.008, R - 0.0030], [0.008, 0.0]]
    parts.append(_lathe(f"{identity}.barrel", at + a * 0.0032, a, prof, "olive-drab-anodise", segments=48))
    insert = at + a * (0.0032 + 0.008)
    parts.append(_lathe(f"{identity}.insert", insert, a, [[0.0, 0.0], [0.0, R - 0.0031], [0.010, R - 0.0031],
                                                           [0.010, 0.0]], "black-nylon", segments=48))
    for letter, x, y, size in CLASS_L_CONTACTS:
        r = 0.0035 if size == 4 else 0.0028
        parts.append(_lathe(f"{identity}.socket_{letter}", insert + u * x + v * y + a * 0.010, a,
                            [[-0.0002, 0.0], [-0.0002, r], [0.0001, r], [0.0001, 0.0]], "black_matte_paint",
                            segments=16))
        parts.append(_lathe(f"{identity}.socket_{letter}_contact", insert + u * x + v * y + a * 0.004, a,
                            [[0.0, 0.0], [0.0, 0.55 * r], [0.0058, 0.55 * r], [0.0058, 0.0]], "brass", segments=12))
    parts.append(_box(f"{identity}.key", insert + v * (R - 0.0040) + a * 0.008, (0.0025, 0.0012, 0.0020),
                      [u, v, a], "olive-drab-anodise"))
    parts.append(_lathe(f"{identity}.chain_lug", at + u * (s - 0.004) + v * 0.0 + a * 0.0032, u,
                        [[-0.0010, 0.0], [-0.0010, 0.0040], [0.0010, 0.0040], [0.0010, 0.0]], "olive-drab-anodise",
                        segments=16))
    return parts


def class_l_plug(identity, at, axis, up=(0.0, 1.0, 0.0)):
    """A Class L shell-32 cable plug: `at` its coupling nut's mouth, `axis`
    back into its cable. The knurled coupling nut that threads onto the
    receptacle's barrel, the pins in their insert, the backshell and its
    two-screw cable clamp."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    c = CLASS_L
    R = c["barrel_r"] + 0.0030
    parts = [_lathe(identity, at, a, [[0.0, R - 0.0010], [0.0, R + 0.0040], [0.030, R + 0.0040], [0.032, R + 0.0020],
                                     [0.032, 0.0], [0.012, 0.0], [0.012, R - 0.0010]],
                    "olive-drab-anodise", role="mains-plug", segments=72, lathe_lobes=[R + 0.0030, 0.97],
                    connector="MIL-DTL-22992-Class-L-32-12", connector_gender="male")]
    face = at + a * 0.012
    for letter, x, y, size in CLASS_L_CONTACTS:
        r = 0.0024 if size == 4 else 0.0019
        parts.append(_lathe(f"{identity}.pin_{letter}", face + u * x + v * y, -a,
                            [[0.0, 0.0], [0.0, r], [0.0085, r], [0.0100, 0.5 * r], [0.0100, 0.0]], "brass",
                            segments=12))
    parts.append(_lathe(f"{identity}.backshell", at + a * 0.032, a,
                        [[0.0, 0.0], [0.0, R + 0.0010], [0.020, R - 0.0020], [0.030, 0.019], [0.030, 0.0]],
                        "olive-drab-anodise", segments=48))
    clamp = at + a * 0.068
    parts.append(_box(f"{identity}.clamp", clamp, (0.022, 0.006, 0.006), [u, v, a], "olive-drab-anodise"))
    for side in (-1.0, 1.0):
        parts.append(_lathe(f"{identity}.clamp_screw_{'l' if side < 0 else 'r'}", clamp + u * side * 0.016 + v * 0.006,
                            v, [[0.0, 0.0], [0.0, 0.0026], [0.0024, 0.0026], [0.0024, 0.0]], "nickel-plate",
                            segments=6))
    parts.append(_lathe(f"{identity}.saddle", at + a * 0.062, a,
                        [[0.0, 0.0], [0.0, 0.0150], [0.012, 0.0150], [0.012, 0.0]], "olive-drab-anodise",
                        segments=32))
    return parts


def push_breaker(identity, at, axis, up=(0.0, 1.0, 0.0), *, rating_a=15):
    """A push-to-reset thermal circuit breaker on a panel (the kind a rack
    strip carries): `at` on the panel, `axis` out. Its threaded bushing and
    hex nut, and the black button; tripped, the button stands out to show
    its white band (`tripped`)."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    parts = [_lathe(identity, at, a, [[0.0, 0.0], [0.0, 0.0047], [0.0080, 0.0047], [0.0080, 0.0]], "nickel-plate",
                    role="circuit-breaker", segments=24, breaker_rating_a=float(rating_a),
                    connector=None)]
    parts.append(_lathe(f"{identity}.nut", at, a, [[0.0, 0.0], [0.0, 0.0072], [0.0030, 0.0072], [0.0030, 0.0]],
                        "nickel-plate", segments=6))
    parts.append(_lathe(f"{identity}.band", at + a * 0.0080, a, [[0.0, 0.0], [0.0, 0.0036], [0.0015, 0.0036],
                                                                  [0.0015, 0.0]], "ptfe"))
    parts.append(_lathe(f"{identity}.button", at + a * 0.0080, a,
                        [[0.0, 0.0], [0.0, 0.0038], [0.0060, 0.0038], [0.0072, 0.0030], [0.0075, 0.0]],
                        "black-nylon", segments=24))
    return parts


# ---------------------------------------------------------------------
#  XLR (IEC 61076-2-103): DMX512 rides the five-pin, audio the three
# ---------------------------------------------------------------------
#: the D-size panel connector: flange square, its two screw holes on the
#: diagonal's pitch, the barrel's radius, the insert's pin circle
XLR = dict(flange=0.026, holes=0.024, barrel_r=0.0120, pin_circle_r=0.0049)


def xlr_jack(identity, at, axis, up=(0.0, 1.0, 0.0), *, pins=5, gender="female", label=None):
    """A D-size XLR panel connector: `at` on the panel, `axis` out. The
    square nickel flange with its two diagonal screws, the barrel, the
    black insert with `pins` contacts on their circle (a female's sockets,
    a male's pins inside a shroud), the latch (a female's push tab, a
    male's slot in its shroud) at the top."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    c = XLR
    s = 0.5 * c["flange"]
    parts = [_keyed(identity, at, a, u, [(0.0, s, s, 0.003, 0.003), (0.0016, s, s, 0.003, 0.003)],
                    "nickel-plate", role="xlr-jack", connector=f"XLR-{pins}", connector_gender=gender,
                    **({"control_label": label} if label else {}))]
    h = 0.5 * c["holes"] / math.sqrt(2.0)
    for k, (sx, sy) in enumerate(((-1, 1), (1, -1))):
        parts.append(_lathe(f"{identity}.screw_{k}", at + u * sx * h + v * sy * h + a * 0.0016, a,
                            [[0.0, 0.0], [0.0, 0.0016], [0.0010, 0.0014], [0.0012, 0.0]], "nickel-plate",
                            segments=12))
    R = c["barrel_r"]
    parts.append(_lathe(f"{identity}.barrel", at + a * 0.0016, a,
                        [[0.0, 0.0], [0.0, R], [0.0040, R], [0.0046, R - 0.0006], [0.0046, R - 0.0010],
                         [0.0010, R - 0.0010], [0.0010, 0.0]], "nickel-plate", segments=40))
    insert = at + a * 0.0026
    deep = 0.0 if gender == "female" else -0.0006
    parts.append(_lathe(f"{identity}.insert", insert, a, [[0.0, 0.0], [0.0, R - 0.0011], [0.0016 + deep, R - 0.0011],
                                                         [0.0016 + deep, 0.0]], "black-nylon", segments=40))
    angles = {3: (90 + 120, 90 - 120, 270), 4: (45, 135, 225, 315),
              5: (90 + 55, 90 - 55, 270 + 70, 270 - 70, 270)}.get(pins) or \
        tuple(90 + 360.0 * k / pins for k in range(pins))
    for k, deg in enumerate(angles[:pins]):
        q = insert + a * (0.0016 + deep) + u * c["pin_circle_r"] * math.cos(math.radians(deg)) \
            + v * c["pin_circle_r"] * math.sin(math.radians(deg))
        if gender == "female":
            parts.append(_lathe(f"{identity}.socket_{k + 1}", q, a, [[-0.0002, 0.0], [-0.0002, 0.0009],
                                                                   [0.0001, 0.0009], [0.0001, 0.0]],
                                "black_matte_paint", segments=10))
        else:
            parts.append(_lathe(f"{identity}.pin_{k + 1}", q, a, [[0.0, 0.0], [0.0, 0.0008], [0.0024, 0.0008],
                                                                [0.0030, 0.0004], [0.0030, 0.0]], "gold-plate",
                                segments=10))
    if gender == "female":
        parts.append(_box(f"{identity}.latch", at + v * (R + 0.0012) + a * 0.0026, (0.0030, 0.0010, 0.0012),
                          [u, v, a], "black-nylon"))
    return parts


# ---------------------------------------------------------------------
#  PANEL MAINS OUTLETS, PROTECTION, BATTERY AND RIBBON CONNECTORS
# ---------------------------------------------------------------------
#: an IEC 60320 C19 nose (the 16 A coupler): half width, half height; its
#: corners square, its three contacts flat blades lying across
C19_NOSE = (0.0122, 0.0088, 0.0012, 0.0012)
C19_CONTACT_AT = {"line": (0.0060, -0.0030), "neutral": (-0.0060, -0.0030), "protective-earth": (0.0, 0.0040)}


def _iec_outlet(identity, at, axis, up, nose, contacts, connector, slot_half, *, side, label=None):
    """A snap-in IEC panel outlet: the flange round its well, the dark well
    the plug's shroud slides into, the female insert standing in the well,
    its slots; ports: the mains contacts on its face, role mains-<side>-<core>."""
    from assembly_ports import PartPort
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    hw, hh, ct, cb = nose
    rim = 0.0018                                         # a snap-in outlet's well wall
    attrs = {"connector": connector, "connector_gender": "female", "face_normal": a.tolist()}
    if label:
        attrs["control_label"] = label
    flange = _keyed(identity, at, a, u, [(0.0, hw + rim + 0.0012, hh + rim + 0.0012, ct + 0.002, cb + 0.002),
                                         (0.0018, hw + rim + 0.0012, hh + rim + 0.0012, ct + 0.002, cb + 0.002)],
                    "black-nylon", role="mains-receptacle", **attrs)
    parts = [flange,
             _keyed(f"{identity}.well", at, a, u, [(0.0018, hw + rim, hh + rim, ct + 0.0015, cb + 0.0015),
                                                   (0.0019, hw + rim, hh + rim, ct + 0.0015, cb + 0.0015)],
                    "black_matte_paint"),
             _keyed(f"{identity}.insert", at, a, u, [(0.0010, hw, hh, ct, cb), (0.0021, hw, hh, ct, cb)],
                    "black-nylon")]
    face = at + a * 0.0021
    for core, (cu, cv) in contacts.items():
        parts.append(_box(f"{identity}.slot_{core}", face + u * cu + v * cv + a * 0.00006, slot_half(core),
                          [u, v, a], "black_matte_paint"))
        flange.ports.append(PartPort(f"{identity}.{core}", identity, "electrical-contact", face + u * cu + v * cv,
                                     a.copy(), 0.002, False, fluid="electricity", role=f"mains-{side}-{core}"))
    return parts


def iec_c13_outlet(identity, at, axis, up=(0.0, 1.0, 0.0), *, side="output", label=None):
    """A C13 outlet on a panel (a UPS's or a PDU's): takes a C14 plug."""
    return _iec_outlet(identity, at, axis, up, C13_NOSE, MAINS_CONTACT_AT, "IEC-60320-C13",
                       lambda core: (0.0011, 0.0024, 0.0001) if core != "protective-earth" else (0.0011, 0.0024, 0.0001),
                       side=side, label=label)


def iec_c19_outlet(identity, at, axis, up=(0.0, 1.0, 0.0), *, side="output", label=None):
    """A C19 outlet on a panel (16 A: a big UPS's high-current socket): takes a C20 plug."""
    return _iec_outlet(identity, at, axis, up, C19_NOSE, C19_CONTACT_AT, "IEC-60320-C19",
                       lambda core: (0.0030, 0.0010, 0.0001), side=side, label=label)


def panel_fuse_holder(identity, at, axis, *, rating_a=10, size="5x20"):
    """A panel-mount fuse holder (5 x 20 mm cartridge): its threaded body
    and hex nut on the panel, the knurled bayonet cap with its screwdriver
    slot."""
    a = _unit(axis)
    at = np.asarray(at, np.float64)
    parts = [_lathe(identity, at, a, [[0.0, 0.0], [0.0, 0.0072], [0.0016, 0.0072], [0.0016, 0.0058],
                                      [0.0040, 0.0058], [0.0040, 0.0]], "black-nylon", role="fuse-holder",
                    segments=28, fuse={"rating_a": float(rating_a), "size": size}, connector=None),
             _lathe(f"{identity}.nut", at - a * 0.0004, a, [[0.0, 0.0], [0.0, 0.0085], [0.0004, 0.0085],
                                                            [0.0004, 0.0]], "nickel-plate", segments=6)]
    cap = [[0.0, 0.0], [0.0, 0.0055]]
    for k in range(10):                                   # the cap's knurl
        z = 0.0042 + 0.0110 * (k + 0.5) / 10
        cap += [[z - 0.0004, 0.0055], [z, 0.0058], [z + 0.0004, 0.0055]]
    cap += [[0.0160, 0.0052], [0.0165, 0.0045], [0.0165, 0.0]]
    parts.append(_lathe(f"{identity}.cap", at, a, cap, "black-nylon", segments=40))
    t = _across(a)
    parts.append(_box(f"{identity}.cap_slot", at + a * 0.01655, (0.0035, 0.0005, 0.0001),
                      [t, np.cross(a, t), a], "black_matte_paint"))
    return parts


def magnetic_breaker(identity, at, axis, up=(0.0, 1.0, 0.0), *, rating_a=30, poles=1):
    """A hydraulic-magnetic rocker-handle circuit breaker on a panel (a big
    UPS's input protection): its moulded bezel, the handle standing in it
    (ON up), its white rating."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    w = 0.0095 * poles
    parts = [_keyed(identity, at, a, u, [(0.0, w + 0.003, 0.0215, 0.001, 0.001),
                                         (0.0030, w + 0.003, 0.0215, 0.001, 0.001)], "black-nylon",
                    role="circuit-breaker", breaker_rating_a=float(rating_a), breaker_poles=poles,
                    breaker_kind="hydraulic-magnetic", connector=None),
             _keyed(f"{identity}.well", at, a, u, [(0.0030, w, 0.0180, 0.0005, 0.0005),
                                                   (0.0031, w, 0.0180, 0.0005, 0.0005)], "black_matte_paint")]
    tilt = math.radians(14.0)
    hv = v * math.cos(tilt) + a * math.sin(tilt)
    ha = np.cross(u, hv)
    parts.append(_box(f"{identity}.handle", at + a * 0.0052 + v * 0.0035, (w - 0.0015, 0.0120, 0.0024),
                      [u, hv, ha], "black-nylon", role="control-dress"))
    parts.append(_box(f"{identity}.rating", at + a * 0.0031 + v * -0.0155, (0.0040, 0.0016, 0.00005),
                      [u, v, a], "white-enamel"))
    return parts


#: Anderson SB50: the housing (half width, half height, length), its two
#: flat contacts' pitch; grey is the 36 V colour, red 24 V
SB50 = dict(half=(0.0115, 0.0100), length=0.046, pitch=0.0100)


def anderson_sb50(identity, at, axis, up=(0.0, 1.0, 0.0), *, colour="grey", gauge_awg=6, cable=True):
    """An Anderson SB50 genderless battery connector: its moulded housing
    (the mating face at `at`, the cable entry along `axis`), the two flat
    silver contacts in the face's windows, the cable pair leaving the back."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    hw, hh = SB50["half"]
    mat = {"grey": "pvc-grey-light", "red": "cable-band-red", "blue": "cable-band-blue"}[colour]
    parts = [_keyed(identity, at, a, u, [(0.0, hw, hh, 0.002, 0.002), (0.004, hw + 0.0006, hh + 0.0006, 0.002, 0.002),
                                         (SB50["length"] - 0.006, hw + 0.0006, hh + 0.0006, 0.002, 0.002),
                                         (SB50["length"], hw - 0.002, hh - 0.003, 0.002, 0.002)], mat,
                    role="dc-connector", connector="Anderson-SB50", connector_gender="hermaphroditic")]
    for k, side in enumerate((-1.0, 1.0)):
        c = at + u * side * 0.5 * SB50["pitch"]
        parts.append(_box(f"{identity}.window_{k}", c + a * 0.00006, (0.0035, 0.0062, 0.0001), [u, v, a],
                          "black_matte_paint"))
        parts.append(_box(f"{identity}.contact_{k}", c + v * 0.0020 + a * 0.0030, (0.0028, 0.0006, 0.0030),
                          [u, v, a], "nickel-plate"))
        if cable:
            r = 0.0045 if gauge_awg <= 6 else 0.0032
            tail = at + a * SB50["length"]
            parts.append(_tube(f"{identity}.lead_{k}", [c + a * SB50["length"] - a * 0.002,
                                                        c + a * (SB50["length"] + 0.030)],
                               r, "cable-band-red" if side > 0 else "black_matte_paint", sides=12))
    return parts


#: a 0.1 in (2.54 mm) IDC box header and its ribbon: pitch, the shroud's
#: reach past the pin field (lengthwise, across), its height
IDC_PITCH, IDC_SHROUD_END, IDC_SHROUD_SIDE, IDC_HEIGHT = 0.00254, 0.0038, 0.0024, 0.0090


def idc_header(identity, at, along, up=(0.0, 1.0, 0.0), *, pins=10):
    """A shrouded 2-row box header standing on a board at `at`, its rows
    along `along`, the mouth facing `up`: the black shroud with its keying
    notch, the gold square posts inside."""
    n = _unit(up)
    t = _unit(np.asarray(along, float) - n * float(np.dot(along, n)))
    w = np.cross(n, t)
    at = np.asarray(at, np.float64)
    cols = pins // 2
    half_l = 0.5 * (cols - 1) * IDC_PITCH + IDC_SHROUD_END
    half_w = 0.5 * IDC_PITCH + IDC_SHROUD_SIDE
    parts = [_box(identity, at + n * 0.5 * IDC_HEIGHT, (half_l, half_w, 0.5 * IDC_HEIGHT), [t, w, n], "black-nylon",
                  role="ribbon-header", connector=f"IDC-{pins}", connector_gender="male", pins=pins),
             _box(f"{identity}.mouth", at + n * (IDC_HEIGHT + 0.00005), (half_l - 0.0010, half_w - 0.0010, 0.00005),
                  [t, w, n], "black_matte_paint"),
             _box(f"{identity}.key", at + n * (IDC_HEIGHT - 0.0030) + w * (half_w - 0.0004),
                  (0.0022, 0.0005, 0.0030), [t, w, n], "black_matte_paint")]
    for k in range(cols):
        for r in (-0.5, 0.5):
            p = at + t * (-0.5 * (cols - 1) + k) * IDC_PITCH + w * r * IDC_PITCH
            parts.append(_box(f"{identity}.pin_{k}_{'a' if r < 0 else 'b'}", p + n * (IDC_HEIGHT - 0.0028),
                              (0.00032, 0.00032, 0.0026), [t, w, n], "gold-plate"))
    return parts


def ribbon_socket(identity, at, frame, pins):
    """An IDC cable socket at the mouth of its matching box header."""
    half_l = 0.5 * (pins // 2 - 1) * IDC_PITCH + 0.0030
    frame = np.asarray(frame, dtype=float)
    return _box(identity, np.asarray(at) - 0.001 * frame[2],
                (half_l, 0.5 * IDC_PITCH + 0.0016, 0.0030), frame, "pvc-insulation",
                role="ribbon-socket", connector=f"IDC-{pins}", connector_gender="female")


def ribbon_cable(identity, a_at, b_at, along, *, pins=10, lift=0.012, via=(), end_axes=None, laid=()):
    """A flat ribbon between two box headers (their mouths at `a_at`,
    `b_at`, both facing up, rows `along`): an IDC socket pressed onto each,
    the grey ribbon rising out of the first, running at `lift` over the
    boards (through `via` points) and down into the second, its pin-1 edge
    striped red. `end_axes` gives the respective header frames when the
    sockets face in different directions, and `laid` which way each run's
    width lies, for a ribbon folded to a new direction on its way. The
    first ribbon run carries the record."""
    t = _unit(along)
    n = np.array((0.0, 1.0, 0.0))
    w = np.cross(n, t)
    width = pins * 0.00127
    a_at, b_at = np.asarray(a_at, float), np.asarray(b_at, float)
    sock_h = 0.0060
    frames = (np.array([t, w, n]),) * 2 if end_axes is None else np.asarray(end_axes, dtype=float)
    parts = [ribbon_socket(f"{identity}.socket_{name}", at, frame, pins)
             for name, at, frame in zip(("a", "b"), (a_at, b_at), frames, strict=True)]
    an, bn = frames[0][2], frames[1][2]
    if end_axes is None:
        top = max(a_at[1], b_at[1]) + lift
        bend_a, bend_b = np.array((a_at[0], top, a_at[2])), np.array((b_at[0], top, b_at[2]))
    else:
        bend_a, bend_b = a_at + an * lift, b_at + bn * lift
    path = [a_at + an * (sock_h - 0.004), bend_a, *[np.asarray(q, float) for q in via],
            bend_b, b_at + bn * (sock_h - 0.004)]
    for k, (p, q) in enumerate(zip(path[:-1], path[1:])):
        d = q - p
        length = float(np.linalg.norm(d))
        if length < 1e-6:
            continue
        e = d / length
        across = _unit(laid[k]) if len(laid) else t if abs(float(np.dot(e, t))) < 0.9 else w
        thick = np.cross(e, across)
        mid = 0.5 * (p + q)
        attrs = {"ribbon": {"pins": pins, "ends": ["a", "b"]}} if not parts[2:] else {}
        parts.append(_box(f"{identity}.run_{k}", mid, (0.5 * length, 0.5 * width, 0.00045),
                          [e, across, thick], "ribbon-grey", role="ribbon-cable", **attrs))
        parts.append(_box(f"{identity}.stripe_{k}", mid + across * (0.5 * width - 0.0004) + thick * 0.00002,
                          (0.5 * length, 0.0004, 0.00046), [e, across, thick], "cable-band-red", role="ribbon-cable"))
    return parts


def nema_locking_plug(identity, at, axis, up=(0.0, 1.0, 0.0), *, amps=30):
    """A NEMA L5-30P twist-lock plug (a 3 kVA UPS's cord): `at` its face,
    `axis` back into its cord. The round moulded body, its three curved
    blades on a circle (the earth blade's foot turned out), a ribbed grip
    and the relief."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    parts = [_lathe(identity, at, a, [[0.0, 0.0], [0.0, 0.0225], [0.0040, 0.0235], [0.0300, 0.0235],
                                      [0.0420, 0.0150], [0.0420, 0.0]], "pvc-grey-light", role="mains-plug",
                    segments=40, connector=f"NEMA-L5-{amps}P", connector_gender="male")]
    for k, (ang, earth) in enumerate(((90.0, True), (210.0, False), (330.0, False))):
        th = math.radians(ang)
        r = 0.0110
        for j, d in enumerate((-12.0, 0.0, 12.0)):          # each blade a curved strip of three facets
            t = th + math.radians(d)
            c = at + u * r * math.cos(t) + v * r * math.sin(t) - a * 0.0085
            tang = -u * math.sin(t) + v * math.cos(t)
            rad = np.cross(a, tang)
            parts.append(_box(f"{identity}.blade_{k}_{j}", c, (0.0012, 0.0008, 0.0085), [tang, rad, a],
                              "brass" if not earth else "nickel-plate"))
        if earth:
            c = at + v * (r - 0.0018) - a * 0.0150
            parts.append(_box(f"{identity}.blade_{k}_foot", c, (0.0012, 0.0018, 0.0010), [u, v, a], "nickel-plate"))
    parts.append(_mains_relief(identity, at, a, 0.0420, r0=0.0130, r1=0.0068, length=0.040))
    return parts


# ---------------------------------------------------------------------
#  BATTERY TERMINALS: SAE tapered lead posts, top-post clamps, a MIDI fuse
# ---------------------------------------------------------------------
#: an SAE top post: (base radius, top radius, height); the positive post is the larger (SAE J537)
SAE_POST = {"+": (0.00888, 0.00794, 0.019), "-": (0.00800, 0.00715, 0.019)}
#: the clamp's band around the post, its ear, its bolt (M8), its crimp barrel's reach
CLAMP_WALL, CLAMP_EAR, CLAMP_BOLT_R, CLAMP_BARREL = 0.0032, 0.016, 0.004, 0.030


def battery_post(identity, base, polarity, up=(0.0, 1.0, 0.0)):
    """An SAE tapered lead post standing on a battery's lid at `base`, a moulded ring at its foot (red for +)."""
    r0, r1, h = SAE_POST[polarity]
    up = _unit(up)
    base = np.asarray(base, np.float64)
    return [_lathe(identity, base, up, [(0.0, 0.0), (0.0, r0), (h, r1), (h, 0.0)], "battery-lead",
                   role="battery-terminal", connector="SAE-post", polarity=polarity, mass_kg=0.03),
            _lathe(f"{identity}.ring", base - up * 0.0005, up,
                   [(0.0, 0.0), (0.0, r0 + 0.0045), (0.0030, r0 + 0.0040), (0.0030, 0.0)],
                   "cable-band-red" if polarity == "+" else "polypropylene-black", mass_kg=0.004)]


def post_clamp(identity, base, polarity, toward, up=(0.0, 1.0, 0.0), *, gauge_awg=6):
    """A top-post battery clamp on the post at `base`: the tinned band round the post's taper, its ear and M8
    bolt and nut pinching it, the crimp barrel reaching toward `toward` (the wire's way), a boot over it (red
    for +). Returns (parts, the wire's exit point, the wire's direction)."""
    r0, r1, h = SAE_POST[polarity]
    n = _unit(up)
    base = np.asarray(base, np.float64)
    d = np.asarray(toward, np.float64) - base
    a = _unit(d - n * float(d @ n))
    w = np.cross(n, a)
    mid = base + n * (0.55 * h)
    rr = 0.5 * (r0 + r1)
    parts = [_lathe(identity, base + n * 0.004, n,
                    [(0.0, rr), (0.0, rr + CLAMP_WALL), (0.013, rr + CLAMP_WALL), (0.013, rr)], "tinned-copper",
                    role="battery-clamp", connector="SAE-post-clamp", polarity=polarity, mass_kg=0.06)]
    # the split band's ears, opposite the barrel, and the bolt through them
    ear_c = mid - a * (rr + 0.5 * CLAMP_EAR)
    for k, side in enumerate((-1.0, 1.0)):
        parts.append(_box(f"{identity}.ear_{k}", ear_c + w * side * 0.0030, (0.5 * CLAMP_EAR, 0.0012, 0.0062),
                          [a, w, n], "tinned-copper"))
    bolt = mid - a * (rr + 0.6 * CLAMP_EAR)
    parts.append(_lathe(f"{identity}.bolt", bolt - w * 0.0075, w,
                        [(0.0, 0.0), (0.0, 0.0065), (0.0045, 0.0065), (0.0045, CLAMP_BOLT_R),
                         (0.0185, CLAMP_BOLT_R), (0.0185, 0.0)], "steel-plate", segments=6))
    parts.append(_lathe(f"{identity}.nut", bolt + w * 0.0055, w,
                        [(0.0, 0.0), (0.0, 0.0068), (0.0065, 0.0068), (0.0065, 0.0)], "steel-plate", segments=6))
    # the crimp barrel out toward the wire, and its boot
    b0 = mid + a * (rr + CLAMP_WALL - 0.001)
    r_wire = 0.0045 if gauge_awg <= 6 else 0.0035
    parts.append(_lathe(f"{identity}.barrel", b0, a,
                        [(0.0, 0.0), (0.0, r_wire + 0.0012), (CLAMP_BARREL, r_wire + 0.0012), (CLAMP_BARREL, 0.0)],
                        "tinned-copper", mass_kg=0.02))
    parts.append(_lathe(f"{identity}.boot", b0 + a * 0.004, a,
                        [(0.0, 0.0), (0.0, r_wire + 0.0040), (0.010, r_wire + 0.0042),
                         (CLAMP_BARREL + 0.006, r_wire + 0.0016), (CLAMP_BARREL + 0.006, 0.0)],
                        "cable-band-red" if polarity == "+" else "cable-band-black", mass_kg=0.008))
    return parts, b0 + a * (CLAMP_BARREL + 0.004), a


def midi_fuse_holder(identity, centre, along, up=(0.0, 1.0, 0.0), *, amps=60):
    """An inline MIDI (strip) fuse holder: its black base, the two M5 studs and the fuse's tinned strip across
    them, its clear cover; the leads land on the studs on ring lugs. Returns (parts, (end_a, end_b)): the
    studs, where each lead's lug sits."""
    t = _unit(along)
    n = _unit(np.asarray(up, np.float64) - t * float(np.dot(up, t)))
    w = np.cross(n, t)
    c = np.asarray(centre, np.float64)
    parts = [_box(identity, c, (0.034, 0.0075, 0.014), [t, n, w], "black-nylon", role="inline-fuse",
                  fuse_amps=amps, fuse="MIDI"),
             _box(f"{identity}.cover", c + n * 0.0135, (0.030, 0.0055, 0.012), [t, n, w], "clear-polycarbonate"),
             _box(f"{identity}.link", c + n * 0.0082, (0.0145, 0.0004, 0.0055), [t, n, w], "tinned-copper",
                  mass_kg=0.004),
             _box(f"{identity}.rating", c + n * 0.0087 + w * 0.002, (0.0060, 0.0002, 0.0018), [t, n, w],
                  "cable-band-orange" if amps < 80 else "cable-band-blue")]
    ends = []
    for k, side in enumerate((-1.0, 1.0)):
        stud = c + t * side * 0.022 + n * 0.0075
        parts.append(_lathe(f"{identity}.stud_{k}", stud, n,
                            [(0.0, 0.0), (0.0, 0.0025), (0.008, 0.0025), (0.008, 0.0)], "steel-plate", segments=8))
        parts.append(_lathe(f"{identity}.nut_{k}", stud + n * 0.0030, n,
                            [(0.0, 0.0), (0.0, 0.0045), (0.0040, 0.0045), (0.0040, 0.0)], "steel-plate", segments=6))
        ends.append(stud + n * 0.0015)
    return parts, tuple(ends)


# ---------------------------------------------------------------------
#  DIN 41524 (IEC 60130-9) 5-pin 180 degree: the MIDI connector
# ---------------------------------------------------------------------
#: the pin circle's radius, a pin's radius, the plug shield's outer radius and reach, the key's width
DIN = {"pitch_r": 0.0035, "pin_r": 0.0005, "shield_r": 0.0066, "shield_len": 0.0095, "key_half": 0.0012}
#: pin numbers at their angle on the face (degrees from the key at 12 o'clock, clockwise looking at the
#: socket's front): the 180 degree arc across the lower half, pin 2 at 6 o'clock
DIN_PINS = {1: 90.0, 4: 135.0, 2: 180.0, 5: 225.0, 3: 270.0}
#: MIDI 1.0's use of them: 4 the current source (+5 V through 220 ohm at an OUT), 5 the current sink (the
#: data, low for a 0), 2 the shield (grounded at the OUT only); 1 and 3 not connected
MIDI_PINOUT = {4: "source", 5: "sink", 2: "shield", 1: None, 3: None}


def _din_spot(at, u, v, pin, r=None):
    t = math.radians(DIN_PINS[pin])
    r = DIN["pitch_r"] if r is None else r
    return np.asarray(at, np.float64) + u * (r * math.sin(t)) + v * (r * math.cos(t))


def _din_plug_front(identity, at, a, u, v, role, **attrs):
    """The plug's mating front: the shield (a turned sleeve with its key rib on top), the insulator recessed in
    it, the five pins standing out of the insulator to just inside the shield's mouth. `at` the mouth, `a` back
    into the plug."""
    R, L = DIN["shield_r"], DIN["shield_len"]
    parts = [_lathe(identity, at, a, [[0.0, R - 0.0004], [0.0, R], [L, R], [L, 0.0], [L - 0.0008, 0.0],
                                      [L - 0.0008, R - 0.0004]], "nickel-plate", role=role, segments=40, **attrs),
             _lathe(f"{identity}.insulator", at + a * 0.0065, a,
                    [[0.0, 0.0], [0.0, R - 0.0004], [L - 0.0073, R - 0.0004], [L - 0.0073, 0.0]], "black-nylon")]
    parts.append(_box(f"{identity}.key", at + v * (R + 0.0004) + a * 0.0045, (DIN["key_half"], 0.0004, 0.0045),
                      [u, v, a], "nickel-plate"))
    for pin in DIN_PINS:
        c = _din_spot(at + a * 0.0065, u, v, pin)
        parts.append(_lathe(f"{identity}.pin_{pin}", c, -a, [[0.0, 0.0], [0.0, DIN["pin_r"]], [0.0050, DIN["pin_r"]],
                                                             [0.0058, 0.6 * DIN["pin_r"]], [0.0060, 0.0]],
                            "nickel-plate", segments=12))
    return parts


def _din_socket_face(identity, at, a, u, v, depth=0.0085):
    """A socket's mating face, looking out along `a` from `at` (its mouth): the bore the plug's shield enters,
    the insert at its floor with a contact tube at each pin and the key groove at 12 o'clock."""
    R = DIN["shield_r"] + 0.0003
    at = np.asarray(at, np.float64)
    parts = [_lathe(f"{identity}.insert", at - a * depth, a,
                    [[0.0, 0.0], [0.0, R], [0.0010, R], [0.0010, 0.0]], "black-nylon", segments=40)]
    for pin in DIN_PINS:
        c = _din_spot(at - a * depth, u, v, pin)
        parts.append(_lathe(f"{identity}.contact_{pin}", c, a,
                            [[0.0, 0.0], [0.0, 0.00085], [0.0012, 0.00085], [0.0012, 0.00055], [0.0003, 0.00055],
                             [0.0003, 0.0]], "nickel-plate", segments=12))
    parts.append(_box(f"{identity}.key_groove", at + v * (R + 0.0002) - a * 0.5 * depth,
                      (DIN["key_half"] + 0.0002, 0.0004, 0.5 * depth), [u, v, a], "black-nylon"))
    return parts


def din5_plug(identity, at, axis, up=(0.0, 1.0, 0.0), *, jacket="black"):
    """A 5-pin 180 degree DIN plug on a cable: its shield and pins, a moulded grip with ribs, and the strain
    relief. `at` the shield's mouth, `axis` back into the cable."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    L = DIN["shield_len"]
    parts = _din_plug_front(identity, at, a, u, v, "connector", connector="DIN-5-180", connector_gender="male")
    col = {"black": "black-nylon", "grey": "pvc-grey-light"}.get(jacket, "black-nylon")
    parts.append(_lathe(f"{identity}.grip", at + a * L, a,
                        [[0.0, 0.0], [0.0, 0.0078], [0.0015, 0.0085], [0.0200, 0.0082], [0.0240, 0.0068],
                         [0.0240, 0.0]], col, segments=40, lathe_lobes=[0.0082, 0.965]))
    parts.append(_lathe(f"{identity}.strain_relief", at + a * (L + 0.024), a,
                        [[0.0, 0.0], [0.0, 0.0050], [0.016, 0.0034], [0.022, 0.0031], [0.022, 0.0]], col,
                        segments=24, lathe_lobes=[0.0042, 0.97]))
    return parts


DIN5_PLUG_LENGTH = DIN["shield_len"] + 0.024 + 0.022


def din5_cable_jack(identity, at, axis, up=(0.0, 1.0, 0.0), *, jacket="black"):
    """A 5-pin DIN socket on a cable (an extension's far end, a Y lead's tail): the socket face in a nickel
    collar, the same grip and relief the plug has. `at` the mouth, `axis` back into the cable."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    R = DIN["shield_r"] + 0.0003
    parts = [_lathe(identity, at, a, [[0.0, R], [0.0, R + 0.0012], [0.0110, R + 0.0012], [0.0110, 0.0],
                                      [0.0095, 0.0], [0.0095, R]], "nickel-plate", role="connector", segments=40,
                    connector="DIN-5-180", connector_gender="female")]
    parts += _din_socket_face(identity, at, -a, u, v)
    parts.append(_lathe(f"{identity}.grip", at + a * 0.0110, a,
                        [[0.0, 0.0], [0.0, 0.0088], [0.0200, 0.0084], [0.0240, 0.0068], [0.0240, 0.0]],
                        "black-nylon", segments=40, lathe_lobes=[0.0084, 0.965]))
    parts.append(_lathe(f"{identity}.strain_relief", at + a * 0.035, a,
                        [[0.0, 0.0], [0.0, 0.0050], [0.016, 0.0034], [0.022, 0.0031], [0.022, 0.0]],
                        "black-nylon", segments=24, lathe_lobes=[0.0042, 0.97]))
    return parts


def din5_panel_jack(identity, at, axis, up=(0.0, 1.0, 0.0)):
    """A chassis-mount 5-pin DIN socket: a nickel flange on the panel's front held by two screws 22.2 mm apart,
    the socket face in its bore, the round body behind the panel with its solder cups. `at` on the panel's
    front face, `axis` its outward normal."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    R = DIN["shield_r"] + 0.0003
    parts = [_keyed(identity, at, a, u, [(0.0, 0.0150, 0.0095, 0.004, 0.004), (0.0007, 0.0150, 0.0095, 0.004, 0.004)],
                    "nickel-plate", role="connector", connector="DIN-5-180", connector_gender="female",
                    mount="panel"),
             _lathe(f"{identity}.collar", at, a, [[0.0, R], [0.0, R + 0.0010], [0.0020, R + 0.0010], [0.0020, R]],
                    "nickel-plate", segments=40)]
    # a panel is drawn solid: the insert stands at the mouth (the bore's floor brought up to be seen)
    parts += _din_socket_face(identity, at + a * 0.0019, a, u, v, depth=0.0010)
    for sx in (-1, 1):
        parts.append(_lathe(f"{identity}.screw_{'l' if sx < 0 else 'r'}", at + u * sx * 0.0111 + a * 0.0007, a,
                            [[0.0, 0.0], [0.0, 0.0016], [0.0010, 0.0014], [0.0012, 0.0]], "nickel-plate",
                            segments=16))
    parts.append(_lathe(f"{identity}.body", at - a * 0.0145, a, [[0.0, 0.0], [0.0, 0.0090], [0.0145, 0.0090],
                                                                [0.0145, 0.0]], "black-nylon", segments=32))
    for pin in DIN_PINS:
        c = _din_spot(at - a * 0.0145, u, v, pin, r=0.0055)
        parts.append(_box(f"{identity}.cup_{pin}", c - a * 0.002, (0.0007, 0.0004, 0.002), [u, v, a], "nickel-plate"))
    return parts


def din5_pcb_jack(identity, at, axis, up=(0.0, 1.0, 0.0)):
    """The right-angle board 5-pin DIN socket most MIDI gear uses: its black housing (20 x 20.5 mm, 18 deep)
    behind the panel in a folded steel shield, its round mouth through a punched hole, five pins and two
    shield tabs down into the board under it. `at` on the panel's front face, `axis` its outward normal."""
    a, u, v = _uv(axis, up)
    at = np.asarray(at, np.float64)
    R = DIN["shield_r"] + 0.0003
    W, H, D = 0.0100, 0.01025, 0.0180
    centre = at - a * (0.0016 + 0.5 * D)
    parts = [_box(identity, centre, (W, H, 0.5 * D), [u, v, a], "black-nylon", role="connector",
                  connector="DIN-5-180", connector_gender="female", mount="pcb"),
             _box(f"{identity}.shield", centre + v * 0.0002, (W + 0.0003, H - 0.0010, 0.5 * D - 0.001), [u, v, a],
                  "nickel-plate"),
             _lathe(f"{identity}.collar", at, a,
                    [[0.0, R], [0.0, R + 0.0009], [0.0015, R + 0.0009], [0.0015, R]], "black-nylon", segments=40)]
    parts += _din_socket_face(identity, at + a * 0.0014, a, u, v, depth=0.0010)
    board = at - v * (H + 0.0003)                       # the board's top face, under the housing
    for k, (pin, dx, dz) in enumerate(((1, -0.0050, 0.0080), (4, -0.0025, 0.0100), (2, 0.0, 0.0125),
                                       (5, 0.0025, 0.0100), (3, 0.0050, 0.0080))):
        parts.append(_box(f"{identity}.pin_{pin}", board + u * dx - a * (0.0016 + dz) - v * 0.0018,
                          (0.0004, 0.0021, 0.0004), [u, v, a], "tinned-copper", role="pcb-pin"))
    for sx in (-1, 1):
        parts.append(_box(f"{identity}.tab_{'l' if sx < 0 else 'r'}", board + u * sx * 0.0075 - a * 0.0050
                          - v * 0.0018, (0.0004, 0.0021, 0.0010), [u, v, a], "tinned-copper", role="pcb-pin"))
    return parts
