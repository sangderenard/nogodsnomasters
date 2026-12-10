import pytest

from dc_power import Conductor
from engine_mesh import build_engine_mesh
from hardware_construction import route_length_m
from light_table_cabling import laser_lead, relaxed_cable_route


def test_relaxed_route_is_the_electrical_length():
    supply = {"positive": {"identity": "programmer.output.positive", "kind": "electrical-contact",
                           "position": [0.0, 1.0, 0.01]},
              "return": {"identity": "programmer.output.return", "kind": "electrical-contact",
                         "position": [0.0, 1.0, -0.01]}}
    laser = {"positive": {"identity": "laser.back.positive", "kind": "electrical-contact",
                          "position": [1.0, 1.0, 0.002]},
             "return": {"identity": "laser.back.return", "kind": "electrical-contact",
                        "position": [1.0, 1.0, -0.002]}}
    points = relaxed_cable_route((0, 1, 0), (1, 1, 0), slack_fraction=0.2)
    assert points[0] == (0, 1, 0)
    assert points[-1] == (1, 1, 0)
    assert min(point[1] for point in points) < 1.0
    assert route_length_m(points) == pytest.approx(1.2, rel=1e-12)

    cable = laser_lead("table.laser-1.lead", supply, laser, slack_fraction=0.2)
    graph = cable.build_graph()
    edge = graph["edges"][0]
    assert edge["constraint"] == "insulated-copper-wire"
    assert edge["transport_domain"] == "electrical"
    assert edge["cable_length_m"] == pytest.approx(route_length_m(points))
    assert [c["role"] for c in edge["conductors"]] == ["positive", "return"]
    expected = Conductor(awg=20, length_m=1.2, temperature_c=20, both_directions=False).resistance_ohm
    assert all(c["resistance_ohm"] == pytest.approx(expected) for c in edge["conductors"])
    ends = [[port["connected_to"] for port in node["ports"]] for node in graph["nodes"]]
    assert ends == [[supply["positive"]["identity"], supply["return"]["identity"]],
                    [laser["positive"]["identity"], laser["return"]["identity"]]]
    visible, _ = build_engine_mesh(graph)
    assert visible.n_triangles > 0
    assert "edge_table_laser-1_lead_run" in visible.part_names


def test_route_keeps_authored_slack_above_support_and_refuses_bad_endpoints():
    points = relaxed_cable_route((0, 1, 0), (1, 1, 0), slack_fraction=1, floor_y=0.9)
    assert min(point[1] for point in points) >= 0.9
    assert route_length_m(points) == pytest.approx(2.0, rel=1e-12)
    assert any(abs(point[2]) > 0.01 for point in points[1:-1])
    with pytest.raises(ValueError, match="above"):
        relaxed_cable_route((0, 0.8, 0), (1, 1, 0), floor_y=0.9)
    with pytest.raises(ValueError, match="separate"):
        relaxed_cable_route((0, 1, 0), (0, 1, 0))


def _catenary_low(span, rise, length):
    """The lowest point (x along the span, depth below the first end) of the
    catenary through (0, 0) and (span, rise), solved independently."""
    import math
    lo, hi = 1e-3, 1e3
    want = math.sqrt(length ** 2 - rise ** 2)
    for _ in range(200):
        c = math.sqrt(lo * hi)
        if 2 * c * math.sinh(span / (2 * c)) > want:
            lo = c
        else:
            hi = c
    x0 = span / 2 - c * math.asinh(rise / (2 * c * math.sinh(span / (2 * c))))
    x = min(max(x0, 0.0), span)
    return x, c * (math.cosh((x - x0) / c) - math.cosh(x0 / c))


@pytest.mark.parametrize("rise,slack", [(0.0, 0.12), (0.0, 1.0), (0.5, 0.12), (0.5, 0.5), (-0.3, 0.3)])
def test_a_free_cable_hangs_as_a_catenary_of_its_length(rise, slack):
    import math
    points = relaxed_cable_route((0, 1, 0), (1, 1 + rise, 0), slack_fraction=slack, samples=128)
    length = math.hypot(1, rise) * (1 + slack)
    assert route_length_m(points) == pytest.approx(length, rel=1e-9)
    assert all(abs(p[2]) < 1e-12 for p in points)          # in the vertical plane
    low = min(points, key=lambda p: p[1])
    x, depth = _catenary_low(1.0, rise, length)
    assert low[0] == pytest.approx(x, abs=0.01)
    assert low[1] - 1 == pytest.approx(depth, abs=0.002)


def test_cable_reaching_the_table_lies_on_it_and_hangs_straight_above_it():
    points = relaxed_cable_route((0, 1, 0), (1, 1, 0), slack_fraction=0.5, floor_y=0.7, samples=96)
    assert route_length_m(points) == pytest.approx(1.5, rel=1e-9)
    assert min(p[1] for p in points) >= 0.7 - 1e-12
    lying = [p for p in points if p[1] < 0.7 + 1e-9]
    assert len(lying) > 10                                   # a run along the table
    # nothing bows sideways: the hanging arcs and the run stay in the span's plane
    assert all(abs(p[2]) < 1e-12 for p in points)
    # the arcs meet the table level: no step at a touchdown
    first = next(i for i, p in enumerate(points) if p[1] < 0.7 + 1e-9)
    assert points[first - 1][1] - 0.7 < 0.01


def test_more_cable_than_drop_and_run_bows_sideways_on_the_table_only():
    points = relaxed_cable_route((0, 1, 0), (1, 1, 0), slack_fraction=1.0, floor_y=0.9, samples=96)
    assert route_length_m(points) == pytest.approx(2.0, rel=1e-9)
    air = [p for p in points if p[1] > 0.9 + 1e-9]
    assert all(abs(p[2]) < 1e-12 for p in air)
    assert max(abs(p[2]) for p in points) > 0.1


def test_ends_on_one_vertical_line_hang_as_a_fold():
    points = relaxed_cable_route((0, 1, 0), (0, 0.5, 0), slack_fraction=0.5, samples=64)
    assert route_length_m(points) == pytest.approx(0.75, rel=1e-9)
    assert min(p[1] for p in points) == pytest.approx(0.5 - 0.125, abs=0.01)


def test_a_cable_drapes_over_a_box_in_its_way_at_its_length():
    import numpy as np
    from light_table_cabling import _inside
    box = ((0.35, 0.6, -0.2), (0.65, 0.95, 0.2))
    route = relaxed_cable_route((0, 1, 0), (1, 1, 0), slack_fraction=0.3, samples=48,
                                floor_y=0.0, boxes=[box])
    points = np.asarray(route)
    boxes = [(np.asarray(box[0]), np.asarray(box[1]))]
    assert not any(_inside(q, boxes) is not None for q in points)
    assert route_length_m(route) == pytest.approx(1.3, rel=1e-6)
    over = points[(points[:, 0] > 0.36) & (points[:, 0] < 0.64)]
    assert len(over) and np.all(over[:, 1] >= 0.95)          # resting on its top
    assert np.allclose(points[:, 2], 0.0)


def test_a_box_out_of_the_way_leaves_the_catenary_alone():
    free = relaxed_cable_route((0, 1, 0), (1, 1, 0), slack_fraction=0.3, samples=48, floor_y=0.0)
    beside = relaxed_cable_route((0, 1, 0), (1, 1, 0), slack_fraction=0.3, samples=48, floor_y=0.0,
                                 boxes=[((0.3, 0.0, 0.5), (0.7, 0.5, 0.9))])
    assert beside == free
