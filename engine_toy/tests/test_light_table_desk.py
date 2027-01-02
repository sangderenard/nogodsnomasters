"""The light table's desk: orders by hand, saved as they are made."""
import pytest

import light_table_desk as desk
import light_table_layout as table


def build(disk):
    order = lambda **o: desk.do(disk, {"table": "orders", **o})     # noqa: E731
    order(new=True)
    order(do="place", item="laser-module/laser_532nm_green", id="laser", hole=[-12, 0], yaw_deg=90, post=True)
    order(do="place", item="diffraction-grating-mount/300-per-mm", id="grating", hole=[0, 0], yaw_deg=90, post=True)
    order(do="place", item="table-rail", id="rail", hole=[12, 0])
    order(do="place", item="table-rail-carrier", id="carrier", on="rail")
    order(do="place", item="xyz-translation-stage", id="micrometer", on="carrier")
    order(do="place", item="piezo-stage", id="piezo", on="micrometer", yaw_deg=90)
    return order(do="place", item="sensor-card", id="card", on="piezo", post=True)[0]


def test_what_is_done_by_hand_is_on_the_disk_and_a_refusal_changes_nothing(tmp_path):
    seen = build(tmp_path)
    kept = table.load(tmp_path / "tables/orders.json")
    assert kept == seen["scene"] and len(seen["parts"]) == 7
    with pytest.raises(ValueError, match="same place"):
        desk.do(tmp_path, {"table": "orders", "do": "place", "item": "gobo-screen", "id": "x", "hole": [0, 0]})
    assert table.load(tmp_path / "tables/orders.json") == kept
    with pytest.raises(ValueError, match="already"):
        desk.do(tmp_path, {"table": "orders", "new": True})
    desk.do(tmp_path, {"table": "second", "copy_of": "orders"})
    assert desk.tables(tmp_path) == ["orders", "second"]
    for name in ("../orders", "", None, "A"):
        with pytest.raises(ValueError, match="name is small"):
            desk.do(tmp_path, {"table": name})


def test_the_drawn_order_ends_on_the_aimed_card(tmp_path):
    build(tmp_path)
    seen, report = desk.do(tmp_path, {"table": "orders", "do": "aim", "laser": "laser", "grating": "grating",
                                      "target": "card", "order": 1})
    line, = (l for l in seen["light"] if l["order"] == 1)
    face = table._geometry(seen["scene"], "laser", "grating", "card")["card"]
    assert line["to"][1] / line["to"][0] == pytest.approx(face[2] / face[0], rel=1e-7)
    assert abs(report["left_m"]) < .16e-9
    assert [l["order"] for l in seen["light"]] == [None, *range(-5, 6)]


def test_every_part_that_can_stand_on_the_board_can_be_drawn(tmp_path):
    """The programmer has three faders of one name; each part must place and draw, whatever its joints."""
    for n, row in enumerate(desk.stock()):
        name = f"one-{n}"
        desk.do(tmp_path, {"table": name, "new": True})
        rail = {"on": "rail"} if row["rider"] else {"hole": [0, 0]}
        if row["rider"]:
            desk.do(tmp_path, {"table": name, "do": "place", "item": "table-rail", "id": "rail", "hole": [0, 0]})
        seen, _ = desk.do(tmp_path, {"table": name, "do": "place", "item": row["item"], "id": row["name"] or "it", **rail, "post": row["post"]})
        assert seen["parts"][-1]["id"] == (row["name"] or "it")


def test_a_table_has_one_supply_and_one_programmer_by_name(tmp_path):
    desk.do(tmp_path, {"table": "t", "new": True})
    with pytest.raises(ValueError, match="called supply"):
        desk.do(tmp_path, {"table": "t", "do": "place", "item": "bench-supply", "id": "feed", "hole": [0, 0]})
    with pytest.raises(ValueError, match="called programmer"):
        desk.do(tmp_path, {"table": "t", "do": "place", "item": "gobo-screen", "id": "programmer", "hole": [0, 0]})


def test_orthogonal_control_moves_the_whole_post_and_preserves_depth(tmp_path):
    import numpy as np
    from camera_designer.beam_diagram import DIAGRAM_SIDES,OverheadPlane
    build(tmp_path)
    desk.do(tmp_path,dict(table="orders",do="move",id="micrometer",yaw_deg=90.))
    original = table.load(tmp_path/"tables/orders.json")
    _,start,post = table._frames(original)["card"]
    travel = table.STEPS["translate_y"][1]*72
    for side in DIAGRAM_SIDES:
        view = OverheadPlane.square(side,start,1.,100)
        for name,xy in (("up",(0.,1.)),("right",(1.,0.))):
            new = table.nudge_view(original,"micrometer",side,name,72)
            _,end,rise = table._frames(new)["card"]
            assert rise==post
            np.testing.assert_allclose(end-start,travel*view.shift(*xy),atol=1e-15)
    s,_ = desk.do(tmp_path,dict(table="orders",do="nudge_view",id="micrometer",side="front",direction="up",steps=72))
    assert s["scene"]==table.load(tmp_path/"tables/orders.json")
    np.testing.assert_allclose(table._frames(s["scene"])["card"][1]-start,[0.,travel,0.],atol=1e-15)
    with pytest.raises(ValueError):
        table.nudge_view(original,"piezo","top","right",1)
