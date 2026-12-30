"""The mirror in a kinematic mount can be reached by light across its whole face."""
import numpy as np
import pytest

import engine_mesh
import optical_bench_parts as obp
from light_table_scene import Placement, compose


@pytest.mark.parametrize("offset", [(0.0, 0.0), (0.6, 0.0), (0.0, -0.6), (-0.6, 0.6)])
def test_nothing_covers_the_mirror_face(offset):
    mount = obp.kinematic_mirror_mount()
    optic = next(p for p in mount.parts if p.part_role == "optic")
    face, radius = np.asarray(optic.attributes["optic"]["face_center_m"]), optic.attributes["drum_radius_m"]
    mesh = engine_mesh.merge_engine_meshes(list(engine_mesh.build_engine_mesh(compose([Placement("mount", mount, (0.0, 0.0, 0.0))]))))
    a, b, c = np.moveaxis(mesh.tri_vertices(), 1, 0)
    origin = face + (offset[0] * radius, offset[1] * radius, 0.1)
    # Every triangle a ray along -Z crosses, by its barycentric coordinates in the XY plane.
    d1, d2, r = b - a, c - a, origin - a
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    crossed = np.abs(det) > 1e-14
    det = np.where(crossed, det, 1.0)
    u = (r[:, 0] * d2[:, 1] - r[:, 1] * d2[:, 0]) / det
    v = (d1[:, 0] * r[:, 1] - d1[:, 1] * r[:, 0]) / det
    crossed &= (u >= 0) & (v >= 0) & (u + v <= 1)
    height = a[:, 2] + u * d1[:, 2] + v * d2[:, 2]
    first = np.flatnonzero(crossed & (height >= height[crossed].max() - 1e-9))
    names = {n for n, (lo, hi) in zip(mesh.part_names, mesh.part_ranges) for t in first if lo <= t < hi}
    assert len(names) == 1 and names.pop().endswith("_mirror")
