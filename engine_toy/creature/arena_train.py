"""Head-to-head Antithetic NES Optimizer for MomentumWBC and Full-Network LoRA ArenaNet.

Strictly respects train / validation / held-out test separation:
- Train shoves: fresh seeds per round (seed = 1000 + r)
- Validation shoves: seed = 99 (24 shoves, model selection only)
- Final Arena test: seed = 7 (24 evolve + 32 winners shoves, NEVER seen in training!)

Usage (from engine_toy):
    python -m creature.arena_train person --stage both --wbc-rounds 12 --net-rounds 16 --workers 6
"""
from __future__ import annotations

import argparse
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import anybody, arena_bench, arena_net, live, momentum_wbc, toys

CHECKPOINT_DIR = Path(__file__).resolve().parent / "arena_results" / "checkpoints"


def _sample_shoves(seed: int, count: int, lo: float = 0.15, hi: float = 0.95) -> list[tuple[float, float]]:
    r = np.random.default_rng(seed)
    return [
        (lo + (hi - lo) * (k + r.random()) / count, 2.0 * math.pi * (j + r.random()) / count)
        for k, j in zip(range(count), r.permutation(count))
    ]


def _fitness(runs: list[dict], plain_runs: list[dict]) -> float:
    """Unified competition fitness (higher is better): rewards uptime + low downtime + low 4-channel pain."""
    if any(not r["finite"] for r in runs):
        return -10.0
    dmg = np.mean([r["damage"] for r in runs], axis=0)
    wst = np.mean([r["worst"] for r in runs], axis=0)
    p_dmg = np.mean([r["damage"] for r in plain_runs], axis=0)
    p_wst = np.mean([r["worst"] for r in plain_runs], axis=0)
    pain_ratio = 0.5 * (
        float(np.mean(np.minimum(dmg / np.maximum(p_dmg, 1e-4), 5.0)))
        + float(np.mean(np.minimum(wst / np.maximum(p_wst, 1e-4), 5.0)))
    )
    up = float(np.mean([r["up_frac"] for r in runs]))
    down = float(np.mean([r["down_frac"] for r in runs]))
    return up - 1.5 * down - 0.35 * pain_ratio


_TR_HERDS: dict[tuple[str, int], tuple[live.Herd, live.Live, dict[str, np.ndarray]]] = {}


def _get_herd(file_str: str, group: int) -> tuple[live.Herd, live.Live, dict[str, np.ndarray]]:
    key = (file_str, group)
    if key not in _TR_HERDS:
        _TR_HERDS.clear()
        body = (toys if group == 2 else anybody).load(file_str)
        herd = live.Herd([body])
        one = herd[0]
        fresh0 = {k: v.copy() for k, v in live.laid(body, herd.extents)[0].items()}
        _TR_HERDS[key] = (herd, one, fresh0)
    return _TR_HERDS[key]


def _eval_wbc_job(args):
    file_str, group, cfg_dict, suite, speed, way = args
    _, one, fresh0 = _get_herd(file_str, group)
    arena_bench.reset_live_in_place(one, fresh0)
    cfg = momentum_wbc.WBCConfig(**cfg_dict)
    ctrl = momentum_wbc.MomentumWBC(one, cfg)
    return arena_bench.eval_single_shove(one, speed, way, suite, controller=ctrl)


def _eval_net_job(args):
    file_str, group, cfg_dict, weights, use_llvm, suite, speed, way = args
    _, one, fresh0 = _get_herd(file_str, group)
    arena_bench.reset_live_in_place(one, fresh0)
    cfg = momentum_wbc.WBCConfig(**cfg_dict)
    ctrl = arena_net.ArenaController(one, cfg, weights, use_native_llvm=use_llvm)
    return arena_bench.eval_single_shove(one, speed, way, suite, controller=ctrl)


def _eval_plain_job(args):
    file_str, group, suite, speed, way = args
    herd, _, _ = _get_herd(file_str, group)
    one = live.Live(herd, herd[0].body)
    return arena_bench.eval_single_shove(one, speed, way, suite, controller=None)


def optimize_wbc(
    species: str,
    file_path: Path,
    group: int,
    *,
    rounds: int = 12,
    pairs: int = 8,
    each: int = 8,
    workers: int = 6,
    seed: int = 0,
    use_llvm: bool = True,
    base_cfg: momentum_wbc.WBCConfig | None = None,
) -> momentum_wbc.WBCConfig:
    """Stage 1: Antithetic NES optimization of MomentumWBC's 22 dimensionless physics gains."""
    base = base_cfg or momentum_wbc.WBCConfig(use_native_llvm=use_llvm)
    base.use_native_llvm = use_llvm
    n_dim = len(base.to_vector())
    rng = np.random.default_rng(seed)

    val_pushes = _sample_shoves(99, 16, lo=0.15, hi=0.95)
    at = np.zeros(n_dim, dtype=float)
    m_adam = np.zeros(n_dim, dtype=float)
    v_adam = np.zeros(n_dim, dtype=float)
    sigma = 0.22
    lr = 0.14

    with ProcessPoolExecutor(max_workers=workers) as pool:
        plain_val = list(pool.map(_eval_plain_job, [(str(file_path), group, "winners", sp, w) for sp, w in val_pushes]))
        base_runs = list(
            pool.map(_eval_wbc_job, [(str(file_path), group, base.__dict__, "winners", sp, w) for sp, w in val_pushes])
        )
        best_fit = _fitness(base_runs, plain_val)
        best_cfg = base
        val_sum = arena_bench.summarize_suite(base_runs, plain_val, "winners")
        print(
            f"[wbc-opt | {species}] init val_fit={best_fit:.4f} up={val_sum['up_pct']:.1f}% "
            f"down={val_sum['down_pct']:.1f}% score={val_sum['evolve_score']:.4f} "
            f"merit={val_sum['winners_merit']:.4f} dmg={val_sum['damage']}",
            flush=True,
        )

        for k in range(1, rounds + 1):
            t0 = time.perf_counter()
            pushes = _sample_shoves(1000 + k, each, lo=0.15, hi=0.95)
            plain_tr = list(pool.map(_eval_plain_job, [(str(file_path), group, "winners", sp, w) for sp, w in pushes]))
            eps = rng.normal(size=(pairs, n_dim))
            cfgs = [
                *(momentum_wbc.WBCConfig.from_base_and_delta(base, at + sigma * e).__dict__ for e in eps),
                *(momentum_wbc.WBCConfig.from_base_and_delta(base, at - sigma * e).__dict__ for e in eps),
            ]
            jobs = [(str(file_path), group, c, "winners", sp, w) for c in cfgs for sp, w in pushes]
            raw = list(pool.map(_eval_wbc_job, jobs))
            chunks = [raw[i : i + each] for i in range(0, len(raw), each)]
            fits = np.array([_fitness(ch, plain_tr) for ch in chunks])
            diff = fits[:pairs] - fits[pairs:]
            grad = (diff[:, None] * eps).mean(axis=0) / (2.0 * sigma)

            m_adam = 0.75 * m_adam + 0.25 * grad
            v_adam = 0.92 * v_adam + 0.08 * (grad * grad)
            m_hat = m_adam / (1.0 - 0.75 ** k)
            v_hat = v_adam / (1.0 - 0.92 ** k)
            step_lr = lr * (0.25 + 0.75 * 0.5 * (1.0 + math.cos(math.pi * (k - 1) / max(rounds, 1))))
            at = np.clip(at + step_lr * m_hat / (np.sqrt(v_hat) + 1e-6), -1.8, 1.8)

            cand_cfg = momentum_wbc.WBCConfig.from_base_and_delta(base, at)
            if k % 3 == 0 or k == rounds:
                val_runs = list(
                    pool.map(
                        _eval_wbc_job,
                        [(str(file_path), group, cand_cfg.__dict__, "winners", sp, w) for sp, w in val_pushes],
                    )
                )
                vfit = _fitness(val_runs, plain_val)
                vsum = arena_bench.summarize_suite(val_runs, plain_val, "winners")
                kept = ""
                if vfit > best_fit:
                    best_fit = vfit
                    best_cfg = cand_cfg
                    kept = " [KEPT]"
                print(
                    f"[wbc-opt | {species}] r={k:2d}/{rounds} tr=[{fits.min():.3f},{fits.max():.3f}] "
                    f"val_fit={vfit:.4f} up={vsum['up_pct']:.1f}% down={vsum['down_pct']:.1f}% "
                    f"score={vsum['evolve_score']:.4f} merit={vsum['winners_merit']:.4f} "
                    f"({time.perf_counter()-t0:.1f}s){kept}",
                    flush=True,
                )
            else:
                print(
                    f"[wbc-opt | {species}] r={k:2d}/{rounds} tr=[{fits.min():.3f},{fits.max():.3f}] "
                    f"({time.perf_counter()-t0:.1f}s)",
                    flush=True,
                )

    out_path = CHECKPOINT_DIR / f"{species}_wbc.json"
    best_cfg.to_json(out_path)
    print(f"[wbc-opt | {species}] Saved best WBCConfig -> {out_path}", flush=True)
    return best_cfg


def optimize_arenanet(
    species: str,
    file_path: Path,
    group: int,
    wbc_cfg: momentum_wbc.WBCConfig,
    *,
    rounds: int = 16,
    pairs: int = 10,
    each: int = 8,
    workers: int = 6,
    seed: int = 17,
    use_llvm: bool = True,
) -> Path:
    """Stage 2: Full-network rank-2 LoRA + Head NES optimization of ArenaNet over MomentumWBC."""
    base_w = arena_net.fresh_weights(seed=seed)
    n_dim = arena_net.lora_param_count(arena_net.LORA_RANK)
    rng = np.random.default_rng(seed)
    print(
        f"[net-opt | {species}] ArenaNet full-network LoRA trainable params: {n_dim} "
        f"(vs opponent's 48 frozen-backbone scalars!)",
        flush=True,
    )

    # Warm native LLVM chip once in parent before forking workers
    if use_llvm:
        arena_net.compile_arenanet_native()

    val_pushes = _sample_shoves(99, 16, lo=0.15, hi=0.95)
    theta = np.zeros(n_dim, dtype=float)
    m_adam = np.zeros(n_dim, dtype=float)
    v_adam = np.zeros(n_dim, dtype=float)
    sigma = 0.025
    lr = 0.008
    wd = 0.002

    with ProcessPoolExecutor(max_workers=workers) as pool:
        plain_val = list(pool.map(_eval_plain_job, [(str(file_path), group, "winners", sp, w) for sp, w in val_pushes]))
        w0 = arena_net.unpack_lora_to_weights(base_w, theta)
        base_runs = list(
            pool.map(
                _eval_net_job,
                [(str(file_path), group, wbc_cfg.__dict__, w0, use_llvm, "winners", sp, w) for sp, w in val_pushes],
            )
        )
        best_fit = _fitness(base_runs, plain_val)
        best_theta = theta.copy()
        vsum = arena_bench.summarize_suite(base_runs, plain_val, "winners")
        print(
            f"[net-opt | {species}] init val_fit={best_fit:.4f} up={vsum['up_pct']:.1f}% "
            f"down={vsum['down_pct']:.1f}% score={vsum['evolve_score']:.4f} "
            f"merit={vsum['winners_merit']:.4f}",
            flush=True,
        )

        for k in range(1, rounds + 1):
            t0 = time.perf_counter()
            pushes = _sample_shoves(2000 + k, each, lo=0.15, hi=0.95)
            plain_tr = list(pool.map(_eval_plain_job, [(str(file_path), group, "winners", sp, w) for sp, w in pushes]))
            eps = rng.normal(size=(pairs, n_dim))
            weight_sets = [
                *(arena_net.unpack_lora_to_weights(base_w, theta + sigma * e) for e in eps),
                *(arena_net.unpack_lora_to_weights(base_w, theta - sigma * e) for e in eps),
            ]
            jobs = [
                (str(file_path), group, wbc_cfg.__dict__, ws, use_llvm, "winners", sp, w)
                for ws in weight_sets
                for sp, w in pushes
            ]
            raw = list(pool.map(_eval_net_job, jobs))
            chunks = [raw[i : i + each] for i in range(0, len(raw), each)]
            fits = np.array([_fitness(ch, plain_tr) for ch in chunks])

            # Rank-normalized centered antithetic gradient + elite candidate tracking
            diff = fits[:pairs] - fits[pairs:]
            std = float(np.std(diff)) + 1e-6
            grad = ((diff / std)[:, None] * eps).mean(axis=0)

            m_adam = 0.75 * m_adam + 0.25 * grad
            v_adam = 0.92 * v_adam + 0.08 * (grad * grad)
            m_hat = m_adam / (1.0 - 0.75 ** k)
            v_hat = v_adam / (1.0 - 0.92 ** k)
            step_lr = lr * (0.20 + 0.80 * 0.5 * (1.0 + math.cos(math.pi * (k - 1) / max(rounds, 1))))
            cand_theta = (1.0 - wd) * theta + step_lr * m_hat / (np.sqrt(v_hat) + 1e-6)
            cand_theta = np.clip(cand_theta, -1.0, 1.0)
            # Also track best individual perturbation in this round as an elite candidate
            best_tr_idx = int(np.argmax(fits))
            elite_theta = (
                theta + sigma * eps[best_tr_idx]
                if best_tr_idx < pairs
                else theta - sigma * eps[best_tr_idx - pairs]
            )
            theta = cand_theta

            if k % 2 == 0 or k == rounds:
                for tag_c, th_c in (("nes", theta), ("elite", elite_theta)):
                    w_cand = arena_net.unpack_lora_to_weights(base_w, th_c)
                    val_runs = list(
                        pool.map(
                            _eval_net_job,
                            [(str(file_path), group, wbc_cfg.__dict__, w_cand, use_llvm, "winners", sp, w) for sp, w in val_pushes],
                        )
                    )
                    vfit = _fitness(val_runs, plain_val)
                    vsum = arena_bench.summarize_suite(val_runs, plain_val, "winners")
                    kept = ""
                    if vfit > best_fit:
                        best_fit = vfit
                        best_theta = th_c.copy()
                        theta = th_c.copy()
                        kept = " [KEPT]"
                    print(
                        f"[net-opt | {species}] r={k:2d}/{rounds} ({tag_c:5s}) tr=[{fits.min():.3f},{fits.max():.3f}] "
                        f"val_fit={vfit:.4f} up={vsum['up_pct']:.1f}% down={vsum['down_pct']:.1f}% "
                        f"score={vsum['evolve_score']:.4f} merit={vsum['winners_merit']:.4f} "
                        f"({time.perf_counter()-t0:.1f}s){kept}",
                        flush=True,
                    )
            else:
                print(
                    f"[net-opt | {species}] r={k:2d}/{rounds} tr=[{fits.min():.3f},{fits.max():.3f}] "
                    f"({time.perf_counter()-t0:.1f}s)",
                    flush=True,
                )

    out_path = CHECKPOINT_DIR / f"{species}_arena.npz"
    best_w = arena_net.unpack_lora_to_weights(base_w, best_theta)
    arena_net.ArenaController.save_checkpoint(
        out_path,
        wbc_cfg,
        best_w,
        meta={"species": species, "val_fit": best_fit, "lora_params": n_dim, "rounds": rounds},
    )
    print(f"[net-opt | {species}] Saved best ArenaController checkpoint -> {out_path}", flush=True)
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(prog="creature.arena_train")
    ap.add_argument("species", nargs="+", default=["person"])
    ap.add_argument("--stage", choices=["wbc", "net", "both"], default="both")
    ap.add_argument("--wbc-rounds", type=int, default=12)
    ap.add_argument("--net-rounds", type=int, default=16)
    ap.add_argument("--pairs", type=int, default=8)
    ap.add_argument("--each", type=int, default=8)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--no-llvm", dest="use_llvm", action="store_false", default=True)
    args = ap.parse_args()

    arena_bench.warmup_cache(args.species)
    if args.use_llvm:
        momentum_wbc.compile_wbc_native()
    lut = arena_bench.stock_lookup()

    for sp in args.species:
        _, group, file_path = lut[sp]
        wbc_path = CHECKPOINT_DIR / f"{sp}_wbc.json"
        if args.stage in ("wbc", "both"):
            cfg = optimize_wbc(
                sp,
                file_path,
                group,
                rounds=args.wbc_rounds,
                pairs=args.pairs,
                each=args.each,
                workers=args.workers,
                use_llvm=args.use_llvm,
            )
        else:
            cfg = momentum_wbc.WBCConfig.from_json(wbc_path) if wbc_path.is_file() else momentum_wbc.WBCConfig()
            cfg.use_native_llvm = args.use_llvm
        if args.stage in ("net", "both"):
            optimize_arenanet(
                sp,
                file_path,
                group,
                cfg,
                rounds=args.net_rounds,
                pairs=args.pairs,
                each=args.each,
                workers=args.workers,
                use_llvm=args.use_llvm,
            )


if __name__ == "__main__":
    main()
