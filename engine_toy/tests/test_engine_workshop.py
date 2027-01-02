"""A custom engine definition must come from the parts fitted to its stand."""

import json
from pathlib import Path
import runpy
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine_toy"))

from engine_workshop import EngineWorkOrder, model_from_manifest, save_work_order


def _fit_order():
    order = EngineWorkOrder(stroke_mm=67, cam="street")
    short_rod = next(key for key, part in order.offers.items() if part.role == "rod")
    original = tuple(order.offers)
    order.order(original)
    order.select_parts(None, "stock")
    stock_rod = next(key for key, part in order.offers.items() if part.role == "rod")
    order.order((stock_rod,))
    items = {}
    for parcel in order.mail.items:
        order.collect(parcel.identity)
        items[dict(parcel.properties)["catalogue_key"]] = parcel.identity
    for key in original[:2]:
        order.fit(items[key])
    with pytest.raises(ValueError, match="connecting rod"):
        order.fit(items[stock_rod])
    assert order.carried.item(items[stock_rod]).quantity == 1
    assert "rod" not in order.fitted
    for key in original[2:]:
        order.fit(items[key])
    assert order.fitted["rod"].key == short_rod
    assert not order.mail.items
    return order


def test_ordered_parts_save_a_custom_engine_definition(tmp_path):
    order = _fit_order()
    model, path = save_work_order(order, "67 mm street generator", tmp_path)
    receipt = json.loads(path.read_text(encoding="utf-8"))
    assert set(receipt["installed"]) == set(order.fitted)
    assert all(part["lot"] for part in receipt["installed"].values())
    assert model.architecture.stroke_m == pytest.approx(.067)
    assert model.architecture.cam_profile.intake.lift_mm == 9.0
    assert model_from_manifest(receipt).architecture == model.architecture
    assert {item.name for item in path.parent.iterdir()} == {"work-order.json", "catalogue"}
    assert list((path.parent / "catalogue").rglob("*.json"))


def test_work_order_prepares_the_fitted_board_and_its_programmer_inputs(tmp_path):
    from engine_workshop_board import prepare
    from src.compiler import extraction_contract

    _, receipt = save_work_order(_fit_order(), "67 mm street generator", tmp_path)
    board_folder = tmp_path / "board"
    turing_root = Path(extraction_contract.__file__).resolve().parents[2]
    machine, layout, abi = prepare(receipt, board_folder, turing_root)
    assert not layout.unrouted
    assert set(machine.chips()) == {"starter", "engine"}
    assert (board_folder / "fabrication").is_dir()

    engine_folder = board_folder / "chips" / "engine"
    request = json.loads((engine_folder / "request.json").read_text(encoding="utf-8"))
    columns = {column["name"]: column["shape"] for column in request["columns"]}
    assert columns["engine"] == columns["engine_next"] == [abi.state_stride]

    starter = runpy.run_path(str(board_folder / "chips" / "starter" / "source.py"))["starter_contacts"]
    chip = runpy.run_path(str(engine_folder / "source.py"))[request["row_entry"]]
    engage, release, run, requested = starter(np.array([1.0]), np.array([0.0]))
    rpm, *_, state = chip(np.array([0.01]), np.array([0.0]), run, engage, release, np.zeros(abi.state_stride))
    assert rpm[0] > 0.0
    assert state.shape == (abi.state_stride,)
    engage, release, run, _ = starter(np.array([0.0]), requested)
    rpm, *_, state = chip(np.array([0.01]), np.array([0.0]), run, engage, release, state)
    assert np.isfinite(rpm[0])
    assert state.shape == (abi.state_stride,)


def test_the_garage_console_declares_all_of_its_board_contacts(tmp_path):
    from dyno_cell_chip import CONTROLS, KNOBS, export_cell_card
    from dyno_desk import dyno_console
    import pcb

    console = dyno_console()
    board, = (p for p in console.parts if p.attributes.get("dyno_cell"))
    wiring = pcb.machine_from_record(board.attributes["pcb_machine"]).panel_controls()
    assert {pin["pin"] for pin in wiring.values()} == set(CONTROLS)
    card = export_cell_card(board.identity, tmp_path)
    schema = (tmp_path / card["class"]).read_text()
    descriptor = (tmp_path / card["descriptor"]).read_text()
    assert card["board"] == board.identity
    for name in CONTROLS:
        storage = "float64" if name in {k[0] for k in KNOBS} else "uint8"
        assert f"field {name} {storage} 1" in schema
        assert f'INPUT "{name}" {storage}' in descriptor
    assert "field readings float64 " in schema
