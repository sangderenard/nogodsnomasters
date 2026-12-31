"""Tests for the DE-9 Automation-Port Training Scheduler (``nn-training-scheduler``)
and the servo-upgraded ``nn-training-carrier``."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("CABLE_DRAPE_TARGET", "python")
os.environ.setdefault("CABLE_DRAPE_REQUIRE_PREBUILT", "1")

import numpy as np

_ENGINE_TOY = Path(__file__).resolve().parents[1]
_REPO_ROOT = _ENGINE_TOY.parent
_TURING = _REPO_ROOT / "turing"
for _p in (_ENGINE_TOY, _TURING, _TURING / "examples", _TURING / "examples" / "meowdoku"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ascii_inference_rack as air  # noqa: E402
import ascii_text_nn as atnn  # noqa: E402
import board_from_pcb  # noqa: E402
import board_layout  # noqa: E402
import crt_bench  # noqa: E402
import engine_mesh  # noqa: E402
import light_table_scene as lts  # noqa: E402
import nn_training_scheduler as nts  # noqa: E402
import pcb  # noqa: E402
import studio_materials  # noqa: E402


def test_automated_nn_carrier_and_training_scheduler_hardware_and_pcb():
    # 1. Automated NN carrier gets real servos + Sony 9-pin DE-9 female port from automation.fit().
    carrier_unit = nts.automated_nn_carrier_unit(initial_channel=1, train_enabled=False)
    channel_map = nts.TrainingScheduler.channel_map_from_unit(carrier_unit)
    assert {
        "learning_rate", "beta1", "beta2", "epsilon", "clipping",
        "accumulation", "clip_enable", "weights_channel", "train_enable",
    } <= set(channel_map)
    assert any(p.part_role == "automation-port" and p.attributes.get("flow") == "in" for p in carrier_unit.parts)
    assert any(p.part_role == "servo-motor" for p in carrier_unit.parts)
    assert any(p.part_role == "servo-solenoid" for p in carrier_unit.parts)

    # 2. Training Scheduler has automation: False, UPS-style STEP/LR numeric display, and DE-9 male out.
    sched_unit = nts.nn_training_scheduler_unit(step_display=42, lr_milli_display=15)
    assert sched_unit.attributes.get("automation") is False
    assert any(p.part_role == "automation-port" and p.attributes.get("flow") == "out" for p in sched_unit.parts)
    assert any(p.attributes.get("seven_segment", {}).get("column") == "schedule_step" for p in sched_unit.parts)
    assert any(p.attributes.get("seven_segment", {}).get("column") == "learning_rate_milli" for p in sched_unit.parts)

    # 3. Verify PCB schematic connecting nn-training-scheduler --DE-9--> nn-training-carrier
    #    and nn-training-carrier --fiber contract_out--> nn-training-scheduler.contract_in.
    sched_b = nts.nn_training_scheduler_board()
    carrier_b = nts.automated_nn_carrier_board()
    bench = pcb.Bench(
        [sched_b, carrier_b],
        [
            pcb.Cable("nn-training-scheduler.automation_out", "nn-training-carrier.automation"),
            pcb.Cable("nn-training-carrier.contract_out", "nn-training-scheduler.contract_in"),
        ],
    )
    plan = pcb.plan(bench)
    assert len(plan.fifos) == 2

    # 4. Verify zero orphaned front-panel controls, valid Studio materials, and valid meshes in a racked bench.
    for name, unit, expected_pins in (
        ("carrier", carrier_unit, {
            "learning_rate", "beta1", "beta2", "epsilon", "clipping",
            "accumulation", "clip_enable", "weights_channel", "train_enable",
        }),
        ("scheduler", sched_unit, {"mode", "run_enable", "reset_btn", "pcm_gain"}),
    ):
        doc = lts.compose([lts.Placement(name, unit, (0.0, 0.0, 0.0))])
        s_m, m_m = engine_mesh.build_engine_mesh(doc)
        assert engine_mesh.merge_engine_meshes([s_m, m_m]).n_triangles > 0
        for node in doc["nodes"]:
            assert studio_materials.entry(node["material"]) is not None
        orphaned = []
        controls = pcb.placed_panel_controls(doc["nodes"], orphaned=orphaned)
        assert orphaned == [], f"{name} orphaned controls: {orphaned}"
        assert {spec["pin"] for spec in controls.values()} == expected_pins

    rack = crt_bench.racked_bench(
        "nn-automated-training-rack", "Automated NN Training Rack",
        "Training scheduler driving the automated NN carrier over Sony 9-pin RS-422.",
        11, [[("nn-training-carrier", carrier_unit)], [("nn-training-scheduler", sched_unit)]],
        [], rack_style="open", keep_order=True, mau=True, binder=False, remote_wall=True,
    )
    assert any(n.get("nn_training_scheduler") for n in rack.document["nodes"])
    assert any(n.get("mau_port") == "RI" for n in rack.document["nodes"])


def test_fabricator_builds_training_scheduler_board(tmp_path):
    import network
    import rest_chip
    from fab_process import FabBus, workpiece_mesh
    from fabricator import fabricator_rack
    from machine_obj import part_obj
    from machines import Machine
    from server_os import Server
    from studio_parts import studio_part

    design = nts.nn_training_scheduler_board()
    layout = board_from_pcb.lay_out(design, "main")
    assert not layout.unrouted
    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({
        name: {"nodes": [n for n in nodes if n["identity"].startswith(name + "/")]}
        for name, _, _ in network.FABRICATOR
    })
    bus = FabBus()
    server = Server(manifests, bus)
    order, stock = server.fabricate(layout)
    assert not stock
    for _ in range(1200):
        server.tick(15.)
        if order.state in ("done", "failed"):
            break
    assert order.state == "done" and len(bus.finished_outputs) == 1
    expected_key = board_layout.fabrication_key(board_layout.fabrication_files(layout))
    expected_parts = {p.ref for p in layout.design.components if p.requires_placement}
    num = next(iter(bus.finished_outputs))
    collected = []
    assert bus.collect_output(num, lambda b: (collected.append(b) or True) if b.fabrication_key == expected_key and set(b.soldered) == expected_parts else False)
    board = collected[0]
    parts = workpiece_mesh(layout, board, "nn-training-scheduler.main", (0, 0, 0), (1, 0, 0), (0, 1, 0))
    mesh = studio_part("nn-training-scheduler.main", Machine("nn-training-scheduler.main", "Scheduler PCB", parts=parts))
    obj, _mtl = part_obj(mesh)
    assert len(obj) > 100


def test_pcm_wav_finite_and_param_adapted_schedules_drive_live_nn_carrier(tmp_path):
    """Verify PCM .wav curve loading, parameter-count LR scaling, finite schedules, and live
    8-lane DE-9 automation driving the native LLVM NN carrier through real training steps."""
    # 1. Generate and round-trip a 16-bit PCM WAV schedule curve on the Schedule SD Card.
    pcm_orig = nts.generate_pcm_curve(64, kind="one_cycle", warmup_fraction=0.2, min_level=0.1, max_level=1.0)
    wav_path = nts.write_pcm_wav(tmp_path / "schedule_sd" / "one_cycle_lr.wav", pcm_orig)
    pcm_loaded = nts.read_pcm_curve(wav_path)
    assert pcm_loaded.shape == pcm_orig.shape
    assert float(np.max(np.abs(pcm_loaded - pcm_orig))) < 1e-3

    # 2. Build a fast linear ASCII NN TrainingChip with the specificity & wrong-punishing LossCard
    #    to verify live DE-9 automation on real native LLVM steps.
    charset = " .:-=+*#%@/|\\<>^"
    ds = atnn.write_charset_dataset_folder(
        charset, tmp_path / "ds", batch_size=16, cell_size=(5, 8), batches=4, seed=5,
    )
    chip = atnn.build_ascii_training_chip(
        tmp_path / "nn_chip", batch_size=16, pixels=40, glyph_count=ds["glyph_count"],
        learning_rate=0.02, accumulation=1, clipping=1.0, seed=3, loss_card="specificity",
    )
    assert chip.loss_chip.card.name == "specificity_ce_margin"
    tgt = np.eye(ds["glyph_count"])[np.arange(16)]
    l_good = float(__import__("learning_chips")._eager(chip.loss_chip.card.evaluate, {"prediction": tgt * 3.0, "target": tgt}))
    l_flat = float(__import__("learning_chips")._eager(chip.loss_chip.card.evaluate, {"prediction": np.zeros((16, ds["glyph_count"])), "target": tgt}))
    l_wrong = float(__import__("learning_chips")._eager(chip.loss_chip.card.evaluate, {"prediction": np.roll(tgt, 1, axis=1) * 3.0, "target": tgt}))
    assert l_wrong > l_flat > l_good and l_wrong > l_good * 10.0
    contract = nts.NetworkParameterContract.from_training_chip(
        chip, reference_weights=2048, special_contracts={"lr_scale": 1.0, "architecture": "linear-ascii"},
    )
    assert contract.total_weights == 40 * 16 + 16  # weights (40x16) + bias (1x16)
    assert contract.weight_count_lr_scale() > 1.0  # smaller than 2048 ref -> higher safe scale

    carrier_unit = nts.automated_nn_carrier_unit()
    ch_map = nts.TrainingScheduler.channel_map_from_unit(carrier_unit)

    sched = nts.TrainingScheduler(
        ch_map,
        contract=contract,
        mode="PARAM-ADAPT",
        finite=nts.FiniteSchedule(
            total_steps=16, warmup_steps=4, lr_peak=0.020, lr_min=0.002,
            clip_start=1.5, clip_end=0.4, clip_enable=True,
            accumulation_start=1, accumulation_end=2, weights_channel=0,
            auto_stop_training=True,
        ),
        pcm_curves={"learning_rate": pcm_loaded},
    )

    rack_rt = air.AsciiInferenceRackRuntime(
        chip, ramp=ds["ramp"], atlas=ds["atlas"],
        inbox_dir=tmp_path / "inbox", outbox_dir=tmp_path / "outbox", weights_drive_dir=tmp_path / "weights",
        columns=60,
    )
    batches = list(__import__("learning_chips").dataset(
        ds["directory"],
        (
            __import__("learning_chips").Port("patches", (16, 40)),
            __import__("learning_chips").Port("target", (16, ds["glyph_count"])),
        ),
    ))

    lrs, clips, accums, losses = [], [], [], []
    for step in range(16):
        lanes, _targets = sched.emit_automation_lanes()
        rack_rt.apply_automation_frame(lanes, ch_map, dt=1.0)
        assert rack_rt.train_enable is True
        b = batches[step % len(batches)]
        res = rack_rt.hot_train_step(b["patches"], b["target"])
        lrs.append(res["learning_rate"])
        clips.append(res["clipping"])
        accums.append(res["accumulation"])
        losses.append(res["loss"])

    # Verify LR actually rose during warmup and decayed afterward (driven by PCM curve!),
    # clipping ramped down, accumulation ramped 1 -> 2, and loss dropped cleanly.
    assert max(lrs) > lrs[0] and max(lrs) > lrs[-1]
    assert clips[0] > clips[-1]
    assert accums[0] == 1 and accums[-1] == 2
    assert losses[-1] < losses[0]

    # Step 16 (past total_steps): auto_stop_training flips HOT TRAIN OFF over the DE-9 cable!
    lanes_done, _ = sched.emit_automation_lanes()
    rack_rt.apply_automation_frame(lanes_done, ch_map, dt=1.0)
    assert rack_rt.train_enable is False
