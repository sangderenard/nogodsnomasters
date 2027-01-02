"""Range-only registration to a removable Cornerstone on the optical breadboard.

Input units are metres in *each detector's own frame*. No scene transforms,
surface IDs, object geometry buffers or hit normals cross this boundary.
"""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.transform import Rotation


@dataclass(frozen=True)
class Survey:
    # Columns of axes are head right, up, forward in the shared gauge frame.
    centre: np.ndarray
    axes: np.ndarray
    face_samples: np.ndarray
    move_error_m: float
    fit_rms_m: float

    def transform(self, points):
        return np.asarray(points) @ self.axes.T + self.centre

    def relative_to(self, other):
        return other.axes.T @ (self.centre-other.centre), other.axes.T @ self.axes


def _faces(points):
    """Find the three orthogonal, *visible* planes using neighbouring beam returns."""
    p = points[:-1, :-1]
    normals = np.cross(points[:-1, 1:]-p, points[1:, :-1]-p)
    usable = np.isfinite(normals).all(axis=-1) & (np.linalg.norm(normals, axis=-1)>0)
    samples = p[usable]
    n = normals[usable]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    n[(samples*n).sum(axis=1)>0] *= -1
    # A right angle separates adjacent faces. Use only the central quarter
    # of that angle around each mode, excluding pixels straddling edges.
    cone = np.cos(np.pi/8)
    planes = []
    for _ in range(3):
        if len(n)<3:
            raise ValueError("Insufficient view of three gauge faces")
        similarity = n @ n.T
        seed = np.argmax((similarity>cone).sum(axis=1))
        near = similarity[seed]>cone
        q = samples[near]
        if len(q)<3:
            raise ValueError("Cannot identify three occupied gauge faces")
        # The median of local normals is insensitive to boundary triangles.
        axis = np.median(n[near],axis=0)
        axis /= np.linalg.norm(axis)
        keep = np.abs(n @ axis)<np.sin(np.pi/8)
        planes.append(axis)
        n, samples = n[keep], samples[keep]
    return np.array(planes)


def _patches(points, axes):
    """Recover the three perpendicular planes. Exclude their silhouette edges."""
    p = points[1:-1,1:-1]
    a = points[1:-1,2:]-points[1:-1,:-2]
    b = points[2:,1:-1]-points[:-2,1:-1]
    normal = np.cross(a,b)
    valid = np.isfinite(normal).all(axis=-1) & (np.linalg.norm(normal,axis=-1)>0)
    n = normal[valid]
    n /= np.linalg.norm(n,axis=1,keepdims=True)
    patches = []
    for axis in axes:
        # Select the constant, camera-facing surface along this normal.
        q = p[valid][np.abs(n @ axis)>np.cos(np.pi/8)]
        if len(q)<3 or np.linalg.matrix_rank(q-q.mean(axis=0))<2:
            raise ValueError("A gauge face is absent or edge-on")
        # In the outward direction the visible plane is the outer envelope.
        offsets = q @ axis
        median = np.median(offsets)
        mad = np.median(np.abs(offsets-median))
        q = q[np.abs(offsets-median)<=max(5*mad,np.spacing(abs(median)))]
        if len(q)<3 or np.linalg.matrix_rank(q-q.mean(axis=0))<2:
            raise ValueError("Insufficient planar support")
        patches.append(q)
    return patches


def register(directions, scans, *, edge_m, pitch_m):
    """Home, +X and +Z gauge rasters. Return one locally surveyed head pose."""
    if not np.isfinite([edge_m,pitch_m]).all() or min(edge_m,pitch_m)<=0:
        raise ValueError("Supply positive gauge dimensions")
    ranges = np.asarray(scans, dtype=float)
    if (directions.ndim!=3 or directions.shape[-1]!=3 or
            ranges.shape!=(3,*directions.shape[:-1]) or
            not np.allclose(np.linalg.norm(directions,axis=-1),1.)):
        raise ValueError("Use three range rasters and their calibrated unit directions")
    clouds = ranges[...,None]*directions
    normals = _faces(clouds[0])
    patches = [_patches(p,normals) for p in clouds]
    fitted = []
    for face,axis in enumerate(normals):
        pooled = np.concatenate([s[face]-s[face].mean(axis=0) for s in patches])
        _,_,v = np.linalg.svd(pooled,full_matrices=False)
        fitted.append(v[-1] if v[-1] @ axis>0 else -v[-1])
    fitted = np.array(fitted)
    offsets = np.array([[s[i].mean(axis=0) @ n for i,n in enumerate(fitted)] for s in patches])
    change = offsets[1:]-offsets[:1]
    _,(x,z) = linear_sum_assignment(-np.abs(change))
    y, = set(range(3))-{x,z}
    order = [x,y,z]
    signs = np.array([np.sign(change[0,x]),1.,np.sign(change[1,z])])
    basis = fitted[order]*signs[:,None]
    if np.linalg.det(basis)<=0:
        raise ValueError("Gauge moves do not establish a right-handed frame")
    # Solve for a proper rigid rotation, no scale or reflection.
    rotation,_ = Rotation.align_vectors(np.eye(3),basis)
    axes = rotation.as_matrix()
    measured = axes*signs[:,None]
    positions = np.array([[s[i].mean(axis=0) @ n for i,n in zip(order,measured)] for s in patches])
    moves = pitch_m*np.eye(3)[[0,2]]*signs
    error = np.max(np.abs(positions[1:]-positions[0]-moves))
    if error>=pitch_m/2:
        raise ValueError("The measured shifts do not resolve the indexed moves")
    residuals = np.concatenate([s[i] @ measured[j]-positions[k,j]
                                for k,s in enumerate(patches) for j,i in enumerate(order)])
    centre = signs*(edge_m/2-positions[0])
    return Survey(centre,axes,np.array([[len(s[i]) for i in order] for s in patches]),
                  float(error),float(np.sqrt(np.mean(residuals**2))))

