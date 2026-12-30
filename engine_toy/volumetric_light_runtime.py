"""Adaptive sparse-brick volumetric light runtime with Grand-Press binned greedy dispatch.

Architecture (grounded in Hillaire SIGGRAPH 2015 Frostbite Volumetrics, Jarosz
Photon Beams, sparse brick indirection grids, and Grand Tensor Press binned
compilation):

  1. A world AABB (matching ``ExtinctionGrid.bounds_m``) is tiled into a coarse
     indirection grid.
  2. Each coarse cell is tested against active laser beams, Studio lamps, and
     T4 wave/focus zones and classified into one of three resolution bins:
       * Empty  (skipped -- zero compute, zero brick allocation)
       * Bin 0: ``4 x 4 x 4``   (64 voxels)   -- broad ambient / lamp haze
       * Bin 1: ``8 x 8 x 8``   (512 voxels)  -- lamp cones / medium gradients
       * Bin 2: ``16 x 16 x 16`` (4096 voxels) -- laser beams, lens waists, T4 regions
  3. Active cells within each bin are Morton Z-order sorted for spatial cache
     locality and greedily packed into fixed compiled batch sizes
     (e.g. ``1, 4, 16, 64`` bricks per call), matching ``grand_press_tensor_router.cpp``.
  4. Each greedy wave executes the exact same radiative-transfer law:
       * Oracle: SymPy -> AbstractTensor ``beam_brick_batch_law`` (float64)
       * Native backends: ONE unchanged ``#version 430`` GLSL compute shader
         (``engine_toy/shaders/volumetric_brick_eval.comp.glsl``) lowered ONCE
         through Turing's sanctioned ``lower_ast_source_to_ssa(..., source_language="glsl")``
         into ONE repository SSA ``IRModule`` and executed on OpenGL 4.3,
         Turing LLVM (CPU), or Turing CUDA (``sm_86``).
  5. Exports directly to ``ExtinctionGrid`` / ``ParticipatingMedium`` and renders
     a camera-projected linear HDR volumetric light image using the exact
     Hillaire energy-conserving analytic slab integrator.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
import math
from pathlib import Path
from typing import Sequence

import numpy as np

from volumetric_light_law import apply_volumetric_stage, beam_brick_batch_law, volumetric_stages

#: Compiled adaptive brick resolutions (voxels per brick edge) per bin index.
BRICK_BINS = (4, 8, 16)
#: Compiled greedy batch sizes (bricks per native/tensor call).
DEFAULT_BATCH_SIZES = (1, 4, 16, 64)


def _part1by2(n: int) -> int:
    n &= 0x3FF
    n = (n ^ (n << 16)) & 0x030000FF
    n = (n ^ (n << 8)) & 0x0300F00F
    n = (n ^ (n << 4)) & 0x030C30C3
    n = (n ^ (n << 2)) & 0x09249249
    return n


def morton3d(ix: int, iy: int, iz: int) -> int:
    """30-bit 3D Morton (Z-order) key for spatial cache locality across bricks."""
    return _part1by2(ix) | (_part1by2(iy) << 1) | (_part1by2(iz) << 2)


@dataclass(frozen=True)
class VolumetricBeam:
    """One physical collimated beam segment (from native T5 or placed laser)."""
    origin_m: tuple[float, float, float]
    direction: tuple[float, float, float]
    length_m: float
    radius_m: float
    flux_rgb: tuple[float, float, float]
    wavelength_nm: float = 532.0
    label: str = "beam"

    def __post_init__(self):
        d = np.asarray(self.direction, dtype=np.float64)
        n = float(np.linalg.norm(d))
        if not (math.isfinite(n) and n > 1e-12):
            raise ValueError("beam direction must be non-zero and finite")
        object.__setattr__(self, "direction", tuple(float(v) for v in (d / n)))
        if not (math.isfinite(self.length_m) and self.length_m > 0.0):
            raise ValueError("beam length_m must be positive")
        if not (math.isfinite(self.radius_m) and self.radius_m > 0.0):
            raise ValueError("beam radius_m must be positive")


@dataclass(frozen=True)
class FocusRegion:
    """High-gradient optical waist or T4 wave region requesting fine bricks."""
    center_m: tuple[float, float, float]
    radius_m: float
    label: str = "t4-region"


@dataclass(frozen=True)
class BrickDescriptor:
    """One active coarse cell assigned to a resolution bin."""
    cell_xyz: tuple[int, int, int]
    morton: int
    bin_index: int
    resolution: int
    bounds_lo: tuple[float, float, float]
    bounds_hi: tuple[float, float, float]
    beam_indices: tuple[int, ...]


def _segment_aabb_distance2(p0: np.ndarray, d: np.ndarray, length: float,
                            lo: np.ndarray, hi: np.ndarray) -> float:
    """Conservative squared distance from a finite segment to an axis-aligned box."""
    # Sample segment endpoints + closest point to box centre; exact slab check first.
    center = 0.5 * (lo + hi)
    s_near = float(np.clip(np.dot(center - p0, d), 0.0, length))
    best = math.inf
    for s in (0.0, s_near, length):
        pt = p0 + s * d
        clamped = np.clip(pt, lo, hi)
        diff = pt - clamped
        d2 = float(np.dot(diff, diff))
        if d2 < best:
            best = d2
    # Check slab intersection along segment for exact zero-distance hit.
    tmin, tmax = 0.0, length
    for axis in range(3):
        if abs(d[axis]) < 1e-12:
            if p0[axis] < lo[axis] or p0[axis] > hi[axis]:
                return best
        else:
            inv = 1.0 / d[axis]
            t1 = (lo[axis] - p0[axis]) * inv
            t2 = (hi[axis] - p0[axis]) * inv
            if t1 > t2:
                t1, t2 = t2, t1
            tmin = max(tmin, t1)
            tmax = min(tmax, t2)
            if tmin > tmax:
                return best
    return 0.0


def classify_bricks(
    bounds_m: Sequence[Sequence[float]],
    coarse_dims_xyz: tuple[int, int, int],
    beams: Sequence[VolumetricBeam],
    focus_regions: Sequence[FocusRegion] = (),
    *,
    max_beams_per_brick: int = 4,
    include_ambient_coarse: bool = False,
) -> tuple[np.ndarray, list[BrickDescriptor]]:
    """Classify coarse world cells into adaptive brick bins and Morton-sort them.

    Returns ``(indirection, bricks)`` where ``indirection`` is an ``int32``
    array of shape ``coarse_dims_xyz`` storing ``-1`` for empty cells or the
    index into ``bricks`` (sorted by ``(bin_index, morton)``).
    """
    lo_all = np.asarray(bounds_m[0], dtype=np.float64)
    hi_all = np.asarray(bounds_m[1], dtype=np.float64)
    dims = tuple(int(v) for v in coarse_dims_xyz)
    if len(dims) != 3 or any(n < 1 for n in dims):
        raise ValueError("coarse_dims_xyz must be three positive integers")
    cell_size = (hi_all - lo_all) / np.asarray(dims, dtype=np.float64)
    cell_diag = float(np.linalg.norm(cell_size))

    beam_arrays = [
        (np.asarray(b.origin_m, np.float64), np.asarray(b.direction, np.float64), b.length_m, b.radius_m)
        for b in beams
    ]
    focus_arrays = [(np.asarray(f.center_m, np.float64), float(f.radius_m)) for f in focus_regions]

    descriptors: list[BrickDescriptor] = []
    for iz in range(dims[2]):
        for iy in range(dims[1]):
            for ix in range(dims[0]):
                blo = lo_all + np.array([ix, iy, iz], dtype=np.float64) * cell_size
                bhi = blo + cell_size
                bmid = 0.5 * (blo + bhi)

                # Gather beams whose influence envelope reaches this coarse cell.
                near_beams: list[tuple[float, int]] = []
                tight_hit = False
                for idx, (p0, d, length, r_b) in enumerate(beam_arrays):
                    d2 = _segment_aabb_distance2(p0, d, length, blo, bhi)
                    influence = max(4.5 * r_b, 0.25 * cell_diag)
                    if d2 <= influence * influence:
                        near_beams.append((d2, idx))
                        if d2 <= (2.5 * r_b) ** 2:
                            tight_hit = True

                in_focus = any(
                    float(np.linalg.norm(bmid - fc)) <= fr + 0.6 * cell_diag
                    for fc, fr in focus_arrays
                )

                if tight_hit or in_focus:
                    bin_idx = 2  # Fine 16^3 brick
                elif near_beams:
                    bin_idx = 1  # Medium 8^3 brick
                elif include_ambient_coarse:
                    bin_idx = 0  # Coarse 4^3 brick
                else:
                    continue

                near_beams.sort(key=lambda item: item[0])
                selected = tuple(idx for _, idx in near_beams[:max_beams_per_brick])
                descriptors.append(BrickDescriptor(
                    cell_xyz=(ix, iy, iz),
                    morton=morton3d(ix, iy, iz),
                    bin_index=bin_idx,
                    resolution=BRICK_BINS[bin_idx],
                    bounds_lo=tuple(float(v) for v in blo),
                    bounds_hi=tuple(float(v) for v in bhi),
                    beam_indices=selected,
                ))

    descriptors.sort(key=lambda item: (item.bin_index, item.morton))
    indirection = np.full(dims, -1, dtype=np.int32)
    for brick_id, desc in enumerate(descriptors):
        indirection[desc.cell_xyz] = brick_id
    return indirection, descriptors


def greedy_pack_bins(
    bricks: Sequence[BrickDescriptor],
    batch_sizes: Sequence[int] = DEFAULT_BATCH_SIZES,
) -> list[tuple[int, int, list[BrickDescriptor]]]:
    """Grand-Press-style greedy bin packing: sort into resolution bins and greedily
    dispatch the largest fitting compiled batch kernel (``upper_bound`` down-step).

    Returns a list of ``(bin_index, kernel_batch_size, batch_bricks)`` tuples.
    """
    choices = sorted(int(b) for b in batch_sizes if int(b) > 0)
    if not choices:
        raise ValueError("batch_sizes must contain at least one positive integer")

    by_bin: dict[int, list[BrickDescriptor]] = {}
    for brick in bricks:
        by_bin.setdefault(brick.bin_index, []).append(brick)

    waves: list[tuple[int, int, list[BrickDescriptor]]] = []
    for bin_idx in sorted(by_bin):
        queue = by_bin[bin_idx]
        offset = 0
        whole = len(queue)
        while offset < whole:
            remain = whole - offset
            # Exact mirror of grand_press_tensor_router.cpp upper_bound down-step.
            pos = bisect_right(choices, remain)
            kernel_batch = choices[0] if pos == 0 else choices[pos - 1]
            count = min(remain, kernel_batch)
            waves.append((bin_idx, kernel_batch, queue[offset:offset + count]))
            offset += count
    return waves


def _pack_batch_arrays(
    batch_bricks: Sequence[BrickDescriptor],
    kernel_batch: int,
    resolution: int,
    max_beams: int,
    beams: Sequence[VolumetricBeam],
    camera_eye_m: Sequence[float],
    sigma_t_m_inv: float,
    scatter_albedo: float,
    asymmetry_g: float,
) -> dict[str, np.ndarray]:
    """Pack up to ``kernel_batch`` bricks into static-shape float64 feed arrays."""
    B = int(kernel_batch)
    V = resolution ** 3
    K = int(max_beams)

    vx = np.zeros((B, V, 1), dtype=np.float64)
    vy = np.zeros((B, V, 1), dtype=np.float64)
    vz = np.zeros((B, V, 1), dtype=np.float64)
    p0x = np.zeros((B, 1, K), dtype=np.float64)
    p0y = np.zeros((B, 1, K), dtype=np.float64)
    p0z = np.zeros((B, 1, K), dtype=np.float64)
    dx = np.zeros((B, 1, K), dtype=np.float64)
    dy = np.zeros((B, 1, K), dtype=np.float64)
    dz = np.ones((B, 1, K), dtype=np.float64)
    beam_len = np.zeros((B, 1, K), dtype=np.float64)
    beam_r2 = np.ones((B, 1, K), dtype=np.float64)
    flux_r = np.zeros((B, 1, K), dtype=np.float64)
    flux_g = np.zeros((B, 1, K), dtype=np.float64)
    flux_b = np.zeros((B, 1, K), dtype=np.float64)

    lin = (np.arange(resolution, dtype=np.float64) + 0.5) / resolution
    gz, gy, gx = np.meshgrid(lin, lin, lin, indexing="ij")
    gx_f, gy_f, gz_f = gx.ravel(), gy.ravel(), gz.ravel()

    for b_idx, desc in enumerate(batch_bricks):
        lo = np.asarray(desc.bounds_lo, dtype=np.float64)
        span = np.asarray(desc.bounds_hi, dtype=np.float64) - lo
        vx[b_idx, :, 0] = lo[0] + gx_f * span[0]
        vy[b_idx, :, 0] = lo[1] + gy_f * span[1]
        vz[b_idx, :, 0] = lo[2] + gz_f * span[2]
        for k_idx, beam_id in enumerate(desc.beam_indices[:K]):
            bm = beams[beam_id]
            p0x[b_idx, 0, k_idx] = bm.origin_m[0]
            p0y[b_idx, 0, k_idx] = bm.origin_m[1]
            p0z[b_idx, 0, k_idx] = bm.origin_m[2]
            dx[b_idx, 0, k_idx] = bm.direction[0]
            dy[b_idx, 0, k_idx] = bm.direction[1]
            dz[b_idx, 0, k_idx] = bm.direction[2]
            beam_len[b_idx, 0, k_idx] = bm.length_m
            beam_r2[b_idx, 0, k_idx] = bm.radius_m * bm.radius_m
            flux_r[b_idx, 0, k_idx] = bm.flux_rgb[0]
            flux_g[b_idx, 0, k_idx] = bm.flux_rgb[1]
            flux_b[b_idx, 0, k_idx] = bm.flux_rgb[2]

    cam = np.asarray(camera_eye_m, dtype=np.float64)
    return {
        "vx": vx, "vy": vy, "vz": vz,
        "cam_x": np.full((1, 1, 1), cam[0], dtype=np.float64),
        "cam_y": np.full((1, 1, 1), cam[1], dtype=np.float64),
        "cam_z": np.full((1, 1, 1), cam[2], dtype=np.float64),
        "p0x": p0x, "p0y": p0y, "p0z": p0z,
        "dx": dx, "dy": dy, "dz": dz,
        "beam_len": beam_len, "beam_r2": beam_r2,
        "flux_r": flux_r, "flux_g": flux_g, "flux_b": flux_b,
        "sigma_t": np.full((B, V, 1), float(sigma_t_m_inv), dtype=np.float64),
        "albedo": np.full((B, V, 1), float(scatter_albedo), dtype=np.float64),
        "g": np.full((B, V, 1), float(asymmetry_g), dtype=np.float64),
    }


class CompiledVolumetricKernel:
    """Canonical Turing-compiled volumetric brick kernel (OpenGL 4.3 / LLVM / CUDA).

    Compiles ``engine_toy/shaders/volumetric_brick_eval.comp.glsl`` through the
    sanctioned ``lower_ast_source_to_ssa(..., source_language="glsl")`` path
    (for ``"llvm"`` and ``"cuda"``) or directly onto hardware OpenGL 4.3 compute
    (for ``"opengl"``), executing any Grand-Press greedy wave of power-of-2
    bricks (4^3, 8^3, 16^3) with zero Pipeline B shortcuts.
    """

    def __init__(self, *, backend: str = "opengl", directory: str | Path | None = None):
        import volumetric_parity_bakeoff as vpb

        self.backend = str(backend).lower()
        if self.backend not in {"opengl", "llvm", "cuda"}:
            raise ValueError(f"backend must be 'opengl', 'llvm', or 'cuda', got {backend!r}")
        source_text = vpb.SHADER_PATH.read_text(encoding="utf-8")
        self.ssa_entry: str | None = None
        if self.backend == "opengl":
            self._runner = vpb.OpenGLComputeRunner(source_text)
        else:
            out_dir = Path(directory) if directory is not None else Path("F:/scratch/dark-studio-volumetric/compiled-kernel")
            out_dir.mkdir(parents=True, exist_ok=True)
            module, _outputs, entry_name, _lower_s = vpb.lower_glsl_once_via_turing(source_text, out_dir)
            self.ssa_entry = entry_name
            if self.backend == "llvm":
                self._runner = vpb.TuringLLVMRunner(module, entry_name, out_dir)
            else:
                self._runner = vpb.TuringCUDARunner(module, entry_name, out_dir)

    def execute_wave(
        self,
        batch_bricks: Sequence[BrickDescriptor],
        resolution: int,
        max_beams: int,
        beams: Sequence[VolumetricBeam],
        camera_eye_m: Sequence[float],
        sigma_t_m_inv: float,
        scatter_albedo: float,
        asymmetry_g: float,
    ) -> np.ndarray:
        import volumetric_parity_bakeoff as vpb

        ssbo = vpb.pack_wave_ssbo(
            batch_bricks, resolution, max_beams, beams, camera_eye_m,
            sigma_t_m_inv, scatter_albedo, asymmetry_g,
        )
        out_flat, _timing = self._runner.run_buffers(ssbo, repetitions=1)
        return out_flat.reshape(len(batch_bricks), resolution ** 3, 3).astype(np.float64)


# Backwards-compatible alias for callers expecting the old class name.
CompiledVolumetricBin = CompiledVolumetricKernel


def evaluate_batch_eager(arrays: dict[str, np.ndarray]) -> np.ndarray:
    """Exact eager AbstractTensor (NumPy backend) oracle for one brick batch."""
    from src.common.tensors import AbstractTensor

    stages, _ = volumetric_stages()
    with AbstractTensor.use_backend("numpy"):
        tensors = {k: AbstractTensor.tensor(v) for k, v in arrays.items()}
        rad_r, rad_g, rad_b = beam_brick_batch_law(**tensors, stages=stages)
        return np.stack([
            np.asarray(rad_r.data, dtype=np.float64),
            np.asarray(rad_g.data, dtype=np.float64),
            np.asarray(rad_b.data, dtype=np.float64),
        ], axis=-1)


class AdaptiveVolumetricGrid:
    """Evaluated adaptive sparse-brick volumetric light field over a world AABB."""

    def __init__(
        self,
        bounds_m: Sequence[Sequence[float]],
        coarse_dims_xyz: tuple[int, int, int],
        *,
        sigma_t_m_inv: float = 0.35,
        scatter_albedo: float = 0.82,
        asymmetry_g: float = 0.25,
        max_beams_per_brick: int = 4,
        batch_sizes: Sequence[int] = DEFAULT_BATCH_SIZES,
    ):
        self.bounds_m = np.asarray(bounds_m, dtype=np.float64).reshape(2, 3)
        self.coarse_dims_xyz = tuple(int(v) for v in coarse_dims_xyz)
        self.sigma_t_m_inv = float(sigma_t_m_inv)
        self.scatter_albedo = float(scatter_albedo)
        self.asymmetry_g = float(asymmetry_g)
        self.max_beams_per_brick = int(max_beams_per_brick)
        self.batch_sizes = tuple(sorted(int(b) for b in batch_sizes))
        self.indirection: np.ndarray | None = None
        self.bricks: list[BrickDescriptor] = []
        self.brick_radiance: list[np.ndarray] = []
        self.dispatch_receipt: list[dict] = []

    def evaluate(
        self,
        beams: Sequence[VolumetricBeam],
        camera_eye_m: Sequence[float],
        focus_regions: Sequence[FocusRegion] = (),
        *,
        compiled_kernel: CompiledVolumetricKernel | None = None,
        include_ambient_coarse: bool = False,
    ) -> dict:
        """Classify coarse cells, Morton-sort, greedily pack into compiled bins, and evaluate."""
        self.indirection, self.bricks = classify_bricks(
            self.bounds_m,
            self.coarse_dims_xyz,
            beams,
            focus_regions,
            max_beams_per_brick=self.max_beams_per_brick,
            include_ambient_coarse=include_ambient_coarse,
        )
        waves = greedy_pack_bins(self.bricks, self.batch_sizes)
        by_brick_id = {id(desc): idx for idx, desc in enumerate(self.bricks)}
        self.brick_radiance = [np.empty(0)] * len(self.bricks)
        self.dispatch_receipt = []

        for bin_idx, kernel_batch, batch_bricks in waves:
            res = BRICK_BINS[bin_idx]
            if compiled_kernel is not None:
                out = compiled_kernel.execute_wave(
                    batch_bricks, res, self.max_beams_per_brick,
                    beams, camera_eye_m,
                    self.sigma_t_m_inv, self.scatter_albedo, self.asymmetry_g,
                )
                mode = compiled_kernel.backend
            else:
                arrays = _pack_batch_arrays(
                    batch_bricks, kernel_batch, res, self.max_beams_per_brick,
                    beams, camera_eye_m,
                    self.sigma_t_m_inv, self.scatter_albedo, self.asymmetry_g,
                )
                out = evaluate_batch_eager(arrays)
                mode = "eager"
            for local_i, desc in enumerate(batch_bricks):
                bid = by_brick_id[id(desc)]
                self.brick_radiance[bid] = out[local_i].reshape(res, res, res, 3)
            self.dispatch_receipt.append({
                "bin_index": bin_idx,
                "resolution": res,
                "kernel_batch": kernel_batch,
                "used_slots": len(batch_bricks),
                "mode": mode,
            })

        total_cells = int(math.prod(self.coarse_dims_xyz))
        active_voxels = sum(desc.resolution ** 3 for desc in self.bricks)
        uniform_fine_voxels = total_cells * (BRICK_BINS[-1] ** 3)
        return {
            "coarse_cells": total_cells,
            "active_bricks": len(self.bricks),
            "empty_cells_skipped": total_cells - len(self.bricks),
            "active_voxels": active_voxels,
            "uniform_fine_voxels": uniform_fine_voxels,
            "compression_ratio": uniform_fine_voxels / max(1, active_voxels),
            "waves": list(self.dispatch_receipt),
        }

    def sample_inscatter(self, point_m: np.ndarray) -> np.ndarray:
        """Trilinear-clamped lookup of in-scattered radiance density at a world point."""
        if self.indirection is None:
            raise RuntimeError("call evaluate() before sampling the adaptive volumetric grid")
        lo, hi = self.bounds_m[0], self.bounds_m[1]
        if np.any(point_m < lo) or np.any(point_m >= hi):
            return np.zeros(3, dtype=np.float64)
        rel = (point_m - lo) / (hi - lo) * np.asarray(self.coarse_dims_xyz, dtype=np.float64)
        cxyz = np.minimum(np.floor(rel).astype(np.int64), np.asarray(self.coarse_dims_xyz) - 1)
        bid = int(self.indirection[cxyz[0], cxyz[1], cxyz[2]])
        if bid < 0:
            return np.zeros(3, dtype=np.float64)
        desc = self.bricks[bid]
        blo = np.asarray(desc.bounds_lo, dtype=np.float64)
        bhi = np.asarray(desc.bounds_hi, dtype=np.float64)
        res = desc.resolution
        f = np.clip((point_m - blo) / (bhi - blo) * res - 0.5, 0.0, res - 1.000001)
        i0 = np.floor(f).astype(np.int64)
        i1 = np.minimum(i0 + 1, res - 1)
        w = f - i0
        vol = self.brick_radiance[bid]  # z, y, x, 3
        c000 = vol[i0[2], i0[1], i0[0]]
        c100 = vol[i0[2], i0[1], i1[0]]
        c010 = vol[i0[2], i1[1], i0[0]]
        c110 = vol[i0[2], i1[1], i1[0]]
        c001 = vol[i1[2], i0[1], i0[0]]
        c101 = vol[i1[2], i0[1], i1[0]]
        c011 = vol[i1[2], i1[1], i0[0]]
        c111 = vol[i1[2], i1[1], i1[0]]
        c00 = c000 * (1 - w[0]) + c100 * w[0]
        c10 = c010 * (1 - w[0]) + c110 * w[0]
        c01 = c001 * (1 - w[0]) + c101 * w[0]
        c11 = c011 * (1 - w[0]) + c111 * w[0]
        c0 = c00 * (1 - w[1]) + c10 * w[1]
        c1 = c01 * (1 - w[1]) + c11 * w[1]
        return c0 * (1 - w[2]) + c1 * w[2]

    def sample_inscatter_batch(self, points_m: np.ndarray) -> np.ndarray:
        """Vectorized trilinear lookup of in-scattered radiance density for ``(N, 3)`` points."""
        if self.indirection is None:
            raise RuntimeError("call evaluate() before sampling the adaptive volumetric grid")
        pts = np.asarray(points_m, dtype=np.float64).reshape(-1, 3)
        out = np.zeros((len(pts), 3), dtype=np.float64)
        lo, hi = self.bounds_m[0], self.bounds_m[1]
        inside = np.all((pts >= lo) & (pts < hi), axis=1)
        if not np.any(inside):
            return out
        in_idx = np.nonzero(inside)[0]
        p_in = pts[in_idx]
        dims = np.asarray(self.coarse_dims_xyz, dtype=np.int64)
        rel = (p_in - lo) / (hi - lo) * dims
        cxyz = np.minimum(np.floor(rel).astype(np.int64), dims - 1)
        bids = self.indirection[cxyz[:, 0], cxyz[:, 1], cxyz[:, 2]]
        active = bids >= 0
        if not np.any(active):
            return out
        act_idx = in_idx[active]
        act_pts = p_in[active]
        act_bids = bids[active]
        for bid in np.unique(act_bids):
            mask = act_bids == bid
            desc = self.bricks[int(bid)]
            blo = np.asarray(desc.bounds_lo, dtype=np.float64)
            bhi = np.asarray(desc.bounds_hi, dtype=np.float64)
            res = desc.resolution
            f = np.clip((act_pts[mask] - blo) / (bhi - blo) * res - 0.5, 0.0, res - 1.000001)
            i0 = np.floor(f).astype(np.int64)
            i1 = np.minimum(i0 + 1, res - 1)
            w = f - i0
            wx, wy, wz = w[:, 0:1], w[:, 1:2], w[:, 2:3]
            vol = self.brick_radiance[int(bid)]  # z, y, x, 3
            c000 = vol[i0[:, 2], i0[:, 1], i0[:, 0]]
            c100 = vol[i0[:, 2], i0[:, 1], i1[:, 0]]
            c010 = vol[i0[:, 2], i1[:, 1], i0[:, 0]]
            c110 = vol[i0[:, 2], i1[:, 1], i1[:, 0]]
            c001 = vol[i1[:, 2], i0[:, 1], i0[:, 0]]
            c101 = vol[i1[:, 2], i0[:, 1], i1[:, 0]]
            c011 = vol[i1[:, 2], i1[:, 1], i0[:, 0]]
            c111 = vol[i1[:, 2], i1[:, 1], i1[:, 0]]
            c00 = c000 * (1.0 - wx) + c100 * wx
            c10 = c010 * (1.0 - wx) + c110 * wx
            c01 = c001 * (1.0 - wx) + c101 * wx
            c11 = c011 * (1.0 - wx) + c111 * wx
            c0 = c00 * (1.0 - wy) + c10 * wy
            c1 = c01 * (1.0 - wy) + c11 * wy
            out[act_idx[mask]] = c0 * (1.0 - wz) + c1 * wz
        return out

def to_extinction_grid_payload(grid: AdaptiveVolumetricGrid, dims_xyz: tuple[int, int, int] = (32, 16, 32)) -> dict:
    """Export the coarse extinction bounds in ``studio.volume-extinction.v1`` layout."""
    sigma = np.full(dims_xyz[::-1], grid.sigma_t_m_inv, dtype="<f4")
    return {
        "schema": "studio.volume-extinction.v1",
        "volume_extinction_sigma_t_m_inv": sigma,
        "volume_extinction_bounds_m": grid.bounds_m.astype("<f4"),
        "participating_medium": {
            "schema": "studio.participating-medium.v1",
            "scatter_albedo": grid.scatter_albedo,
            "asymmetry_g": grid.asymmetry_g,
        },
    }


__all__ = [
    "AdaptiveVolumetricGrid",
    "BRICK_BINS",
    "BrickDescriptor",
    "CompiledVolumetricBin",
    "DEFAULT_BATCH_SIZES",
    "FocusRegion",
    "VolumetricBeam",
    "classify_bricks",
    "evaluate_batch_eager",
    "greedy_pack_bins",
    "morton3d",
    "to_extinction_grid_payload",
]
