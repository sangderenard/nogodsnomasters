"""One requested measurement from each fitted drone head in a single Spectral T1 job.

No frame clock. The scene owner supplies its posed triangles and the worker
owns the GL context. Its caller submits once and polls on later turns.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np


HEADS = ("forward", "left", "right", "rear", "high", "low")
SIDE = 32
INTENT_WORDS, HIT_WORDS = 86, 93


def sightlines(machine, *, side=SIDE, field_deg=90., transform=None):
    """Use the optical poles of the fitted lenses and the current body pose (column convention)."""
    if not isinstance(side, int) or side < 1 or not 0 < field_deg < 180:
        raise ValueError("Use a positive grid dimension and a field of view below 180 degrees")
    lenses = [p for p in machine.parts if p.part_role == "camera-lens"]
    by_index = {p.attributes.get("camera_index"): p for p in lenses}
    if len(lenses) != len(HEADS) or set(by_index) != set(range(len(HEADS))):
        raise ValueError("Fit all six indexed range heads once")
    pose = np.eye(4) if transform is None else np.asarray(transform, dtype=float)
    if pose.shape != (4,4) or not np.isfinite(pose).all():
        raise ValueError("Supply the body-to-scene transform")
    span = ((np.arange(side)+.5) * (2./side) - 1.) * np.tan(np.deg2rad(field_deg / 2.))
    x, y = np.meshgrid(span, -span)
    records = np.zeros((len(HEADS), side, side, INTENT_WORDS), np.float32)
    for i, grid in enumerate(records):
        lens = by_index[i]
        a = lens.attributes
        forward = np.asarray(a["camera_forward"], dtype=float)
        forward = forward / np.linalg.norm(forward)
        if not np.allclose(forward, a["lathe_axis"]):
            raise ValueError(f"{lens.identity} optical axis disagrees with its mount")
        eye = np.asarray(lens.position) + forward * max(z for z, _ in a["lathe_profile_m"])
        across = np.cross((0., 1., 0.), forward)
        if np.linalg.norm(across) == 0:
            across = np.array((1., 0., 0.))
        across /= np.linalg.norm(across)
        up = np.cross(forward, across)
        local = forward + x[..., None]*across + y[..., None]*up
        grid[..., :3] = pose[:3,:3] @ eye + pose[:3,3]
        world = local @ pose[:3,:3].T
        grid[..., 3:6] = world / np.linalg.norm(world, axis=-1, keepdims=True)
        grid.view(np.int32)[..., 9] = i
    return tag_batch(records)


def tag_batch(records):
    """Preserve a unique return address per beam through T1 compaction."""
    flat = records.reshape(-1, INTENT_WORDS)
    flat.view(np.int32)[:, 7] = -1
    flat.view(np.uint32)[:, 13] = np.arange(len(flat))
    flat[:, 22] = 1.
    return records


def scene_buffers(triangles, bvh_builder):
    """Convert Spectral's _build_gpu_bvh output to GlPipelineDispatch's T1 ABI."""
    tri = np.ascontiguousarray(triangles, dtype=np.float32)
    if tri.ndim != 3 or tri.shape[1:] != (3, 3) or not len(tri) or not np.isfinite(tri).all():
        raise ValueError("Supply finite, posed scene triangles")
    tree, order = bvh_builder(tri)
    bvh = np.empty((len(tree), 10), np.float32)
    bvh[:, :6] = tree[:, [0,1,2,4,5,6]]
    bvh.view(np.int32)[:, 6:] = tree[:, [3,7,8,9]].astype(np.int32)
    bvh.view(np.int32)[:, 9] += bvh.view(np.int32)[:, 8]
    full = np.zeros((len(tri), 16), np.float32)
    full[:, :3] = tri[:,0]
    full[:, 3:6] = tri[:,1] - tri[:,0]
    full[:, 6:9] = tri[:,2] - tri[:,0]
    normal = np.cross(full[:,3:6], full[:,6:9])
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    np.divide(normal, length, out=full[:,9:12], where=length>0)
    full.view(np.int32)[:, 14:16] = -1
    return bvh, np.ascontiguousarray(order, np.int32), full


@dataclass(frozen=True)
class Scan:
    range_m: np.ndarray
    valid: np.ndarray
    # Inspection only. Geometry and surface orientation are not sensor readings.
    triangle: np.ndarray
    normal: np.ndarray


def readout(rows, counts, shape):
    """T1 compacts hits up and misses down. Reassemble by tag, never by arrival order."""
    size = int(np.prod(shape))
    if (rows.shape != (size, HIT_WORDS) or int(counts[0])+int(counts[1]) != size
            or counts[2] or counts[22] or counts[8] != size):
        raise ValueError("Incomplete T1 depth scan")
    tags = rows.view(np.uint32)[:, 21]
    if not np.array_equal(np.sort(tags), np.arange(size)):
        raise ValueError("Lost or duplicate T1 sample")
    ordered = np.empty_like(rows)
    ordered[tags] = rows
    triangle = ordered.view(np.int32)[:,14].copy()
    valid = triangle >= 0
    distances = ordered[:,12].copy()
    if (valid.sum() != counts[0] or not np.isfinite(distances[valid]).all()
            or np.any(distances[valid] <= 0)):
        raise ValueError("Invalid T1 return")
    distances[~valid] = np.nan
    normals = ordered[:,3:6].copy()
    normals[~valid] = np.nan
    return Scan(distances.reshape(shape), valid.reshape(shape), triangle.reshape(shape), normals.reshape(*shape,3))


class T1Scanner:
    """Resident scene buffers on the worker's own GL context. Never drives a canvas."""
    def __init__(self, spectral_root, geometry):
        from OpenGL import GL as gl
        from OpenGL.GL.shaders import compileProgram, compileShader

        path = Path(spectral_root)/"csrc"/"shaders"/"ray_bvh_intersect.comp.glsl"
        self.gl = gl
        self.program = compileProgram(compileShader(path.read_text(encoding="utf-8"), gl.GL_COMPUTE_SHADER))
        self.buffers = gl.glGenBuffers(8)
        self.fence = None
        self.latest = None
        self.capacity = int(gl.glGetIntegerv(gl.GL_MAX_SHADER_STORAGE_BLOCK_SIZE))
        self.upload(geometry)

    def _store(self, binding, data):
        gl = self.gl
        target = gl.GL_SHADER_STORAGE_BUFFER
        if data.nbytes > self.capacity:
            raise ValueError("T1 buffer exceeds the worker's device limit")
        gl.glBindBuffer(target, self.buffers[binding])
        gl.glBufferData(target, data.nbytes, data, gl.GL_DYNAMIC_DRAW)

    def upload(self, geometry):
        if self.fence is not None:
            raise RuntimeError("Finish the outstanding scan before changing the scene")
        for i, buf in enumerate(geometry, 3):
            self._store(i, buf)
        self.triangles = len(geometry[2])
        self._store(6, np.zeros(32*12, np.float32))
        self._store(7, np.zeros(2, np.float32))

    def submit(self, intents):
        if self.fence is not None:
            return False
        gl = self.gl
        if (intents.dtype != np.float32 or not intents.flags.c_contiguous or intents.ndim != 4
                or intents.shape[-1] != INTENT_WORDS):
            raise ValueError("Expected contiguous T1 measurement grids")
        self.shape = intents.shape[:-1]
        count = int(np.prod(self.shape))
        if count < 1 or count*HIT_WORDS*4 > self.capacity:
            raise ValueError("Depth scan exceeds the worker's single-batch capacity")
        control = np.zeros(24, np.uint32)
        control[8] = count
        self._store(0, intents)
        self._store(1, np.zeros((count, HIT_WORDS), np.float32))
        self._store(2, control)
        gl.glUseProgram(self.program)
        for i, buffer in enumerate(self.buffers):
            gl.glBindBufferBase(gl.GL_SHADER_STORAGE_BUFFER, i, buffer)
        for name, value in dict(n_intents=count, n_bands=1, n_mats=1, n_arenas=0, n_tris=self.triangles,
                                wave_base_floats=count*HIT_WORDS, wave_stride=0, wave_capacity=count).items():
            gl.glUniform1i(gl.glGetUniformLocation(self.program, name), value)
        gl.glDispatchCompute((count+63)//64, 1, 1)
        gl.glMemoryBarrier(gl.GL_BUFFER_UPDATE_BARRIER_BIT)
        self.fence = gl.glFenceSync(gl.GL_SYNC_GPU_COMMANDS_COMPLETE, 0)
        gl.glFlush()
        return True

    def poll(self):
        """A zero timeout leaves the previous good scan in latest."""
        if self.fence is None:
            return None
        gl = self.gl
        status = gl.glClientWaitSync(self.fence, 0, 0)
        if status == gl.GL_TIMEOUT_EXPIRED:
            return None
        gl.glDeleteSync(self.fence)
        self.fence = None
        if status == gl.GL_WAIT_FAILED:
            raise RuntimeError("T1 worker failed")

        def read(binding, dtype, size):
            gl.glBindBuffer(gl.GL_SHADER_STORAGE_BUFFER, self.buffers[binding])
            block = gl.glGetBufferSubData(gl.GL_SHADER_STORAGE_BUFFER, 0, size*4)
            return np.frombuffer(block, dtype=dtype)
        counts = read(2, np.uint32, 24)
        rows = read(1, np.float32, int(np.prod(self.shape))*HIT_WORDS).reshape(-1, HIT_WORDS)
        self.latest = readout(rows, counts, self.shape)
        return self.latest

    def close(self):
        if self.fence is not None:
            self.gl.glDeleteSync(self.fence)
            self.fence = None
        self.gl.glUseProgram(0)
        self.gl.glDeleteBuffers(len(self.buffers), self.buffers)
        self.gl.glDeleteProgram(self.program)
