"""Tests for the Fabricator-laid Tensor-to-Text Driver plugged into the REAL
``learning_chips`` + ``learning_rack`` Neural Network Machine."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("CABLE_DRAPE_TARGET", "python")
os.environ.setdefault("CABLE_DRAPE_REQUIRE_PREBUILT", "1")

import numpy as np
from PIL import Image

_ENGINE_TOY = Path(__file__).resolve().parents[1]
_TURING = _ENGINE_TOY.parent / "turing"
for _p in (_ENGINE_TOY, _TURING, _TURING / "examples", _TURING / "examples" / "meowdoku"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ascii_text_machine as atm  # noqa: E402
import ascii_text_nn as atnn  # noqa: E402
import engine_mesh  # noqa: E402
import light_table_scene as lts  # noqa: E402
import pcb  # noqa: E402
import studio_materials  # noqa: E402


def test_pcb_plan_validates_driver_to_nn_cables_and_meowdoku_join():
    bench = atm.ascii_text_pcb_bench()
    plan = pcb.plan(bench)
    assert len(plan.schedules) == 3
    assert len(plan.fifos) == 5

    driver_sched = next(s for s in plan.schedules if s.machine == atm.DRIVER_IDENTITY)
    assert driver_sched.rows == ("driver", "text_shader")

    edges = {(f.writer, f.reader) for f in plan.fifos}
    assert edges == {
        ("nn-dataset.batches", "ascii-text-driver.dataset_in"),
        ("ascii-text-driver.nn_sample_out", "nn-training-carrier.sample"),
        ("ascii-text-driver.nn_train_out", "nn-training-carrier.training_batch"),
        ("ascii-text-driver.nn_learn_out", "nn-training-carrier.learning"),
        ("nn-training-carrier.prediction", "ascii-text-driver.nn_pred_in"),
    }

    join = atm.meowdoku_graph_join_spec()
    assert join["play"] == {"text": True, "shaders": True}
    assert len(join["cables"]) == 5


def test_driver_board_fabricates_through_board_from_pcb():
    import board_from_pcb
    import board_layout

    design = atm.ascii_text_driver_board()
    layout = board_from_pcb.lay_out(design, "main")
    files = board_layout.fabrication_files(layout)
    key = board_layout.fabrication_key(files)
    assert len(key) >= 12
    assert files
    assert layout.design.width > 0 and layout.design.height > 0


def test_driver_chassis_and_rack_have_bridged_materials_and_bound_panel_controls():
    unit = atm.ascii_text_driver_unit()
    doc = lts.compose([lts.Placement("driver", unit, (0.0, 0.0, 0.0))])
    static_m, moving_m = engine_mesh.build_engine_mesh(doc)
    mesh = engine_mesh.merge_engine_meshes([static_m, moving_m])
    assert mesh.n_triangles > 0
    for node in doc["nodes"]:
        assert studio_materials.entry(node["material"]) is not None

    orphaned = []
    controls = pcb.placed_panel_controls(doc["nodes"], orphaned=orphaned)
    assert orphaned == []
    assert {spec["pin"] for spec in controls.values()} == {"mode_train", "columns", "step_trigger"}

    rack = atm.ascii_text_rack()
    rack_doc = rack.document
    assert len([n for n in rack_doc["nodes"] if n.get("ascii_text_driver")]) == 1
    assert len([n for n in rack_doc["nodes"] if n.get("nn_edge")]) == 1


def test_real_nn_machine_conv_pool_transformer_chip_training_inference_and_shader(tmp_path):
    """Burn the REAL Conv2D + MaxPool + Self-Attention Transformer ``TrainingChip``
    through ``learning_chips`` (forward + ProcessGraph VJP + MSE loss + native LLVM Adam),
    train it via ``learning_chips.dataset`` on a delivered 16-char charset over the 5 wired
    cables, verify convergence, and dump inference to ``stream_atlas.frag``."""
    custom_charset = " .:-=+*#%@/|\\<>^"
    ds = atnn.write_charset_dataset_folder(
        custom_charset, tmp_path / "delivered_charset",
        batch_size=16, cell_size=(5, 8), batches=10, seed=11,
    )
    chip = atnn.build_ascii_transformer_chip(
        tmp_path / "nn_conv_pool_transformer_chip",
        batch_size=16, channels=8, glyph_count=ds["glyph_count"],
        learning_rate=0.015, accumulation=1, clipping=1.0, seed=7,
    )
    assert len([p for p in chip.forward.network.ports if p.parameter]) == 12
    system = atm.WiredAsciiSystem(
        chip, ramp=ds["ramp"], atlas=ds["atlas"], cell_w=5, cell_h=8, columns=60,
    )

    # 1. Train strictly through the real native LLVM Conv-Pool-Transformer TrainingChip.
    train_rec = system.train_on_delivered_dataset(ds["directory"], epochs=25)
    assert train_rec["final_loss"] < train_rec["initial_loss"] * 0.25
    assert train_rec["final_accuracy"] >= 0.85
    assert train_rec["cable_packets"]["nn-dataset.batches->ascii-text-driver.dataset_in"] == 250
    assert train_rec["cable_packets"]["ascii-text-driver.nn_train_out->nn-training-carrier.training_batch"] == 250

    # 2. Switch back to INFER mode (nn_learn_out = 0.0) and run the certified native LLVM forward chip
    #    wired to Turing's original OpenGL 4.3 stream_atlas.frag text-output shader.
    photo_path = Path("F:/scratch/dark-studio-volumetric/three-backend-parity/dark_studio_opengl.png")
    if photo_path.is_file():
        source = photo_path
    else:
        arr = np.zeros((160, 240, 3), dtype=np.uint8)
        arr[70:90, 20:220, 1] = 255
        source = Image.fromarray(arr)

    res = system.infer_tensor_to_text(source, columns=60, run_gl_shader=True)
    # Persist the trained Conv-Pool-Transformer chip's 60-col output for SSH inspection.
    out_txt = Path("F:/scratch/dark-studio-volumetric/conv_pool_transformer_ascii_60col.txt")
    out_txt.parent.mkdir(parents=True, exist_ok=True)
    out_txt.write_text(
        f"initial_loss={train_rec['initial_loss']:.6f} final_loss={train_rec['final_loss']:.6f} "
        f"initial_acc={train_rec['initial_accuracy']:.3f} final_acc={train_rec['final_accuracy']:.3f}\n"
        f"forward_sha256={chip.forward.binary_sha256}\n"
        f"reverse_sha256={chip.artifact.library_path}\n\n"
        + res["text"] + "\n",
        encoding="utf-8",
    )
    assert res["cols"] == 60
    assert all(len(line) == 60 for line in res["lines"])
    assert all(ch in custom_charset for line in res["lines"] for ch in line)
    assert any(ch != " " for line in res["lines"] for ch in line)
    assert res["shader_rgb"] is not None
    assert res["shader_rgb"].shape == (res["rows"] * 8, 60 * 5, 3)
    assert int(res["shader_rgb"].max()) > 0
    assert res["cable_packets"]["ascii-text-driver.nn_sample_out->nn-training-carrier.sample"] > 0
    assert res["cable_packets"]["nn-training-carrier.prediction->ascii-text-driver.nn_pred_in"] > 250


def test_fabricator_builds_nn_carrier_and_installs_all_four_cards(tmp_path):
    """Run the real House Fabricator (``learning_rack.adamize`` + ``Server`` + ``FabBus``)
    to fabricate the ``main`` carrier and all 4 expansion-20 daughter cards, collect them,
    install them into the carrier's 4 sockets, and verify the assembled 7U chassis."""
    built = atm.fabricate_and_install_ascii_nn_machine(
        tmp_path / "fabricated_nn_machine",
        batch_size=16, channels=8, glyph_count=16,
        learning_rate=0.015, seed=7, publish_nodus=False,
    )
    receipt = built["receipt"]
    assert set(receipt["boards"]) == {"main", "forward", "reverse", "loss", "optimizer"}
    for name, rec in receipt["boards"].items():
        assert rec["state"] == "done"
        assert rec["where"] == "collected"
        assert len(rec["fabrication_key"]) == 64
        assert len(rec["soldered"]) >= 5
        assert (tmp_path / "fabricated_nn_machine" / "boards" / name / f"{name}.obj").is_file()

    design = built["design"]
    for slot in ("forward", "reverse", "loss", "optimizer"):
        assert receipt["sockets"][slot]["installed"] is True
        assert design.chips()[slot].settings["installed"] is True
        assert design.chips()[slot].settings["fabrication_key"] == receipt["boards"][slot]["fabrication_key"]

    assert Path(receipt["assembled_obj"]).is_file()
    doc = lts.compose([lts.Placement("nn-carrier", built["unit"], (0.0, 0.0, 0.0))])
    for node in doc["nodes"]:
        assert studio_materials.entry(node["material"]) is not None
    seated_cards = [n for n in doc["nodes"] if n.get("nn_card") and n.get("installed")]
    assert {n["nn_card"] for n in seated_cards} == {"forward", "reverse", "loss", "optimizer"}
    orphaned = []
    controls = pcb.placed_panel_controls(doc["nodes"], orphaned=orphaned)
    assert orphaned == []
    assert len(controls) == 7
