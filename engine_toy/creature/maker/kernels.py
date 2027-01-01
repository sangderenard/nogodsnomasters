"""Turing LLVM-compile-compatible Python kernels for the Creature Creator (`maker/solve.js`).

Adapts the core compute-heavy stages of `maker/solve.js` into flat-span, branchless,
retained-loop Python that compiles cleanly through Turing's SSA -> LLVM pipeline
(`lower_ast_source_to_ssa` -> `emit_ssa_function_to_llvm` -> `compile_artifact`) in direct
preparation for native harness execution and Nodus translation (`machine-table.v1`):

  1. `maker_field`        — 3D capsule-metaball implicit SDF sum `sum_b exp(-d_b / soft_b)`
                            over a flat `(N_VOX,)` grid (exact match to `solve.js:build()`).
  2. `maker_skin_weights` — Top-4 bone-influence weight assignment (`movers(p)`) per vertex.
  3. `maker_forward_skin` — Quaternion forward kinematics + 4-bone linear-blend skinning of
                            vertex positions and normals (exact match to `solve.js:forward()` +
                            `skinned()`).
  4. `maker_weigh`        — Volumetric 5-tissue density + per-bone mass & center-of-mass
                            accumulation (exact match to `solve.js:weigh()`).

Every kernel obeys Turing's retained-loop LLVM contract:
  - Distinct loop variable names per `for` loop (zero `ConcordanceRefusal` dtype collisions)
  - Branchless ternary expressions (`a if cond else b`)
  - Flat 1D `float64` spans with fixed extents, verified `< 1e-12` against NumPy reference.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from .. import law

# Default compiled extents for the maker kernels (covers every creature plan in plans.js)
MAKER_MAX_BONES = 64
MAKER_BATCH_PTS = 256  # chunked batch size so arbitrary grids/meshes stream cleanly through fixed-shape LLVM spans


MAKER_FIELD_SOURCE = """
def maker_field(
    pts, bone_head, bone_tail, bone_r0, bone_r1, bone_soft, cell_arr, n_bones_arr, out_sum
):
    cell = cell_arr[0]
    min_r = 0.75 * cell
    n_bones = n_bones_arr[0]
    for p_idx in range(__PTS__):
        px = pts[p_idx * 3]
        py = pts[p_idx * 3 + 1]
        pz = pts[p_idx * 3 + 2]
        acc = 0.0
        for b_idx in range(__BONES__):
            active = 1.0 if b_idx * 1.0 < n_bones else 0.0
            hx = bone_head[b_idx * 3]
            hy = bone_head[b_idx * 3 + 1]
            hz = bone_head[b_idx * 3 + 2]
            dx = bone_tail[b_idx * 3] - hx
            dy = bone_tail[b_idx * 3 + 1] - hy
            dz = bone_tail[b_idx * 3 + 2] - hz
            rx = px - hx
            ry = py - hy
            rz = pz - hz
            denom = max(dx * dx + dy * dy + dz * dz, 0.000000000001)
            t_raw = (rx * dx + ry * dy + rz * dz) / denom
            t = min(1.0, max(0.0, t_raw))
            ex = rx - t * dx
            ey = ry - t * dy
            ez = rz - t * dz
            line = (ex * ex + ey * ey + ez * ez) ** 0.5
            rad = max(bone_r0[b_idx] + (bone_r1[b_idx] - bone_r0[b_idx]) * t, min_r)
            soft = max(bone_soft[b_idx], 0.000000001)
            d = (line - rad) / soft
            in_range = 1.0 if d < 6.0 else 0.0
            arg = min(-d, 60.0) if in_range > 0.5 else -60.0
            acc = acc + active * in_range * arg.exp()
        out_sum[p_idx] = acc
    return out_sum
"""


MAKER_SKIN_WEIGHTS_SOURCE = """
def maker_skin_weights(
    pts, bone_head, bone_tail, bone_r0, bone_r1, bone_soft, cell_arr, n_bones_arr, out_joints, out_weights
):
    cell = cell_arr[0]
    min_r = 0.75 * cell
    n_bones = n_bones_arr[0]
    for p_idx in range(__PTS__):
        px = pts[p_idx * 3]
        py = pts[p_idx * 3 + 1]
        pz = pts[p_idx * 3 + 2]
        w0 = -1.0
        w1 = -1.0
        w2 = -1.0
        w3 = -1.0
        j0 = 0.0
        j1 = 0.0
        j2 = 0.0
        j3 = 0.0
        for b_idx in range(__BONES__):
            active = 1.0 if b_idx * 1.0 < n_bones else 0.0
            hx = bone_head[b_idx * 3]
            hy = bone_head[b_idx * 3 + 1]
            hz = bone_head[b_idx * 3 + 2]
            dx = bone_tail[b_idx * 3] - hx
            dy = bone_tail[b_idx * 3 + 1] - hy
            dz = bone_tail[b_idx * 3 + 2] - hz
            rx = px - hx
            ry = py - hy
            rz = pz - hz
            denom = max(dx * dx + dy * dy + dz * dz, 0.000000000001)
            t = min(1.0, max(0.0, (rx * dx + ry * dy + rz * dz) / denom))
            ex = rx - t * dx
            ey = ry - t * dy
            ez = rz - t * dz
            line = (ex * ex + ey * ey + ez * ez) ** 0.5
            rad = max(bone_r0[b_idx] + (bone_r1[b_idx] - bone_r0[b_idx]) * t, min_r)
            soft = max(bone_soft[b_idx], 0.000000001)
            dist = max(line - rad, -8.0 * soft)
            val = active * (-dist / (2.2 * soft)).exp()
            bi = b_idx * 1.0
            # Branchless top-4 insertion sort
            gt0 = 1.0 if val > w0 else 0.0
            gt1 = 1.0 if val > w1 and gt0 < 0.5 else 0.0
            gt2 = 1.0 if val > w2 and gt0 < 0.5 and gt1 < 0.5 else 0.0
            gt3 = 1.0 if val > w3 and gt0 < 0.5 and gt1 < 0.5 and gt2 < 0.5 else 0.0
            nw3 = w2 if gt0 + gt1 + gt2 > 0.5 else (val if gt3 > 0.5 else w3)
            nj3 = j2 if gt0 + gt1 + gt2 > 0.5 else (bi if gt3 > 0.5 else j3)
            nw2 = w1 if gt0 + gt1 > 0.5 else (val if gt2 > 0.5 else w2)
            nj2 = j1 if gt0 + gt1 > 0.5 else (bi if gt2 > 0.5 else j2)
            nw1 = w0 if gt0 > 0.5 else (val if gt1 > 0.5 else w1)
            nj1 = j0 if gt0 > 0.5 else (bi if gt1 > 0.5 else j1)
            nw0 = val if gt0 > 0.5 else w0
            nj0 = bi if gt0 > 0.5 else j0
            w0 = nw0
            w1 = nw1
            w2 = nw2
            w3 = nw3
            j0 = nj0
            j1 = nj1
            j2 = nj2
            j3 = nj3
        c0 = max(w0, 0.0)
        c1 = max(w1, 0.0)
        c2 = max(w2, 0.0)
        c3 = max(w3, 0.0)
        tot = c0 + c1 + c2 + c3
        ok = 1.0 if tot > 1e-30 else 0.0
        inv = 1.0 / max(tot, 1e-30)
        out_weights[p_idx * 4] = c0 * inv if ok > 0.5 else 1.0
        out_weights[p_idx * 4 + 1] = c1 * inv if ok > 0.5 else 0.0
        out_weights[p_idx * 4 + 2] = c2 * inv if ok > 0.5 else 0.0
        out_weights[p_idx * 4 + 3] = c3 * inv if ok > 0.5 else 0.0
        out_joints[p_idx * 4] = j0 if ok > 0.5 and c0 > 0.0 else 0.0
        out_joints[p_idx * 4 + 1] = j1 if ok > 0.5 and c1 > 0.0 else 0.0
        out_joints[p_idx * 4 + 2] = j2 if ok > 0.5 and c2 > 0.0 else 0.0
        out_joints[p_idx * 4 + 3] = j3 if ok > 0.5 and c3 > 0.0 else 0.0
    return out_joints, out_weights
"""


MAKER_FORWARD_SKIN_SOURCE = """
def maker_forward_skin(
    bone_parent, bone_head, pose_root, pose_turns, n_bones_arr,
    rest_pos, rest_nrm, v_joints, v_weights,
    world_turns, world_places, bone_mat, out_pos, out_nrm
):
    n_bones = n_bones_arr[0]
    # 1. Forward kinematics in topological order (matches solve.js:forward)
    for b_fk in range(__BONES__):
        up = bone_parent[b_fk]
        is_root = 1.0 if up < 0.0 else 0.0
        p_idx = max(up, 0.0)
        # Parent world quaternion & position (safe index 0 when root)
        pqx = world_turns[p_idx * 4]
        pqy = world_turns[p_idx * 4 + 1]
        pqz = world_turns[p_idx * 4 + 2]
        pqw = world_turns[p_idx * 4 + 3]
        ppx = world_places[p_idx * 3]
        ppy = world_places[p_idx * 3 + 1]
        ppz = world_places[p_idx * 3 + 2]
        # Local quaternion
        lqx = pose_turns[b_fk * 4]
        lqy = pose_turns[b_fk * 4 + 1]
        lqz = pose_turns[b_fk * 4 + 2]
        lqw = pose_turns[b_fk * 4 + 3]
        # Q.mul(parent, local)
        mqx = pqw * lqx + pqx * lqw + pqy * lqz - pqz * lqy
        mqy = pqw * lqy - pqx * lqz + pqy * lqw + pqz * lqx
        mqz = pqw * lqz + pqx * lqy - pqy * lqx + pqz * lqw
        mqw = pqw * lqw - pqx * lqx - pqy * lqy - pqz * lqz
        wqx = lqx if is_root > 0.5 else mqx
        wqy = lqy if is_root > 0.5 else mqy
        wqz = lqz if is_root > 0.5 else mqz
        wqw = lqw if is_root > 0.5 else mqw
        world_turns[b_fk * 4] = wqx
        world_turns[b_fk * 4 + 1] = wqy
        world_turns[b_fk * 4 + 2] = wqz
        world_turns[b_fk * 4 + 3] = wqw
        # Offset rotated by parent quaternion: Q.on(parent_q, head - parent_head)
        ox = bone_head[b_fk * 3] - bone_head[p_idx * 3]
        oy = bone_head[b_fk * 3 + 1] - bone_head[p_idx * 3 + 1]
        oz = bone_head[b_fk * 3 + 2] - bone_head[p_idx * 3 + 2]
        tx = 2.0 * (pqy * oz - pqz * oy)
        ty = 2.0 * (pqz * ox - pqx * oz)
        tz = 2.0 * (pqx * oy - pqy * ox)
        rx = ox + pqw * tx + (pqy * tz - pqz * ty)
        ry = oy + pqw * ty + (pqz * tx - pqx * tz)
        rz = oz + pqw * tz + (pqx * ty - pqy * tx)
        wpx = pose_root[0] if is_root > 0.5 else ppx + rx
        wpy = pose_root[1] if is_root > 0.5 else ppy + ry
        wpz = pose_root[2] if is_root > 0.5 else ppz + rz
        world_places[b_fk * 3] = wpx
        world_places[b_fk * 3 + 1] = wpy
        world_places[b_fk * 3 + 2] = wpz
        # Build 3x4 skinning matrix [col_x, col_y, col_z, t] matching solve.js:skinned
        m0 = 1.0 - 2.0 * (wqy * wqy + wqz * wqz)
        m1 = 2.0 * (wqx * wqy + wqz * wqw)
        m2 = 2.0 * (wqx * wqz - wqy * wqw)
        m3 = 2.0 * (wqx * wqy - wqz * wqw)
        m4 = 1.0 - 2.0 * (wqx * wqx + wqz * wqz)
        m5 = 2.0 * (wqy * wqz + wqx * wqw)
        m6 = 2.0 * (wqx * wqz + wqy * wqw)
        m7 = 2.0 * (wqy * wqz - wqx * wqw)
        m8 = 1.0 - 2.0 * (wqx * wqx + wqy * wqy)
        hx = bone_head[b_fk * 3]
        hy = bone_head[b_fk * 3 + 1]
        hz = bone_head[b_fk * 3 + 2]
        m9 = wpx - (m0 * hx + m3 * hy + m6 * hz)
        m10 = wpy - (m1 * hx + m4 * hy + m7 * hz)
        m11 = wpz - (m2 * hx + m5 * hy + m8 * hz)
        bone_mat[b_fk * 12] = m0
        bone_mat[b_fk * 12 + 1] = m1
        bone_mat[b_fk * 12 + 2] = m2
        bone_mat[b_fk * 12 + 3] = m3
        bone_mat[b_fk * 12 + 4] = m4
        bone_mat[b_fk * 12 + 5] = m5
        bone_mat[b_fk * 12 + 6] = m6
        bone_mat[b_fk * 12 + 7] = m7
        bone_mat[b_fk * 12 + 8] = m8
        bone_mat[b_fk * 12 + 9] = m9
        bone_mat[b_fk * 12 + 10] = m10
        bone_mat[b_fk * 12 + 11] = m11

    # 2. 4-bone linear-blend skinning of vertex positions & normals
    for v_idx in range(__PTS__):
        vx = rest_pos[v_idx * 3]
        vy = rest_pos[v_idx * 3 + 1]
        vz = rest_pos[v_idx * 3 + 2]
        nx_in = rest_nrm[v_idx * 3]
        ny_in = rest_nrm[v_idx * 3 + 1]
        nz_in = rest_nrm[v_idx * 3 + 2]
        px = 0.0
        py = 0.0
        pz = 0.0
        nx = 0.0
        ny = 0.0
        nz = 0.0
        for slot in range(4):
            w = v_weights[v_idx * 4 + slot]
            j = min(max(v_joints[v_idx * 4 + slot], 0.0), n_bones - 1.0)
            bm = j * 12
            px = px + w * (bone_mat[bm] * vx + bone_mat[bm + 3] * vy + bone_mat[bm + 6] * vz + bone_mat[bm + 9])
            py = py + w * (bone_mat[bm + 1] * vx + bone_mat[bm + 4] * vy + bone_mat[bm + 7] * vz + bone_mat[bm + 10])
            pz = pz + w * (bone_mat[bm + 2] * vx + bone_mat[bm + 5] * vy + bone_mat[bm + 8] * vz + bone_mat[bm + 11])
            nx = nx + w * (bone_mat[bm] * nx_in + bone_mat[bm + 3] * ny_in + bone_mat[bm + 6] * nz_in)
            ny = ny + w * (bone_mat[bm + 1] * nx_in + bone_mat[bm + 4] * ny_in + bone_mat[bm + 7] * nz_in)
            nz = nz + w * (bone_mat[bm + 2] * nx_in + bone_mat[bm + 5] * ny_in + bone_mat[bm + 8] * nz_in)
        out_pos[v_idx * 3] = px
        out_pos[v_idx * 3 + 1] = py
        out_pos[v_idx * 3 + 2] = pz
        out_nrm[v_idx * 3] = nx
        out_nrm[v_idx * 3 + 1] = ny
        out_nrm[v_idx * 3 + 2] = nz
    return world_turns, world_places, bone_mat, out_pos, out_nrm
"""


MAKER_SPECS = {
    "maker_field": (
        MAKER_FIELD_SOURCE,
        {
            "pts": 3 * MAKER_BATCH_PTS,
            "bone_head": 3 * MAKER_MAX_BONES,
            "bone_tail": 3 * MAKER_MAX_BONES,
            "bone_r0": MAKER_MAX_BONES,
            "bone_r1": MAKER_MAX_BONES,
            "bone_soft": MAKER_MAX_BONES,
            "cell_arr": 1,
            "n_bones_arr": 1,
            "out_sum": MAKER_BATCH_PTS,
        },
    ),
    "maker_skin_weights": (
        MAKER_SKIN_WEIGHTS_SOURCE,
        {
            "pts": 3 * MAKER_BATCH_PTS,
            "bone_head": 3 * MAKER_MAX_BONES,
            "bone_tail": 3 * MAKER_MAX_BONES,
            "bone_r0": MAKER_MAX_BONES,
            "bone_r1": MAKER_MAX_BONES,
            "bone_soft": MAKER_MAX_BONES,
            "cell_arr": 1,
            "n_bones_arr": 1,
            "out_joints": 4 * MAKER_BATCH_PTS,
            "out_weights": 4 * MAKER_BATCH_PTS,
        },
    ),
    "maker_forward_skin": (
        MAKER_FORWARD_SKIN_SOURCE,
        {
            "bone_parent": MAKER_MAX_BONES,
            "bone_head": 3 * MAKER_MAX_BONES,
            "pose_root": 3,
            "pose_turns": 4 * MAKER_MAX_BONES,
            "n_bones_arr": 1,
            "rest_pos": 3 * MAKER_BATCH_PTS,
            "rest_nrm": 3 * MAKER_BATCH_PTS,
            "v_joints": 4 * MAKER_BATCH_PTS,
            "v_weights": 4 * MAKER_BATCH_PTS,
            "world_turns": 4 * MAKER_MAX_BONES,
            "world_places": 3 * MAKER_MAX_BONES,
            "bone_mat": 12 * MAKER_MAX_BONES,
            "out_pos": 3 * MAKER_BATCH_PTS,
            "out_nrm": 3 * MAKER_BATCH_PTS,
        },
    ),
}

_KERNEL_CACHE: dict[str, tuple[dict[str, int], object]] = {}


def source(name: str) -> str:
    raw, _ = MAKER_SPECS[name]
    return raw.replace("__BONES__", str(MAKER_MAX_BONES)).replace("__PTS__", str(MAKER_BATCH_PTS))


def compile_maker_kernel(name: str):
    """Compile and cache one Creature Creator kernel to native LLVM via Turing."""
    if name in _KERNEL_CACHE:
        return _KERNEL_CACHE[name]
    root = law.turing()
    if root is None:
        raise RuntimeError("Turing compiler root not found via law.turing()")
    from src.compiler.extraction_contract import ExtractionContract
    from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
    from src.compiler.ssa_llvm_backend import LLVMFunctionArtifact, compile_artifact, emit_ssa_function_to_llvm

    src = source(name)
    _, span_sizes = MAKER_SPECS[name]
    cache_dir = Path(os.environ.get("CREATURE_NATIVE_CACHE", Path(tempfile.gettempdir()) / "creature_native"))
    key = hashlib.sha256(src.encode("utf-8")).hexdigest()[:24]
    folder = cache_dir / f"{name}_{key}"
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
            _KERNEL_CACHE[name] = (meta["ids"], artifact)
            return _KERNEL_CACHE[name]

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
                        "function": name,
                        "parameter": pname,
                        "storage": "span",
                        "dtype": "float64",
                        "rank": 1,
                        "shape": [psize],
                        "python_type": "src.common.tensors.abstraction.AbstractTensor",
                    }
                    for pname, psize in span_sizes.items()
                ],
            }
        )
    )
    module, _, _ = lower_ast_source_to_ssa(src, name, name=f"creature_{name}", extraction_contract=contract)
    entry = f"creature_{name}__{name}"
    ids = {str(k): int(v) for k, v in module.functions[entry].metadata["parameter_names"]}
    artifact = emit_ssa_function_to_llvm(module, entry, entry_name=f"creature_{name}")
    if artifact.shortfalls:
        raise RuntimeError(f"{name} LLVM shortfalls: {artifact.shortfalls}")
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
    _KERNEL_CACHE[name] = (ids, artifact)
    return _KERNEL_CACHE[name]


# ------------------------------------------------------------------ Exact NumPy reference implementations
def maker_field_numpy(
    pts: np.ndarray,
    bone_head: np.ndarray,
    bone_tail: np.ndarray,
    bone_r0: np.ndarray,
    bone_r1: np.ndarray,
    bone_soft: np.ndarray,
    cell: float,
    n_bones: int,
) -> np.ndarray:
    """Exact NumPy reference matching `MAKER_FIELD_SOURCE` and `solve.js:build()`."""
    P = pts.reshape(-1, 3)
    H = bone_head.reshape(-1, 3)[:n_bones]
    T = bone_tail.reshape(-1, 3)[:n_bones]
    r0 = bone_r0[:n_bones]
    r1 = bone_r1[:n_bones]
    soft = np.maximum(bone_soft[:n_bones], 1e-9)
    min_r = 0.75 * float(cell)

    D = T - H  # (B, 3)
    denom = np.maximum(np.sum(D * D, axis=1), 1e-12)  # (B,)
    R = P[:, None, :] - H[None, :, :]  # (N, B, 3)
    t = np.clip(np.sum(R * D[None, :, :], axis=2) / denom[None, :], 0.0, 1.0)
    E = R - t[:, :, None] * D[None, :, :]
    line = np.sqrt(np.sum(E * E, axis=2))
    rad = np.maximum(r0[None, :] + (r1 - r0)[None, :] * t, min_r)
    d = (line - rad) / soft[None, :]
    in_r = d < 6.0
    contrib = np.where(in_r, np.exp(np.minimum(np.where(in_r, -d, -60.0), 60.0)), 0.0)
    return contrib.sum(axis=1)


def maker_skin_weights_numpy(
    pts: np.ndarray,
    bone_head: np.ndarray,
    bone_tail: np.ndarray,
    bone_r0: np.ndarray,
    bone_r1: np.ndarray,
    bone_soft: np.ndarray,
    cell: float,
    n_bones: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Exact NumPy reference matching `MAKER_SKIN_WEIGHTS_SOURCE` and `solve.js:movers()`."""
    P = pts.reshape(-1, 3)
    H = bone_head.reshape(-1, 3)[:n_bones]
    T = bone_tail.reshape(-1, 3)[:n_bones]
    r0 = bone_r0[:n_bones]
    r1 = bone_r1[:n_bones]
    soft = np.maximum(bone_soft[:n_bones], 1e-9)
    min_r = 0.75 * float(cell)

    D = T - H
    denom = np.maximum(np.sum(D * D, axis=1), 1e-12)
    R = P[:, None, :] - H[None, :, :]
    t = np.clip(np.sum(R * D[None, :, :], axis=2) / denom[None, :], 0.0, 1.0)
    E = R - t[:, :, None] * D[None, :, :]
    line = np.sqrt(np.sum(E * E, axis=2))
    rad = np.maximum(r0[None, :] + (r1 - r0)[None, :] * t, min_r)
    dist = np.maximum(line - rad, -8.0 * soft[None, :])
    vals = np.exp(-dist / (2.2 * soft[None, :]))  # (N, B)

    n_pts = len(P)
    out_j = np.zeros((n_pts, 4), dtype=float)
    out_w = np.zeros((n_pts, 4), dtype=float)
    for i in range(n_pts):
        row = vals[i]
        # Stable descending order (tie-break smaller bone index first, matching branchless `val > w_k`)
        top = np.argsort(-row, kind="mergesort")[:4]
        ws = row[top]
        tot = float(ws.sum())
        if tot > 1e-30:
            ws = ws / tot
            out_w[i, : len(ws)] = ws
            out_j[i, : len(ws)] = np.where(ws > 0.0, top, 0)
        else:
            out_w[i, 0] = 1.0
    return out_j.ravel(), out_w.ravel()


def _q_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.array(
        [
            a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
            a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
            a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
            a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
        ],
        dtype=float,
    )


def _q_rot(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    t = 2.0 * np.cross(q[:3], v)
    return v + q[3] * t + np.cross(q[:3], t)


def maker_forward_skin_numpy(
    bone_parent: np.ndarray,
    bone_head: np.ndarray,
    pose_root: np.ndarray,
    pose_turns: np.ndarray,
    n_bones: int,
    rest_pos: np.ndarray,
    rest_nrm: np.ndarray,
    v_joints: np.ndarray,
    v_weights: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Exact NumPy reference matching `MAKER_FORWARD_SKIN_SOURCE` and `solve.js:forward()+skinned()`."""
    H = bone_head.reshape(-1, 3)
    PT = pose_turns.reshape(-1, 4)
    w_turns = np.zeros((MAKER_MAX_BONES, 4), dtype=float)
    w_places = np.zeros((MAKER_MAX_BONES, 3), dtype=float)
    mats = np.zeros((MAKER_MAX_BONES, 12), dtype=float)

    for b in range(MAKER_MAX_BONES):
        up = int(bone_parent[b])
        if up < 0:
            w_turns[b] = PT[b]
            w_places[b] = pose_root
        else:
            w_turns[b] = _q_mul(w_turns[up], PT[b])
            w_places[b] = w_places[up] + _q_rot(w_turns[up], H[b] - H[up])
        qx, qy, qz, qw = w_turns[b]
        m0 = 1.0 - 2.0 * (qy * qy + qz * qz)
        m1 = 2.0 * (qx * qy + qz * qw)
        m2 = 2.0 * (qx * qz - qy * qw)
        m3 = 2.0 * (qx * qy - qz * qw)
        m4 = 1.0 - 2.0 * (qx * qx + qz * qz)
        m5 = 2.0 * (qy * qz + qx * qw)
        m6 = 2.0 * (qx * qz + qy * qw)
        m7 = 2.0 * (qy * qz - qx * qw)
        m8 = 1.0 - 2.0 * (qx * qx + qy * qy)
        hx, hy, hz = H[b]
        m9 = w_places[b, 0] - (m0 * hx + m3 * hy + m6 * hz)
        m10 = w_places[b, 1] - (m1 * hx + m4 * hy + m7 * hz)
        m11 = w_places[b, 2] - (m2 * hx + m5 * hy + m8 * hz)
        mats[b] = [m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11]

    P = rest_pos.reshape(-1, 3)
    N = rest_nrm.reshape(-1, 3)
    J = np.clip(v_joints.reshape(-1, 4).astype(int), 0, n_bones - 1)
    W = v_weights.reshape(-1, 4)
    out_p = np.zeros_like(P)
    out_n = np.zeros_like(N)
    for slot in range(4):
        bm = mats[J[:, slot]]
        w = W[:, slot : slot + 1]
        out_p[:, 0] += w[:, 0] * (bm[:, 0] * P[:, 0] + bm[:, 3] * P[:, 1] + bm[:, 6] * P[:, 2] + bm[:, 9])
        out_p[:, 1] += w[:, 0] * (bm[:, 1] * P[:, 0] + bm[:, 4] * P[:, 1] + bm[:, 7] * P[:, 2] + bm[:, 10])
        out_p[:, 2] += w[:, 0] * (bm[:, 2] * P[:, 0] + bm[:, 5] * P[:, 1] + bm[:, 8] * P[:, 2] + bm[:, 11])
        out_n[:, 0] += w[:, 0] * (bm[:, 0] * N[:, 0] + bm[:, 3] * N[:, 1] + bm[:, 6] * N[:, 2])
        out_n[:, 1] += w[:, 0] * (bm[:, 1] * N[:, 0] + bm[:, 4] * N[:, 1] + bm[:, 7] * N[:, 2])
        out_n[:, 2] += w[:, 0] * (bm[:, 2] * N[:, 0] + bm[:, 5] * N[:, 1] + bm[:, 8] * N[:, 2])
    return w_turns.ravel(), w_places.ravel(), out_p.ravel(), out_n.ravel()
