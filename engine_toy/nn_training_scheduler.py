"""Training Scheduler rack machine driving ``nn-training-carrier`` over the Sony 9-pin RS-422
DE-9 automation port (``automation.py``, ``automator_parts.py``, ``servo_chip.py``).

Hardware & metaphorical design:
  * **NN Machine Automation Upgrade (``automated_nn_carrier_unit``):**
    Upgrades the carrier's optimizer controls (``learning_rate``, ``beta1``, ``beta2``,
    ``epsilon``, ``clipping``, ``accumulation``, ``clip_enable``) from screwdriver-only
    recessed trimmers to motorised knobs and lit push buttons, alongside its UPS-style
    LCD weights-channel number plate + scrub wheel (``weights_channel``) and hot-adjustable
    ``train_enable`` button. Calling ``automation.fit(unit)`` mounts real gearmotors,
    steppers, and push-solenoids behind the panel and fits the rear Sony 9-pin RS-422
    DE-9 female ``automation`` port.
  * **Training Scheduler Machine (``nn-training-scheduler``, 2U):**
    An automation controller (``automation: False``) with a rear Sony 9-pin RS-422 DE-9
    male ``automation_out`` port, a rear LC-simplex ``contract_in`` fiber port (reading
    the NN machine's declared weight count and parameter contract), a UPS-style
    ``segment_display`` STEP / LR numeric display + progress bar behind smoked glass,
    a ``MODE`` rotary selector (``FINITE-SCHED``, ``PCM-CURVE``, ``PARAM-ADAPT``),
    ``RUN`` / ``RESET`` buttons, ``PCM GAIN`` knob, and a ``SCHEDULE SD`` media slot
    accepting ``.wav`` / ``.f32`` PCM curves or ``.json`` finite schedules.
  * **PCM & Finite Scheduling over 8 Automation Lanes:**
    Emits exact 8-lane Sony 9-pin RS-422 frames ``[(channel, travel_0_to_1), ...]`` that
    drive the NN carrier's servos for ``learning_rate``, ``beta1``, ``beta2``, ``epsilon``,
    ``clipping``, ``accumulation``, ``clip_enable``, ``weights_channel``, and ``train_enable``
    — automatically scaled by the seated network's parameter count and special contracts.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
import struct
import wave

import numpy as np

import automation
import board_from_pcb
import board_layout
import connector_bin as cbin
import lab_instrument as lab
import learning_rack
import led_parts
import pcb
import print_labels
import segment_display
import servo_chip
import synth_rack_parts as rack
import tone_waveform_board as twb
from light_table_parts import _contact
from room_parts import _box

SCHEDULER_IDENTITY = "nn-training-scheduler"
DEPTH = learning_rack.DEPTH
TENSORS = pcb.TENSOR_HANDLE
F64 = learning_rack.F64
I32 = pcb.Signal("i32", rate_hz=60., meaning="selector throw")
BIT = learning_rack.BIT

#: Sony 9-pin RS-422 8-lane automation cable: 8 × (value, channel) f64 lanes
AUTOMATION_SIGNAL = pcb.Signal("f64", lanes=2 * servo_chip.LANES, rate_hz=60.,
                               meaning="Sony 9-pin RS-422 8-lane (value, channel)")

SCHEDULER_MODES = ("FINITE-SCHED", "PCM-CURVE", "PARAM-ADAPT")

#: Control spans on the upgraded automated NN carrier (column -> (lo, hi, is_discrete))
CARRIER_CONTROL_SPANS: dict[str, tuple[float, float, bool]] = {
    "learning_rate": (1e-5, 0.05, False),
    "beta1": (0.0, 0.9999, False),
    "beta2": (0.0, 0.9999, False),
    "epsilon": (1e-9, 1e-4, False),
    "clipping": (0.01, 10.0, False),
    "accumulation": (1.0, 16.0, True),
    "clip_enable": (0.0, 1.0, True),
    "weights_channel": (0.0, 99.0, True),
    "train_enable": (0.0, 1.0, True),
}


def value_to_travel(column: str, value: float) -> float:
    lo, hi, _ = CARRIER_CONTROL_SPANS[column]
    if hi <= lo:
        return 0.0
    return float(max(0.0, min(1.0, (float(value) - lo) / (hi - lo))))


def travel_to_value(column: str, travel: float) -> float | int | bool:
    lo, hi, discrete = CARRIER_CONTROL_SPANS[column]
    t = max(0.0, min(1.0, float(travel)))
    raw = lo + (hi - lo) * t
    if column in ("clip_enable", "train_enable"):
        return bool(raw >= 0.5)
    if discrete:
        return int(round(raw))
    return float(raw)


# =====================================================================
#  1. NETWORK PARAMETER CONTRACT (WEIGHT COUNT + SPECIAL CONTRACTS)
# =====================================================================
@dataclass(frozen=True)
class NetworkParameterContract:
    """Declared parameter contract exposed by the NN carrier over ``contract_out``."""

    network_name: str
    total_weights: int
    param_shapes: dict[str, tuple[int, ...]]
    batch_size: int
    output_dim: int
    reference_weights: int = 2048
    lr_floor: float = 1e-5
    lr_ceiling: float = 0.05
    default_clip: float = 1.0
    default_accumulation: int = 1
    warmup_fraction: float = 0.15
    special_contracts: dict[str, float | int | str | bool] = field(default_factory=dict)

    @classmethod
    def from_training_chip(
        cls,
        training_chip,
        *,
        reference_weights: int = 2048,
        special_contracts: dict | None = None,
    ) -> "NetworkParameterContract":
        net = training_chip.forward.network
        shapes = {port.name: tuple(int(d) for d in port.shape) for port in net.ports if port.parameter}
        total = int(sum(int(np.prod(sh)) for sh in shapes.values()))
        out_shape = tuple(int(d) for d in training_chip.forward.output.shape)
        batch_size = out_shape[0] if out_shape else 1
        output_dim = out_shape[-1] if len(out_shape) > 1 else 1
        card = training_chip.optimizer
        return cls(
            network_name=net.name,
            total_weights=total,
            param_shapes=shapes,
            batch_size=batch_size,
            output_dim=output_dim,
            reference_weights=int(reference_weights),
            lr_floor=CARRIER_CONTROL_SPANS["learning_rate"][0],
            lr_ceiling=CARRIER_CONTROL_SPANS["learning_rate"][1],
            default_clip=float(card.clipping) if card.clipping is not None else 1.0,
            default_accumulation=int(card.accumulation),
            special_contracts=dict(special_contracts or {}),
        )

    def weight_count_lr_scale(self) -> float:
        """Inverse square-root parameter-count scaling clamped cleanly to [0.25, 2.0]."""
        scale = math.sqrt(max(1.0, float(self.reference_weights)) / max(1.0, float(self.total_weights)))
        override = self.special_contracts.get("lr_scale")
        if override is not None:
            scale *= float(override)
        return float(max(0.25, min(2.0, scale)))

    def record(self) -> dict:
        return {
            "schema": "machine-sim.nn-parameter-contract.v1",
            "network_name": self.network_name,
            "total_weights": self.total_weights,
            "param_shapes": {k: list(v) for k, v in self.param_shapes.items()},
            "batch_size": self.batch_size,
            "output_dim": self.output_dim,
            "weight_count_lr_scale": self.weight_count_lr_scale(),
            "special_contracts": dict(self.special_contracts),
        }


# =====================================================================
#  2. PCM & FINITE SCHEDULES
# =====================================================================
def generate_pcm_curve(
    samples: int,
    *,
    kind: str = "one_cycle",
    warmup_fraction: float = 0.15,
    min_level: float = 0.05,
    max_level: float = 1.0,
) -> np.ndarray:
    """Generate a normalized [0, 1] PCM automation curve (e.g. one-cycle, cosine, triangular)."""
    n = max(2, int(samples))
    t = np.linspace(0.0, 1.0, n, dtype=np.float64)
    w = max(0.01, min(0.9, float(warmup_fraction)))
    lo, hi = float(min_level), float(max_level)
    if kind == "cosine":
        curve = lo + 0.5 * (hi - lo) * (1.0 + np.cos(np.pi * t))
    elif kind == "triangular":
        curve = np.where(t <= w, lo + (hi - lo) * (t / w), hi - (hi - lo) * ((t - w) / max(1e-9, 1.0 - w)))
    elif kind == "one_cycle":
        up = lo + (hi - lo) * (t / w)
        down = lo + 0.5 * (hi - lo) * (1.0 + np.cos(np.pi * np.clip((t - w) / max(1e-9, 1.0 - w), 0.0, 1.0)))
        curve = np.where(t <= w, up, down)
    else:
        raise ValueError(f"unknown PCM curve kind {kind!r}")
    return np.clip(curve, 0.0, 1.0).astype(np.float32)


def write_pcm_wav(path: str | Path, curve: np.ndarray, *, sample_rate: int = 60) -> Path:
    """Write a 16-bit mono PCM WAV schedule curve onto the Schedule SD Card."""
    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Map [0, 1] normalized curve onto signed 16-bit PCM [0 .. 32767] for lossless nonnegative envelopes.
    samples = np.clip(np.asarray(curve, dtype=np.float64), 0.0, 1.0)
    pcm16 = np.round(samples * 32767.0).astype("<i2")
    with wave.open(str(dst), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm16.tobytes())
    return dst


def read_pcm_curve(path: str | Path) -> np.ndarray:
    """Read a normalized [0, 1] PCM curve from a ``.wav`` or raw ``.f32`` file on the Schedule SD Drive."""
    src = Path(path)
    if src.suffix.lower() == ".wav":
        with wave.open(str(src), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            width = wf.getsampwidth()
            ch = wf.getnchannels()
        if width != 2:
            raise ValueError(f"expected 16-bit PCM wav, got {width * 8}-bit")
        raw = np.frombuffer(frames, dtype="<i2").reshape(-1, ch)[:, 0].astype(np.float64)
        if raw.min() < 0.0:
            # Bipolar PCM [-32768, 32767] -> [0, 1]
            return np.clip((raw + 32768.0) / 65535.0, 0.0, 1.0).astype(np.float32)
        return np.clip(raw / 32767.0, 0.0, 1.0).astype(np.float32)
    if src.suffix.lower() == ".f32":
        data = np.frombuffer(src.read_bytes(), dtype="<f4")
        return np.clip(data, 0.0, 1.0).astype(np.float32)
    raise ValueError(f"unsupported PCM schedule format {src.suffix!r}")


@dataclass
class FiniteSchedule:
    """Finite step-indexed training schedule driving all NN carrier optimizer controls."""

    total_steps: int = 200
    warmup_steps: int = 20
    lr_peak: float = 0.020
    lr_min: float = 0.001
    decay: str = "cosine"                     # "cosine" | "linear" | "step"
    beta1: float = 0.9
    beta2: float = 0.999
    epsilon: float = 1e-8
    clip_start: float = 1.0
    clip_end: float = 0.5
    clip_enable: bool = True
    accumulation_start: int = 1
    accumulation_end: int = 1
    weights_channel: int = 1
    auto_stop_training: bool = True

    def evaluate(self, step: int, *, lr_scale: float = 1.0) -> dict[str, float | int | bool]:
        s = max(0, int(step))
        active = s < self.total_steps
        peak = max(CARRIER_CONTROL_SPANS["learning_rate"][0],
                   min(CARRIER_CONTROL_SPANS["learning_rate"][1], self.lr_peak * lr_scale))
        lo = min(peak, max(CARRIER_CONTROL_SPANS["learning_rate"][0], self.lr_min * lr_scale))
        if not active:
            lr = lo
            prog = 1.0
        elif self.warmup_steps > 0 and s < self.warmup_steps:
            frac = (s + 1) / float(self.warmup_steps)
            lr = lo + (peak - lo) * frac
            prog = s / float(max(1, self.total_steps - 1))
        else:
            denom = max(1, self.total_steps - self.warmup_steps)
            u = min(1.0, max(0.0, (s - self.warmup_steps) / float(denom)))
            if self.decay == "linear":
                lr = peak + (lo - peak) * u
            elif self.decay == "step":
                lr = peak * (0.5 ** int(u * 3.0))
                lr = max(lo, lr)
            else:
                lr = lo + 0.5 * (peak - lo) * (1.0 + math.cos(math.pi * u))
            prog = s / float(max(1, self.total_steps - 1))
        clip = self.clip_start + (self.clip_end - self.clip_start) * prog
        accum = int(round(self.accumulation_start + (self.accumulation_end - self.accumulation_start) * prog))
        return {
            "learning_rate": float(lr),
            "beta1": float(self.beta1),
            "beta2": float(self.beta2),
            "epsilon": float(self.epsilon),
            "clipping": float(clip),
            "clip_enable": bool(self.clip_enable),
            "accumulation": max(1, min(16, accum)),
            "weights_channel": int(self.weights_channel) % 100,
            "train_enable": bool(active) if self.auto_stop_training else True,
        }


# =====================================================================
#  3. UPGRADED AUTOMATED NN CARRIER (SERVOED KNOBS + DE-9 AUTOMATION PORT)
# =====================================================================
def automated_nn_carrier_board(*, contract: NetworkParameterContract | None = None) -> pcb.Machine:
    """``nn_carrier_board_with_weights()`` upgraded with a rear Sony 9-pin RS-422 DE-9
    ``automation`` input port and an LC-simplex ``contract_out`` fiber port."""
    import ascii_inference_rack as air

    design = air.nn_carrier_board_with_weights()
    carrier_ic = design.chips()["carrier"]
    carrier_ic.pins = (
        *carrier_ic.pins,
        pcb.Pin("automation_in", "in", AUTOMATION_SIGNAL),
        pcb.Pin("contract_out", "out", TENSORS),
    )
    if contract is not None:
        carrier_ic.settings["network_contract"] = contract.record()
    design.connectors.extend([
        pcb.Connector("automation", "carrier.automation_in", kind="de9"),
        pcb.Connector("contract_out", "carrier.contract_out", kind="lc-simplex"),
    ])
    return design


def automated_nn_carrier_unit(
    design: pcb.Machine | None = None,
    layouts: dict | None = None,
    workpieces: dict | None = None,
    *,
    contract: NetworkParameterContract | None = None,
    initial_channel: int = 1,
    train_enabled: bool = False,
):
    """7U NN Carrier upgraded so ALL optimizer & training controls are servoed panel controls
    and ``automation.fit(unit)`` mounts gearmotors, push-solenoids, and the rear Sony 9-pin
    RS-422 DE-9 female ``automation`` port."""
    import ascii_inference_rack as air
    import ascii_text_machine as atm

    if design is None:
        design = automated_nn_carrier_board(contract=contract)
    else:
        carrier_ic = design.chips()["carrier"]
        pin_names = {p.name for p in carrier_ic.pins}
        for pname, sig, ckind, cname in (
            ("weights_channel", I32, "panel-control", "weights_channel"),
            ("train_enable", BIT, "panel-control", "train_enable"),
            ("automation_in", AUTOMATION_SIGNAL, "de9", "automation"),
            ("contract_out", TENSORS, "lc-simplex", "contract_out"),
        ):
            if pname not in pin_names:
                carrier_ic.pins = (*carrier_ic.pins, pcb.Pin(pname, "state" if ckind == "panel-control" else ("in" if pname == "automation_in" else "out"), sig))
                design.connectors.append(pcb.Connector(cname, f"carrier.{pname}", kind=ckind))
        if contract is not None:
            carrier_ic.settings["network_contract"] = contract.record()

    # Build the 7U chassis with motorised knobs (control-knob) & lit buttons (control-button)
    # instead of screwdriver-only recessed trimmers so automation.fit() servos every control.
    mesh, (_, y), face = rack.rack_chassis(
        design.name, "ASCII NN ENGINE", "AUTOMATED 4-CARD CARRIER + WEIGHTS LCD",
        units=7, depth=DEPTH, rated_w=22,
    )
    learning_rack._legend(mesh, "title", "ASCII NN ENGINE", (-.171, y + .034, face + .001), .006)
    learning_rack._legend(mesh, "description", "AUTOMATED DE-9 / WEIGHTS CH LCD / HOT TRAIN", (-.171, y - .034, face + .001))

    # Rear LC-simplex optical ports + BNC LEARN jack (leaving top-left back area clear for DE-9 automation port).
    sockets = [port for port in design.connectors if port.kind == "lc-simplex"]
    for k, port in enumerate(sockets):
        parts = cbin.lc_adapter(
            f"{mesh.identity}.{port.name}", (-.150 + .040 * k, y - .040, -DEPTH),
            (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
        )
        port.part = parts[1].identity
        mesh.parts.extend(parts)
    for port in design.connectors:
        if port.kind == "bnc":
            jack = rack.rear_row(
                mesh.identity, [(port.name, "LEARN", port.name, "in")],
                y - .040, DEPTH, left=.065, host=mesh,
            )[0]
            port.part = jack.identity
            mesh.parts.append(jack)

    # Seat the 4 expansion-20 cards (fabricated workpieces if provided, else routed layouts).
    for i, (name, label, _, _) in enumerate(learning_rack.SLOTS):
        x = -.147 + .098 * i
        layout = layouts[name] if layouts is not None else board_from_pcb.lay_out(design, name)
        w, h = layout.design.width * .001, layout.design.height * .001
        if workpieces is not None:
            from fab_process import workpiece_mesh
            wp = workpieces[name]
            rev = wp.fabrication_key
            card_parts = workpiece_mesh(
                layout, wp, f"{mesh.identity}.card_{name}",
                (x - w / 2, y + .090 - h / 2, face + .006), (1, 0, 0), (0, 1, 0),
            )
            installed = True
        else:
            rev = board_layout.fabrication_key(board_layout.fabrication_files(layout))
            card_parts = board_layout.board_mesh(
                layout, f"{mesh.identity}.card_{name}",
                (x - w / 2, y + .090 - h / 2, face + .006), (1, 0, 0), (0, 1, 0),
            )
            installed = bool(design.chips()[name].settings.get("installed", True))
        mesh.parts.append(_box(
            f"{mesh.identity}.seat_{name}",
            (x - .037, y + .063, face), (x + .037, y + .117, face + .004),
            "black-nylon", nn_slot=name, nn_label=label + " socket", installed=installed, seated_revision=rev,
        ))
        learning_rack._legend(mesh, name + "_label", label, (x - .031, y + .128, face + .001))
        card_parts[0].attributes.update(
            nn_card=name, nn_label=label, nn_revision=rev, override_card=True, installed=installed,
        )
        mesh.parts.extend(card_parts)
        learning_rack._legend(mesh, name + "_tray", label + " SEATED", (x - .031, y - .137, face + .001))

    control_ports = {item.name: item for item in design.connectors if item.kind == "panel-control"}

    # Servoed motorised knobs for RATE, BETA 1, BETA 2, EPSILON, CLIP (automation.CONTROL_ROLES!).
    for k, (key, title, default, low, high) in enumerate(learning_rack.CONTROLS):
        x = -.130 + .056 * k
        frac = (default - low) / (high - low)
        angle_deg = -135.0 + 270.0 * frac
        kp, kl = lab.knob(
            mesh.identity, key, x, y + .006, face,
            {
                "control_role": key,
                "control_label": title,
                "law_column": key,
                "setting": key,
                "control_range": [low, high],
                "control_position": frac,
            },
            angle_deg=angle_deg,
        )
        control_ports[key].part = kp[0].identity
        mesh.parts.extend(kp)
        mesh.lines.extend(kl)
        learning_rack._legend(mesh, f"{key}_legend", title, (x - .011, y + .022, face + .001))

    # Servoed stepped rotary knob for ACCUMULATE (1..16) + lit button for CLIP ENABLE.
    acc_x = -.095
    acc_p, acc_l = lab.knob(
        mesh.identity, "accumulation", acc_x, y - .034, face,
        {
            "control_role": "accumulation",
            "control_label": "ACCUM",
            "law_column": "accumulation",
            "setting": "accumulation",
            "control_positions": [str(n) for n in range(1, 17)],
            "control_sweep_deg": 270.0,
        },
        angle_deg=-135.0,
    )
    control_ports["accumulation"].part = acc_p[0].identity
    mesh.parts.extend(acc_p)
    mesh.lines.extend(acc_l)
    learning_rack._legend(mesh, "accumulation_legend", "ACCUM", (acc_x - .013, y - .051, face + .001))

    clip_p, clip_l = led_parts.lit_button(
        mesh.identity, "clip_enable", -.015, y - .034, face, "amber",
        {"control_role": "button", "setting": "clip_enable", "law_column": "clip_enable",
         "control_label": "CLIP EN", "latched": True},
        {"column": "clip_enable_lamp", "threshold": 0.5},
    )
    control_ports["clip_enable"].part = clip_p[0].identity
    mesh.parts.extend(clip_p)
    mesh.lines.extend(clip_l)
    learning_rack._legend(mesh, "clip_enable_legend", "CLIP EN", (-.030, y - .050, face + .001))

    # Hot-adjustable TRAIN / INFER lit button (servoed by push-solenoid via automation.fit!).
    tr_p, tr_l = led_parts.lit_button(
        mesh.identity, "train_enable", .060, y - .034, face, "red",
        {"control_role": "button", "setting": "train_enable", "law_column": "train_enable",
         "control_label": "HOT TRAIN", "latched": True, "hot_adjustable": True,
         "control_value": int(bool(train_enabled))},
        {"column": "train_active_lamp", "threshold": 0.5},
    )
    control_ports["train_enable"].part = tr_p[0].identity
    mesh.parts.extend(tr_p)
    mesh.lines.extend(tr_l)
    learning_rack._legend(mesh, "train_enable_legend", "HOT TRAIN", (.040, y - .050, face + .001))

    # UPS-style LCD number plate + scrub wheel for WEIGHTS CH (00..99).
    plate_x, plate_y = -.182, y - .038
    plate_parts, wheel_id = air._scrub_wheel_lcd_plate(mesh.identity, plate_x, plate_y, face, channel=initial_channel)
    # Give the scrub wheel a motorised stepper servo role so automation.fit() also addresses WEIGHTS CH!
    wheel_part = next(p for p in plate_parts if p.identity == wheel_id)
    wheel_part.part_role = "control-knob"
    wheel_part.attributes["control_positions"] = [f"{n:02d}" for n in range(air.WEIGHTS_CHANNELS)]
    control_ports["weights_channel"].part = wheel_id
    mesh.parts.extend(plate_parts)
    learning_rack._legend(mesh, "weights_ch_legend", "WEIGHTS CH", (plate_x - .024, plate_y - .022, face + .001))

    # SD Weights Drive bezel + routed SD reader board.
    sd_x, sd_y = .152, y - .040
    mesh.parts.append(cbin._box(
        f"{mesh.identity}.weights_sd_slot", (sd_x, sd_y, face + .0015), (.017, .0045, .003),
        np.eye(3), "black-nylon", role="media-slot",
        control_label="WEIGHTS SD",
        panel_mount={"face": "front", "window_half_m": (.013, .0018)},
        media={"kind": "sd", "setting": "weights_sd", "accepts": ["npz"], "format": "ascii-nn-weights.v1", "channels": [0, 99]},
    ))
    learning_rack._legend(mesh, "weights_sd_legend", "WEIGHTS SD", (sd_x - .020, sd_y - .011, face + .001))
    reader = twb.media_reader_layout(False)
    mesh.parts.extend(board_layout.board_mesh(
        reader, f"{mesh.identity}.weights_sd_reader",
        (sd_x - 0.5 * reader.design.width * .001, sd_y - .003, face - .004), (1, 0, 0), (0, 0, -1),
    ))

    # Mount the main carrier PCB.
    if layouts is not None and workpieces is not None:
        from fab_process import workpiece_mesh
        main_layout = layouts["main"]
        main_wp = workpieces["main"]
        mw, mh = main_layout.design.width * .001, main_layout.design.height * .001
        main_parts = workpiece_mesh(
            main_layout, main_wp, f"{mesh.identity}.main",
            (-0.5 * mw, .012, -0.5 * DEPTH - 0.5 * mh), (1, 0, 0), (0, 0, 1),
        )
        main_parts[0].attributes.update(
            role="circuit-board", pcb_machine=asdict(design), nn_edge=learning_rack.CARRIER_EDGE,
            fabrication_key=main_wp.fabrication_key,
        )
        mesh.parts.extend(main_parts)
    else:
        mesh.parts.append(_box(
            f"{mesh.identity}.main", (-.154, .012, -.283), (.154, .014, -.035),
            "fr4-laminate", role="circuit-board", pcb_machine=asdict(design), nn_edge=learning_rack.CARRIER_EDGE,
        ))

    # Fit real gearmotors, push-solenoids, automation_channel numbers, and the rear DE-9 female port!
    automation.fit(mesh)
    auto_port = next((p for p in mesh.parts if p.part_role == "automation-port"), None)
    if auto_port is None:
        raise RuntimeError("automation.fit could not place the DE-9 automation port on nn-training-carrier")
    next(c for c in design.connectors if c.name == "automation").part = auto_port.identity
    for p in mesh.parts:
        if p.attributes.get("pcb_machine"):
            p.attributes["pcb_machine"] = asdict(design)
            break
    return mesh


# =====================================================================
#  4. NEW RACK MACHINE: nn-training-scheduler (2U AUTOMATION CONTROLLER)
# =====================================================================
def nn_training_scheduler_board() -> pcb.Machine:
    """PCB design for ``nn-training-scheduler``: reads PCM curves or finite schedules from
    its SD flash + negotiates the NN carrier's parameter contract over fiber + emits 8-lane
    Sony 9-pin RS-422 automation frames on its DE-9 male ``automation_out`` port."""
    pins = (
        pcb.Pin("contract_in", "in", TENSORS),
        pcb.Pin("mode", "state", I32),
        pcb.Pin("run_enable", "state", BIT),
        pcb.Pin("reset_btn", "in", BIT),
        pcb.Pin("pcm_gain", "state", F64),
        pcb.Pin("automation_out", "out", AUTOMATION_SIGNAL),
    )
    sched_ic = pcb.Chip(
        "scheduler_core", "nodus", pins,
        source="nn_training_scheduler.scheduler_step",
        settings={
            "xtal": True,
            "clock": "16 MHz",
            "modes": list(SCHEDULER_MODES),
            "lanes": servo_chip.LANES,
            "protocol": "Sony 9-pin RS-422 (controller)",
        },
        bus=("schedule_sd",),
    )
    sd_mem = pcb.memory_chip(
        "schedule_sd", "flash", 16 << 20, part="W25Q80BV carrier", image="nn-schedule-pcm.v1",
    )
    connectors = [
        pcb.Connector("contract_in", "scheduler_core.contract_in", kind="lc-simplex"),
        pcb.Connector("automation_out", "scheduler_core.automation_out", kind="de9"),
        pcb.Connector("mode", "scheduler_core.mode", kind="panel-control"),
        pcb.Connector("run_enable", "scheduler_core.run_enable", kind="panel-control"),
        pcb.Connector("reset_btn", "scheduler_core.reset_btn", kind="panel-control"),
        pcb.Connector("pcm_gain", "scheduler_core.pcm_gain", kind="panel-control"),
    ]
    machine = pcb.Machine(SCHEDULER_IDENTITY, [pcb.Board("main", [sched_ic, sd_mem])], connectors, klass="normal")
    pcb.check_memory(machine)
    return machine


def nn_training_scheduler_unit(
    design: pcb.Machine | None = None,
    *,
    step_display: int = 0,
    lr_milli_display: int = 15,
):
    """Physical 2U Training Scheduler rack unit with UPS-style STEP/LR smoked-glass numeric
    display, MODE selector, RUN/RESET buttons, PCM GAIN knob, SCHEDULE SD slot, and rear
    Sony 9-pin RS-422 DE-9 male ``automation_out`` port."""
    design = design or nn_training_scheduler_board()
    mesh, (_, y), face = rack.rack_chassis(
        design.name, "TRAINING SCHEDULER", "DE-9 AUTOMATION / PCM & FINITE SCHEDULE",
        units=2, depth=DEPTH, rated_w=10,
    )
    # Mark automation: False like automator_parts.automator() — this unit IS the controller.
    mesh.attributes = {
        **getattr(mesh, "attributes", {}),
        "automation": False,
        "automation_controller": {
            "protocol": "Sony 9-pin RS-422 (controller)",
            "lanes": servo_chip.LANES,
            "modes": list(SCHEDULER_MODES),
        },
    }
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.title", "TRAINING SCHEDULER", (-.171, y + .023, face + .001),
        (1, 0, 0), (0, 0, 1), .0052, ink="pad-white",
    ))

    # UPS-style smoked-glass numeric display: STEP (4 digits, blue) + LR mV/milli (4 digits, green) + progress bar.
    w_c = (-.095, y - .007)
    w_half = (.076, .022)
    mesh.parts.extend(segment_display.window(f"{mesh.identity}.sched_lcd", w_c, w_half, face))
    fz = face + 0.0003
    mesh.parts.extend(segment_display.field(
        mesh.identity, "step_readout", f"{int(step_display) % 10000:04d}",
        w_c[0] - .062, y + .002, fz, height=.013, colour="blue", column="schedule_step", fmt="{:04d}", label="STEP",
    ))
    mesh.parts.extend(segment_display.field(
        mesh.identity, "lr_readout", f"{int(lr_milli_display) % 10000:04d}",
        w_c[0] + .012, y + .002, fz, height=.013, colour="green", column="learning_rate_milli", fmt="{:04d}", label="LR x1e-3",
    ))
    mesh.parts.extend(segment_display.bar(
        mesh.identity, "progress_bar", 0.25,
        w_c[0] - .065, y - .015, fz, cells=12, length=.130, height=.0032, colour="blue", column="schedule_progress",
    ))

    control_ports = {c.name: c for c in design.connectors if c.kind == "panel-control"}

    # MODE rotary selector (FINITE-SCHED / PCM-CURVE / PARAM-ADAPT)
    mp, ml = lab.knob(
        mesh.identity, "mode", .022, y - .007, face,
        {"control_role": "mode", "control_label": "MODE", "law_column": "mode", "setting": "mode",
         "control_positions": list(SCHEDULER_MODES), "control_sweep_deg": 90.0},
        angle_deg=0.0,
    )
    control_ports["mode"].part = mp[0].identity
    mesh.parts.extend(mp)
    mesh.lines.extend(ml)
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.mode_lbl", "MODE", (.012, y - .025, face + .001), (1, 0, 0), (0, 0, 1), .0034, ink="pad-white",
    ))

    # PCM GAIN knob
    gp, gl = lab.knob(
        mesh.identity, "pcm_gain", .072, y - .007, face,
        {"control_role": "pcm_gain", "control_label": "PCM GAIN", "law_column": "pcm_gain", "setting": "pcm_gain",
         "control_range": [0.0, 2.0], "control_position": 0.5},
        angle_deg=0.0,
    )
    control_ports["pcm_gain"].part = gp[0].identity
    mesh.parts.extend(gp)
    mesh.lines.extend(gl)
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.pcm_gain_lbl", "PCM GAIN", (.056, y - .025, face + .001), (1, 0, 0), (0, 0, 1), .0032, ink="pad-white",
    ))

    # RUN lit button + RESET push button
    rp, rl = led_parts.lit_button(
        mesh.identity, "run_enable", .122, y + .004, face, "green",
        {"control_role": "button", "setting": "run_enable", "law_column": "run_enable",
         "control_label": "RUN", "latched": True},
        {"column": "run_lamp", "threshold": 0.5},
    )
    control_ports["run_enable"].part = rp[0].identity
    mesh.parts.extend(rp)
    mesh.lines.extend(rl)

    rst = lab.push_button(
        mesh.identity, "reset_btn", .122, y - .016, face,
        {"control_role": "button", "setting": "reset_btn", "law_column": "reset_btn", "control_label": "RESET"},
    )
    control_ports["reset_btn"].part = rst.identity
    mesh.parts.append(rst)

    # Front SCHEDULE SD media slot (accepts .wav / .f32 PCM curves and .json finite schedules)
    sd_x, sd_y = .170, y - .007
    mesh.parts.append(cbin._box(
        f"{mesh.identity}.schedule_sd_slot", (sd_x, sd_y, face + .0015), (.017, .0045, .003),
        np.eye(3), "black-nylon", role="media-slot",
        control_label="SCHED SD",
        panel_mount={"face": "front", "window_half_m": (.013, .0018)},
        media={"kind": "sd", "setting": "schedule_sd", "accepts": ["wav", "f32", "json"], "format": "nn-schedule-pcm.v1"},
    ))
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.sched_sd_lbl", "SCHED SD", (sd_x - .016, sd_y - .012, face + .001),
        (1, 0, 0), (0, 0, 1), .0030, ink="pad-white",
    ))

    # Rear LC-simplex contract_in + Sony 9-pin RS-422 DE-9 male automation_out port.
    lc_port = next(c for c in design.connectors if c.kind == "lc-simplex")
    lc_parts = cbin.lc_adapter(
        f"{mesh.identity}.{lc_port.name}", (-.145, y, -DEPTH), (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
    )
    lc_port.part = lc_parts[1].identity
    mesh.parts.extend(lc_parts)

    back = automation._back(mesh)
    spot = automation._free_spot(mesh, back)
    if spot is None:
        raise RuntimeError("no room on nn-training-scheduler back for DE-9 automation_out")
    px, py, bz = spot
    dsub = cbin.dsub(
        f"{mesh.identity}.automation_out", (px, py, bz), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0),
        shell="E", gender="male", mount="panel", pinout=automation.SONY_9PIN,
    )
    head = dsub[0]
    head.part_role = "automation-port"
    head.attributes.update({
        **automation._port_attributes(32, "out"),
        "protocol": "Sony 9-pin RS-422 (controller)",
        "control_label": "AUTOMATION OUT",
    })
    next(c for c in design.connectors if c.name == "automation_out").part = head.identity
    mesh.parts.extend(dsub)
    mesh.lines.append(_contact(f"{mesh.identity}.back_holds_automation_out", back.identity, head.identity))

    layout = board_from_pcb.lay_out(design, "main")
    rev = board_layout.fabrication_key(board_layout.fabrication_files(layout))
    bw, bh = layout.design.width * .001, layout.design.height * .001
    board_parts = board_layout.board_mesh(
        layout, f"{mesh.identity}.main",
        (-0.5 * bw, .012, -0.5 * DEPTH - 0.5 * bh), (1, 0, 0), (0, 0, 1),
    )
    board_parts[0].attributes.update(
        role="circuit-board", pcb_machine=asdict(design), nn_training_scheduler=True, fab_revision=rev,
    )
    mesh.parts.extend(board_parts)
    return mesh


# =====================================================================
#  5. LIVE 8-LANE DE-9 AUTOMATION SCHEDULER ENGINE
# =====================================================================
class TrainingScheduler:
    """Drives ``nn-training-carrier`` over its 8-lane Sony 9-pin RS-422 automation port
    from a finite schedule, a PCM waveform, or a contract-adapted schedule."""

    def __init__(
        self,
        channel_map: dict[str, int],
        *,
        contract: NetworkParameterContract,
        mode: str = "PARAM-ADAPT",
        finite: FiniteSchedule | None = None,
        pcm_curves: dict[str, np.ndarray] | None = None,
        pcm_gain: float = 1.0,
    ):
        if mode not in SCHEDULER_MODES:
            raise ValueError(f"mode must be one of {SCHEDULER_MODES}, got {mode!r}")
        self.channel_map = dict(channel_map)
        self.contract = contract
        self.mode = mode
        self.finite = finite or FiniteSchedule(
            clip_start=contract.default_clip,
            clip_end=max(0.1, contract.default_clip * 0.5),
            accumulation_start=contract.default_accumulation,
            accumulation_end=contract.default_accumulation,
        )
        self.pcm_curves = {k: np.asarray(v, dtype=np.float64) for k, v in (pcm_curves or {}).items()}
        self.pcm_gain = float(pcm_gain)
        self.step_index = 0
        self.running = True

    @classmethod
    def channel_map_from_unit(cls, carrier_unit) -> dict[str, int]:
        """Read the exact ``{column: automation_channel}`` map generated by ``automation.fit``."""
        channels = (getattr(carrier_unit, "attributes", None) or {}).get("automation_channels") or []
        return {entry["column"]: int(entry["channel"]) for entry in channels if entry.get("column")}

    def _sample_pcm(self, curve: np.ndarray, step: int, total: int) -> float:
        if len(curve) == 0:
            return 0.0
        if len(curve) == 1:
            return float(curve[0])
        frac = min(1.0, max(0.0, step / float(max(1, total - 1))))
        idx = frac * (len(curve) - 1)
        lo = int(math.floor(idx))
        hi = min(len(curve) - 1, lo + 1)
        alpha = idx - lo
        return float(curve[lo] * (1.0 - alpha) + curve[hi] * alpha)

    def targets_at(self, step: int) -> dict[str, float | int | bool]:
        lr_scale = self.contract.weight_count_lr_scale() if self.mode == "PARAM-ADAPT" else 1.0
        vals = self.finite.evaluate(step, lr_scale=lr_scale)
        if self.mode == "PCM-CURVE" or (self.mode == "PARAM-ADAPT" and self.pcm_curves):
            for col, curve in self.pcm_curves.items():
                if col not in CARRIER_CONTROL_SPANS:
                    continue
                sample = self._sample_pcm(curve, step, self.finite.total_steps)
                scaled = max(0.0, min(1.0, sample * self.pcm_gain))
                if col == "learning_rate":
                    # Map PCM [0, 1] into [lr_min, lr_peak * lr_scale] so PCM curves stay contract-safe.
                    peak = min(self.contract.lr_ceiling, self.finite.lr_peak * lr_scale)
                    lo = min(peak, max(self.contract.lr_floor, self.finite.lr_min * lr_scale))
                    vals["learning_rate"] = float(lo + (peak - lo) * scaled)
                else:
                    vals[col] = travel_to_value(col, scaled)
        return vals

    def emit_automation_lanes(self, step: int | None = None) -> tuple[list[tuple[int, float]], dict]:
        """Emit one 8-lane Sony 9-pin RS-422 packet ``[(channel, travel_0_to_1), ...]``.
        Because Sony 9-pin carries 8 lanes per tick, the 8 highest-priority controls ride
        each frame cleanly (and round-robin if >8 channels are addressed)."""
        s = self.step_index if step is None else int(step)
        vals = self.targets_at(s)
        priority = (
            "train_enable",
            "learning_rate",
            "clipping",
            "clip_enable",
            "accumulation",
            "weights_channel",
            "beta1",
            "beta2",
            "epsilon",
        )
        all_pairs = []
        for col in priority:
            if col in self.channel_map and col in vals:
                all_pairs.append((self.channel_map[col], value_to_travel(col, float(vals[col]))))
        # Always carry train_enable + learning_rate + clipping + clip_enable + accumulation + weights_channel
        # plus rotating beta1/beta2/epsilon so all 9 controls stay live within the 8-lane Sony 9-pin frame!
        if len(all_pairs) <= servo_chip.LANES:
            lanes = all_pairs + [(0, 0.0)] * (servo_chip.LANES - len(all_pairs))
        else:
            pinned = all_pairs[:6]
            tail = all_pairs[6:]
            rot = s % len(tail)
            picked = [tail[rot], tail[(rot + 1) % len(tail)]]
            lanes = pinned + picked
        if step is None and self.running:
            self.step_index += 1
        return lanes, vals


import manufacture  # noqa: E402

manufacture.declare_catalogue(
    "nn-scheduler",
    (SCHEDULER_IDENTITY,),
    make="Studio",
    version="1",
    lot="chassis-sheet-1",
    batch="0",
    made_by=manufacture.FABRICATOR["assembler"],
)
