"""ArenaNet: Multi-Scale Body-Graph + Cross-Limb Attention Residual Network in Turing AbstractTensor.

Competes head-to-head against the opponent's `nerves.Mind` + `winners.py` on the exact same
unmodified compiled LLVM physics plant.

Key architectural advances over `nerves.Mind`:
1. Direct Vestibular & Centroidal Broadcast: every active joint immediately receives global
   CoM velocity, centroidal angular velocity, chest/pelvis upright error, DCM margin, and
   its own axis alignment with the balance crisis (zero hop delay).
2. Direct 1-Hop Cross-Limb Group Attention (`G = 8` anatomical limb groups): left leg,
   right leg, front/back legs, trunk, head/neck, and free left/right arms/wings/tail attend
   directly to one another in 1 hop instead of diluting through a 72-node root bottleneck.
3. Rate-Matched Smooth Residual Control over `MomentumWBC`: runs at 60 Hz (`EVERY = 4` ticks)
   and outputs smooth strategic WBC residuals (`delta_f_xz`, `delta_h_dot`, `delta_crouch`,
   `delta_step_xz`) plus per-joint residual feedforward torque `delta_tau` BEFORE the
   muscle-activation low-pass filter (zero-initialized -> starts at 100% WBC performance).
4. Compiled to Native LLVM via Turing's `AbstractTensor` + `learning_chips.assemble_forward`,
   with full-network rank-2 LoRA adaptation across EVERY layer (not 48 frozen-backbone scalars).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import aware, law
from .momentum_wbc import MomentumWBC, WBCConfig
from .reflex import _Plain, _importable, chips_directory

NODES = 72
GROUPS = 8
FEATURES = 32
HIDDEN = 32
OUT_DIM = 9
EVERY = 4  # 60 Hz rate-matched residual update (vs opponent's 30 Hz ZOH)
ATTN_SCALE = 0.25

# All weight matrices adapted via low-rank LoRA during full-network evolution (plus full O head)
LORA_KEYS = (
    "E",
    "N1", "U1", "D1", "Q1", "K1", "V1", "L1", "W1",
    "N2", "U2", "D2", "Q2", "K2", "V2", "L2", "W2",
)
LORA_RANK = 2


def forward(
    x, near, up, down, pool_g, bcast_g, col_g, row_g, mask,
    E,
    S1, G1, N1, U1, D1, I1, Q1, K1, V1, L1, W1,
    S2, G2, N2, U2, D2, I2, Q2, K2, V2, L2, W2,
    O,
):
    """Pure Turing AbstractTensor forward pass: `(72, 32) -> (72, 9)`.

    Uses only `@`, `tanh`, `exp`, `/`, `+`, `*`, `transpose` so Turing lowers and compiles
    the entire multi-scale body-graph + cross-limb attention network into one native LLVM DLL.
    """
    e = (x @ E).tanh()

    # Block 1: Anatomical gated MPNN + 1-hop cross-limb group self-attention
    m1 = (e @ S1).tanh() * (e @ G1).tanh()
    a1 = (near @ m1) @ N1 + (up @ m1) @ U1 + (down @ m1) @ D1 + e @ I1
    z1 = pool_g @ e
    q1 = (z1 @ Q1).tanh()
    k1 = (z1 @ K1).tanh()
    v1 = z1 @ V1
    att1 = ((q1 @ k1.transpose(0, 1)) * ATTN_SCALE).exp()
    att1 = att1 / ((att1 @ col_g) @ row_g)
    c1 = (bcast_g @ (att1 @ v1)) @ L1
    e = e + (a1 + c1).tanh() @ W1

    # Block 2: Second multi-scale exchange
    m2 = (e @ S2).tanh() * (e @ G2).tanh()
    a2 = (near @ m2) @ N2 + (up @ m2) @ U2 + (down @ m2) @ D2 + e @ I2
    z2 = pool_g @ e
    q2 = (z2 @ Q2).tanh()
    k2 = (z2 @ K2).tanh()
    v2 = z2 @ V2
    att2 = ((q2 @ k2.transpose(0, 1)) * ATTN_SCALE).exp()
    att2 = att2 / ((att2 @ col_g) @ row_g)
    c2 = (bcast_g @ (att2 @ v2)) @ L2
    e = e + (a2 + c2).tanh() @ W2

    return (e @ O).tanh() * mask


def weight_shapes() -> dict[str, tuple[int, int]]:
    sq = {
        f"{name}{blk}": (HIDDEN, HIDDEN)
        for blk in (1, 2)
        for name in ("S", "G", "N", "U", "D", "I", "Q", "K", "V", "L", "W")
    }
    return {"E": (FEATURES, HIDDEN), **sq, "O": (HIDDEN, OUT_DIM)}


def fresh_weights(seed: int = 0) -> dict[str, np.ndarray]:
    """Initialize backbone cleanly with ZERO output head `O` (exact WBC warm-start)."""
    r = np.random.default_rng(seed)
    w: dict[str, np.ndarray] = {}
    for name, shape in weight_shapes().items():
        if name == "O":
            w[name] = np.zeros(shape, dtype=float)
        elif name[0] in ("W", "L"):
            w[name] = r.normal(size=shape) * (0.15 / math.sqrt(shape[0]))
        else:
            w[name] = r.normal(size=shape) * (0.75 / math.sqrt(shape[0]))
    return w


def lora_param_count(rank: int = LORA_RANK) -> int:
    sh = weight_shapes()
    total = sh["O"][0] * sh["O"][1]
    for k in LORA_KEYS:
        m, n = sh[k]
        total += m * rank + rank * n
    return total


def unpack_lora_to_weights(
    base_weights: dict[str, np.ndarray],
    theta: np.ndarray,
    rank: int = LORA_RANK,
    lora_scale: float = 0.25,
    head_scale: float = 0.35,
) -> dict[str, np.ndarray]:
    """Apply full-network rank-`rank` LoRA + full head `O` from a flat parameter vector `theta`."""
    sh = weight_shapes()
    out = {k: v.copy() for k, v in base_weights.items()}
    pos = 0
    # Full head O
    om, on = sh["O"]
    o_size = om * on
    out["O"] = out["O"] + head_scale * theta[pos : pos + o_size].reshape(om, on)
    pos += o_size
    # Rank-r LoRA across all backbone + attention layers
    for k in LORA_KEYS:
        m, n = sh[k]
        a_sz = m * rank
        b_sz = rank * n
        A = theta[pos : pos + a_sz].reshape(m, rank)
        pos += a_sz
        B = theta[pos : pos + b_sz].reshape(rank, n)
        pos += b_sz
        out[k] = out[k] + (lora_scale / math.sqrt(rank)) * (A @ B)
    return out


def plain_forward(feeds: dict[str, np.ndarray], weights: dict[str, np.ndarray]) -> np.ndarray:
    """Exact NumPy reference evaluation matching Turing LLVM `forward` to <1e-12."""
    as_p = lambda v: np.asarray(v, float).view(_Plain)
    args = {k: as_p(v) for k, v in feeds.items()}
    args.update({k: as_p(v) for k, v in weights.items()})
    return np.asarray(forward(**args), dtype=float)


def _example_feeds(seed: int = 1) -> dict[str, np.ndarray]:
    r = np.random.default_rng(seed)
    eye_n = np.eye(NODES, dtype=float)
    pool_g = np.zeros((GROUPS, NODES), dtype=float)
    bcast_g = np.zeros((NODES, GROUPS), dtype=float)
    for j in range(NODES):
        g = j % GROUPS
        pool_g[g, j] = 1.0
        bcast_g[j, g] = 1.0
    pool_g /= np.maximum(pool_g.sum(axis=1, keepdims=True), 1.0)
    return {
        "x": r.normal(size=(NODES, FEATURES)),
        "near": eye_n,
        "up": eye_n,
        "down": eye_n,
        "pool_g": pool_g,
        "bcast_g": bcast_g,
        "col_g": np.ones((GROUPS, 1), dtype=float),
        "row_g": np.ones((1, GROUPS), dtype=float),
        "mask": np.ones((NODES, OUT_DIM), dtype=float),
    }


_ARENA_CHIP_CACHE = None


def compile_arenanet_native():
    """Compile and cache ArenaNet's full forward graph (MPNN + Cross-Limb Attention) to LLVM."""
    global _ARENA_CHIP_CACHE
    if _ARENA_CHIP_CACHE is not None:
        return _ARENA_CHIP_CACHE
    law.turing()
    _importable()
    from learning_chips import Network, Port, assemble_forward

    ports = [
        Port("x", (NODES, FEATURES)),
        Port("near", (NODES, NODES)),
        Port("up", (NODES, NODES)),
        Port("down", (NODES, NODES)),
        Port("pool_g", (GROUPS, NODES)),
        Port("bcast_g", (NODES, GROUPS)),
        Port("col_g", (GROUPS, 1)),
        Port("row_g", (1, GROUPS)),
        Port("mask", (NODES, OUT_DIM)),
        *(Port(name, shape, True) for name, shape in weight_shapes().items()),
    ]
    net = Network("creature_arena_net_v1", forward, tuple(ports))
    w1, w2 = fresh_weights(1), fresh_weights(2)
    w1["O"][:] = 0.05
    w2["O"][:] = -0.05
    examples = [{**_example_feeds(1), **w1}, {**_example_feeds(2), **w2}]
    _ARENA_CHIP_CACHE = assemble_forward(net, examples, chips_directory())
    return _ARENA_CHIP_CACHE


def build_body_topology(wbc: MomentumWBC) -> dict[str, np.ndarray]:
    """Construct species-specific anatomical graph matrices & 8 limb-group attention maps."""
    s = wbc.one.spans
    n = wbc.n_act
    parent = s["before"][:n].astype(int) - 1  # -1 = root/hips

    # 1. Anatomical propagation matrices (near, up, down) over NODES=72
    fall = np.zeros((NODES, NODES), dtype=float)
    for i in range(n):
        j, dec = parent[i], 1.0
        while j >= 0:
            fall[i, j] = dec
            j, dec = parent[j], dec * 0.8
    near = ((fall == 1.0) | (fall.T == 1.0)).astype(float)
    for i in range(n):
        near[i, i] = 0.5
    row_norm = lambda a: a / np.maximum(a.sum(axis=1, keepdims=True), 1.0)
    near_m = row_norm(near)
    up_m = row_norm(fall.T)
    down_m = row_norm(fall)

    # 2. 8 Anatomical Limb Groups:
    #    0=trunk, 1=head/neck, 2..5=legs 1..4 (mod 4), 6=free-left, 7=free-right
    free_pivot = s["free_pivot"].reshape(wbc.F, 3)
    hips_x = float(s["hips"][0])
    pool_g = np.zeros((GROUPS, NODES), dtype=float)
    bcast_g = np.zeros((NODES, GROUPS), dtype=float)
    for i in range(n):
        if wbc.leg_of[i] > 0:
            g = 2 + ((int(wbc.leg_of[i]) - 1) % 4)
        elif wbc.neck_mask[i]:
            g = 1
        elif wbc.trunk_mask[i]:
            g = 0
        else:
            side_x = float(free_pivot[6 + i, 0] - hips_x)
            g = 6 if side_x >= 0.0 else 7
        pool_g[g, i] = 1.0
        bcast_g[i, g] = 1.0
    pool_g = pool_g / np.maximum(pool_g.sum(axis=1, keepdims=True), 1.0)

    mask = np.zeros((NODES, OUT_DIM), dtype=float)
    mask[:n, :] = 1.0

    # Precomputed static joint descriptors
    weight_scale = max(wbc.mg * wbc.tall, 1e-6)
    static_desc = np.zeros((n, 6), dtype=float)
    static_desc[:, 0] = wbc.q_range
    static_desc[:, 1] = np.log(np.maximum(wbc.peak / weight_scale, 1e-4))
    static_desc[:, 2] = np.log(np.maximum(wbc.stiffness / weight_scale, 1e-4))
    static_desc[:, 3] = wbc.leg_mask.astype(float)
    static_desc[:, 4] = wbc.trunk_mask.astype(float)
    static_desc[:, 5] = wbc.free_limb_mask.astype(float)

    return {
        "near": near_m,
        "up": up_m,
        "down": down_m,
        "pool_g": pool_g,
        "bcast_g": bcast_g,
        "col_g": np.ones((GROUPS, 1), dtype=float),
        "row_g": np.ones((1, GROUPS), dtype=float),
        "mask": mask,
        "static_desc": static_desc,
    }


def extract_features(wbc: MomentumWBC, st: dict, static_desc: np.ndarray) -> np.ndarray:
    """Build `(72, 32)` scale-invariant proprioceptive + direct vestibular broadcast features."""
    s = wbc.one.spans
    n = wbc.n_act
    x = np.zeros((NODES, FEATURES), dtype=float)

    q = s["q"][:n]
    qd = s["v"][6 : 6 + n]
    R_yaw = st["R_yaw"]  # world-from-local yaw; R_yaw.T maps world -> root yaw frame
    Rt = R_yaw.T

    # Local-frame global vestibular/centroidal broadcast (14 dims)
    v_loc = np.arcsinh((Rt @ st["v_com"]) / max(wbc.beat, 1e-4))
    w_loc = np.arcsinh((Rt @ st["w_com"]) * wbc.beat)
    ec_loc = np.clip(Rt @ st["e_chest"], -2.0, 2.0)
    ep_loc = np.clip(Rt @ st["e_pelvis"], -2.0, 2.0)
    dcm_rel = np.array([st["dcm_xz"][0] - st["sup_center"][0], 0.0, st["dcm_xz"][1] - st["sup_center"][1]])
    dcm_loc = np.clip((Rt @ dcm_rel)[[0, 2]] / max(wbc.tall, 1e-4), -3.0, 3.0)
    vestib = np.concatenate([v_loc, w_loc, ec_loc, ep_loc, dcm_loc])  # (14,)

    # Per-joint proprioception (12 dims)
    is_sw = ((wbc.step_phase == "swing") & (wbc.leg_of == wbc.step_foot)).astype(float)
    x[:n, 0] = np.clip((q - wbc.q0) / wbc.q_range, -2.0, 2.0)
    x[:n, 1] = np.clip((q - wbc.lower) / wbc.q_range, -1.0, 2.0)
    x[:n, 2] = np.clip((wbc.upper - q) / wbc.q_range, -1.0, 2.0)
    x[:n, 3] = np.arcsinh(qd * wbc.beat)
    x[:n, 4] = np.clip(wbc.tau_act / np.maximum(wbc.peak, 1e-6), -2.0, 2.0)
    x[:n, 5:11] = static_desc
    x[:n, 11] = is_sw

    # Broadcast vestibular state directly to EVERY active joint (14 dims: 12..25)
    x[:n, 12:26] = vestib[None, :]

    # Joint-specific geometric crisis projections (6 dims: 26..31)
    u = s["free_axis"].reshape(wbc.F, 3)[6 : 6 + n]
    qp = s["free_pivot"].reshape(wbc.F, 3)[6 : 6 + n]
    e_body = wbc.cfg.chest_weight * st["e_chest"] + (1.0 - wbc.cfg.chest_weight) * st["e_pelvis"]
    x[:n, 26] = np.clip(u @ e_body, -2.0, 2.0)
    x[:n, 27] = np.arcsinh((u @ st["w_com"]) * wbc.beat)
    rel_pos_loc = ((qp - st["x_com"][None, :]) @ R_yaw) / max(wbc.tall, 1e-4)  # Rt @ rel = rel @ R_yaw
    x[:n, 28:31] = np.clip(rel_pos_loc, -3.0, 3.0)
    x[:n, 31] = float(np.clip(st["margin"] / max(wbc.tall, 1e-4), -2.0, 3.0))
    return x


class ArenaNetPolicy:
    """Rate-matched residual neural policy driving `MomentumWBC` via native LLVM or NumPy."""

    def __init__(
        self,
        wbc: MomentumWBC,
        weights: dict[str, np.ndarray],
        *,
        use_native_llvm: bool = True,
        tau_scale: float = 0.30,
        f_scale: float = 0.35,
        h_scale: float = 0.25,
        crouch_scale: float = 0.35,
        step_scale: float = 0.12,
    ):
        self.wbc = wbc
        self.weights = {k: np.ascontiguousarray(v, dtype=float) for k, v in weights.items()}
        self.topo = build_body_topology(wbc)
        self.static_desc = self.topo.pop("static_desc")
        self.tau_scale = tau_scale
        self.f_scale = f_scale
        self.h_scale = h_scale
        self.crouch_scale = crouch_scale
        self.step_scale = step_scale
        self.cached: dict = {}
        self.ticks = 0

        self._native_run = None
        self._native_out_id = None
        self._x_buf = np.zeros((NODES, FEATURES), dtype=float)
        if use_native_llvm:
            try:
                from src.compiler.ssa_llvm_backend import prepare_artifact_execution

                chip = compile_arenanet_native()
                feeds_dict = {"x": self._x_buf, **self.topo, **self.weights}
                feed_map = {
                    chip.native.input_value_ids[k]: feeds_dict[k]
                    for k in chip.native.input_value_ids
                    if k in feeds_dict
                }
                self._native_run = prepare_artifact_execution(chip.native.artifact, feed_map)
                self._native_out_id = chip.native.output_value_ids[0]
            except Exception:
                self._native_run = None

    def infer(self, x: np.ndarray) -> np.ndarray:
        if self._native_run is not None:
            self._x_buf[:] = x
            return np.asarray(self._native_run.run().buffers[self._native_out_id], dtype=float)
        return plain_forward({"x": x, **self.topo}, self.weights)

    def __call__(self, wbc: MomentumWBC, st: dict) -> dict:
        if self.ticks % EVERY == 0 or not self.cached:
            x = extract_features(wbc, st, self.static_desc)
            out = self.infer(x)  # (72, 9)
            n = wbc.n_act
            delta_tau = self.tau_scale * wbc.peak * out[:n, 0]
            strat = out[:n, 1:9].mean(axis=0)  # (8,) in (-1, 1)
            R_yaw = st["R_yaw"]
            f_loc = np.array([strat[0], 0.0, strat[1]], dtype=float) * self.f_scale
            f_world = R_yaw @ f_loc
            h_world = R_yaw @ (strat[2:5] * self.h_scale)
            crouch_d = float(strat[5] * self.crouch_scale)
            step_loc = np.array([strat[6], 0.0, strat[7]], dtype=float) * (self.step_scale * wbc.tall)
            step_world = R_yaw @ step_loc
            self.cached = {
                "delta_f_xz": np.array([f_world[0], f_world[2]], dtype=float),
                "delta_h_dot": h_world,
                "delta_crouch": crouch_d,
                "delta_step_xz": np.array([step_world[0], step_world[2]], dtype=float),
                "delta_tau": delta_tau,
            }
        self.ticks += 1
        return self.cached


class ArenaController:
    """Combined `MomentumWBC + ArenaNetPolicy` controller matching `arena_bench` interface."""

    def __init__(
        self,
        one,
        wbc_cfg: WBCConfig,
        weights: dict[str, np.ndarray],
        *,
        use_native_llvm: bool = True,
    ):
        self.wbc = MomentumWBC(one, wbc_cfg)
        self.policy = ArenaNetPolicy(self.wbc, weights, use_native_llvm=use_native_llvm)
        self.wbc.residual_hook = self.policy

    def act(self, one) -> None:
        self.wbc.act(one)

    @classmethod
    def from_checkpoint(cls, one, path: Path, *, use_native_llvm: bool = True) -> "ArenaController":
        z = np.load(path, allow_pickle=True)
        cfg_dict = json.loads(str(z["wbc_cfg_json"].item()))
        valid = {k: v for k, v in cfg_dict.items() if k in WBCConfig.__dataclass_fields__}
        cfg = WBCConfig(**valid)
        cfg.use_native_llvm = use_native_llvm
        weights = {k[2:]: np.array(z[k], dtype=float) for k in z.files if k.startswith("w_")}
        return cls(one, cfg, weights, use_native_llvm=use_native_llvm)

    @staticmethod
    def save_checkpoint(path: Path, wbc_cfg: WBCConfig, weights: dict[str, np.ndarray], meta: dict | None = None) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {f"w_{k}": np.asarray(v, dtype=float) for k, v in weights.items()}
        payload["wbc_cfg_json"] = np.array(json.dumps(wbc_cfg.__dict__))
        if meta is not None:
            payload["meta_json"] = np.array(json.dumps(meta))
        np.savez(path, **payload)
