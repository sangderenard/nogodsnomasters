"""Verification tests for the competing MomentumWBC + ArenaNet + Native SDL3 Shell Arena stack."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, arena_bench, arena_net, arena_sdl_shell, live, momentum_wbc


def _load_person_live():
    _, _, path = arena_bench.stock_lookup()["person"]
    body = anybody.load(str(path))
    herd = live.Herd([body])
    return herd, herd[0]


def test_wbc_solve_llvm_numpy_parity():
    """Compiled Turing LLVM `wbc_solve` kernel must match the NumPy reference to < 1e-12."""
    ids, artifact = momentum_wbc.compile_wbc_native()
    from src.compiler.ssa_llvm_backend import prepare_artifact_execution
    rng = np.random.default_rng(42)

    spots = rng.uniform(-0.3, 0.3, size=3 * momentum_wbc.WBC_P)
    spots[1::3] = rng.uniform(0.0, 0.02, size=momentum_wbc.WBC_P)
    x_com = np.array([0.02, 0.92, -0.01], dtype=float)
    w_foot = np.zeros(momentum_wbc.WBC_P, dtype=float)
    w_foot[:8] = 1.0
    w_des = np.array([35.0, 720.0, -25.0, 12.0, -4.0, 18.0], dtype=float)
    mu_arr = np.array([0.68], dtype=float)
    f_cap_arr = np.array([1200.0, 700.0, 1.72, 1.5, 4.0], dtype=float)
    lam_arr = np.array([0.002], dtype=float)
    contact_carries = (rng.random(momentum_wbc.WBC_P * momentum_wbc.WBC_F) > 0.6).astype(float)
    free_axis = rng.normal(size=3 * momentum_wbc.WBC_F)
    free_pivot = rng.uniform(-0.5, 1.5, size=3 * momentum_wbc.WBC_F)
    load_vec = rng.normal(scale=10.0, size=momentum_wbc.WBC_F)

    f_np = np.zeros(6 * momentum_wbc.WBC_P, dtype=float)
    tau_np = np.zeros(momentum_wbc.WBC_N, dtype=float)
    w_np = np.zeros(6, dtype=float)
    momentum_wbc.wbc_solve_numpy(
        spots, x_com, w_foot, w_des, mu_arr, f_cap_arr, lam_arr,
        contact_carries, free_axis, free_pivot, load_vec,
        f_np, tau_np, w_np,
    )

    f_ll = np.zeros(6 * momentum_wbc.WBC_P, dtype=float)
    tau_ll = np.zeros(momentum_wbc.WBC_N, dtype=float)
    w_ll = np.zeros(6, dtype=float)
    feeds = {
        ids["spots"]: spots,
        ids["x_com"]: x_com,
        ids["w_foot"]: w_foot,
        ids["w_des"]: w_des,
        ids["mu_arr"]: mu_arr,
        ids["f_cap_arr"]: f_cap_arr,
        ids["lam_arr"]: lam_arr,
        ids["contact_carries"]: contact_carries,
        ids["free_axis"]: free_axis,
        ids["free_pivot"]: free_pivot,
        ids["load_vec"]: load_vec,
        ids["f_state"]: f_ll,
        ids["tau_id"]: tau_ll,
        ids["w_ach"]: w_ll,
    }
    run = prepare_artifact_execution(artifact, feeds)
    run.run()

    np.testing.assert_allclose(f_ll, f_np, atol=1e-12, rtol=1e-12)
    np.testing.assert_allclose(tau_ll, tau_np, atol=1e-11, rtol=1e-12)
    np.testing.assert_allclose(w_ll, w_np, atol=1e-11, rtol=1e-12)


def test_arenanet_llvm_numpy_parity_and_lora():
    """Compiled Turing LLVM ArenaNet chip must match NumPy `plain_forward` to < 1e-12."""
    chip = arena_net.compile_arenanet_native()
    from src.compiler.ssa_llvm_backend import prepare_artifact_execution
    base_w = arena_net.fresh_weights(seed=7)
    n_lora = arena_net.lora_param_count(arena_net.LORA_RANK)
    assert n_lora > 2000  # Full-network rank-2 LoRA across every layer + full head O
    theta = np.random.default_rng(13).normal(scale=0.05, size=n_lora)
    weights = arena_net.unpack_lora_to_weights(base_w, theta)
    feeds = arena_net._example_feeds(seed=9)

    ref = arena_net.plain_forward(feeds, weights)
    all_in = {**feeds, **weights}
    feed_map = {
        chip.native.input_value_ids[k]: np.ascontiguousarray(all_in[k], dtype=float)
        for k in chip.native.input_value_ids
        if k in all_in
    }
    run = prepare_artifact_execution(chip.native.artifact, feed_map)
    got = np.asarray(run.run().buffers[chip.native.output_value_ids[0]], dtype=float)
    assert ref.shape == (arena_net.NODES, arena_net.OUT_DIM)
    assert got.shape == ref.shape
    np.testing.assert_allclose(got, ref, atol=1e-12, rtol=1e-12)


def test_arenanet_zero_init_identity():
    """Zero-initialized head O must produce exact zero residuals so ArenaNet starts at 100% WBC."""
    base_w = arena_net.fresh_weights(seed=0)
    feeds = arena_net._example_feeds(seed=3)
    out = arena_net.plain_forward(feeds, base_w)
    np.testing.assert_array_equal(out, np.zeros((arena_net.NODES, arena_net.OUT_DIM)))


def test_momentum_wbc_rest_and_shove_survival():
    """MomentumWBC holds rest equilibrium (`being_y > 0.99`) and survives a hard shove cleanly."""
    herd, one = _load_person_live()
    fresh0 = {k: v.copy() for k, v in live.laid(one.body, herd.extents)[0].items()}

    # 1. Rest equilibrium for 200 ticks
    arena_bench.reset_live_in_place(one, fresh0)
    ctrl = momentum_wbc.MomentumWBC(one)
    assert ctrl._native_run is not None
    for _ in range(200):
        arena_bench.tick_with_controller(one, ctrl)
    assert np.isfinite(one.spans["q"]).all()
    assert float(one.spans["being"][4]) > 0.99

    # 2. Moderate-hard shove survival (0.50 * sqrt(tall) m/s)
    arena_bench.reset_live_in_place(one, fresh0)
    ctrl = momentum_wbc.MomentumWBC(one)
    res = arena_bench.eval_single_shove(one, 0.50, 0.35, "evolve", controller=ctrl)
    assert res["finite"]
    assert res["down_frac"] == 0.0
    assert res["up_frac"] > 0.95


def test_arena_sdl_shell_canvas_v4_and_packet(tmp_path):
    """Native SDL3 shell Arena lays a real Nodus CANVAS V4 and packs valid NFRM001 RGBA frames."""
    # Verify NFRM001 FrameTensorPacket layout
    rgba = np.zeros((32, 48, 4), dtype=np.uint8)
    rgba[..., 0] = 255
    rgba[..., 3] = 255
    pkt = arena_sdl_shell.pack_frame_tensor_packet(rgba)
    plen = struct.unpack_from("<Q", pkt, 0)[0]
    assert plen == len(pkt) - 8
    magic, dtype, rank, color, origin, total, h, w, c = struct.unpack_from("<8sIIIIQQQQ", pkt, 8)
    assert magic == b"NFRM001\x00"
    assert dtype == arena_sdl_shell.NODUS_DTYPE_U8
    assert (rank, color, origin, total, h, w, c) == (3, 2, 0, 32 * 48 * 4, 32, 48, 4)

    # Verify Nodus CANVAS V4 laying via nodus_headless.dll
    canvas_out = tmp_path / "test_arena_head.canvas"
    cpath, shell_exe = arena_sdl_shell.lay_arena_sdl_canvas(canvas_out, 24899, width=320, height=180)
    assert cpath.is_file()
    assert shell_exe.name == "frontend_shell.exe"
    raw = cpath.read_text(encoding="utf-8", errors="ignore")
    assert "CANVAS V4" in raw
    for token in ("shell.input.v2", "shell.display", "shell.link", "Arena Link", "Arena Frame Decoder", "Arena Display"):
        assert token in raw
