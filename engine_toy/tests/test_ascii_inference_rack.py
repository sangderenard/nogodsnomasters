"""End-to-end tests for the Fiber-Cabled ASCII Inference Rack:
  * Configurable 1U REST server (``server_parts.server``) + native C++ ``nodus.http.upload_page`` row
  * Fabricated NN carrier with removable Weights SD Drive & front-panel rotary WEIGHTS selector
  * Future-proof Output Switch with ``effect_header`` (installed) and ``regex_filter`` (open bypass) expansion-20 bays
  * Rasterizer with TEXT / IMAGE buttons & rotary TEXT SHADER selector (STREAM_ATLAS, CRT_PHOSPHOR, PAPER_INK)
  * 6U Rack Console shelf (``server_parts.console``)
"""
from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("CABLE_DRAPE_TARGET", "python")
os.environ.setdefault("CABLE_DRAPE_REQUIRE_PREBUILT", "1")

import numpy as np
from PIL import Image

_ENGINE_TOY = Path(__file__).resolve().parents[1]
_REPO_ROOT = _ENGINE_TOY.parent
_TURING = _REPO_ROOT / "turing"
for _p in (_ENGINE_TOY, _TURING, _TURING / "examples", _TURING / "examples" / "meowdoku"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ascii_inference_rack as air  # noqa: E402
import ascii_text_machine as atm  # noqa: E402
import ascii_text_nn as atnn  # noqa: E402
import engine_mesh  # noqa: E402
import light_table_scene as lts  # noqa: E402
import pcb  # noqa: E402
import studio_materials  # noqa: E402


def test_five_machine_fiber_bench_schematic_and_expansion_contracts():
    bench = air.ascii_inference_pcb_bench()
    plan = pcb.plan(bench)
    assert len(plan.schedules) == 6
    assert len(plan.fifos) == 10

    edges = {(f.writer, f.reader) for f in plan.fifos}
    assert edges == {
        ("ascii-rest-server.sample_out", "nn-training-carrier.sample"),
        ("ascii-rest-server.meta_out", "ascii-output-switch.meta_in"),
        ("nn-training-carrier.prediction", "ascii-output-switch.pred_in"),
        ("nn-training-carrier.contract_out", "nn-training-scheduler.contract_in"),
        ("nn-training-scheduler.automation_out", "nn-training-carrier.automation"),
        ("ascii-output-switch.console_text_out", "ascii-console.text_in"),
        ("ascii-output-switch.raster_glyphs_out", "ascii-rasterizer.glyphs_in"),
        ("ascii-output-switch.raster_text_out", "ascii-rasterizer.text_in"),
        ("ascii-rasterizer.route_text_out", "ascii-output-switch.route_text_in"),
        ("ascii-rasterizer.route_image_out", "ascii-output-switch.route_image_in"),
    }

    switch_board = air.ascii_output_switch_board()
    assert switch_board.chips()["effect_header"].settings["installed"] is True
    assert switch_board.chips()["regex_filter"].settings["installed"] is False
    assert switch_board.chips()["regex_filter"].settings["bypass_when_unseated"] is True
    air.CONSOLE_EFFECT_HEADER_CONTRACT.negotiate(
        switch_board.chips()["effect_header"].settings["simulation_override"]
    )
    air.TEXT_REGEX_CONTRACT.negotiate(
        switch_board.chips()["regex_filter"].settings["simulation_override"]
    )


def test_racked_assembly_materials_mau_and_bound_front_panel_controls():
    rack = air.ascii_inference_rack()
    doc = rack.document
    assert any(n.get("mau_port") == "RI" for n in doc["nodes"])
    assert any(n.get("ascii_rest_server") for n in doc["nodes"])
    assert any(n.get("nn_training_scheduler") for n in doc["nodes"])
    assert any(n.get("ascii_output_switch") for n in doc["nodes"])
    assert any(n.get("ascii_rasterizer") for n in doc["nodes"])
    assert any(n.get("nn_edge") for n in doc["nodes"])
    assert any(n.get("part_role") == "automation-port" and n.get("flow") == "in" for n in doc["nodes"])
    assert any(n.get("part_role") == "automation-port" and n.get("flow") == "out" for n in doc["nodes"])
    for node in doc["nodes"]:
        assert studio_materials.entry(node["material"]) is not None

    # Verify individual custom units have zero orphaned front-panel controls and valid meshes.
    for name, builder, expected_pins in (
        ("carrier", air.nn_carrier_unit_with_weights_drive, {
            "learning_rate", "beta1", "beta2", "epsilon", "clipping",
            "accumulation", "clip_enable", "weights_channel", "train_enable",
        }),
        ("switch", air.ascii_output_switch_unit, {"header_locale"}),
        ("rasterizer", air.ascii_rasterizer_unit, {"btn_text", "btn_image", "text_shader"}),
    ):
        unit = builder()
        u_doc = lts.compose([lts.Placement(name, unit, (0.0, 0.0, 0.0))])
        static_m, moving_m = engine_mesh.build_engine_mesh(u_doc)
        merged = engine_mesh.merge_engine_meshes([static_m, moving_m])
        assert merged.n_triangles > 0
        orphaned = []
        controls = pcb.placed_panel_controls(u_doc["nodes"], orphaned=orphaned)
        assert orphaned == [], f"{name} has orphaned controls: {orphaned}"
        assert {spec["pin"] for spec in controls.values()} == expected_pins
        if name == "carrier":
            assert any(n.get("lcd_number_plate") for n in u_doc["nodes"])
            assert any(n.get("seven_segment", {}).get("column") == "weights_channel" for n in u_doc["nodes"])
            assert any(n.get("wheel", {}).get("kind") == "scrub" for n in u_doc["nodes"])
            assert any(n.get("hot_adjustable") and n.get("setting") == "train_enable" for n in u_doc["nodes"])

    # Removable Weights SD card builds clean geometry with SD media record.
    sd = air.weights_sd_card()
    sd_doc = lts.compose([lts.Placement("sd", sd, (0.0, 0.0, 0.0))])
    assert any(n.get("media", {}).get("kind") == "sd" for n in sd_doc["nodes"])


def test_fabricator_builds_all_seven_rack_support_boards(tmp_path):
    summary = air.fabricate_rack_support_boards(tmp_path / "rack_fab")
    expected_boards = {
        "ascii-rest-server.main",
        "nn-training-scheduler.main",
        "ascii-output-switch.main",
        "ascii-output-switch.effect_header",
        "ascii-rasterizer.main",
        "ascii-console.main",
        "weights-sd-card",
        "weights-sd-reader",
    }
    assert set(summary["boards"]) == expected_boards
    for name, rec in summary["boards"].items():
        assert rec["state"] == "done"
        assert rec["where"] == "collected"
        assert len(rec["fabrication_key"]) == 64
        assert len(rec["soldered"]) >= 1
        assert (tmp_path / "rack_fab" / "boards" / name / f"{name}.obj").is_file()


def test_end_to_end_native_http_upload_weights_drive_switch_and_three_text_shaders(tmp_path):
    """Live end-to-end test:
      1. Native C++ nodus.http.upload_page row accepts a real HTTP multipart form PNG upload.
      2. Server REST router configures inbox/outbox/columns.
      3. Trained NN weights load from a removable Weights SD Card via the rotary WEIGHTS selector.
      4. Output Switch routes byte strings with localized console headers + TEXT/IMAGE buttons.
      5. Rasterizer stamps glyphs through all three OpenGL 4.3 text shaders."""
    dll = air.find_http_upload_dll()
    assert dll is not None and dll.is_file(), "http_upload_page DLL must be compiled via nodus_row_build.exe"
    frontend = _REPO_ROOT / "studio-game" / "build-next" / "Release" / "frontend_shell.exe"
    assert frontend.is_file()

    inbox = tmp_path / "inbox"
    outbox = tmp_path / "outbox"
    weights_dir = tmp_path / "weights_drive"
    inbox.mkdir()
    outbox.mkdir()
    weights_dir.mkdir()

    # 1. Start the real native Nodus HTTP form row in frontend_shell.exe and submit an image by multipart form.
    port = 47893
    canvas = tmp_path / "http_upload.canvas"
    state_hex = air.encode_http_upload_row_state(port, inbox)
    canvas.write_text(
        "CANVAS V4\n1 1 56\nOFFSET 0 0\n"
        "MODULE 40 40 420 632 0 0 0 0 http upload form\n"
        "ROWS 0 1 1 0 0 1 nodus.http.upload_page\n"
        f"ROW_STATE 0 0 {state_hex}\n"
        "MODULE_POLICY 0 -1 1\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PATH"] = (
        f"{_REPO_ROOT / 'studio-game' / 'build-next' / 'Release'};"
        f"{_REPO_ROOT / 'nodus' / 'build' / 'Release'};"
        + env.get("PATH", "")
    )
    out_log = (tmp_path / "shell_out.log").open("w", encoding="utf-8")
    err_log = (tmp_path / "shell_err.log").open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [str(frontend), "--row-library", str(dll), "--canvas", str(canvas), "--offscreen", "--rate", "60"],
        stdout=out_log, stderr=err_log, env=env,
    )
    try:
        deadline = time.time() + 10.0
        form_html = None
        while time.time() < deadline:
            try:
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                c.request("GET", "/")
                r = c.getresponse()
                form_html = (r.status, r.read().decode("utf-8"))
                c.close()
                break
            except Exception:
                time.sleep(0.15)
        assert form_html is not None and form_html[0] == 200
        assert 'enctype="multipart/form-data"' in form_html[1]

        sample_path = Path("F:/scratch/dark-studio-volumetric/three-backend-parity/dark_studio_opengl.png")
        if sample_path.is_file():
            raw_png = sample_path.read_bytes()
        else:
            arr = np.zeros((160, 240, 3), dtype=np.uint8)
            arr[65:95, 20:220, 1] = 240
            tmp_png = tmp_path / "synth.png"
            Image.fromarray(arr).save(tmp_png)
            raw_png = tmp_png.read_bytes()

        boundary = "----AsciiRackBoundary99"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="dark_studio_opengl.png"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode("utf-8") + raw_png + f"\r\n--{boundary}--\r\n".encode("utf-8")

        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("POST", "/upload", body=body, headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        })
        r = c.getresponse()
        assert r.status == 201
        upload_reply = json.loads(r.read().decode("utf-8"))
        c.close()
        assert (inbox / upload_reply["file"]).read_bytes() == raw_png
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        out_log.close()
        err_log.close()

    # 2. Train our Conv2D + Smooth-MaxPool + Transformer card and save trained weights to a Weights SD Card.
    custom_charset = " .:-=+*#%@/|\\<>^"
    ds = atnn.write_charset_dataset_folder(
        custom_charset, tmp_path / "charset_ds",
        batch_size=16, cell_size=(5, 8), batches=10, seed=11,
    )
    chip = atnn.build_ascii_transformer_chip(
        tmp_path / "nn_chip",
        batch_size=16, channels=8, glyph_count=ds["glyph_count"],
        learning_rate=0.015, accumulation=1, clipping=1.0, seed=7,
    )
    trainer = atm.WiredAsciiSystem(chip, ramp=ds["ramp"], atlas=ds["atlas"], cell_w=5, cell_h=8, columns=60)
    tr = trainer.train_on_delivered_dataset(ds["directory"], epochs=20)
    assert tr["final_accuracy"] >= 0.85

    trained_params = {k: trainer.carrier_state[k] for k in trainer.param_names}
    sd_path = air.save_weights_sd_card(
        weights_dir / "weights_slot_a.npz", trained_params, ramp=ds["ramp"], label="trained-conv-pool-transformer",
    )

    # 3. Boot the wired rack runtime, configure via real rest_chip.Router, insert Weights SD Card on CH 01,
    #    scrub the LCD number-plate wheel to CH 01, test hot-adjustable TRAIN ON -> step -> OFF,
    #    and process the web-uploaded image!
    rack_rt = air.AsciiInferenceRackRuntime(
        chip, ramp=ds["ramp"], atlas=ds["atlas"],
        inbox_dir=inbox, outbox_dir=outbox, weights_drive_dir=weights_dir,
        columns=60, http_port=port,
    )
    assert rack_rt.rest("PUT", "/controls/columns", 60) == 60
    assert rack_rt.rest("GET", "/state")["columns"] == 60

    rack_rt.insert_weights_sd_channel(1, sd_path)
    assert rack_rt.weights_lcd_text == "00"
    assert rack_rt.scrub_weights_channel(+1) == 1
    assert rack_rt.weights_lcd_text == "01"
    assert rack_rt.rest("GET", "/state")["weights_lcd"] == "01"

    # Hot-adjustable training toggle: OFF refuses training; flipping ON trains live on CH 01, then flips back OFF!
    import pytest as _pytest
    first_batch = next(iter(__import__("learning_chips").dataset(
        ds["directory"],
        (
            __import__("learning_chips").Port("patches", (16, 40)),
            __import__("learning_chips").Port("target", (16, ds["glyph_count"])),
        ),
    )))
    with _pytest.raises(RuntimeError, match="HOT TRAIN switch is OFF"):
        rack_rt.hot_train_step(first_batch["patches"], first_batch["target"])
    assert rack_rt.rest("PUT", "/controls/train_enable", True) is True
    hot_step = rack_rt.hot_train_step(first_batch["patches"], first_batch["target"], persist_sd=True)
    assert hot_step["channel"] == 1 and hot_step["weights_lcd"] == "CH-01"
    assert hot_step["accuracy"] >= 0.85
    assert rack_rt.rest("PUT", "/controls/train_enable", False) is False

    assert rack_rt.set_shader_selector("CRT_PHOSPHOR") == "CRT_PHOSPHOR"

    res_crt = rack_rt.poll_inbox_once()
    assert res_crt is not None
    assert (inbox / "sent" / upload_reply["file"]).is_file()
    assert res_crt["weights_slot"] == "CH-01"
    assert res_crt["shader_name"] == "CRT_PHOSPHOR"
    assert res_crt["console_bytes"] is not None
    assert b"[CONSOLE-FX:ANSI-P31" in res_crt["console_bytes"]
    assert Path(res_crt["console_file"]).is_file()
    assert Path(res_crt["image_file"]).is_file()
    crt_img = np.asarray(Image.open(res_crt["image_file"]))
    assert crt_img.shape == (res_crt["rows"] * 8, 60 * 5, 3)
    assert int(crt_img[:, :, 1].mean()) > int(crt_img[:, :, 0].mean())  # P31 green phosphor dominance

    # 4. Switch TEXT/IMAGE buttons and rotary TEXT SHADER selector across STREAM_ATLAS & PAPER_INK
    #    plus test future-proof regex_filter expansion slot and BOX-UTF8 console header!
    sent_file = inbox / "sent" / upload_reply["file"]
    rack_rt.btn_text = True
    rack_rt.btn_image = False
    rack_rt.header_profile = "BOX-UTF8"
    rack_rt.regex_card = lambda b: b.replace(b"^", b"#")
    res_text_only = rack_rt.process_image_file(sent_file)
    assert res_text_only["image_file"] is None
    assert res_text_only["console_bytes"] is not None
    assert res_text_only["console_bytes"].startswith(b"+")
    assert b"^" not in res_text_only["console_bytes"]

    rack_rt.btn_text = False
    rack_rt.btn_image = True
    rack_rt.regex_card = None
    assert rack_rt.set_shader_selector("PAPER_INK") == "PAPER_INK"
    res_paper = rack_rt.process_image_file(sent_file)
    assert res_paper["console_file"] is None
    assert Path(res_paper["image_file"]).is_file()
    paper_img = np.asarray(Image.open(res_paper["image_file"]))
    assert float(paper_img.mean()) > 120.0  # warm bright paper stock

    assert rack_rt.set_shader_selector("STREAM_ATLAS") == "STREAM_ATLAS"
    res_atlas = rack_rt.process_image_file(sent_file)
    assert Path(res_atlas["image_file"]).is_file()
    atlas_img = np.asarray(Image.open(res_atlas["image_file"]))
    assert not np.array_equal(crt_img, paper_img)
    assert not np.array_equal(crt_img, atlas_img)
