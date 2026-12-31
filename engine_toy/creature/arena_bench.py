"""Fair head-to-head Arena Benchmark for creature body-movement solvers.

Runs all competing controllers on the EXACT same unmodified compiled LLVM physics plant
(`live.Herd` / `native.py` / `law.py`), same `anybody.py` `.glb` creatures, same 4-channel
`hurt` pain meter (`impact`, `overextended`, `overexerted`, `jerked`), and exact same unseen
shove test suites from `evolve.py` (24 shoves, seed=7) and `winners.py` (32 shoves, seed=7).

Usage (from engine_toy):
    python -m creature.arena_bench --species person hen dog horse --mode baselines
"""
from __future__ import annotations

import argparse
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Callable

import numpy as np

from . import anybody, evolve, live, nerves, toys, window, winners

ARENA_DIR = Path(__file__).resolve().parent / "arena_results"
WEIGHTS_DIR = Path(__file__).resolve().parent / "weights"

# Exact plant + sensing kernels (invariant physics & observation; zero opponent control laws)
PLANT_PRE_PAIR = ("choose", "feel", "bearing", "see", "footing", "past")
PLANT_POST = ("masses", "drives", "touch", "contact", "settle", "hurt")


def stock_lookup() -> dict[str, tuple[str, int, Path]]:
    return {("house-" if g == 2 else "") + f.stem: (name, g, f) for name, g, f in window.stock()}


def evolve_shoves(seed: int = 7, count: int = 24, skill: str = "balancing") -> list[tuple[float, float]]:
    return evolve.shoves(np.random.default_rng(seed), count, skill)


def winners_shoves(seed: int = 7, count: int = 32, hardest: float = 1.0) -> list[tuple[float, float]]:
    r = np.random.default_rng(seed)
    return [
        (0.1 + (hardest - 0.1) * (k + r.random()) / count, 2.0 * math.pi * (j + r.random()) / count)
        for k, j in zip(range(count), r.permutation(count))
    ]


def tick_with_controller(one: live.Live, controller) -> None:
    """Advance `one` by 1 unmodified physics tick (`dt`) driven by a custom controller.

    Runs the exact same unmodified LLVM plant kernels (`motion`, `choose`, `feel`, `bearing`,
    `see`, `footing`, `past`, `masses`, `drives`, `touch`, `contact`, `settle`, `hurt`) with
    built `stiffness`, `damping`, `peak`, `top_speed`, `lower`, `upper`, `friction` intact.
    Opponent control laws (`share`, `owe`, `Calm`, `Swing`, `Crouch`, `Tranquil`, `Stepping`,
    `poise`, `nerves.Mind`) are NOT executed.
    """
    runs = one.runs
    runs["motion"].run()
    if one.ticks % 2 == 0:
        for k in PLANT_PRE_PAIR:
            runs[k].run()
    runs["masses"].run()
    # Controller sets `one.spans["want"]` (and optionally smooth `target`/`setpoint` for logging)
    # using ONLY physical observations + unmodified `masses` outputs (`jv`, `jw`, `wv`, `ww`, `load`, `matrix`).
    controller.act(one)
    runs["drives"].run()
    runs["touch"].run()
    runs["contact"].run()
    runs["settle"].run()
    runs["hurt"].run()
    one.ticks += 1


def eval_single_shove(
    one: live.Live,
    speed: float,
    way: float,
    suite: str,
    controller=None,
) -> dict:
    """Evaluate one shove on either 'evolve' or 'winners' suite."""
    if suite == "evolve":
        still, after = evolve.STILL, evolve.AFTER
    elif suite == "winners":
        still, after = winners.STILL, winners.AFTER
    else:
        raise ValueError(f"Unknown suite: {suite}")

    step_fn = (lambda: tick_with_controller(one, controller)) if controller is not None else one.tick

    for _ in range(still):
        step_fn()
    one.pain.clear()
    v = speed * (one.tall ** 0.5)
    one.shove(v * math.sin(way), v * math.cos(way))

    down_ticks = 0
    up_ticks = after
    min_being_y = 1.0
    for i in range(after):
        step_fn()
        if not np.isfinite(one.spans["q"]).all():
            return {
                "finite": False,
                "down_frac": 1.0,
                "up_frac": 0.0,
                "damage": np.full(4, 1e6),
                "worst": np.full(4, 1e6),
                "min_being_y": -1.0,
            }
        turn_y = float(one.spans["turn"][4])
        being_y = float(one.spans["being"][4])
        if being_y < min_being_y:
            min_being_y = being_y
        if turn_y < 0.5 or being_y < 0.5:
            down_ticks += 1
        if up_ticks == after and being_y < 0.85:
            up_ticks = i

    p = one.pain
    return {
        "finite": True,
        "down_frac": down_ticks / after,
        "up_frac": up_ticks / after,
        "damage": p.damage.sum(0).copy(),
        "worst": np.sort(p.worst, 0)[-3:].mean(0).copy(),
        "min_being_y": min_being_y,
    }


def make_opponent(herd: live.Herd, spec: str) -> live.Live:
    """Construct an opponent `live.Live` configured per `spec`.

    Supported specs:
      - 'built': default `live.Live` (laws as built, as evaluated by evolve.py / winners.py)
      - 'evolve:<path>': `evolve.wear` loaded from `.npz`
      - 'mind:<path>': `nerves.Mind` loaded from `.npz`
    """
    one = live.Live(herd, herd[0].body)
    if spec == "built":
        return one
    if spec.startswith("evolve:"):
        path = Path(spec.split(":", 1)[1])
        kept = np.load(path)
        by = dict(zip(kept["names"].tolist(), kept["changes"]))
        evolve.wear(one, [by.get(k, 0.0) for k in evolve.names()])
        return one
    if spec.startswith("mind:"):
        path = Path(spec.split(":", 1)[1])
        w = {k: np.array(v, float) for k, v in np.load(path).items()}
        one.mind = nerves.Mind(one, w)
        return one
    raise ValueError(f"Unknown opponent spec: {spec}")


def make_controller(one: live.Live, spec: str):
    """Construct our competing controller if `spec` is one of ours, else None (uses `one.tick()`)."""
    if spec in ("built",) or spec.startswith(("evolve:", "mind:")):
        return None
    if spec.startswith("wbc"):
        from .momentum_wbc import MomentumWBC, WBCConfig

        cfg = WBCConfig()
        if ":" in spec:
            path = Path(spec.split(":", 1)[1])
            cfg = WBCConfig.from_json(path)
        return MomentumWBC(one, cfg)
    if spec.startswith("arena:"):
        from .arena_net import ArenaController

        path = Path(spec.split(":", 1)[1])
        return ArenaController.from_checkpoint(one, path)
    raise ValueError(f"Unknown controller spec: {spec}")


_WORKER_HERDS: dict[tuple[str, int], tuple[live.Herd, live.Live, dict[str, np.ndarray]]] = {}


def _get_worker_herd(file_str: str, group: int) -> tuple[live.Herd, live.Live, dict[str, np.ndarray]]:
    key = (file_str, group)
    if key not in _WORKER_HERDS:
        _WORKER_HERDS.clear()
        body = (toys if group == 2 else anybody).load(file_str)
        herd = live.Herd([body])
        one = herd[0]
        fresh0 = {k: v.copy() for k, v in live.laid(body, herd.extents)[0].items()}
        _WORKER_HERDS[key] = (herd, one, fresh0)
    return _WORKER_HERDS[key]


def reset_live_in_place(one: live.Live, fresh0: dict[str, np.ndarray]) -> None:
    """Reset all plant spans in-place (preserving zero-copy LLVM kernel bindings) in <0.1 ms."""
    for k, v in fresh0.items():
        one.spans[k][:] = v
    one.ticks = 0
    one.shaking = 0.0
    one.pain.clear()


def _worker_eval(args):
    file_str, group, spec, suite, speed, way = args
    herd, one_cached, fresh0 = _get_worker_herd(file_str, group)
    if spec in ("built",) or spec.startswith(("evolve:", "mind:")):
        one = make_opponent(herd, spec)
        ctrl = None
    else:
        reset_live_in_place(one_cached, fresh0)
        one = one_cached
        ctrl = make_controller(one, spec)
    return eval_single_shove(one, speed, way, suite, controller=ctrl)


def summarize_suite(runs: list[dict], plain_runs: list[dict], suite: str) -> dict:
    if any(not r["finite"] for r in runs):
        return {
            "finite": False,
            "score": 10.0,
            "merit": -10.0,
            "down_pct": 100.0,
            "up_pct": 0.0,
            "never_down": 0,
            "damage": [1e6, 1e6, 1e6, 1e6],
            "worst": [1e6, 1e6, 1e6, 1e6],
        }
    dmg = np.mean([r["damage"] for r in runs], axis=0)
    wst = np.mean([r["worst"] for r in runs], axis=0)
    p_dmg = np.mean([r["damage"] for r in plain_runs], axis=0)
    p_wst = np.mean([r["worst"] for r in plain_runs], axis=0)
    down = float(np.mean([r["down_frac"] for r in runs]))
    up = float(np.mean([r["up_frac"] for r in runs]))
    never_down = int(sum(r["up_frac"] >= 1.0 - 1e-9 for r in runs))

    # Exact evolve.score formula
    pain_ratio = 0.5 * (
        float(np.mean(dmg / np.maximum(p_dmg, 1e-6)))
        + float(np.mean(wst / np.maximum(p_wst, 1e-6)))
    )
    evolve_score = pain_ratio + evolve.DOWN["balancing"] * down

    # Exact winners.merit formula (mean over individual shoves vs plain)
    merits = []
    for r, b in zip(runs, plain_runs):
        h0 = np.minimum(r["damage"] / np.maximum(b["damage"], 1e-2), 5.0)
        h1 = np.minimum(r["worst"] / np.maximum(b["worst"], 1e-2), 5.0)
        merits.append(r["up_frac"] - 0.1 * float(0.5 * (np.mean(h0) + np.mean(h1))))
    winners_merit = float(np.mean(merits))

    return {
        "finite": True,
        "suite": suite,
        "count": len(runs),
        "evolve_score": round(evolve_score, 4),
        "winners_merit": round(winners_merit, 4),
        "down_pct": round(100.0 * down, 2),
        "up_pct": round(100.0 * up, 2),
        "never_down": never_down,
        "damage": [round(float(x), 4) for x in dmg],
        "worst": [round(float(x), 4) for x in wst],
    }


def evaluate_spec(
    pool: ProcessPoolExecutor | None,
    file_path: Path,
    group: int,
    spec: str,
    suite: str,
    pushes: list[tuple[float, float]],
) -> list[dict]:
    jobs = [(str(file_path), group, spec, suite, sp, w) for sp, w in pushes]
    if pool is None:
        return [_worker_eval(j) for j in jobs]
    return list(pool.map(_worker_eval, jobs))


def warmup_cache(species_names: list[str]) -> None:
    """Compile/warm the shared LLVM plant kernel cache in a single process before forking workers."""
    lut = stock_lookup()
    t0 = time.perf_counter()
    _, group, file_path = lut[species_names[0]]
    body = (toys if group == 2 else anybody).load(str(file_path))
    herd = live.Herd([body])
    # Touch Calm & Swing chips once so any Turing cache warms too
    one = herd[0]
    one.tick()
    print(f"[arena] Warmed LLVM plant kernels in {time.perf_counter() - t0:.2f}s", flush=True)


def default_opponent_specs(species: str) -> list[tuple[str, str]]:
    specs = [("laws-built", "built")]
    evo_p = WEIGHTS_DIR / "balancing" / f"{species}.npz"
    if evo_p.is_file():
        specs.append((f"evolve-{species}", f"evolve:{evo_p}"))
    nerv_p = WEIGHTS_DIR / "balancing" / f"{species}-nerves.npz"
    if nerv_p.is_file():
        specs.append((f"nerves-{species}", f"mind:{nerv_p}"))
    win_p = WEIGHTS_DIR / "balancing" / f"{species}-winners.npz"
    if win_p.is_file():
        specs.append((f"winners-{species}", f"mind:{win_p}"))
    gen_p = WEIGHTS_DIR / "nerves-general.npz"
    if gen_p.is_file() and not nerv_p.is_file():
        specs.append(("nerves-general", f"mind:{gen_p}"))
    return specs


def main() -> None:
    ap = argparse.ArgumentParser(prog="creature.arena_bench")
    ap.add_argument("--species", nargs="+", default=["person", "hen", "dog", "horse"])
    ap.add_argument("--suites", nargs="+", default=["evolve", "winners"], choices=["evolve", "winners"])
    ap.add_argument("--specs", nargs="*", default=None, help="Optional label=spec pairs (e.g. wbc=wbc)")
    ap.add_argument("--include-opponents", action="store_true", default=True)
    ap.add_argument("--no-opponents", dest="include_opponents", action="store_false")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=ARENA_DIR / "scorecard.json")
    args = ap.parse_args()

    warmup_cache(args.species)
    lut = stock_lookup()
    all_results: dict = {}

    extra_specs: list[tuple[str, str]] = []
    if args.specs:
        for item in args.specs:
            if "=" in item:
                k, v = item.split("=", 1)
                extra_specs.append((k, v))
            else:
                extra_specs.append((item, item))

    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for sp in args.species:
            _, group, file_path = lut[sp]
            all_results[sp] = {}
            specs: list[tuple[str, str]] = []
            if args.include_opponents:
                specs.extend(default_opponent_specs(sp))
            else:
                specs.append(("laws-built", "built"))
            specs.extend(extra_specs)

            for suite in args.suites:
                pushes = evolve_shoves(seed=7) if suite == "evolve" else winners_shoves(seed=7)
                t0 = time.perf_counter()
                plain_runs = evaluate_spec(pool, file_path, group, "built", suite, pushes)
                all_results[sp].setdefault(suite, {})
                all_results[sp][suite]["laws-built"] = summarize_suite(plain_runs, plain_runs, suite)
                print(
                    f"[{sp:6s} | {suite:7s}] {'laws-built':18s} "
                    f"score={all_results[sp][suite]['laws-built']['evolve_score']:.4f} "
                    f"merit={all_results[sp][suite]['laws-built']['winners_merit']:.4f} "
                    f"up={all_results[sp][suite]['laws-built']['up_pct']:5.1f}% "
                    f"down={all_results[sp][suite]['laws-built']['down_pct']:5.1f}% "
                    f"never={all_results[sp][suite]['laws-built']['never_down']:2d}/{len(pushes)} "
                    f"dmg={all_results[sp][suite]['laws-built']['damage']} "
                    f"({time.perf_counter() - t0:.1f}s)",
                    flush=True,
                )
                for label, spec in specs:
                    if label == "laws-built":
                        continue
                    t1 = time.perf_counter()
                    runs = evaluate_spec(pool, file_path, group, spec, suite, pushes)
                    summary = summarize_suite(runs, plain_runs, suite)
                    all_results[sp][suite][label] = summary
                    print(
                        f"[{sp:6s} | {suite:7s}] {label:18s} "
                        f"score={summary['evolve_score']:.4f} "
                        f"merit={summary['winners_merit']:.4f} "
                        f"up={summary['up_pct']:5.1f}% "
                        f"down={summary['down_pct']:5.1f}% "
                        f"never={summary['never_down']:2d}/{len(pushes)} "
                        f"dmg={summary['damage']} "
                        f"({time.perf_counter() - t1:.1f}s)",
                        flush=True,
                    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print(f"[arena] Saved scorecard to {args.out}", flush=True)


if __name__ == "__main__":
    main()
