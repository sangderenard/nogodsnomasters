"""Corrective handoff verification: Creature Creator LLVM kernels, crouch foot levelness,
Nodus row stepping (`creature.row`), and multi-species stability under compiled muscular whole-body control.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, aware, crouch, live, native, row, window
from creature.maker import kernels as maker_kernels

STOCK = {file.stem: file for _, _, file in window.stock()}


def test_crouch_keeps_standing_feet_level():
    """Adaptive crouch width must never pry standing soles off level on narrow/columnar legs."""
    for name in ("person", "dog", "hen", "horse", "elephant", "theropod", "mantis"):
        d = anybody.load(STOCK[name]).dynamics()
        off = crouch.offsets(d)
        on = d.bodies[d.contact_body]
        r0, at0 = d.skeleton.forward(d.angles, d.root, d.turn)
        ang = d.angles.copy()
        ang[d.pins] += off
        r1, at1 = d.skeleton.forward(ang, d.root, d.turn)
        for fi in d.standing:
            rows = np.asarray(d.feet[fi][-1], int)
            s0 = at0[on[rows]] + np.einsum("bij,bj->bi", r0[on[rows]], d.contact_at[rows])
            s1 = at1[on[rows]] + np.einsum("bij,bj->bi", r1[on[rows]], d.contact_at[rows])
            tilt = float(np.ptp(s1[:, 1])) - float(np.ptp(s0[:, 1]))
            assert tilt <= 0.025 * d.tall + 1e-6, (name, fi, tilt, d.tall)


def test_maker_kernels_llvm_parity():
    """All three Creature Creator compute kernels compile via Turing LLVM and match NumPy to machine precision."""
    from src.compiler.ssa_llvm_backend import prepare_artifact_execution

    rng = np.random.default_rng(7)
    nb = 10
    pts = rng.uniform(-0.5, 0.5, 3 * maker_kernels.MAKER_BATCH_PTS)
    h = rng.uniform(-0.3, 0.3, 3 * maker_kernels.MAKER_MAX_BONES)
    t = h + rng.uniform(-0.2, 0.2, 3 * maker_kernels.MAKER_MAX_BONES)
    r0 = rng.uniform(0.03, 0.12, maker_kernels.MAKER_MAX_BONES)
    r1 = rng.uniform(0.03, 0.12, maker_kernels.MAKER_MAX_BONES)
    soft = np.maximum(0.16 * np.minimum(r0, r1), 0.01)
    cell = np.array([0.015])
    nba = np.array([float(nb)])

    out_sum = np.zeros(maker_kernels.MAKER_BATCH_PTS)
    ids, art = maker_kernels.compile_maker_kernel("maker_field")
    prepare_artifact_execution(
        art,
        {
            ids["pts"]: pts,
            ids["bone_head"]: h,
            ids["bone_tail"]: t,
            ids["bone_r0"]: r0,
            ids["bone_r1"]: r1,
            ids["bone_soft"]: soft,
            ids["cell_arr"]: cell,
            ids["n_bones_arr"]: nba,
            ids["out_sum"]: out_sum,
        },
    ).run()
    ref_sum = maker_kernels.maker_field_numpy(pts, h, t, r0, r1, soft, float(cell[0]), nb)
    assert float(np.abs(out_sum - ref_sum).max()) < 1e-12

    oj = np.zeros(4 * maker_kernels.MAKER_BATCH_PTS)
    ow = np.zeros(4 * maker_kernels.MAKER_BATCH_PTS)
    ids2, art2 = maker_kernels.compile_maker_kernel("maker_skin_weights")
    prepare_artifact_execution(
        art2,
        {
            ids2["pts"]: pts,
            ids2["bone_head"]: h,
            ids2["bone_tail"]: t,
            ids2["bone_r0"]: r0,
            ids2["bone_r1"]: r1,
            ids2["bone_soft"]: soft,
            ids2["cell_arr"]: cell,
            ids2["n_bones_arr"]: nba,
            ids2["out_joints"]: oj,
            ids2["out_weights"]: ow,
        },
    ).run()
    rj, rw = maker_kernels.maker_skin_weights_numpy(pts, h, t, r0, r1, soft, float(cell[0]), nb)
    assert float(np.abs(oj - rj).max()) == 0.0
    assert float(np.abs(ow - rw).max()) < 1e-12

    bp = np.array([-1.0] + [float(i - 1) for i in range(1, maker_kernels.MAKER_MAX_BONES)])
    pr = np.array([0.1, 0.9, -0.05])
    pt = np.zeros((maker_kernels.MAKER_MAX_BONES, 4))
    pt[:, 3] = 1.0
    pt[:nb] = rng.normal(size=(nb, 4))
    pt[:nb] /= np.linalg.norm(pt[:nb], axis=1, keepdims=True)
    pt = pt.ravel()
    rn = rng.normal(size=3 * maker_kernels.MAKER_BATCH_PTS)
    wt = np.zeros(4 * maker_kernels.MAKER_MAX_BONES)
    wp = np.zeros(3 * maker_kernels.MAKER_MAX_BONES)
    bm = np.zeros(12 * maker_kernels.MAKER_MAX_BONES)
    op = np.zeros(3 * maker_kernels.MAKER_BATCH_PTS)
    on = np.zeros(3 * maker_kernels.MAKER_BATCH_PTS)
    ids3, art3 = maker_kernels.compile_maker_kernel("maker_forward_skin")
    prepare_artifact_execution(
        art3,
        {
            ids3["bone_parent"]: bp,
            ids3["bone_head"]: h,
            ids3["pose_root"]: pr,
            ids3["pose_turns"]: pt,
            ids3["n_bones_arr"]: nba,
            ids3["rest_pos"]: pts,
            ids3["rest_nrm"]: rn,
            ids3["v_joints"]: oj,
            ids3["v_weights"]: ow,
            ids3["world_turns"]: wt,
            ids3["world_places"]: wp,
            ids3["bone_mat"]: bm,
            ids3["out_pos"]: op,
            ids3["out_nrm"]: on,
        },
    ).run()
    _, _, rop, ron = maker_kernels.maker_forward_skin_numpy(bp, h, pr, pt, nb, pts, rn, oj, ow)
    assert float(np.abs(op - rop).max()) < 1e-12
    assert float(np.abs(on - ron).max()) < 1e-12


@pytest.mark.skipif(any(native._load(k.split(":")[0], live.extents()) is None for k in live.ORDER), reason="needs compiled native kernels")
def test_nodus_row_step_runs_in_native_harness():
    """`creature.row` (`nodus.creature.step`) must pack and step cleanly via compiled `Live.blank`."""
    body = anybody.load(STOCK["dog"])
    b_bytes, s_bytes = row.pack(body)
    for k in range(30):
        px = 0.25 if k == 5 else 0.0
        s_bytes, p_bytes = row.step(b_bytes, s_bytes, px, 0.0, 1.0 / 60.0)
        pose = np.frombuffer(p_bytes, dtype="<f4").reshape(-1, 7)
        assert pose.shape == (len(body.skeleton.bones), 7)
        assert np.isfinite(pose).all()
        assert np.allclose(np.linalg.norm(pose[:, 3:], axis=1), 1.0, atol=1e-4)


@pytest.mark.skipif(any(native._load(k.split(":")[0], live.extents()) is None for k in live.ORDER), reason="needs compiled native kernels")
@pytest.mark.parametrize("who", ["person", "dog", "hen", "theropod"])
def test_nat_half_shove_stays_standing(who):
    """After fixing urge runaway, yaw lock, friction cone, and muscular impedance, all four archetypes survive `0.5` shoves."""
    herd = live.Herd([anybody.load(STOCK[who])])
    one = herd[0]
    one.stepping.strength = 1.0
    one.crouch.strength = 1.0
    one.ease.core = 1.0
    one.ease.strength = 0.6
    one.tremor.level = "normal"
    s = one.spans
    s["adrift"][0] = aware.LETS
    for j in range(480):
        if j == 120:
            v = 0.5 * one.tall ** 0.5
            one.shove(v * 0.8, v * 0.6)
        one.tick()
        assert np.isfinite(s["v"]).all() and s["turn"][4] > 0.5, (who, j, float(s["turn"][4]), float(s["leap"][15]), float(s["whole_set"][15]))
    assert s["turn"][4] > 0.85, (who, float(s["turn"][4]))
