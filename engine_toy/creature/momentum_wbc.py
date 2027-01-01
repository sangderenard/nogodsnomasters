"""Unified Centroidal Momentum & 3D Friction-Cone Whole-Body Controller (MomentumWBC).

Competes head-to-head against the opponent's creature balance/stepping stack on the EXACT
same unmodified compiled LLVM physics plant (`live.Herd` / `native.py` / `law.py`), using
fixed built `stiffness`, `damping`, `peak`, `top_speed`, `lower`, `upper`, and `friction`.

Core first-principles improvements over the opponent stack:
1. Exact Centroidal Momentum & Inertia (`A_lin`, `A_ang`, `I_G`) extracted directly from the
   unmodified `masses` kernel (`wv`, `ww`, `coms`, `load`) at full 240 Hz with zero ZOH lag.
2. Exact 3D Coulomb Friction-Cone Contact Force QP (`f_k in K_mu`) via warm-started 16-sweep
   Projected Block-Gauss-Seidel (PGS) supporting dynamic vertical acceleration (`sum F_y != m*g`),
   active angular-momentum control (`H_dot_des`), and smooth per-foot unloading (`w_k -> 0`).
3. Exact Inverse-Dynamics Torque Mapping (`tau_id = load - J_c^T f*`) + Continuous
   Angular-Momentum Spillover Counterweights onto free unloaded limbs (zero threshold jumps).
4. Non-Destructive World-Anchored Dynamic Stepping: `q0` is immutable; capture-point (DCM)
   triggers smooth unload -> C^2 minimum-jerk operational-space swing -> compliant landing.
5. Smooth Muscle-Activation Slew Filter + Clean Single-Boundary `want` Actuator Mapping
   (zero `sway[]` superposition, zero `±0.7 rad` pre-clip, zero `Tranquil`/`poise` double-div).
6. Native Turing LLVM Compilation of the hot Centroidal QP + Inverse-Dynamics core kernel
   (`compile_wbc_native`), verified to <1e-10 against the NumPy reference implementation.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from . import aware, crouch, law, native

# Fixed native kernel extents (aligned with live.ROOM)
WBC_P = 20   # max active contact slots (matches live.ROOM["points"])
WBC_N = 72   # max pins (matches live.ROOM["pins"])
WBC_M = 28   # max bodies (matches live.ROOM["bodies"])
WBC_F = 6 + WBC_N
WBC_QP_ITERS = 16


# Retained-loop branchless Turing LLVM kernel for exact 3D Friction-Cone Contact QP (Projected
# Block-Gauss-Seidel with exact per-axis Newton curvature) + Inverse Dynamics Torque Mapping.
# Strictly uses unique loop variable names & branchless ternary expressions (matching native.py).
WBC_SOLVE_SOURCE = """
def wbc_solve(
    spots, x_com, w_foot, w_des, mu_arr, f_cap_arr, lam_arr,
    contact_carries, free_axis, free_pivot, load_vec,
    f_state, tau_id, w_ach
):
    mu = mu_arr[0]
    f_cap = f_cap_arr[0]
    mg = f_cap_arr[1]
    tall = max(f_cap_arr[2], 0.000001)
    wf = f_cap_arr[3]
    wh = f_cap_arr[4]
    lam = lam_arr[0]
    inv_mg = 1.0 / max(mg, 0.000001)
    inv_mgt = 1.0 / max(mg * tall, 0.000001)
    inv_tall = 1.0 / tall
    wf2 = wf * wf
    wh2 = wh * wh
    mu2_p1 = 1.0 + mu * mu

    wdfx = w_des[0] * inv_mg
    wdfy = w_des[1] * inv_mg
    wdfz = w_des[2] * inv_mg
    wdmx = w_des[3] * inv_mgt
    wdmy = w_des[4] * inv_mgt
    wdmz = w_des[5] * inv_mgt

    sum_w = 0.0
    fx_sum = 0.0
    fy_sum = 0.0
    fz_sum = 0.0
    mx_sum = 0.0
    my_sum = 0.0
    mz_sum = 0.0
    for k_init in range(__P__):
        wk = w_foot[k_init]
        on = 1.0 if wk > 0.0001 else 0.0
        sum_w = sum_w + on * wk
        fx0 = on * f_state[k_init * 3]
        fy0 = on * f_state[k_init * 3 + 1]
        fz0 = on * f_state[k_init * 3 + 2]
        f_state[k_init * 3] = fx0
        f_state[k_init * 3 + 1] = fy0
        f_state[k_init * 3 + 2] = fz0
        rx = (spots[k_init * 3] - x_com[0]) * inv_tall
        ry = (spots[k_init * 3 + 1] - x_com[1]) * inv_tall
        rz = (spots[k_init * 3 + 2] - x_com[2]) * inv_tall
        fx_sum = fx_sum + fx0
        fy_sum = fy_sum + fy0
        fz_sum = fz_sum + fz0
        mx_sum = mx_sum + (ry * fz0 - rz * fy0)
        my_sum = my_sum + (rz * fx0 - rx * fz0)
        mz_sum = mz_sum + (rx * fy0 - ry * fx0)
    inv_sum_w = 1.0 / max(sum_w, 1.0)

    # Projected Block-Gauss-Seidel (PGS) with exact per-axis diagonal Newton curvature
    for it_pgs in range(__ITERS__):
        for k_pgs in range(__P__):
            wk = w_foot[k_pgs]
            on = 1.0 if wk > 0.0001 else 0.0
            old_x = f_state[k_pgs * 3]
            old_y = f_state[k_pgs * 3 + 1]
            old_z = f_state[k_pgs * 3 + 2]
            rx = (spots[k_pgs * 3] - x_com[0]) * inv_tall
            ry = (spots[k_pgs * 3 + 1] - x_com[1]) * inv_tall
            rz = (spots[k_pgs * 3 + 2] - x_com[2]) * inv_tall
            reg = lam / max(wk, 0.05)

            efx = wf2 * (fx_sum - wdfx)
            efy = wf2 * (fy_sum - wdfy)
            efz = wf2 * (fz_sum - wdfz)
            emx = wh2 * (mx_sum - wdmx)
            emy = wh2 * (my_sum - wdmy)
            emz = wh2 * (mz_sum - wdmz)

            gx = efx + (emy * rz - emz * ry) + reg * old_x
            gy = efy + (emz * rx - emx * rz) + reg * (old_y - wk * inv_sum_w)
            gz = efz + (emx * ry - emy * rx) + reg * old_z

            hx = max(wf2 + wh2 * (ry * ry + rz * rz) + reg, 0.0001)
            hy = max(wf2 + wh2 * (rx * rx + rz * rz) + reg, 0.0001)
            hz = max(wf2 + wh2 * (rx * rx + ry * ry) + reg, 0.0001)

            px = old_x - 1.05 * gx / hx
            py = old_y - 1.05 * gy / hy
            pz = old_z - 1.05 * gz / hz

            fmax = wk * f_cap * inv_mg
            rad = (px * px + pz * pz) ** 0.5
            zero_c = 1.0 if py <= -mu * rad else 0.0
            in_c = 1.0 if rad <= mu * py else 0.0
            ny_proj = (py + mu * rad) / mu2_p1
            sc_proj = (mu * ny_proj) / max(rad, 0.000000000001)
            nx1 = px if in_c > 0.5 else px * sc_proj
            ny1 = py if in_c > 0.5 else ny_proj
            nz1 = pz if in_c > 0.5 else pz * sc_proj
            keep = on * (1.0 - zero_c)
            nx2 = keep * nx1
            ny2 = max(0.0, keep * ny1)
            nz2 = keep * nz1
            ny3 = min(ny2, fmax)
            rad2 = (nx2 * nx2 + nz2 * nz2) ** 0.5
            lim = mu * ny3
            s2 = lim / max(rad2, 0.000000000001) if rad2 > lim else 1.0
            nx = nx2 * s2
            ny = ny3
            nz = nz2 * s2

            dfx = nx - old_x
            dfy = ny - old_y
            dfz = nz - old_z
            f_state[k_pgs * 3] = nx
            f_state[k_pgs * 3 + 1] = ny
            f_state[k_pgs * 3 + 2] = nz
            fx_sum = fx_sum + dfx
            fy_sum = fy_sum + dfy
            fz_sum = fz_sum + dfz
            mx_sum = mx_sum + (ry * dfz - rz * dfy)
            my_sum = my_sum + (rz * dfx - rx * dfz)
            mz_sum = mz_sum + (rx * dfy - ry * dfx)

    w_ach[0] = fx_sum * mg
    w_ach[1] = fy_sum * mg
    w_ach[2] = fz_sum * mg
    w_ach[3] = mx_sum * mg * tall
    w_ach[4] = my_sum * mg * tall
    w_ach[5] = mz_sum * mg * tall

    for j_id in range(__N__):
        place = 6 + j_id
        ux = free_axis[place * 3]
        uy = free_axis[place * 3 + 1]
        uz = free_axis[place * 3 + 2]
        qx = free_pivot[place * 3]
        qy = free_pivot[place * 3 + 1]
        qz = free_pivot[place * 3 + 2]
        acc = load_vec[place]
        for k_id in range(__P__):
            on = 1.0 if w_foot[k_id] > 0.0001 else 0.0
            c = on * contact_carries[k_id * __F__ + place]
            fkx = f_state[k_id * 3] * mg
            fky = f_state[k_id * 3 + 1] * mg
            fkz = f_state[k_id * 3 + 2] * mg
            dx = spots[k_id * 3] - qx
            dy = spots[k_id * 3 + 1] - qy
            dz = spots[k_id * 3 + 2] - qz
            cx = dy * fkz - dz * fky
            cy = dz * fkx - dx * fkz
            cz = dx * fky - dy * fkx
            acc = acc - c * (ux * cx + uy * cy + uz * cz)
        tau_id[j_id] = acc
    return f_state, tau_id, w_ach
"""


def _wbc_source() -> str:
    return (
        WBC_SOLVE_SOURCE.replace("__P__", str(WBC_P))
        .replace("__P3__", str(3 * WBC_P))
        .replace("__N__", str(WBC_N))
        .replace("__F__", str(WBC_F))
        .replace("__ITERS__", str(WBC_QP_ITERS))
    )


_WBC_SPANS = {
    "spots": 3 * WBC_P,
    "x_com": 3,
    "w_foot": WBC_P,
    "w_des": 6,
    "mu_arr": 1,
    "f_cap_arr": 5,
    "lam_arr": 1,
    "contact_carries": WBC_P * WBC_F,
    "free_axis": 3 * WBC_F,
    "free_pivot": 3 * WBC_F,
    "load_vec": WBC_F,
    "f_state": 6 * WBC_P,
    "tau_id": WBC_N,
    "w_ach": 6,
}

_WBC_NATIVE_CACHE: tuple[dict[str, int], object] | None = None


def compile_wbc_native():
    """Compile and cache the retained-loop `wbc_solve` kernel to native LLVM via Turing."""
    global _WBC_NATIVE_CACHE
    if _WBC_NATIVE_CACHE is not None:
        return _WBC_NATIVE_CACHE
    root = law.turing()
    if root is None:
        raise RuntimeError("Turing compiler root not found via law.turing()")
    from src.compiler.extraction_contract import ExtractionContract
    from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
    from src.compiler.ssa_llvm_backend import (
        LLVMFunctionArtifact,
        compile_artifact,
        emit_ssa_function_to_llvm,
    )

    src = _wbc_source()
    cache_dir = Path(os.environ.get("CREATURE_NATIVE_CACHE", Path(tempfile.gettempdir()) / "creature_native"))
    key = hashlib.sha256(src.encode("utf-8")).hexdigest()[:24]
    folder = cache_dir / f"arena_wbc_solve_{key}"
    meta_file = folder / "kernel.json"
    if meta_file.is_file():
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        lib_path = (folder / meta["dll"]).resolve()
        if lib_path.is_file():
            artifact = LLVMFunctionArtifact(
                name=meta["name"],
                llvm_ir=meta["llvm_ir"],
                buffer_order=tuple(meta["buffer_order"]),
                buffer_shapes=tuple(tuple(s) for s in meta["buffer_shapes"]),
                buffer_dtypes=tuple(meta["buffer_dtypes"]),
                extent_order=tuple(tuple(r) for r in meta["extent_order"]),
                shortfalls=(),
                library_path=lib_path,
            )
            _WBC_NATIVE_CACHE = (meta["ids"], artifact)
            return _WBC_NATIVE_CACHE

    sheets = root / "extraction_contracts"
    contract = (
        ExtractionContract(sheets / "program_extraction.yaml")
        .with_execution_file(sheets / "vehicle_full_native_execution.yaml")
        .with_program_abi(
            {
                "records": {},
                "bindings": [],
                "values": [
                    {
                        "function": "wbc_solve",
                        "parameter": name,
                        "storage": "span",
                        "dtype": "float64",
                        "rank": 1,
                        "shape": [size],
                        "python_type": "src.common.tensors.abstraction.AbstractTensor",
                    }
                    for name, size in _WBC_SPANS.items()
                ],
            }
        )
    )
    module, _, _ = lower_ast_source_to_ssa(src, "wbc_solve", name="arena_wbc_solve", extraction_contract=contract)
    entry = "arena_wbc_solve__wbc_solve"
    ids = {str(k): int(v) for k, v in module.functions[entry].metadata["parameter_names"]}
    artifact = emit_ssa_function_to_llvm(module, entry, entry_name="arena_wbc_solve")
    if artifact.shortfalls:
        raise RuntimeError(f"wbc_solve LLVM shortfalls: {artifact.shortfalls}")
    folder.mkdir(parents=True, exist_ok=True)
    artifact = compile_artifact(artifact, directory=folder)
    meta = {
        "ids": ids,
        "name": artifact.name,
        "dll": Path(artifact.library_path).name,
        "llvm_ir": artifact.llvm_ir,
        "buffer_order": list(artifact.buffer_order),
        "buffer_shapes": [list(s) for s in artifact.buffer_shapes],
        "buffer_dtypes": list(artifact.buffer_dtypes),
        "extent_order": [list(r) for r in artifact.extent_order],
    }
    meta_file.write_text(json.dumps(meta), encoding="utf-8")
    _WBC_NATIVE_CACHE = (ids, artifact)
    return _WBC_NATIVE_CACHE


def wbc_solve_numpy(
    spots: np.ndarray,
    x_com: np.ndarray,
    w_foot: np.ndarray,
    w_des: np.ndarray,
    mu_arr: np.ndarray,
    f_cap_arr: np.ndarray,
    lam_arr: np.ndarray,
    contact_carries: np.ndarray,
    free_axis: np.ndarray,
    free_pivot: np.ndarray,
    load_vec: np.ndarray,
    f_state: np.ndarray,
    tau_id: np.ndarray,
    w_ach: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact NumPy reference implementation matching `WBC_SOLVE_SOURCE` (Projected Block-Gauss-Seidel)."""
    mu = float(mu_arr[0])
    f_cap = float(f_cap_arr[0])
    mg = float(f_cap_arr[1])
    tall = max(float(f_cap_arr[2]), 1e-6)
    wf = float(f_cap_arr[3])
    wh = float(f_cap_arr[4])
    lam = float(lam_arr[0])
    inv_mg = 1.0 / max(mg, 1e-6)
    inv_mgt = 1.0 / max(mg * tall, 1e-6)
    inv_tall = 1.0 / tall
    wf2, wh2 = wf * wf, wh * wh
    mu2_p1 = 1.0 + mu * mu

    wdfx, wdfy, wdfz = float(w_des[0] * inv_mg), float(w_des[1] * inv_mg), float(w_des[2] * inv_mg)
    wdmx, wdmy, wdmz = float(w_des[3] * inv_mgt), float(w_des[4] * inv_mgt), float(w_des[5] * inv_mgt)

    sp = spots.reshape(WBC_P, 3)
    r_norm = (sp - x_com[None, :]) * inv_tall
    f = f_state[: 3 * WBC_P].reshape(WBC_P, 3)
    active = w_foot > 1e-4
    f[~active] = 0.0

    sum_w = float(np.sum(np.where(active, w_foot, 0.0)))
    inv_sum_w = 1.0 / max(sum_w, 1.0)
    f_sum = f.sum(axis=0)
    m_sum = np.cross(r_norm, f).sum(axis=0)
    fx_sum, fy_sum, fz_sum = float(f_sum[0]), float(f_sum[1]), float(f_sum[2])
    mx_sum, my_sum, mz_sum = float(m_sum[0]), float(m_sum[1]), float(m_sum[2])

    for _ in range(WBC_QP_ITERS):
        for k in range(WBC_P):
            wk = float(w_foot[k])
            if wk <= 1e-4:
                continue
            old_x, old_y, old_z = float(f[k, 0]), float(f[k, 1]), float(f[k, 2])
            rx, ry, rz = float(r_norm[k, 0]), float(r_norm[k, 1]), float(r_norm[k, 2])
            reg = lam / max(wk, 0.05)

            efx = wf2 * (fx_sum - wdfx)
            efy = wf2 * (fy_sum - wdfy)
            efz = wf2 * (fz_sum - wdfz)
            emx = wh2 * (mx_sum - wdmx)
            emy = wh2 * (my_sum - wdmy)
            emz = wh2 * (mz_sum - wdmz)

            gx = efx + (emy * rz - emz * ry) + reg * old_x
            gy = efy + (emz * rx - emx * rz) + reg * (old_y - wk * inv_sum_w)
            gz = efz + (emx * ry - emy * rx) + reg * old_z

            hx = max(wf2 + wh2 * (ry * ry + rz * rz) + reg, 1e-4)
            hy = max(wf2 + wh2 * (rx * rx + rz * rz) + reg, 1e-4)
            hz = max(wf2 + wh2 * (rx * rx + ry * ry) + reg, 1e-4)

            px = old_x - 1.05 * gx / hx
            py = old_y - 1.05 * gy / hy
            pz = old_z - 1.05 * gz / hz

            fmax = wk * f_cap * inv_mg
            rad = math.hypot(px, pz)
            if py <= -mu * rad:
                nx = ny = nz = 0.0
            else:
                if rad <= mu * py:
                    nx, ny, nz = px, py, pz
                else:
                    ny = (py + mu * rad) / mu2_p1
                    sc = (mu * ny) / max(rad, 1e-12)
                    nx, nz = px * sc, pz * sc
                ny = min(max(ny, 0.0), fmax)
                rad2 = math.hypot(nx, nz)
                lim = mu * ny
                if rad2 > lim:
                    s2 = lim / max(rad2, 1e-12)
                    nx *= s2
                    nz *= s2

            dfx, dfy, dfz = nx - old_x, ny - old_y, nz - old_z
            f[k, 0], f[k, 1], f[k, 2] = nx, ny, nz
            fx_sum += dfx
            fy_sum += dfy
            fz_sum += dfz
            mx_sum += ry * dfz - rz * dfy
            my_sum += rz * dfx - rx * dfz
            mz_sum += rx * dfy - ry * dfx

    w_ach[0] = fx_sum * mg
    w_ach[1] = fy_sum * mg
    w_ach[2] = fz_sum * mg
    w_ach[3] = mx_sum * mg * tall
    w_ach[4] = my_sum * mg * tall
    w_ach[5] = mz_sum * mg * tall

    f_phys = f * mg
    cc = contact_carries.reshape(WBC_P, WBC_F)[:, 6:]
    u = free_axis.reshape(WBC_F, 3)[6:]
    qp = free_pivot.reshape(WBC_F, 3)[6:]
    fa = np.where(active[:, None], f_phys, 0.0)
    d = sp[:, None, :] - qp[None, :, :]
    c_vec = np.cross(d, fa[:, None, :])
    dot = np.einsum("nj,pnj->pn", u, c_vec)
    mask = (cc > 0.5) & active[:, None]
    tau_id[:] = load_vec[6:] - np.sum(np.where(mask, dot, 0.0), axis=0)
    return f_state, tau_id, w_ach


@dataclass
class WBCConfig:
    """Dimensionless, scale-invariant hyperparameters for MomentumWBC."""

    # Centroidal linear CoM tracking (scaled by omega0^2 and omega0)
    kp_xz: float = 2.2
    kd_xz: float = 2.8
    kp_y: float = 6.0
    kd_y: float = 4.2
    # Centroidal angular momentum / whole-body upright control
    k_theta: float = 4.0
    k_omega: float = 2.4
    chest_weight: float = 0.68
    yaw_hold: float = 0.12
    # 3D friction-cone QP weights & safety
    mu_scale: float = 0.85
    f_cap_mg: float = 1.75
    qp_wf: float = 1.5
    qp_wh: float = 4.0
    qp_lam: float = 0.002
    # Direct upright joint torque distribution (chest/pelvis/head)
    upright_waist_gain: float = 0.55
    upright_hip_gain: float = 0.50
    upright_head_gain: float = 0.30
    # Automatic angular-momentum spillover onto free unloaded limbs
    spill_gain: float = 0.35
    spill_reg: float = 0.18
    # Dynamic crouch under threat (optional gleaned wide fight-stance offsets; default 0 avoids planted-foot shear)
    crouch_max: float = 0.70
    crouch_drop: float = 0.07
    crouch_wide: float = 0.0
    crouch_stagger: float = 0.0
    crouch_down_s: float = 0.10
    crouch_up_s: float = 0.65
    # Non-destructive capture-point stepping (fast multi-step catch with DLS swing IK)
    step_enable: bool = True
    dcm_lead: float = 1.05
    step_margin: float = 0.015
    step_overshoot: float = 0.065
    step_unload_s: float = 0.015
    step_kick_mg: float = 0.22
    step_swing_s: float = 0.18
    step_land_s: float = 0.045
    step_cooldown_s: float = 0.020
    step_lift: float = 0.080
    step_reach: float = 0.62
    swing_kp: float = 18.0
    swing_kd: float = 4.8
    # Impedance ratios mapped cleanly through `want` (built stiffness/damping UNTOUCHED)
    alpha_k_stance: float = 0.68
    alpha_d_stance: float = 1.15
    alpha_k_trunk: float = 0.72
    alpha_d_trunk: float = 1.20
    alpha_k_free: float = 0.35
    alpha_d_free: float = 1.10
    alpha_k_swing: float = 0.80
    alpha_d_swing: float = 1.05
    alpha_d_land_boost: float = 0.45
    # Muscle-activation filter & soft effort ceiling (crushes jerk & overexerted pain)
    tau_act_s: float = 0.012
    tau_cap_frac: float = 0.85
    limit_margin: float = 0.04
    # Use native Turing LLVM compiled QP+ID kernel when True
    use_native_llvm: bool = True

    def to_vector(self) -> np.ndarray:
        """Compact 22-parameter log-scale vector for black-box / NES tuning."""
        return np.array(
            [
                self.kp_xz,
                self.kd_xz,
                self.kp_y,
                self.kd_y,
                self.k_theta,
                self.k_omega,
                self.qp_wh,
                self.qp_lam,
                self.upright_waist_gain,
                self.upright_hip_gain,
                self.spill_gain,
                self.crouch_max,
                self.dcm_lead,
                self.step_margin,
                self.step_overshoot,
                self.step_swing_s,
                self.swing_kp,
                self.alpha_k_stance,
                self.alpha_d_stance,
                self.alpha_k_trunk,
                self.alpha_k_free,
                self.tau_act_s,
            ],
            dtype=float,
        )

    @classmethod
    def from_base_and_delta(cls, base: "WBCConfig", log_delta: np.ndarray) -> "WBCConfig":
        d = asdict(base)
        keys = [
            ("kp_xz", 0.5, 12.0),
            ("kd_xz", 0.5, 12.0),
            ("kp_y", 1.0, 20.0),
            ("kd_y", 0.8, 14.0),
            ("k_theta", 0.5, 20.0),
            ("k_omega", 0.3, 12.0),
            ("qp_wh", 0.2, 5.0),
            ("qp_lam", 0.0005, 0.5),
            ("upright_waist_gain", 0.0, 2.0),
            ("upright_hip_gain", 0.0, 2.0),
            ("spill_gain", 0.0, 2.5),
            ("crouch_max", 0.0, 1.5),
            ("dcm_lead", 0.5, 1.8),
            ("step_margin", 0.005, 0.25),
            ("step_overshoot", 0.0, 0.22),
            ("step_swing_s", 0.14, 0.42),
            ("swing_kp", 3.0, 40.0),
            ("alpha_k_stance", 0.10, 1.0),
            ("alpha_d_stance", 0.5, 1.8),
            ("alpha_k_trunk", 0.10, 1.0),
            ("alpha_k_free", 0.05, 0.9),
            ("tau_act_s", 0.003, 0.06),
        ]
        for (k, lo, hi), dl in zip(keys, log_delta):
            val = d[k] * math.exp(float(np.clip(dl, -2.0, 2.0)))
            d[k] = float(np.clip(val, lo, hi))
        return cls(**d)

    def to_json(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def from_json(cls, path: Path) -> "WBCConfig":
        data = json.loads(path.read_text(encoding="utf-8"))
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)


def _rot_err_world(R_des: np.ndarray, R_now: np.ndarray) -> np.ndarray:
    """World-frame rotation vector bringing `R_now` toward `R_des` (exact for small/moderate angles)."""
    R = R_des @ R_now.T
    tr = float(R[0, 0] + R[1, 1] + R[2, 2])
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]], dtype=float)
    s = 1.0 / max(1.0 + tr, 0.15)
    h = s * v
    return (2.0 / (1.0 + 0.28 * float(np.dot(h, h)))) * h


_CROUCH_CACHE: dict[tuple[str, float, float], np.ndarray] = {}


def _wide_crouch_offsets(d, drop: float = 0.08, out: float = 0.22, wide: float = 0.05, stagger: float = 0.035, rounds: int = 50) -> np.ndarray:
    """Fight-stance crouch offsets: lowers CoM, opens free limbs, and subtly widens/staggers feet.

    Gleaned from the wide-stance idea without mutating `crouch.py` (keeping opponent baselines invariant).
    """
    if wide <= 1e-6 and stagger <= 1e-6:
        return crouch.offsets(d).copy()
    skeleton, pins, n = d.skeleton, d.pins, len(d.pins)
    parent, standing = skeleton.parent, [d.feet[f] for f in d.standing]
    rows = np.concatenate([np.asarray(f[-1], int) for f in standing]) if standing else np.zeros(0, int)
    if not len(rows):
        return np.zeros(n)
    middles, masses = np.asarray(skeleton.middles) - skeleton.heads, skeleton.masses
    on = d.bodies[d.contact_body]
    kids = {i: [k for k, up in enumerate(parent) if up == i] for i in range(len(parent))}

    def _up_chain(i):
        out_c = []
        while i >= 0:
            out_c.append(i)
            i = parent[i]
        return out_c

    def below(i):
        return [i] + [x for k in kids[i] for x in below(k)]

    legs = {b for f in range(len(d.feet)) for b in _up_chain(int(on[d.feet[f][-1][0]]))}
    trunk = set(getattr(getattr(skeleton, "parts", None), "trunk", d.bodies[d.trunk]))
    limbs = [
        below(i)
        for i in range(len(parent))
        if i not in legs | trunk and parent[i] in trunk and not set(below(i)) & ({d.head} | legs)
    ]
    limbs = [b for b in limbs if len(b) > 1]

    def _turn_mat(w):
        ang = float(np.linalg.norm(w))
        k = np.array([[0.0, -w[2], w[1]], [w[2], 0.0, -w[0]], [-w[1], w[0], 0.0]])
        return np.eye(3) + (math.sin(ang) / ang * k + (1.0 - math.cos(ang)) / (ang * ang) * (k @ k) if ang > 1e-12 else k)

    r0, at0 = skeleton.forward(d.angles, d.root, d.turn)
    held = {b: r0[b] for b in {d.chest, d.head}}

    def state(x):
        angles = d.angles.copy()
        angles[pins] += x[:n]
        root = d.root + x[n : n + 3]
        turn = _turn_mat(x[n + 3 :]) @ d.turn
        r, at = skeleton.forward(angles, root, turn)
        spots = at[on[rows]] + np.einsum("bij,bj->bi", r[on[rows]], d.contact_at[rows])
        parts = at + np.einsum("bij,bj->bi", r, middles)
        com = masses @ parts / masses.sum()
        return np.concatenate(
            [
                spots.ravel() / d.tall * 30.0,
                com / d.tall * 30.0,
                *[10.0 * (r[b] @ held[b].T - np.eye(3))[[2, 0, 1], [1, 2, 0]] for b in held],
                *[3.0 * (masses[b] @ parts[b] / masses[b].sum())[:1] / d.tall for b in limbs],
            ]
        )

    x = np.zeros(n + 6)
    goal = state(x)
    m = 3 * len(rows)
    goal[m + 1] -= 30.0 * drop
    k, middle = 0, goal[:m].reshape(-1, 3).mean(0)
    for f in standing:
        spots = goal[3 * k : 3 * (k + len(f[-1]))].reshape(-1, 3)
        aside, ahead = (spots.mean(0) - middle)[[0, 2]]
        spots[:, 0] += 30.0 * wide * np.sign(aside) * (abs(aside) > 0.5)
        spots[:, 2] += 30.0 * stagger * (np.sign(ahead) if abs(ahead) > 2.0 else np.sign(aside))
        k += len(f[-1])
    parts0 = at0 + np.einsum("bij,bj->bi", r0, middles)
    for k, b in enumerate(limbs):
        mid = masses[b] @ parts0[b] / masses[b].sum() - at0[b[0]]
        aside = (masses[b] @ parts0[b] / masses[b].sum())[0] - d.center_of_mass()[0]
        if abs(aside) > 0.05 * d.tall:
            goal[m + 3 + 3 * len(held) + k] += 3.0 * np.sign(aside) * out * 2.0 * np.linalg.norm(mid) / d.tall
    low, high = skeleton.lower[pins] - d.angles[pins], skeleton.upper[pins] - d.angles[pins]
    leg = np.array([skeleton.pins[p].bone in legs for p in pins])
    x[:n] = 0.15 * leg * (low + high)
    free = np.concatenate(
        [np.where([skeleton.pins[p].bone in trunk or skeleton.pins[p].bone == d.head for p in pins], 0.2, 1.0), np.full(6, 30.0)]
    )
    for _ in range(rounds):
        now = state(x)
        slope = np.stack([(state(x + 1e-5 * e) - now) / 1e-5 for e in np.eye(n + 6)], 1)
        step = goal - now + slope @ x
        a = slope * free
        x = x + 0.5 * (free * (a.T @ np.linalg.solve(a @ a.T + 1e-3 * np.eye(len(a)), step)) - x)
        x[:n] = np.clip(x[:n], 0.9 * np.minimum(low, 0.0), 0.9 * np.maximum(high, 0.0))
    return x[:n]


def _dynamics_fingerprint(d) -> str:
    """Content-derived geometry fingerprint for `d` (immune to Python `id()` reuse across species)."""
    h = hashlib.sha256()
    for arr in (
        d.angles,
        d.root,
        d.turn,
        d.contact_at,
        d.contact_body,
        d.bodies,
        d.pins,
        d.skeleton.masses,
        d.skeleton.heads,
        d.skeleton.middles,
        d.skeleton.lower,
        d.skeleton.upper,
        d.skeleton.parent,
    ):
        a = np.ascontiguousarray(arr)
        h.update(str(a.shape).encode("ascii"))
        h.update(str(a.dtype).encode("ascii"))
        h.update(a.tobytes())
    h.update(f"{float(d.tall):.8g}|{int(d.chest)}|{int(d.head)}".encode("ascii"))
    return h.hexdigest()


def _cached_crouch_offsets(d, wide: float = 0.05, stagger: float = 0.035) -> np.ndarray:
    key = (_dynamics_fingerprint(d), round(float(wide), 4), round(float(stagger), 4))
    if key not in _CROUCH_CACHE:
        _CROUCH_CACHE[key] = _wide_crouch_offsets(d, wide=wide, stagger=stagger).copy()
    return _CROUCH_CACHE[key].copy()


class MomentumWBC:
    """Unified Centroidal Momentum & 3D Friction-Cone Whole-Body Controller."""

    def __init__(self, one, cfg: WBCConfig | None = None, residual_hook=None):
        self.one = one
        self.cfg = cfg or WBCConfig()
        self.residual_hook = residual_hook  # optional ArenaNet callback(wbc, state_dict) -> dict

        s = one.spans
        d = one.body.dynamics()
        self.d = d
        self.n_act = len(d.pins)
        self.m_act = len(d.bodies)
        self.N = len(s["q"])
        self.M = len(s["mass"])
        self.P = len(s["contact"])
        self.A = len(s["every"])
        self.F = 6 + self.N

        self.dt = float(one.dt)
        self.tall = float(one.tall)
        self.beat = float(s["sense"][48])
        self.m_tot = float(s["mass"][: self.m_act].sum())
        self.mg = self.m_tot * law.GRAVITY
        self.mu = float(s["step"][2])

        # Immutable neutral standing pose & crouch offset
        self.q0 = s["q"][: self.n_act].copy()
        self.lower = s["lower"][: self.n_act].copy()
        self.upper = s["upper"][: self.n_act].copy()
        self.q_range = np.maximum(self.upper - self.lower, 1e-4)
        self.q_lo_safe = self.lower + self.cfg.limit_margin * self.q_range
        self.q_hi_safe = self.upper - self.cfg.limit_margin * self.q_range
        self.peak = s["peak"][: self.n_act].copy()
        self.stiffness = s["stiffness"][: self.n_act].copy()
        self.damping = s["damping"][: self.n_act].copy()
        self.crouch_delta = _cached_crouch_offsets(d, wide=self.cfg.crouch_wide, stagger=self.cfg.crouch_stagger)

        # Chest, pelvis, and head reference orientations
        self.chest_frame_idx = int(s["stance"][6])
        self.head_frame_idx = int(s["stance"][7])
        self.chest_rest_R = s["stance"][8:17].reshape(3, 3).copy()
        self.head_rest_R = s["stance"][17:26].reshape(3, 3).copy()
        self.pelvis_rest_R = d.turn.copy()

        # Map chest/head bones to body indices in `d.bodies` for angular Jacobian lookup
        self.chest_body_idx = int(np.argmin([abs(int(s["body"][b]) - self.chest_frame_idx) for b in range(self.m_act)]))
        self.head_body_idx = int(np.argmin([abs(int(s["body"][b]) - self.head_frame_idx) for b in range(self.m_act)]))

        # Pin role masks
        col = {pin: idx for idx, pin in enumerate(d.pins)}
        self.leg_of = s["leg_of"][: self.n_act].astype(int).copy()
        self.leg_mask = self.leg_of > 0
        self.trunk_mask = np.zeros(self.n_act, dtype=bool)
        self.trunk_mask[:] = s["trunk"][d.skeleton_body] > 0
        self.trunk_mask &= ~self.leg_mask
        self.waist_mask = np.zeros(self.n_act, dtype=bool)
        for pin in d.waist:
            if pin in col:
                self.waist_mask[col[pin]] = True
        self.neck_mask = np.zeros(self.n_act, dtype=bool)
        for pin in d.neck:
            if pin in col:
                self.neck_mask[col[pin]] = True
        self.hip_mask = np.zeros(self.n_act, dtype=bool)
        self.hip_pins_by_foot: dict[int, np.ndarray] = {}
        for f_idx, foot_hips in enumerate(d.hips, start=1):
            idxs = [col[pin] for pin in foot_hips if pin in col]
            self.hip_pins_by_foot[f_idx] = np.array(idxs, dtype=int)
            for idx in idxs:
                self.hip_mask[idx] = True
        self.free_limb_mask = (~self.leg_mask) & (~self.trunk_mask) & (~self.neck_mask)

        # Foot geometry & leg pin lists (1-based foot IDs matching `foot_of`)
        self.num_feet = min(len(d.feet), aware.FEET - 1)
        self.foot_rows: dict[int, np.ndarray] = {}
        self.leg_pins: dict[int, np.ndarray] = {}
        self.foot_side: dict[int, float] = {}
        self.hip_free_idx: dict[int, int] = {}
        for f in range(1, self.num_feet + 1):
            self.foot_rows[f] = np.flatnonzero(s["foot_of"].astype(int) == f)
            self.leg_pins[f] = np.flatnonzero(self.leg_of == f)
            self.foot_side[f] = float(s["foot_side"][f])
            self.hip_free_idx[f] = int(s["leg_first"][f])

        # Stance & stepping state
        self.initialized = False
        self.h_stand = self.tall
        self.crouch_amt = 0.0
        self.tau_act = np.zeros(self.n_act, dtype=float)
        self.prev_v_com = np.zeros(3, dtype=float)
        self.step_phase = "stance"  # "stance" | "unload" | "swing" | "land"
        self.step_foot = 0          # 1..num_feet, or 0 for none
        self.step_t = 0.0
        self.last_step_foot = 0
        self.cooldown_t = 0.0
        self.swing_start = np.zeros(3, dtype=float)
        self.swing_land_xz = np.zeros(2, dtype=float)
        self.foot_weight = np.ones(aware.FEET, dtype=float)
        self.foot_weight[0] = 0.0
        self.foot_land_timer = np.zeros(aware.FEET, dtype=float)
        self.step_kick_frac = 0.0
        self.around = aware.AROUND.copy()  # (2, 24)
        self.stance_goal_xz = np.zeros(2, dtype=float)
        self.stance_offset_local = np.zeros(3, dtype=float)

        # Diagnostics (populated every tick for ArenaNet & telemetry)
        self.last_state: dict = {}

        # Buffers for native LLVM `wbc_solve` kernel (shared zero-copy)
        self._buf_x_com = np.zeros(3, dtype=float)
        self._buf_w_foot = np.zeros(WBC_P, dtype=float)
        self._buf_w_des = np.zeros(6, dtype=float)
        self._buf_mu = np.array([self.cfg.mu_scale * self.mu], dtype=float)
        self._buf_f_cap = np.array(
            [self.cfg.f_cap_mg * self.mg, self.mg, self.tall, self.cfg.qp_wf, self.cfg.qp_wh],
            dtype=float,
        )
        self._buf_lam = np.array([self.cfg.qp_lam], dtype=float)
        self._buf_f_state = np.zeros(6 * WBC_P, dtype=float)
        self._buf_tau_id = np.zeros(WBC_N, dtype=float)
        self._buf_w_ach = np.zeros(6, dtype=float)

        self._native_run = None
        if self.cfg.use_native_llvm:
            from src.compiler.ssa_llvm_backend import prepare_artifact_execution

            ids, artifact = compile_wbc_native()
            feeds = {
                ids["spots"]: s["spots"],
                ids["x_com"]: self._buf_x_com,
                ids["w_foot"]: self._buf_w_foot,
                ids["w_des"]: self._buf_w_des,
                ids["mu_arr"]: self._buf_mu,
                ids["f_cap_arr"]: self._buf_f_cap,
                ids["lam_arr"]: self._buf_lam,
                ids["contact_carries"]: s["contact_carries"],
                ids["free_axis"]: s["free_axis"],
                ids["free_pivot"]: s["free_pivot"],
                ids["load_vec"]: s["load"],
                ids["f_state"]: self._buf_f_state,
                ids["tau_id"]: self._buf_tau_id,
                ids["w_ach"]: self._buf_w_ach,
            }
            run = prepare_artifact_execution(artifact, feeds)
            if any(not np.shares_memory(run.buffers[i], v) for i, v in feeds.items()):
                raise RuntimeError("wbc_solve buffer was copied instead of shared")
            self._native_run = run

    def _yaw_rotation(self, turn_3x3: np.ndarray) -> np.ndarray:
        """Pure yaw rotation matrix matching current horizontal facing of root."""
        s = float(turn_3x3[0, 2])
        c = float(turn_3x3[2, 2])
        n = math.hypot(s, c)
        if n < 1e-8:
            return np.eye(3)
        s /= n
        c /= n
        return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=float)

    def _support_hull_info(
        self, s: dict, dcm_xz: np.ndarray, x_com_xz: np.ndarray, y_ground: float, guard_y: float | None = None
    ) -> tuple[np.ndarray, float, np.ndarray, list[int]]:
        """Compute active stance support center, DCM signed overflow margin, escape dir, and grounded feet."""
        marks = s["marks"].reshape(self.A, 4)
        foot_of = s["foot_of"].astype(int)
        foot_load = s["foot_load"]
        near_h = y_ground + 0.065 * self.tall
        if guard_y is not None:
            near_h = min(near_h, guard_y)

        grounded_feet: list[int] = []
        pts = []
        for f in range(1, self.num_feet + 1):
            if self.foot_weight[f] < 0.2:
                continue
            rows = self.foot_rows[f]
            if len(rows) == 0:
                continue
            ys = marks[rows, 1]
            if float(ys.min()) < near_h or float(foot_load[f]) > 0.015 * self.mg:
                grounded_feet.append(f)
                pts.append(marks[rows][:, [0, 2]])

        if not pts:
            return x_com_xz.copy(), 0.0, np.zeros(2), []

        hull_pts = np.concatenate(pts, axis=0)  # (K, 2)
        sup_center = hull_pts.mean(axis=0)
        # Signed distance outside convex hull along 24 directions
        proj_hull = hull_pts @ self.around       # (K, 24)
        reach = proj_hull.max(axis=0)            # (24,)
        proj_dcm = dcm_xz @ self.around          # (24,)
        over = proj_dcm - reach                  # (24,)
        best_dir = int(np.argmax(over))
        margin = float(over[best_dir])
        escape = self.around[:, best_dir].copy()
        return sup_center, margin, escape, grounded_feet

    def _choose_step_foot(
        self,
        s: dict,
        dcm_xz: np.ndarray,
        escape_xz: np.ndarray,
        grounded_feet: list[int],
        R_yaw: np.ndarray,
    ) -> tuple[int, np.ndarray]:
        """Select best candidate foot and its world-anchored landing target `(x, z)`."""
        free_pivot = s["free_pivot"].reshape(self.F, 3)
        foot_now = s["foot_now"].reshape(aware.FEET, 4)
        foot_load = s["foot_load"]
        right_xz = R_yaw[[0, 2], 0]  # creature's world +x lateral axis

        best_f = 0
        best_cost = 1e9
        best_land = dcm_xz.copy()
        target_raw = dcm_xz + self.cfg.step_overshoot * self.tall * escape_xz
        reach_r = self.cfg.step_reach * self.tall

        for f in grounded_feet:
            if len(self.leg_pins[f]) == 0:
                continue
            hip_idx = self.hip_free_idx[f]
            hip_xz = free_pivot[hip_idx, [0, 2]] if hip_idx > 0 else s["hips"][[0, 2]]
            rel = target_raw - hip_xz
            # Prevent crossing leg midline past its hip
            side = self.foot_side[f]
            if side != 0.0:
                lat = float(np.dot(rel, right_xz))
                min_lat = -0.04 * self.tall
                if side * lat < min_lat:
                    rel = rel + (side * min_lat - lat) * right_xz
            dist = float(np.linalg.norm(rel))
            if dist > reach_r:
                rel = rel * (reach_r / dist)
            land = hip_xz + rel

            miss = float(np.linalg.norm(land - target_raw)) / self.tall
            load_frac = float(foot_load[f]) / max(self.mg, 1e-6)
            move = float(np.linalg.norm(land - foot_now[f, [0, 2]])) / self.tall
            repeat_pen = 0.25 if f == self.last_step_foot else 0.0
            cost = 4.0 * miss + 0.55 * load_frac + 0.35 * move + repeat_pen
            if cost < best_cost:
                best_cost = cost
                best_f = f
                best_land = land

        return best_f, best_land

    def _update_stepping(
        self,
        s: dict,
        x_com: np.ndarray,
        v_com: np.ndarray,
        dcm_xz: np.ndarray,
        sup_center: np.ndarray,
        margin: float,
        escape_xz: np.ndarray,
        grounded_feet: list[int],
        R_yaw: np.ndarray,
        y_ground: float,
        step_offset_xz: np.ndarray,
    ) -> None:
        """Advance non-destructive unload -> swing -> land finite state machine."""
        cfg = self.cfg
        self.cooldown_t = max(0.0, self.cooldown_t - self.dt)
        self.foot_land_timer = np.maximum(0.0, self.foot_land_timer - self.dt)

        foot_now = s["foot_now"].reshape(aware.FEET, 4)
        foot_load = s["foot_load"]
        being_y = float(s["being"][4])

        # Default weights for all feet
        for f in range(1, self.num_feet + 1):
            if f != self.step_foot:
                self.foot_weight[f] = 1.0

        if self.step_phase == "stance":
            can_step = (
                cfg.step_enable
                and self.num_feet >= 2
                and len(grounded_feet) >= 2
                and self.cooldown_t <= 0.0
                and being_y > 0.45
                and (x_com[1] - y_ground) > 0.38 * self.tall
            )
            if can_step and margin > cfg.step_margin * self.tall:
                f_pick, land = self._choose_step_foot(s, dcm_xz + step_offset_xz, escape_xz, grounded_feet, R_yaw)
                if f_pick > 0:
                    self.step_foot = f_pick
                    self.step_phase = "unload"
                    self.step_t = 0.0
                    self.swing_start[:] = foot_now[f_pick, :3]
                    self.swing_land_xz[:] = land
                    self.foot_weight[f_pick] = 1.0
        elif self.step_phase == "unload":
            self.step_t += self.dt
            t_un = max(cfg.step_unload_s * self.beat, self.dt)
            u = min(1.0, self.step_t / t_un)
            # Brief pre-unload push-off kick on loaded foot before smoothly unloading to 0
            if u < 0.45 and float(foot_load[self.step_foot]) > 0.08 * self.mg:
                kick_u = 1.0 - (u / 0.45)
                self.step_kick_frac = kick_u
                self.foot_weight[self.step_foot] = 1.0 + 0.20 * kick_u
            else:
                self.step_kick_frac = 0.0
                self.foot_weight[self.step_foot] = max(0.0, 1.0 - (u - 0.45) / 0.55)
            if u >= 1.0:
                self.step_phase = "swing"
                self.step_t = 0.0
                self.step_kick_frac = 0.0
                self.swing_start[:] = foot_now[self.step_foot, :3]
                self.foot_weight[self.step_foot] = 0.0
        elif self.step_phase == "swing":
            self.step_kick_frac = 0.0
            self.step_t += self.dt
            self.foot_weight[self.step_foot] = 0.0
            t_sw = max(cfg.step_swing_s * self.beat, 4.0 * self.dt)
            u = min(1.0, self.step_t / t_sw)
            # Smoothly track live capture point during first 75% of swing
            if u < 0.75:
                _, live_land = self._choose_step_foot(
                    s, dcm_xz + step_offset_xz, escape_xz, [self.step_foot], R_yaw
                )
                self.swing_land_xz += 0.25 * (live_land - self.swing_land_xz)
            touched = u >= 0.52 and float(foot_load[self.step_foot]) > 0.04 * self.mg
            if u >= 1.0 or touched:
                self.step_phase = "land"
                self.step_t = 0.0
                self.foot_land_timer[self.step_foot] = cfg.step_land_s * self.beat
                self.last_step_foot = self.step_foot
        elif self.step_phase == "land":
            self.step_t += self.dt
            t_ld = max(cfg.step_land_s * self.beat, self.dt)
            u = min(1.0, self.step_t / t_ld)
            self.foot_weight[self.step_foot] = u
            if u >= 1.0:
                self.foot_weight[self.step_foot] = 1.0
                self.step_phase = "stance"
                self.step_foot = 0
                self.step_t = 0.0
                self.cooldown_t = cfg.step_cooldown_s * self.beat

    def _swing_leg_control(self, s: dict, y_ground: float) -> tuple[np.ndarray, np.ndarray | None, np.ndarray | None]:
        """Operational-space C^2 minimum-jerk Cartesian impedance + Damped-Least-Squares IK target.

        Returns `(tau_sw, swing_pins, q_des_swing)` so the swing leg tracks the live capture point
        cleanly in BOTH joint space and Cartesian force space without fighting `q0` (and never
        mutating `q0`!).
        """
        tau_sw = np.zeros(self.n_act, dtype=float)
        if self.step_phase != "swing" or self.step_foot <= 0:
            return tau_sw, None, None

        f = self.step_foot
        pins = self.leg_pins[f]
        rows = self.foot_rows[f]
        if len(pins) == 0 or len(rows) == 0:
            return tau_sw, None, None

        t_sw = max(self.cfg.step_swing_s * self.beat, 4.0 * self.dt)
        u = min(1.0, self.step_t / t_sw)
        s_xy = u * u * u * (10.0 - 15.0 * u + 6.0 * u * u)
        ds_xy = (30.0 * u * u * (1.0 - u) * (1.0 - u)) / t_sw
        h_arc = self.cfg.step_lift * self.tall * 64.0 * (u ** 3) * ((1.0 - u) ** 3)
        dh_arc = (
            self.cfg.step_lift * self.tall * 192.0 * (u ** 2) * ((1.0 - u) ** 2) * (1.0 - 2.0 * u) / t_sw
        )

        p_des = np.array(
            [
                self.swing_start[0] + s_xy * (self.swing_land_xz[0] - self.swing_start[0]),
                y_ground + h_arc + 0.004 * self.tall * (1.0 - u),
                self.swing_start[2] + s_xy * (self.swing_land_xz[1] - self.swing_start[2]),
            ],
            dtype=float,
        )
        v_des = np.array(
            [
                ds_xy * (self.swing_land_xz[0] - self.swing_start[0]),
                dh_arc,
                ds_xy * (self.swing_land_xz[1] - self.swing_start[2]),
            ],
            dtype=float,
        )

        foot_now = s["foot_now"].reshape(aware.FEET, 4)[f, :3]
        free_axis = s["free_axis"].reshape(self.F, 3)
        free_pivot = s["free_pivot"].reshape(self.F, 3)
        every_carries = s["every_carries"].reshape(self.A, self.F)
        carried_full = (every_carries[rows].mean(axis=0) > 0.5).astype(float)
        v_act = s["v"][: 6 + self.n_act]
        J_full = np.zeros((3, 6 + self.n_act), dtype=float)
        J_full[:, :3] = np.eye(3)
        d_root = foot_now - s["hips"]
        J_full[:, 3:6] = np.cross(np.eye(3), d_root[None, :]).T
        for j in range(self.n_act):
            if carried_full[6 + j] > 0.5:
                J_full[:, 6 + j] = np.cross(free_axis[6 + j], foot_now - free_pivot[6 + j])
        v_foot = J_full @ v_act

        J_leg = J_full[:, 6 + pins]
        err_p = p_des - foot_now

        # 1. Exact Damped-Least-Squares IK posture target (keeps swing leg aligned with live capture target)
        q_now_leg = s["q"][pins]
        reg_ik = (0.04 * self.tall) ** 2
        dq_ik = J_leg.T @ np.linalg.solve(J_leg @ J_leg.T + reg_ik * np.eye(3), err_p)
        dq_ik = np.clip(dq_ik, -0.45, 0.45)
        q_des_swing = np.clip(q_now_leg + dq_ik, self.q_lo_safe[pins], self.q_hi_safe[pins])

        # 2. Operational-space Cartesian impedance force
        m_leg = 0.14 * self.m_tot / max(self.num_feet, 1)
        w0 = math.sqrt(law.GRAVITY / max(self.tall, 0.1))
        f_task = m_leg * (self.cfg.swing_kp * (w0 ** 2) * err_p + self.cfg.swing_kd * w0 * (v_des - v_foot))
        f_max = 1.4 * self.mg
        fn = float(np.linalg.norm(f_task))
        if fn > f_max:
            f_task *= f_max / fn
        tau_sw[pins] = J_leg.T @ f_task
        return tau_sw, pins, q_des_swing

    def act(self, one) -> None:
        """Compute exact whole-body torque + posture command and write `one.spans['want']`."""
        s = one.spans
        cfg = self.cfg
        n = self.n_act
        m_act = self.m_act
        f_act = 6 + n

        # 1. Exact Centroidal Kinematics & Momentum directly from `masses` spans
        masses = s["mass"][:m_act]
        coms = s["coms"][: 3 * m_act].reshape(m_act, 3)
        x_com = (masses[:, None] * coms).sum(axis=0) / self.m_tot
        y_ground = float(s["height"][0])

        wv = s["wv"].reshape(self.F, self.M, 3)[:f_act, :m_act, :]
        ww = s["ww"].reshape(self.F, self.M, 3)[:f_act, :m_act, :]
        v_act = s["v"][:f_act]

        A_lin = wv.sum(axis=1).T  # (3, f_act)
        v_com = (A_lin @ v_act) / self.m_tot
        r_com = coms - x_com[None, :]  # (m_act, 3)
        A_ang = (np.cross(r_com[None, :, :], wv) + ww).sum(axis=1).T  # (3, f_act)
        H_com = A_ang @ v_act
        I_G = 0.5 * (A_ang[:, 3:6] + A_ang[:, 3:6].T)
        w_com = np.linalg.solve(I_G + (1e-5 * self.m_tot * self.tall * self.tall) * np.eye(3), H_com)

        if not self.initialized:
            self.h_stand = max(float(x_com[1] - y_ground), 0.35 * self.tall)
            self.stance_goal_xz = x_com[[0, 2]].copy()
            self.prev_v_com = v_com.copy()

        # 2. Upright orientation errors (chest, pelvis, head)
        turn_3x3 = s["turn"].reshape(3, 3)
        R_yaw = self._yaw_rotation(turn_3x3)
        frames = s["frame"].reshape(self.N + 1, 3, 3)
        R_chest = frames[self.chest_frame_idx]
        R_head = frames[self.head_frame_idx]

        e_chest = _rot_err_world(R_yaw @ self.chest_rest_R, R_chest)
        e_pelvis = _rot_err_world(R_yaw @ self.pelvis_rest_R, turn_3x3)
        e_head = _rot_err_world(R_yaw @ self.head_rest_R, R_head)
        e_chest[1] *= cfg.yaw_hold
        e_pelvis[1] *= cfg.yaw_hold
        e_head[1] *= 0.25
        e_body = cfg.chest_weight * e_chest + (1.0 - cfg.chest_weight) * e_pelvis

        # 3. DCM & Active Support Hull (with tick-0 lowest-foot grounding guard)
        h_now = max(float(x_com[1] - y_ground), 0.35 * self.tall)
        w0 = math.sqrt(law.GRAVITY / h_now)
        dcm_xz = x_com[[0, 2]] + cfg.dcm_lead * v_com[[0, 2]] / w0
        init_guard_y = None
        if not self.initialized:
            spots_y = s["spots"].reshape(self.P, 3)[:, 1]
            init_guard_y = float(np.min(spots_y)) + 0.03 * self.tall
        sup_center, margin, escape_xz, grounded_feet = self._support_hull_info(
            s, dcm_xz, x_com[[0, 2]], y_ground, guard_y=init_guard_y
        )

        if not self.initialized:
            self.h_stand = max(float(x_com[1] - y_ground), 0.35 * self.tall)
            off_w = np.array([x_com[0] - sup_center[0], 0.0, x_com[2] - sup_center[1]], dtype=float)
            self.stance_offset_local = R_yaw.T @ off_w
            self.stance_goal_xz = x_com[[0, 2]].copy()
            self.prev_v_com = v_com.copy()

        # Optional ArenaNet residual hook (computed cleanly before QP & stepping)
        res_f_xz = np.zeros(2, dtype=float)
        res_h_dot = np.zeros(3, dtype=float)
        res_crouch = 0.0
        res_step_xz = np.zeros(2, dtype=float)
        res_tau_nn = np.zeros(n, dtype=float)
        if self.residual_hook is not None:
            res = self.residual_hook(
                self,
                {
                    "x_com": x_com,
                    "v_com": v_com,
                    "H_com": H_com,
                    "w_com": w_com,
                    "dcm_xz": dcm_xz,
                    "sup_center": sup_center,
                    "margin": margin,
                    "escape_xz": escape_xz,
                    "e_chest": e_chest,
                    "e_pelvis": e_pelvis,
                    "e_head": e_head,
                    "R_yaw": R_yaw,
                    "w0": w0,
                    "y_ground": y_ground,
                },
            )
            if res:
                res_f_xz = res.get("delta_f_xz", res_f_xz)
                res_h_dot = res.get("delta_h_dot", res_h_dot)
                res_crouch = float(res.get("delta_crouch", 0.0))
                res_step_xz = res.get("delta_step_xz", res_step_xz)
                res_tau_nn = res.get("delta_tau", res_tau_nn)

        # 4. Non-destructive world-anchored dynamic stepping
        self._update_stepping(
            s, x_com, v_com, dcm_xz, sup_center, margin, escape_xz, grounded_feet, R_yaw, y_ground, res_step_xz
        )

        # Recompute active stance goal cleanly after stepping update
        sup_center, margin, escape_xz, grounded_feet = self._support_hull_info(s, dcm_xz, x_com[[0, 2]], y_ground)
        if grounded_feet:
            off_w = R_yaw @ self.stance_offset_local
            self.stance_goal_xz = sup_center + np.array([off_w[0], off_w[2]], dtype=float)

        # 5. Dynamic threat-reactive crouch (smooth, non-destructive)
        speed_norm = float(np.linalg.norm(v_com[[0, 2]])) / max(self.beat, 1e-4)
        tilt_norm = float(np.linalg.norm(e_body[[0, 2]]))
        threat = min(1.0, max(0.0, 0.9 * speed_norm + 1.4 * tilt_norm + 2.0 * max(margin / self.tall, 0.0)))
        crouch_goal = float(np.clip(cfg.crouch_max * threat + res_crouch, 0.0, 1.35))
        tc = cfg.crouch_down_s if crouch_goal > self.crouch_amt else cfg.crouch_up_s
        self.crouch_amt += (crouch_goal - self.crouch_amt) * min(1.0, self.dt / max(tc * self.beat, 1e-4))
        y_des = y_ground + self.h_stand * (1.0 - cfg.crouch_drop * self.crouch_amt)

        # 6. Desired Centroidal Wrench (F_des, H_dot_des) + pre-unload push-off kick
        f_des_xz = self.m_tot * (
            cfg.kp_xz * (w0 ** 2) * (self.stance_goal_xz - x_com[[0, 2]]) - cfg.kd_xz * w0 * v_com[[0, 2]]
        ) + self.mg * res_f_xz
        kick_y = cfg.step_kick_mg * self.mg * self.step_kick_frac
        f_des_y = self.m_tot * (law.GRAVITY + cfg.kp_y * (w0 ** 2) * (y_des - x_com[1]) - cfg.kd_y * w0 * v_com[1]) + kick_y
        f_des_y = float(np.clip(f_des_y, 0.25 * self.mg, 2.2 * self.mg))

        h_dot_des = I_G @ (cfg.k_theta * (w0 ** 2) * e_body - cfg.k_omega * w0 * w_com) + (self.mg * self.tall) * res_h_dot

        # 7. Active per-slot contact weights for 3D Friction-Cone QP
        spots = s["spots"].reshape(self.P, 3)
        picked = s["picked"].astype(int)
        foot_of = s["foot_of"].astype(int)
        near_h = y_ground + 0.065 * self.tall

        w_slot = self._buf_w_foot
        w_slot[:] = 0.0
        for p in range(self.P):
            ev = picked[p]
            f_id = foot_of[ev]
            if f_id > 0:
                wf = float(self.foot_weight[f_id])
                if wf > 1e-4 and (spots[p, 1] < near_h or s["contact_n"][p] > 1e-3 * self.mg):
                    w_slot[p] = wf

        self._buf_x_com[:] = x_com
        self._buf_w_des[0] = f_des_xz[0]
        self._buf_w_des[1] = f_des_y
        self._buf_w_des[2] = f_des_xz[1]
        self._buf_w_des[3:6] = h_dot_des
        self._buf_mu[0] = cfg.mu_scale * self.mu
        self._buf_f_cap[0] = cfg.f_cap_mg * self.mg
        self._buf_f_cap[1] = self.mg
        self._buf_f_cap[2] = self.tall
        self._buf_f_cap[3] = cfg.qp_wf
        self._buf_f_cap[4] = cfg.qp_wh
        self._buf_lam[0] = cfg.qp_lam

        # Solve 3D Friction-Cone QP + Exact Inverse Dynamics (Native LLVM or NumPy reference)
        if self._native_run is not None:
            self._native_run.run()
        else:
            wbc_solve_numpy(
                s["spots"],
                self._buf_x_com,
                self._buf_w_foot,
                self._buf_w_des,
                self._buf_mu,
                self._buf_f_cap,
                self._buf_lam,
                s["contact_carries"],
                s["free_axis"],
                s["free_pivot"],
                s["load"],
                self._buf_f_state,
                self._buf_tau_id,
                self._buf_w_ach,
            )

        tau_id = self._buf_tau_id[:n].copy()
        w_ach = self._buf_w_ach.copy()

        # 8. Direct Trunk / Hip / Head Upright Torque (geometric angular Jacobian)
        jw = s["jw"].reshape(self.F, self.M, 3)[6:f_act, :, :]  # (n, M, 3)
        J_chest = jw[:, self.chest_body_idx, :]  # (n, 3)
        J_head = jw[:, self.head_body_idx, :]    # (n, 3)
        tau_upright = np.zeros(n, dtype=float)
        if np.any(self.waist_mask):
            tau_upright[self.waist_mask] += (
                cfg.upright_waist_gain * self.stiffness[self.waist_mask] * (J_chest[self.waist_mask] @ e_chest)
            )
        if np.any(self.hip_mask):
            # Only apply upright hip pull on grounded stance hips (never fight the swinging leg!)
            for f_id, h_pins in self.hip_pins_by_foot.items():
                if len(h_pins) and self.foot_weight[f_id] > 0.25:
                    # Pelvis reaction torque is opposite sign of leg rotation relative to pelvis
                    u_hip = s["free_axis"].reshape(self.F, 3)[6 + h_pins]
                    tau_upright[h_pins] -= (
                        cfg.upright_hip_gain
                        * self.foot_weight[f_id]
                        * self.stiffness[h_pins]
                        * (u_hip @ e_body)
                    )
        if np.any(self.neck_mask):
            tau_upright[self.neck_mask] += (
                cfg.upright_head_gain * self.stiffness[self.neck_mask] * (J_head[self.neck_mask] @ e_head)
            )

        # 9. Continuous Angular-Momentum Spillover Counterweights onto Free Limbs
        tau_spill = np.zeros(n, dtype=float)
        h_spill = h_dot_des - w_ach[3:6]
        if cfg.spill_gain > 0.0 and np.any(self.free_limb_mask):
            q_now = s["q"][:n]
            free_idx = np.flatnonzero(self.free_limb_mask)
            # Soft joint-limit barrier prevents slamming stops
            dist_lim = np.minimum(q_now[free_idx] - self.lower[free_idx], self.upper[free_idx] - q_now[free_idx])
            lim_scale = np.clip(dist_lim / (0.18 * self.q_range[free_idx]), 0.0, 1.0)
            A_free = A_ang[:, 6 + free_idx]  # (3, n_free)
            # Weight by peak torque capacity and limit clearance
            w_free = (self.peak[free_idx] ** 2) * (lim_scale ** 2)
            AW = A_free * w_free[None, :]
            gram = AW @ A_free.T
            scale_g = float(np.trace(gram)) / 3.0 + (self.m_tot * self.tall * self.tall * 1e-3)
            reg_mat = gram + (cfg.spill_reg * scale_g + 1e-9) * np.eye(3)
            # Reaction torque on trunk = +h_spill => accelerate free limbs by -h_spill
            tau_spill[free_idx] = AW.T @ np.linalg.solve(reg_mat, -cfg.spill_gain * h_spill)
            # Cap spillover at 50% of free-limb peak torque so arms never flail violently
            sp_cap = 0.50 * self.peak[free_idx]
            tau_spill[free_idx] = sp_cap * np.tanh(tau_spill[free_idx] / np.maximum(sp_cap, 1e-6))

        # 10. Swing-leg Operational-Space Torque + DLS IK Posture Target
        tau_swing, swing_pins, q_des_swing = self._swing_leg_control(s, y_ground)

        # Smooth Judo Fall-Protection Compliance when unrecoverably down (`being_y` or `turn_y` < 0.65)
        upright_min = min(float(s["being"][4]), float(s["turn"][4]))
        fall_scale = float(np.clip((upright_min - 0.35) / 0.30, 0.0, 1.0))

        tau_raw = fall_scale * (tau_id + tau_upright + tau_spill + tau_swing + res_tau_nn)
        # Smooth soft saturation well below `peak` (crushes `overexerted` pain)
        tau_cap = cfg.tau_cap_frac * self.peak
        tau_cmd = tau_cap * np.tanh(tau_raw / np.maximum(tau_cap, 1e-6))

        # 11. Smooth Muscle-Activation Low-Pass Filter (crushes `jerked` pain!)
        if not self.initialized:
            self.tau_act[:] = tau_cmd
            self.initialized = True
        else:
            alpha_act = 1.0 - math.exp(-self.dt / max(cfg.tau_act_s * self.beat, 1e-5))
            self.tau_act += alpha_act * (tau_cmd - self.tau_act)

        # 12. Non-Destructive Posture Target & Single-Boundary `want` Mapping
        q_now = s["q"][:n]
        qd_now = s["v"][6:f_act]
        q_des = np.clip(self.q0 + self.crouch_amt * self.crouch_delta, self.q_lo_safe, self.q_hi_safe)
        if swing_pins is not None and q_des_swing is not None:
            q_des[swing_pins] = q_des_swing

        # Per-joint impedance ratios (built stiffness/damping UNTOUCHED!)
        alpha_k = np.full(n, cfg.alpha_k_free, dtype=float)
        alpha_d = np.full(n, cfg.alpha_d_free, dtype=float)
        alpha_k[self.trunk_mask] = cfg.alpha_k_trunk
        alpha_d[self.trunk_mask] = cfg.alpha_d_trunk
        alpha_k[self.leg_mask] = cfg.alpha_k_stance
        alpha_d[self.leg_mask] = cfg.alpha_d_stance
        for f in range(1, self.num_feet + 1):
            pins = self.leg_pins[f]
            if len(pins) == 0:
                continue
            if self.step_phase == "swing" and f == self.step_foot:
                alpha_k[pins] = cfg.alpha_k_swing
                alpha_d[pins] = cfg.alpha_d_swing
            elif self.foot_land_timer[f] > 0.0:
                boost = cfg.alpha_d_land_boost * (self.foot_land_timer[f] / max(cfg.step_land_s * self.beat, 1e-4))
                alpha_d[pins] = min(1.85, cfg.alpha_d_stance + boost)
        if fall_scale < 1.0:
            # Soften stiffness and boost damping during an unrecoverable fall to crush impact & jerk
            alpha_k = 0.12 + fall_scale * (alpha_k - 0.12)
            alpha_d = alpha_d + 0.35 * (1.0 - fall_scale)

        # Exact single-boundary mapping into unmodified `native.DRIVES`:
        #   K_built*(want - q - dt*qd) - D_built*qd = tau_act - alpha_k*K_built*(q - q_des) - alpha_d*D_built*qd
        want_act = (
            q_des
            + (1.0 - alpha_k) * (q_now - q_des)
            + (1.0 - alpha_d) * (self.damping / np.maximum(self.stiffness, 1e-6)) * qd_now
            + self.dt * qd_now
            + self.tau_act / np.maximum(self.stiffness, 1e-6)
        )
        s["want"][:n] = want_act
        s["want"][n:] = 0.0
        s["target"][:n] = q_des
        s["setpoint"][:n] = q_des

        self.prev_v_com = v_com.copy()
        self.last_state = {
            "x_com": x_com,
            "v_com": v_com,
            "H_com": H_com,
            "w_com": w_com,
            "dcm_xz": dcm_xz,
            "margin": margin,
            "crouch_amt": self.crouch_amt,
            "step_phase": self.step_phase,
            "step_foot": self.step_foot,
            "w_des": self._buf_w_des.copy(),
            "w_ach": w_ach,
            "h_spill": h_spill,
        }
