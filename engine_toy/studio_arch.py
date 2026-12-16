"""The structural arch between the bright and dark studios, and its accordion divider.

One wall at the shared datum, built along local +x with the bright studio on
+z and the dark studio on -z (placed with ``yaw(-pi/2)`` it runs along the
house's +z with the bright side to the west).  A segmental arch opens most of
its length; a slight glulam beam spans the opening inside the wall above the
crown and bears into both piers, encased in the wall's own plaster and felt.
The arch's tympanum above the door head is closed, so the dark studio stays
dark with the divider drawn.

The divider is an accordion door: rigid vanes hinged edge to edge, hung from a
head track at the springline.  It stacks against the south pier when open.
Its vanes are white plaster on the bright side and black felt on the dark
side.  Its motion is baked once, like the curtain's: one pose track per face,
played by the shell's curtain path.
"""
from __future__ import annotations

import math

import numpy as np

from light_modifiers import _panel
from light_table_parts import _machine, _port
from room_parts import _box

FRAME_RATE = 24
TRAVEL_FRAMES, SETTLE_FRAMES = 32, 12
VANES = 34
CLOSED_DEG, OPEN_DEG = 10.0, 82.0
VANE_OFFSET_M = .004            # each face skin sits this far off the vane's mid-plane
BRIGHT, DARK = "studio-wall", "darkroom-felt"
CORE = "white-stucco"
BEAM = "pine-framing"
#: the control name both dimmers carry and both face tracks answer to
DIAL = "studio-arch.divider"


def _arch_curve(xa, xb, spring, rise, n):
    """Points on a segmental arch from (xa, spring) to (xb, spring) with `rise` at the crown."""
    half = (xb - xa) / 2
    radius = (half * half + rise * rise) / (2 * rise)
    centre_x, centre_y = (xa + xb) / 2, spring + rise - radius
    xs = np.linspace(xa, xb, n + 1)
    return xs, centre_y + np.sqrt(np.maximum(radius * radius - (xs - centre_x) ** 2, 0.0))


def arch_wall(x0, x1, height, *, thickness=.166, pier=.60, spring=2.25, rise=.42, segments=32,
              beam=(.20, .07, .30), door=True, opened=True):
    """The shared wall from local x0 to x1, its arch, encased beam and accordion divider."""
    if not x0 + pier < x1 - pier:
        raise ValueError("The arch needs room for both piers")
    m = _machine("studio-arch", "Studio arch",
                 "Load-bearing segmental arch between the bright and dark studios, with an accordion divider.")
    t, felt, coat = thickness / 2, .013, .038          # dark felt skin, bright plaster skin
    core = (-t + felt, t - coat)
    xa, xb = x0 + pier, x1 - pier
    crown = spring + rise
    depth, width, bearing = beam
    beam_y = (crown + .07, crown + .07 + depth)
    if beam_y[1] > height - .04:
        raise ValueError("The arch beam must sit inside the wall below the ceiling")

    def layered(name, xlo, xhi, ylo, yhi, *, skip_beam=False, **attrs):
        """Felt, core and plaster layers through the full thickness of one rectangle."""
        if xhi - xlo < 1e-6 or yhi - ylo < 1e-6:
            return
        m.parts.append(_box(f"studio-arch.{name}_felt", (xlo, ylo, -t), (xhi, yhi, core[0]), DARK, **attrs))
        m.parts.append(_box(f"studio-arch.{name}_plaster", (xlo, ylo, core[1]), (xhi, yhi, t), BRIGHT, **attrs))
        if skip_beam and ylo < beam_y[1] and yhi > beam_y[0]:
            for part, (a, b) in (("below", (ylo, beam_y[0])), ("above", (beam_y[1], yhi))):
                if b - a > 1e-6:
                    m.parts.append(_box(f"studio-arch.{name}_core_{part}", (xlo, a, core[0]), (xhi, b, core[1]),
                                        CORE, **attrs))
            if width < core[1] - core[0]:
                for side, (a, b) in (("dark", (core[0], -width / 2)), ("bright", (width / 2, core[1]))):
                    m.parts.append(_box(f"studio-arch.{name}_core_{side}", (xlo, max(ylo, beam_y[0]), a),
                                        (xhi, min(yhi, beam_y[1]), b), CORE, **attrs))
        else:
            m.parts.append(_box(f"studio-arch.{name}_core", (xlo, ylo, core[0]), (xhi, yhi, core[1]), CORE, **attrs))

    # Piers carry the beam's bearing length inside them.
    layered("pier_north", x0, xa, 0, height, skip_beam=True, role="room-wall", separates="dark_studio")
    layered("pier_south", xb, x1, 0, height, skip_beam=True, role="room-wall", separates="dark_studio")
    beam_part = _box("studio-arch.beam", (xa - bearing, beam_y[0], -width / 2), (xb + bearing, beam_y[1], width / 2),
                        BEAM, role="framing", structural="arch-beam",
                        bearing_m=bearing, span_m=xb - xa, spring_m=spring, rise_m=rise,
                        in_view=False)
    # The walk map's crossing: the clear opening under the arch, on the datum.
    _port(beam_part, "rough_opening", "door-frame", (xa, 0, 0), (0, 0, 1), (xb - xa) / 2,
          role="door-rough-opening")
    m.parts.append(beam_part)
    # The spandrel above the arch: a strip per arch segment, stepped from the
    # higher end of its segment; the soffit and two face panels close the curve.
    xs, ys = _arch_curve(xa, xb, spring, rise, segments)
    for i in range(segments):
        top = max(ys[i], ys[i + 1])
        layered(f"spandrel_{i}", xs[i], xs[i + 1], top, height, skip_beam=True, role="room-wall")
        a, b = (xs[i], ys[i]), (xs[i + 1], ys[i + 1])
        m.parts.append(_panel(f"studio-arch.soffit_{i}", (a[0], a[1], t), (b[0], b[1], t),
                              (b[0], b[1], -t), (a[0], a[1], -t), CORE, role="arch-soffit"))
        for side, z, material in (("bright", t, BRIGHT), ("dark", -t, DARK)):
            m.parts.append(_panel(f"studio-arch.{side}_haunch_{i}", (a[0], a[1], z), (b[0], b[1], z),
                                  (b[0], top, z), (a[0], top, z), material, role="arch-face"))
    m.parts.append(_box("studio-arch.keystone", ((xa + xb) / 2 - .06, crown - .005, -t - .004),
                        ((xa + xb) / 2 + .06, crown + .16, t + .004), CORE, role="arch-keystone"))
    if door:
        accordion_door(m, xa, xb, spring, ys, xs, opened=opened)
    return m


def accordion_geometry(xa, xb, y0, y1, amount, *, vanes=VANES):
    """Per-vane quads for a fold `amount` from 0 (closed) to 1 (stacked at xb).

    Returns (vanes, 4, 3) corners and the unit normals facing the bright (+z) side."""
    span = xb - xa
    closed = math.radians(CLOSED_DEG)
    width = span / (vanes * math.cos(closed))
    angle = math.radians(CLOSED_DEG + (OPEN_DEG - CLOSED_DEG) * amount)
    step, swing = width * math.cos(angle), width * math.sin(angle)
    hinges = np.array([[xb - k * step, 0.0, ((k % 2) - .5) * swing] for k in range(vanes + 1)])
    quads = np.empty((vanes, 4, 3))
    for k in range(vanes):
        p, q = hinges[k], hinges[k + 1]
        quads[k] = [(p[0], y0, p[2]), (q[0], y0, q[2]), (q[0], y1, q[2]), (p[0], y1, p[2])]
    along = quads[:, 1] - quads[:, 0]
    normals = np.cross(along, quads[:, 3] - quads[:, 0])
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    normals *= np.where(normals[:, 2:3] < 0, -1.0, 1.0)
    return quads, normals


def _amounts():
    half = TRAVEL_FRAMES + SETTLE_FRAMES
    elapsed = np.arange(2 * half + 1)
    t = np.clip(np.where(elapsed <= half, elapsed, elapsed - half) / TRAVEL_FRAMES, 0., 1.)
    t = t * t * (3. - 2. * t)
    return np.where(elapsed <= half, t, 1. - t)


def bake_accordion(track):
    """Frames of one face skin: (frames, vanes*4, 3) local vertices and its triangles."""
    xa, xb = track["opening_m"]
    y0, y1 = track["leaf_m"]
    sign = 1.0 if track["face"] == "bright" else -1.0
    frames = []
    for amount in _amounts():
        quads, normals = accordion_geometry(xa, xb, y0, y1, amount, vanes=track["vanes"])
        frames.append((quads + sign * VANE_OFFSET_M * normals[:, None, :]).reshape(-1, 3))
    corners = np.arange(track["vanes"] * 4, dtype=np.uint32).reshape(-1, 4)
    triangles = np.concatenate((corners[:, [0, 1, 2]], corners[:, [0, 2, 3]]))
    return np.asarray(frames, dtype=np.float32), triangles


def accordion_door(m, xa, xb, spring, arch_y, arch_x, *, opened=True, vanes=VANES):
    """Head track, closed tympanum, vanes and the two baked face tracks."""
    head, leaf = spring - .03, (.012, spring - .045)
    m.parts.append(_box("studio-arch.door_head", (xa, head, -.03), (xb, spring, .03), "aluminium",
                        role="door-track", cutaway_hidden=False))
    # The tympanum between the head track and the arch, closed on both faces.
    for i in range(len(arch_x) - 1):
        a, b = arch_x[i], arch_x[i + 1]
        for side, z, material in (("bright", .012, BRIGHT), ("dark", -.012, DARK)):
            m.parts.append(_panel(f"studio-arch.tympanum_{side}_{i}", (a, spring, z), (b, spring, z),
                                  (b, arch_y[i + 1], z), (a, arch_y[i], z), material, role="arch-tympanum"))
    last_open = TRAVEL_FRAMES + SETTLE_FRAMES
    pull = (xa + .07, 1.02, .06) if not opened else (xb - .80, 1.02, .09)
    for face, material, offset in (("bright", BRIGHT, .0), ("dark", DARK, -.001)):
        track = {"kind": "accordion", "face": face, "opening_m": [xa, xb], "leaf_m": list(leaf),
                 "vanes": vanes, "center_m": [0., 0., 0.], "fps": FRAME_RATE, "opened": opened,
                 "open_frame": last_open, "close_frame": 2 * last_open, "pull": {"center_m": list(pull)},
                 "material": material, "dial": DIAL}
        m.parts.append(_box(f"studio-arch.door_carrier_{face}", (xa + .02, head - .012 + offset, -.012),
                            (xb - .02, head + offset, .012), "aluminium", curtain_track=track,
                            role="door-carrier"))
    # The posed leaves as parts of the graph (for its inventory and section views);
    # the shell draws them from the baked tracks instead.
    quads, normals = accordion_geometry(xa, xb, *leaf, 1.0 if opened else 0.0, vanes=vanes)
    for k, (quad, normal) in enumerate(zip(quads, normals)):
        for face, material, sign in (("bright", BRIGHT, 1.0), ("dark", DARK, -1.0)):
            a, b, c, d = quad + sign * VANE_OFFSET_M * normal
            m.parts.append(_panel(f"studio-arch.vane_{k}_{face}", a, b, c, d, material,
                                  role="door-vane", curtain_pose_member=True))
    m.parts.append(_box("studio-arch.door_pull", (pull[0] - .012, pull[1] - .09, pull[2] - .01),
                        (pull[0] + .012, pull[1] + .09, pull[2] + .01), "nickel-plate", role="door-pull"))


def divider_dimmer(side):
    """A wall dimmer for the divider: a plate and a rotary knob, its face on local +z.

    Either face's dimmer sets the one level both of the divider's tracks follow;
    the shell shows the baked frame whose fold amount is nearest that level."""
    import connector_bin as cbin

    plate_material, knob_material = (BRIGHT, "white-stucco") if side == "bright" else (DARK, "black_anodize")
    m = _machine(f"divider-dimmer-{side}", "Divider dimmer",
                 "Rotary dimmer driving the accordion divider's position.")
    m.parts.append(_box(f"divider-dimmer-{side}.plate", (-.037, -.060, 0.), (.037, .060, .008), plate_material,
                        role="wall-plate", front_control_face=True))
    m.parts.append(cbin._lathe(f"divider-dimmer-{side}.knob", (0., 0., .008), (0, 0, 1),
        [(0, 0), (0, .016), (.002, .018), (.014, .018), (.017, .015), (.017, 0)], knob_material,
        role="control-knob", divider_control=DIAL, control_label="DIVIDER", panel_half_m=[.03, .03],
        control_role="encoder", continuous_rotation=True))
    return m
