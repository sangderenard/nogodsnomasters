"""The light table's scenes: built by hand, saved, loaded, and aimed by wavelength."""
import json
import math

import numpy as np
import pytest

import light_table_layout as table


def grating_scene(laser="laser-module/laser_532nm_green", lines=300):
    s = table.new_scene("orders")
    s = table.place(s, "bench-supply", "supply", hole=[-21, -8])
    s = table.place(s, "stage-programmer", "programmer", hole=[-20, 9])
    s = table.place(s, laser, "laser", hole=[-12, 0], yaw_deg=90, post=True)
    s = table.place(s, f"diffraction-grating-mount/{lines}-per-mm", "grating", hole=[0, 0], yaw_deg=90, post=True)
    s = table.place(s, "table-rail", "rail", hole=[12, 0])
    s = table.place(s, "table-rail-carrier", "carrier", on="rail")
    s = table.place(s, "xyz-translation-stage", "micrometer", on="carrier")
    s = table.place(s, "piezo-stage", "piezo", on="micrometer", yaw_deg=90)
    s = table.place(s, "sensor-card", "card", on="piezo", post=True)
    s = table.place(s, "convenience-pot", "pot", hole=[-10, 10])
    return table.wire(table.wire(s, "lasers", 0, "laser"), "pots", 0, "pot")


def face(s):
    g = table._geometry(s, "laser", "grating", "card")
    return g["card"] - g["middle"]


def test_a_scene_comes_back_exactly_as_it_was_saved(tmp_path):
    s = table.nudge(table.set_joint(grating_scene(), "carrier", "slide", -.0486), "piezo", "piezo", 12345)
    back = table.load(table.save(s, tmp_path / "orders.json"))
    assert back == s
    for a, b in zip(table.lower(s), table.lower(back)):
        assert (a.name, a.at_m, a.rotation) == (b.name, b.at_m, b.rotation)


def test_every_optic_stands_at_the_beam_height():
    g = table._geometry(grating_scene(), "laser", "grating", "card")
    assert abs(g["middle"][1]) < 1e-15 and abs(g["card"][1]) < 1e-15


@pytest.mark.parametrize("operation, why", [
    ({"do": "place", "item": "sensor-card", "id": "two", "hole": [0, 0]}, "same place"),
    ({"do": "place", "item": "sensor-card", "id": "two", "on": "piezo"}, "already carries"),
    ({"do": "place", "item": "table-rail-carrier", "id": "two", "hole": [5, 5]}, "goes on a rail"),
    ({"do": "place", "item": "sensor-card", "id": "two", "on": "rail"}, "takes carriers"),
    ({"do": "place", "item": "sensor-card", "id": "two", "hole": [99, 0]}, "outside the tapped"),
    ({"do": "place", "item": "teapot", "id": "two", "hole": [5, 5]}, "inventory has no"),
    ({"do": "remove", "id": "carrier"}, "carries micrometer"),
    ({"do": "move", "id": "rail", "yaw_deg": 45}, "reach the holes"),
    ({"do": "set_joint", "id": "carrier", "action": "slide", "value": 1.}, "goes from"),
    ({"do": "set_joint", "id": "micrometer", "action": "turn_x", "value": 1.}, "set the stage"),
])
def test_what_cannot_be_done_is_refused_with_its_reason(operation, why):
    s = grating_scene()
    before = json.dumps(s)
    with pytest.raises(ValueError, match=why):
        table.apply(s, operation)
    assert json.dumps(s) == before


def test_a_carried_part_goes_where_its_carrier_goes():
    s = grating_scene()
    start = face(s)
    np.testing.assert_allclose(face(table.move(s, "rail", hole=[14, 1])) - start, [.05, 0., .025], atol=1e-15)
    one = table.STEPS["piezo"][1]
    moved = face(table.nudge(s, "piezo", "piezo", 1)) - start
    np.testing.assert_allclose(np.abs(moved), [0., 0., one], atol=1e-16)
    assert one == pytest.approx(.305e-9, rel=1e-2)


@pytest.mark.parametrize("laser, wavelength", [("laser_633nm_HeNe", 632.8e-9), ("laser_532nm_green", 532e-9),
                                               ("laser_488nm_cyan", 488e-9)])
@pytest.mark.parametrize("order", [1, -1])
def test_the_card_finds_a_colour_to_a_fraction_of_a_nanometre(laser, wavelength, order):
    s, report = table.aim(grating_scene(f"laser-module/{laser}"), "laser", "grating", "card", order)
    assert report["wavelength_m"] == pytest.approx(wavelength, rel=1e-12)
    gap = face(s)
    sine = order * wavelength * 300e3
    ruling = table._geometry(s, "laser", "grating", "card")["ruling"]
    assert gap @ ruling == pytest.approx(gap[0] * sine / math.sqrt(1 - sine ** 2), abs=.16e-9)
    assert [m["drive"] for m in report["moves"]] == ["rail scale", "micrometer degree", "drive code"]
    assert table.colour_at(s, "laser", "grating", "card", order) == pytest.approx(wavelength, rel=1e-8)
    again, _ = table.aim(s, "laser", "grating", "card", order)
    assert again == s


def test_an_order_that_does_not_exist_or_is_out_of_reach_is_refused():
    with pytest.raises(ValueError, match="does not leave"):
        table.aim(grating_scene(lines=600), "laser", "grating", "card", 4)
    with pytest.raises(ValueError, match="past card's travel"):
        table.aim(grating_scene("laser-module/laser_633nm_HeNe", lines=600), "laser", "grating", "card", 2)


def test_the_posed_document_agrees_with_the_layout():
    s, _ = table.aim(grating_scene(), "laser", "grating", "card")
    node, = (n for n in table.document(s)["nodes"] if n["identity"] == "card/light_table.card.card")
    np.testing.assert_allclose(np.asarray(node["reference_position"])[[0, 2]] - face(s)[[0, 2]], [.5e-3, 0.], atol=1e-12)
