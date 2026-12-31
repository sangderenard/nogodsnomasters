"""Fiber-cabled ASCII Neural Network Inference Rack.

Follows intentional metaphorical design (``NODUS_MACHINE_SIM_NO_MAGIC_CODE.md``,
``MACHINES_ON_NODUS.md``, ``server_parts.py``, ``learning_rack.py``,
``tone_waveform_board.py``, ``crt_bench.py``):

  1. ``ascii-rest-server`` (1U, built on ``server_parts.server``):
     Configurable REST service (``rest_chip.network_board`` + ``pcb.memory_chip``
     disk) carrying the native C++ ``nodus.http.upload_page`` form-upload chip
     and ``nodus.file.read`` inbox reader. New web-delivered image files land in
     the configured inbox folder, decode to patch tensors, and leave over
     LC-simplex fiber (``sample_out``, ``meta_out``).
  2. ``nn-training-carrier`` (7U, fabricated ``learning_rack`` NN machine):
     Holds the 4 installed expansion-20 cards (``forward``, ``reverse``, ``loss``,
     ``optimizer``), a removable **Weights SD Drive** (routed via
     ``tone_waveform_board.media_reader_layout``), and a front-panel rotary
     **WEIGHTS** selector switch (``rotary_selector`` detents).
  3. ``ascii-output-switch`` (2U, future-proof text/byte-string switch):
     Decodes NN logits into a UTF-8 byte string + glyph indices and routes them
     over LC-simplex fiber to the Console and/or Image Rasterizer. Carries two
     expansion-20 ``SimulationOverride`` sockets:
       * ``effect_header`` (installed): localized console effect header framing
         (ANSI/locale/banner headers).
       * ``regex_filter`` (unseated bypass socket): future-proof slot for a
         regex chip or machine without redesigning the motherboard.
  4. ``ascii-rasterizer`` (2U, Text / Image Rasterizer + Text Shader):
     Front panel carries two lit buttons (``TEXT`` and ``IMAGE``) and a rotary
     ``TEXT SHADER`` selector (``STREAM_ATLAS``, ``CRT_PHOSPHOR``, ``PAPER_INK``)
     driving real OpenGL 4.3 glyph-stamping fragment shaders.
  5. ``ascii-console`` (6U, reused directly from ``server_parts.console``):
     Rack console shelf with terminal monitor & keyboard drawer receiving the
     localized byte stream over LC-simplex fiber.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

import board_from_pcb
import board_layout
import connector_bin as cbin
import crt_bench
import lab_instrument as lab
import learning_rack
import led_parts
import panel_adjusters
import pcb
import print_labels
import rest_chip
import rotary_selector
import segment_display
import server_parts
import synth_rack_parts as rack
import tone_waveform_board as twb
from machines import Machine
from room_parts import _box
from simulation_override import OverridePort, SimulationOverride, TensorMessage

import ascii_text_machine as atm
import ascii_text_nn as atnn

_ENGINE_TOY = Path(__file__).resolve().parent
_REPO_ROOT = _ENGINE_TOY.parent
_SHADERS_DIR = _ENGINE_TOY / "shaders"

RACK_IDENTITY = "ascii-inference-rack"
SERVER_IDENTITY = "ascii-rest-server"
CARRIER_IDENTITY = "nn-training-carrier"
SWITCH_IDENTITY = "ascii-output-switch"
RASTERIZER_IDENTITY = "ascii-rasterizer"
CONSOLE_IDENTITY = "ascii-console"

DEPTH = learning_rack.DEPTH
TENSORS = pcb.TENSOR_HANDLE
F64 = learning_rack.F64
I32 = pcb.Signal("i32", rate_hz=60., meaning="selector throw")
BIT = learning_rack.BIT
BYTES = pcb.Signal("bool", lanes=256, rate_hz=60., meaning="UTF-8 path or header")

WEIGHTS_CHANNELS = 100          # 00..99 addressable on the LCD number plate scrub wheel
WEIGHTS_CHANNEL_INTERNAL = 0    # CH 00: built-in initial carrier weights
WEIGHTS_CHANNEL_LIVE = 99       # CH 99: scratchpad live-training RAM
TEXT_SHADERS = (
    ("STREAM_ATLAS", atnn.STREAM_ATLAS_FRAG_PATH),
    ("CRT_PHOSPHOR", _SHADERS_DIR / "ascii_crt_phosphor.frag"),
    ("PAPER_INK", _SHADERS_DIR / "ascii_paper_ink.frag"),
)
SHADER_NAMES = tuple(name for name, _ in TEXT_SHADERS)
SHADER_PATHS = {name: path for name, path in TEXT_SHADERS}

SERVER_IP = "10.40.0.40"
DEFAULT_HTTP_PORT = 47891
NATIVE_HTTP_ROW_ID = "nodus.http.upload_page"
NATIVE_HTTP_ROW_SOURCE = _REPO_ROOT / "nodus" / "module_library" / "source" / "tools" / "http_upload_page.cpp"


def find_http_upload_dll() -> Path | None:
    """Locate the newest compiled ``nodus.http.upload_page`` plugin DLL in ``nodus/module_library/bin``."""
    bin_dir = _REPO_ROOT / "nodus" / "module_library" / "bin"
    if not bin_dir.is_dir():
        return None
    matches = sorted(bin_dir.glob("http_upload_page-*.dll"), key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0] if matches else None


def encode_http_upload_row_state(
    port: int,
    inbox: str | Path,
    *,
    max_bytes: int = 32 << 20,
    title: str = "ASCII Inference Rack Upload",
) -> str:
    """Encode the exact ``ROW_STATE`` hex payload read by ``nodus.http.upload_page``."""
    text = (
        "nodus http upload 1\n"
        f"port {int(port)}\n"
        f"max_bytes {int(max_bytes)}\n"
        f"inbox {Path(inbox).as_posix()}\n"
        f"title {title}\n"
    ).encode("utf-8")
    return (struct.pack("<Q", len(text)) + text).hex()


# =====================================================================
#  1. CONFIGURABLE RACK REST SERVER WITH NATIVE HTTP UPLOAD FORM CHIP
# =====================================================================
SERVER_REST_SERVICES = (
    {"method": "PUT", "path": "/config/inbox", "type": "path", "to": "config.inbox"},
    {"method": "PUT", "path": "/config/outbox", "type": "path", "to": "config.outbox"},
    {"method": "PUT", "path": "/controls/http_port", "type": "f64", "to": "controls.http_port"},
    {"method": "PUT", "path": "/controls/columns", "type": "f64", "to": "controls.columns"},
    {"method": "PUT", "path": "/controls/weights_channel", "type": "f64", "to": "controls.weights_channel"},
    {"method": "PUT", "path": "/controls/train_enable", "type": "bool", "to": "controls.train_enable"},
)


def ascii_rest_server_board(
    *,
    address: str = SERVER_IP,
    http_port: int = DEFAULT_HTTP_PORT,
    inbox: str = "/inbox",
    outbox: str = "/outbox",
) -> pcb.Machine:
    """PCB design for ``ascii-rest-server``: REST contract chip + disk + native HTTP upload chip
    + ``nodus.file.read`` inbox watcher + image-to-patches fiber feeder."""
    manifest = {
        "rest": 1,
        "machine": SERVER_IDENTITY,
        "address": address,
        "port": "eth0",
        "endpoints": [
            *SERVER_REST_SERVICES,
            {"method": "GET", "path": "/state", "type": "record", "from": "state"},
        ],
    }
    net_board = rest_chip.network_board(manifest)
    disk = pcb.memory_chip("disk", "disk", 64 << 20, image="ascii-rest-server.img")
    net_board.chips.append(disk)
    rest_ic = next(chip for chip in net_board.chips if chip.kind == "rest")
    rest_ic.bus = (disk.name,)

    http_chip = pcb.Chip(
        "http_form", "nodus",
        (
            pcb.Pin("inbox_path", "in", TENSORS),
            pcb.Pin("arrivals", "out", TENSORS),
        ),
        source=NATIVE_HTTP_ROW_ID,
        settings={
            "port": int(http_port),
            "inbox": str(inbox),
            "outbox": str(outbox),
            "source_cpp": "nodus/module_library/source/tools/http_upload_page.cpp",
            "endpoints": ["GET /", "POST /upload", "GET /status"],
        },
        bus=(disk.name,),
    )
    file_reader = pcb.Chip(
        "inbox_reader", "nodus",
        (
            pcb.Pin("arrival_hint", "in", TENSORS),
            pcb.Pin("file_bytes", "out", TENSORS),
        ),
        source="nodus.file.read",
        settings={"folder": str(inbox)},
        bus=(disk.name,),
    )
    feeder = pcb.Chip(
        "image_feeder", "nodus",
        (
            pcb.Pin("file_bytes", "in", TENSORS),
            pcb.Pin("columns", "state", F64),
            pcb.Pin("sample_out", "out", TENSORS),
            pcb.Pin("meta_out", "out", TENSORS),
        ),
        source="ascii_inference_rack.image_to_patches",
        settings={"cell": [5, 8], "default_columns": 60, "xtal": True, "clock": "16 MHz"},
    )
    main_board = pcb.Board(
        "main",
        [http_chip, file_reader, feeder],
        traces=[
            pcb.Trace("http_form.arrivals", ("inbox_reader.arrival_hint",)),
            pcb.Trace("inbox_reader.file_bytes", ("image_feeder.file_bytes",)),
        ],
    )
    connectors = [
        pcb.Connector("eth0", "phy.line", f"{SERVER_IDENTITY}.eth0", kind="rj45"),
        pcb.Connector("sample_out", "image_feeder.sample_out", kind="lc-simplex"),
        pcb.Connector("meta_out", "image_feeder.meta_out", kind="lc-simplex"),
    ]
    bus_ribbon = pcb.Ribbon(
        "bus-main-network", "main", "network", 10,
        carries={}, ground=(2, 4, 6, 8, 10), buses=("disk",),
    )
    machine = pcb.Machine(SERVER_IDENTITY, [net_board, main_board], connectors, klass="normal", ribbons=[bus_ribbon])
    pcb.check_memory(machine)
    return machine


def ascii_rest_server_unit(
    *,
    address: str = SERVER_IP,
    http_port: int = DEFAULT_HTTP_PORT,
    inbox: str = "/inbox",
    outbox: str = "/outbox",
):
    """Physical 1U rack server built directly on ``server_parts.server`` with rear LC-simplex fiber ports."""
    m = server_parts.server(
        name=SERVER_IDENTITY,
        addressed=False,
        services=SERVER_REST_SERVICES,
    )
    m.label = "ASCII REST & HTTP Upload Server"
    m.note = "1U rack server: REST config chip, native nodus.http.upload_page form chip, fiber tensor feeder."
    design = ascii_rest_server_board(address=address, http_port=http_port, inbox=inbox, outbox=outbox)

    # Stamp front nameplate & mount rear LC-simplex fiber outputs beside the existing RJ45s.
    front_panel = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    cy = float(front_panel.position[1])
    face = float(front_panel.position[2] + front_panel.half_extent_m[2])
    m.parts.append(print_labels.decal(
        f"{SERVER_IDENTITY}.service_tag", f"HTTP :{http_port}  REST {address}",
        (-.005, cy - .011, face + .0002), (1, 0, 0), (0, 0, 1), .0022, ink="pad-white",
    ))

    back_z = min(float(p.position[2] - p.half_extent_m[2]) for p in m.parts if p.attributes.get("hull"))
    for k, port in enumerate(c for c in design.connectors if c.kind == "lc-simplex"):
        parts = cbin.lc_adapter(
            f"{SERVER_IDENTITY}.{port.name}", (-.155 + .046 * k, cy, back_z),
            (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
        )
        port.part = parts[1].identity
        m.parts.extend(parts)

    # Mount the routed main board inside the 1U chassis.
    layout = board_from_pcb.lay_out(design, "main")
    revision = board_layout.fabrication_key(board_layout.fabrication_files(layout))
    bw, bh = layout.design.width * .001, layout.design.height * .001
    board_parts = board_layout.board_mesh(
        layout, f"{SERVER_IDENTITY}.main",
        (-0.5 * bw, .009, -0.095 - 0.5 * bh), (1, 0, 0), (0, 0, 1),
    )
    board_parts[0].attributes.update(
        role="circuit-board",
        pcb_machine=asdict(design),
        ascii_rest_server=True,
        fab_revision=revision,
    )
    m.parts.extend(board_parts)
    m.attributes["rest_manifest"] = rest_chip.manifest(
        m, SERVER_IDENTITY, address, "eth0", services=SERVER_REST_SERVICES,
    )
    return m


# =====================================================================
#  2. WEIGHTS SD CARD, WEIGHTS DRIVE & ROTARY SELECTOR ON NN CARRIER
# =====================================================================
def weights_sd_layout():
    """Fabricator-routed removable SD card carrying serialized NN weights (.npz)."""
    contacts = twb.MEDIA_CONTACTS[False]
    fingers = board_layout.Footprint(
        "weights-SD-fingers",
        [board_layout.Pad(pin, (i - 4) * 2.5, 0., size=.9, drill=0., face="top", h=3.8, gold=True)
         for i, pin in enumerate(contacts)],
        (11., 2.), .05,
    )
    controller = {"CS": 1, "CMD": 5, "CLK": 6, "DAT0": 2, "VCC": 8, "GND": 4}
    nets = {sig: [("J1", sig), ("U1", str(controller[sig]))] for sig in twb.MEDIA_SPI}
    nets["GND"].append(("J1", "SHIELD"))
    design = board_layout.Design(
        "weights-sd-card", 24., 32.,
        [
            board_layout.Component("J1", fingers, "SD weights contacts", (12., 3.5), edge="bottom"),
            board_layout.Component("U1", board_layout.dip(8), "Weights flash controller", (12., 18.), kind="dip"),
        ],
        nets, rules="fine",
    )
    return board_layout.route(design)


def weights_sd_card(slot_name: str = "SD-SLOT-A", weights_file: str = "weights_slot_a.npz"):
    """Portable Machine Sim SD card holding trained NN weight tensors."""
    from light_table_parts import _machine

    card = _machine(
        f"weights-sd-card-{slot_name.lower()}",
        f"NN Weights SD Card ({slot_name})",
        "Removable SD weights media for the NN training/inference carrier.",
    )
    layout = weights_sd_layout()
    if layout.unrouted:
        raise ValueError("weights-sd-card has unrouted contacts")
    card.parts.extend(board_layout.board_mesh(layout, f"{card.identity}.board", (-.012, .004, -.016), (1, 0, 0), (0, 0, -1)))
    card.parts[0].attributes["media"] = {
        "kind": "sd",
        "access": "read-write",
        "format": "ascii-nn-weights.v1",
        "slot": slot_name,
        "file": weights_file,
    }
    return card


def nn_carrier_board_with_weights() -> pcb.Machine:
    """``learning_rack.carrier()`` upgraded with:
      * ``weights_channel`` (00..99 scrub wheel + 2-digit LCD number plate),
      * ``train_enable`` (hot-adjustable front-panel TRAIN / INFER toggle),
      * ``weights_sd`` removable SD weights flash bus."""
    design = learning_rack.carrier()
    carrier_ic = design.chips()["carrier"]
    carrier_ic.pins = (
        *carrier_ic.pins,
        pcb.Pin("weights_channel", "state", I32),
        pcb.Pin("train_enable", "state", BIT),
    )
    carrier_ic.settings.update(
        product="ascii_text_nn.burn_ascii_transformer_chip",
        weights_channels=WEIGHTS_CHANNELS,
        hot_train_toggle=True,
    )
    weights_mem = pcb.memory_chip(
        "weights_sd", "flash", 32 << 20, part="W25Q80BV carrier", image="ascii-nn-weights.v1",
    )
    design.boards[0].chips.append(weights_mem)
    carrier_ic.bus = (*carrier_ic.bus, weights_mem.name)
    design.connectors.extend([
        pcb.Connector("weights_channel", "carrier.weights_channel", kind="panel-control"),
        pcb.Connector("train_enable", "carrier.train_enable", kind="panel-control"),
    ])
    pcb.check_memory(design)
    return design


def _scrub_wheel_lcd_plate(identity: str, x: float, y: float, face: float, channel: int = 1, *, colour: str = "blue"):
    """UPS-style seven-segment numeric display behind a smoked window (``segment_display``,
    exact layering from ``ups_parts.py``: window at ``face``, digits at ``face + 0.0003``)
    paired with an integrated knurled thumb scrub wheel for dialing weight channels 00..99."""
    parts = []
    h = 0.014
    pitch = (segment_display.WIDTH + 0.30) * h
    ch = int(channel) % WEIGHTS_CHANNELS
    text = f"{ch:02d}"

    # Outer number-plate bezel housing enclosing the smoked numeric display and the scrub wheel.
    parts.append(_box(
        f"{identity}.weights_plate",
        (x - .027, y - .016, face), (x + .030, y + .016, face + .0016),
        "black_anodize", role="panel-bezel",
        lcd_number_plate={"column": "weights_channel", "digits": 2, "min": 0, "max": WEIGHTS_CHANNELS - 1,
                          "display_colour": colour},
    ))
    # UPS-style smoked window over the numeric readout (window at face+0.0016, digits behind glass at +0.0019).
    w_base = face + 0.0016
    w_c = (x - .008, y)
    w_half = (.016, .0125)
    parts.extend(segment_display.window(f"{identity}.weights_channel_lcd", w_c, w_half, w_base))
    fz = w_base + 0.0003
    parts.extend(segment_display.field(
        identity, "weights_channel_lcd", text,
        w_c[0] - 0.5 * pitch, y + .0025, fz,
        height=h, colour=colour, column="weights_channel", fmt="{:02d}", label="WEIGHTS CH",
    ))
    parts.extend(segment_display.bar(
        identity, "weights_channel_bar", ch / max(1, WEIGHTS_CHANNELS - 1),
        w_c[0] - .013, y - .0085, fz,
        cells=8, length=.026, height=.0026, colour=colour, column="weights_channel", label="CH",
    ))

    # Integrated knurled scrub wheel seated in the right half of the number plate.
    wheel_x = x + .018
    wheel_ctrl = cbin._lathe(
        f"{identity}.weights_channel",
        (wheel_x, y, face + .003), (1.0, 0.0, 0.0),
        [(-.0045, .0035), (-.0045, .0105), (.0045, .0105), (.0045, .0035)],
        "black_anodize", segments=24, lathe_smooth=False,
        role="control-wheel",
        control_role="weights_channel",
        setting="weights_channel",
        law_column="weights_channel",
        control_label="WEIGHTS CH SCRUB",
        control_range=[0, WEIGHTS_CHANNELS - 1],
        control_step=1,
        control_value=ch,
        wheel={"kind": "scrub", "detents": WEIGHTS_CHANNELS, "wrap": True},
    )
    wheel_rim = cbin._lathe(
        f"{identity}.weights_channel_rim",
        (wheel_x, y, face + .003), (1.0, 0.0, 0.0),
        [(-.0012, .0105), (-.0012, .0112), (.0012, .0112), (.0012, .0105)],
        "aluminium", segments=24, lathe_smooth=False, role="control-dress",
    )
    parts.extend([wheel_ctrl, wheel_rim])
    return parts, wheel_ctrl.identity


def nn_carrier_unit_with_weights_drive(
    design: pcb.Machine | None = None,
    layouts: dict | None = None,
    workpieces: dict | None = None,
    *,
    initial_channel: int = 1,
    train_enabled: bool = False,
):
    """7U NN Carrier with the 4 installed expansion-20 cards, an integrated **LCD number plate +
    scrub wheel** weights channel selector (00..99), a hot-adjustable **TRAIN / INFER** front-panel
    lit switch, and a routed SD **Weights Drive** reader."""
    if design is None:
        design = nn_carrier_board_with_weights()
    if layouts is not None and workpieces is not None:
        carrier_ic = design.chips()["carrier"]
        pin_names = {p.name for p in carrier_ic.pins}
        if "weights_channel" not in pin_names:
            carrier_ic.pins = (*carrier_ic.pins, pcb.Pin("weights_channel", "state", I32))
            design.connectors.append(pcb.Connector("weights_channel", "carrier.weights_channel", kind="panel-control"))
        if "train_enable" not in pin_names:
            carrier_ic.pins = (*carrier_ic.pins, pcb.Pin("train_enable", "state", BIT))
            design.connectors.append(pcb.Connector("train_enable", "carrier.train_enable", kind="panel-control"))
        unit = atm.installed_nn_carrier_unit(
            design, layouts, workpieces,
            title="ASCII NN ENGINE", detail="4 CARDS + WEIGHTS CH LCD + HOT TRAIN",
        )
    else:
        unit = learning_rack._unit(
            design, "ASCII NN ENGINE", "CONV-POOL-TRANSFORMER + WEIGHTS CH LCD", tall=True,
        )

    front = next(p for p in unit.parts if p.attributes.get("hull") == "front-panel")
    cy = float(front.position[1])
    face = float(front.position[2] + front.half_extent_m[2])

    # 1. Weights Channel LCD Number Plate + Integrated Scrub Wheel (00..99)
    plate_x, plate_y = -.182, cy - .038
    plate_parts, wheel_id = _scrub_wheel_lcd_plate(unit.identity, plate_x, plate_y, face, channel=initial_channel)
    unit.parts.extend(plate_parts)
    next(c for c in design.connectors if c.name == "weights_channel").part = wheel_id
    unit.parts.append(print_labels.decal(
        f"{unit.identity}.weights_ch_label", "WEIGHTS CH",
        (plate_x - .024, plate_y - .022, face + .001), (1, 0, 0), (0, 0, 1), .0034, ink="pad-white",
    ))

    # 2. Hot-Adjustable TRAIN / INFER Front-Panel Lit Toggle Button
    tr_x, tr_y = .152, cy + .026
    tr_parts, tr_lines = led_parts.lit_button(
        unit.identity, "train_enable", tr_x, tr_y, face, "red",
        {
            "control_role": "button",
            "setting": "train_enable",
            "law_column": "train_enable",
            "control_label": "TRAIN / INFER",
            "latched": True,
            "hot_adjustable": True,
            "control_value": int(bool(train_enabled)),
        },
        {"column": "train_active_lamp", "threshold": 0.5},
    )
    unit.parts.extend(tr_parts)
    unit.lines.extend(tr_lines)
    next(c for c in design.connectors if c.name == "train_enable").part = tr_parts[0].identity
    unit.parts.append(print_labels.decal(
        f"{unit.identity}.train_enable_label", "HOT TRAIN",
        (tr_x - .018, tr_y - .014, face + .001), (1, 0, 0), (0, 0, 1), .0032, ink="pad-white",
    ))

    # 3. Front-panel SD Weights Drive bezel + routed SD reader board (from tone_waveform_board.media_reader_layout).
    sd_x, sd_y = .152, cy - .040
    sd_bezel = cbin._box(
        f"{unit.identity}.weights_sd_slot", (sd_x, sd_y, face + .0015), (.017, .0045, .003),
        np.eye(3), "black-nylon", role="media-slot",
        control_label="WEIGHTS SD DRIVE",
        panel_mount={"face": "front", "window_half_m": (.013, .0018)},
        media={"kind": "sd", "setting": "weights_sd", "accepts": ["npz"], "format": "ascii-nn-weights.v1",
               "channels": [0, WEIGHTS_CHANNELS - 1]},
    )
    unit.parts.append(sd_bezel)
    unit.parts.append(print_labels.decal(
        f"{unit.identity}.weights_sd_label", "WEIGHTS SD DRIVE",
        (sd_x - .022, sd_y - .011, face + .001), (1, 0, 0), (0, 0, 1), .0032, ink="pad-white",
    ))
    reader_layout = twb.media_reader_layout(False)
    rw = reader_layout.design.width * .001
    unit.parts.extend(board_layout.board_mesh(
        reader_layout, f"{unit.identity}.weights_sd_reader",
        (sd_x - 0.5 * rw, sd_y - .003, face - .004), (1, 0, 0), (0, 0, -1),
    ))

    # Refresh embedded pcb_machine attribute so panel control audit sees weights_channel & train_enable bound.
    for part in unit.parts:
        if part.attributes.get("pcb_machine"):
            part.attributes["pcb_machine"] = asdict(design)
            break
    return unit


# =====================================================================
#  3. FUTURE-PROOF OUTPUT SWITCH (BYTE STRING -> CONSOLE / RASTERIZER)
#     WITH EXPANSION-20 SLOTS FOR CONSOLE EFFECT HEADERS & REGEX CHIP
# =====================================================================
CONSOLE_EFFECT_HEADER_CONTRACT = SimulationOverride(
    "console-effect-header",
    (
        OverridePort("text_in", "in", (TensorMessage("utf8_bytes", "u8", ()),)),
        OverridePort("meta_in", "in", (TensorMessage("frame_meta", "u8", ()),)),
        OverridePort("framed_text_out", "out", (TensorMessage("localized_console_bytes", "u8", ()),)),
    ),
    local_row="console.effect_header",
    connector_profile="expansion-20",
)

TEXT_REGEX_CONTRACT = SimulationOverride(
    "text-regex",
    (
        OverridePort("text_in", "in", (TensorMessage("utf8_bytes", "u8", ()),)),
        OverridePort("pattern_in", "in", (TensorMessage("regex_pattern", "u8", ()),)),
        OverridePort("text_out", "out", (TensorMessage("filtered_bytes", "u8", ()),)),
        OverridePort("match_mask", "out", (TensorMessage("match_mask", "u8", ()),)),
    ),
    local_row="text.regex",
    connector_profile="expansion-20",
)


def ascii_output_switch_board() -> pcb.Machine:
    """PCB design for ``ascii-output-switch``:
      * Decodes NN logits to glyph IDs + UTF-8 byte string.
      * Routes byte string through an installed ``effect_header`` expansion-20 card
        (localized console effect headers) and an unseated/future-proof ``regex_filter``
        expansion-20 slot (bypassed cleanly until a regex card is seated).
      * Switches outputs to ``console_text_out`` and/or ``raster_glyphs_out`` / ``raster_text_out``
        based on ``route_text_in`` and ``route_image_in``."""
    router_pins = (
        pcb.Pin("pred_in", "in", TENSORS),
        pcb.Pin("meta_in", "in", TENSORS),
        pcb.Pin("route_text_in", "in", BIT),
        pcb.Pin("route_image_in", "in", BIT),
        pcb.Pin("header_locale", "state", I32),
        # Expansion socket bindings for effect_header card
        pcb.Pin("eh_text_in", "state", TENSORS),
        pcb.Pin("eh_meta_in", "state", TENSORS),
        pcb.Pin("eh_framed_text_out", "in", TENSORS),
        # Expansion socket bindings for future regex_filter card
        pcb.Pin("rx_text_in", "state", TENSORS),
        pcb.Pin("rx_pattern_in", "state", TENSORS),
        pcb.Pin("rx_text_out", "in", TENSORS),
        pcb.Pin("rx_match_mask", "in", TENSORS),
        # Switched fiber outputs
        pcb.Pin("console_text_out", "out", TENSORS),
        pcb.Pin("raster_glyphs_out", "out", TENSORS),
        pcb.Pin("raster_text_out", "out", TENSORS),
    )
    router_ic = pcb.Chip(
        "output_switch", "nodus", router_pins,
        source="ascii_inference_rack.output_switch_stage",
        settings={
            "xtal": True,
            "clock": "16 MHz",
            "header_profiles": ["PLAIN", "ANSI-P31", "BOX-UTF8"],
        },
    )
    connectors = [
        pcb.Connector("pred_in", "output_switch.pred_in", kind="lc-simplex"),
        pcb.Connector("meta_in", "output_switch.meta_in", kind="lc-simplex"),
        pcb.Connector("console_text_out", "output_switch.console_text_out", kind="lc-simplex"),
        pcb.Connector("raster_glyphs_out", "output_switch.raster_glyphs_out", kind="lc-simplex"),
        pcb.Connector("raster_text_out", "output_switch.raster_text_out", kind="lc-simplex"),
        pcb.Connector("route_text_in", "output_switch.route_text_in", kind="bnc"),
        pcb.Connector("route_image_in", "output_switch.route_image_in", kind="bnc"),
        pcb.Connector("header_locale", "output_switch.header_locale", kind="panel-control"),
    ]
    machine = pcb.Machine(SWITCH_IDENTITY, [pcb.Board("main", [router_ic])], connectors, klass="normal")
    machine = CONSOLE_EFFECT_HEADER_CONTRACT.connect(
        machine, "main", "effect_header",
        {"text_in": "output_switch.eh_text_in", "meta_in": "output_switch.eh_meta_in",
         "framed_text_out": "output_switch.eh_framed_text_out"},
    )
    machine.chips()["effect_header"].settings.update(installed=True, default_profile="ANSI-P31")
    machine = TEXT_REGEX_CONTRACT.connect(
        machine, "main", "regex_filter",
        {"text_in": "output_switch.rx_text_in", "pattern_in": "output_switch.rx_pattern_in",
         "text_out": "output_switch.rx_text_out", "match_mask": "output_switch.rx_match_mask"},
    )
    machine.chips()["regex_filter"].settings.update(installed=False, bypass_when_unseated=True)
    return machine


def ascii_output_switch_unit(design: pcb.Machine | None = None):
    """Physical 2U rack chassis for ``ascii-output-switch`` with front expansion bays for
    ``EFFECT HEADER`` (seated) and ``REGEX SLOT`` (future-proof empty bay) plus header selector."""
    design = design or ascii_output_switch_board()
    mesh, (_, y), face = rack.rack_chassis(
        design.name, "TEXT OUTPUT SWITCH", "BYTE STREAM -> CONSOLE / RASTER + EXPANSION",
        units=2, depth=DEPTH, rated_w=10,
    )
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.title", "TEXT OUTPUT SWITCH", (-.171, y + .022, face + .001),
        (1, 0, 0), (0, 0, 1), .0055, ink="pad-white",
    ))
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.desc", "CONSOLE HEADERS / REGEX BAY / FIBER SWITCH", (-.171, y + .011, face + .001),
        (1, 0, 0), (0, 0, 1), .0034, ink="pad-white",
    ))

    # Rear LC-simplex fiber ports and BNC route-control inputs (kept clear of the rear mains end).
    lc_ports = [c for c in design.connectors if c.kind == "lc-simplex"]
    for k, port in enumerate(lc_ports):
        parts = cbin.lc_adapter(
            f"{mesh.identity}.{port.name}", (-.170 + .040 * k, y, -DEPTH),
            (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
        )
        port.part = parts[1].identity
        mesh.parts.extend(parts)
    bnc_ports = [c for c in design.connectors if c.kind == "bnc"]
    jacks = rack.rear_row(
        mesh.identity,
        [(p.name, p.name.upper().replace("_", " "), p.name, "in") for p in bnc_ports],
        y, DEPTH, left=.035, host=mesh,
    )
    for port, jack in zip(bnc_ports, jacks, strict=True):
        port.part = jack.identity
        mesh.parts.append(jack)

    # Front rotary selector for localized console effect header profile.
    knob_parts, knob_lines = lab.knob(
        mesh.identity, "header_locale", -.135, y - .015, face,
        {
            "control_role": "header_locale",
            "control_label": "HEADER FX",
            "law_column": "header_locale",
            "setting": "header_locale",
            "control_positions": ["PLAIN", "ANSI-P31", "BOX-UTF8"],
            "control_sweep_deg": 90.0,
            "control_step": 1.0,
            "control_multiplicative": False,
        },
        angle_deg=0.0,
    )
    mesh.parts.extend(knob_parts)
    mesh.lines.extend(knob_lines)
    next(c for c in design.connectors if c.name == "header_locale").part = knob_parts[0].identity
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.header_locale_lbl", "HEADER FX", (-.152, y - .032, face + .001),
        (1, 0, 0), (0, 0, 1), .0034, ink="pad-white",
    ))

    # Front expansion-20 bays: EFFECT HEADER (seated) + REGEX FILTER (future-proof open slot).
    for idx, (slot_name, label, installed) in enumerate((
        ("effect_header", "EFFECT HDR", True),
        ("regex_filter", "REGEX BAY", False),
    )):
        bx = .010 + idx * .115
        layout = board_from_pcb.lay_out(design, slot_name)
        rev = board_layout.fabrication_key(board_layout.fabrication_files(layout))
        mesh.parts.append(_box(
            f"{mesh.identity}.slot_{slot_name}",
            (bx - .042, y - .022, face), (bx + .042, y + .004, face + .004),
            "black-nylon",
            override_socket={"interface": f"{slot_name}", "installed": installed, "revision": rev},
        ))
        mesh.parts.append(print_labels.decal(
            f"{mesh.identity}.{slot_name}_lbl",
            f"{label} {'[SEATED]' if installed else '[OPEN]'}",
            (bx - .038, y - .031, face + .001), (1, 0, 0), (0, 0, 1), .0032, ink="pad-white",
        ))

    main_layout = board_from_pcb.lay_out(design, "main")
    rev = board_layout.fabrication_key(board_layout.fabrication_files(main_layout))
    bw, bh = main_layout.design.width * .001, main_layout.design.height * .001
    board_parts = board_layout.board_mesh(
        main_layout, f"{mesh.identity}.main",
        (-0.5 * bw, .012, -0.5 * DEPTH - 0.5 * bh), (1, 0, 0), (0, 0, 1),
    )
    board_parts[0].attributes.update(
        role="circuit-board", pcb_machine=asdict(design), ascii_output_switch=True, fab_revision=rev,
    )
    mesh.parts.extend(board_parts)
    return mesh


# =====================================================================
#  4. TEXT / IMAGE RASTERIZER + TEXT SHADER MACHINE
#     (TWO BUTTONS: TEXT, IMAGE + ROTARY TEXT SHADER SELECTOR)
# =====================================================================
def ascii_rasterizer_board() -> pcb.Machine:
    """PCB design for ``ascii-rasterizer``:
      * Front panel: ``TEXT`` button, ``IMAGE`` button, and rotary ``TEXT SHADER`` selector.
      * Rear: LC-simplex fiber ``glyphs_in``, ``text_in``, ``image_out`` + BNC ``route_text_out``
        and ``route_image_out`` feeding ``ascii-output-switch``."""
    ctrl_pins = (
        pcb.Pin("glyphs_in", "in", TENSORS),
        pcb.Pin("text_in", "in", TENSORS),
        pcb.Pin("btn_text", "state", BIT),
        pcb.Pin("btn_image", "state", BIT),
        pcb.Pin("text_shader", "state", I32),
        pcb.Pin("route_text_out", "out", BIT),
        pcb.Pin("route_image_out", "out", BIT),
        pcb.Pin("shader_glyphs", "out", TENSORS),
        pcb.Pin("shader_select", "out", I32),
    )
    shader_pins = (
        pcb.Pin("glyphs", "in", TENSORS),
        pcb.Pin("shader_select", "in", I32),
        pcb.Pin("image_out", "out", TENSORS),
    )
    ctrl_ic = pcb.Chip(
        "raster_ctrl", "nodus", ctrl_pins,
        source="ascii_inference_rack.rasterizer_controller",
        settings={"xtal": True, "clock": "16 MHz", "shaders": list(SHADER_NAMES)},
    )
    shader_ic = pcb.Chip(
        "text_shader_gpu", "nodus", shader_pins,
        source="nodus.shader.ascii.text_stamp",
        settings={
            "vertex": "turing/src/rendering/ascii_diff/stream.vert",
            "fragments": {name: str(path.name) for name, path in TEXT_SHADERS},
            "cell": [5, 8],
        },
    )
    traces = [
        pcb.Trace("raster_ctrl.shader_glyphs", ("text_shader_gpu.glyphs",)),
        pcb.Trace("raster_ctrl.shader_select", ("text_shader_gpu.shader_select",)),
    ]
    connectors = [
        pcb.Connector("glyphs_in", "raster_ctrl.glyphs_in", kind="lc-simplex"),
        pcb.Connector("text_in", "raster_ctrl.text_in", kind="lc-simplex"),
        pcb.Connector("image_out", "text_shader_gpu.image_out", kind="lc-simplex"),
        pcb.Connector("route_text_out", "raster_ctrl.route_text_out", kind="bnc"),
        pcb.Connector("route_image_out", "raster_ctrl.route_image_out", kind="bnc"),
        pcb.Connector("btn_text", "raster_ctrl.btn_text", kind="panel-control"),
        pcb.Connector("btn_image", "raster_ctrl.btn_image", kind="panel-control"),
        pcb.Connector("text_shader", "raster_ctrl.text_shader", kind="panel-control"),
    ]
    return pcb.Machine(RASTERIZER_IDENTITY, [pcb.Board("main", [ctrl_ic, shader_ic], traces)], connectors, klass="normal")


def ascii_rasterizer_unit(design: pcb.Machine | None = None):
    """Physical 2U rack chassis for ``ascii-rasterizer`` with two lit buttons (``TEXT``, ``IMAGE``)
    and a rotary ``TEXT SHADER`` selector switch."""
    design = design or ascii_rasterizer_board()
    mesh, (_, y), face = rack.rack_chassis(
        design.name, "GLYPH RASTERIZER", "TEXT / IMAGE BUTTONS + TEXT SHADER SELECTOR",
        units=2, depth=DEPTH, rated_w=12,
    )
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.title", "GLYPH RASTERIZER", (-.171, y + .022, face + .001),
        (1, 0, 0), (0, 0, 1), .0055, ink="pad-white",
    ))
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.desc", "TEXT / IMAGE OUTPUT + GLSL TEXT SHADER", (-.171, y + .011, face + .001),
        (1, 0, 0), (0, 0, 1), .0034, ink="pad-white",
    ))

    # Rear LC-simplex fiber ports and BNC route-enable outputs (kept clear of the rear mains end).
    lc_ports = [c for c in design.connectors if c.kind == "lc-simplex"]
    for k, port in enumerate(lc_ports):
        parts = cbin.lc_adapter(
            f"{mesh.identity}.{port.name}", (-.165 + .048 * k, y, -DEPTH),
            (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
        )
        port.part = parts[1].identity
        mesh.parts.extend(parts)
    bnc_ports = [c for c in design.connectors if c.kind == "bnc"]
    jacks = rack.rear_row(
        mesh.identity,
        [(p.name, p.name.upper().replace("_", " "), p.name, "out") for p in bnc_ports],
        y, DEPTH, left=.035, host=mesh,
    )
    for port, jack in zip(bnc_ports, jacks, strict=True):
        port.part = jack.identity
        mesh.parts.append(jack)

    control_ports = {c.name: c for c in design.connectors if c.kind == "panel-control"}

    # Front-panel button 1: TEXT (green lit button)
    t_parts, t_lines = led_parts.lit_button(
        mesh.identity, "btn_text", -.125, y - .014, face, "green",
        {"control_role": "button", "setting": "btn_text", "law_column": "btn_text",
         "control_label": "TEXT", "latched": True},
        {"column": "text_active_lamp", "threshold": 0.5},
    )
    mesh.parts.extend(t_parts)
    mesh.lines.extend(t_lines)
    control_ports["btn_text"].part = t_parts[0].identity
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.btn_text_lbl", "TEXT", (-.135, y - .030, face + .001),
        (1, 0, 0), (0, 0, 1), .0038, ink="pad-white",
    ))

    # Front-panel button 2: IMAGE (amber lit button)
    i_parts, i_lines = led_parts.lit_button(
        mesh.identity, "btn_image", -.055, y - .014, face, "amber",
        {"control_role": "button", "setting": "btn_image", "law_column": "btn_image",
         "control_label": "IMAGE", "latched": True},
        {"column": "image_active_lamp", "threshold": 0.5},
    )
    mesh.parts.extend(i_parts)
    mesh.lines.extend(i_lines)
    control_ports["btn_image"].part = i_parts[0].identity
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.btn_image_lbl", "IMAGE", (-.068, y - .030, face + .001),
        (1, 0, 0), (0, 0, 1), .0038, ink="pad-white",
    ))

    # Front-panel rotary TEXT SHADER selector switch (STREAM_ATLAS / CRT_PHOSPHOR / PAPER_INK)
    sh_parts, sh_lines = lab.knob(
        mesh.identity, "text_shader", .065, y - .014, face,
        {
            "control_role": "text_shader",
            "control_label": "TEXT SHADER",
            "law_column": "text_shader",
            "setting": "text_shader",
            "control_positions": list(SHADER_NAMES),
            "control_sweep_deg": 90.0,
            "control_step": 1.0,
            "control_multiplicative": False,
        },
        angle_deg=0.0,
    )
    mesh.parts.extend(sh_parts)
    mesh.lines.extend(sh_lines)
    control_ports["text_shader"].part = sh_parts[0].identity
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.text_shader_lbl", "TEXT SHADER", (.038, y - .032, face + .001),
        (1, 0, 0), (0, 0, 1), .0036, ink="pad-white",
    ))

    layout = board_from_pcb.lay_out(design, "main")
    rev = board_layout.fabrication_key(board_layout.fabrication_files(layout))
    bw, bh = layout.design.width * .001, layout.design.height * .001
    board_parts = board_layout.board_mesh(
        layout, f"{mesh.identity}.main",
        (-0.5 * bw, .012, -0.5 * DEPTH - 0.5 * bh), (1, 0, 0), (0, 0, 1),
    )
    board_parts[0].attributes.update(
        role="circuit-board", pcb_machine=asdict(design), ascii_rasterizer=True, fab_revision=rev,
    )
    mesh.parts.extend(board_parts)
    return mesh


# =====================================================================
#  5. RACK CONSOLE SHELF (REUSED FROM server_parts.console)
# =====================================================================
def ascii_console_board() -> pcb.Machine:
    """PCB design for ``ascii-console``: fiber text terminal receiver + screen buffer."""
    term_ic = pcb.Chip(
        "terminal", "nodus",
        (pcb.Pin("text_in", "in", TENSORS),),
        source="ascii_inference_rack.console_display",
        settings={"columns": 64, "rows": 24, "effects": True},
    )
    return pcb.Machine(
        CONSOLE_IDENTITY,
        [pcb.Board("main", [term_ic])],
        [pcb.Connector("text_in", "terminal.text_in", kind="lc-simplex")],
        klass="background",
    )


def ascii_console_unit(lines: list[str] | None = None):
    """Physical 6U rack console shelf reused directly from ``server_parts.console``."""
    default_lines = lines or [
        "ASCII INFERENCE RACK  10.40.0.40",
        "HTTP FORM :47891  -> /inbox",
        "NN CARRIER: 4 CARDS INSTALLED",
        "WEIGHTS: SD-SLOT-A   SWITCH: READY",
        "OUTPUT: TEXT + IMAGE (CRT_PHOSPHOR)",
        "> READY _",
    ]
    unit = server_parts.console(name=CONSOLE_IDENTITY, lines=default_lines)
    design = ascii_console_board()
    layout = board_from_pcb.lay_out(design, "main")
    rev = board_layout.fabrication_key(board_layout.fabrication_files(layout))
    # Rear LC-simplex fiber input on the console shelf's rear lip.
    parts = cbin.lc_adapter(
        f"{CONSOLE_IDENTITY}.text_in", (-.120, .060, -.210),
        (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
    )
    design.connectors[0].part = parts[1].identity
    unit.parts.extend(parts)
    bw, bh = layout.design.width * .001, layout.design.height * .001
    board_parts = board_layout.board_mesh(
        layout, f"{CONSOLE_IDENTITY}.main",
        (-0.5 * bw, .042, -.160 - 0.5 * bh), (1, 0, 0), (0, 0, 1),
    )
    board_parts[0].attributes.update(role="circuit-board", pcb_machine=asdict(design), fab_revision=rev)
    unit.parts.extend(board_parts)
    return unit


# =====================================================================
#  COMPLETE FIBER-CABLED BENCH SCHEMATIC & RACKED ASSEMBLY
# =====================================================================
def ascii_inference_pcb_bench(
    *,
    address: str = SERVER_IP,
    http_port: int = DEFAULT_HTTP_PORT,
    inbox: str = "/inbox",
    outbox: str = "/outbox",
) -> pcb.Bench:
    """Verified 6-machine fiber & Sony 9-pin RS-422 DE-9 schematic:
      ``ascii-rest-server`` --fiber--> ``nn-training-carrier`` <--DE-9/fiber--> ``nn-training-scheduler``
      ``nn-training-carrier`` --fiber--> ``ascii-output-switch`` --fiber--> ``ascii-console`` & ``ascii-rasterizer``."""
    import nn_training_scheduler as nts

    server_b = ascii_rest_server_board(address=address, http_port=http_port, inbox=inbox, outbox=outbox)
    carrier_b = nts.automated_nn_carrier_board()
    scheduler_b = nts.nn_training_scheduler_board()
    switch_b = ascii_output_switch_board()
    raster_b = ascii_rasterizer_board()
    console_b = ascii_console_board()
    cables = [
        pcb.Cable(f"{SERVER_IDENTITY}.sample_out", f"{CARRIER_IDENTITY}.sample"),
        pcb.Cable(f"{SERVER_IDENTITY}.meta_out", f"{SWITCH_IDENTITY}.meta_in"),
        pcb.Cable(f"{CARRIER_IDENTITY}.prediction", f"{SWITCH_IDENTITY}.pred_in"),
        pcb.Cable(f"{CARRIER_IDENTITY}.contract_out", f"{nts.SCHEDULER_IDENTITY}.contract_in"),
        pcb.Cable(f"{nts.SCHEDULER_IDENTITY}.automation_out", f"{CARRIER_IDENTITY}.automation"),
        pcb.Cable(f"{SWITCH_IDENTITY}.console_text_out", f"{CONSOLE_IDENTITY}.text_in"),
        pcb.Cable(f"{SWITCH_IDENTITY}.raster_glyphs_out", f"{RASTERIZER_IDENTITY}.glyphs_in"),
        pcb.Cable(f"{SWITCH_IDENTITY}.raster_text_out", f"{RASTERIZER_IDENTITY}.text_in"),
        pcb.Cable(f"{RASTERIZER_IDENTITY}.route_text_out", f"{SWITCH_IDENTITY}.route_text_in"),
        pcb.Cable(f"{RASTERIZER_IDENTITY}.route_image_out", f"{SWITCH_IDENTITY}.route_image_in"),
    ]
    return pcb.Bench([server_b, carrier_b, scheduler_b, switch_b, raster_b, console_b], cables)


def ascii_inference_rack(
    *,
    nn_design: pcb.Machine | None = None,
    nn_layouts: dict | None = None,
    nn_workpieces: dict | None = None,
    power_drop=None,
):
    """Complete 22U open rack topped by the standard IBM 8228 MAU (`mau=True`) mounting all 6 units:
      * 7U Automated NN Carrier (4 fabricated cards + Weights SD Drive + UPS-style LCD channel scrub + HOT TRAIN + DE-9 servos)
      * 2U DE-9 Training Scheduler (PCM WAV / Finite / Parameter-contract adaptive LR/clip/accum controller)
      * 2U Text Output Switch (seated ``effect_header`` + open ``regex_filter`` expansion-20 bays)
      * 2U Glyph Rasterizer (TEXT/IMAGE lit buttons + rotary TEXT SHADER selector)
      * 1U Configurable REST & Native HTTP Upload Form Server (``nodus.http.upload_page``)
      * 6U Rack Console Shelf (``server_parts.console``)"""
    import nn_training_scheduler as nts

    rows = [
        [(CARRIER_IDENTITY, nts.automated_nn_carrier_unit(nn_design, nn_layouts, nn_workpieces))],
        [(nts.SCHEDULER_IDENTITY, nts.nn_training_scheduler_unit())],
        [(SWITCH_IDENTITY, ascii_output_switch_unit())],
        [(RASTERIZER_IDENTITY, ascii_rasterizer_unit())],
        [(SERVER_IDENTITY, ascii_rest_server_unit())],
        [(CONSOLE_IDENTITY, ascii_console_unit())],
    ]
    return crt_bench.racked_bench(
        RACK_IDENTITY,
        "ASCII Inference Rack",
        "REST/HTTP upload server -> automated NN carrier (weights LCD, HOT TRAIN, specificity loss, DE-9 scheduler) -> output switch -> console & text-shader rasterizer.",
        22,
        rows,
        [],
        rack_style="open",
        keep_order=True,
        mau=True,
        binder=False,
        remote_wall=True,
        power_drop=power_drop,
    )


def export_ascii_inference_rack_canvas(
    output_canvas: str | Path,
    *,
    http_port: int = DEFAULT_HTTP_PORT,
    inbox_dir: str | Path | None = None,
    nn_product_dir: str | Path | None = None,
) -> Path:
    """Build a genuine mountable Nodus ``.canvas`` + ``.canvas.modules`` via ``nodus_headless.dll``
    for ``map_mount_canvas "ASCII Inference Rack" <canvas>``.

    Mounts:
      * ``ascii-rest-server/http_upload_form``: real native C++ ``nodus.http.upload_page`` row
        configured with ``http_port`` and ``inbox_dir`` (empty-input clocked every tick).
      * ``nn-training-carrier/table``: real ``nodus.table-class.v1`` table initialized from the
        burned ``learning_rack.burn_nn_chip`` product (if present) + specificity loss card contract.
      * ``nn-training-scheduler/state``: real ``nodus.table-class.v1`` table holding DE-9 scheduler state.
      * ``ascii-output-switch/state``: real ``nodus.table-class.v1`` table holding switch & rasterizer state.
    """
    import ctypes as c

    out_path = Path(output_canvas).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    inbox = Path(inbox_dir).resolve() if inbox_dir is not None else (out_path.parent / "inbox")
    inbox.mkdir(parents=True, exist_ok=True)

    dll = find_http_upload_dll()
    if dll is None or not dll.is_file():
        raise FileNotFoundError("Compiled nodus.http.upload_page DLL not found in nodus/module_library/bin")

    release_dir = _REPO_ROOT / "studio-game" / "build-next" / "Release"
    headless_dll = release_dir / "nodus_headless.dll"
    if not headless_dll.is_file():
        raise FileNotFoundError(f"nodus_headless.dll not found at {headless_dll}")

    # Always invoke a pure-stdlib child Python process (zero pygame/PIL/turing imports) so
    # Windows never raises SEH 0xc0000139 / WinError 127 against an already-loaded SDL2/tensor DLL.
    import subprocess

    raw_state_hex = encode_http_upload_row_state(int(http_port), inbox)
    default_prod = Path("F:/scratch/ascii-native-nn/fabricated-nn-machine/nodus-products")
    prod_root = Path(nn_product_dir) if nn_product_dir is not None else default_prod
    class_files = sorted(prod_root.rglob("*.table-class.txt")) if prod_root.is_dir() else []
    nn_class_file = str(class_files[0]) if class_files else ""
    mt_files = sorted(class_files[0].parent.glob("*.machine-table.txt")) if class_files else []
    nn_mt_file = str(mt_files[0]) if mt_files else ""

    child_code = r"""
import ctypes as c, os, pathlib, sys
release_dir, headless_dll, http_dll, out_path, raw_hex, nn_cls, nn_mt = sys.argv[1:8]
if hasattr(os, "add_dll_directory"):
    os.add_dll_directory(release_dir)
os.environ["PATH"] = release_dir + ";" + os.environ.get("PATH", "")
lib = c.CDLL(headless_dll)
class Desc(c.Structure):
    _fields_ = [("x", c.c_int32), ("y", c.c_int32), ("w", c.c_int32), ("h", c.c_int32), ("label", c.c_char * 64)]
lib.nodus_headless_create.restype = c.c_void_p
lib.nodus_headless_destroy.argtypes = [c.c_void_p]
lib.nodus_headless_load_row_library.argtypes = [c.c_char_p, c.c_char_p, c.c_int32]
lib.nodus_headless_load_row_library.restype = c.c_int32
lib.nodus_headless_add_module.argtypes = [c.c_void_p, c.POINTER(Desc)]
lib.nodus_headless_add_module.restype = c.c_int32
lib.nodus_headless_bind_plugin_tool.argtypes = [c.c_void_p, c.c_int32, c.c_char_p]
lib.nodus_headless_bind_plugin_tool.restype = c.c_int32
lib.nodus_headless_set_row_state.argtypes = [c.c_void_p, c.c_int32, c.c_int32, c.c_char_p, c.c_size_t]
lib.nodus_headless_set_row_state.restype = c.c_int32
lib.nodus_headless_set_module_empty_input.argtypes = [c.c_void_p, c.c_int32, c.c_int32]
lib.nodus_headless_set_module_empty_input.restype = c.c_int32
lib.nodus_headless_set_module_class.argtypes = [c.c_void_p, c.c_int32, c.c_char_p]
lib.nodus_headless_set_module_class.restype = c.c_int32
lib.nodus_headless_module_object_field.argtypes = [c.c_void_p, c.c_int32, c.c_char_p, c.POINTER(c.c_uint64), c.POINTER(c.c_char_p)]
lib.nodus_headless_module_object_field.restype = c.c_void_p
lib.nodus_headless_save_file.argtypes = [c.c_void_p, c.c_char_p]
lib.nodus_headless_save_file.restype = c.c_int32
buf = c.create_string_buffer(256)
assert lib.nodus_headless_load_row_library(http_dll.encode(), buf, len(buf)), "load_row_library failed"
tid = buf.value or b"nodus.http.upload_page"
g = lib.nodus_headless_create()
assert g, "create failed"
try:
    def add(x, y, lbl):
        d = Desc(x=x, y=y, w=420, h=632, label=lbl.encode()[:63])
        i = int(lib.nodus_headless_add_module(g, c.byref(d)))
        assert i >= 0
        return i
    def set_f64(m, k, vals):
        cnt, kind = c.c_uint64(0), c.c_char_p()
        ptr = lib.nodus_headless_module_object_field(g, m, k.encode(), c.byref(cnt), c.byref(kind))
        if ptr and kind.value == b"float64" and int(cnt.value) >= len(vals):
            arr = (c.c_double * len(vals)).from_address(ptr)
            for idx, v in enumerate(vals): arr[idx] = float(v)
    def set_i64(m, k, vals):
        cnt, kind = c.c_uint64(0), c.c_char_p()
        ptr = lib.nodus_headless_module_object_field(g, m, k.encode(), c.byref(cnt), c.byref(kind))
        if ptr and kind.value == b"int64" and int(cnt.value) >= len(vals):
            arr = (c.c_int64 * len(vals)).from_address(ptr)
            for idx, v in enumerate(vals): arr[idx] = int(v)
    m0 = add(40, 40, "ascii-rest-server/http_upload_form")
    assert lib.nodus_headless_bind_plugin_tool(g, m0, tid) >= 0
    raw = bytes.fromhex(raw_hex)
    assert lib.nodus_headless_set_row_state(g, m0, 0, raw, len(raw))
    lib.nodus_headless_set_module_empty_input(g, m0, 1)
    m1 = add(500, 40, "nn-training-carrier/table")
    if nn_cls and pathlib.Path(nn_cls).is_file():
        cls = pathlib.Path(nn_cls).read_text(encoding="utf-8").replace("\r\n", "\n")
        assert lib.nodus_headless_set_module_class(g, m1, cls.encode())
        if nn_mt and pathlib.Path(nn_mt).is_file():
            for line in pathlib.Path(nn_mt).read_text(encoding="utf-8").splitlines():
                ps = line.split()
                if len(ps) >= 3 and ps[0] in ("value", "values"):
                    set_f64(m1, ps[1], [float(v) for v in ps[2:]])
    else:
        cls = "nodus.table-class.v1\nclass AsciiNNCarrierState\nfield learning float64 1\nfield learning_rate float64 1\nfield weights_channel int64 1\nfield train_enable int64 1\n"
        assert lib.nodus_headless_set_module_class(g, m1, cls.encode())
        set_f64(m1, "learning_rate", [0.015]); set_i64(m1, "weights_channel", [1])
    m2 = add(960, 40, "nn-training-scheduler/state")
    scls = "nodus.table-class.v1\nclass TrainingSchedulerState\nfield step int64 1\nfield mode int64 1\nfield running int64 1\nfield learning_rate float64 1\nfield beta1 float64 1\nfield beta2 float64 1\nfield epsilon float64 1\nfield clipping float64 1\nfield accumulation int64 1\nfield weights_channel int64 1\nfield train_enable int64 1\nfield pcm_gain float64 1\nfield total_weights int64 1\n"
    assert lib.nodus_headless_set_module_class(g, m2, scls.encode())
    set_f64(m2, "learning_rate", [0.015]); set_f64(m2, "beta1", [0.9]); set_f64(m2, "beta2", [0.999]); set_f64(m2, "epsilon", [1e-8]); set_f64(m2, "clipping", [1.0]); set_i64(m2, "accumulation", [1]); set_i64(m2, "weights_channel", [1]); set_f64(m2, "pcm_gain", [1.0]); set_i64(m2, "total_weights", [1648])
    m3 = add(1420, 40, "ascii-output-switch/state")
    wcls = "nodus.table-class.v1\nclass AsciiOutputSwitchState\nfield header_locale int64 1\nfield route_text int64 1\nfield route_image int64 1\nfield text_shader int64 1\nfield effect_header_installed int64 1\nfield regex_filter_installed int64 1\n"
    assert lib.nodus_headless_set_module_class(g, m3, wcls.encode())
    set_i64(m3, "header_locale", [1]); set_i64(m3, "route_text", [1]); set_i64(m3, "route_image", [1]); set_i64(m3, "text_shader", [1]); set_i64(m3, "effect_header_installed", [1]); set_i64(m3, "regex_filter_installed", [0])
    assert lib.nodus_headless_save_file(g, out_path.encode()), "save_file failed"
finally:
    lib.nodus_headless_destroy(g)
"""
    env = os.environ.copy()
    env["PATH"] = f"{release_dir};{env.get('PATH', '')}"
    subprocess.run(
        [sys.executable, "-c", child_code, str(release_dir), str(headless_dll), str(dll),
         str(out_path), raw_state_hex, nn_class_file, nn_mt_file],
        check=True, env=env,
    )
    return out_path

    class GP_CanvasModuleDesc(c.Structure):
        _fields_ = [
            ("x", c.c_int32),
            ("y", c.c_int32),
            ("w", c.c_int32),
            ("h", c.c_int32),
            ("label", c.c_char * 64),
        ]

    lib.nodus_headless_create.restype = c.c_void_p
    lib.nodus_headless_destroy.argtypes = [c.c_void_p]
    lib.nodus_headless_load_row_library.argtypes = [c.c_char_p, c.c_char_p, c.c_int32]
    lib.nodus_headless_load_row_library.restype = c.c_int32
    lib.nodus_headless_add_module.argtypes = [c.c_void_p, c.POINTER(GP_CanvasModuleDesc)]
    lib.nodus_headless_add_module.restype = c.c_int32
    lib.nodus_headless_bind_plugin_tool.argtypes = [c.c_void_p, c.c_int32, c.c_char_p]
    lib.nodus_headless_bind_plugin_tool.restype = c.c_int32
    lib.nodus_headless_set_row_state.argtypes = [c.c_void_p, c.c_int32, c.c_int32, c.c_char_p, c.c_size_t]
    lib.nodus_headless_set_row_state.restype = c.c_int32
    lib.nodus_headless_set_module_empty_input.argtypes = [c.c_void_p, c.c_int32, c.c_int32]
    lib.nodus_headless_set_module_empty_input.restype = c.c_int32
    lib.nodus_headless_set_module_class.argtypes = [c.c_void_p, c.c_int32, c.c_char_p]
    lib.nodus_headless_set_module_class.restype = c.c_int32
    lib.nodus_headless_module_object_field.argtypes = [
        c.c_void_p, c.c_int32, c.c_char_p, c.POINTER(c.c_uint64), c.POINTER(c.c_char_p),
    ]
    lib.nodus_headless_module_object_field.restype = c.c_void_p
    lib.nodus_headless_save_file.argtypes = [c.c_void_p, c.c_char_p]
    lib.nodus_headless_save_file.restype = c.c_int32

    tool_buf = c.create_string_buffer(256)
    if not lib.nodus_headless_load_row_library(str(dll).encode("utf-8"), tool_buf, len(tool_buf)):
        raise RuntimeError(f"nodus_headless_load_row_library failed for {dll}")
    http_tool_id = tool_buf.value or NATIVE_HTTP_ROW_ID.encode("utf-8")

    graph = lib.nodus_headless_create()
    if not graph:
        raise RuntimeError("nodus_headless_create failed")
    try:
        def _add(x: int, y: int, label: str) -> int:
            desc = GP_CanvasModuleDesc(x=x, y=y, w=420, h=632, label=label.encode("utf-8")[:63])
            idx = int(lib.nodus_headless_add_module(graph, c.byref(desc)))
            if idx < 0:
                raise RuntimeError(f"nodus_headless_add_module failed for {label}")
            return idx

        def _set_f64(mod: int, field_name: str, values: list[float]) -> None:
            cnt = c.c_uint64(0)
            kind = c.c_char_p()
            ptr = lib.nodus_headless_module_object_field(graph, mod, field_name.encode("utf-8"), c.byref(cnt), c.byref(kind))
            if ptr and kind.value == b"float64" and int(cnt.value) >= len(values):
                buf = (c.c_double * len(values)).from_address(ptr)
                for i, v in enumerate(values):
                    buf[i] = float(v)

        def _set_i64(mod: int, field_name: str, values: list[int]) -> None:
            cnt = c.c_uint64(0)
            kind = c.c_char_p()
            ptr = lib.nodus_headless_module_object_field(graph, mod, field_name.encode("utf-8"), c.byref(cnt), c.byref(kind))
            if ptr and kind.value == b"int64" and int(cnt.value) >= len(values):
                buf = (c.c_int64 * len(values)).from_address(ptr)
                for i, v in enumerate(values):
                    buf[i] = int(v)

        # 1. Native C++ HTTP upload form row inside ascii-rest-server
        mod_http = _add(40, 40, "ascii-rest-server/http_upload_form")
        if lib.nodus_headless_bind_plugin_tool(graph, mod_http, http_tool_id) < 0:
            raise RuntimeError(f"nodus_headless_bind_plugin_tool failed for {http_tool_id!r}")
        raw_state = bytes.fromhex(encode_http_upload_row_state(int(http_port), inbox))
        if not lib.nodus_headless_set_row_state(graph, mod_http, 0, raw_state, len(raw_state)):
            raise RuntimeError("nodus_headless_set_row_state failed for http_upload_form")
        lib.nodus_headless_set_module_empty_input(graph, mod_http, 1)

        # 2. Burned NN carrier table (table-class.v1 + burned parameter values)
        mod_nn = _add(500, 40, "nn-training-carrier/table")
        default_prod = Path("F:/scratch/ascii-native-nn/fabricated-nn-machine/nodus-products")
        prod_root = Path(nn_product_dir) if nn_product_dir is not None else default_prod
        class_files = sorted(prod_root.rglob("*.table-class.txt")) if prod_root.is_dir() else []
        if class_files:
            cls_text = class_files[0].read_text(encoding="utf-8").replace("\r\n", "\n")
            if not lib.nodus_headless_set_module_class(graph, mod_nn, cls_text.encode("utf-8")):
                raise RuntimeError(f"nodus_headless_set_module_class failed for {class_files[0]}")
            mt_files = sorted(class_files[0].parent.glob("*.machine-table.txt"))
            if mt_files:
                for line in mt_files[0].read_text(encoding="utf-8").splitlines():
                    parts = line.split()
                    if len(parts) >= 3 and parts[0] in ("value", "values"):
                        _set_f64(mod_nn, parts[1], [float(v) for v in parts[2:]])
        else:
            fallback_nn_class = (
                "nodus.table-class.v1\nclass AsciiNNCarrierState\n"
                "field learning float64 1\nfield learning_rate float64 1\n"
                "field weights_channel int64 1\nfield train_enable int64 1\n"
            )
            lib.nodus_headless_set_module_class(graph, mod_nn, fallback_nn_class.encode("utf-8"))
            _set_f64(mod_nn, "learning_rate", [0.015])
            _set_i64(mod_nn, "weights_channel", [1])

        # 3. DE-9 Training Scheduler state table
        mod_sched = _add(960, 40, "nn-training-scheduler/state")
        sched_class = (
            "nodus.table-class.v1\nclass TrainingSchedulerState\n"
            "field step int64 1\nfield mode int64 1\nfield running int64 1\n"
            "field learning_rate float64 1\nfield beta1 float64 1\nfield beta2 float64 1\n"
            "field epsilon float64 1\nfield clipping float64 1\nfield accumulation int64 1\n"
            "field weights_channel int64 1\nfield train_enable int64 1\n"
            "field pcm_gain float64 1\nfield total_weights int64 1\n"
        )
        if not lib.nodus_headless_set_module_class(graph, mod_sched, sched_class.encode("utf-8")):
            raise RuntimeError("nodus_headless_set_module_class failed for TrainingSchedulerState")
        _set_i64(mod_sched, "step", [0])
        _set_i64(mod_sched, "mode", [0])
        _set_i64(mod_sched, "running", [0])
        _set_f64(mod_sched, "learning_rate", [0.015])
        _set_f64(mod_sched, "beta1", [0.9])
        _set_f64(mod_sched, "beta2", [0.999])
        _set_f64(mod_sched, "epsilon", [1e-8])
        _set_f64(mod_sched, "clipping", [1.0])
        _set_i64(mod_sched, "accumulation", [1])
        _set_i64(mod_sched, "weights_channel", [1])
        _set_i64(mod_sched, "train_enable", [0])
        _set_f64(mod_sched, "pcm_gain", [1.0])
        _set_i64(mod_sched, "total_weights", [1648])

        # 4. Output Switch + Rasterizer state table
        mod_sw = _add(1420, 40, "ascii-output-switch/state")
        sw_class = (
            "nodus.table-class.v1\nclass AsciiOutputSwitchState\n"
            "field header_locale int64 1\nfield route_text int64 1\nfield route_image int64 1\n"
            "field text_shader int64 1\nfield effect_header_installed int64 1\nfield regex_filter_installed int64 1\n"
        )
        if not lib.nodus_headless_set_module_class(graph, mod_sw, sw_class.encode("utf-8")):
            raise RuntimeError("nodus_headless_set_module_class failed for AsciiOutputSwitchState")
        _set_i64(mod_sw, "header_locale", [1])          # ANSI-P31
        _set_i64(mod_sw, "route_text", [1])
        _set_i64(mod_sw, "route_image", [1])
        _set_i64(mod_sw, "text_shader", [1])            # CRT_PHOSPHOR
        _set_i64(mod_sw, "effect_header_installed", [1])
        _set_i64(mod_sw, "regex_filter_installed", [0])

        if not lib.nodus_headless_save_file(graph, str(out_path).encode("utf-8")):
            raise RuntimeError(f"nodus_headless_save_file failed for {out_path}")
    finally:
        lib.nodus_headless_destroy(graph)
    return out_path


# =====================================================================
#  FABRICATE ALL RACK BOARDS THROUGH THE REAL HOUSE FABRICATOR
# =====================================================================
def fabricate_rack_support_boards(output_dir: str | Path) -> dict:
    """Fabricate the support boards of the inference rack (Server main, Training Scheduler main,
    Output Switch main + ``effect_header`` expansion-20 card, Rasterizer main, Console main,
    Weights SD card, and SD Reader) through the real House Fabricator (``Server`` + ``FabBus``)."""
    for extra in (_REPO_ROOT / "turing" / "examples", _REPO_ROOT / "turing" / "examples" / "meowdoku"):
        if extra.is_dir() and str(extra) not in sys.path:
            sys.path.insert(0, str(extra))

    import network
    import nn_training_scheduler as nts
    from fab_process import FabBus, workpiece_mesh
    from fabricator import fabricator_rack
    from machine_obj import part_obj
    from server_os import Server
    from studio_parts import studio_part

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({
        name: {"nodes": [node for node in nodes if node["identity"].startswith(name + "/")]}
        for name, _, _ in network.FABRICATOR
    })

    switch_design = ascii_output_switch_board()
    board_specs = [
        ("ascii-rest-server.main", board_from_pcb.lay_out(ascii_rest_server_board(), "main")),
        ("nn-training-scheduler.main", board_from_pcb.lay_out(nts.nn_training_scheduler_board(), "main")),
        ("ascii-output-switch.main", board_from_pcb.lay_out(switch_design, "main")),
        ("ascii-output-switch.effect_header", board_from_pcb.lay_out(switch_design, "effect_header")),
        ("ascii-rasterizer.main", board_from_pcb.lay_out(ascii_rasterizer_board(), "main")),
        ("ascii-console.main", board_from_pcb.lay_out(ascii_console_board(), "main")),
        ("weights-sd-card", weights_sd_layout()),
        ("weights-sd-reader", twb.media_reader_layout(False)),
    ]

    receipts = {}
    for label, layout in board_specs:
        # Fresh Fabricator shift per board lot (each lot checks stock cleanly via Server.fabricate).
        bus = FabBus()
        server = Server(manifests, bus)
        expected_key = board_layout.fabrication_key(board_layout.fabrication_files(layout))
        expected_parts = {part.ref for part in layout.design.components if part.requires_placement}
        order, stock = server.fabricate(layout)
        if stock:
            raise RuntimeError(f"{label}: Fabricator stock shortfall: {stock}")
        for _ in range(1200):
            server.tick(15.)
            if order.state in ("done", "failed"):
                break
        if order.state != "done" or len(bus.finished_outputs) != 1:
            raise RuntimeError(f"{label}: Fabricator ended in {order.state} (log={order.log})")
        num = next(iter(bus.finished_outputs))
        got = []

        def _accept(board):
            if board.fabrication_key != expected_key or set(board.soldered) != expected_parts:
                return False
            got.append(board)
            return True

        if not bus.collect_output(num, _accept):
            raise RuntimeError(f"{label}: collected board failed key/soldered verification")
        board = got[0]
        board_dir = out / "boards" / label
        board_layout.write(layout, board_dir)
        parts = workpiece_mesh(layout, board, label, (0, 0, 0), (1, 0, 0), (0, 1, 0))
        mesh = studio_part(label, Machine(label, label, parts=parts))
        obj, mtl = part_obj(mesh)
        (board_dir / f"{label}.obj").write_text(obj, encoding="utf-8")
        (board_dir / f"{label}.mtl").write_text(mtl, encoding="utf-8")
        receipts[label] = {
            "job_id": order.id,
            "state": order.state,
            "where": board.where,
            "fabrication_key": board.fabrication_key,
            "width_mm": layout.design.width,
            "height_mm": layout.design.height,
            "soldered": sorted(board.soldered),
            "holes": len(board.holes),
            "vias": len(board.riveted),
        }

    summary = {
        "schema": "machine-sim.ascii-inference-rack-fabrication.v1",
        "rack": RACK_IDENTITY,
        "interconnect": "lc-simplex-fiber + ibm-8228-mau",
        "http_upload_row": NATIVE_HTTP_ROW_ID,
        "http_upload_dll": str(find_http_upload_dll() or ""),
        "boards": receipts,
    }
    (out / "rack-fabrication-receipt.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


# =====================================================================
#  6. OPENGL 4.3 TEXT SHADER RUNNER (STREAM_ATLAS / CRT_PHOSPHOR / PAPER_INK)
# =====================================================================
def render_glyphs_with_text_shader(
    glyph_ids_rgb: np.ndarray,
    atlas: np.ndarray,
    *,
    shader_name: str = "STREAM_ATLAS",
    rows: int,
    cols: int,
    cell_w: int = 5,
    cell_h: int = 8,
) -> np.ndarray:
    """Execute the selected GLSL 4.30 text shader (same ABI as Turing's ``stream_atlas.frag``)."""
    import ctypes as c
    from OpenGL import GL
    from src.common.tensors.accelerator_backends.gl_context import require_gl_context

    if shader_name not in SHADER_PATHS:
        raise ValueError(f"unknown text shader {shader_name!r}; expected one of {SHADER_NAMES}")
    frag_path = SHADER_PATHS[shader_name]

    require_gl_context()
    vert_src = atnn.STREAM_VERT_PATH.read_text(encoding="utf-8")
    frag_src = frag_path.read_text(encoding="utf-8")

    def _compile(stage, src):
        sh = GL.glCreateShader(stage)
        GL.glShaderSource(sh, src)
        GL.glCompileShader(sh)
        if not GL.glGetShaderiv(sh, GL.GL_COMPILE_STATUS):
            raise RuntimeError(f"{shader_name}: {GL.glGetShaderInfoLog(sh).decode()}")
        return sh

    vs = _compile(GL.GL_VERTEX_SHADER, vert_src)
    fs = _compile(GL.GL_FRAGMENT_SHADER, frag_src)
    prog = GL.glCreateProgram()
    GL.glAttachShader(prog, vs)
    GL.glAttachShader(prog, fs)
    GL.glLinkProgram(prog)
    if not GL.glGetProgramiv(prog, GL.GL_LINK_STATUS):
        raise RuntimeError(f"{shader_name}: {GL.glGetProgramInfoLog(prog).decode()}")
    GL.glDeleteShader(vs)
    GL.glDeleteShader(fs)

    out_w, out_h = int(cols * cell_w), int(rows * cell_h)
    ids = np.ascontiguousarray(glyph_ids_rgb, dtype=np.uint32).reshape(rows, cols * 3)
    atlas_2d = np.ascontiguousarray(atlas.reshape(len(atlas), cell_w * cell_h), dtype=np.uint8)

    fbo = int(GL.glGenFramebuffers(1))
    vao = int(GL.glGenVertexArrays(1))
    color_tex, idx_tex, atlas_tex = [int(t) for t in GL.glGenTextures(3)]
    try:
        GL.glBindTexture(GL.GL_TEXTURE_2D, color_tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, out_w, out_h, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, None)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)

        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_TEXTURE_2D, color_tex, 0)

        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, idx_tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R32UI, cols * 3, rows, 0, GL.GL_RED_INTEGER, GL.GL_UNSIGNED_INT, ids)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)

        GL.glActiveTexture(GL.GL_TEXTURE1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, atlas_tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R8, cell_w * cell_h, len(atlas), 0, GL.GL_RED, GL.GL_UNSIGNED_BYTE, atlas_2d)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)

        GL.glViewport(0, 0, out_w, out_h)
        GL.glUseProgram(prog)
        GL.glUniform1i(GL.glGetUniformLocation(prog, "glyphIndices"), 0)
        GL.glUniform1i(GL.glGetUniformLocation(prog, "atlas"), 1)
        GL.glUniform2i(GL.glGetUniformLocation(prog, "cell"), int(cell_w), int(cell_h))
        GL.glBindVertexArray(vao)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        GL.glFinish()

        raw = GL.glReadPixels(0, 0, out_w, out_h, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
        rgba = np.frombuffer(raw, dtype=np.uint8).reshape(out_h, out_w, 4).copy()
        return rgba[:, :, :3]
    finally:
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, 0)
        GL.glDeleteFramebuffers(1, (c.c_uint * 1)(fbo))
        GL.glDeleteVertexArrays(1, (c.c_uint * 1)(vao))
        GL.glDeleteTextures(3, (c.c_uint * 3)(color_tex, idx_tex, atlas_tex))
        GL.glDeleteProgram(prog)


# =====================================================================
#  7. WEIGHTS DRIVE STORAGE & FRONT-PANEL-CONTROLLED RACK RUNTIME
# =====================================================================
def save_weights_sd_card(path: str | Path, state: dict[str, np.ndarray], *, ramp: str, label: str) -> Path:
    """Write a trained NN weight bank onto a removable Weights SD Card ``.npz`` file."""
    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    arrays = {f"w__{k}": np.ascontiguousarray(v, dtype=np.float64) for k, v in state.items()}
    arrays["meta__ramp"] = np.array(ramp)
    arrays["meta__label"] = np.array(label)
    np.savez(dst, **arrays)
    return dst


def load_weights_sd_card(path: str | Path) -> dict:
    """Read a Weights SD Card ``.npz`` bank."""
    with np.load(Path(path), allow_pickle=False) as data:
        weights = {k.removeprefix("w__"): np.array(data[k], dtype=np.float64, copy=True)
                   for k in data.files if k.startswith("w__")}
        ramp = str(data["meta__ramp"].item()) if "meta__ramp" in data.files else ""
        label = str(data["meta__label"].item()) if "meta__label" in data.files else Path(path).stem
    return {"weights": weights, "ramp": ramp, "label": label}


def format_console_effect_header(
    lines: list[str],
    *,
    profile: str = "ANSI-P31",
    source_name: str,
    weights_slot: str,
    shader_name: str,
    locale: str = "en-US",
) -> bytes:
    """Default ``console-effect-header`` expansion-20 card: frames the UTF-8 byte stream
    with a localized console effect header."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = "\n".join(lines)
    if profile == "PLAIN":
        header = f"# [{locale}] {source_name} | weights={weights_slot} | shader={shader_name} | {stamp}\n"
        return (header + body + "\n").encode("utf-8")
    if profile == "BOX-UTF8":
        w = max((len(l) for l in lines), default=40)
        title = f" {source_name} [{weights_slot} | {locale}] "
        top = "+" + title.center(w, "-")[:w] + "+"
        bot = "+" + ("-" * w) + "+"
        framed = "\n".join([top, *(f"|{l.ljust(w)}|" for l in lines), bot]) + "\n"
        return framed.encode("utf-8")
    # ANSI-P31 default localized phosphor console effect header
    esc_green = "\x1b[38;5;82m"
    esc_hdr = "\x1b[1;38;5;120m"
    esc_reset = "\x1b[0m"
    header = (
        f"{esc_hdr}[CONSOLE-FX:{profile} locale={locale} src={source_name} "
        f"weights={weights_slot} utc={stamp}]{esc_reset}\n"
    )
    return (header + esc_green + body + esc_reset + "\n").encode("utf-8")


class AsciiInferenceRackRuntime:
    """Executes the wired 5-machine fiber rack strictly across its declared REST manifest,
    rotary selector switches, push buttons, Weights SD Drive, native LLVM NN card,
    future-proof Output Switch, and OpenGL 4.3 Text Shaders."""

    def __init__(
        self,
        training_chip,
        *,
        ramp: str,
        atlas: np.ndarray,
        inbox_dir: str | Path,
        outbox_dir: str | Path,
        weights_drive_dir: str | Path,
        columns: int = 60,
        http_port: int = DEFAULT_HTTP_PORT,
    ):
        self.bench = ascii_inference_pcb_bench(
            http_port=http_port,
            inbox=Path(inbox_dir).as_posix(),
            outbox=Path(outbox_dir).as_posix(),
        )
        self.plan = pcb.plan(self.bench)
        self.router = rest_chip.Router([
            {
                "rest": 1,
                "machine": SERVER_IDENTITY,
                "address": SERVER_IP,
                "port": "eth0",
                "endpoints": [
                    *SERVER_REST_SERVICES,
                    {"method": "GET", "path": "/state", "type": "record", "from": "state"},
                ],
            }
        ])
        self.training_chip = training_chip
        self.ramp = str(ramp)
        self.atlas = np.asarray(atlas, dtype=np.uint8)
        self.inbox_dir = Path(inbox_dir)
        self.outbox_dir = Path(outbox_dir)
        self.weights_drive_dir = Path(weights_drive_dir)
        self.inbox_dir.mkdir(parents=True, exist_ok=True)
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        self.weights_drive_dir.mkdir(parents=True, exist_ok=True)

        self.http_port = int(http_port)
        self.columns = int(columns)
        self.cell_w, self.cell_h = 5, 8
        self.batch_size = int(training_chip.forward.output.shape[0])
        self.glyph_count = int(training_chip.forward.output.shape[1])
        self.pixels = self.cell_w * self.cell_h

        # Front-panel controls (live servoed targets addressable over Sony 9-pin RS-422 DE-9!)
        self.weights_channel = WEIGHTS_CHANNEL_INTERNAL   # 00..99 on LCD number plate scrub wheel
        self.train_enable = False                         # hot-adjustable TRAIN / INFER toggle
        self.learning_rate = float(training_chip.optimizer.learning_rate)
        self.beta1 = float(training_chip.optimizer.beta1)
        self.beta2 = float(training_chip.optimizer.beta2)
        self.epsilon = float(training_chip.optimizer.epsilon)
        self.clipping = float(training_chip.optimizer.clipping) if training_chip.optimizer.clipping is not None else 1.0
        self.clip_enable = training_chip.optimizer.clipping is not None
        self.accumulation = int(training_chip.optimizer.accumulation)
        self.btn_text = True                              # TEXT button on Rasterizer
        self.btn_image = True                             # IMAGE button on Rasterizer
        self.shader_throw = 1                             # index into SHADER_NAMES (default CRT_PHOSPHOR)
        self.header_profile = "ANSI-P31"
        self.regex_card = None                            # unseated by default; future regex chip plugs in here
        self.automation_frames = 0

        # NN carrier internal/channel weight banks + per-channel Adam state for hot-adjustable training
        default_case = training_chip.forward.examples[0]
        self.param_names = tuple(p.name for p in training_chip.forward.network.ports if p.parameter)
        self.static_names = tuple(
            p.name for p in training_chip.forward.network.ports if not p.parameter and p.name != "patches"
        )
        self.static_inputs = {
            name: np.ascontiguousarray(default_case[name], dtype=np.float64).copy()
            for name in self.static_names
        }
        self.internal_weights = {
            name: np.ascontiguousarray(default_case[name], dtype=np.float64).copy()
            for name in self.param_names
        }
        self.channel_weights: dict[int, dict[str, np.ndarray]] = {
            WEIGHTS_CHANNEL_INTERNAL: {k: v.copy() for k, v in self.internal_weights.items()},
            WEIGHTS_CHANNEL_LIVE: {k: v.copy() for k, v in self.internal_weights.items()},
        }
        self.channel_opt_state: dict[int, dict[str, np.ndarray]] = {}
        self.sd_channels: dict[int, Path] = {}
        self.fiber_packets = {f"{f.writer}->{f.reader}": 0 for f in self.plan.fifos}
        self.console_history: list[bytes] = []

    @property
    def weights_lcd_text(self) -> str:
        return f"{self.weights_channel:02d}"

    def _fiber(self, writer: str, reader: str, payload):
        key = f"{writer}->{reader}"
        if key not in self.fiber_packets:
            raise KeyError(f"undeclared rack cable {key!r}")
        self.fiber_packets[key] += 1
        return payload

    # ---- REST control surface (routed through real rest_chip.Router) ----
    def rest(self, method: str, path: str, value=None):
        machine, pin, coerced = self.router.route(SERVER_IP, method, path, value)
        assert machine == SERVER_IDENTITY
        if pin == "state":
            return {
                "inbox": str(self.inbox_dir),
                "outbox": str(self.outbox_dir),
                "http_port": self.http_port,
                "columns": self.columns,
                "weights_channel": self.weights_channel,
                "weights_lcd": self.weights_lcd_text,
                "train_enable": self.train_enable,
                "btn_text": self.btn_text,
                "btn_image": self.btn_image,
                "text_shader": SHADER_NAMES[self.shader_throw],
                "header_profile": self.header_profile,
                "regex_installed": self.regex_card is not None,
            }
        if pin == "config.inbox":
            # Map POSIX REST path onto host directory cleanly if relative to drive root or absolute.
            p = Path(coerced[1:] if len(coerced) > 2 and coerced[0] == "/" and coerced[2] == ":" else coerced)
            p.mkdir(parents=True, exist_ok=True)
            self.inbox_dir = p
            return str(self.inbox_dir)
        if pin == "config.outbox":
            p = Path(coerced[1:] if len(coerced) > 2 and coerced[0] == "/" and coerced[2] == ":" else coerced)
            p.mkdir(parents=True, exist_ok=True)
            self.outbox_dir = p
            return str(self.outbox_dir)
        if pin == "controls.http_port":
            self.http_port = int(coerced)
            return self.http_port
        if pin == "controls.columns":
            self.columns = max(16, min(160, int(coerced)))
            return self.columns
        if pin == "controls.weights_channel":
            return self.scrub_weights_channel(int(coerced), absolute=True)
        if pin == "controls.train_enable":
            return self.set_training_mode(bool(coerced))
        raise KeyError(pin)

    # ---- Front-panel controls: Weights Channel Scrub Wheel + Hot Training Toggle + Shader Selector ----
    def scrub_weights_channel(self, steps_or_channel: int, *, absolute: bool = False) -> int:
        """Turn the scrub wheel on the LCD number plate (relative detent steps or direct channel 0..99)."""
        ch = int(steps_or_channel) if absolute else (self.weights_channel + int(steps_or_channel))
        self.weights_channel = ch % WEIGHTS_CHANNELS
        return self.weights_channel

    def set_training_mode(self, enabled: bool) -> bool:
        """Hot-toggle training vs inference on the NN carrier without restarting or rebuilding."""
        self.train_enable = bool(enabled)
        return self.train_enable

    def set_shader_selector(self, name_or_travel: str | float) -> str:
        if isinstance(name_or_travel, str):
            idx = SHADER_NAMES.index(name_or_travel)
            travel = idx / (len(SHADER_NAMES) - 1)
        else:
            travel = float(name_or_travel)
        hit = rotary_selector.contacts(travel, len(SHADER_NAMES))
        if hit is None:
            raise ValueError("text shader selector stopped between detents (open circuit)")
        self.shader_throw = hit[0]
        return SHADER_NAMES[self.shader_throw]

    def insert_weights_sd_channel(self, channel: int, path: str | Path) -> Path:
        """Mount a Weights SD Card ``.npz`` bank on channel ``01..98``."""
        ch = int(channel)
        if not (0 <= ch < WEIGHTS_CHANNELS):
            raise ValueError(f"weights channel {ch} out of range 0..{WEIGHTS_CHANNELS - 1}")
        p = Path(path)
        if not p.is_file():
            raise FileNotFoundError(p)
        self.sd_channels[ch] = p
        self.channel_weights.pop(ch, None)
        return p

    def _active_weights(self) -> tuple[str, dict[str, np.ndarray]]:
        ch = self.weights_channel
        label = f"CH-{ch:02d}"
        if ch in self.channel_weights:
            return label, self.channel_weights[ch]
        if ch in self.sd_channels:
            loaded = load_weights_sd_card(self.sd_channels[ch])
            self.channel_weights[ch] = loaded["weights"]
            return label, self.channel_weights[ch]
        sd_auto = self.weights_drive_dir / f"ch_{ch:02d}.npz"
        if sd_auto.is_file():
            self.sd_channels[ch] = sd_auto
            loaded = load_weights_sd_card(sd_auto)
            self.channel_weights[ch] = loaded["weights"]
            return label, self.channel_weights[ch]
        raise RuntimeError(f"Weights channel {label} has no SD card or loaded bank")

    def hot_train_step(self, batch_patches: np.ndarray, batch_target: np.ndarray, *, persist_sd: bool = False) -> dict:
        """Run one live native LLVM training step on the currently selected weight channel.
        Refuses if the front-panel ``HOT TRAIN`` toggle is OFF (hot-adjustable at any time)."""
        if not self.train_enable:
            raise RuntimeError("HOT TRAIN switch is OFF; flip train_enable=True to train")
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution

        ch = self.weights_channel
        label, weights = self._active_weights()
        opt = self.channel_opt_state.setdefault(ch, self.training_chip.initial_optimizer_state())
        chip = self.training_chip
        cols = chip.columns
        controls = {
            **chip.controls(learning=True),
            "learning_rate": np.float64(self.learning_rate),
            "beta1": np.float64(self.beta1),
            "beta2": np.float64(self.beta2),
            "epsilon": np.float64(self.epsilon),
        }

        def _cycle(arr: np.ndarray) -> np.ndarray:
            return (arr[None, ...] if chip.steps_per_call == 1
                    else np.broadcast_to(arr[None, ...], (chip.steps_per_call, *arr.shape)).copy())

        feeds = {
            cols["patches"]: np.ascontiguousarray(_cycle(batch_patches), dtype=np.float64),
            cols["target"]: np.ascontiguousarray(_cycle(batch_target), dtype=np.float64),
            **{cols[name]: np.ascontiguousarray(_cycle(self.static_inputs[name]), dtype=np.float64)
               for name in self.static_names},
            **{cols[k]: v for k, v in controls.items()},
            **{cols[k]: weights[k] for k in self.param_names},
            **{cols[k]: opt[k] for k in chip.inouts if k not in self.param_names},
        }
        buffers = prepare_artifact_execution(chip.artifact, feeds).run().buffers
        for k in self.param_names:
            weights[k] = np.array(buffers[cols[k]], copy=True)
        for k in chip.inouts:
            if k not in self.param_names:
                opt[k] = np.array(buffers[cols[k]], copy=True)
        if persist_sd:
            dst = self.sd_channels.get(ch, self.weights_drive_dir / f"ch_{ch:02d}.npz")
            save_weights_sd_card(dst, weights, ramp=self.ramp, label=f"hot-trained-{label.lower()}")
            self.sd_channels[ch] = dst
        pred = np.asarray(buffers[cols["prediction"]], dtype=np.float64).reshape(self.batch_size, self.glyph_count)
        loss = float(np.asarray(buffers[cols["loss"]], dtype=np.float64).ravel()[-1])
        acc = float(np.mean(np.argmax(pred, axis=1) == np.argmax(batch_target, axis=1)))
        return {
            "channel": ch,
            "weights_lcd": label,
            "loss": loss,
            "accuracy": acc,
            "learning_rate": float(self.learning_rate),
            "clipping": float(self.clipping),
            "clip_enable": bool(self.clip_enable),
            "accumulation": int(self.accumulation),
        }

    def apply_automation_frame(
        self,
        lanes: list[tuple[int, float]],
        channel_map: dict[str, int],
        *,
        dt: float = 1.0,
        servo_rate: float | None = None,
    ) -> dict:
        """Apply one 8-lane Sony 9-pin RS-422 automation packet from ``nn-training-scheduler``
        to the NN carrier's servoed front-panel controls (``servo_chip`` rate-limited travel)."""
        import nn_training_scheduler as nts

        inv = {int(ch): col for col, ch in channel_map.items()}
        rate = float(servo_rate) if servo_rate is not None else 100.0  # high rate settles within 1 tick when dt=1
        max_step = max(0.0, rate * float(dt))
        applied = {}
        for ch, target_travel in lanes:
            col = inv.get(int(ch))
            if col is None or col not in nts.CARRIER_CONTROL_SPANS:
                continue
            cur_val = getattr(self, col)
            cur_travel = nts.value_to_travel(col, float(cur_val))
            t_clamped = max(0.0, min(1.0, float(target_travel)))
            new_travel = cur_travel + max(-max_step, min(max_step, t_clamped - cur_travel))
            new_val = nts.travel_to_value(col, new_travel)
            setattr(self, col, new_val)
            applied[col] = new_val
        self.automation_frames += 1
        return applied

    def _nn_forward(self, patches: np.ndarray, weights: dict[str, np.ndarray]) -> np.ndarray:
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution

        native = self.training_chip.forward.native
        n = len(patches)
        logits = np.empty((n, self.glyph_count), dtype=np.float64)
        bs = self.batch_size
        for off in range(0, n, bs):
            chunk = patches[off:off + bs]
            padded = chunk if len(chunk) == bs else np.vstack([chunk, np.zeros((bs - len(chunk), self.pixels))])
            pkt = self._fiber(f"{SERVER_IDENTITY}.sample_out", f"{CARRIER_IDENTITY}.sample", padded)
            feeds = {
                native.input_value_ids["patches"]: np.ascontiguousarray(pkt, dtype=np.float64),
                **{native.input_value_ids[k]: self.static_inputs[k] for k in self.static_names},
                **{native.input_value_ids[k]: weights[k] for k in self.param_names},
            }
            raw = prepare_artifact_execution(native.artifact, feeds).run().buffers[native.output_value_ids[0]]
            out = np.asarray(raw, dtype=np.float64).reshape(bs, self.glyph_count)
            returned = self._fiber(f"{CARRIER_IDENTITY}.prediction", f"{SWITCH_IDENTITY}.pred_in", out)
            logits[off:off + len(chunk)] = returned[:len(chunk)]
        return logits

    def poll_inbox_once(self) -> dict | None:
        """Mirror ``nodus.file.read``: pick the oldest non-hidden file in ``inbox_dir``,
        move it into ``inbox_dir/sent/``, feed tensors through the NN carrier, switch to
        Console and/or Rasterizer according to ``TEXT``/``IMAGE`` buttons and ``TEXT SHADER``."""
        candidates = sorted(
            p for p in self.inbox_dir.iterdir()
            if p.is_file() and not p.name.startswith(".")
        )
        if not candidates:
            return None
        src = candidates[0]
        sent_dir = self.inbox_dir / "sent"
        sent_dir.mkdir(parents=True, exist_ok=True)
        taken = sent_dir / src.name
        k = 1
        while taken.exists():
            taken = sent_dir / f"{src.stem}.{k}{src.suffix}"
            k += 1
        src.replace(taken)
        return self.process_image_file(taken)

    def process_image_file(self, image_path: str | Path) -> dict:
        """Run one delivered image file through Server -> NN Carrier -> Output Switch -> Console & Rasterizer."""
        path = Path(image_path)
        weights_slot, weights = self._active_weights()
        shader_name = SHADER_NAMES[self.shader_throw]

        # 1. Server decodes image to monochrome patches (and RGB patches if IMAGE button is ON).
        patches_mono, rows, cols = atnn.slice_image_to_patches(
            path, cols=self.columns, cell_w=self.cell_w, cell_h=self.cell_h, rgb=False,
        )
        meta = self._fiber(
            f"{SERVER_IDENTITY}.meta_out", f"{SWITCH_IDENTITY}.meta_in",
            {"file": path.name, "rows": rows, "cols": cols},
        )

        # 2. NN Carrier runs native LLVM forward inference with the selector's weight bank.
        logits = self._nn_forward(patches_mono, weights)
        glyph_ids = np.argmax(logits, axis=1).astype(np.int64)
        lines = atnn.glyph_ids_to_text_lines(glyph_ids, self.ramp, rows, cols)

        # 3. Output Switch reads TEXT/IMAGE route controls from Rasterizer, applies optional
        #    regex expansion card (bypass when unseated) and localized console effect header card.
        route_text = self._fiber(f"{RASTERIZER_IDENTITY}.route_text_out", f"{SWITCH_IDENTITY}.route_text_in", self.btn_text)
        route_image = self._fiber(f"{RASTERIZER_IDENTITY}.route_image_out", f"{SWITCH_IDENTITY}.route_image_in", self.btn_image)

        raw_utf8 = ("\n".join(lines) + "\n").encode("utf-8")
        if self.regex_card is not None:
            raw_utf8 = self.regex_card(raw_utf8)
            lines = raw_utf8.decode("utf-8").splitlines()

        framed_bytes = format_console_effect_header(
            lines,
            profile=self.header_profile,
            source_name=meta["file"],
            weights_slot=weights_slot,
            shader_name=shader_name,
        )

        console_out_path = None
        if route_text:
            delivered = self._fiber(
                f"{SWITCH_IDENTITY}.console_text_out", f"{CONSOLE_IDENTITY}.text_in", framed_bytes,
            )
            self._fiber(f"{SWITCH_IDENTITY}.raster_text_out", f"{RASTERIZER_IDENTITY}.text_in", delivered)
            self.console_history.append(delivered)
            console_out_path = self.outbox_dir / f"{path.stem}.{weights_slot.lower()}.txt"
            console_out_path.write_bytes(delivered)

        image_out_path = None
        shader_rgb = None
        if route_image:
            patches_rgb, r_rgb, c_rgb = atnn.slice_image_to_patches(
                path, cols=self.columns, cell_w=self.cell_w, cell_h=self.cell_h, rgb=True,
            )
            logits_rgb = self._nn_forward(patches_rgb, weights)
            ids_rgb = np.argmax(logits_rgb, axis=1).astype(np.int64)
            routed_ids = self._fiber(
                f"{SWITCH_IDENTITY}.raster_glyphs_out", f"{RASTERIZER_IDENTITY}.glyphs_in", ids_rgb,
            )
            shader_rgb = render_glyphs_with_text_shader(
                routed_ids, self.atlas,
                shader_name=shader_name, rows=r_rgb, cols=c_rgb,
                cell_w=self.cell_w, cell_h=self.cell_h,
            )
            image_out_path = self.outbox_dir / f"{path.stem}.{shader_name.lower()}.png"
            Image.fromarray(shader_rgb).save(image_out_path)

        return {
            "source_file": path.name,
            "weights_slot": weights_slot,
            "shader_name": shader_name,
            "header_profile": self.header_profile,
            "route_text": bool(route_text),
            "route_image": bool(route_image),
            "rows": rows,
            "cols": cols,
            "text_lines": lines,
            "console_bytes": framed_bytes if route_text else None,
            "console_file": str(console_out_path) if console_out_path else None,
            "image_file": str(image_out_path) if image_out_path else None,
            "image_shape": list(shader_rgb.shape) if shader_rgb is not None else None,
            "fiber_packets": dict(self.fiber_packets),
        }


import manufacture  # noqa: E402

manufacture.declare_catalogue(
    RACK_IDENTITY,
    (SERVER_IDENTITY, SWITCH_IDENTITY, RASTERIZER_IDENTITY, CONSOLE_IDENTITY),
    make="Studio",
    version="1",
    lot="chassis-sheet-1",
    batch="0",
    made_by=manufacture.FABRICATOR["assembler"],
)
