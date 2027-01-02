"""Check the published diode frame, fit, and product mesh."""
import numpy as np
import pytest

from bench_blue_diode import diode, electrical_reference, fitted_module, optical_reference
from light_table_parts import kit, laser_module


def test_bare_diode_dimensions_and_source_reference():
    unit = diode()
    records = {part.part_role: part for part in unit.parts}
    base = records["laser-diode-baseplate"]
    assert sum(part.mass_kg for part in unit.parts) == pytest.approx(.00118)
    assert base.attributes["package_diameter_m"] == pytest.approx(.009)
    assert base.attributes["panel_thickness_m"] == pytest.approx(.00150)
    assert base.attributes["thermal_case"]["junction_to_case_k_w"] == 8.
    assert base.attributes["thermal_case"]["center_m"][2] == pytest.approx(-.00435)
    leads = sorted((part for part in unit.parts if part.part_role == "laser-diode-lead"),
                   key=lambda part: part.attributes["pin_number"])
    assert [part.attributes["terminal"] for part in leads] == ["cathode", "anode"]
    a, b = [part.ports[0].position for part in leads]
    assert np.linalg.norm(a-b) == pytest.approx(.00254)
    assert a[2] == b[2] == pytest.approx(-.01085)
    assert a[1] == b[1] == pytest.approx(.0055)
    source = records["laser-diode-window"].attributes["laser_source"]
    assert source["vertex_m"][2] == pytest.approx(-.00089)
    assert source["face_center_m"][2] == 0.
    assert source["collimated"] is False
    assert optical_reference()["divergence_full_1e2_deg"] == {"parallel": 9., "perpendicular": 49.}
    assert electrical_reference()["case_isolated"]


def test_stock_envelope_and_real_contact_path():
    unit = fitted_module()
    stock = laser_module()
    assert unit.parts[0].half_extent_m == stock.parts[0].half_extent_m
    assert unit.parts[0].attributes["outer_radius_m"] * 2 == pytest.approx(kit("cps_housing_d"))
    assert unit.parts[0].attributes["thickness_m"] == kit("cps_housing_length")
    assert not any("emitter" in part.attributes for part in unit.parts)
    assert len([part for part in unit.parts if "laser_source" in part.attributes]) == 1
    graph = unit.build_graph()
    nodes = {node["identity"]: node for node in graph["nodes"]}
    assert nodes["carrier.spreader"]["material"] == "copper"
    edges = {edge["identity"]: edge for edge in graph["edges"]}
    assert edges["plpt9.base_to_spreader"]["a"] == "plpt9.base"
    assert edges["plpt9.base_to_spreader"]["b"] == "carrier.spreader"
    assert edges["carrier.spreader.seat"]["a"] == "light_table.laser.can"
    assert edges["plpt9.cathode.feed"]["b_port"].endswith("pin1.cathode")
    assert edges["plpt9.anode.feed"]["b_port"].endswith("pin2.anode")


def test_bare_and_fitted_meshes_use_the_studio_product_catalogue():
    from studio_parts import studio_part

    for unit in (diode(), fitted_module()):
        entry = studio_part(unit.identity, unit)
        assert entry["triangles"]["body"]
        assert len(entry["triangles"]["vertices_m"]) > len(entry["triangles"]["body"])
        assert any(b["identity"].endswith("plpt9.window") for b in entry["bodies"])
