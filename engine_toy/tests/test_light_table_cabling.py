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
