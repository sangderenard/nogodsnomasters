"""The baked cable: its relaxer (AbstractTensor operations, our own
L-BFGS), its drawing, its reductions, its plugs, band and labels."""
import math

import numpy as np
import pytest

import cable_bake as cb


def test_together_keeps_original_cable_clamps_and_resolves_coupled_contact():
    a = np.array([[-.08,.04,-.014],[-.04,.016,-.009],[0,.013,-.0007],
                  [.04,.016,-.009],[.08,.04,-.014]])
    b = a.copy()
    b[:,2] *= -1
    routes = [{"points":p,"cable":"zip-16"} for p in (a,b)]
    rested, report = cb.relax_together(routes, rounds=2, max_iter=75)
    assert len(rested) == report["cables"] == 2
    for seed, points in zip((a,b), rested):
        np.testing.assert_allclose(points[[0,-1]],seed[[0,-1]],atol=1e-10)
    assert report["max_inter_cable_penetration_m"] < .0015
    assert report["max_stretch_m"] < 5e-6


def test_settled_rod_gives_up_its_board_slots_before_the_other_rod():
    _, T = cb._tensors()
    a = np.column_stack((np.arange(8) / 100, np.zeros((8, 2))))
    b = a + [0, 0, 1]
    b[3, 0] += .001
    points = np.concatenate((a, b))
    free = np.tile([False, False, True, True, True, True, False, False], 2)
    retired = []
    sweeps = cb._retiring_projection(
        T, T(points), free, np.array([0, 8]), np.array([8, 16]),
        np.repeat(np.arange(2), 8), np.array([.01, .01]), np.array([.001, .001]),
        np.ones(16), None, np.empty((0, 2, 3)), lambda rod, line: retired.append((rod, line)))
    request = next(sweeps)
    widths = []
    while True:
        delta, rest, enabled, mobility = request
        widths.append(len(delta))
        fixed = cb.cable_projection(T(delta), T(rest), T(enabled), T(mobility), T(np.ones((3, 1))))
        try:
            request = sweeps.send(fixed.numpy())
        except StopIteration as done:
            result = done.value.numpy()
            break
    assert widths[:3] == [15, 15, 7]
    assert set(widths) == {15, 7}
    assert [rod for rod, _ in retired] == [0, 1]
    np.testing.assert_array_equal(result[:8], retired[0][1])
    np.testing.assert_array_equal(result[:8][~free[:8]], a[~free[:8]])


def test_the_energy_gradient_is_the_energy_s_derivative():
    AT, T = cb._tensors()
    rng = np.random.default_rng(1)
    n = 16
    x = np.cumsum(rng.normal(0, 0.004, (n, 3)), 0)
    x[:, 1] += 0.003
    idx = np.arange(n)
    k = {"kb": 7.0, "kbj": T(7.0 * cb.relief_stiffness(n, 0.006)[:, None]), "mg": 0.002, "rest": 0.006, "r": 0.0025, "floor": 0.0, "ks": 500.0, "kc": 900.0,
         "lam": T(rng.normal(0, 0.1, (n - 1, 1))), "free": T(np.ones((n, 1))),
         "pairs": cb._candidate_pairs(T, x, 0.0025, 3, 1.0),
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
    assert rep["max_stretch_m"] < 1e-5
    assert np.linalg.norm(np.diff(pts, axis=0), axis=1).sum() == pytest.approx(0.30, rel=1e-4)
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


def _port(identity, position, direction):
    return {"identity": identity, "position": position, "direction": direction, "port_role": "bnc-centre"}


def test_a_cable_is_cut_to_a_stock_length():
    import bench_cables
    assert bench_cables.stock_length(0.10) == pytest.approx(0.3048)
    assert bench_cables.stock_length(0.20) == pytest.approx(2 * 0.3048)
    with pytest.raises(ValueError):
        bench_cables.stock_length(9.0)


def test_a_cramped_end_takes_a_right_angle_plug_and_its_bend_eases(tmp_path, monkeypatch):
    import bench_cables
    monkeypatch.setattr(cb, "BAKE_DIR", tmp_path)
    # two sockets facing each other 12 cm apart: a straight plug at each end
    # would bend the cable back on itself
    m = bench_cables.bnc_cable("c", _port("x/a.out.centre", (0, 0.2, 0), (0, 0, 1)),
                               _port("y/b.in.centre", (0, 0.2, 0.12), (0, 0, -1)), baked=True)
    jacket = next(p for p in m.parts if p.identity == "c.jacket")
    assert jacket.attributes["rest"]["elbows"] == ["a", "b"]
    forms = {p.identity: p.attributes.get("connector_form") for p in m.parts if p.part_role == "bnc-plug"}
    assert forms == {"c.plug_a": "right-angle", "c.plug_b": "right-angle"}
    ends = cb.end_bend_radii(np.asarray(jacket.attributes["rested_points_m"]))
    assert min(ends) >= cb.min_bend_radius("RG-58")


def test_the_band_is_on_both_plugs_and_the_label_held_once(tmp_path, monkeypatch):
    import bench_cables
    monkeypatch.setattr(cb, "BAKE_DIR", tmp_path)
    for baked in (False, True):
        m = bench_cables.bnc_cable("c", _port("gen/out.centre", (0, 0.3, 0), (0, 0, 1)),
                                   _port("scope/in.centre", (0.2, 0.3, 0), (0, 0, 1)), baked=baked,
                                   band="blue", label="TONE 1 > SCOPE CH1")
        bands = [p for p in m.parts if p.part_role == "cable-band"]
        assert len(bands) == 2 and {p.material for p in bands} == {"cable-band-blue"}
        flags = [p for p in m.parts if p.part_role == "cord-label"]
        assert len(flags) == 2
        assert {p.attributes["label_of"] for p in flags} == {"c.run"}
        assert all("control_label" not in p.attributes for p in flags)
        assert m.lines[0].attributes["cord_label"] == "TONE 1 > SCOPE CH1"
    with pytest.raises(ValueError):
        bench_cables.bnc_cable("c", _port("a/o.centre", (0, 0.3, 0), (0, 0, 1)),
                               _port("b/i.centre", (0.2, 0.3, 0), (0, 0, 1)), band="mauve")


def test_a_relief_grades_the_cable_stiff_at_its_boots_and_draws_a_tapered_sleeve():
    f = cb.relief_stiffness(41, 0.002)
    assert f[0] == pytest.approx(1 + (cb.RELIEF_GAIN - 1) * (1 - 0.002 / cb.RELIEF_M) ** 2)
    assert f[0] == f[-1] and f[20] == 1.0 and (np.diff(f[:10]) < 0).all()
    pts = np.stack([np.linspace(0, 0.3, 61), np.zeros(61), np.zeros(61)], axis=1)
    line, radii = cb.relief_line(pts, 0.0025)
    assert line[-1, 0] == pytest.approx(cb.RELIEF_M)
    assert radii[0] == pytest.approx(0.0025 + cb.RELIEF_ROOT_OVER) and radii[-1] < radii[0]
    back, _ = cb.relief_line(pts, 0.0025, from_end="b")
    assert back[0, 0] == pytest.approx(0.3)
