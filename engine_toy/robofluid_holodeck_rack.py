"""External Custom-Cased, Fabricator-Built Robofluid Holodeck Rack.

Sinisterly mounted on the OUTSIDE of the sealed 4m x 4m x 3m holodeck room,
holding five real Fabricator-built Machine Sim units with chips on boards,
memory chips + bus ribbons, expansion-20 ``SimulationOverride`` cards,
zero-orphan motorized front-panel controls, smoked-glass numeric displays,
LC-simplex fiber interconnects, Sony 9-pin DE-9 automation ports, and an
external hydraulic pump / oil-reservoir manifold bay:

  1. ``holodeck-bezier-programmer`` (4U):
     Piecewise bicubic Bezier floor programmer holding the compiled LLVM chips
     (``bernstein_basis``, ``surface_energy_vjp`` card, ``slew_integrator``
     card, ``riemann_metric``, and ``los_mesh_ram`` W25Q80BV memory chip).
     Front panel: motorized ``GAIN``, ``DAMPING``, ``SLEW_VMAX``, ``C1_WEIGHT``
     knobs + lit ``RETRACT_BEHIND`` toggle + smoked-glass ``LAG_CM`` readout.
  2. ``holodeck-treadmill-ctrl`` (3U):
     Omnidirectional friction-sliding treadmill controller carrying the compiled
     LLVM ``coulomb_friction`` and ``terrain_phase`` chips.
     Front panel: lit ``TREADMILL_EN`` interlock button + motorized ``BELT_SLEW``
     knob (must be switched OFF or dialed low enough to overcome for the
     occupant to reach the seamless hidden door!) + ``MU_GRIP`` / ``MU_SLIDE``
     knobs + smoked-glass ``SLIP`` & ``PWR_W`` readout.
  3. ``holodeck-shader-driver`` (3U):
     6-screen off-axis projection & center-wall wide-lens camera driver with an
     installed expansion-20 ``holodeck_shader`` card pointing directly to
     ``engine_toy/shaders/robofluid_holodeck.frag``.
     Front panel: rotary ``VIEW_MODE`` selector (``INSIDE_EYE``,
     ``WALL_WIDE_LENS``, ``DUAL_SYNC``), ``BACKFACE_ALPHA`` & ``FRESNEL_REFL``
     knobs, lit ``CORNER_SEAM`` & ``SHADOW_PASS`` buttons.
  4. ``holodeck-hydraulic-hpu`` (4U):
     Hydraulic Power Unit & automatic car-trunk wall-lift controller driving
     ``hydraulics.HydraulicCircuit`` + the twin exterior gooseneck lift arms &
     hydraulic cylinders.
     Front panel: lit ``WALL_RELEASE`` & ``PUMP_RUN`` buttons, rotary
     ``DOOR_POSE`` selector (``SEALED``, ``CRACKED``, ``LIFTED``), and
     smoked-glass ``BAR`` pressure / ``OIL_C`` temperature readout.
  5. ``holodeck-supervisor-console`` (4U):
     External operator console + REST network card + Sony 9-pin DE-9 male
     automation controller so an outside operator can sinisterly override floor
     slew, watch the center-wall wide-lens feed, or crack the sealed room open.
"""
from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import sys
import numpy as np

_ENGINE_TOY = Path(__file__).resolve().parent
_REPO_ROOT = _ENGINE_TOY.parent
_TURING = _REPO_ROOT / "turing"
for _p in (_ENGINE_TOY, _TURING, _TURING / "examples", _TURING / "examples" / "meowdoku"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import automation  # noqa: E402
import board_from_pcb  # noqa: E402
import board_layout  # noqa: E402
import connector_bin as cbin  # noqa: E402
import crt_bench  # noqa: E402
import lab_instrument as lab  # noqa: E402
import learning_rack  # noqa: E402
import led_parts  # noqa: E402
import manufacture  # noqa: E402
import pcb  # noqa: E402
import print_labels  # noqa: E402
import rack_cabinet  # noqa: E402
import rack_parts  # noqa: E402
import rest_chip  # noqa: E402
import rotary_selector  # noqa: E402
import segment_display  # noqa: E402
import server_parts  # noqa: E402
import synth_rack_parts as rack  # noqa: E402
from light_table_parts import _box_mass, _contact, _machine  # noqa: E402
from machines import Machine, MachinePart  # noqa: E402
from room_parts import _box  # noqa: E402
from simulation_override import OverridePort, SimulationOverride, TensorMessage  # noqa: E402

RACK_IDENTITY = "robofluid-holodeck-rack"
BEZIER_ID = "holodeck-bezier-programmer"
TREADMILL_ID = "holodeck-treadmill-ctrl"
SHADER_ID = "holodeck-shader-driver"
HPU_ID = "holodeck-hydraulic-hpu"
SUPERVISOR_ID = "holodeck-supervisor-console"

SHADER_FRAG_PATH = _ENGINE_TOY / "shaders" / "robofluid_holodeck.frag"

DEPTH = learning_rack.DEPTH
TENSORS = pcb.TENSOR_HANDLE
F64 = learning_rack.F64
I32 = pcb.Signal("i32", rate_hz=60.0, meaning="rotary selector throw")
BIT = learning_rack.BIT

VIEW_MODES = ("INSIDE_EYE", "WALL_WIDE_LENS", "DUAL_SYNC")
DOOR_POSES = ("SEALED", "CRACKED", "LIFTED")

# Expansion-20 SimulationOverride contracts for vital compiled LLVM / shader cards
BEZIER_VJP_CONTRACT = SimulationOverride(
    "holodeck-bezier-vjp",
    (
        OverridePort("signal_floor", "in", (TensorMessage("height_m", "f64", (48, 48)),)),
        OverridePort("control_cage", "out", (TensorMessage("C", "f64", (19, 19)),)),
    ),
    local_row="holodeck.bezier.vjp.llvm",
)
SLEW_STEP_CONTRACT = SimulationOverride(
    "holodeck-slew-integrator",
    (
        OverridePort("grad_c", "in", (TensorMessage("dE_dC", "f64", (19, 19)),)),
        OverridePort("cage_next", "out", (TensorMessage("C_next", "f64", (19, 19)),)),
    ),
    local_row="holodeck.slew.step.llvm",
)
HOLODECK_SHADER_CONTRACT = SimulationOverride(
    "holodeck-6screen-shader",
    (
        OverridePort("floor_tex", "in", (TensorMessage("floor_rgba", "f64", (48, 48, 4)),)),
        OverridePort("screen_rgb", "out", (TensorMessage("screens", "f64", (6, 256, 256, 3)),)),
    ),
    local_row="holodeck.shader.offaxis.glsl430",
)


def _attach_board_mesh(mesh: Machine, design: pcb.Machine, extra_attrs: dict) -> None:
    """Lay out the real PCB via ``board_from_pcb`` and mount its mesh inside the chassis."""
    main_layout = board_from_pcb.lay_out(design, "main")
    rev = board_layout.fabrication_key(board_layout.fabrication_files(main_layout))
    bw, bh = main_layout.design.width * 0.001, main_layout.design.height * 0.001
    board_parts = board_layout.board_mesh(
        main_layout, f"{mesh.identity}.main",
        (-0.5 * bw, 0.012, -0.5 * DEPTH - 0.5 * bh), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0),
    )
    board_parts[0].attributes.update(
        role="circuit-board", pcb_machine=asdict(design), fab_revision=rev, **extra_attrs,
    )
    mesh.parts.extend(board_parts)


def _add_rear_lc_ports(unit: Machine, design: pcb.Machine, y: float, depth: float) -> None:
    """Mount rear LC-simplex fiber adapters clear of the right-rear mains inlet."""
    lc_ports = [c for c in design.connectors if c.kind == "lc-simplex"]
    for idx, port in enumerate(lc_ports):
        parts = cbin.lc_adapter(
            f"{unit.identity}.{port.name}",
            (-0.172 + 0.036 * idx, y, -depth),
            (0.0, 0.0, -1.0), (0.0, 1.0, 0.0),
            duplex=False, caps=False,
        )
        port.part = parts[1].identity
        unit.parts.extend(parts)


def _add_knob(
    unit: Machine,
    design: pcb.Machine,
    pin: str,
    label: str,
    x: float,
    y: float,
    face: float,
    *,
    positions: tuple[str, ...] | None = None,
) -> None:
    spec: dict = {
        "control_role": pin,
        "control_label": label,
        "law_column": pin,
        "setting": pin,
        "control_sweep_deg": 240.0 if positions is None else 90.0,
        "control_step": 1.0 if positions is not None else 0.05,
        "control_multiplicative": False,
    }
    if positions is not None:
        spec["control_positions"] = list(positions)
    k_parts, k_lines = lab.knob(unit.identity, pin, x, y, face, spec, angle_deg=0.0)
    unit.parts.extend(k_parts)
    unit.lines.extend(k_lines)
    next(c for c in design.connectors if c.name == pin).part = k_parts[0].identity
    unit.parts.append(print_labels.decal(
        f"{unit.identity}.{pin}_lbl", label,
        (x - 0.018, y - 0.020, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0034, ink="pad-white",
    ))


def _add_lit_button(
    unit: Machine,
    design: pcb.Machine,
    pin: str,
    label: str,
    x: float,
    y: float,
    face: float,
    colour: str,
) -> None:
    b_parts, b_lines = led_parts.lit_button(
        unit.identity, pin, x, y, face, colour,
        {"control_role": "button", "setting": pin, "law_column": pin, "control_label": label, "latched": True},
        {"column": f"{pin}_lamp", "threshold": 0.5},
    )
    unit.parts.extend(b_parts)
    unit.lines.extend(b_lines)
    next(c for c in design.connectors if c.name == pin).part = b_parts[0].identity
    unit.parts.append(print_labels.decal(
        f"{unit.identity}.{pin}_lbl", label,
        (x - 0.016, y - 0.018, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0034, ink="pad-white",
    ))


# =====================================================================
# 1. HOLODECK BEZIER SURFACE PROGRAMMER (4U)
# =====================================================================

def bezier_programmer_board() -> pcb.Machine:
    """PCB for the continuous slew-limited piecewise bicubic Bezier floor solver."""
    los_mem = pcb.memory_chip("los_mesh_ram", "flash", 16 << 20, part="W25Q80BV carrier", image="los-mesh.bin")
    bern_chip = pcb.Chip(
        "bernstein_basis", "nodus",
        (pcb.Pin("t_grid", "in", TENSORS), pcb.Pin("basis_bd", "out", TENSORS)),
        source="robofluid_holodeck_laws.holodeck_bernstein3",
        settings={"llvm_law": "holodeck_bernstein3", "patches": 6, "samples_per_patch": 8},
        bus=("los_mesh_ram",),
    )
    metric_chip = pcb.Chip(
        "riemann_metric", "nodus",
        (
            pcb.Pin("cage_in", "in", TENSORS),
            pcb.Pin("basis_in", "in", TENSORS),
            pcb.Pin("floor_surface", "out", TENSORS),
            pcb.Pin("boot_slope", "out", TENSORS),
        ),
        source="robofluid_holodeck_laws.holodeck_surface_eval",
        settings={"llvm_law": "holodeck_surface_eval", "metric": "sqrt(1+Sx^2+Sz^2)"},
    )
    ctrl_chip = pcb.Chip(
        "slew_params", "nodus",
        (
            pcb.Pin("phase_in", "in", TENSORS),
            pcb.Pin("gain", "state", F64),
            pcb.Pin("damping", "state", F64),
            pcb.Pin("slew_vmax", "state", F64),
            pcb.Pin("c1_weight", "state", F64),
            pcb.Pin("retract_behind", "state", BIT),
            pcb.Pin("signal_floor", "out", TENSORS),
            pcb.Pin("actuator_out", "out", TENSORS),
        ),
        source="robofluid_holodeck_laws.step_floor",
        settings={"xtal": True, "clock": "24 MHz", "cage_shape": [19, 19]},
        bus=("los_mesh_ram",),
    )
    # Dedicated inter-card register latch (acyclic DAG: slew_params -> VJP card -> latch -> slew card -> metric)
    grad_latch = pcb.Chip(
        "vjp_grad_latch", "nodus",
        (pcb.Pin("grad_in", "in", TENSORS), pcb.Pin("grad_out", "out", TENSORS)),
        source="robofluid_holodeck_laws.grad_latch",
    )
    main = pcb.Board(
        "main",
        [los_mem, bern_chip, metric_chip, ctrl_chip, grad_latch],
        traces=[
            pcb.Trace("bernstein_basis.basis_bd", ("riemann_metric.basis_in",)),
        ],
    )
    connectors = [
        pcb.Connector("phase_in", "slew_params.phase_in", kind="lc-simplex"),
        pcb.Connector("floor_surface", "riemann_metric.floor_surface", kind="lc-simplex"),
        pcb.Connector("boot_slope", "riemann_metric.boot_slope", kind="lc-simplex"),
        pcb.Connector("actuator_out", "slew_params.actuator_out", kind="lc-simplex"),
        pcb.Connector("gain", "slew_params.gain", kind="panel-control"),
        pcb.Connector("damping", "slew_params.damping", kind="panel-control"),
        pcb.Connector("slew_vmax", "slew_params.slew_vmax", kind="panel-control"),
        pcb.Connector("c1_weight", "slew_params.c1_weight", kind="panel-control"),
        pcb.Connector("retract_behind", "slew_params.retract_behind", kind="panel-control"),
    ]
    design = pcb.Machine(BEZIER_ID, [main], connectors=connectors)
    # Seat the two compiled LLVM expansion-20 cards cleanly in series on the motherboard:
    #   slew_params.signal_floor -> surface_energy_vjp -> vjp_grad_latch -> slew_integrator -> riemann_metric.cage_in
    BEZIER_VJP_CONTRACT.connect(
        design, "main", "surface_energy_vjp",
        {"signal_floor": "slew_params.signal_floor", "control_cage": "vjp_grad_latch.grad_in"},
    )
    SLEW_STEP_CONTRACT.connect(
        design, "main", "slew_integrator",
        {"grad_c": "vjp_grad_latch.grad_out", "cage_next": "riemann_metric.cage_in"},
    )
    pcb.check_memory(design)
    return design


def bezier_programmer_unit(*, cabled: bool = False) -> Machine:
    design = bezier_programmer_board()
    unit, (_, y), face = rack.rack_chassis(
        design.name, "ROBOFLUID BEZIER PROGRAMMER", "CONTINUOUS LLVM VJP + SLEW CAGE",
        units=4, depth=DEPTH, rated_w=45,
    )
    unit.parts.append(print_labels.decal(
        f"{BEZIER_ID}.title", "ROBOFLUID BEZIER PROGRAMMER  [LLVM VJP]",
        (-0.175, y + 0.056, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0052, ink="pad-white",
    ))
    unit.parts.extend(segment_display.window(f"{BEZIER_ID}.lag_win", (0.145, y + 0.028), (0.048, 0.018), face))
    unit.parts.extend(segment_display.field(
        BEZIER_ID, "front_lag_mm", "000", 0.118, y + 0.028, face,
        height=0.014, colour="blue", column="front_lag_mm", fmt="{:03d}", label="LAG MM",
    ))

    for pin, label, x in (
        ("gain", "GAIN", -0.155),
        ("damping", "DAMP", -0.092),
        ("slew_vmax", "SLEW", -0.029),
        ("c1_weight", "C1/C0", 0.034),
    ):
        _add_knob(unit, design, pin, label, x, y - 0.012, face)
    _add_lit_button(unit, design, "retract_behind", "RETRACT", 0.145, y - 0.022, face, "amber")

    _add_rear_lc_ports(unit, design, y, DEPTH)
    _attach_board_mesh(unit, design, {"holodeck_bezier_programmer": True})
    automation.fit(unit)
    return unit


# =====================================================================
# 2. OMNIDIRECTIONAL FRICTION-SLIDING TREADMILL CONTROLLER (3U)
# =====================================================================

def treadmill_controller_board() -> pcb.Machine:
    """PCB for the friction-sliding treadmill with enable & slew-cap lockout."""
    fric_chip = pcb.Chip(
        "coulomb_friction", "nodus",
        (
            pcb.Pin("boot_slope", "in", TENSORS),
            pcb.Pin("treadmill_en", "state", BIT),
            pcb.Pin("belt_slew", "state", F64),
            pcb.Pin("mu_grip", "state", F64),
            pcb.Pin("mu_slide", "state", F64),
            pcb.Pin("phase_out", "out", TENSORS),
            pcb.Pin("interlock_out", "out", BIT),
        ),
        source="robofluid_holodeck_laws.holodeck_treadmill",
        settings={
            "llvm_law": "holodeck_treadmill",
            "precedent": "turing/src/compiler/vehicle_native_deployment.py:symbolic_roller_fixture_equations",
            "xtal": True, "clock": "16 MHz",
        },
    )
    main = pcb.Board("main", [fric_chip])
    connectors = [
        pcb.Connector("boot_slope", "coulomb_friction.boot_slope", kind="lc-simplex"),
        pcb.Connector("phase_out", "coulomb_friction.phase_out", kind="lc-simplex"),
        pcb.Connector("interlock_out", "coulomb_friction.interlock_out", kind="lc-simplex"),
        pcb.Connector("treadmill_en", "coulomb_friction.treadmill_en", kind="panel-control"),
        pcb.Connector("belt_slew", "coulomb_friction.belt_slew", kind="panel-control"),
        pcb.Connector("mu_grip", "coulomb_friction.mu_grip", kind="panel-control"),
        pcb.Connector("mu_slide", "coulomb_friction.mu_slide", kind="panel-control"),
    ]
    return pcb.Machine(TREADMILL_ID, [main], connectors=connectors)


def treadmill_controller_unit() -> Machine:
    design = treadmill_controller_board()
    unit, (_, y), face = rack.rack_chassis(
        design.name, "TREADMILL FRICTION-SLIDE", "ESCAPE INTERLOCK + BELT SLEW",
        units=3, depth=DEPTH, rated_w=35,
    )
    unit.parts.append(print_labels.decal(
        f"{TREADMILL_ID}.title", "TREADMILL FRICTION-SLIDE  [ESCAPE INTERLOCK]",
        (-0.175, y + 0.038, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0048, ink="pad-white",
    ))
    unit.parts.extend(segment_display.window(f"{TREADMILL_ID}.pwr_win", (0.145, y + 0.006), (0.046, 0.017), face))
    unit.parts.extend(segment_display.field(
        TREADMILL_ID, "friction_power_w", "000", 0.118, y + 0.006, face,
        height=0.013, colour="red", column="friction_power_w", fmt="{:03d}", label="PWR W",
    ))

    _add_lit_button(unit, design, "treadmill_en", "TREADMILL", -0.155, y - 0.010, face, "red")
    for pin, label, x in (
        ("belt_slew", "BELT SLEW", -0.075),
        ("mu_grip", "MU GRIP", 0.000),
        ("mu_slide", "MU SLIDE", 0.070),
    ):
        _add_knob(unit, design, pin, label, x, y - 0.010, face)

    _add_rear_lc_ports(unit, design, y, DEPTH)
    _attach_board_mesh(unit, design, {"holodeck_treadmill_ctrl": True})
    automation.fit(unit)
    return unit


# =====================================================================
# 3. 6-SCREEN OFF-AXIS SHADER & CENTER-WALL WIDE-LENS DRIVER (3U)
# =====================================================================

def shader_driver_board() -> pcb.Machine:
    """PCB for the 6-screen off-axis projection + center-wall wide-lens shader."""
    shader_rom = pcb.memory_chip("shader_rom", "flash", 4 << 20, part="W25Q80BV carrier", image="robofluid-shader.bin")
    proj_chip = pcb.Chip(
        "offaxis_projector", "nodus",
        (
            pcb.Pin("floor_surface", "in", TENSORS),
            pcb.Pin("phase_in", "in", TENSORS),
            pcb.Pin("view_mode", "state", I32),
            pcb.Pin("backface_alpha", "state", F64),
            pcb.Pin("fresnel_refl", "state", F64),
            pcb.Pin("corner_seam", "state", BIT),
            pcb.Pin("shadow_pass", "state", BIT),
            pcb.Pin("floor_tex", "out", TENSORS),
        ),
        source="robofluid_holodeck.shader_driver",
        settings={
            "shader_frag": "engine_toy/shaders/robofluid_holodeck.frag",
            "view_modes": list(VIEW_MODES),
            "wall_cam_fov_deg": 136.0,
            "xtal": True, "clock": "27 MHz",
        },
        bus=("shader_rom",),
    )
    screen_enc = pcb.Chip(
        "screen_encoder", "nodus",
        (pcb.Pin("screen_in", "in", TENSORS), pcb.Pin("monitor_out", "out", TENSORS)),
        source="robofluid_holodeck.screen_encoder",
    )
    main = pcb.Board("main", [shader_rom, proj_chip, screen_enc])
    connectors = [
        pcb.Connector("floor_surface", "offaxis_projector.floor_surface", kind="lc-simplex"),
        pcb.Connector("phase_in", "offaxis_projector.phase_in", kind="lc-simplex"),
        pcb.Connector("monitor_out", "screen_encoder.monitor_out", kind="lc-simplex"),
        pcb.Connector("view_mode", "offaxis_projector.view_mode", kind="panel-control"),
        pcb.Connector("backface_alpha", "offaxis_projector.backface_alpha", kind="panel-control"),
        pcb.Connector("fresnel_refl", "offaxis_projector.fresnel_refl", kind="panel-control"),
        pcb.Connector("corner_seam", "offaxis_projector.corner_seam", kind="panel-control"),
        pcb.Connector("shadow_pass", "offaxis_projector.shadow_pass", kind="panel-control"),
    ]
    design = pcb.Machine(SHADER_ID, [main], connectors=connectors)
    HOLODECK_SHADER_CONTRACT.connect(
        design, "main", "holodeck_shader_card",
        {"floor_tex": "offaxis_projector.floor_tex", "screen_rgb": "screen_encoder.screen_in"},
    )
    pcb.check_memory(design)
    return design


def shader_driver_unit() -> Machine:
    design = shader_driver_board()
    unit, (_, y), face = rack.rack_chassis(
        design.name, "6-SCREEN SHADER DRIVER", "WIDE-LENS BACKFACE ALPHA + FRESNEL",
        units=3, depth=DEPTH, rated_w=30,
    )
    unit.parts.append(print_labels.decal(
        f"{SHADER_ID}.title", "6-SCREEN SHADER  [WIDE-LENS BACKFACE + FRESNEL]",
        (-0.175, y + 0.038, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0046, ink="pad-white",
    ))
    _add_knob(unit, design, "view_mode", "VIEW MODE", -0.145, y - 0.010, face, positions=VIEW_MODES)
    _add_knob(unit, design, "backface_alpha", "BF ALPHA", -0.045, y - 0.010, face)
    _add_knob(unit, design, "fresnel_refl", "FRESNEL", 0.035, y - 0.010, face)
    _add_lit_button(unit, design, "corner_seam", "SEAM", 0.112, y - 0.010, face, "green")
    _add_lit_button(unit, design, "shadow_pass", "SHADOW", 0.170, y - 0.010, face, "amber")

    _add_rear_lc_ports(unit, design, y, DEPTH)
    _attach_board_mesh(unit, design, {"holodeck_shader_driver": True})
    automation.fit(unit)
    return unit


# =====================================================================
# 4. HYDRAULIC POWER UNIT & AUTOMATIC CAR-TRUNK WALL CONTROLLER (4U)
# =====================================================================

def hydraulic_hpu_board() -> pcb.Machine:
    """PCB for the Hydraulic Power Unit & 4-bar automatic trunk-lift wall door."""
    hpu_chip = pcb.Chip(
        "hpu_controller", "nodus",
        (
            pcb.Pin("treadmill_interlock", "in", BIT),
            pcb.Pin("wall_release", "state", BIT),
            pcb.Pin("pump_run", "state", BIT),
            pcb.Pin("door_pose", "state", I32),
            pcb.Pin("cylinder_cmd", "out", TENSORS),
        ),
        source="robofluid_holodeck_laws.simulate_hydraulic_trunk_lift",
        settings={
            "hydraulics_model": "engine_toy.hydraulics.HydraulicCircuit",
            "relief_bar": 185.0,
            "pilot_bar": 35.0,
            "wall_mass_kg": 680.0,
            "door_poses": list(DOOR_POSES),
            "xtal": True, "clock": "16 MHz",
        },
    )
    main = pcb.Board("main", [hpu_chip])
    connectors = [
        pcb.Connector("treadmill_interlock", "hpu_controller.treadmill_interlock", kind="lc-simplex"),
        pcb.Connector("cylinder_cmd", "hpu_controller.cylinder_cmd", kind="lc-simplex"),
        pcb.Connector("wall_release", "hpu_controller.wall_release", kind="panel-control"),
        pcb.Connector("pump_run", "hpu_controller.pump_run", kind="panel-control"),
        pcb.Connector("door_pose", "hpu_controller.door_pose", kind="panel-control"),
    ]
    return pcb.Machine(HPU_ID, [main], connectors=connectors)


def hydraulic_hpu_unit() -> Machine:
    design = hydraulic_hpu_board()
    unit, (_, y), face = rack.rack_chassis(
        design.name, "HYDRAULIC WALL-TRUNK HPU", "185 BAR / 35 BAR PILOT / 4-BAR LIFT",
        units=4, depth=DEPTH, rated_w=85,
    )
    unit.parts.append(print_labels.decal(
        f"{HPU_ID}.title", "HYDRAULIC WALL-TRUNK HPU  [185 BAR / 4-BAR LIFT]",
        (-0.175, y + 0.056, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0048, ink="pad-white",
    ))

    unit.parts.extend(segment_display.window(f"{HPU_ID}.bar_win", (0.145, y + 0.026), (0.046, 0.017), face))
    unit.parts.extend(segment_display.field(
        HPU_ID, "pressure_bar", "000", 0.118, y + 0.026, face,
        height=0.013, colour="green", column="pressure_bar", fmt="{:03d}", label="BAR",
    ))
    unit.parts.extend(segment_display.window(f"{HPU_ID}.temp_win", (0.145, y - 0.026), (0.046, 0.017), face))
    unit.parts.extend(segment_display.field(
        HPU_ID, "oil_temp_c", "021", 0.118, y - 0.026, face,
        height=0.013, colour="blue", column="oil_temp_c", fmt="{:03d}", label="OIL C",
    ))

    _add_lit_button(unit, design, "wall_release", "RELEASE", -0.155, y - 0.010, face, "red")
    _add_lit_button(unit, design, "pump_run", "HPU PUMP", -0.085, y - 0.010, face, "green")
    _add_knob(unit, design, "door_pose", "WALL POSE", 0.015, y - 0.010, face, positions=DOOR_POSES)

    _add_rear_lc_ports(unit, design, y, DEPTH)
    _attach_board_mesh(unit, design, {"holodeck_hydraulic_hpu": True})
    automation.fit(unit)
    return unit


# =====================================================================
# 5. EXTERNAL SUPERVISOR CONSOLE + REST + AUTOMATION CONTROLLER (4U)
# =====================================================================

def supervisor_console_board(*, address: str = "10.40.0.66") -> pcb.Machine:
    """External operator console with REST interface + DE-9 automation out."""
    manifest = {
        "rest": 1,
        "machine": SUPERVISOR_ID,
        "address": address,
        "port": "eth0",
        "endpoints": [
            {"method": "PUT", "path": "/treadmill/enable", "type": "bool", "to": "controls.treadmill_en"},
            {"method": "PUT", "path": "/treadmill/slew", "type": "f64", "to": "controls.belt_slew"},
            {"method": "PUT", "path": "/wall/pose", "type": "i32", "to": "controls.door_pose"},
            {"method": "GET", "path": "/state", "type": "record", "from": "state"},
        ],
    }
    net = rest_chip.network_board(manifest)
    disk = pcb.memory_chip("log_flash", "disk", 32 << 20, part="W25Q80BV carrier", image="holodeck-log.img")
    net.chips.append(disk)
    rest_ic = next(c for c in net.chips if c.kind == "rest")
    rest_ic.bus = (disk.name,)

    sup_chip = pcb.Chip(
        "supervisor_mcu", "nodus",
        (
            pcb.Pin("monitor_in", "in", TENSORS),
            pcb.Pin("cylinder_in", "in", TENSORS),
            pcb.Pin("automation_out", "out", TENSORS),
        ),
        source="robofluid_holodeck_rack.supervisor_tick",
        settings={"role": "external-holodeck-supervisor", "xtal": True, "clock": "16 MHz"},
        bus=(disk.name,),
    )
    main = pcb.Board("main", [sup_chip])
    ribbon = pcb.Ribbon("bus-sup-net", "main", "network", 10, carries={}, ground=(2, 4, 6, 8, 10), buses=("log_flash",))
    connectors = [
        pcb.Connector("eth0", "phy.line", f"{SUPERVISOR_ID}.eth0", kind="rj45"),
        pcb.Connector("monitor_in", "supervisor_mcu.monitor_in", kind="lc-simplex"),
        pcb.Connector("cylinder_in", "supervisor_mcu.cylinder_in", kind="lc-simplex"),
        pcb.Connector("automation_out", "supervisor_mcu.automation_out", kind="de9"),
    ]
    design = pcb.Machine(SUPERVISOR_ID, [main, net], ribbons=[ribbon], connectors=connectors)
    pcb.check_memory(design)
    return design


def supervisor_console_unit() -> Machine:
    design = supervisor_console_board()
    unit, (_, y), face = rack.rack_chassis(
        design.name, "EXTERNAL HOLODECK SUPERVISOR", "WALL-CAM MONITOR + DE-9 AUTOMATION OUT",
        units=4, depth=DEPTH, rated_w=25,
    )
    unit.parts.append(print_labels.decal(
        f"{SUPERVISOR_ID}.title", "EXTERNAL HOLODECK SUPERVISOR  [WALL-CAM MONITOR]",
        (-0.175, y + 0.056, face + 0.001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0046, ink="pad-white",
    ))
    # Smoked-glass wide-lens wall-camera viewport embedded right in the supervisor bezel!
    unit.parts.extend(segment_display.window(f"{SUPERVISOR_ID}.cam_viewport", (-0.04, y - 0.006), (0.120, 0.048), face))
    unit.parts.append(_box(
        f"{SUPERVISOR_ID}.eth0", (0.155, y - 0.010, -DEPTH - 0.012), (0.175, y + 0.010, -DEPTH + 0.002),
        "black-nylon", role="rj45",
    ))
    # Rear DE-9 male automation out port (controller does not get servoed itself)
    unit.parts.append(_box(
        f"{SUPERVISOR_ID}.automation_out", (0.095, y - 0.010, -DEPTH - 0.014), (0.128, y + 0.008, -DEPTH + 0.002),
        "nickel-plate", role="automation-port", flow="out",
    ))
    next(c for c in design.connectors if c.name == "automation_out").part = f"{SUPERVISOR_ID}.automation_out"
    _add_rear_lc_ports(unit, design, y, DEPTH)
    _attach_board_mesh(unit, design, {"automation": False, "holodeck_supervisor": True})
    return unit


# =====================================================================
# 6. INTER-MACHINE FIBER & AUTOMATION BENCH PLAN + CUSTOM EXTERNAL CASING
# =====================================================================

def holodeck_pcb_bench() -> pcb.Bench:
    """Complete fiber-cabled & DE-9 automated bench connecting all 5 machines."""
    boards = [
        bezier_programmer_board(),
        treadmill_controller_board(),
        shader_driver_board(),
        hydraulic_hpu_board(),
        supervisor_console_board(),
    ]
    cables = [
        pcb.Cable(f"{TREADMILL_ID}.phase_out", f"{BEZIER_ID}.phase_in"),
        pcb.Cable(f"{TREADMILL_ID}.phase_out", f"{SHADER_ID}.phase_in"),
        pcb.Cable(f"{BEZIER_ID}.boot_slope", f"{TREADMILL_ID}.boot_slope"),
        pcb.Cable(f"{BEZIER_ID}.floor_surface", f"{SHADER_ID}.floor_surface"),
        pcb.Cable(f"{TREADMILL_ID}.interlock_out", f"{HPU_ID}.treadmill_interlock"),
        pcb.Cable(f"{SHADER_ID}.monitor_out", f"{SUPERVISOR_ID}.monitor_in"),
        pcb.Cable(f"{HPU_ID}.cylinder_cmd", f"{SUPERVISOR_ID}.cylinder_in"),
    ]
    return pcb.Bench(boards, cables)


def hydraulic_reservoir_sidecar() -> Machine:
    """Heavy industrial steel hydraulic oil reservoir, pump motor, cooler fins,
    and nitrogen/bladder accumulator bolted onto the side of the custom casing."""
    m = _machine(
        "holodeck-hydraulic-sidecar",
        "External Hydraulic Power Reservoir & Cooler",
        "40L bladder-separated hydraulic reservoir, 185 bar pump motor, oil-to-air cooler, and relief manifold.",
    )
    # 40L welded steel tank
    m.parts.append(_box(f"{m.identity}.tank", (0.0, 0.04, -0.34), (0.36, 0.52, 0.34), "steel-plate", role="hydraulic-tank"))
    # Electric pump motor drum on top of reservoir deck
    m.parts.append(cbin._lathe(
        f"{m.identity}.pump_motor", (0.18, 0.52, -0.10), (0.0, 1.0, 0.0),
        [(0.0, 0.115), (0.30, 0.115), (0.32, 0.095)], "cast-iron", role="hydraulic-pump",
    ))
    # Pressure relief & 35 bar pilot manifold block
    m.parts.append(_box(f"{m.identity}.valve_manifold", (0.05, 0.52, 0.08), (0.28, 0.72, 0.28), "aluminium", role="hydraulic-manifold"))
    # Oil-to-air finned cooler core on the side
    m.parts.append(_box(f"{m.identity}.oil_cooler", (0.02, 0.76, -0.26), (0.34, 1.18, 0.24), "black_anodize", role="hydraulic-cooler"))
    # Nitrogen/bladder pressure accumulator bottle
    m.parts.append(cbin._lathe(
        f"{m.identity}.accumulator", (0.18, 1.20, 0.14), (0.0, 1.0, 0.0),
        [(0.0, 0.075), (0.42, 0.075), (0.48, 0.045)], "steel-plate", role="hydraulic-accumulator",
    ))
    for part in m.parts[1:]:
        m.lines.append(_contact(f"{m.identity}.mounts_{part.identity.rsplit('.', 1)[1]}", m.parts[0].identity, part.identity))
    return m


def custom_holodeck_rack(*, door_open_deg: float = 0.0, cabled: bool = False) -> Machine:
    """Assemble the 5-machine rack inside its sinister heavy custom casing + side HPU tank."""
    rows = [
        [(HPU_ID, hydraulic_hpu_unit())],
        [(TREADMILL_ID, treadmill_controller_unit())],
        [(BEZIER_ID, bezier_programmer_unit())],
        [(SHADER_ID, shader_driver_unit())],
        [(SUPERVISOR_ID, supervisor_console_unit())],
    ]
    # 22U closed rack covers 4+3+4+3+4 = 18U + IBM 8228 MAU + smoked-glass cabinet door
    racked = crt_bench.racked_bench(
        f"{RACK_IDENTITY}-core",
        "Robofluid Holodeck Rack Core",
        "Fabricator-built Bezier programmer, friction-sliding treadmill, 6-screen shader, hydraulic HPU, supervisor.",
        22,
        rows,
        [],
        rack_style="open",
        keep_order=True,
        mau=True,
        binder=False,
        remote_wall=True,
    )

    # Wrap in a heavy custom dark steel enclosure with smoked-glass door + side hydraulic bay
    enclosure = rack_cabinet.rack_cabinet(22, door_open_deg=door_open_deg, binder=False)
    sidecar = hydraulic_reservoir_sidecar()

    from light_table_scene import Placement, compose
    from modular_assembly import AssembledMachine

    doc = compose([
        Placement("rack", racked, (0.0, 0.0, 0.0)),
        Placement("enclosure", enclosure, (0.0, 0.0, 0.0)),
        Placement("hydraulic_bay", sidecar, (rack_parts.OUTSIDE_HALF + 0.02, 0.0, -0.35)),
    ])
    doc["holodeck_custom_rack"] = True
    return AssembledMachine(
        RACK_IDENTITY,
        "Robofluid Holodeck External Custom Rack",
        "Custom-cased external rack holding the Fabricator-built Bezier programmer, treadmill friction controller, "
        "6-screen shader driver, hydraulic trunk-lift HPU, supervisor console, and 40L hydraulic bay.",
        doc,
    )


# =====================================================================
# 7. REAL HOUSE FABRICATOR BUILD FOR EVERY BOARD & EXPANSION CARD
# =====================================================================

def fabricate_holodeck_rack_boards(output_dir: str | Path) -> dict[str, object]:
    """Run every Holodeck rack motherboard & expansion card through the real
    House Fabricator (``fabricator_rack`` -> ``Server.fabricate`` -> ``FabBus``)
    and verify 64-char fabrication keys + soldered components + OBJ workpieces."""
    import network
    from fab_process import FabBus, workpiece_mesh
    from fabricator import fabricator_rack
    from machine_obj import part_obj
    from server_os import Server

    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({
        name: {"nodes": [n for n in nodes if n["identity"].startswith(name + "/")]}
        for name, _, _ in network.FABRICATOR
    })

    targets = [
        (f"{BEZIER_ID}.main", bezier_programmer_board(), "main"),
        (f"{TREADMILL_ID}.main", treadmill_controller_board(), "main"),
        (f"{SHADER_ID}.main", shader_driver_board(), "main"),
        (f"{HPU_ID}.main", hydraulic_hpu_board(), "main"),
        (f"{SUPERVISOR_ID}.main", supervisor_console_board(), "main"),
        (f"{SUPERVISOR_ID}.network", supervisor_console_board(), "network"),
    ]

    records: dict[str, dict] = {}
    for label, design, board_name in targets:
        bus = FabBus()
        server = Server(manifests, bus)
        layout = board_from_pcb.lay_out(design, board_name)
        expected_key = board_layout.fabrication_key(board_layout.fabrication_files(layout))
        order, stock = server.fabricate(layout)
        if stock:
            raise RuntimeError(f"Fabricator stock shortfall for {label}: {stock}")
        for _ in range(1200):
            server.tick(15.0)
            if order.state in ("done", "failed"):
                break
        if order.state != "done":
            raise RuntimeError(f"Fabricator failed on {label}: state={order.state}")
        if not bus.finished_outputs:
            raise RuntimeError(f"Fabricator produced no finished board for {label}")
        (workpiece,) = bus.finished_outputs.values()
        if workpiece.fabrication_key != expected_key:
            raise RuntimeError(f"Fabrication key mismatch on {label}")

        # Emit real physical workpiece OBJ mesh
        mesh_parts = workpiece_mesh(layout, workpiece, label, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        board_dir = out_root / "boards" / label
        board_dir.mkdir(parents=True, exist_ok=True)
        m_wrap = _machine(label, label, f"Fabricated PCB workpiece {label}")
        m_wrap.parts.extend(mesh_parts)
        from studio_parts import studio_part
        obj_text, mtl_text = part_obj(studio_part(label, m_wrap))
        (board_dir / f"{label}.obj").write_text(obj_text, encoding="utf-8")
        (board_dir / f"{label}.mtl").write_text(mtl_text, encoding="utf-8")

        records[label] = {
            "state": order.state,
            "where": "collected",
            "fabrication_key": workpiece.fabrication_key,
            "soldered": sorted(workpiece.soldered),
            "obj": str(board_dir / f"{label}.obj"),
        }

    manifest_path = out_root / "fabricator-manifest.json"
    summary = {"rack": RACK_IDENTITY, "boards": records}
    manifest_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    return summary


manufacture.declare_catalogue(
    RACK_IDENTITY,
    (BEZIER_ID, TREADMILL_ID, SHADER_ID, HPU_ID, SUPERVISOR_ID),
    make="Studio",
    version="1",
    lot="holodeck-casing-1",
    batch="0",
    made_by=manufacture.FABRICATOR["assembler"],
)
