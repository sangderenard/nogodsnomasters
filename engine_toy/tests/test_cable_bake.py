"""The baked cable: its relaxer (AbstractTensor operations, our own
L-BFGS), its drawing, its reductions and its plugs."""
import math

import numpy as np
import pytest

import cable_bake as cb


def test_the_energy_gradient_is_the_energy_s_derivative():
    AT, T = cb._tensors()
    rng = np.random.default_rng(1)
    n = 16
    x = np.cumsum(rng.normal(0, 0.004, (n, 3)), 0)
    x[:, 1] += 0.003
    idx = np.arange(n)
    k = {"kb": 7.0, "mg": 0.002, "rest": 0.006, "r": 0.0025, "floor": 0.0, "ks": 500.0, "kc": 900.0,
         "lam": T(rng.normal(0, 0.1, (n - 1, 1))), "free": T(np.ones((n, 1))),
         "far": T((abs(idx[:, None] - idx[None]) > 3).astype(float)),
         "lo": T(np.array([[[-.01, -.01, -.01]]])), "hi": T(np.array([[[.01, .02, .01]]])),
         "face_sign": T(np.array([1, 1, 1, -1, -1, -1.]))}
    _, g = cb._energy(AT, T(x), k)
    g = g.numpy()
    h = 1e-7
    num = np.zeros_like(x)
    for i in range(n):
        for j in range(3):
            xp, xm = x.copy(), x.copy()
            xp[i, j] += h
            xm[i, j] -= h
            num[i, j] = (cb._energy(AT, T(xp), k)[0].item() - cb._energy(AT, T(xm), k)[0].item()) / (2 * h)
    assert np.abs(num - g).max() < 1e-6 * np.abs(num).max()


def test_a_short_cable_rests_smooth_inextensible_and_off_the_floor():
    a, b = (0.0, 0.10, 0.0), (0.12, 0.08, 0.0)
    pts, rep = cb.relax(a, (0, 0, 1), b, (0, 0, 1), 0.30)
    assert np.allclose(pts[0], a) and np.allclose(pts[-1], b)
    assert rep["max_stretch_m"] < 1e-6
    assert rep["floor_penetration_m"] < 1e-5
    # no kink: RG-58's minimum bend radius is about ten times its diameter
    assert rep["min_bend_radius_m"] > 0.025
    # it hangs: its lowest point is below both ends
    assert rep["lowest_m"] < 0.08


def test_the_jacket_is_wound_outward_and_its_reductions_keep_their_bound():
    t = np.linspace(0, math.pi, 200)
    pts = np.stack([0.2 * np.cos(t), 0.05 * np.sin(3 * t), 0.2 * np.sin(t)], 1)
    v, n = cb.cable_mesh(pts, 0.0025, 12)
    tri = v.reshape(-1, 3, 3)
    face = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    assert (np.einsum("ij,ij->i", face, n.reshape(-1, 3, 3)[:, 0]) > 0).all()
    ladder = cb.lod_ladder(pts, 0.0025)
    tris = [lvl["triangles"] for lvl in ladder]
    assert tris == sorted(tris, reverse=True)
    for lvl in ladder[1:]:
        assert lvl["error_m"] <= 2.5 * lvl["tolerance_m"]


def test_a_baked_patch_cable_has_turned_plugs_and_a_swept_jacket(tmp_path, monkeypatch):
    import bench_cables
    monkeypatch.setattr(cb, "BAKE_DIR", tmp_path)
    a = {"identity": "gen/out", "position": (0.0, 0.10, 0.0), "direction": (0, 0, 1), "port_role": "bnc-centre"}
    b = {"identity": "scope/in", "position": (0.10, 0.10, 0.0), "direction": (0, 0, 1), "port_role": "bnc-centre"}
    m = bench_cables.bnc_cable("patch", a, b, baked=True, slack_fraction=0.4)
    g = m.build_graph()
    roles = sorted(n.get("part_role") for n in g["nodes"])
    assert roles.count("bnc-plug") == 2 and roles.count("cable-jacket") == 1
    run = next(e for e in g["edges"] if e["identity"] == "patch.run")
    assert run["drawn_by"] == "patch.jacket"
    assert list(tmp_path.glob("*.npz"))                    # baked, and kept
    import vehicle_mesh
    names = [p.name for p in vehicle_mesh.build_drivetrain_solid_parts(g)]
    assert "node_patch_jacket" in names
    # the jacket draws the run: no second tube along it
    assert not [n for n in names if "patch_run" in n or "patch.run" in n]
