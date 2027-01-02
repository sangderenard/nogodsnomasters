"""Triangulated mesh primitives, ported faithfully from the real in-game
mesh builders -- not reinvented.

`tube_mesh` is a direct Python port of the `tube`/`fixedTube` closures in
`turing/src/compiler/abstract_ui_div_map.py` (lines ~3784, 3837, 3894):
the same perpendicular-basis construction (an arbitrary helper vector
crossed against the tube axis), the same ring-of-`sides`-vertices sweep
between two endpoints, the same per-side two-triangle winding
`[[p0,ra],[p1,rb],[p2,rb],[p0,ra],[p2,rb],[p3,ra]]`, emitted as
non-indexed triangle soup exactly like the real renderer does. This is
what the real game already uses for wiring harnesses, brake/hydraulic
hoses, fuel lines, and powertrain-part shafts.

`cuboid_mesh` is a direct Python port of the `fixedCuboid`/`cuboid`
closures (same file, ~line 3781/3891) plus the real `faces` index table
(line 3557): 8 corners of a centered box, 6 faces of 2 triangles each,
the exact same face-index/normal table.

Both return `(vertices, normals)` as (N, 3) float64 arrays, one row per
triangle-soup vertex (N is a multiple of 3), matching the real renderer's
per-vertex position+normal layout minus the trailing RGB triplet (color
is a rendering concern, applied by the caller, not part of the geometry).
"""
from __future__ import annotations

import numpy as np

# Real face-index/normal table, ported verbatim from abstract_ui_div_map.py
# (`const faces = [...]`, line 3557): each entry is (6 corner indices for
# 2 triangles, face normal), indexing into the 8-corner box
# [-1,-1,-1]..[1,1,1] scaled by half-extent, in the same corner order.
_CUBOID_CORNER_SIGNS = np.array([
    [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
    [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
], dtype=np.float64)

_CUBOID_FACES = (
    ((4, 5, 6, 4, 6, 7), (0, 0, 1)),
    ((1, 0, 3, 1, 3, 2), (0, 0, -1)),
    ((5, 1, 2, 5, 2, 6), (1, 0, 0)),
    ((0, 4, 7, 0, 7, 3), (-1, 0, 0)),
    ((7, 6, 2, 7, 2, 3), (0, 1, 0)),
    ((0, 1, 5, 0, 5, 4), (0, -1, 0)),
)


def _normalized3(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    if n < 1e-12:
        return np.array([0.0, 0.0, 1.0])
    return v / n


def _perpendicular_basis(axis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Same arbitrary-helper-vector trick the real closures use: pick
    whichever of +Y/+X is less parallel to the axis, cross it in twice
    to get two mutually perpendicular unit vectors spanning the tube's
    cross-section."""
    helper = np.array([0.0, 1.0, 0.0]) if abs(axis[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
    u = _normalized3(np.cross(axis, helper))
    v = _normalized3(np.cross(axis, u))
    return u, v


# Global tessellation detail: every tube/drum generator multiplies its
# requested side count by this (floored at 3). The live view bakes at a
# lower detail than an export; set_detail() is the one knob.
DETAIL = 1.0


def set_detail(detail: float) -> None:
    global DETAIL
    DETAIL = max(0.15, float(detail))


def _sides(sides: int) -> int:
    return max(3, int(round(sides * DETAIL)))


def tube_mesh(start, end, radius: float, sides: int = 10) -> tuple[np.ndarray, np.ndarray]:
    """A real cylindrical tube swept between two points -- ported
    algorithm, not approximated: see module docstring."""
    sides = _sides(sides)
    start = np.asarray(start, dtype=np.float64)
    end = np.asarray(end, dtype=np.float64)
    axis = _normalized3(end - start)
    u, v = _perpendicular_basis(axis)

    angles = np.arange(sides + 1) * (2.0 * np.pi / sides)
    cos_a, sin_a = np.cos(angles), np.sin(angles)
    # radial[i] = u*cos(angle_i) + v*sin(angle_i), one ring direction per angle
    radial = np.outer(cos_a, u) + np.outer(sin_a, v)

    verts = []
    norms = []
    for segment in range(sides):
        ra, rb = radial[segment], radial[segment + 1]
        p0 = start + ra * radius
        p1 = start + rb * radius
        p2 = end + rb * radius
        p3 = end + ra * radius
        for point, normal in ((p0, ra), (p1, rb), (p2, rb), (p0, ra), (p2, rb), (p3, ra)):
            verts.append(point)
            norms.append(normal)
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


def cuboid_mesh(center, half_extent) -> tuple[np.ndarray, np.ndarray]:
    """A real box mesh, ported algorithm and face table (see module
    docstring) -- the same 8-corner/6-face/2-triangle construction the
    real renderer uses for every boxy vehicle part."""
    center = np.asarray(center, dtype=np.float64)
    half_extent = np.asarray(half_extent, dtype=np.float64)
    corners = center + _CUBOID_CORNER_SIGNS * half_extent

    verts = []
    norms = []
    for indices, normal in _CUBOID_FACES:
        for index in indices:
            verts.append(corners[index])
            norms.append(np.array(normal, dtype=np.float64))
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


_CUBOID_WIREFRAME_EDGES = (
    (0, 1), (1, 2), (2, 3), (3, 0),   # bottom (z=-1) face
    (4, 5), (5, 6), (6, 7), (7, 4),   # top (z=+1) face
    (0, 4), (1, 5), (2, 6), (3, 7),   # verticals
)


def tube_wireframe(start, end, radius: float, sides: int = 10) -> list[tuple[np.ndarray, np.ndarray]]:
    """A cheap wireframe cousin of tube_mesh: two end rings plus
    longitudinal connector lines, the same real shape the production
    renderer's own wireframe/preview path uses for a tube-shaped
    primitive (abstract_ui_geometry.py's part_geometry_lines, the
    "axial-structural-casing" case) -- segments, not triangles, so a
    live visualizer can draw orders of magnitude fewer primitives per
    part than the solid mesh would cost."""
    start = np.asarray(start, dtype=np.float64)
    end = np.asarray(end, dtype=np.float64)
    axis = _normalized3(end - start)
    u, v = _perpendicular_basis(axis)

    angles = np.arange(sides + 1) * (2.0 * np.pi / sides)
    cos_a, sin_a = np.cos(angles), np.sin(angles)
    radial = np.outer(cos_a, u) + np.outer(sin_a, v)

    ring_start = start + radial * radius
    ring_end = end + radial * radius

    segments = []
    for i in range(sides):
        segments.append((ring_start[i], ring_start[i + 1]))
        segments.append((ring_end[i], ring_end[i + 1]))
    # longitudinal connectors: a handful, not one per side, plenty for
    # a wireframe read at typical on-screen sizes
    longitudinal_count = min(sides, 4)
    step = max(1, sides // longitudinal_count)
    for i in range(0, sides, step):
        segments.append((ring_start[i], ring_end[i]))
    return segments


def cuboid_wireframe(center, half_extent) -> list[tuple[np.ndarray, np.ndarray]]:
    """The 12 real edges of a box -- ported corner table (see module
    docstring), just connected as lines instead of triangulated faces."""
    center = np.asarray(center, dtype=np.float64)
    half_extent = np.asarray(half_extent, dtype=np.float64)
    corners = center + _CUBOID_CORNER_SIGNS * half_extent
    return [(corners[a], corners[b]) for a, b in _CUBOID_WIREFRAME_EDGES]


def write_obj(path: str, parts: list[tuple[np.ndarray, np.ndarray, str]]) -> None:
    """Write one .obj (with per-part `o` groups) so the ported geometry
    can actually be opened and looked at in any real 3D tool (Blender,
    an online OBJ viewer, etc.) rather than trusted blind."""
    with open(path, "w") as f:
        vertex_offset = 0
        for vertices, normals, name in parts:
            f.write(f"o {name}\n")
            for p in vertices:
                f.write(f"v {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
            for n in normals:
                f.write(f"vn {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}\n")
            tri_count = len(vertices) // 3
            for t in range(tri_count):
                i0 = vertex_offset + t * 3 + 1
                i1 = vertex_offset + t * 3 + 2
                i2 = vertex_offset + t * 3 + 3
                f.write(f"f {i0}//{i0} {i1}//{i1} {i2}//{i2}\n")
            vertex_offset += len(vertices)


def capped_tube_mesh(start, end, radius: float, sides: int = 12) -> tuple[np.ndarray, np.ndarray]:
    """tube_mesh plus a fan of triangles closing each end -- a real
    disc/drum (flywheel, pulley, bulkhead, cooling fin, piston crown)
    rather than an open hoop, which is all an uncapped tube reads as
    when seen end-on."""
    start = np.asarray(start, dtype=np.float64); end = np.asarray(end, dtype=np.float64)
    vtx, nrm = tube_mesh(start, end, radius, sides=sides)
    axis = _normalized3(end - start)
    u, v = _perpendicular_basis(axis)
    verts = []; norms = []
    for centre, n_dir, flip in ((start, -axis, True), (end, axis, False)):
        for i in range(sides):
            a0 = 2.0 * np.pi * i / sides; a1 = 2.0 * np.pi * (i + 1) / sides
            p0 = centre + radius * (np.cos(a0) * u + np.sin(a0) * v)
            p1 = centre + radius * (np.cos(a1) * u + np.sin(a1) * v)
            tri = (centre, p1, p0) if flip else (centre, p0, p1)
            verts.extend(tri); norms.extend([n_dir, n_dir, n_dir])
    return (np.concatenate([vtx, np.array(verts, dtype=np.float64)]),
            np.concatenate([nrm, np.array(norms, dtype=np.float64)]))


def prism_mesh(polygon_uv, centre, axis, half_length: float, u_dir, v_dir) -> tuple[np.ndarray, np.ndarray]:
    """A polygon (2-D points in the plane spanned by u_dir/v_dir, given
    counter-clockwise) extruded +-half_length along `axis`: end caps as
    fans from the polygon centroid plus one quad per edge -- a rotor,
    a bracket, any prismatic part that isn't a box or a drum."""
    centre = np.asarray(centre, dtype=np.float64)
    axis = _normalized3(np.asarray(axis, dtype=np.float64))
    u_dir = _normalized3(np.asarray(u_dir, dtype=np.float64)); v_dir = _normalized3(np.asarray(v_dir, dtype=np.float64))
    pts = [centre + u_dir * float(a) + v_dir * float(b) for a, b in polygon_uv]
    cen = sum(pts) / len(pts)
    verts = []; norms = []
    for sign in (-1.0, 1.0):
        off = axis * (half_length * sign)
        n = axis * sign
        for i in range(len(pts)):
            a = pts[i] + off; b = pts[(i + 1) % len(pts)] + off
            tri = (cen + off, a, b) if sign > 0 else (cen + off, b, a)
            verts.extend(tri); norms.extend([n, n, n])
    for i in range(len(pts)):
        a0 = pts[i] - axis * half_length; b0 = pts[(i + 1) % len(pts)] - axis * half_length
        a1 = a0 + axis * (2 * half_length); b1 = b0 + axis * (2 * half_length)
        edge_dir = b0 - a0
        n = _normalized3(np.cross(edge_dir, axis))
        verts.extend([a0, b0, b1, a0, b1, a1]); norms.extend([n] * 6)
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


def frustum_mesh(start, end, radius_start: float, radius_end: float, sides: int = 12) -> tuple[np.ndarray, np.ndarray]:
    """tube_mesh between two radii -- a real conical transition."""
    sides = _sides(sides)
    start = np.asarray(start, dtype=np.float64); end = np.asarray(end, dtype=np.float64)
    axis = _normalized3(end - start)
    u, v = _perpendicular_basis(axis)
    length = float(np.linalg.norm(end - start))
    slope = (radius_start - radius_end) / max(length, 1e-9)
    angles = np.arange(sides + 1) * (2.0 * np.pi / sides)
    radial = np.outer(np.cos(angles), u) + np.outer(np.sin(angles), v)
    verts = []; norms = []
    for i in range(sides):
        ra, rb = radial[i], radial[i + 1]
        na = _normalized3(ra + axis * slope); nb = _normalized3(rb + axis * slope)
        p0 = start + ra * radius_start; p1 = start + rb * radius_start
        p2 = end + rb * radius_end; p3 = end + ra * radius_end
        for point, normal in ((p0, na), (p1, nb), (p2, nb), (p0, na), (p2, nb), (p3, na)):
            verts.append(point); norms.append(normal)
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


def beveled_drum_mesh(start, end, radius: float, bevel_len: float, end_radius: float,
                      sides: int = 18) -> tuple[np.ndarray, np.ndarray]:
    """A can with bevelled corners: the full-radius body between two
    conical transitions down to end_radius (the pipe it sits on) --
    a catalytic converter or muffler shell rather than a sharp-edged
    drum or a box. The cone ends are capped at the pipe radius."""
    start = np.asarray(start, dtype=np.float64); end = np.asarray(end, dtype=np.float64)
    axis = _normalized3(end - start)
    length = float(np.linalg.norm(end - start))
    bevel = max(0.0, min(bevel_len, length * 0.45))
    a1 = start + axis * bevel; b1 = end - axis * bevel
    body_v, body_n = tube_mesh(a1, b1, radius, sides=sides)
    c0_v, c0_n = frustum_mesh(start, a1, end_radius, radius, sides=sides)
    c1_v, c1_n = frustum_mesh(b1, end, radius, end_radius, sides=sides)
    caps_v, caps_n = capped_tube_mesh(start, end, end_radius, sides=sides)
    n_tube = 6 * _sides(sides)
    caps_v, caps_n = caps_v[n_tube:], caps_n[n_tube:]   # the end discs only
    return (np.concatenate([body_v, c0_v, c1_v, caps_v]), np.concatenate([body_n, c0_n, c1_n, caps_n]))


def ring_mesh(centre, axis, outer_radius: float, inner_radius: float,
              thickness: float, segments: int = 48) -> tuple[np.ndarray, np.ndarray]:
    """A ring of rectangular section: the shape a slew bearing actually
    is.

    Two plates with rolling elements between them and a gear cut into
    one race is, to a renderer and to a ray, an annulus with a real
    wall -- an outer face, an inner bore, and two flat sides. Drawing it
    as a box was wrong in the way that matters for a bullet: a box has
    no bore, so a round through the middle of a slew ring hit solid
    metal instead of the hole the turret's own hydraulics pass through.
    """
    import math
    centre = np.asarray(centre, dtype=np.float64)
    axis = _normalized3(np.asarray(axis, dtype=np.float64))
    u, v = _perpendicular_basis(axis)
    half = float(thickness) / 2.0
    outer = max(float(outer_radius), 1e-6)
    inner = max(min(float(inner_radius), outer * 0.98), 0.0)
    n = max(8, _sides(segments))
    verts, norms = [], []

    def point(radius, angle, side):
        return centre + (u * math.cos(angle) + v * math.sin(angle)) * radius + axis * side * half

    for i in range(n):
        a0 = 2.0 * math.pi * i / n
        a1 = 2.0 * math.pi * (i + 1) / n
        radial0 = u * math.cos(a0) + v * math.sin(a0)
        radial1 = u * math.cos(a1) + v * math.sin(a1)
        for side, sign in ((+1.0, +1.0), (-1.0, -1.0)):
            # the flat faces, wound so the normal points away from the
            # ring's own mid-plane
            o0, o1 = point(outer, a0, side), point(outer, a1, side)
            i0, i1 = point(inner, a0, side), point(inner, a1, side)
            face = axis * sign
            if sign > 0:
                tris = ((i0, o0, o1), (i0, o1, i1))
            else:
                tris = ((o0, i0, i1), (o0, i1, o1))
            for tri in tris:
                verts.extend(tri)
                norms.extend((face, face, face))
        # the outer wall
        o0t, o1t = point(outer, a0, +1.0), point(outer, a1, +1.0)
        o0b, o1b = point(outer, a0, -1.0), point(outer, a1, -1.0)
        for tri, nrm in (((o0b, o1b, o1t), radial0), ((o0b, o1t, o0t), radial0)):
            verts.extend(tri)
            norms.extend((nrm, radial1, radial1))
        # and the bore, whose normals point inward
        i0t, i1t = point(inner, a0, +1.0), point(inner, a1, +1.0)
        i0b, i1b = point(inner, a0, -1.0), point(inner, a1, -1.0)
        for tri in ((i0b, i1t, i1b), (i0b, i0t, i1t)):
            verts.extend(tri)
            norms.extend((-radial0, -radial1, -radial1))
    return np.asarray(verts, dtype=np.float64), np.asarray(norms, dtype=np.float64)


def _rounded_rect_contour(half_w: float, half_h: float, radius: float, corner_segments: int):
    """A rounded rectangle's outline, counter-clockwise from the (+,+) corner's
    start: 4 * (corner_segments + 1) points (u, v) and the outward direction at
    each. Every contour has the same count, so concentric ones loft point to point."""
    import math
    r = min(max(float(radius), 1e-5), float(half_w), float(half_h))
    points, outward = [], []
    for sx, sy, start in ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0)):
        cx, cy = sx * (half_w - r), sy * (half_h - r)
        for k in range(corner_segments + 1):
            a = math.radians(start + 90.0 * k / corner_segments)
            points.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            outward.append((math.cos(a), math.sin(a)))
    return points, outward


def _clip_vertical(polygon, x, keep):
    """The convex `polygon` (u, v points) cut by the line u = x, keeping the side
    where keep * (u - x) >= 0; an infinite x keeps it whole."""
    import math
    if math.isinf(x):
        return polygon
    out = []
    for i in range(len(polygon)):
        a, b = polygon[i], polygon[(i + 1) % len(polygon)]
        da, db = keep * (a[0] - x), keep * (b[0] - x)
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            out.append(a + (b - a) * (da / (da - db)))
    return out


def _ray_hit(origin, angle, polygon):
    """Where a ray from `origin` (inside the convex `polygon`) at `angle` leaves it."""
    import math
    d = np.array([math.cos(angle), math.sin(angle)])
    best = None
    for i in range(len(polygon)):
        a, b = np.asarray(polygon[i]), np.asarray(polygon[(i + 1) % len(polygon)])
        e = b - a
        den = d[0] * -e[1] - d[1] * -e[0]
        if abs(den) < 1e-15:
            continue
        w = a - origin
        t = (w[0] * -e[1] - w[1] * -e[0]) / den
        s_ = (d[0] * w[1] - d[1] * w[0]) / den
        if t > 0 and -1e-12 <= s_ <= 1 + 1e-12 and (best is None or t < best):
            best = t
    return origin + d * best


def rounded_rect_loft_mesh(center, normal, u_dir, half_w: float, half_h: float, radius: float,
                           profile, corner_segments: int = 8, cap: bool = False, hole=None):
    """A rounded-rectangle frame swept along a section `profile`: (inset,
    height) points, each a concentric outline drawn `inset` inside the outer
    one (its corner radius shrinking with it) at `height` along `normal`. A
    raised bevel round a panel, a lip folded back over a case, a moulded rim:
    the section goes from the outer edge inward. `cap` closes the last
    outline flat (a panel's face); `hole` = (du, dv, half_w, half_h, radius)
    leaves a rounded-rectangle (or, with radius = half, round) opening in that
    face, centred (du, dv) from the centre: the face is then tiled as rays from
    the opening's centre, which sees both convex outlines whole. A list of
    such holes leaves one opening each, side by side along u: the face is cut
    into one cell per opening at the midpoints between them. Normals point
    away from the material, which lies on the panel's side of the section."""
    center = np.asarray(center, dtype=np.float64)
    n = _normalized3(np.asarray(normal, dtype=np.float64))
    u = _normalized3(np.asarray(u_dir, dtype=np.float64))
    v = _normalized3(np.cross(n, u))
    rings = []
    for inset, height in profile:
        points, outward = _rounded_rect_contour(half_w - inset, half_h - inset, radius - inset,
                                                corner_segments)
        rings.append(([center + u * a + v * b + n * height for a, b in points],
                      [u * a + v * b for a, b in outward], float(inset), float(height)))
    verts, norms = [], []

    def emit(a, b, c, expected):
        face = np.cross(b - a, c - a)
        length = float(np.linalg.norm(face))
        if length <= 0.0:
            return
        face /= length
        if float(np.dot(face, expected)) < 0.0:
            b, c, face = c, b, -face
        verts.extend((a, b, c)); norms.extend((face, face, face))

    for (p0, r0, i0, h0), (p1, _r1, i1, h1) in zip(rings, rings[1:]):
        # the section's tangent (inward, along normal) turned to its outward side
        t_in, t_up = i1 - i0, h1 - h0
        for j in range(len(p0)):
            k = (j + 1) % len(p0)
            radial = _normalized3(r0[j] + r0[k])
            expected = radial * t_up + n * t_in
            emit(p0[j], p0[k], p1[k], expected)
            emit(p0[j], p1[k], p1[j], expected)
    if cap and hole is None:
        # a strip zipped between the outline's upper and lower chains, both
        # walked along u (the outline is convex): no fan of slivers meeting
        # at one point, whose pinholes show at a wide panel's centre
        last = rings[-1][0]
        uv = [(float(np.dot(q - center, u)), float(np.dot(q - center, v))) for q in last]
        order = sorted(range(len(last)), key=lambda j: (uv[j][0], uv[j][1]))
        lo, hi = order[0], order[-1]
        count = len(last)

        def chain(step):
            out, j = [lo], lo
            while j != hi:
                j = (j + step) % count
                out.append(j)
            return out

        a_chain, b_chain = chain(1), chain(-1)
        upper, lower = (a_chain, b_chain) if (sum(uv[j][1] for j in a_chain) / len(a_chain)
                                              >= sum(uv[j][1] for j in b_chain) / len(b_chain)) else (b_chain, a_chain)
        i = k = 0
        while i < len(upper) - 1 or k < len(lower) - 1:
            if k >= len(lower) - 1 or (i < len(upper) - 1 and uv[upper[i + 1]][0] <= uv[lower[k + 1]][0]):
                emit(last[upper[i]], last[lower[k]], last[upper[i + 1]], n)
                i += 1
            else:
                emit(last[upper[i]], last[lower[k]], last[lower[k + 1]], n)
                k += 1
    elif cap:
        import math
        inset, height = profile[-1]
        outer, _ = _rounded_rect_contour(half_w - inset, half_h - inset, radius - inset, corner_segments)
        # several openings: the face is cut into vertical cells at the midpoints
        # between neighbouring openings, each cell (convex: the outline clipped
        # by two verticals) tiled from its own opening's centre
        holes = sorted(([float(x) for x in h] for h in (hole if np.ndim(hole) == 2 else [hole])),
                       key=lambda h: h[0])
        cuts = [-math.inf] + [0.5 * (a[0] + b[0]) for a, b in zip(holes, holes[1:])] + [math.inf]
        lift = lambda q: center + u * q[0] + v * q[1] + n * height
        for (du, dv, hw, hh, hr), left, right in zip(holes, cuts, cuts[1:]):
            cell = _clip_vertical(_clip_vertical([np.asarray(q) for q in outer], left, +1), right, -1)
            opening, _ = _rounded_rect_contour(hw, hh, hr, 4 * corner_segments)
            origin = np.array([du, dv])
            opening = [origin + np.asarray(q) for q in opening]
            angles = sorted({round(math.atan2(q[1] - dv, q[0] - du) % (2 * math.pi), 12)
                             for q in [tuple(c) for c in cell] + [tuple(q) for q in opening]})
            ring = [(lift(_ray_hit(origin, a, cell)), lift(_ray_hit(origin, a, opening))) for a in angles]
            for j in range(len(ring)):
                (o0, i0), (o1, i1) = ring[j], ring[(j + 1) % len(ring)]
                emit(o0, o1, i1, n)
                emit(o0, i1, i0, n)
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


def folded_sheet_mesh(path_uv, thickness: float, center, axis, half_length: float, u_dir, v_dir, windows=(), bores=()):
    """A sheet folded along an open path: `path_uv` is its outer surface (2-D
    points in the u/v plane, bends given as arcs of points), the material
    lies to the path's left by `thickness`, and the section runs
    +-half_length along `axis` -- a case wrapper, a bracket, a channel.
    Windows on flat segments are (segment, along0, along1, axial0, axial1), in metres.
    A window reaching the axial end opens that edge.
    Bores are (segment, along, axial, radius, bevel depth), with a 45-degree bevel at the outer face.
    """
    center = np.asarray(center, dtype=np.float64)
    axis = _normalized3(np.asarray(axis, dtype=np.float64))
    u = _normalized3(np.asarray(u_dir, dtype=np.float64))
    v = _normalized3(np.asarray(v_dir, dtype=np.float64))
    path = np.asarray(path_uv, dtype=np.float64)
    count = len(path)
    tangents = [_normalized3(np.r_[path[min(i + 1, count - 1)] - path[max(i - 1, 0)], 0.0])[:2]
                for i in range(count)]
    inner = []
    for i in range(count):
        left = np.array([-tangents[i][1], tangents[i][0]])
        # a mitre keeps the wall's thickness through each bend
        if 0 < i < count - 1:
            seg = _normalized3(np.r_[path[i + 1] - path[i], 0.0])[:2]
            side = np.array([-seg[1], seg[0]])
            left = left / max(float(np.dot(left, side)), 0.2)
        inner.append(path[i] + left * thickness)
    to3 = lambda p, s: center + u * p[0] + v * p[1] + axis * (s * half_length)
    verts, norms = [], []

    def quad(a, b, c, d, expected):
        for tri in ((a, b, c), (a, c, d)):
            face = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            length = float(np.linalg.norm(face))
            if length <= 0.0:
                continue
            face /= length
            p0, p1, p2 = tri
            if float(np.dot(face, expected)) < 0.0:
                p1, p2, face = p2, p1, -face
            verts.extend((p0, p1, p2)); norms.extend((face, face, face))

    by_segment = {}
    for i, a, b, low, high in windows:
        by_segment.setdefault(i, []).append((a, b, low, high))
    bored_segments = {}
    for i,x,z,r,bevel in bores:
        bored_segments.setdefault(i, []).append((x,z,r,bevel))
    for i in range(count - 1):
        seg = path[i + 1] - path[i]
        right = np.array([seg[1], -seg[0]])
        out3 = u * right[0] + v * right[1]
        openings = by_segment.get(i, ())
        holes = bored_segments.get(i, ())
        if openings or holes:
            length = float(np.linalg.norm(seg))
            outside, inside = path[i], inner[i]
            along, inner_along = seg/length, (inner[i+1]-inside)/length
            cuts = list(openings)
            cells = []
            for x,z,r,bevel in holes:
                span = r+bevel
                cell = (x-span,x+span,z-span,z+span)
                a,b,lo,hi = cell
                if (not 0 < a < b < length or not -half_length < lo < hi < half_length or
                        not 0 <= bevel < thickness or r <= 0 or
                        any(a < right and b > left and lo < high and hi > low for left,right,low,high in cuts)):
                    raise ValueError("A folded-sheet bore overlaps an edge or opening")
                cuts.append(cell)
                cells.append(cell)
            xs = sorted({0., length, *(a for a,b,lo,hi in cuts), *(b for a,b,lo,hi in cuts)})
            zs = sorted({-half_length, half_length, *(lo for a,b,lo,hi in cuts), *(hi for a,b,lo,hi in cuts)})
            for a,b in zip(xs,xs[1:]):
                for lo,hi in zip(zs,zs[1:]):
                    x,z = .5*(a+b), .5*(lo+hi)
                    if any(left < x < right and low < z < high for left,right,low,high in cuts):
                        continue
                    for base,delta,normal in ((outside,along,out3),(inside,inner_along,-out3)):
                        quad(*(to3(base+delta*q,s/half_length) for q,s in ((a,lo),(b,lo),(b,hi),(a,hi))),
                             normal)
            across = -(u*along[0]+v*along[1])
            for a,b,lo,hi in openings:
                corners = ((a,lo),(b,lo),(b,hi),(a,hi))
                for edge,normal in enumerate((axis,across,-axis,-across)):
                    if (edge == 0 and lo == -half_length) or (edge == 2 and hi == half_length):
                        continue
                    (q,s),(r,t) = corners[edge],corners[(edge+1)%4]
                    quad(to3(outside+along*q,s/half_length),to3(outside+along*r,t/half_length),
                         to3(inside+inner_along*r,t/half_length),to3(inside+inner_along*q,s/half_length),
                         normal)
            for s in (-1, 1):
                end = s * half_length
                for a,b in zip(xs,xs[1:]):
                    midpoint = (a+b)*.5
                    if any(left < midpoint < right and low <= end <= high
                           for left,right,low,high in cuts):
                        continue
                    quad(to3(outside+along*a,s),to3(outside+along*b,s),
                         to3(inside+inner_along*b,s),to3(inside+inner_along*a,s),axis*s)
            for (x,z,r,bevel),(a,b,lo,hi) in zip(holes,cells):
                centre = np.array([x,z])
                corners = ((a,lo),(b,lo),(b,hi),(a,hi))
                angles = np.arange(32)*np.pi/16
                radials = np.stack((np.cos(angles),np.sin(angles)),axis=1)
                cell = [_ray_hit(centre,angle,corners) for angle in angles]

                def surface(point, depth):
                    q,s = point
                    outer_point,inner_point = outside+along*q,inside+inner_along*q
                    return to3(outer_point+(inner_point-outer_point)*depth,s/half_length)

                outline_outer = [surface(point,0.) for point in cell]
                outline_inner = [surface(point,1.) for point in cell]
                rim = [surface(centre+radial*(r+bevel),0.) for radial in radials]
                throat = [surface(centre+radial*r,bevel/thickness) for radial in radials]
                bore_exit = [surface(centre+radial*r,1.) for radial in radials]
                direction = u*along[0]+v*along[1]
                for j,radial in enumerate(radials):
                    k = (j+1)%len(radials)
                    inward = -(direction*radial[0]+axis*radial[1])
                    quad(outline_outer[j],outline_outer[k],rim[k],rim[j],out3)
                    quad(outline_inner[j],outline_inner[k],bore_exit[k],bore_exit[j],-out3)
                    if bevel:
                        quad(rim[j],rim[k],throat[k],throat[j],inward)
                    quad(throat[j],throat[k],bore_exit[k],bore_exit[j],inward)
        else:
            quad(to3(path[i], -1), to3(path[i + 1], -1), to3(path[i + 1], 1), to3(path[i], 1), out3)
            quad(to3(inner[i], -1), to3(inner[i + 1], -1), to3(inner[i + 1], 1), to3(inner[i], 1), -out3)
            for s in (-1, 1):
                quad(to3(path[i], s), to3(path[i + 1], s), to3(inner[i + 1], s), to3(inner[i], s), axis * s)
    for i, sign in ((0, -1.0), (count - 1, 1.0)):
        t = tangents[i] * sign
        quad(to3(path[i], -1), to3(inner[i], -1), to3(inner[i], 1), to3(path[i], 1), u * t[0] + v * t[1])
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


def lathe_mesh(centre, axis, profile, segments: int = 48, *, u_dir=None,
               phase_deg: float = 0.0, smooth: bool = True,
               lobes=None, flat=None, arc_deg=360.) -> tuple[np.ndarray, np.ndarray]:
    """A body turned on a lathe: the profile [(z, r), ...] (z along `axis`
    from `centre`, r from it) revolved through a full turn in `segments`
    steps. Trace the profile the way a turned part's section reads with its
    material on the right: from the axis at the back, out, forward, and in
    (a bore traced back toward the back); each step's outward normal is
    (-dr, dz) in (z, r). `segments` 6 with `smooth` False is a hex (a nut),
    `phase_deg` turning its flats; `u_dir` the direction angle 0 points
    (perpendicular to the axis; any when None). `lobes` = (from_r,
    root_fraction) cuts teeth: on every odd angle step, the profile beyond
    radius from_r is pulled in to root_fraction of its reach (with
    `segments` = twice the teeth, a star washer's teeth or a knurl's ridges);
    its facets are then shaded flat. `flat`, a distance along `u_dir`: the
    body is cut by the plane there (a D-shaft's flat, a D-bore's key)."""
    import math
    centre = np.asarray(centre, dtype=np.float64)
    axis = _normalized3(np.asarray(axis, dtype=np.float64))
    if u_dir is None:
        u, v = _perpendicular_basis(axis)
    else:
        u = np.asarray(u_dir, dtype=np.float64)
        u = _normalized3(u - axis * float(u @ axis))
        v = np.cross(axis, u)
    phase = math.radians(phase_deg)
    if not 0. < arc_deg <= 360.:
        raise ValueError("Invalid lathe sector")
    span = math.radians(arc_deg)
    radial = [math.cos(phase + span * k / segments) * u +
              math.sin(phase + span * k / segments) * v for k in range(segments)]
    if arc_deg == 360.:
        # Identical seam vertices, including the zero coordinate on an optical axis.
        radial.append(radial[0])
    else:
        radial.append(math.cos(phase+span)*u+math.sin(phase+span)*v)
    verts, norms = [], []

    def reach(r, k):
        if lobes is None or k % 2 == 0 or r <= lobes[0]:
            return r
        return lobes[0] + (r - lobes[0]) * lobes[1]

    for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
        dz, dr = z1 - z0, r1 - r0
        length = math.hypot(dz, dr)
        if length < 1e-12:
            continue
        nz, nr = -dr / length, dz / length
        for k in range(segments):
            ra, rb = radial[k], radial[k + 1]
            ka, kb = k % segments, (k + 1) % segments
            p00, p01 = centre + axis * z0 + ra * reach(r0, ka), centre + axis * z0 + rb * reach(r0, kb)
            p10, p11 = centre + axis * z1 + ra * reach(r1, ka), centre + axis * z1 + rb * reach(r1, kb)
            if flat is not None:
                cut = []
                for p in (p00, p01, p10, p11):
                    over = float((p - centre) @ u) - flat
                    cut.append(p - u * over if over > 0.0 else p)
                p00, p01, p10, p11 = cut
            if smooth:
                na, nb = axis * nz + ra * nr, axis * nz + rb * nr
            else:
                mid = _normalized3(ra + rb)
                na = nb = _normalized3(axis * nz + mid * nr * math.cos(math.pi / segments))
            for tri, tn in (((p00, p10, p11), (na, na, nb)), ((p00, p11, p01), (na, nb, nb))):
                a, b, c = tri
                cross = np.cross(b - a, c - a)
                if float(np.linalg.norm(cross)) < 1e-18:
                    continue                      # a step on the axis: its sliver has no area
                if float(cross @ (tn[0] + tn[2])) < 0.0:
                    tri, tn = (a, c, b), (tn[0], tn[2], tn[1])
                    cross = -cross
                if lobes is not None or flat is not None:
                    facet = cross / float(np.linalg.norm(cross))
                    tn = (facet, facet, facet)
                verts.extend(tri)
                norms.extend(tn)
    if arc_deg < 360.:
        # Cap the two radial cuts of a convex turned blank. The same
        # meridian as the outside wall keeps even the micron edges welded.
        section = np.asarray(profile, float)
        if lobes is not None or flat is not None or not np.array_equal(section[0],section[-1]):
            raise ValueError("A sector requires a closed, unmodified lathe section")
        for index,sign in ((0,-1),(-1,1)):
            d = radial[index]
            normal = sign*np.cross(axis,d)
            rim = [centre + axis*z + d*r for z,r in section]
            middle = np.mean(rim[:-1],axis=0)
            for a,b in zip(rim,rim[1:]):
                if np.dot(np.cross(a-middle,b-middle),normal) < 0:
                    a,b = b,a
                verts.extend((middle,a,b))
                norms.extend((normal,normal,normal))
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


def keyed_outline(half_w: float, half_h: float, c_top: float, c_bottom: float):
    """A rectangle's outline with its two top corners cut by `c_top` and its
    two bottom ones by `c_bottom` (an IEC coupler's key, or a moulding's
    softened corners): always 8 points, anticlockwise from the bottom
    middle-left, so outlines of one shape loft point to point."""
    hw, hh = float(half_w), float(half_h)
    ct, cb = min(float(c_top), hw, hh), min(float(c_bottom), hw, hh)
    return [(-hw + cb, -hh), (hw - cb, -hh), (hw, -hh + cb), (hw, hh - ct),
            (hw - ct, hh), (-hw + ct, hh), (-hw, hh - ct), (-hw, -hh + cb)]


def keyed_loft_mesh(center, axis, u_dir, stations, cap_start: bool = True, cap_end: bool = True):
    """A moulded body lofted through keyed outlines (`keyed_outline`): each
    station (along, half_w, half_h, c_top, c_bottom) an outline at `along`
    on `axis` from `center`, u across, v = u x axis up (the top corners
    are those on +v). Consecutive outlines are joined face to face and the
    two ends capped (the outlines are convex). The plug bodies, the cord
    grips, a moulded relief's square root."""
    center = np.asarray(center, dtype=np.float64)
    a = _normalized3(np.asarray(axis, dtype=np.float64))
    u = _normalized3(np.asarray(u_dir, dtype=np.float64) - a * float(np.dot(u_dir, a)))
    v = np.cross(u, a)
    rings = []
    for along, hw, hh, ct, cb in stations:
        rings.append([center + a * float(along) + u * p + v * q for p, q in keyed_outline(hw, hh, ct, cb)])
    verts, norms = [], []

    def emit(p, q, r, expected):
        face = np.cross(q - p, r - p)
        length = float(np.linalg.norm(face))
        if length <= 1e-14:
            return
        face /= length
        if float(np.dot(face, expected)) < 0.0:
            q, r, face = r, q, -face
        verts.extend((p, q, r)); norms.extend((face, face, face))

    for r0, r1 in zip(rings, rings[1:]):
        mid = 0.25 * (sum(r0) / len(r0) + sum(r1) / len(r1)) * 2.0
        for j in range(len(r0)):
            k = (j + 1) % len(r0)
            out = 0.25 * (r0[j] + r0[k] + r1[j] + r1[k]) - mid
            out = out - a * float(np.dot(out, a))
            emit(r0[j], r0[k], r1[k], out)
            emit(r0[j], r1[k], r1[j], out)
    for ring, sign, on in ((rings[0], -1.0, cap_start), (rings[-1], 1.0, cap_end)):
        if not on:
            continue
        c = sum(ring) / len(ring)
        for j in range(len(ring)):
            emit(c, ring[j], ring[(j + 1) % len(ring)], a * sign)
    return np.asarray(verts, dtype=np.float32), np.asarray(norms, dtype=np.float32)


def panel_mesh(center, corners, thickness: float, holes=()) -> tuple[np.ndarray, np.ndarray]:
    """A thin panel through a planar polygon: `corners` (k x 3, about
    `center`, counter-clockwise seen from the face the normal leaves) given
    `thickness`. Optional cut contours are offsets in the same plane as
    the corners. Both faces and the walls of each cut use those contours."""
    c = np.asarray(center, dtype=np.float64)
    p = np.asarray(corners, dtype=np.float64) + c
    m = p.mean(axis=0)
    n = np.zeros(3)
    for i in range(len(p)):                       # Newell's normal: any planar polygon
        a, b = p[i], p[(i + 1) % len(p)]
        n += np.array([(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])])
    n = _normalized3(n)
    if len(holes):
        return _pierced_panel(p,[np.asarray(hole,dtype=np.float64)+c for hole in holes],n,thickness)
    top, bot = p + 0.5 * thickness * n, p - 0.5 * thickness * n
    mt, mb = m + 0.5 * thickness * n, m - 0.5 * thickness * n
    verts, norms = [], []
    k = len(p)
    for i in range(k):
        j = (i + 1) % k
        for q in (mt, top[i], top[j]):
            verts.append(q); norms.append(n)
        for q in (mb, bot[j], bot[i]):
            verts.append(q); norms.append(-n)
        side = _normalized3(np.cross(top[j] - top[i], n))
        for q in (bot[i], bot[j], top[j], bot[i], top[j], top[i]):
            verts.append(q); norms.append(side)
    return np.array(verts, dtype=np.float64), np.array(norms, dtype=np.float64)


def _pierced_panel(outline, holes, normal, thickness):
    """Tile each face between adjacent contour vertices, leaving the aperture interiors empty."""
    origin = outline[0]
    u = _normalized3(outline[1]-origin)
    v = np.cross(normal,u)
    # A sweep along a chord of a round plate passes through mirrored
    # contour vertices at mathematically equal stations. In a posed part,
    # roundoff splits those stations into strips narrower than an exported
    # coordinate. Pick the best separated sweep, leaving every rim vertex
    # and the cut dimensions untouched. Oblique axes break grid symmetry.
    offsets = np.concatenate((outline,*holes))-origin
    def spacing(direction):
        return np.diff(np.sort(offsets @ direction)).min()
    u = max((u, v, _normalized3(u+np.sqrt(2)*v), _normalized3(u-np.sqrt(2)*v)),
            key=spacing)
    frame = np.stack((u,np.cross(normal,u)),axis=1)
    contours = [(ring-origin) @ frame for ring in (outline,*holes)]
    limits = sorted({point[0] for ring in contours for point in ring})
    edges = [(a,b) for ring in contours for a,b in zip(ring,np.roll(ring,-1,axis=0)) if a[0] != b[0]]
    verts, norms = [], []

    def emit(a,b,c,n):
        face = np.cross(b-a,c-a)
        if not np.any(face):
            return
        verts.extend((a,b,c) if face @ n > 0 else (a,c,b))
        norms.extend((n,n,n))

    def quad(a,b,c,d,n):
        emit(a,b,c,n)
        emit(a,c,d,n)

    def ordinate(edge,x):
        a,b = edge
        # Shared corners must use the exact endpoint from either edge.
        if x == b[0]:
            return b[1]
        return a[1] + (x-a[0])*(b[1]-a[1])/(b[0]-a[0])

    half = normal*(thickness*.5)
    for left,right in zip(limits,limits[1:]):
        middle = left + (right-left)*.5
        if not left < middle < right:
            continue
        crossed = [edge for edge in edges if min(edge[0][0],edge[1][0]) < middle < max(edge[0][0],edge[1][0])]
        crossed.sort(key=lambda edge: ordinate(edge,middle))
        if len(crossed)%2:
            raise ValueError("Panel contours must close around each aperture")
        for lower,upper in zip(crossed[::2],crossed[1::2]):
            cell = np.array([(left,ordinate(lower,left)),(right,ordinate(lower,right)),
                             (right,ordinate(upper,right)),(left,ordinate(upper,left))])
            face = origin + cell @ frame.T
            quad(*(face+half),normal)
            quad(*(face-half),-normal)

    for i,(ring,uv) in enumerate(zip((outline,*holes),contours)):
        nxt = np.roll(uv,-1,axis=0)
        sign = 1. if (uv[:,0]@nxt[:,1] - uv[:,1]@nxt[:,0]) > 0. else -1.
        if i:
            sign = -sign
        for a,b in zip(ring,np.roll(ring,-1,axis=0)):
            if np.array_equal(a,b):
                continue
            facing = _normalized3(np.cross(b-a,normal))*sign
            quad(a-half,b-half,b+half,a+half,facing)
    return np.array(verts,dtype=np.float64), np.array(norms,dtype=np.float64)
