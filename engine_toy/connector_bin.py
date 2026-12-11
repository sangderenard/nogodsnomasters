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
    pts = [[lead + 0.002 - k * 0.001, 0.0] for k in range(int(lead / 0.001) + 1)]
    if kind == "loop":
        sweep, r = 2 * math.pi * 0.95, screw_r + 0.0006
    else:
        sweep, r = math.pi * 1.25, screw_r + 0.0010
    for k in range(1, 41):
        th = sweep * k / 40
        pts.append([r * math.sin(th), r * (1 - math.cos(th))])
    return np.array(pts) - np.array([0.0, r])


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
          material="natural-nylon", wire_lead=0.03):
    """A pin-header housing of `family` with `rows` x `cols` cavities.
    `gender` "female" (the cable's receptacle: sockets in cavities) or
    "male" (the header: pins in a shroud). `pinout`: a list, row by row,
    one entry per cavity: None for an empty cavity, else a dict with any of
    "wire" (a BAND_COLOURS colour, or a list of them for a stripe; a cable
    side draws the wire leaving the back), "key" ("square" or "d", the
    polarising shape Mini-Fit and Micro-Fit cavities take), "label" (the
    signal). Default: every cavity fitted, black wires, square cavities.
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
