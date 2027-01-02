"""The gallery gives a level what it asks of a room: meshes that lie on the ground, each with a finish the engine can draw."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import portal_gallery as gallery                    # noqa: E402


def test_every_look_stands_on_the_ground_and_has_a_finish():
    room = gallery.level((1.0, 0.0, 2.0), None)
    low, seen = {}, set()
    for identity, corners, normals, at, material, finish in room.meshes():
        assert corners.shape == normals.shape and corners.shape[0] % 3 == 0 and np.isfinite(corners).all()
        assert np.allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-3)
        assert finish.pbr_record() and finish.phong_record() and material
        look = identity.split("/")[1]
        low[look] = min(low.get(look, 9), corners[:, 1].min())
        assert identity not in seen
        seen.add(identity)
    assert len(low) == 6
    assert all(-0.02 < v for v in low.values()), low


def test_looks_do_not_stand_in_each_other():
    boxes = {}
    for (kind, skin), stand in gallery.STANDS.items():
        points = np.concatenate([c for c, _ in gallery.exhibit(kind, skin).values()]) + stand
        boxes[kind, skin] = points.min(axis=0), points.max(axis=0)
    names = list(boxes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not (np.all(boxes[a][0] < boxes[b][1]) and np.all(boxes[b][0] < boxes[a][1])), (a, b)
