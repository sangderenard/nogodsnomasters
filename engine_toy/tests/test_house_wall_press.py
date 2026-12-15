from dataclasses import asdict

import pytest

from chip_programmer import export_programmer, programmer_machine
from house_config import HousePlan
from house_terrain import rectangle_area
from house_wall_press import press


def test_held_wall_press_uses_the_plan_and_stops_at_the_partition():
    original = HousePlan()
    blocked, distance, status, tiles = press(original,original,"kitchen/east",1,2.)
    assert blocked is original
    assert distance == 0.
    assert status == "Occupied room at this partition"
    assert not tiles

    advanced, distance, status, tiles = press(original,original,"clinical_lab/front",1,2.)
    assert distance == pytest.approx(.07)
    assert not status
    cut, = advanced.basement_cuts
    displaced = cut["soil_m3"]+cut["stone_m3"]-cut["cavity_m3"]
    assert sum(rectangle_area(rect)*(top-2.994) for rect,top in tiles) == pytest.approx(displaced)


def test_rebuilding_a_live_property_reuses_only_its_matching_programmer_canvas(tmp_path, monkeypatch):
    def cannot_bind(*args, **kwargs):
        pytest.fail("Rebuilding would try to bind the live programmer's occupied LINK port")

    monkeypatch.setattr("subprocess.run",cannot_bind)
    board = programmer_machine()
    nodes = [{"identity":"placed/programmer", "pcb_machine":asdict(board)}]
    controller = board.chips()["controller"]
    port, loan = (controller.settings[key] for key in ("link_port","loan_ticks"))
    canvas = tmp_path/"running.nodus.txt"
    canvas.write_text(f"CANVAS V4\nCONTRACT_PORT chipprog 4 0 20000 1 20000 {port} {loan}\n",encoding="utf-8")
    packaged = export_programmer(nodes,tmp_path,tmp_path,existing_canvas=canvas)
    assert (tmp_path/packaged["canvas"]).read_bytes() == canvas.read_bytes()
    canvas.write_text(canvas.read_text().replace(f" {port} ",f" {port+1} "),encoding="utf-8")
    with pytest.raises(ValueError,match="disagrees with the installed LINK board"):
        export_programmer(nodes,tmp_path,tmp_path,existing_canvas=canvas)
