"""A graph as rooms and tubes: everything in the reading is there, closed, and shows its right side."""
import json
from collections import Counter

import numpy as np
import pytest

import portal_graph as pg


def _reading(tmp_path):
    table = lambda name, kids=(): {"name": name, "runs": 10, "s": 0.001, "kids": list(kids)}          # noqa: E731
    metric = lambda sent: [1, 100, sent] + [0] * 18          # noqa: E731
    instance = {"canvases": [{"tables": [table("a", [1]), table("b"), table("c")], "edges": [[0, 1, 0, 0, metric(0)], [1, 2, 0, 0, metric(100)], [1, 1, 0, 0, metric(5)]]},
                             {"tables": [table(f"k{k}") for k in range(9)], "edges": [[0, k, 0, 0, metric(k)] for k in range(1, 9)]}],
                "wires": [[0, 2, 1, 8, 0, 0, metric(1), 0, 1]]}
    path = tmp_path / "reading.json"
    path.write_text(json.dumps(instance), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    graph = pg.read(_reading(tmp_path_factory.mktemp("graph")))
    return graph, pg.build(graph)


def test_every_table_and_cable_is_there(made):
    graph, (mesh, at, radii, lowest, struck, lines) = made
    assert len(graph.names) == len(at) == 12 and len(graph.ends) == len(lines) == 12
    assert graph.rate.max() == 1.0 and struck == 0
    apart = np.linalg.norm(at[:, None] - at[None], axis=2) + 1e6 * np.eye(len(at))
    assert (apart > radii[:, None] + radii[None]).all()


def test_it_shows_its_right_side(made):
    for name, (corners, normals) in made[1][0].items():
        t = corners.reshape(-1, 3, 3)
        face = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        assert np.isfinite(corners).all() and ((face * normals.reshape(-1, 3, 3).mean(1)).sum(1) >= 0).mean() > 0.99, name


def test_a_tube_opens_into_its_rooms(made):
    """A tube's first and last rings lie in the room's own hole: nobody falls out between them."""
    graph, (mesh, at, radii, lowest, _, lines) = made
    for (a, b), line in zip(graph.ends, lines):
        for k, end in ((a, line[0]), (b, line[-1])):
            assert np.linalg.norm(end - at[k]) == pytest.approx(np.sqrt(radii[k] ** 2 - pg.MOUTH ** 2), abs=1e-6)
    hull = mesh["graph-hull"][0].reshape(-1, 3, 3)
    ends = np.concatenate([hull[:, [0, 1]], hull[:, [1, 2]], hull[:, [2, 0]]])
    seams = Counter(frozenset((tuple(p.round(5)), tuple(q.round(5)))) for p, q in ends)
    # the hull is open round its holes and nowhere else: two for every cable, and the way in from the ground
    assert sum(1 for n in seams.values() if n == 1) == pg.SIDES * (2 * len(graph.ends) + 1)


def test_a_person_fits_and_walks_in(made):
    _, (mesh, at, radii, lowest, *_) = made
    assert ((pg.FLOOR + 0.93) * radii > 1.95).all() and 2 * pg.THROAT > 0.6
    assert at[lowest, 1] - pg.FLOOR * radii[lowest] == pytest.approx(0, abs=1e-9)
    assert mesh["graph-tube"][0][:, 1].min() > 0


def test_nobody_sticks_in_a_bend(made):
    assert min(pg.tightest(line) for line in made[1][5]) > 2 * pg.THROAT
