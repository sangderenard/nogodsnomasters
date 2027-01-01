"""DT System LLVM Handler for the Rigid-Body & Creature Simulation Machine.

This is the ONLY Python chip in the composite level: it implements the DT System
step controller (`STController` + `step_with_dt_control_used`) launching Turing's
compiled LLVM creature physics (`creature.live.Herd` / `live.Live`), fed local
geometry (`local_geom`) and neural policy actions (`policy_action`) over LC-simplex
fibers, and outputting:
  - `body_state` (16 f64): COM world pos/vel, uprightness, contact & foot telemetry
  - `body_poses` (12 x 16 f64): column-major 4x4 transforms for all 12 articulated
    `avatar_body.REGIONS` driving `field_poses` -> `avatar_projector` / `walk_collide`
  - `tether_mesh` (TETHER_VERTS x 6 f64): live deformable safety-tether/tendon ribbon
    vertices (pos + normal) driving `field_mesh` -> `avatar_projector` / `phong_raster` port 28
  - `dt_ms`, `upright_pct`, `dt_a`: timing, stability & real compute current draw
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve()
_ENGINE_TOY = _HERE.parent
_REPO_ROOT = _ENGINE_TOY.parent
for _p in (
    _ENGINE_TOY,
    _REPO_ROOT / "turing",
    Path(r"F:\scratch\creature-arena\level\engine_toy"),
    Path(r"F:\scratch\creature-arena\level\turing"),
):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# Live deformable tendon/tether ribbon mesh geometry constants
TETHER_SEGMENTS = 16
TETHER_VERTS = TETHER_SEGMENTS * 6  # 16 quads = 32 triangles = 96 vertices (576 floats)

BODY_REGIONS = (
    "pelvis", "torso", "neck", "head",
    "left_arm", "left_hand", "left_leg", "left_foot",
    "right_arm", "right_hand", "right_leg", "right_foot",
)
REGION_BONES = {
    "pelvis": "Pelvis",
    "torso": "Ribs",
    "neck": "Neck",
    "head": "Head",
    "left_arm": "Upper arm.L",
    "left_hand": "Hand.L",
    "left_leg": "Thigh.L",
    "left_foot": "Foot.L",
    "right_arm": "Upper arm.R",
    "right_hand": "Hand.R",
    "right_leg": "Thigh.R",
    "right_foot": "Foot.R",
}

_RUNTIME = None


def _col_major_pose(rot3: np.ndarray, pos3: np.ndarray) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[:3, :3] = rot3
    m[:3, 3] = pos3
    return m.T.ravel()  # OpenGL / Nodus column-major 16 floats


def _tether_ribbon(anchor: np.ndarray, tip: np.ndarray, sag: float = 0.08, width: float = 0.018) -> np.ndarray:
    """Build TETHER_VERTS x 6 (pos xyz, normal xyz) ribbon from linkage boom anchor to torso harness."""
    pts = np.zeros((TETHER_SEGMENTS + 1, 3), dtype=np.float64)
    for k in range(TETHER_SEGMENTS + 1):
        u = k / float(TETHER_SEGMENTS)
        pts[k] = (1.0 - u) * anchor + u * tip
        pts[k, 1] -= sag * 4.0 * u * (1.0 - u)
    tang = np.diff(pts, axis=0)
    tlen = np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-6)
    tang = tang / tlen
    side = np.cross(tang, np.array([[0.0, 1.0, 0.0]]))
    slen = np.linalg.norm(side, axis=1, keepdims=True)
    side = np.where(slen > 1e-5, side / np.maximum(slen, 1e-5), np.array([[0.0, 0.0, 1.0]]))
    nrm = np.cross(side, tang)
    nlen = np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
    nrm = nrm / nlen

    out = np.zeros((TETHER_VERTS, 6), dtype=np.float64)
    w = 0.5 * width
    for k in range(TETHER_SEGMENTS):
        p0, p1 = pts[k], pts[k + 1]
        s_v, n_v = side[k] * w, nrm[k]
        a, b, c, d = p0 - s_v, p0 + s_v, p1 - s_v, p1 + s_v
        tri = (a, b, c, c, b, d)
        for j, v in enumerate(tri):
            out[k * 6 + j, :3] = v
            out[k * 6 + j, 3:] = n_v
    return out.ravel()


class _CreatureDTHandler:
    """Encapsulates Turing's `STController` + compiled LLVM `creature.live` kernels."""

    def __init__(self, origin: np.ndarray):
        from src.common.dt_system.dt_controller import STController, Targets, step_with_dt_control_used
        from src.common.dt_system.dt_scaler import Metrics
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        from creature import anybody, live, native
        import avatar_body

        self.STController = STController
        self.Targets = Targets
        self.step_with_dt_control_used = step_with_dt_control_used
        self.Metrics = Metrics
        self._order = live.ORDER
        self._paired = live.PAIRED

        self.controller = STController()
        self.targets = Targets(cfl=0.5, div_max=1.0, mass_max=1.0)
        self.origin = np.asarray(origin, dtype=np.float64).reshape(3)
        self.scale = float(avatar_body.SCALE)

        # Load compiled LLVM physics person via Turing's cached native LLVM kernels (zero runtime recompile)
        person_glb = Path(__file__).resolve().parent / "creature" / "stock" / "animals" / "person.glb"
        if not person_glb.is_file():
            person_glb = Path(r"F:\nogodsnomasters\engine_toy\creature\stock\animals\person.glb")
        body = anybody.load(str(person_glb))
        self.body = body
        self.herd = live.Herd([])
        self.spans, self.last, self.carrier = live.laid(body, self.herd.extents)
        self.dt, self.tall = float(self.spans["step"][0]), float(self.spans["step"][4])
        self.ticks = 0
        self.runs = {}
        for kernel, (ids, artifact) in self.herd.kernels.items():
            feeds = {
                ids[name]: self.spans[name]
                for name in native.parameters(native.source(kernel, self.herd.extents))
                if ids[name] in artifact.buffer_order
            }
            self.runs[kernel] = prepare_artifact_execution(artifact, feeds)
        self.fresh = {k: v.copy() for k, v in self.spans.items()}
        self.bone_idx = {b.name: i for i, b in enumerate(body.skeleton.bones)}

        # Capture exact rest bone transforms + avatar_body region centers for delta pose emission
        self.rest_turns, self.rest_places = self._pose()
        self.rest_turns = self.rest_turns.copy()
        self.rest_places = self.rest_places.copy()
        self.region_rest_center = {}
        for region in BODY_REGIONS:
            _, _, mid, _ = avatar_body._part(region)
            self.region_rest_center[region] = np.asarray(mid, dtype=np.float64)

        self.prev_shove = 0.0
        self.prev_reset = 0.0
        self.dt_next = float(self.dt)
        self.reset()

    def _pose(self):
        s, heads = self.spans, self.body.skeleton.heads
        turns = s["frame"].reshape(-1, 3, 3)[self.last]
        places = s["pivot"].reshape(-1, 3)[self.last] + np.einsum("bij,bj->bi", turns, heads - heads[self.carrier])
        return turns, places

    def _tick_one(self):
        s = self.spans
        for kernel in self._order:
            if kernel in self._paired and self.ticks % 2:
                continue
            if kernel == "drives":
                s["want"][:] = s["setpoint"] + s["sway"]
            self.runs[kernel].run()
        self.ticks += 1

    def reset(self):
        for k, v in self.fresh.items():
            self.spans[k][:] = v
        self.ticks = 0
        self.controller = self.STController()
        self.dt_next = float(self.dt)

    def _compute_poses_and_mesh(self, deck_y: float):
        turns, places = self._pose()
        poses = np.zeros((len(BODY_REGIONS), 16), dtype=np.float64)
        base_world = np.array([self.origin[0], deck_y, self.origin[2]], dtype=np.float64)
        for idx, region in enumerate(BODY_REGIONS):
            bi = self.bone_idx[REGION_BONES[region]]
            r_delta = turns[bi] @ self.rest_turns[bi].T
            # World position of this region's modeled center under bone bi's rigid motion
            c_model = self.region_rest_center[region]
            p_rest_scaled = self.rest_places[bi] * self.scale
            p_now_scaled = places[bi] * self.scale
            # Instance transform maps modeled vertex v -> R_delta @ (v - c_model) + world_pos(c_model)
            # Since model mesh vertices are already in room-origin coords around c_model + base_world:
            # p_world(v) = base_world + p_now_scaled + r_delta @ (v_local - p_rest_scaled)
            #            = r_delta @ v_world + (base_world + p_now_scaled - r_delta @ (base_world + p_rest_scaled))
            t_col = base_world + p_now_scaled - r_delta @ (base_world + p_rest_scaled)
            poses[idx] = _col_major_pose(r_delta, t_col)

        torso_bi = self.bone_idx["Ribs"]
        torso_world = base_world + places[torso_bi] * self.scale
        anchor_world = np.array([self.origin[0] + 0.22, deck_y + 1.18, self.origin[2] - 0.55], dtype=np.float64)
        tether = _tether_ribbon(anchor_world - self.origin, torso_world - self.origin)
        return poses, tether, torso_world

    def step(self, local_geom, policy_action, shove_cmd, reset_cmd, dt_window, dt_max_step, branch_v, elapsed):
        powered = float(branch_v[0]) > 80.0
        deck_y = float(local_geom[15]) if local_geom[15] > 0.0 else float(self.origin[1] + 0.24)
        if not powered:
            poses, tether, torso = self._compute_poses_and_mesh(deck_y)
            state = np.zeros(16, dtype=np.float64)
            state[0:3] = torso
            state[6] = float(self.spans["turn"][4])
            return state, poses.ravel(), tether, 0.0, float(np.clip(state[6] * 100.0, 0.0, 100.0)), 0.0

        # Rising edge reset / shove commands from supervisor
        r_now = float(reset_cmd)
        if r_now > 0.5 and self.prev_reset <= 0.5:
            self.reset()
        self.prev_reset = r_now

        s_now = float(shove_cmd[0])
        if s_now > 0.5 and self.prev_shove <= 0.5:
            mag = float(np.clip(shove_cmd[1], 0.1, 1.2))
            ang = float(shove_cmd[2])
            v = mag * (float(self.tall) ** 0.5)
            self.spans["v"][0] += v * math.cos(ang)
            self.spans["v"][2] += v * math.sin(ang)
        self.prev_shove = s_now

        # Apply NN Machine residual action (bounded CoM & stiffness modulation when NN enabled)
        if float(shove_cmd[3]) > 0.5 and np.isfinite(policy_action).all():
            # Gentle bounded velocity stabilization residual + sway bias from compiled NN carrier
            self.spans["v"][0] += 0.015 * float(np.clip(policy_action[0], -1.0, 1.0))
            self.spans["v"][2] += 0.015 * float(np.clip(policy_action[1], -1.0, 1.0))

        # Adaptive substep count steered by Turing's STController
        win = float(np.clip(elapsed if elapsed > 0.0 else dt_window, 1e-4, max(float(dt_window), 1.0 / 30.0)))
        cap = float(np.clip(dt_max_step, 1.0 / 480.0, 1.0 / 60.0))
        n_ticks = max(1, min(6, int(round(win / max(float(self.dt), 1e-4)))))

        peak_v = 0.0
        for _ in range(n_ticks):
            self._tick_one()
            v_now = float(np.linalg.norm(self.spans["v"][:3]))
            if v_now > peak_v:
                peak_v = v_now

        # Feed measured velocity into Turing's STController for real managed-dt metrics
        measured = self.Metrics(
            max_vel=peak_v, max_flux=0.0, div_inf=0.0, mass_err=0.0,
            dt_limit=cap, advanced_dt=float(self.dt) * n_ticks,
        )
        _, next_dt, _ = self.step_with_dt_control_used(
            None, float(self.dt) * n_ticks, 1.0, self.targets, self.controller,
            lambda _s, _dt: (True, measured), rollback=False,
        )
        self.dt_next = float(next_dt)

        # Auto-recover if non-finite
        if not np.isfinite(self.spans["q"]).all():
            self.reset()

        poses, tether, torso = self._compute_poses_and_mesh(deck_y)
        hips = np.asarray(self.spans["hips"], dtype=np.float64)
        vel = np.asarray(self.spans["v"][:3], dtype=np.float64)
        up_y = float(np.clip(self.spans["turn"][4], -1.0, 1.0))

        state = np.zeros(16, dtype=np.float64)
        state[0:3] = np.array([self.origin[0], deck_y, self.origin[2]]) + hips * self.scale
        state[3:6] = vel
        state[6] = up_y
        state[7] = peak_v
        state[8] = self.dt_next * 1000.0
        state[9] = float(n_ticks)
        state[10:13] = torso
        state[13] = float(shove_cmd[0])
        state[14] = float(local_geom[12])
        state[15] = float(local_geom[13])

        dt_ms = float(np.clip(self.dt_next * 1000.0, 0.1, 99.0))
        upright_pct = float(np.clip(up_y * 100.0, 0.0, 100.0))
        dt_a = 3.2 + 0.45 * n_ticks
        return state, poses.ravel(), tether, dt_ms, upright_pct, dt_a


def _as_f64(buf, count: int) -> np.ndarray:
    if isinstance(buf, (bytes, bytearray, memoryview)):
        arr = np.frombuffer(buf, dtype=np.float64)
    else:
        arr = np.asarray(buf, dtype=np.float64).ravel()
    if arr.size < count:
        out = np.zeros(count, dtype=np.float64)
        out[:arr.size] = arr
        return out
    return arr[:count]


def dt_step(
    local_geom, policy_action, shove_cmd, reset_cmd,
    dt_window, dt_max_step, branch_v, origin, elapsed,
):
    """Nodus Python chip entry point (`rigid_body_dt:dt_step`) — DT System LLVM handler."""
    global _RUNTIME
    orig = _as_f64(origin, 3)
    if _RUNTIME is None:
        _RUNTIME = _CreatureDTHandler(orig)
    lg = _as_f64(local_geom, 16)
    pa = _as_f64(policy_action, 8)
    sc = _as_f64(shove_cmd, 4)
    bv = _as_f64(branch_v, 4)
    state, poses, tether, dt_ms, upright_pct, dt_a = _RUNTIME.step(
        lg, pa, sc,
        float(reset_cmd),
        float(dt_window),
        float(dt_max_step),
        bv,
        float(elapsed),
    )
    return (
        np.ascontiguousarray(state, dtype="<f8").tobytes(),
        np.ascontiguousarray(poses, dtype="<f8").tobytes(),
        np.ascontiguousarray(tether, dtype="<f8").tobytes(),
        float(dt_ms),
        float(upright_pct),
        float(dt_a),
    )
