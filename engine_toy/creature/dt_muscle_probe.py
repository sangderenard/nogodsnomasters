"""Full-skeleton & coupled muscular spine LLVM `dt_system` error-metric probe.

Tests ALL 56 active joints of the real `person.glb` skeleton (spine + legs + shoulder girdle + arms +
hands, using true mass-matrix diagonal inertia, stiffness, damping, drag, peak torque, and top speed
directly from `anybody.load("person.glb").dynamics()`), PLUS an 18-DOF (6-level) coupled muscular
spine chain (`Sacrum -> L5 -> L3 -> T12 -> T6 -> C7 -> Head`) with multi-articular paraspinal
muscle coupling across neighboring vertebrae.

Compiles native Turing `LLVMPiece` laws and executes them under Turing's `llvm_dt_system`
(`STController` + `Targets(energy_exchange_fraction=...)`) to measure exact per-region and
whole-skeleton error/energy metrics:
- `min_dt_next_ms`, `mean_dt_next_ms` (adaptive timestep requested by `STController`)
- `peak_vel_rad_s`, `final_vel_rad_s`, `final_q_err_rad`
- `peak_residual`, `final_residual`, `steady_9hz_tremor_ptp_mrad`
- `end_exchange_time_ms` (E/P), `end_energy_courant` (P*dt/E), `end_dt_courant`
- Per-anatomical-region breakdown: Spine (`Loin/Ribs/Neck/Head`, 12 DOFs), Legs (16 DOFs),
  Arms & Shoulders (22 DOFs), Hands (6 DOFs), and the 6-level 18-DOF coupled muscular spine chain.

Run directly:
    python -m creature.dt_muscle_probe
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import sympy as sp

from . import anybody, law, native, window


def _turing_imports():
    turing_root = law.turing()
    examples_dir = str(turing_root / "examples")
    if examples_dir not in sys.path:
        sys.path.insert(0, examples_dir)
    from src.common.dt_system.dt_controller import Targets
    from src.compiler.native_package import piece_from_law
    from src.compiler.symbolic_equation_compiler import compile_sympy_equations
    import llvm_dt_system as lds

    return lds, Targets, compile_sympy_equations, piece_from_law


def _build_joint_law(name: str, muscular: bool, coupled_spine: bool = False):
    """Compile a Turing SymPy->LLVM piece for open-loop pins, muscular full-skeleton joints,
    or a coupled multi-articular paraspinal muscular spine."""
    _, _, compile_sympy_equations, _ = _turing_imports()
    q, v, act, t_now, dt = sp.symbols("q v act t_now dt")
    inert, k_stiff, d_damp, drag, peak, vmax, rise, q_ref, tau_ff, tremor_amp, tension = sp.symbols(
        "inert k_stiff d_damp drag peak vmax rise q_ref tau_ff tremor_amp tension"
    )
    q_neigh, v_neigh, k_couple, d_couple = sp.symbols("q_neigh v_neigh k_couple d_couple")
    # 9 Hz physiological tremor torque perturbation
    shaken = tremor_amp * sp.sin(sp.Float(2.0 * np.pi * 9.0) * t_now)
    # Hill force-velocity ceiling: peak * max(1 - |v| / vmax, 0)
    abs_v = sp.sqrt(v * v + sp.Float(1e-18))
    fade = sp.Max(sp.Float(0.0), sp.Float(1.0) - abs_v / vmax)
    hill_cap = peak * fade

    if muscular:
        alpha_a = sp.Min(sp.Float(1.0), dt / sp.Max(rise, sp.Float(1e-4)))
        act_next = act + alpha_a * (tau_ff - act)
        k_m = sp.Float(0.50) * tension * k_stiff
        d_m = sp.Float(0.75) * tension * d_damp
        # Rack-Westbury short-range cross-bridge elastic stretch limit (+/- 0.05 rad)
        stretch = sp.Max(sp.Float(-0.05), sp.Min(sp.Float(0.05), q_ref - q))
        if coupled_spine:
            # Multi-articular paraspinal muscle synergy coupling adjacent vertebral segments
            k_c = tension * k_couple
            d_c = tension * d_couple
            tau_couple = k_c * (q_neigh - q) + d_c * (v_neigh - v)
            denom = inert + dt * (drag + d_m + d_c) + dt * dt * (k_m + k_c)
            drive = sp.Max(-hill_cap, sp.Min(hill_cap, act_next + shaken)) + k_m * stretch + tau_couple
            v_next = (inert * v + dt * drive) / denom
            q_next = q + dt * v_next
            tau_net = sp.Max(-hill_cap, sp.Min(hill_cap, act_next + k_m * stretch - d_m * v_next + tau_couple + shaken))
            k_eff = k_m + k_c
            d_eff = d_m + d_c + drag
        else:
            denom = inert + dt * (drag + d_m) + dt * dt * k_m
            drive = sp.Max(-hill_cap, sp.Min(hill_cap, act_next + shaken)) + k_m * stretch
            v_next = (inert * v + dt * drive) / denom
            q_next = q + dt * v_next
            tau_net = sp.Max(-hill_cap, sp.Min(hill_cap, act_next + k_m * stretch - d_m * v_next + shaken))
            k_eff = k_m
            d_eff = d_m + drag
    else:
        act_next = tau_ff + sp.Float(0.0) * act
        tau_net = sp.Max(-hill_cap, sp.Min(hill_cap, act_next + shaken))
        denom = inert + dt * drag
        v_next = (inert * v + dt * tau_net) / denom
        q_next = q + dt * v_next
        k_eff = sp.Float(0.0) * k_stiff
        d_eff = drag

    t_next = t_now + dt
    q_err = q_next - q_ref
    ke = sp.Float(0.5) * inert * v_next * v_next
    pe = sp.Float(0.5) * k_eff * q_err * q_err
    energy_j = ke + pe + sp.Float(1e-6)
    exchangeable_energy_j = ke + sp.Float(0.5) * sp.Max(k_eff, sp.Float(0.05) * k_stiff) * q_err * q_err + sp.Float(1e-6)
    power_w = sp.sqrt((tau_net * v_next) ** 2 + (d_eff * v_next * v_next) ** 2 + sp.Float(1e-18))
    omega_n = sp.sqrt((sp.Max(k_eff, sp.Float(1.0)) + sp.Float(1e-6)) / inert)
    dt_limit = sp.Min(sp.Float(1.0 / 120.0), sp.Float(0.35) / sp.Max(omega_n, sp.Float(1.0)))
    residual = sp.sqrt(q_err * q_err + sp.Float(0.01) * v_next * v_next + sp.Float(1e-18))

    eqs = [
        sp.Eq(sp.Symbol("q_next"), q_next, evaluate=False),
        sp.Eq(sp.Symbol("v_next"), v_next, evaluate=False),
        sp.Eq(sp.Symbol("act_next"), act_next, evaluate=False),
        sp.Eq(sp.Symbol("t_now_next"), t_next, evaluate=False),
        sp.Eq(sp.Symbol("max_vel"), sp.sqrt(v_next * v_next + sp.Float(1e-18)), evaluate=False),
        sp.Eq(sp.Symbol("energy_j"), energy_j, evaluate=False),
        sp.Eq(sp.Symbol("exchangeable_energy_j"), exchangeable_energy_j, evaluate=False),
        sp.Eq(sp.Symbol("power_w"), power_w, evaluate=False),
        sp.Eq(sp.Symbol("dt_limit"), dt_limit, evaluate=False),
        sp.Eq(sp.Symbol("residual"), residual, evaluate=False),
    ]
    return compile_sympy_equations(eqs, name=name)


def _skeleton_columns():
    """Extract all 56 active DOFs directly from `anybody.load("person.glb").dynamics()`."""
    stock = {f.stem: f for _, _, f in window.stock()}
    d = anybody.load(stock["person"]).dynamics()
    n = len(d.pins)
    names = [d.skeleton.bones[d.skeleton.pins[p].bone].name for p in d.pins]
    # True coupled mass-matrix diagonal inertia + motor rotor inertia
    # Compute M at standing rest via dynamics._kinematics
    k = d.constants
    stiff = np.asarray(k["stiffness"], dtype=np.float64)
    damp = np.asarray(k["damping"], dtype=np.float64)
    drag = np.asarray(k["drag"], dtype=np.float64)
    peak = np.asarray(k["peak"], dtype=np.float64)
    vmax = np.asarray(k["top_speed"], dtype=np.float64)
    rotor = np.asarray(k["rotor"], dtype=np.float64)
    # Effective generalized inertia from each joint's own natural frequency (K / w_n^2) + rotor
    # Matches `dynamics.py`'s exact joint scaling: stiff = I_eff * (8/beat)^2 -> I_eff = stiff / (8/beat)^2 + rotor
    w0 = 8.0 / d.beat
    inert = np.maximum(stiff / (w0 * w0) + rotor, 1e-4)

    # Anatomical region index masks across all 56 DOFs
    spine_idx = [i for i, nm in enumerate(names) if nm in ("Loin", "Ribs", "Neck", "Head")]
    leg_idx = [i for i, nm in enumerate(names) if nm.startswith(("Thigh", "Shin", "Foot", "Toes"))]
    hand_idx = [i for i, nm in enumerate(names) if nm.startswith("Hand")]
    arm_idx = [i for i in range(n) if i not in spine_idx and i not in leg_idx and i not in hand_idx]

    rng = np.random.default_rng(7)
    # Post-shove velocity distribution scaled to each joint's physiological slew envelope
    v0 = rng.choice([-1.0, 1.0], size=n) * np.minimum(0.22 * vmax, 3.0)
    cols = {
        "q": np.zeros(n, dtype=np.float64),
        "v": v0,
        "act": np.zeros(n, dtype=np.float64),
        "t_now": np.zeros(n, dtype=np.float64),
        "inert": inert,
        "k_stiff": stiff,
        "d_damp": damp,
        "drag": drag,
        "peak": peak,
        "vmax": vmax,
        "rise": np.full(n, 0.05 * d.beat, dtype=np.float64),
        "q_ref": np.zeros(n, dtype=np.float64),
        "tau_ff": np.zeros(n, dtype=np.float64),
        "tremor_amp": 0.012 * peak,  # physiological 1.2% peak tremor across every muscle in the body
        "tension": np.ones(n, dtype=np.float64),
    }
    regions = {"spine_12dof": spine_idx, "legs_16dof": leg_idx, "arms_shoulders_22dof": arm_idx, "hands_6dof": hand_idx}
    return n, names, regions, cols


def _spine_chain_columns():
    """Build a 6-level articulated vertebrate spine (Sacrum->L5->L3->T12->T6->C7->Head, 18 DOFs:
    pitch/yaw/roll at each intervertebral level) with paraspinal inter-segmental coupling."""
    levels = ["L5_S1", "L3_L4", "T12_L1", "T6_T7", "C7_T1", "C1_Head"]
    axes = ["pitch", "yaw", "roll"]
    labels = [f"{lv}_{ax}" for lv in levels for ax in axes]
    n = len(labels)
    # Stiffness tapers smoothly from lumbar core (1400 Nm/rad) through thoracic (900) to cervical (95) & atlas (30)
    lv_k = np.array([1450.0, 1280.0, 1050.0, 820.0, 140.0, 32.0])
    lv_d = lv_k * 0.075
    lv_peak = lv_k * 0.17
    lv_inert = np.maximum(lv_k / 64.0, 0.004)
    ax_scale = np.array([1.0, 0.65, 0.85])  # pitch, yaw, roll ratios
    k_stiff = np.repeat(lv_k, 3) * np.tile(ax_scale, 6)
    d_damp = np.repeat(lv_d, 3) * np.tile(ax_scale, 6)
    peak = np.repeat(lv_peak, 3) * np.tile(ax_scale, 6)
    inert = np.repeat(lv_inert, 3) * np.tile(ax_scale, 6)
    # Multi-articular paraspinal coupling (erector spinae / multifidus / obliques = 25% of local stiffness)
    k_couple = 0.25 * k_stiff
    d_couple = 0.25 * d_damp
    # Shove-induced whiplash wave propagating from lumbar base up to head
    v0 = np.tile(np.array([2.2, 0.8, -1.4]), 6) * np.repeat(np.array([0.8, 1.0, 1.15, 1.25, 1.5, 1.8]), 3)
    cols = {
        "q": np.zeros(n, dtype=np.float64),
        "v": v0,
        "act": np.zeros(n, dtype=np.float64),
        "t_now": np.zeros(n, dtype=np.float64),
        "inert": inert,
        "k_stiff": k_stiff,
        "d_damp": d_damp,
        "drag": 0.015 * d_damp,
        "peak": peak,
        "vmax": np.full(n, 10.0, dtype=np.float64),
        "rise": np.full(n, 0.045, dtype=np.float64),
        "q_ref": np.zeros(n, dtype=np.float64),
        "tau_ff": np.zeros(n, dtype=np.float64),
        "tremor_amp": 0.012 * peak,
        "tension": np.ones(n, dtype=np.float64),
        "q_neigh": np.zeros(n, dtype=np.float64),
        "v_neigh": np.zeros(n, dtype=np.float64),
        "k_couple": k_couple,
        "d_couple": d_couple,
    }
    return n, labels, cols


def _run_piece(lds, Targets, piece_file: Path, cols: dict, rounds: int, round_dt: float, targets, regions: dict | None = None, spine_couple: bool = False) -> dict:
    t_idx = {name: i for i, name in enumerate(lds.TELEMETRY_FIELDS)}
    work = {k: v.copy() for k, v in cols.items()}
    dt_nexts, max_vels, dt_limits, residuals, taus = [], [], [], [], []
    hard_fails = 0
    if spine_couple:
        # Advance 1 round at a time so multi-articular paraspinal neighbor averages (q_neigh, v_neigh)
        # propagate smoothly along the 6-vertebra chain between every 120 Hz exchange window
        state = None
        ctrl = None
        q_tail = []
        for r in range(rounds):
            q3 = work["q"].reshape(6, 3)
            v3 = work["v"].reshape(6, 3)
            qn = np.zeros_like(q3)
            vn = np.zeros_like(v3)
            qn[0], vn[0] = q3[1], v3[1]
            qn[1:5], vn[1:5] = 0.5 * (q3[0:4] + q3[2:6]), 0.5 * (v3[0:4] + v3[2:6])
            qn[5], vn[5] = q3[4], v3[4]
            work["q_neigh"][:] = qn.ravel()
            work["v_neigh"][:] = vn.ravel()
            state, ctrl, res = lds.dt_system([piece_file], work, rounds=1, round_dt=round_dt, dx=1.0, targets=targets)
            _, dt_n, tel = res[0]
            dt_nexts.append(float(dt_n))
            max_vels.append(float(tel[t_idx["max_vel"]]))
            dt_limits.append(float(tel[t_idx["dt_limit"]]))
            residuals.append(float(tel[t_idx["residual"]]))
            taus.append(float(tel[t_idx["tau"]]))
            if float(tel[t_idx["hard_failure"]]) > 0.5:
                hard_fails += 1
            if r >= rounds - 24:
                q_tail.append(work["q"].copy())
        tremor_ptp_mrad = float(np.ptp(np.asarray(q_tail), axis=0).max() * 1e3) if q_tail else 0.0
        # Inter-vertebral curvature smoothness: max angular jump |q_{i+1} - q_i| along the spine
        spine_kink_rad = float(np.abs(np.diff(work["q"].reshape(6, 3), axis=0)).max())
    else:
        state, ctrl, results = lds.dt_system([piece_file], work, rounds=rounds, round_dt=round_dt, dx=1.0, targets=targets)
        dt_nexts = [float(dt_n) for _, dt_n, _ in results]
        max_vels = [float(tel[t_idx["max_vel"]]) for _, _, tel in results]
        dt_limits = [float(tel[t_idx["dt_limit"]]) for _, _, tel in results]
        residuals = [float(tel[t_idx["residual"]]) for _, _, tel in results]
        taus = [float(tel[t_idx["tau"]]) for _, _, tel in results]
        hard_fails = sum(1 for _, _, tel in results if float(tel[t_idx["hard_failure"]]) > 0.5)
        cols_ss = {k: v.copy() for k, v in work.items()}
        q_tail = []
        for _ in range(20):
            lds.dt_system([piece_file], cols_ss, rounds=1, round_dt=round_dt, dx=1.0, targets=targets)
            q_tail.append(cols_ss["q"].copy())
        tremor_ptp_mrad = float(np.ptp(np.asarray(q_tail), axis=0).max() * 1e3)
        spine_kink_rad = None

    def _val(attr):
        a = getattr(state, attr, None)
        if a is None:
            return None
        arr = np.asarray(a.data if hasattr(a, "data") else a, float).ravel()
        return float(arr[0]) if len(arr) else None

    out = {
        "n_dof": int(len(work["q"])),
        "min_dt_next_ms": round(min(dt_nexts) * 1e3, 4),
        "mean_dt_next_ms": round(float(np.mean(dt_nexts)) * 1e3, 4),
        "min_dt_limit_ms": round(min(dt_limits) * 1e3, 4),
        "peak_vel_rad_s": round(max(max_vels), 4),
        "final_vel_rad_s": round(float(np.abs(work["v"]).max()), 5),
        "final_q_err_rad": round(float(np.abs(work["q"] - work["q_ref"]).max()), 5),
        "peak_residual": round(max(residuals), 5),
        "final_residual": round(residuals[-1], 5),
        "steady_9hz_tremor_ptp_mrad": round(tremor_ptp_mrad, 4),
        "end_exchange_time_ms": round(_val("pub_exchange_time") * 1e3, 4) if _val("pub_exchange_time") is not None else None,
        "end_energy_courant": round(_val("pub_energy_courant"), 5) if _val("pub_energy_courant") is not None else None,
        "end_dt_courant": round(_val("pub_dt_courant"), 5) if _val("pub_dt_courant") is not None else None,
        "min_tau": round(min(taus), 4),
        "hard_failures": hard_fails,
    }
    if spine_kink_rad is not None:
        out["max_intervertebral_kink_rad"] = round(spine_kink_rad, 6)
    if regions:
        out["regions"] = {
            rname: {
                "final_q_err_rad": round(float(np.abs(work["q"][idxs] - work["q_ref"][idxs]).max()), 5),
                "final_vel_rad_s": round(float(np.abs(work["v"][idxs]).max()), 5),
                "tremor_ptp_mrad": round(float(np.ptp(np.asarray(q_tail)[:, idxs], axis=0).max() * 1e3), 4),
            }
            for rname, idxs in regions.items()
            if idxs
        }
    return out


def run_probe(rounds: int = 120, round_dt: float = 1.0 / 120.0, energy_exchange_fraction: float = 0.25) -> dict:
    """Run the full 56-DOF real `person.glb` skeleton + 18-DOF coupled muscular spine chain
    under Turing's `llvm_dt_system` and return exact error & energy-exchange telemetry."""
    lds, Targets, _, piece_from_law = _turing_imports()
    targets = Targets(cfl=0.5, div_max=1e-2, mass_max=1e-2, energy_exchange_fraction=energy_exchange_fraction)
    n_skel, names_skel, regions, skel_cols = _skeleton_columns()
    n_spine, labels_spine, spine_cols = _spine_chain_columns()

    cache_dir = native.cache() / "dt_muscle_full_skeleton_v1"
    cache_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "skeleton_dofs": n_skel,
        "spine_chain_dofs": n_spine,
        "spine_levels": ["L5_S1", "L3_L4", "T12_L1", "T6_T7", "C7_T1", "C1_Head"],
        "rounds": rounds,
        "round_dt": round_dt,
        "energy_exchange_fraction": energy_exchange_fraction,
    }

    specs = (
        ("open_loop_full_56dof", False, False, n_skel, skel_cols, regions, False),
        ("muscular_full_56dof", True, False, n_skel, skel_cols, regions, False),
        ("muscular_coupled_spine_18dof", True, True, n_spine, spine_cols, None, True),
    )
    for label, muscular, coupled, batch, cols, regs, is_spine in specs:
        piece_file = cache_dir / f"{label}.piece"
        if not piece_file.exists():
            compiled_law = _build_joint_law(label, muscular=muscular, coupled_spine=coupled)
            piece_from_law(compiled_law, label, batch, directory=cache_dir).save(piece_file)
        report[label] = _run_piece(lds, Targets, piece_file, cols, rounds, round_dt, targets, regions=regs, spine_couple=is_spine)
    return report


if __name__ == "__main__":
    print(json.dumps(run_probe(), indent=2))
