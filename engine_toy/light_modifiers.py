"""Light modifiers on a monolight's speed ring, and the bracket it hangs from.

A modifier mounts on the monolight's speed ring (flash_parts.monolight:
the ring's face at z = BODY_L + 0.012, its axis +z) and is a machine of
its own, so the same softbox goes on any head with that ring:

  softbox     a rectangular or octagonal box: the speed ring adapter, its
              rods sprung out to the front frame, black side panels, an
              inner baffle and the front diffuser: a white diffusion
              fabric whose exit is close to Lambertian (its radiance the
              same at every angle off its face), the declared emitter; an
              optional fabric egg-crate grid in front cuts the spread to
              its cells' angle (atan(cell / depth) off axis)
  fresnel     a fresnel spot attachment: a cone on the ring, a stepped
              lens at its mouth and its focus ring; the flash's light
              leaves through the lens
  boom bracket  the hanging bracket at a boom's end: its 5/8 in receiver
              takes the head's stand spigot pointing up, so the head
              hangs aimed down over the set

`hung_head` puts a monolight, a modifier and the bracket together for the
overhead: the head hangs from the boom, the softbox hangs on its ring,
the diffuser and the grid at the softbox's mouth face the table.
"""
import math

import numpy as np

import connector_bin as cbin
import flash_parts
from light_table_parts import _contact, _machine

RING_Z = flash_parts.BODY_L + 0.012          # where a modifier's adapter seats
ADAPTER_R = flash_parts.BODY_R + 0.006


def _ring(identity, z, r_in, r_out, depth, material="steel-plate", segments=48, **attrs):
    return cbin._lathe(identity, (0.0, 0.0, z), (0.0, 0.0, 1.0),
                       [[0.0, r_in], [0.0, r_out], [depth, r_out], [depth, r_in]], material,
                       segments=segments, **attrs)


def _outline(shape, half_w, half_h):
    """The front frame's corners, counter-clockwise from the right."""
    if shape == "octa":
        r = half_w
        return [np.array([r * math.cos(a), r * math.sin(a)]) for a in np.linspace(0, 2 * math.pi, 9)[:-1] + math.pi / 8]
    return [np.array(q) for q in ((half_w, -half_h), (half_w, half_h), (-half_w, half_h), (-half_w, -half_h))]


def _panel(identity, a, b, c, d, material, role="fabric", **attrs):
    """A fabric panel through four corners."""
    pts = np.array([a, b, c, d], np.float64)
    centre = pts.mean(axis=0)
    half = np.maximum(0.5 * (pts.max(axis=0) - pts.min(axis=0)), 0.0008)
    from machines import MachinePart
    return MachinePart(identity, "structural-member", tuple(centre.tolist()), tuple(half.tolist()),
                       mass_kg=0.05, material=material, part_role=role,
                       attributes={"shape": "panel", "panel_corners_m": (pts - centre).tolist(),
                                   "panel_thickness_m": 0.0008, **attrs})


def softbox(*, shape="rect", size=(1.2, 0.9), depth=0.55, grid=True, grid_cell=0.05, grid_depth=0.05,
            label=None, studio_light=None):
    """A softbox for the speed ring: `size` its front's (width, height) (an
    octa's across-flats is size[0]), `depth` from the ring to the front.
    Lambertian front diffusion; an egg-crate grid of `grid_cell` squares
    `grid_depth` deep in front when `grid`."""
    w, h = (size[0], size[0]) if shape == "octa" else size
    identity = f"softbox-{shape}-{int(round(w * 100))}x{int(round(h * 100))}"
    m = _machine(identity, label or f"Softbox {w:.2f} x {h:.2f} m",
                 "A softbox on a speed ring: rods to its front frame, black sides, an inner baffle, a "
                 "Lambertian front diffuser" + (" and a fabric egg-crate grid." if grid else "."))
    adapter = _ring(identity, RING_Z, flash_parts.BODY_R - 0.010, ADAPTER_R, 0.030, role="speed-ring",
                    mount={"seats_on": "speed-ring", "ring_z_m": RING_Z})
    m.parts.append(adapter)
    front_z = RING_Z + depth
    corners = _outline(shape, 0.5 * w, 0.5 * h)
    back = [np.array([ADAPTER_R * q[0] / np.linalg.norm(q), ADAPTER_R * q[1] / np.linalg.norm(q), RING_Z + 0.030])
            for q in corners]
    front = [np.array([q[0], q[1], front_z]) for q in corners]
    for k, (b, f) in enumerate(zip(back, front)):         # the rods, bowed a little by the fabric's pull
        mid = 0.5 * (b + f) + np.array([*(0.03 * f[:2] / max(np.linalg.norm(f[:2]), 1e-9)), 0.0])
        m.parts.append(cbin._tube(f"{identity}.rod_{k}", [b, mid, f], 0.0035, "black_anodize", role="rod", sides=8))
        k2 = (k + 1) % len(corners)
        m.parts.append(_panel(f"{identity}.side_{k}", back[k], back[k2], front[k2], front[k], "black_felt"))
    baffle_z = RING_Z + 0.55 * depth
    m.parts.append(_panel(f"{identity}.baffle", *[np.array([0.45 * q[0], 0.45 * q[1], baffle_z]) for q in corners[:4]],
                          "diffusion-fabric", diffusion={"kind": "inner baffle", "transmission": 0.6}))
    emitter = {"profile": "lambertian_diffuser", "light_group": f"{identity}.front", "lambertian": True,
               "column": "light", **({"studio_light": int(studio_light)} if studio_light is not None else {})}
    if grid:
        half_angle = math.degrees(math.atan(grid_cell / grid_depth))
        emitter["grid_half_angle_deg"] = half_angle
    m.parts.append(_panel(f"{identity}.front_diffuser", *front[:4], "diffusion-fabric", role="emitter",
                          emitter=emitter, diffusion={"kind": "front", "transmission": 0.5, "exit": "lambertian"}))
    for q in front:                                        # the front frame's corner pockets
        m.parts.append(cbin._box(f"{identity}.pocket_{len(m.parts)}", q, (0.012, 0.012, 0.010),
                                 [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])],
                                 "black_felt"))
    if grid:
        nx, ny = int(w / grid_cell), int(h / grid_cell)
        gz = front_z + 0.5 * grid_depth + 0.004
        I = [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])]
        for i in range(nx + 1):                            # the egg crate: black fabric strips both ways
            x = -0.5 * w + i * w / nx
            m.parts.append(cbin._box(f"{identity}.grid_v{i}", (x, 0.0, gz), (0.0004, 0.5 * h, 0.5 * grid_depth), I,
                                     "black_felt", role="grid"))
        for j in range(ny + 1):
            y = -0.5 * h + j * h / ny
            m.parts.append(cbin._box(f"{identity}.grid_h{j}", (0.0, y, gz), (0.5 * w, 0.0004, 0.5 * grid_depth), I,
                                     "black_felt", role="grid"))
    for p in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.adapter_to_{p.identity.rsplit('.', 1)[1]}", adapter.identity, p.identity))
    return m


def fresnel_attachment(*, flood=0.5, label="Fresnel spot attachment"):
    """A fresnel spot on the speed ring: a cone to a 150 mm stepped lens and
    its focus ring (`flood` 0 spot .. 1 flood)."""
    identity = "fresnel-attachment"
    m = _machine(identity, label, "A fresnel spot for the speed ring: cone, stepped lens and focus ring.")
    cone = cbin._lathe(identity, (0.0, 0.0, RING_Z), (0.0, 0.0, 1.0),
                       [[0.0, flash_parts.BODY_R - 0.010], [0.0, ADAPTER_R], [0.030, ADAPTER_R],
                        [0.22, 0.085], [0.24, 0.085], [0.24, 0.079], [0.032, ADAPTER_R - 0.004],
                        [0.032, flash_parts.BODY_R - 0.010]], "black_matte_paint", segments=48, role="housing",
                       mount={"seats_on": "speed-ring", "ring_z_m": RING_Z})
    m.parts.append(cone)
    lens = [[0.0, 0.0], [0.0, 0.075]] + [[0.003 + 0.001 * k, r] for k, r in enumerate(np.linspace(0.071, 0.0, 9))]
    m.parts.append(cbin._lathe(f"{identity}.lens", (0.0, 0.0, RING_Z + 0.232), (0.0, 0.0, 1.0), lens,
                               "clear-glass", segments=48, role="emitter",
                               emitter={"profile": "fresnel_spot", "light_group": f"{identity}.lens",
                                        "flood": float(flood), "beam_deg": 12.0 + 38.0 * flood}))
    m.parts.append(_ring(f"{identity}.focus_ring", RING_Z + 0.10, 0.071, 0.080, 0.022, "black-nylon",
                         segments=40, role="control-knob", control_role="focus", control_value=float(flood)))
    for p in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.cone_to_{p.identity.rsplit('.', 1)[1]}", cone.identity, p.identity))
    return m


def boom_bracket(*, label="Boom hanging bracket"):
    """A boom's hanging bracket: the 28 mm boom end slides in a clamp; below
    it a 5/8 in receiver (a spigot socket with its T-screw) points down
    to take a head's spigot."""
    identity = "boom-bracket"
    m = _machine(identity, label, "The bracket at a boom's end: its clamp on the boom, a 5/8 in receiver below.")
    clamp = cbin._lathe(identity, (-0.06, 0.0, 0.0), (1.0, 0.0, 0.0),
                        [[0.0, 0.0], [0.0, 0.020], [0.12, 0.020], [0.12, 0.0]], "aluminium", segments=32,
                        role="clamp")
    m.parts.append(clamp)
    m.parts.append(cbin._lathe(f"{identity}.boom", (-0.70, 0.0, 0.0), (1.0, 0.0, 0.0),
                               [[0.0, 0.0], [0.0, 0.014], [0.66, 0.014], [0.66, 0.0]], "aluminium", segments=24,
                               role="boom"))
    m.parts.append(cbin._lathe(f"{identity}.receiver", (0.0, -0.02, 0.0), (0.0, -1.0, 0.0),
                               [[0.0, 0.0], [0.0, 0.014], [0.060, 0.014], [0.060, 0.0085], [0.002, 0.0085],
                                [0.002, 0.0]], "aluminium", segments=24, role="spigot-receiver",
                               mount={"takes": "5/8 in spigot"}))
    m.parts.append(cbin._lathe(f"{identity}.t_screw", (0.014, -0.05, 0.0), (1.0, 0.0, 0.0),
                               [[0.0, 0.0], [0.0, 0.004], [0.020, 0.004], [0.020, 0.012], [0.026, 0.012],
                                [0.026, 0.0]], "black-nylon", segments=10))
    for p in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.clamp_to_{p.identity.rsplit('.', 1)[1]}", clamp.identity, p.identity))
    return m


def _moved(part, rot, shift, prefix):
    """`part` turned by `rot` and moved by `shift`, renamed under `prefix`."""
    import dataclasses
    attrs = dict(part.attributes)
    for key in ("lathe_axis", "lathe_u", "keyed_axis", "keyed_u", "drum_axis", "panel_normal"):
        if key in attrs:
            attrs[key] = (rot @ np.asarray(attrs[key], float)).tolist()
    for key in ("sweep_points_m", "panel_corners_m"):
        if key in attrs:
            attrs[key] = (np.asarray(attrs[key], float) @ rot.T).tolist()
    if "box_axes" in attrs:
        attrs["box_axes"] = [(rot @ np.asarray(ax, float)).tolist() for ax in attrs["box_axes"]]
    pos = rot @ np.asarray(part.position, float) + shift
    half = (np.asarray(part.half_extent_m, float) if "box_axes" in attrs     # a box's halves lie along its own axes
            else np.abs(rot) @ np.asarray(part.half_extent_m, float))
    return dataclasses.replace(part, identity=f"{prefix}/{part.identity}", position=tuple(pos.tolist()),
                               half_extent_m=tuple(half.tolist()), attributes=attrs)


def hung_head(*, modifier="softbox", studio_light=6, power_stops=-1.0, **modifier_args):
    """The overhead: a monolight hanging aimed down from a boom's bracket,
    `modifier` ("softbox", "octa", "fresnel" or None) on its ring."""
    import dataclasses
    from machines import MachineLine
    head = flash_parts.monolight(studio_light=studio_light, power_stops=power_stops)
    mod = {"softbox": lambda: softbox(studio_light=studio_light, **modifier_args),
           "octa": lambda: softbox(shape="octa", size=(1.5, 1.5), studio_light=studio_light, **modifier_args),
           "fresnel": lambda: fresnel_attachment(**modifier_args), None: None}[modifier]
    identity = f"hung-head-{studio_light}"
    m = _machine(identity, "Overhead head", "A monolight hanging from a boom bracket, aimed down, its modifier "
                 "on its speed ring.")
    down = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])    # the head's +z turned to -y
    spigot = next(p for p in head.parts if p.part_role == "stand-spigot")
    tip = down @ np.asarray(spigot.position, float)
    bracket = boom_bracket()
    lift = np.array([0.0, 0.0, 0.0]) - tip + np.array([0.0, 0.0, 0.0])
    groups = [("head", head, down, -tip + np.array([0.0, -0.08, 0.0]))]
    if mod is not None:
        groups.append(("modifier", mod(), down, -tip + np.array([0.0, -0.08, 0.0])))
    groups.append(("bracket", bracket, np.eye(3), np.array([0.0, 0.0, 0.0])))
    for prefix, part_set, rot, shift in groups:
        for p in part_set.parts:
            m.parts.append(_moved(p, rot, shift, prefix))
        for line in part_set.lines:
            m.lines.append(dataclasses.replace(line, identity=f"{prefix}/{line.identity}", a=f"{prefix}/{line.a}",
                                               b=f"{prefix}/{line.b}"))
    head_body = f"head/{head.parts[0].identity}"
    m.lines.append(_contact(f"{identity}.receiver_holds_spigot", f"bracket/{bracket.parts[0].identity}", head_body))
    if mod is not None:
        m.lines.append(_contact(f"{identity}.ring_holds_modifier", head_body,
                                f"modifier/{m.parts[len(head.parts)].identity.split('/', 1)[1]}"))
    return m


MODIFIER_PARTS = {
    "softbox-rect": lambda: softbox(),
    "softbox-octa": lambda: softbox(shape="octa", size=(1.5, 1.5)),
    "fresnel-attachment": fresnel_attachment,
    "boom-bracket": boom_bracket,
    "overhead-softbox": lambda: hung_head(modifier="softbox", size=(1.8, 1.2), grid_cell=0.06),
}
