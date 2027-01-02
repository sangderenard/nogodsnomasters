"""A level to look at the portals in: each look of the tube and of the door, frozen in use, standing on open ground.

    python blank_map.py OUT --union-template --room portal_gallery 0 0 0

Tubes stand in the far row and doors in the near one, a look beside a look, in the order of portal_bodies.TUBES and DOORS. The
level's own renderer draws them, so a picture of a portal is a picture of the level.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

import portal_bodies as bodies
import portal_scenes as scenes

IDENTITY = "Portal gallery"
#: what each finish is made of, for everything that asks a material and not a look
MADE_OF = {"portal-wire": "steel-plate", "portal-steel": "steel-plate", "portal-brass": "brass", "portal-timber": "studio-oak", "portal-paint": "studio-oak"}
STANDS = {("tube", s): (7.0 * (k - 1), 0.0, -9.0) for k, s in enumerate(bodies.TUBES)} | {("door", s): (6.0 * (k - 1), 0.0, -4.0) for k, s in enumerate(bodies.DOORS)}
SLICE = 0.35                       # m: an exhibit is as solid as the boxes round slices of it


def finish(name):
    """How a portal's finish is drawn."""
    from engine_mesh import Material

    if name == scenes.SKIN:
        import avatar_body

        return avatar_body.finish()
    colour, roughness, metal = bodies.FINISHES[name]
    return Material(name.replace("-", "_"), name.replace("-", " "), colour, roughness=roughness, metallic=metal,
                    spec_strength=0.65 * (1 - roughness) + 0.3 * metal, shininess=float(np.clip(2 / roughness ** 4 - 2, 4, 160)))


@lru_cache(maxsize=None)
def exhibit(kind, skin):
    """finish -> (corners, normals) of one look, each (3 triangles, 3)."""
    out = {}
    for name, corners, normals in scenes.scene(kind, skin):
        out.setdefault(name, []).append((corners.reshape(-1, 3), normals.reshape(-1, 3)))
    return {name: tuple(np.concatenate(rows) for rows in zip(*each)) for name, each in out.items()}


class level:            # noqa: N801  blank_map.py calls it by this name in whatever module --room says
    players, placements = (), ()

    def __init__(self, at, products):
        self.at = np.asarray(at, float)

    def seat(self, first_pose):
        return first_pose

    def items(self):
        return iter(())

    def pose_of(self, identity):
        return 0

    def meshes(self):
        for (kind, skin), stand in STANDS.items():
            for name, (corners, normals) in exhibit(kind, skin).items():
                yield f"{IDENTITY}/{kind}-{skin}/{name}", corners, normals, self.at + stand, MADE_OF.get(name, "elastomer"), finish(name)

    def screens(self):
        return []

    def shown(self, identity, first_panel=0):
        return None

    def solids(self):
        for (kind, skin), stand in STANDS.items():
            points = np.concatenate([c for c, _ in exhibit(kind, skin).values()])
            of = np.floor(points[:, 0] / SLICE)
            for k in np.unique(of):
                mine = points[of == k]
                yield 0, mine.min(axis=0) + stand, mine.max(axis=0) + stand

    def records(self, folder, graph, drawn, controls, boxes=()):
        return iter(())
