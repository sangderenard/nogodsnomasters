"""SymPy/AbstractTensor -> LLVM laws and Hydraulic Trunk-Lift Wall simulation
for the Sealed Robofluid Holodeck composite room.

Unifies:
  1. Piecewise bicubic Bezier floor laws compiled via ``turing``:
       - ``robofluid_bernstein3`` (SymPy -> LLVM)
       - ``robofluid_metric`` (induced Riemannian metric g = J^T J, SymPy -> LLVM)
       - ``robofluid_actuator`` (slew-limited rising-pit actuator, SymPy -> LLVM)
       - ``robofluid_energy_vjp`` (batched SSATensorProgram reverse-mode LLVM VJP)
       - ``robofluid_slew_step`` (continuous coefficient slew integration in LLVM)
       - ``robofluid_surface_eval`` (batched 48x48 floor + metric eval in LLVM)
  2. Omnidirectional friction-sliding treadmill law (``robofluid_treadmill_friction``)
     following Turing's validator precedent (``terrain_phase_{x,z}``, tanh Coulomb
     sliding friction, post-clamp velocity ``(next - cur) / dt``), plus an
     explicit **Escape / Lockout Interlock**: the occupant can only reach the
     hidden seamless wall door if ``treadmill_enable`` is OFF or ``belt_vmax``
     slew is dialed low enough to overcome their stride.
  3. Full Machine Sim hydraulic trunk-lift wall simulation driven by
     ``engine_toy/hydraulics.py`` (``HydraulicCircuit``: 210 bar relief, 35 bar
     pilot supply, ASTM D341 viscosity, return filter ISO 4406, cylinder net rod
     swing volume) driving twin external **4-bar gooseneck car-trunk support
     arms** and twin external hydraulic lift cylinders that hoist the entire
     4.0 m x 3.0 m seamless wall up and away overhead!
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
import time
import numpy as np
import sympy as sp

_ENGINE_TOY = Path(__file__).resolve().parent
_REPO_ROOT = _ENGINE_TOY.parent
_TURING_ROOT = _REPO_ROOT / "turing"
for _p in (_ENGINE_TOY, _TURING_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import hydraulics  # noqa: E402


# =====================================================================
# 1. SYMPY-AUTHORED LAWS (COMPILED VIA sympy_native.compile_native)
# =====================================================================

def build_bezier_basis_equations() -> list[sp.Equality]:
    t = sp.Symbol("t")
    omt = 1 - t
    basis = (omt ** 3, 3 * t * (omt ** 2), 3 * (t ** 2) * omt, t ** 3)
    deriv = tuple(sp.simplify(sp.diff(b, t)) for b in basis)
    return [
        *(sp.Eq(sp.Symbol(f"b{i}"), basis[i]) for i in range(4)),
        *(sp.Eq(sp.Symbol(f"db{i}"), deriv[i]) for i in range(4)),
    ]


def build_surface_metric_equations() -> list[sp.Equality]:
    sx, sy = sp.symbols("sx sy")
    g_xx = 1 + sx ** 2
    g_xy = sx * sy
    g_yy = 1 + sy ** 2
    det_g = sp.simplify(g_xx * g_yy - g_xy ** 2)
    stretch = sp.sqrt(det_g)
    return [
        sp.Eq(sp.Symbol("g_xx"), g_xx),
        sp.Eq(sp.Symbol("g_xy"), g_xy),
        sp.Eq(sp.Symbol("g_yy"), g_yy),
        sp.Eq(sp.Symbol("det_g"), det_g),
        sp.Eq(sp.Symbol("area_stretch"), stretch),
        sp.Eq(sp.Symbol("nx"), -sx / stretch),
        sp.Eq(sp.Symbol("ny"), 1 / stretch),
        sp.Eq(sp.Symbol("nz"), -sy / stretch),
        sp.Eq(sp.Symbol("stretch_excess"), stretch - 1),
    ]


def build_treadmill_friction_equations() -> list[sp.Equality]:
    """Omnidirectional friction-sliding treadmill law with enable/slew lockout."""
    rx, rz, vrx, vrz = sp.symbols("rx rz vrx vrz")
    walk_vx, walk_vz = sp.symbols("walk_vx walk_vz")
    terrain_phase_x, terrain_phase_z = sp.symbols("terrain_phase_x terrain_phase_z")
    sx, sz = sp.symbols("sx sz")
    dt, mass, gravity = sp.symbols("dt mass gravity")
    mu_grip, mu_slide, v_ref = sp.symbols("mu_grip mu_slide v_ref")
    center_kp, center_kd, belt_vmax, room_half, treadmill_en = sp.symbols(
        "center_kp center_kd belt_vmax room_half treadmill_en"
    )

    det_g = 1 + sx ** 2 + sz ** 2
    inv_stretch = 1 / sp.sqrt(det_g)
    fn = mass * gravity * inv_stretch
    grav_tx = -mass * gravity * sx / det_g
    grav_tz = -mass * gravity * sz / det_g

    # Gate belt authority by treadmill_en in [0, 1] and slew-cap belt_vmax.
    en = sp.Min(sp.Float(1.0), sp.Max(sp.Float(0.0), treadmill_en))
    safe_vmax = sp.Max(sp.Float(1e-4), belt_vmax)
    belt_raw_x = -walk_vx - center_kp * rx - center_kd * vrx
    belt_raw_z = -walk_vz - center_kp * rz - center_kd * vrz
    belt_vx = en * safe_vmax * sp.tanh(belt_raw_x / safe_vmax)
    belt_vz = en * safe_vmax * sp.tanh(belt_raw_z / safe_vmax)

    r_dist = sp.sqrt(rx ** 2 + rz ** 2 + sp.Float("1e-12"))
    r_ratio = r_dist / room_half
    edge_t = sp.Min(sp.Float(1.0), sp.Max(sp.Float(0.0), (r_ratio - sp.Float(0.30)) / sp.Float(0.55)))
    # When treadmill is disabled, whole floor stays high-grip solid rock so occupant can walk to the wall.
    mu_eff = mu_grip * (1 - en * edge_t) + mu_slide * (en * edge_t)

    slip_x = (vrx - walk_vx) - belt_vx
    slip_z = (vrz - walk_vz) - belt_vz
    slip_speed = sp.sqrt(slip_x ** 2 + slip_z ** 2 + sp.Float("1e-12"))
    f_mag = mu_eff * fn * sp.tanh(slip_speed / v_ref)
    fx = -f_mag * (slip_x / slip_speed) + sp.Float(0.20) * grav_tx
    fz = -f_mag * (slip_z / slip_speed) + sp.Float(0.20) * grav_tz
    friction_power_w = f_mag * slip_speed

    vrx_raw = vrx + dt * (fx / mass)
    vrz_raw = vrz + dt * (fz / mass)
    rx_next = sp.Min(room_half, sp.Max(-room_half, rx + dt * vrx_raw))
    rz_next = sp.Min(room_half, sp.Max(-room_half, rz + dt * vrz_raw))
    vrx_next = (rx_next - rx) / dt
    vrz_next = (rz_next - rz) / dt

    terrain_phase_x_next = terrain_phase_x - dt * belt_vx
    terrain_phase_z_next = terrain_phase_z - dt * belt_vz
    return [
        sp.Eq(sp.Symbol("belt_vx"), belt_vx),
        sp.Eq(sp.Symbol("belt_vz"), belt_vz),
        sp.Eq(sp.Symbol("mu_eff"), mu_eff),
        sp.Eq(sp.Symbol("slip_speed"), slip_speed),
        sp.Eq(sp.Symbol("friction_power_w"), friction_power_w),
        sp.Eq(sp.Symbol("rx_next"), rx_next),
        sp.Eq(sp.Symbol("rz_next"), rz_next),
        sp.Eq(sp.Symbol("vrx_next"), vrx_next),
        sp.Eq(sp.Symbol("vrz_next"), vrz_next),
        sp.Eq(sp.Symbol("terrain_phase_x_next"), terrain_phase_x_next),
        sp.Eq(sp.Symbol("terrain_phase_z_next"), terrain_phase_z_next),
    ]


def compile_holodeck_sympy_laws(build_dir: Path) -> dict[str, object]:
    from src.compiler.sympy_native import compile_native

    build_dir = Path(build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)

    bern = compile_native(build_bezier_basis_equations(), name="holodeck_bernstein3", directory=build_dir / "bernstein3")
    metric = compile_native(build_surface_metric_equations(), name="holodeck_metric", directory=build_dir / "metric")
    tread = compile_native(build_treadmill_friction_equations(), name="holodeck_treadmill", directory=build_dir / "treadmill")

    checks = {
        "bernstein3": bern.check(tolerance=1e-10, t=0.41),
        "metric": metric.check(tolerance=1e-10, sx=0.72, sy=-0.35),
        "treadmill": tread.check(
            tolerance=1e-10,
            rx=0.45, rz=-0.18, vrx=0.12, vrz=-0.04,
            walk_vx=-1.15, walk_vz=0.05,
            terrain_phase_x=1.80, terrain_phase_z=-0.20,
            sx=0.22, sz=-0.10, dt=1.0 / 60.0, mass=75.0, gravity=9.81,
            mu_grip=0.85, mu_slide=0.16, v_ref=0.08,
            center_kp=1.55, center_kd=0.50, belt_vmax=1.60, room_half=1.82,
            treadmill_en=1.0,
        ),
    }
    for law_name, rep in checks.items():
        for out_name, entry in rep.items():
            if not entry["agrees"]:
                raise AssertionError(f"{law_name}.{out_name} symbolic parity mismatch: {entry}")
    return {"callables": {"bernstein3": bern, "metric": metric, "treadmill": tread}, "reports": checks}


# =====================================================================
# 2. CONTINUOUS SLEW-LIMITED LLVM PIECEWISE BICUBIC BEZIER PROGRAMMER
# =====================================================================

@dataclass(frozen=True)
class HolodeckFloorConfig:
    room_size: float = 4.0
    room_height: float = 3.0
    num_patches: int = 6
    samples_per_patch: int = 8
    z_max: float = 1.35

    @property
    def K(self) -> int:
        return 3 * self.num_patches + 1

    @property
    def M(self) -> int:
        return self.num_patches * self.samples_per_patch


class HolodeckLLVMFloorKernel:
    """Batched AbstractTensor -> LLVM continuous Bezier floor solver with manifest cache."""

    def __init__(
        self,
        cfg: HolodeckFloorConfig | None = None,
        *,
        build_dir: Path | str | None = None,
    ) -> None:
        self.cfg = cfg or HolodeckFloorConfig()
        self.build_dir = Path(build_dir or (_REPO_ROOT / "studio-game/artifacts/robofluid-holodeck-room/llvm_build"))
        self.build_dir.mkdir(parents=True, exist_ok=True)

        self.laws = compile_holodeck_sympy_laws(self.build_dir / "sympy_laws")
        self.B, self.D, self.J, self.coords_1d = self._build_basis()
        self.B_T = np.ascontiguousarray(self.B.T)
        self.D_T = np.ascontiguousarray(self.D.T)
        self.J_T = np.ascontiguousarray(self.J.T)

        self._compile_or_load_energy_vjp()
        self._compile_or_load_slew_step()
        self._compile_or_load_surface_eval()

        self.C = np.zeros((self.cfg.K, self.cfg.K), dtype=np.float64)
        self.V = np.zeros((self.cfg.K, self.cfg.K), dtype=np.float64)

    def _build_basis(self):
        N, K, M = self.cfg.num_patches, self.cfg.K, self.cfg.M
        bern = self.laws["callables"]["bernstein3"]
        patch_len = self.cfg.room_size / float(N)
        u_global = np.linspace(0.0, float(N), M, dtype=np.float64)
        B = np.zeros((M, K), dtype=np.float64)
        D = np.zeros((M, K), dtype=np.float64)
        for m, u in enumerate(u_global):
            p = min(int(np.floor(u)), N - 1)
            out = bern(t=float(u - p))
            base = 3 * p
            for i in range(4):
                B[m, base + i] = out[f"b{i}"]
                D[m, base + i] = out[f"db{i}"] / patch_len
        J = np.zeros((N - 1, K), dtype=np.float64)
        for r in range(N - 1):
            k = 3 * (r + 1)
            J[r, k - 1], J[r, k], J[r, k + 1] = 1.0, -2.0, 1.0
        coords = np.linspace(-0.5 * self.cfg.room_size, 0.5 * self.cfg.room_size, M, dtype=np.float64)
        return B, D, J, coords

    def _cache_path(self, stem: str) -> Path:
        return self.build_dir / f"{stem}_N{self.cfg.num_patches}_S{self.cfg.samples_per_patch}.manifest.json"

    @staticmethod
    def _load_artifact(rec: dict):
        from src.compiler.ssa_llvm_backend import LLVMFunctionArtifact

        lib = Path(rec["library_path"])
        if not lib.is_file():
            return None
        return LLVMFunctionArtifact(
            name=str(rec["name"]), llvm_ir="",
            buffer_order=tuple(map(int, rec["buffer_order"])),
            buffer_shapes=tuple(tuple(s) for s in rec["buffer_shapes"]),
            extent_order=tuple(tuple(x) for x in rec["extent_order"]),
            shortfalls=(),
            buffer_dtypes=tuple(map(str, rec["buffer_dtypes"])),
            needs_text_sink=bool(rec["needs_text_sink"]),
            library_path=lib,
            training_steps_value_id=rec["training_steps_value_id"],
            learning_rate_value_id=rec["learning_rate_value_id"],
        )

    def _compile_or_load_energy_vjp(self) -> None:
        from src.compiler.llvm_training_runtime import (
            NativeGraphReverse, compile_native_graph_reverse, native_artifact_record,
        )

        cp = self._cache_path("energy_vjp")
        if cp.is_file():
            d = json.loads(cp.read_text(encoding="utf-8"))
            art = self._load_artifact(d["artifact"])
            if art is not None:
                self.energy_vjp = NativeGraphReverse(
                    name=str(d["name"]),
                    input_value_ids={str(k): int(v) for k, v in d["input_value_ids"].items()},
                    output_value_ids=tuple(map(int, d["output_value_ids"])),
                    gradient_value_ids={int(k): int(v) for k, v in d["gradient_value_ids"].items()},
                    seed_value_ids={int(k): int(v) for k, v in d["seed_value_ids"].items()},
                    artifact=art,
                    saved_binding_count=int(d["saved_binding_count"]),
                )
                return

        from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations, SSATensorProgram

        K, M, Nm1 = self.cfg.K, self.cfg.M, self.cfg.num_patches - 1
        prog = SSATensorProgram("holodeck_energy_vjp")
        C = SSATensorOperations.input(prog, (K, K))
        B = SSATensorOperations.input(prog, (M, K))
        B_T = SSATensorOperations.input(prog, (K, M))
        D = SSATensorOperations.input(prog, (M, K))
        D_T = SSATensorOperations.input(prog, (K, M))
        J = SSATensorOperations.input(prog, (Nm1, K))
        J_T = SSATensorOperations.input(prog, (K, Nm1))
        S_sig = SSATensorOperations.input(prog, (M, M))
        W_sig = SSATensorOperations.input(prog, (M, M))
        smooth_x = SSATensorOperations.input(prog, (Nm1, K))
        smooth_z = SSATensorOperations.input(prog, (K, Nm1))
        w_c1 = SSATensorOperations.input(prog, ())

        S = B @ (C @ B_T)
        dh = S - S_sig
        rx = J @ C
        rz = C @ J_T
        energy = (W_sig * (dh * dh)).mean() + w_c1 * ((smooth_x * (rx * rx)).mean() + (smooth_z * (rz * rz)).mean())

        self.energy_vjp = compile_native_graph_reverse(
            energy,
            bindings={
                "C": C, "B": B, "B_T": B_T, "D": D, "D_T": D_T, "J": J, "J_T": J_T,
                "S_sig": S_sig, "W_sig": W_sig, "smooth_x": smooth_x, "smooth_z": smooth_z, "w_c1": w_c1,
            },
            wrt_value_ids=(int(C.data.value.id),),
            name="holodeck_energy_vjp",
            directory=self.build_dir / "energy_vjp",
            unit_output_seed=True,
        )
        cp.write_text(json.dumps({
            "name": self.energy_vjp.name,
            "input_value_ids": dict(self.energy_vjp.input_value_ids),
            "output_value_ids": list(self.energy_vjp.output_value_ids),
            "gradient_value_ids": {str(k): int(v) for k, v in self.energy_vjp.gradient_value_ids.items()},
            "seed_value_ids": {str(k): int(v) for k, v in self.energy_vjp.seed_value_ids.items()},
            "saved_binding_count": int(self.energy_vjp.saved_binding_count),
            "artifact": native_artifact_record(self.energy_vjp.artifact),
        }, indent=2, sort_keys=True), encoding="utf-8")

    def _compile_or_load_slew_step(self) -> None:
        from src.compiler.llvm_training_runtime import (
            NativeGraphForward, compile_native_graph_forward, native_artifact_record,
        )

        cp = self._cache_path("slew_step")
        if cp.is_file():
            d = json.loads(cp.read_text(encoding="utf-8"))
            art = self._load_artifact(d["artifact"])
            if art is not None:
                self.slew_step = NativeGraphForward(
                    name=str(d["name"]), key=str(d["key"]), source_sha256=str(d["source_sha256"]),
                    input_value_ids={str(k): int(v) for k, v in d["input_value_ids"].items()},
                    output_value_ids=tuple(map(int, d["output_value_ids"])),
                    artifact=art,
                )
                return

        from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations, SSATensorProgram

        K = self.cfg.K
        prog = SSATensorProgram("holodeck_slew_step")
        C = SSATensorOperations.input(prog, (K, K))
        V = SSATensorOperations.input(prog, (K, K))
        grad_C = SSATensorOperations.input(prog, (K, K))
        dt = SSATensorOperations.input(prog, (1, 1))
        gain = SSATensorOperations.input(prog, (1, 1))
        damping = SSATensorOperations.input(prog, (1, 1))
        v_max = SSATensorOperations.input(prog, (1, 1))
        z_max = SSATensorOperations.input(prog, (1, 1))
        zero = prog.full_tensor((K, K), 0.0)

        accel = (zero - gain * grad_C) - damping * V
        v_slew = v_max * ((V + dt * accel) / v_max).tanh()
        c_next = (C + dt * v_slew).maximum(0.0).minimum(z_max)
        v_next = (c_next - C) / dt

        self.slew_step = compile_native_graph_forward(
            (c_next, v_next),
            bindings={"C": C, "V": V, "grad_C": grad_C, "dt": dt, "gain": gain, "damping": damping, "v_max": v_max, "z_max": z_max},
            source="holodeck_slew_step_v1",
            name="holodeck_slew_step",
            directory=self.build_dir / "slew_step",
        )
        cp.write_text(json.dumps({
            "name": self.slew_step.name, "key": self.slew_step.key, "source_sha256": self.slew_step.source_sha256,
            "input_value_ids": dict(self.slew_step.input_value_ids),
            "output_value_ids": list(self.slew_step.output_value_ids),
            "artifact": native_artifact_record(self.slew_step.artifact),
        }, indent=2, sort_keys=True), encoding="utf-8")

    def _compile_or_load_surface_eval(self) -> None:
        from src.compiler.llvm_training_runtime import (
            NativeGraphForward, compile_native_graph_forward, native_artifact_record,
        )

        cp = self._cache_path("surface_eval")
        if cp.is_file():
            d = json.loads(cp.read_text(encoding="utf-8"))
            art = self._load_artifact(d["artifact"])
            if art is not None:
                self.surface_eval = NativeGraphForward(
                    name=str(d["name"]), key=str(d["key"]), source_sha256=str(d["source_sha256"]),
                    input_value_ids={str(k): int(v) for k, v in d["input_value_ids"].items()},
                    output_value_ids=tuple(map(int, d["output_value_ids"])),
                    artifact=art,
                )
                return

        from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations, SSATensorProgram

        K, M = self.cfg.K, self.cfg.M
        prog = SSATensorProgram("holodeck_surface_eval")
        C = SSATensorOperations.input(prog, (K, K))
        B = SSATensorOperations.input(prog, (M, K))
        B_T = SSATensorOperations.input(prog, (K, M))
        D = SSATensorOperations.input(prog, (M, K))
        D_T = SSATensorOperations.input(prog, (K, M))
        zero = prog.full_tensor((M, M), 0.0)
        one = prog.full_tensor((M, M), 1.0)

        CBt = C @ B_T
        S = B @ CBt
        Sx = D @ CBt
        Sz = B @ (C @ D_T)
        stretch = (one + Sx * Sx + Sz * Sz).sqrt()
        nx = (zero - Sx) / stretch
        ny = one / stretch
        nz = (zero - Sz) / stretch

        self.surface_eval = compile_native_graph_forward(
            (S, Sx, Sz, nx, ny, nz, stretch),
            bindings={"C": C, "B": B, "B_T": B_T, "D": D, "D_T": D_T},
            source="holodeck_surface_eval_v1",
            name="holodeck_surface_eval",
            directory=self.build_dir / "surface_eval",
        )
        cp.write_text(json.dumps({
            "name": self.surface_eval.name, "key": self.surface_eval.key, "source_sha256": self.surface_eval.source_sha256,
            "input_value_ids": dict(self.surface_eval.input_value_ids),
            "output_value_ids": list(self.surface_eval.output_value_ids),
            "artifact": native_artifact_record(self.surface_eval.artifact),
        }, indent=2, sort_keys=True), encoding="utf-8")

    def step_floor(
        self,
        target_height: np.ndarray,
        height_weight: np.ndarray,
        smooth_x: np.ndarray,
        smooth_z: np.ndarray,
        *,
        dt: float = 1.0 / 60.0,
        substeps: int = 4,
        gain: float = 4400.0,
        damping: float = 14.5,
        v_max: float = 0.88,
        w_c1: float = 0.085,
    ) -> dict[str, object]:
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution

        t0 = time.perf_counter()
        vi = self.energy_vjp.input_value_ids
        grad_id = self.energy_vjp.gradient_value_ids[vi["C"]]
        e_id = self.energy_vjp.output_value_ids[0]
        si = self.slew_step.input_value_ids
        c_out, v_out = self.slew_step.output_value_ids
        sub_dt = float(dt) / float(substeps)

        energy_val = 0.0
        for _ in range(substeps):
            ve = prepare_artifact_execution(self.energy_vjp.artifact, {
                vi["C"]: self.C, vi["B"]: self.B, vi["B_T"]: self.B_T,
                vi["D"]: self.D, vi["D_T"]: self.D_T, vi["J"]: self.J, vi["J_T"]: self.J_T,
                vi["S_sig"]: target_height, vi["W_sig"]: height_weight,
                vi["smooth_x"]: smooth_x, vi["smooth_z"]: smooth_z,
                vi["w_c1"]: np.asarray(float(w_c1), dtype=np.float64),
            }).run()
            energy_val = float(np.asarray(ve.buffers[e_id]).reshape(-1)[0])
            se = prepare_artifact_execution(self.slew_step.artifact, {
                si["C"]: self.C, si["V"]: self.V, si["grad_C"]: ve.buffers[grad_id],
                si["dt"]: np.asarray([[sub_dt]], dtype=np.float64),
                si["gain"]: np.asarray([[float(gain)]], dtype=np.float64),
                si["damping"]: np.asarray([[float(damping)]], dtype=np.float64),
                si["v_max"]: np.asarray([[float(v_max)]], dtype=np.float64),
                si["z_max"]: np.asarray([[float(self.cfg.z_max)]], dtype=np.float64),
            }).run()
            self.C = se.buffers[c_out].copy()
            self.V = se.buffers[v_out].copy()

        ei = self.surface_eval.input_value_ids
        ev = prepare_artifact_execution(self.surface_eval.artifact, {
            ei["C"]: self.C, ei["B"]: self.B, ei["B_T"]: self.B_T,
            ei["D"]: self.D, ei["D_T"]: self.D_T,
        }).run()
        S, Sx, Sz, nx, ny, nz, stretch = (ev.buffers[oid].copy() for oid in self.surface_eval.output_value_ids)
        return {
            "S": S, "Sx": Sx, "Sz": Sz, "nx": nx, "ny": ny, "nz": nz, "stretch": stretch,
            "energy": energy_val, "step_ms": (time.perf_counter() - t0) * 1000.0,
        }


# =====================================================================
# 3. ESCAPE INTERLOCK: CAN THE OCCUPANT REACH THE SEAMLESS HIDDEN WALL?
# =====================================================================

def simulate_escape_attempt(
    treadmill_dll,
    *,
    treadmill_en: bool,
    belt_vmax: float,
    walk_speed: float = 1.25,
    seconds: float = 3.0,
    dt: float = 1.0 / 60.0,
    door_wall_x: float = -1.82,
) -> dict[str, object]:
    """Walk straight toward the hidden seamless wall (-x = -2.0 m) using the
    compiled LLVM friction-sliding treadmill law.

    - With treadmill ON and high slew (belt_vmax = 1.6 m/s), the occupant is
      trapped near room center and CANNOT reach the wall!
    - With treadmill OFF (treadmill_en = False) OR belt slew dialed low enough
      to overcome (e.g. belt_vmax = 0.35 m/s < walk_speed), the occupant
      reaches ``door_wall_x`` and can trigger the external hydraulic wall lift!
    """
    rx, rz, vrx, vrz = 0.0, 0.0, 0.0, 0.0
    phase_x, phase_z = 0.0, 0.0
    reached_at_s: float | None = None
    peak_fric_w = 0.0

    steps = int(round(seconds / dt))
    for i in range(steps):
        out = treadmill_dll(
            rx=rx, rz=rz, vrx=vrx, vrz=vrz,
            walk_vx=-abs(float(walk_speed)), walk_vz=0.0,
            terrain_phase_x=phase_x, terrain_phase_z=phase_z,
            sx=0.0, sz=0.0, dt=dt, mass=75.0, gravity=9.81,
            mu_grip=0.85, mu_slide=0.16, v_ref=0.08,
            center_kp=1.55, center_kd=0.50,
            belt_vmax=float(belt_vmax), room_half=abs(door_wall_x),
            treadmill_en=1.0 if treadmill_en else 0.0,
        )
        rx, rz = float(out["rx_next"]), float(out["rz_next"])
        vrx, vrz = float(out["vrx_next"]), float(out["vrz_next"])
        phase_x, phase_z = float(out["terrain_phase_x_next"]), float(out["terrain_phase_z_next"])
        peak_fric_w = max(peak_fric_w, float(out["friction_power_w"]))
        if reached_at_s is None and rx <= door_wall_x + 0.04:
            reached_at_s = (i + 1) * dt

    return {
        "treadmill_en": bool(treadmill_en),
        "belt_vmax": float(belt_vmax),
        "final_rx_m": rx,
        "reached_wall": reached_at_s is not None,
        "reached_at_s": reached_at_s,
        "phase_scrolled_m": phase_x,
        "peak_friction_power_w": peak_fric_w,
    }


# =====================================================================
# 4. EXACT AUTOMATIC CAR-TRUNK 4-BAR LIFT KINEMATICS + REAL HYDRAULICS
# =====================================================================

#: Canonical baked poses for the full-height seamless wall trunk-lift door.
TRUNK_WALL_POSES = {"sealed": 0.0, "cracked": 0.22, "lifted": 1.0}

#: Wall slab dimensions (the entire -x wall of the 4m x 4m x 3m holodeck!).
WALL_WIDTH_Z = 4.00
WALL_HEIGHT_Y = 3.00
WALL_THICKNESS_X = 0.14
WALL_MASS_KG = 680.0

#: Twin external gooseneck support-arm lateral Z positions (outside the armor).
TRUNK_ARM_Z = (-1.62, 1.62)


@dataclass(frozen=True)
class TrunkWallPose:
    """Exact rigid-body geometry of the lifted wall, gooseneck 4-bar arms,
    and external hydraulic lift cylinders at openness in [0, 1]."""
    openness: float
    wall_angle_rad: float          # 0 (vertical sealed) -> 1.48 rad (~85 deg horizontal overhead)
    wall_center_xy: tuple[float, float]
    wall_outward_xy: tuple[float, float]   # unit vector pointing outward (-x when sealed)
    wall_up_xy: tuple[float, float]        # unit vector along wall height (+y when sealed)
    # Fixed external room anchor pivots (on the exterior roof/buttress bulkhead):
    pivot_upper_xy: tuple[float, float]
    pivot_lower_xy: tuple[float, float]
    # Moving clevis pins bolted to the exterior face of the wall slab:
    wall_pin_upper_xy: tuple[float, float]
    wall_pin_lower_xy: tuple[float, float]
    # Exact gooseneck arm lengths (constant across ALL poses to machine precision!):
    arm_upper_len_m: float
    arm_lower_len_m: float
    # External hydraulic lift cylinder fixed base clevis & moving rod-end clevis:
    cyl_base_xy: tuple[float, float]
    cyl_rod_xy: tuple[float, float]
    cyl_length_m: float
    cyl_stroke_m: float            # extension beyond sealed closed length


def _solve_circle_intersection(
    c1: tuple[float, float], r1: float,
    c2: tuple[float, float], r2: float,
    mode: str = "left",
) -> tuple[float, float]:
    """Exact analytic 2-circle intersection for 4-bar linkage closure."""
    dx = c2[0] - c1[0]
    dy = c2[1] - c1[1]
    d = math.hypot(dx, dy)
    if d < 1e-9 or d > r1 + r2 + 1e-6 or d < abs(r1 - r2) - 1e-6:
        raise ValueError(f"4-bar linkage unreachable: d={d:.4f}, r1={r1:.4f}, r2={r2:.4f}")
    d_clamped = min(max(d, abs(r1 - r2) + 1e-12), r1 + r2 - 1e-12)
    a = (r1 * r1 - r2 * r2 + d_clamped * d_clamped) / (2.0 * d_clamped)
    h = math.sqrt(max(0.0, r1 * r1 - a * a))
    mx = c1[0] + a * dx / d
    my = c1[1] + a * dy / d
    rx = -dy * (h / d)
    ry = dx * (h / d)
    p_a = (mx + rx, my + ry)
    p_b = (mx - rx, my - ry)
    if mode == "left":
        return p_a if p_a[0] <= p_b[0] else p_b
    if mode == "upper":
        return p_a if p_a[1] >= p_b[1] else p_b
    return p_a if p_a[1] <= p_b[1] else p_b


def trunk_wall_kinematics(pose: str | float) -> TrunkWallPose:
    """Compute exact 4-bar automatic car-trunk lift kinematics for the -x wall.

    In the holodeck room frame (interior x in [-2, +2], y in [0, 3]):
      - Sealed wall center sits at x = -2.0 - WALL_THICKNESS_X/2 = -2.07, y = 1.50.
      - Two forged gooseneck support arms on EACH exterior side (z = +-1.62)
        pivot on heavy roof/side buttress brackets OUTSIDE the sealed box and
        attach to upper & lower clevises on the exterior wall face!
      - As openness sweeps 0 -> 1, the upper crank arm rotates upward & outward
        while the lower follower arm constrains the wall's pitch so the ENTIRE
        3m tall seamless wall lifts cleanly UP AND AWAY like an automatic car
        trunk — clearing the full 3m aperture overhead!
      - Twin external hydraulic lift cylinders push directly on the upper trunk
        arm's actuator lug, extending smoothly with zero geometric binding.
    """
    openness = TRUNK_WALL_POSES[pose] if isinstance(pose, str) else float(pose)
    if not 0.0 <= openness <= 1.0:
        raise ValueError(f"Trunk wall openness must be in [0, 1], got {openness}")

    # Room exterior face sits at x = -2.0 - WALL_THICKNESS_X = -2.14.
    ext_x = -2.0 - WALL_THICKNESS_X

    # Fixed exterior roof/buttress pivots (mounted on external structural truss!).
    # Tuned gooseneck 4-bar: sweeps smoothly from vertical sealed (0 deg) through
    # cracked (~20 deg) to lifted overhead (~72 deg) with constant link lengths
    # and zero binding throughout [0, 1].
    pivot_upper = (-1.15, 3.08)
    pivot_lower = (-1.50, 2.86)

    # Sealed (openness = 0) wall exterior clevis attachment points on the wall slab:
    pin_u0 = (ext_x, 2.86)
    pin_l0 = (ext_x, 2.04)
    coupler_len = math.hypot(pin_u0[0] - pin_l0[0], pin_u0[1] - pin_l0[1])  # 0.82 m between wall pins
    arm_upper_len = math.hypot(pin_u0[0] - pivot_upper[0], pin_u0[1] - pivot_upper[1])
    arm_lower_len = math.hypot(pin_l0[0] - pivot_lower[0], pin_l0[1] - pivot_lower[1])

    # Upper crank arm sweeps smoothly upward (-1.75 rad clockwise in XY -> +Y overhead!)
    theta0 = math.atan2(pin_u0[1] - pivot_upper[1], pin_u0[0] - pivot_upper[0])
    theta_u = theta0 - openness * 1.75
    pin_u = (
        pivot_upper[0] + arm_upper_len * math.cos(theta_u),
        pivot_upper[1] + arm_upper_len * math.sin(theta_u),
    )

    # Solve exact 4-bar closure for lower wall clevis pin_l (exterior -x branch):
    # distance(pin_l, pivot_lower) == arm_lower_len AND distance(pin_l, pin_u) == coupler_len!
    pin_l = _solve_circle_intersection(pivot_lower, arm_lower_len, pin_u, coupler_len, mode="left")

    # Wall local orthonormal frame from the two wall pins (sealed: up=(0,1), outward=(-1,0)):
    ux = (pin_u[0] - pin_l[0]) / coupler_len
    uy = (pin_u[1] - pin_l[1]) / coupler_len
    # Outward normal points to the left of wall_up in XY: (-uy, ux) -> (-1, 0) when up=(0, 1)!
    nx, ny = -uy, ux
    # Positive lift angle = wall top tilting back (+x) & bottom swinging out/up (-x, +y)!
    wall_angle = math.atan2(ux, uy)

    # Wall slab geometric center relative to pin_l in sealed pose:
    # pin_l0 = (-2.14, 2.04), center0 = (-2.07, 1.50) => offset = (-0.07 along outward, -0.54 along up)
    cx = pin_l[0] - 0.07 * nx - 0.54 * ux
    cy = pin_l[1] - 0.07 * ny - 0.54 * uy

    # External hydraulic lift cylinder:
    # Fixed base clevis mounted on the exterior structural buttress frame below the lower pivot;
    # rod end pushes a dedicated actuator lug halfway along the lower/upper trunk arm!
    cyl_base = (-1.18, 1.18)
    # Rod attaches to a forged lug 62% along the upper trunk arm (plus outward boss)
    lug_x = pivot_upper[0] + 0.62 * (pin_u[0] - pivot_upper[0])
    lug_y = pivot_upper[1] + 0.62 * (pin_u[1] - pivot_upper[1])
    cyl_rod = (lug_x, lug_y)

    cyl_len = math.hypot(cyl_rod[0] - cyl_base[0], cyl_rod[1] - cyl_base[1])
    # Compute reference sealed cylinder length for stroke readout
    lug0_x = pivot_upper[0] + 0.62 * (pin_u0[0] - pivot_upper[0])
    lug0_y = pivot_upper[1] + 0.62 * (pin_u0[1] - pivot_upper[1])
    cyl_len0 = math.hypot(lug0_x - cyl_base[0], lug0_y - cyl_base[1])

    return TrunkWallPose(
        openness=openness,
        wall_angle_rad=wall_angle,
        wall_center_xy=(cx, cy),
        wall_outward_xy=(nx, ny),
        wall_up_xy=(ux, uy),
        pivot_upper_xy=pivot_upper,
        pivot_lower_xy=pivot_lower,
        wall_pin_upper_xy=pin_u,
        wall_pin_lower_xy=pin_l,
        arm_upper_len_m=arm_upper_len,
        arm_lower_len_m=arm_lower_len,
        cyl_base_xy=cyl_base,
        cyl_rod_xy=cyl_rod,
        cyl_length_m=cyl_len,
        cyl_stroke_m=cyl_len - cyl_len0,
    )


def simulate_hydraulic_trunk_lift(
    *,
    frames: int = 49,
    lift_seconds: float = 4.0,
    pump_rpm: float = 1450.0,
) -> dict[str, object]:
    """Simulate a full open/hold/close hydraulic trunk-lift cycle using
    Machine Sim's real ``engine_toy/hydraulics.py`` ``HydraulicCircuit``!

    Returns baked pose arrays + real hydraulic telemetry (pressure bar, oil temp C,
    ASTM D341 viscosity cSt, relief valve heat W, ISO 4406 cleanliness code).
    """
    circuit = hydraulics.HydraulicCircuit(
        pump_displacement_cc_rev=28.0,
        relief_pressure_pa=18_500_000.0,   # 185 bar HPU relief
        tank_capacity_l=40.0,
        oil_l=36.0,
        oil_grade_vg=46.0,
        pilot_pressure_pa=3_500_000.0,     # 35 bar pilot interlock
        cooler_ua_w_per_k=140.0,
        cylinder_swing_l=6.4,              # Twin 80mm bore lift cylinders
        bladder_separated=True,
    )

    dt = lift_seconds / float(max(1, frames - 1))
    openness_seq = np.zeros(frames, dtype=np.float64)
    wall_centers = np.zeros((frames, 2), dtype=np.float64)
    wall_angles = np.zeros(frames, dtype=np.float64)
    pin_u_arr = np.zeros((frames, 2), dtype=np.float64)
    pin_l_arr = np.zeros((frames, 2), dtype=np.float64)
    cyl_rod_arr = np.zeros((frames, 2), dtype=np.float64)
    cyl_stroke_arr = np.zeros(frames, dtype=np.float64)
    pressure_bar = np.zeros(frames, dtype=np.float64)
    oil_temp_c = np.zeros(frames, dtype=np.float64)
    viscosity = np.zeros(frames, dtype=np.float64)
    relief_heat_w = np.zeros(frames, dtype=np.float64)

    for i in range(frames):
        u = float(i) / float(max(1, frames - 1))
        # Smooth cubic ease from sealed (0) -> lifted (1)
        eased = u * u * (3.0 - 2.0 * u)
        openness_seq[i] = eased
        pose = trunk_wall_kinematics(eased)

        # Gravity torque load peaks when wall swings outward & lifts against gravity
        gravity_load = 0.25 + 0.58 * math.sin(max(0.05, pose.wall_angle_rad + 0.35))
        flow_cmd = 0.85 * (6.0 * u * (1.0 - u))  # bell-curve cylinder velocity
        if i == frames - 1:
            # Brief end-of-stroke hold against stop (shows realistic relief pressure rise!)
            flow_cmd = 0.05
            gravity_load = 0.92

        circuit.commanded_flow_frac = min(1.0, max(0.0, flow_cmd))
        circuit.load_frac = min(1.0, max(0.0, gravity_load))
        circuit.step(dt, pump_rpm, ambient_k=294.15, chiller_cooling_w=circuit.chiller_demand_w)

        wall_centers[i] = pose.wall_center_xy
        wall_angles[i] = pose.wall_angle_rad
        pin_u_arr[i] = pose.wall_pin_upper_xy
        pin_l_arr[i] = pose.wall_pin_lower_xy
        cyl_rod_arr[i] = pose.cyl_rod_xy
        cyl_stroke_arr[i] = pose.cyl_stroke_m

        pressure_bar[i] = float(circuit.pressure_pa) / 1.0e5
        oil_temp_c[i] = float(circuit.temp_k) - 273.15
        viscosity[i] = float(circuit.viscosity_cst)
        relief_heat_w[i] = float(circuit.relief_w)

    return {
        "openness": openness_seq,
        "wall_centers_xy": wall_centers,
        "wall_angles_rad": wall_angles,
        "wall_pin_upper_xy": pin_u_arr,
        "wall_pin_lower_xy": pin_l_arr,
        "cyl_rod_xy": cyl_rod_arr,
        "cyl_stroke_m": cyl_stroke_arr,
        "pressure_bar": pressure_bar,
        "oil_temp_c": oil_temp_c,
        "viscosity_cst": viscosity,
        "relief_heat_w": relief_heat_w,
        "pilot_available": bool(circuit.pilot_available),
        "cleanliness_code": str(circuit.cleanliness_code),
        "pump_flow_lpm": float(circuit.pump_flow_lpm),
        "peak_pressure_bar": float(np.max(pressure_bar)),
        "max_stroke_m": float(np.max(cyl_stroke_arr)),
    }
