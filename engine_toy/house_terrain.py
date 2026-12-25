"""Grading brushes and conservative thermal erosion for the authored yard."""

from math import ceil, fsum, sqrt

import numpy as np

REPOSE_RISE_PER_METRE = 1 / sqrt(3)
THERMAL_TRANSFER = 1 / 8

# The same loam, sand and clay addresses as the wheelbarrow's soil cards.
# These are wall press limits in metres per second.
PRESS_SPEED = {"loam": .035, "sand": .05, "clay": .018}
BASEMENT_SOIL_REGIONS = ("lab-front", "garage-east")
TOPSOIL_DEPTH_M = .60
STONE_DEPTH_M = 2.40

# What the lot's ground is made of, by depth below the grade it is dug from: topsoil, a clay-loam subsoil and stone. (The
# wall press's excavate() counts topsoil and all that is under it.) A stratum runs from its depth down to the next one's. A vein is another material scattered through
# a stratum in pockets (an ore, a pocket of oil): none is declared yet, and one is added by naming it here.
GROUND_STRATA = (
    {"material": "topsoil", "depth_m": 0.},
    {"material": "clay-loam-subsoil", "depth_m": TOPSOIL_DEPTH_M},
    {"material": "stone", "depth_m": STONE_DEPTH_M},
)


def ground_materials(strata=GROUND_STRATA):
    """Every material the ground holds, each once, in the order the dug cells count them."""
    names = []
    for row in strata:
        for name in (row["material"], row.get("vein")):
            if name is not None and name not in names:
                names.append(name)
    return tuple(names)


def ground_strata(strata=GROUND_STRATA):
    """The strata as the ground machine takes them: depth, material, vein and the vein's share, by material number."""
    names = ground_materials(strata)
    rows = []
    for row in strata:
        share = float(row.get("vein_fraction", 0.))
        if not 0. <= share < 1. or (share > 0.) != ("vein" in row):
            raise ValueError("A vein has a material and a share between none and all of its stratum")
        if rows and row["depth_m"] <= rows[-1][0] or not rows and row["depth_m"] != 0.:
            raise ValueError("Strata start at the grade and go down")
        rows.append((float(row["depth_m"]), names.index(row["material"]),
                     names.index(row["vein"]) if "vein" in row else names.index(row["material"]), share))
    return tuple(rows)


def rectangle_overlap(a, b):
    left, right = max(a[0], b[0]), min(a[1], b[1])
    back, front = max(a[2], b[2]), min(a[3], b[3])
    return (left, right, back, front) if left < right and back < front else None


def rectangle_area(rect):
    left, right, back, front = rect
    return (right-left)*(front-back)


def subtract_rectangle(rect, cut):
    """Partition a rectangle into the area outside an occupied footprint."""
    overlap = rectangle_overlap(rect, cut)
    if overlap is None:
        return [rect]
    left, right, back, front = rect
    a, b, c, d = overlap
    return [piece for piece in ((left,a,back,front),(b,right,back,front),(a,b,back,c),(a,b,d,front))
            if rectangle_area(piece)>0]


def excavate(cuts, region, footprint, occupied, floor_to_grade, cavity_m3):
    """Squeeze virgin material from the wall sweep into the region above it."""
    fresh = [footprint]
    for bound in (*occupied, *(cut["footprint_m"] for cut in cuts)):
        fresh = [piece for rect in fresh for piece in subtract_rectangle(rect,bound)]
    free_void = max(0.,cavity_m3 - fsum(cut["cavity_m3"] for cut in cuts if cut["region"]==region))
    topsoil = min(TOPSOIL_DEPTH_M,floor_to_grade)
    result = list(cuts)
    for rect in fresh:
        area = rectangle_area(rect)
        if area<=1e-10:
            continue
        soil, stone = area*topsoil, area*(floor_to_grade-topsoil)
        absorbed = min(free_void,soil+stone)
        result.append({"region":region,"footprint_m":rect,"soil_m3":soil,"stone_m3":stone,"cavity_m3":absorbed})
        free_void -= absorbed
    return tuple(result)


def surface_heave(cuts, receivers, lawn):
    """Spread the region's displaced material over exposed lawn with a raised crown."""
    for region, (left,right,back,front) in receivers.items():
        volume = fsum(cut["soil_m3"]+cut["stone_m3"]-cut["cavity_m3"] for cut in cuts if cut["region"]==region)
        if volume <= 0:
            continue
        weights = []
        gx, gz = np.linspace(left,right,9), np.linspace(back,front,7)
        for i, (a,b) in enumerate(zip(gx,gx[1:])):
            for j, (c,d) in enumerate(zip(gz,gz[1:])):
                # Rise increases toward the middle of the receiving strip.
                weight = float(min(i+1,8-i)*min(j+1,6-j))
                for bounds in lawn:
                    if overlap := rectangle_overlap((a,b,c,d),bounds):
                        weights.append((overlap,weight))
        scale = fsum(rectangle_area(rect)*weight for rect,weight in weights)
        if not scale:
            raise ValueError(f"The {region} soil region has no exposed ground for displaced material")
        for rect, weight in weights:
            yield rect, volume*weight/scale


def raise_tiles(tiles, heave):
    for left,right,back,front,height in tiles:
        rest = [(left,right,back,front)]
        for bounds, rise in heave:
            remaining = []
            for rect in rest:
                if overlap := rectangle_overlap(rect,bounds):
                    yield *overlap,height+rise
                    remaining.extend(subtract_rectangle(rect,overlap))
                else:
                    remaining.append(rect)
            rest = remaining
        for rect in rest:
            yield *rect,height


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
