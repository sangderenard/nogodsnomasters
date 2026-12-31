"""A graph as rooms and tubes: everything in the reading is there, clear of the rest, and shows its right side."""
import json

import numpy as np
import pytest

import portal_graph as pg


def _geometry(tmp_path):
    """What portal_graph_geometry.mjs writes: a shell of tables, one of them with many cables, and a root in the middle."""
    k = np.arange(24) + 0.5
    up, turn = 1 - 2 * k / 24, np.pi * (1 + 5 ** 0.5) * k
    places = np.column_stack([np.sqrt(1 - up * up) * np.cos(turn), np.sqrt(1 - up * up) * np.sin(turn), up])
    nodes = [{"name": f"t{n}", "key": f"t{n}", "p": list(p), "core": 0, "runs": 10, "s": 0.001 * n} for n, p in enumerate(places)]
    nodes.append({"name": "ROOT", "key": "root", "p": [0, 0, 0.02], "core": 1, "runs": 10, "s": 0.0})
    pairs = [(0, n) for n in range(8, 24)] + [(n, n + 1) for n in range(1, 7)] + [(3, 24), (3, 24)] + [(1, n) for n in range(9, 14)]
    t = np.linspace(0, 1, 41)[:, None]
    paths = []
    for n, (a, b) in enumerate(pairs):
        p, q = np.array(nodes[a]["p"]), np.array(nodes[b]["p"])
        line = (1 - t) ** 2 * p + 2 * t * (1 - t) * 0.2 * (p + q) + t * t * q
        if a < 2 and b > 7:                            # what comes from the big one sets out on one line, as the page has it
            over = 0.8 * np.array([p[2], p[0], p[1]])
            s = np.maximum(0, 2 * t - 1)      # and bends off it to where it goes, going on as it came
            bend = (1 - s) ** 3 * over + 3 * s * (1 - s) ** 2 * (over + (over - p) / 3) + 3 * s * s * (1 - s) * (q + over) / 2 + s ** 3 * q
            line = np.where(t < 0.5, p + 2 * t * (over - p), bend)
        paths.append({"a": nodes[a]["key"], "b": nodes[b]["key"], "pps": 100 * (n % 3), "at": [0, 0, n], "pts": line.tolist()})
    # two units: tables 20 to 22 in a bud with four tendrils, 8 and 9 under plating; and a group that could be a unit and is none
    seat = 1.255 * places[21]
    strands = [{"pts": (places[21] + s * (seat - places[21]) + 0.05 * s * (1 - s) * np.eye(3)[n % 3]).tolist(), "b0": 2.02, "w0": 1.7} for n, s in ((n, np.linspace(0, 1, 37)[:, None]) for n in range(4))]
    turn = np.linspace(0, 0.3, 9)
    ribs = [{"pts": np.column_stack([np.cos(turn), np.sin(turn), np.full(9, h)]).tolist(), "b0": 0.1, "w0": w} for h, w in ((-0.1, 2.6), (0.0, 1), (0.1, 2.6))]
    buds = [{"name": "bud", "unit": "t23", "shell": False, "tables": ["t20", "t21", "t22"], "seat": seat.tolist(), "cells": [], "strips": strands,
             "lifted": [[t, (seat + 0.05 * np.eye(3)[n]).tolist()] for n, t in enumerate(("t20", "t21", "t22"))]},
            {"name": "plating", "unit": "t23", "shell": True, "tables": ["t8", "t9"], "seat": [1, 0, 0], "lifted": [], "strips": ribs, "cells": [[0.05, 0.05, 0.03, 0.04], [0.12, 0.05, 0.03, 0.04]]},
            {"name": "could be one", "unit": None, "shell": False, "tables": ["t1", "t2"], "seat": [0, 1, 0], "lifted": [], "strips": [], "cells": []}]
    path = tmp_path / "geometry.json"
    path.write_text(json.dumps({"nodes": nodes, "paths": paths, "buds": buds, "ticks": 1000, "run": 10.0}), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    graph = pg.read(_geometry(tmp_path_factory.mktemp("graph")))
    return graph, pg.build(graph)


def _points(lines):
    line = [pg._evenly(one, 0.05) for one in lines]
    length = [np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(one, axis=0), axis=1))]) for one in line]
    return np.concatenate(line), np.concatenate([pg._radius(q, q[-1]) for q in length]), np.repeat(np.arange(len(line)), [len(one) for one in line])


def test_every_table_and_cable_is_there(made):
    graph, (_, at, room, lines, *_) = made
    assert len(at) == len(graph.names) + 1 and graph.rate.max() == 2.0               # the habitat too; packets a turn of the graph
    assert (room[:-1][~graph.root] > 0).all() and not room[:-1][graph.root].any() and room[-1] == room.max()
    assert len(lines) >= len(graph.ends)                                             # one that crosses the habitat is two tubes
    assert (at[:, 1] - room)[room > 0].min() == pytest.approx(pg.LOW)


def test_what_the_page_draws_on_one_line_lies_side_by_side(made):
    """Two of these cables have the same two ends, sixteen set out together, and five."""
    from scipy.spatial import cKDTree

    points, radius, whose = _points(made[1].lines)
    door = radius > 1.05 * pg.THROAT
    pairs = cKDTree(points).query_pairs(2 * pg.OPEN * pg.THROAT, output_type="ndarray")
    pairs = pairs[whose[pairs[:, 0]] != whose[pairs[:, 1]]]
    into = radius[pairs].sum(1) - np.linalg.norm(points[pairs[:, 0]] - points[pairs[:, 1]], axis=1)
    by_a_door = door[pairs].any(1)
    assert into[~by_a_door].max(initial=0) < 0.35 * pg.THROAT
    assert into[by_a_door].max(initial=0) < 2 * (pg.OPEN - 1) * pg.THROAT           # two doorframes may share, two openings never


def test_a_tube_goes_from_wall_to_wall_and_through_no_room(made):
    _, (_, at, room, lines, *_) = made
    for line in lines:
        for end in (line[0], line[-1]):
            assert np.abs(np.linalg.norm(at - end, axis=1) - room)[room > 0].min() < 1e-6
        assert (np.linalg.norm(line[2:-2, None] - at[None], axis=2) - room)[:, room > 0].min() > 0


def test_cables_that_run_together_are_bound(made):
    station = made[1]
    assert len(station.mesh["graph-clamp"][0])
    assert any(len(cables) >= pg.SHEATHED for cables, *_ in station.sheaths)


def test_it_shows_its_right_side(made):
    for name, (corners, normals) in made[1].mesh.items():
        t = corners.reshape(-1, 3, 3)
        face = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        assert np.isfinite(corners).all() and ((face * normals.reshape(-1, 3, 3).mean(1)).sum(1) >= -1e-12).mean() > 0.99, name


def test_the_paint_shows_each_cable_its_own_line_of_the_light(made):
    graph, station = made
    corners = station.mesh["graph-paint"][0]
    assert len(station.paint) == len(corners) and len(station.light) == len(station.lines)
    row = station.paint[:, 1] * (len(station.lines) + 1) - 0.5
    assert np.allclose(row, np.round(row)) and set(np.round(row).astype(int)) == set(range(len(station.lines) + 1))          # and the stars'
    for k in (0, len(station.lines) - 1):                 # and from the end the packets come from to the other
        line, here = station.lines[k], np.round(row) == k
        length = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
        assert station.light[k][1] == pytest.approx(length) and station.light[k][0][0] == 0
        near = np.argmin(np.linalg.norm(corners[here][:, None] - line[None], axis=2), axis=1) / (len(line) - 1)
        assert np.abs(near - station.paint[here, 0]).max() < 0.1


def test_what_runs_as_one_row_is_iron(made):
    graph, station = made
    assert [unit.name for unit in graph.units] == ["bud", "plating"] and len(station.buds) == len(station.platings) == 1
    iron = station.mesh["graph-iron"][0]
    away = np.linalg.norm(iron - station.buds[0], axis=1)
    lift = station.at[21] - graph.where[21] * pg.SIZE
    assert np.linalg.norm(station.buds[0] - lift) == pytest.approx(1.255 * pg.SIZE, rel=0.02)
    assert (np.abs(away - pg.SIZE * pg.CAGE) < 0.3).sum() > 1000                     # its cage
    tendrils = (away > pg.SIZE * pg.CAGE + 0.5) & (away < 0.25 * pg.SIZE)
    assert tendrils.sum() > 4 * 100                                                  # and what it stands on
    glow = station.mesh["graph-forge"][0]
    assert np.linalg.norm(glow - station.buds[0], axis=1).max() < pg.SIZE * pg.CAGE   # its tables are inside
    plates = np.linalg.norm(iron - station.platings[0], axis=1) < 0.3 * pg.SIZE
    assert (np.linalg.norm(iron[plates] - lift, axis=1) > pg.SIZE).any()


def test_the_habitat_is_a_closed_hull(made):
    """Something of it is in the way whichever way one looks in, and every tube that comes to it goes through a collar."""
    _, station = made
    middle, r = station.at[-1], station.room[-1]
    way = pg._unit(np.random.default_rng(3).normal(size=(200, 3)))
    hull = np.concatenate([station.mesh[name][0].reshape(-1, 3, 3) for name in ("graph-deep", "graph-plate", "graph-armor")])
    hull = (hull[np.linalg.norm(hull - middle, axis=2).max(1) < 1.02 * r] - middle) / r
    for one in way:
        side = np.stack([np.cross(hull[:, k], hull[:, (k + 1) % 3]) @ one for k in range(3)], 1)
        assert ((side > 0).all(1) | (side < 0).all(1))[(hull @ one).min(1) > 0].any()
    ends = [end for line in station.lines for end in (line[0], line[-1]) if abs(np.linalg.norm(end - middle) - r) < 1e-6]
    iron = station.mesh["graph-iron"][0]
    assert ends and all((np.linalg.norm(iron - end, axis=1) < pg.OPEN * pg.THROAT + 0.1).sum() > 12 for end in ends)
