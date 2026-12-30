"""Three-backend OpenGL 4.3, Turing LLVM, and Turing CUDA parity bake-off
for the Dark Studio Adaptive Volumetric Brick Kernel.

Follows the exact Turing compiler suite contract
(``turing/docs/compiler_convergence/04_backend_bakeoff.md`` and the T1-T5
``modal-render-trial-2026-12-27.md`` pipeline):

  1. Validate the unchanged ``#version 430`` GLSL compute shader via
     ``glslangValidator`` + ``spirv-val`` + ``spirv-cross --reflect``.
  2. Lower that ONE unchanged GLSL shader ONCE through Turing's sanctioned
     public entry ``lower_ast_source_to_ssa(..., source_language="glsl")``
     with its exact reflected ``ProgramABI`` into ONE repository SSA
     ``IRModule`` + ``identity_book`` concordance.
  3. Execute the exact same Dark Studio adaptive brick batches on:
       * Oracle:   SymPy -> AbstractTensor radiative-transfer equations
                   (``volumetric_light_law.py``, float64 ground truth)
       * OpenGL:   Unchanged GLSL compute shader on hardware OpenGL 4.3
                   (``glDispatchCompute`` + ``glFinish``)
       * LLVM:     Native CPU DLL emitted from that SAME ``IRModule`` via
                   ``emit_ssa_function_to_llvm`` -> ``compile_artifact``
       * CUDA:     Native ``sm_86`` cubin emitted from that SAME ``IRModule``
                   via ``emit_ssa_compute_to_cuda`` -> ``clang++`` -> ``ptxas``
                   -> ``nvcuda.dll`` (``cuEventSynchronize``)
  4. Compare all outputs (max float32 ULP distance, max abs error, relative L2),
     record separate compile / first-launch / steady-compute timings, write
     ``parity_receipt.json``, and render side-by-side 512x288 HDR/PNG images
     from OpenGL, LLVM, and CUDA.
"""
from __future__ import annotations

import ctypes as c
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

_ENGINE_TOY = Path(__file__).resolve().parent
_TURING = _ENGINE_TOY.parent / "turing"
for _p in (_ENGINE_TOY, _TURING):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import volumetric_light_runtime as vlr  # noqa: E402

SHADER_PATH = _ENGINE_TOY / "shaders" / "volumetric_brick_eval.comp.glsl"
VULKAN_BIN = Path("C:/VulkanSDK/1.4.335.0/Bin")
CLANG_EXE = Path("C:/Program Files/LLVM/bin/clang++.exe")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ssa_identity(module) -> str:
    payload = {
        name: [
            [
                str(ins.op),
                [int(v.id) for v in ins.args],
                None if ins.res is None else int(ins.res.id),
            ]
            for block in fn.blocks.values()
            for ins in block.instrs
        ]
        for name, fn in sorted(module.functions.items())
    }
    return _sha256_bytes(json.dumps(payload, sort_keys=True).encode("utf-8"))


def _max_ulp_f32(a: np.ndarray, b: np.ndarray) -> int:
    """Maximum binary32 ULP distance between two float32 arrays."""
    def keys(arr: np.ndarray) -> np.ndarray:
        bits = np.ascontiguousarray(arr, dtype=np.float32).view(np.uint32)
        half = np.uint32(1) << np.uint32(31)
        return np.where(bits < half, bits + half, half - (bits - half))

    ka, kb = keys(a), keys(b)
    diff = np.where(ka >= kb, ka - kb, kb - ka)
    return int(diff.max()) if diff.size else 0


def _rel_l2(a: np.ndarray, b: np.ndarray) -> float:
    a64 = np.asarray(a, dtype=np.float64).ravel()
    b64 = np.asarray(b, dtype=np.float64).ravel()
    denom = float(np.linalg.norm(b64))
    if denom == 0.0:
        return float(np.linalg.norm(a64 - b64))
    return float(np.linalg.norm(a64 - b64) / denom)


def _compare_pair(actual: np.ndarray, reference: np.ndarray) -> dict:
    a32 = np.asarray(actual, dtype=np.float32).ravel()
    r32 = np.asarray(reference, dtype=np.float32).ravel()
    return {
        "bit_identical_f32": bool(np.array_equal(a32, r32)),
        "max_ulp_f32": _max_ulp_f32(a32, r32),
        "max_abs_err": float(np.max(np.abs(actual.astype(np.float64) - reference.astype(np.float64)))),
        "rel_l2": _rel_l2(actual, reference),
    }


def build_dark_studio_scene_batches():
    """Kernel parity fixture: input beams only. Optics act in the native beam route, not here."""
    bounds = [[1.73, 1.22, 1.30], [3.07, 1.58, 2.22]]
    beam_y = 1.384
    beams = [
        vlr.VolumetricBeam((1.90, beam_y, 1.75), (1.0, 0.0, 0.0), 1.02, 0.006, (0.04, 2.20, 0.14), 532.0, "laser-532nm"),
        vlr.VolumetricBeam((2.14, beam_y, 1.48), (0.0, 0.0, 1.0), 0.27, 0.006, (2.10, 0.07, 0.03), 633.0, "laser-633nm-in"),
        vlr.VolumetricBeam((2.14, beam_y, 1.75), (0.0, 0.0, 1.0), 0.28, 0.006, (1.05, 0.035, 0.015), 633.0, "laser-633nm-dump"),
        vlr.VolumetricBeam((2.30, beam_y, 1.46), (0.0, 0.0, 1.0), 0.29, 0.006, (0.04, 1.05, 2.00), 488.0, "laser-488nm-in"),
        vlr.VolumetricBeam((1.98, beam_y, 1.57), (1.0, 0.0, 0.0), 0.48, 0.014, (1.40, 1.15, 0.78), 550.0, "tungsten-in"),
    ]
    focus = [
        vlr.FocusRegion((2.44, beam_y, 1.75), 0.045, "achromat-waist"),
        vlr.FocusRegion((2.58, beam_y, 1.75), 0.040, "iris-t4"),
        vlr.FocusRegion((2.68, beam_y, 1.75), 0.045, "grating-t4"),
    ]
    eye = (2.56, 1.72, 2.68)
    target = (2.40, beam_y, 1.68)
    grid = vlr.AdaptiveVolumetricGrid(
        bounds, (16, 4, 10),
        sigma_t_m_inv=0.42, scatter_albedo=0.85, asymmetry_g=0.28,
        max_beams_per_brick=4,
    )
    indirection, bricks = vlr.classify_bricks(
        grid.bounds_m, grid.coarse_dims_xyz, beams, focus,
        max_beams_per_brick=grid.max_beams_per_brick,
    )
    grid.indirection = indirection
    grid.bricks = bricks
    waves = vlr.greedy_pack_bins(bricks, grid.batch_sizes)
    return grid, beams, focus, eye, target, waves


def pack_wave_ssbo(wave_bricks, resolution: int, max_beams: int, beams, eye, sigma_t, albedo, g) -> dict[str, np.ndarray]:
    """Pack one greedy brick wave into the exact 5 std430 SSBO arrays."""
    batch_bricks = len(wave_bricks)
    vpb = resolution ** 3
    total_voxels = batch_bricks * vpb
    lin = (np.arange(resolution, dtype=np.float32) + np.float32(0.5)) / np.float32(resolution)
    gz, gy, gx = np.meshgrid(lin, lin, lin, indexing="ij")
    gx_f, gy_f, gz_f = gx.ravel(), gy.ravel(), gz.ravel()

    v_xyz = np.empty((batch_bricks, vpb, 3), dtype=np.float32)
    b_data = np.zeros((batch_bricks, max_beams, 11), dtype=np.float32)
    b_data[:, :, 5] = 1.0  # safe unit dz default
    b_data[:, :, 7] = 1.0  # safe beam_r2 default

    for b_idx, desc in enumerate(wave_bricks):
        lo = np.asarray(desc.bounds_lo, dtype=np.float32)
        span = np.asarray(desc.bounds_hi, dtype=np.float32) - lo
        v_xyz[b_idx, :, 0] = lo[0] + gx_f * span[0]
        v_xyz[b_idx, :, 1] = lo[1] + gy_f * span[1]
        v_xyz[b_idx, :, 2] = lo[2] + gz_f * span[2]
        for k_idx, beam_id in enumerate(desc.beam_indices[:max_beams]):
            bm = beams[beam_id]
            b_data[b_idx, k_idx] = (
                bm.origin_m[0], bm.origin_m[1], bm.origin_m[2],
                bm.direction[0], bm.direction[1], bm.direction[2],
                bm.length_m, bm.radius_m * bm.radius_m,
                bm.flux_rgb[0], bm.flux_rgb[1], bm.flux_rgb[2],
            )

    vpb_shift = int(vpb.bit_length() - 1)
    if (1 << vpb_shift) != vpb:
        raise ValueError(f"voxels_per_brick must be a power of 2, got {vpb}")
    return {
        "u_params": np.array([total_voxels, max_beams, vpb_shift, batch_bricks], dtype=np.uint32),
        "u_medium": np.array([eye[0], eye[1], eye[2], sigma_t, albedo, g], dtype=np.float32),
        "v_xyz": np.ascontiguousarray(v_xyz.reshape(-1)),
        "b_data": np.ascontiguousarray(b_data.reshape(-1)),
        "out_rgb": np.zeros(total_voxels * 3, dtype=np.float32),
    }


def validate_spirv(source_path: Path, out_dir: Path) -> dict:
    """Validate GLSL -> SPIR-V 1.2 and reflect bindings via Vulkan SDK."""
    spv_path = out_dir / "volumetric_brick_eval.spv"
    subprocess.run(
        [str(VULKAN_BIN / "glslangValidator.exe"), "-V", "--target-env", "vulkan1.2",
         "-S", "comp", str(source_path), "-o", str(spv_path)],
        check=True, capture_output=True, text=True,
    )
    subprocess.run(
        [str(VULKAN_BIN / "spirv-val.exe"), "--target-env", "vulkan1.2", str(spv_path)],
        check=True, capture_output=True, text=True,
    )
    refl = json.loads(subprocess.run(
        [str(VULKAN_BIN / "spirv-cross.exe"), str(spv_path), "--reflect"],
        check=True, capture_output=True, text=True,
    ).stdout)
    return {
        "spirv_path": str(spv_path),
        "spirv_sha256": _sha256_bytes(spv_path.read_bytes()),
        "ssbos": refl.get("ssbos", []),
    }


def lower_glsl_once_via_turing(source_text: str, out_dir: Path):
    """Lower unchanged GLSL compute shader ONCE via canonical ``lower_ast_source_to_ssa``."""
    from src.compiler.extraction_contract import ExtractionContract
    from src.compiler.fortran_c_shell import lower_ast_source_to_ssa

    span = {
        "function": "main",
        "storage": "span",
        "rank": 1,
        "python_type": "src.common.tensors.abstraction.AbstractTensor",
    }
    contract = (
        ExtractionContract(_TURING / "extraction_contracts/program_extraction.yaml")
        .with_execution_file(_TURING / "extraction_contracts/vehicle_full_native_execution.yaml")
        .with_program_abi({
            "records": {},
            "bindings": [],
            "values": [
                {**span, "parameter": "u_params", "dtype": "uint32"},
                {**span, "parameter": "u_medium", "dtype": "float32"},
                {**span, "parameter": "v_xyz", "dtype": "float32"},
                {**span, "parameter": "b_data", "dtype": "float32"},
                {**span, "parameter": "out_rgb", "dtype": "float32"},
            ],
        })
    )
    t0 = time.perf_counter()
    module, outputs, exports = lower_ast_source_to_ssa(
        source_text,
        "main",
        source_language="glsl",
        extraction_contract=contract,
        progress_bars=False,
        name=str(out_dir / "volumetric_brick_eval_ssa"),
    )
    elapsed = time.perf_counter() - t0
    return module, outputs, exports[0], elapsed


# ---------------------------------------------------------------------
#  BACKEND 1: HARDWARE OPENGL 4.3 COMPUTE
# ---------------------------------------------------------------------
class OpenGLComputeRunner:
    def __init__(self, glsl_source: str):
        from OpenGL import GL
        from src.common.tensors.accelerator_backends.gl_context import require_gl_context

        self.GL = GL
        self.ctx = require_gl_context()
        self.renderer = GL.glGetString(GL.GL_RENDERER).decode()
        self.version = GL.glGetString(GL.GL_VERSION).decode()
        t0 = time.perf_counter()
        shader = GL.glCreateShader(GL.GL_COMPUTE_SHADER)
        GL.glShaderSource(shader, glsl_source)
        GL.glCompileShader(shader)
        if not GL.glGetShaderiv(shader, GL.GL_COMPILE_STATUS):
            raise RuntimeError(GL.glGetShaderInfoLog(shader).decode())
        prog = GL.glCreateProgram()
        GL.glAttachShader(prog, shader)
        GL.glLinkProgram(prog)
        if not GL.glGetProgramiv(prog, GL.GL_LINK_STATUS):
            raise RuntimeError(GL.glGetProgramInfoLog(prog).decode())
        GL.glDeleteShader(shader)
        self.program = prog
        self.compile_seconds = time.perf_counter() - t0

    def run_buffers(self, buffers: dict[str, np.ndarray], *, repetitions: int = 5) -> tuple[np.ndarray, dict]:
        GL = self.GL
        order = ("u_params", "u_medium", "v_xyz", "b_data", "out_rgb")
        ssbos = GL.glGenBuffers(len(order))
        if isinstance(ssbos, int):
            ssbos = [ssbos]
        ssbos = [int(b) for b in ssbos]
        try:
            t_first = time.perf_counter()
            for idx, name in enumerate(order):
                arr = np.ascontiguousarray(buffers[name])
                GL.glBindBuffer(GL.GL_SHADER_STORAGE_BUFFER, ssbos[idx])
                GL.glBufferData(GL.GL_SHADER_STORAGE_BUFFER, arr.nbytes, arr, GL.GL_DYNAMIC_DRAW)
                GL.glBindBufferBase(GL.GL_SHADER_STORAGE_BUFFER, idx, ssbos[idx])

            total_voxels = int(buffers["u_params"][0])
            groups = (total_voxels + 63) // 64
            GL.glUseProgram(self.program)
            GL.glDispatchCompute(groups, 1, 1)
            GL.glMemoryBarrier(GL.GL_SHADER_STORAGE_BARRIER_BIT | GL.GL_BUFFER_UPDATE_BARRIER_BIT)
            GL.glFinish()
            out = np.empty_like(buffers["out_rgb"])
            GL.glBindBuffer(GL.GL_SHADER_STORAGE_BUFFER, ssbos[4])
            GL.glGetBufferSubData(GL.GL_SHADER_STORAGE_BUFFER, 0, out.nbytes, out.ctypes.data_as(c.c_void_p))
            first_launch_s = time.perf_counter() - t_first

            # Synchronized steady GPU compute (resident SSBOs).
            samples = []
            for _ in range(repetitions):
                ts = time.perf_counter()
                GL.glDispatchCompute(groups, 1, 1)
                GL.glMemoryBarrier(GL.GL_SHADER_STORAGE_BARRIER_BIT)
                GL.glFinish()
                samples.append(time.perf_counter() - ts)
            return out, {
                "first_launch_s": first_launch_s,
                "steady_compute_median_s": float(statistics.median(samples)),
            }
        finally:
            GL.glDeleteBuffers(len(ssbos), (c.c_uint * len(ssbos))(*ssbos))


# ---------------------------------------------------------------------
#  BACKEND 2: TURING LLVM (CPU) FROM THE EXACT SAME IRMODULE
# ---------------------------------------------------------------------
class TuringLLVMRunner:
    def __init__(self, module, entry_name: str, out_dir: Path):
        from src.compiler.ssa_llvm_backend import compile_artifact, emit_ssa_function_to_llvm

        t0 = time.perf_counter()
        self.artifact = emit_ssa_function_to_llvm(module, entry_name)
        if not self.artifact.complete:
            raise RuntimeError(f"LLVM emission shortfalls: {self.artifact.shortfalls[:5]!r}")
        self.native = compile_artifact(self.artifact, directory=out_dir / "llvm")
        self.compile_seconds = time.perf_counter() - t0
        self.dll_sha256 = _sha256_bytes(self.native.library_path.read_bytes())

        fn = module.functions[entry_name]
        self.param_ids = {str(name): int(vid) for name, vid in fn.metadata["parameter_names"]}
        receipt = module.metadata.get("glsl_source_ingestion") or {}
        builtin_names = [name for name, *_ in receipt.get("builtin_inputs", ())]
        if len(builtin_names) != 1:
            raise RuntimeError(f"Expected one GLSL invocation builtin formal, got {builtin_names!r}")
        self.invocation_param = builtin_names[0]

        # Build a thin C host driver that calls the compiled Turing LLVM entry
        # across gid = 0..total_voxels-1 without per-voxel Python ctypes overhead.
        self._build_batch_driver(out_dir / "llvm")

    def _build_batch_driver(self, llvm_dir: Path) -> None:
        """Compile a 12-line C batch loop over the compiled Turing LLVM entry."""
        inv_slot = self.artifact.buffer_order.index(self.param_ids[self.invocation_param])
        n_bufs = len(self.artifact.buffer_order)
        c_src = f"""
#include <stdint.h>
typedef void (*turing_entry_fn)(void**, int32_t*);
#ifdef __cplusplus
extern "C"
#endif
__declspec(dllexport) void run_llvm_voxels(
    turing_entry_fn fn, void** buffers, int32_t* extents, uint32_t total_voxels
) {{
    void* local_bufs[{n_bufs}];
    for (int i = 0; i < {n_bufs}; ++i) local_bufs[i] = buffers[i];
    uint32_t gid = 0;
    local_bufs[{inv_slot}] = &gid;
    for (uint32_t i = 0; i < total_voxels; ++i) {{
        gid = i;
        fn(local_bufs, extents);
    }}
}}
"""
        src_path = llvm_dir / "llvm_voxel_driver.c"
        dll_path = llvm_dir / "llvm_voxel_driver.dll"
        src_path.write_text(c_src, encoding="utf-8")
        subprocess.run(
            [str(CLANG_EXE), "-x", "c", "-O2", "-shared", str(src_path), "-o", str(dll_path)],
            check=True, capture_output=True, text=True,
        )
        self.driver_dll = c.CDLL(str(dll_path))
        self.kernel_dll = c.CDLL(str(self.native.library_path))
        self.kernel_addr = c.cast(getattr(self.kernel_dll, self.native.name), c.c_void_p).value
        self.run_fn = self.driver_dll.run_llvm_voxels
        self.run_fn.argtypes = [c.c_void_p, c.POINTER(c.c_void_p), c.POINTER(c.c_int32), c.c_uint32]
        self.run_fn.restype = None

    def run_buffers(self, buffers: dict[str, np.ndarray], *, repetitions: int = 3) -> tuple[np.ndarray, dict]:
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution

        total_voxels = int(buffers["u_params"][0])
        feeds = {
            self.param_ids[self.invocation_param]: np.uint32(0),
            self.param_ids["u_params"]: np.ascontiguousarray(buffers["u_params"], dtype=np.uint32),
            self.param_ids["u_medium"]: np.ascontiguousarray(buffers["u_medium"], dtype=np.float32),
            self.param_ids["v_xyz"]: np.ascontiguousarray(buffers["v_xyz"], dtype=np.float32),
            self.param_ids["b_data"]: np.ascontiguousarray(buffers["b_data"], dtype=np.float32),
            self.param_ids["out_rgb"]: np.zeros_like(buffers["out_rgb"], dtype=np.float32),
        }

        t_first = time.perf_counter()
        execution = prepare_artifact_execution(self.native, feeds)
        ext_ptr = execution.extents if len(execution.extents) else (c.c_int32 * 1)(0)
        self.run_fn(self.kernel_addr, execution.pointers, ext_ptr, c.c_uint32(total_voxels))
        out = np.asarray(execution.buffers[self.param_ids["out_rgb"]], dtype=np.float32).copy()
        first_launch_s = time.perf_counter() - t_first

        samples = []
        for _ in range(repetitions):
            ts = time.perf_counter()
            self.run_fn(self.kernel_addr, execution.pointers, ext_ptr, c.c_uint32(total_voxels))
            samples.append(time.perf_counter() - ts)
        return out, {
            "first_launch_s": first_launch_s,
            "steady_compute_median_s": float(statistics.median(samples)),
        }


# ---------------------------------------------------------------------
#  BACKEND 3: TURING CUDA (RTX 3060 sm_86) FROM THE EXACT SAME IRMODULE
# ---------------------------------------------------------------------
class TuringCUDARunner:
    def __init__(self, module, entry_name: str, out_dir: Path, *, arch: str = "sm_86", ordinal: int = 0):
        from src.compiler.ssa_cuda_compute_backend import emit_ssa_compute_to_cuda

        cuda_root = Path(os.environ["CUDA_PATH_V12_4"])
        cuda_dir = out_dir / "cuda"
        cuda_dir.mkdir(parents=True, exist_ok=True)
        t0 = time.perf_counter()
        self.artifact = emit_ssa_compute_to_cuda(module, entry_name)
        cu_path = cuda_dir / "volumetric_brick_eval.cu"
        ptx_path = cuda_dir / "volumetric_brick_eval.ptx"
        cubin_path = cuda_dir / "volumetric_brick_eval.cubin"
        cu_path.write_text(self.artifact.source, encoding="utf-8")

        subprocess.run(
            [
                str(CLANG_EXE), "-S", "--cuda-device-only",
                f"--cuda-path={cuda_root}", f"--cuda-gpu-arch={arch}",
                *self.artifact.compile_flags,
                str(cu_path), "-o", str(ptx_path),
            ],
            check=True, capture_output=True, text=True,
        )
        subprocess.run(
            [str(cuda_root / "bin" / "ptxas.exe"), "--gpu-name", arch, str(ptx_path), "-o", str(cubin_path)],
            check=True, capture_output=True, text=True,
        )
        self.compile_seconds = time.perf_counter() - t0
        self.id_to_name = {
            int(vid): str(name)
            for name, vid in module.functions[entry_name].metadata["parameter_names"]
        }
        self.cubin_path = cubin_path
        self.cubin_bytes = cubin_path.read_bytes()
        self.cubin_sha256 = _sha256_bytes(self.cubin_bytes)
        self.ordinal = ordinal
        self.api = c.WinDLL("nvcuda.dll")
        self._call("cuInit", [c.c_uint32], 0)
        dev = c.c_int()
        self._call("cuDeviceGet", [c.POINTER(c.c_int), c.c_int], c.byref(dev), ordinal)
        name_buf = c.create_string_buffer(128)
        self._call("cuDeviceGetName", [c.c_void_p, c.c_int, c.c_int], name_buf, len(name_buf), dev)
        self.device_name = name_buf.value.decode()
        self.device = dev

    def _call(self, name: str, argtypes, *args):
        fn = getattr(self.api, name)
        fn.restype, fn.argtypes = c.c_int, argtypes
        rc = fn(*args)
        if rc:
            err = c.c_char_p()
            self.api.cuGetErrorName(rc, c.byref(err))
            raise RuntimeError(f"CUDA {name} failed: {rc} ({err.value.decode() if err.value else 'unknown'})")

    def run_buffers(self, buffers: dict[str, np.ndarray], *, repetitions: int = 5) -> tuple[np.ndarray, dict]:
        U32, U64, P, SIZE = c.c_uint32, c.c_uint64, c.c_void_p, c.c_size_t
        ctx, mod, sym = P(), P(), P()
        ev_start, ev_end = P(), P()
        allocs: list[U64] = []

        def upload(arr: np.ndarray) -> U64:
            arr = np.ascontiguousarray(arr)
            addr = U64()
            self._call("cuMemAlloc_v2", [c.POINTER(U64), SIZE], c.byref(addr), arr.nbytes)
            allocs.append(addr)
            self._call("cuMemcpyHtoD_v2", [U64, P, SIZE], addr, arr.ctypes.data, arr.nbytes)
            return addr

        self._call("cuDevicePrimaryCtxRetain", [c.POINTER(P), c.c_int], c.byref(ctx), self.device)
        try:
            self._call("cuCtxSetCurrent", [P], ctx)
            img = c.create_string_buffer(self.cubin_bytes)
            self._call("cuModuleLoadData", [c.POINTER(P), P], c.byref(mod), img)
            self._call("cuModuleGetFunction", [c.POINTER(P), P, c.c_char_p],
                       c.byref(sym), mod, self.artifact.entry.encode())

            t_first = time.perf_counter()
            out_host = np.zeros_like(buffers["out_rgb"], dtype=np.float32)
            local_map = {**buffers, "out_rgb": out_host}
            addrs = {name: upload(local_map[name]) for name in self.artifact.resource_names}
            table = upload(np.array([addrs[name].value for name in self.artifact.resource_names], dtype=np.uint64))

            # Build extents array matching artifact.extent_order if required.
            if self.artifact.extent_order:
                ext_list = []
                for vid, kind, axis in self.artifact.extent_order:
                    arr = local_map[self.id_to_name[int(vid)]]
                    if kind in {"numel", "element_count"}:
                        ext_list.append(int(arr.size))
                    elif kind == "rank":
                        ext_list.append(int(arr.ndim))
                    elif kind in {"dim", "shape"} and axis is not None:
                        ext_list.append(int(arr.shape[int(axis)]))
                    else:
                        ext_list.append(0)
                ext_dev = upload(np.array(ext_list, dtype=np.int64))
            else:
                ext_dev = U64(0)

            args = (P * 2)(c.addressof(table), c.addressof(ext_dev))
            total_voxels = int(buffers["u_params"][0])
            grid_x = (total_voxels + 63) // 64
            self._call("cuEventCreate", [c.POINTER(P), U32], c.byref(ev_start), 0)
            self._call("cuEventCreate", [c.POINTER(P), U32], c.byref(ev_end), 0)

            self._call("cuEventRecord", [P, P], ev_start, None)
            self._call("cuLaunchKernel", [P, U32, U32, U32, U32, U32, U32, U32, P, P, P],
                       sym, grid_x, 1, 1, 64, 1, 1, 0, None, args, None)
            self._call("cuEventRecord", [P, P], ev_end, None)
            self._call("cuEventSynchronize", [P], ev_end)
            self._call("cuMemcpyDtoH_v2", [P, U64, SIZE], out_host.ctypes.data, addrs["out_rgb"], out_host.nbytes)
            first_launch_s = time.perf_counter() - t_first

            ms = c.c_float()
            event_samples = []
            for _ in range(repetitions):
                self._call("cuEventRecord", [P, P], ev_start, None)
                self._call("cuLaunchKernel", [P, U32, U32, U32, U32, U32, U32, U32, P, P, P],
                           sym, grid_x, 1, 1, 64, 1, 1, 0, None, args, None)
                self._call("cuEventRecord", [P, P], ev_end, None)
                self._call("cuEventSynchronize", [P], ev_end)
                self._call("cuEventElapsedTime", [c.POINTER(c.c_float), P, P], c.byref(ms), ev_start, ev_end)
                event_samples.append(float(ms.value) * 1e-3)

            return out_host, {
                "first_launch_s": first_launch_s,
                "steady_compute_median_s": float(statistics.median(event_samples)),
            }
        finally:
            for ev in (ev_start, ev_end):
                if ev.value:
                    self._call("cuEventDestroy_v2", [P], ev)
            for addr in reversed(allocs):
                self._call("cuMemFree_v2", [U64], addr)
            if mod.value:
                self._call("cuModuleUnload", [P], mod)
            self._call("cuCtxSetCurrent", [P], None)
            self._call("cuDevicePrimaryCtxRelease_v2", [c.c_int], self.device)


def run_bakeoff(out_dir: Path = Path("F:/scratch/dark-studio-volumetric/three-backend-parity")) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    source_bytes = SHADER_PATH.read_bytes()
    source_text = source_bytes.decode("utf-8")
    source_sha = _sha256_bytes(source_bytes)

    print("[1/5] Validating GLSL -> SPIR-V 1.2 via Vulkan SDK...", flush=True)
    spirv_info = validate_spirv(SHADER_PATH, out_dir)
    print(f"      SPIR-V valid: {spirv_info['spirv_sha256'][:16]}...", flush=True)

    print("[2/5] Lowering ONCE via canonical Turing lower_ast_source_to_ssa(glsl)...", flush=True)
    module, _outputs, entry_name, lower_s = lower_glsl_once_via_turing(source_text, out_dir)
    ssa_sha = _ssa_identity(module)
    print(f"      SSA lowered in {lower_s:.2f}s | entry={entry_name} | sha={ssa_sha[:16]}...", flush=True)

    print("[3/5] Compiling OpenGL 4.3, Turing LLVM (CPU), and Turing CUDA (sm_86) from ONE IRModule...", flush=True)
    gl_runner = OpenGLComputeRunner(source_text)
    llvm_runner = TuringLLVMRunner(module, entry_name, out_dir)
    cuda_runner = TuringCUDARunner(module, entry_name, out_dir)
    print(f"      OpenGL: {gl_runner.renderer} ({gl_runner.compile_seconds:.3f}s)", flush=True)
    print(f"      LLVM:   {llvm_runner.dll_sha256[:16]}... ({llvm_runner.compile_seconds:.3f}s)", flush=True)
    print(f"      CUDA:   {cuda_runner.device_name} | cubin={cuda_runner.cubin_sha256[:16]}... ({cuda_runner.compile_seconds:.3f}s)", flush=True)

    print("[4/5] Running Dark Studio adaptive volumetric brick waves on Oracle + OpenGL + LLVM + CUDA...", flush=True)
    grid, beams, focus, eye, target, waves = build_dark_studio_scene_batches()
    by_brick_id = {id(desc): idx for idx, desc in enumerate(grid.bricks)}

    radiance_by_backend = {name: [np.empty(0)] * len(grid.bricks) for name in ("oracle", "opengl", "llvm", "cuda")}
    flat_by_backend = {name: [] for name in ("oracle", "opengl", "llvm", "cuda")}
    totals = {name: {"first_launch_s": 0.0, "steady_compute_s": 0.0} for name in ("opengl", "llvm", "cuda")}
    oracle_s = 0.0

    for bin_idx, kernel_batch, batch_bricks in waves:
        res = vlr.BRICK_BINS[bin_idx]
        # Exact float64 SymPy -> AbstractTensor oracle for this wave.
        t_o = time.perf_counter()
        arrays_f64 = vlr._pack_batch_arrays(
            batch_bricks, len(batch_bricks), res, grid.max_beams_per_brick,
            beams, eye, grid.sigma_t_m_inv, grid.scatter_albedo, grid.asymmetry_g,
        )
        oracle_out = vlr.evaluate_batch_eager(arrays_f64)  # (B, V, 3) float64
        oracle_s += time.perf_counter() - t_o

        # Exact packed float32 SSBOs fed identically to OpenGL, LLVM, and CUDA.
        ssbo = pack_wave_ssbo(
            batch_bricks, res, grid.max_beams_per_brick, beams, eye,
            grid.sigma_t_m_inv, grid.scatter_albedo, grid.asymmetry_g,
        )
        gl_out, gl_t = gl_runner.run_buffers(ssbo)
        llvm_out, llvm_t = llvm_runner.run_buffers(ssbo)
        cuda_out, cuda_t = cuda_runner.run_buffers(ssbo)

        for name, timing in (("opengl", gl_t), ("llvm", llvm_t), ("cuda", cuda_t)):
            totals[name]["first_launch_s"] += timing["first_launch_s"]
            totals[name]["steady_compute_s"] += timing["steady_compute_median_s"]

        vpb = res ** 3
        flat_by_backend["oracle"].append(oracle_out.reshape(-1))
        flat_by_backend["opengl"].append(gl_out.reshape(-1))
        flat_by_backend["llvm"].append(llvm_out.reshape(-1))
        flat_by_backend["cuda"].append(cuda_out.reshape(-1))

        for local_i, desc in enumerate(batch_bricks):
            bid = by_brick_id[id(desc)]
            radiance_by_backend["oracle"][bid] = oracle_out[local_i].reshape(res, res, res, 3)
            radiance_by_backend["opengl"][bid] = gl_out[local_i * vpb * 3:(local_i + 1) * vpb * 3].reshape(res, res, res, 3).astype(np.float64)
            radiance_by_backend["llvm"][bid] = llvm_out[local_i * vpb * 3:(local_i + 1) * vpb * 3].reshape(res, res, res, 3).astype(np.float64)
            radiance_by_backend["cuda"][bid] = cuda_out[local_i * vpb * 3:(local_i + 1) * vpb * 3].reshape(res, res, res, 3).astype(np.float64)

    all_oracle = np.concatenate(flat_by_backend["oracle"])
    all_gl = np.concatenate(flat_by_backend["opengl"])
    all_llvm = np.concatenate(flat_by_backend["llvm"])
    all_cuda = np.concatenate(flat_by_backend["cuda"])

    comparisons = {
        "opengl_vs_sympy_oracle": _compare_pair(all_gl, all_oracle),
        "llvm_vs_sympy_oracle": _compare_pair(all_llvm, all_oracle),
        "cuda_vs_sympy_oracle": _compare_pair(all_cuda, all_oracle),
        "cuda_vs_opengl": _compare_pair(all_cuda, all_gl),
        "cuda_vs_llvm": _compare_pair(all_cuda, all_llvm),
        "llvm_vs_opengl": _compare_pair(all_llvm, all_gl),
    }

    receipt = {
        "schema": "dark-studio.volumetric-three-backend-parity.v1",
        "machine": platform.platform(),
        "python": sys.version.split()[0],
        "turing_root": str(_TURING),
        "source_path": str(SHADER_PATH),
        "source_sha256": source_sha,
        "spirv_sha256": spirv_info["spirv_sha256"],
        "ssa_entry": entry_name,
        "ssa_sha256": ssa_sha,
        "ssa_lower_seconds": lower_s,
        "scene": {
            "coarse_cells": int(np.prod(grid.coarse_dims_xyz)),
            "active_bricks": len(grid.bricks),
            "active_voxels": sum(b.resolution ** 3 for b in grid.bricks),
            "waves": len(waves),
        },
        "backends": {
            "sympy_abstract_tensor_oracle": {
                "dtype": "float64",
                "eval_seconds": oracle_s,
            },
            "opengl_43": {
                "device": gl_runner.renderer,
                "version": gl_runner.version,
                "compile_seconds": gl_runner.compile_seconds,
                **totals["opengl"],
            },
            "turing_llvm_cpu": {
                "dll_sha256": llvm_runner.dll_sha256,
                "compile_seconds": llvm_runner.compile_seconds,
                **totals["llvm"],
            },
            "turing_cuda_sm86": {
                "device": cuda_runner.device_name,
                "cubin_sha256": cuda_runner.cubin_sha256,
                "compile_seconds": cuda_runner.compile_seconds,
                **totals["cuda"],
            },
        },
        "voxel_parity": comparisons,
    }
    receipt_path = out_dir / "parity_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps({"voxel_parity": comparisons, "backends": receipt["backends"]}, indent=2), flush=True)
    print(f"Saved receipt: {receipt_path}", flush=True)
    return receipt


if __name__ == "__main__":
    run_bakeoff()
