"""Bodies for the rest of the coop's food chain (chicken_ecology): its plants, insects and decomposers.

Each agent of the flock's controller has its own place, heading, stock and genome. The hens had bodies; these give the others
theirs. Every body is modelled a metre under the coop's origin, looking along +z, and stays there while its agent is not alive;
the flock's row (chicken_flock.h, map_flock_bodies) poses it where the agent is, as big as its stock makes it. The sizes are of
the grown stock: .10 kg of plant, a 25 g insect, a 35 g worm.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin
from chicken_coop import RUN_END, RUN_FLOOR
from chicken_ecology import DECOMPOSER, HEN, INSECT, MIN_STOCK, PLANT, STOCK_TARGET, layout, population_counts
from light_table_parts import _machine
from light_table_scene import Placement

BURIED = 1.
NAMES = {HEN: "hen", PLANT: "plant", INSECT: "insect", DECOMPOSER: "worm"}
#: where each kind looks from, on its body, and how far off its face is seen
EYES = {PLANT: ((0., .165, .035), .42), INSECT: ((0., .030, .052), .19), DECOMPOSER: ((0., .017, .088), .21)}


def plant():
    m = _machine("coop-plant", "Clover", "Leaves on their stems, and a flower.")
    for i, (x, z, high, wide) in enumerate(((-.7, .3, .15, .034), (.6, .5, .13, .030), (.1, -.8, .17, .032))):
        m.parts.append(cbin._lathe(f"coop-plant.leaf_{i}", (0, 0, 0), (x * .55, 1, z * .55),
                                   [(0, .005), (.55 * high, wide * .55), (.8 * high, wide), (high, 0)],
                                   "garden-leaf" if i % 2 else "garden-leaf-light", segments=6, role="coop-life"))
    m.parts.append(cbin._lathe("coop-plant.flower", (0, .10, .008), (0, 1, .12),
                               [(0, .003), (.035, .004), (.040, .020), (.058, .016), (.066, 0)], "white-enamel", segments=8, role="coop-life"))
    return m


def insect():
    m = _machine("coop-insect", "Beetle", "Wing cases, a head and six legs.")
    m.parts.append(cbin._lathe("coop-insect.case", (0, .022, -.040), (0, 0, 1),
                               [(0, 0), (.012, .015), (.036, .022), (.058, .018), (.062, 0)], "blackened_steel", segments=9, role="coop-life"))
    m.parts.append(cbin._lathe("coop-insect.head", (0, .021, .018), (0, 0, 1),
                               [(0, .014), (.012, .014), (.024, .008), (.028, 0)], "cable-band-red", segments=8, role="coop-life"))
    for i, z in enumerate((-.024, -.004, .014)):
        reach = .040 + .004 * (i - 1)
        m.parts.append(cbin._tube(f"coop-insect.legs_{i}", [(-reach, .002, z * 1.6), (-.024, .030, z), (.024, .030, z), (reach, .002, z * 1.6)],
                                  .0022, "black_matte_paint", sides=5, role="coop-life"))
    return m


def worm():
    m = _machine("coop-worm", "Compost worm", "A ringed body.")
    line = [(.018 * np.sin(5.2 * t), .009 + .004 * np.sin(9. * t), -.095 + .19 * t) for t in np.linspace(0., 1., 9)]
    m.parts.append(cbin._tube("coop-worm.body", line, .0085, "cork-board", sides=7, role="coop-life"))
    m.parts.append(cbin._tube("coop-worm.band", line[5:7], .0105, "cable-band-red", sides=7, role="coop-life"))
    return m


MODELS = {PLANT: plant, INSECT: insect, DECOMPOSER: worm}


def bodies(hens, first_pose):
    """Every agent after the hens: (its scope in the map, its kind, its pose)."""
    pose = first_pose
    for kind, count in enumerate(population_counts(hens)):
        for k in range(0 if kind == HEN else count):
            yield f"{NAMES[kind]}_{k}", kind, pose
            pose += 1


def placements(hens, first_pose):
    built = {kind: model() for kind, model in MODELS.items()}
    return [Placement(scope, built[kind], (0., RUN_FLOOR - BURIED, 0.)) for scope, kind, _ in bodies(hens, first_pose)]


def record(hens, first_pose):
    _, (rows, columns) = layout(hens)
    kinds = " ".join(f"{count} {STOCK_TARGET[kind]:.9g} {MIN_STOCK[kind]:.9g}"
                     for kind, count in enumerate(population_counts(hens)) if kind != HEN)
    return f"map_flock_bodies {first_pose} {rows * columns} {RUN_END} {RUN_FLOOR} {kinds}"


def living(hens, first_pose):
    """For the creature view: (name, kind, pose, the eye where the body is modelled, its look, how far off its face is seen)."""
    for scope, kind, pose in bodies(hens, first_pose):
        (x, y, z), away = EYES[kind]
        name, _, k = scope.rpartition("_")
        yield f"{name} {int(k) + 1}", kind, pose, (x, RUN_FLOOR - BURIED + y, z), (0., 0., 1.), away
