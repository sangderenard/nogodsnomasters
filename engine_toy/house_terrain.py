"""Grading brushes and conservative thermal erosion for the authored yard."""

from math import ceil, sqrt

import numpy as np

REPOSE_RISE_PER_METRE = 1 / sqrt(3)
THERMAL_TRANSFER = 1 / 8


def thermal_erosion(height, passes, cell_size):
    """Move loose soil downhill above a 30 degree angle of repose."""
    heights = np.array(height, dtype=float, copy=True)
    for _ in range(passes):
        delta = np.zeros_like(heights)
        for axis, spacing in enumerate(cell_size):
            view = np.moveaxis(heights, axis, 0)
            movement = np.moveaxis(delta, axis, 0)
            slope = view[:-1] - view[1:]
            excess = np.maximum(np.abs(slope) - spacing * REPOSE_RISE_PER_METRE, 0)
            transfer = np.sign(slope) * excess * THERMAL_TRANSFER
            movement[:-1] -= transfer
            movement[1:] += transfer
        heights += delta
    return heights


def compile_thermal_flux(destination):
    """One signed neighbor exchange from the same angle-of-repose law."""
    from sympy import Eq, Max
    from crt_law_kit import s
    from light_thermal import _compile

    slope = s("height_a") - s("height_b")
    threshold = s("spacing") * REPOSE_RISE_PER_METRE
    flux = (Max(0, slope - threshold) - Max(0, -slope - threshold)) * THERMAL_TRANSFER
    kernel = _compile((Eq(s("flux"), flux),), "yard_thermal_flux", destination)
    return {"library": kernel.library_path.name, "entry": kernel.name,
            "inputs": kernel.input_names, "outputs": kernel.output_names}


def graded_heights(x_center, z_center, brushes, passes, spacing):
    heights = np.zeros((x_center.size, z_center.size))
    for x, z, radius, rise, *shape in brushes:
        dx, dz = x_center[:,None]-x, z_center[None,:]-z
        if shape:
            heights += rise * ((np.abs(dx) <= radius) & (np.abs(dz) <= radius))
        else:
            distance = np.hypot(dx,dz)
            heights += rise * np.maximum(1 - (distance / radius) ** 2, 0) ** 2
    if np.max(np.abs(heights)) > 1:
        raise ValueError("Yard grading is limited to one metre above or below grade")
    return thermal_erosion(heights, passes, (spacing,spacing))


def yard_tiles(left, right, back, front, brushes, passes):
    """Sample edited patches and keep untouched lawn as one authored surface."""
    brushes = [(x, z, radius, rise, *shape) for x, z, radius, rise, *shape in brushes
               if left - radius < x < right + radius and back - radius < z < front + radius]
    if not brushes:
        yield left, right, back, front, 0.
        return

    spacing = .5
    margin = spacing * (passes + 1)
    x_low = max(left, min(x-radius for x,_,radius,*_ in brushes) - margin)
    x_high = min(right, max(x+radius for x,_,radius,*_ in brushes) + margin)
    z_low = max(back, min(z-radius for _,z,radius,*_ in brushes) - margin)
    z_high = min(front, max(z+radius for _,z,radius,*_ in brushes) + margin)
    for a, b, c, d in ((left, x_low, back, front), (x_high, right, back, front),
                       (x_low, x_high, back, z_low), (x_low, x_high, z_high, front)):
        if a < b and c < d:
            yield a, b, c, d, 0.

    def edges(low, high):
        if (high-low)/spacing > 96:
            return np.linspace(low, high, 97)
        snapped = np.arange(ceil(low/spacing)*spacing, high, spacing)
        return np.r_[low, snapped[snapped > low], high]

    x_edges, z_edges = edges(x_low,x_high), edges(z_low,z_high)
    x_center = (x_edges[1:] + x_edges[:-1]) / 2
    z_center = (z_edges[1:] + z_edges[:-1]) / 2
    heights = graded_heights(x_center, z_center, brushes, passes, spacing)
    for (i, j), height in np.ndenumerate(heights):
        yield x_edges[i], x_edges[i+1], z_edges[j], z_edges[j+1], float(height)
