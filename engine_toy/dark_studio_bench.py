"""Dark Studio laboratory lens, lamps & lasers bench, tripod camera and integrated rack.

Brings Dark Studio up to parity with Bright Studio's working camera, rack and
photo contracts while keeping Dark Studio's felt-lined room geometry and adding:

  * A damped M6 honeycomb optical breadboard on the black-felt product stage.
  * Multi-wavelength laser bank (532 nm green, 633 nm HeNe red, 488 nm cyan)
    plus a broadband collimated lab lamp, wired through ``stage_programmer`` and
    three ``convenience_pot`` trims with relaxed catenary cabling.
  * Coaxial dovetail optical rail + kinematic mirror mounts + 50:50 cube
    beamsplitter + N-BK7/SF5 achromat on an XYZ micrometer stage + variable leaf
    iris diaphragm + 600 lines/mm diffraction grating + SF5 equilateral prism on a
    rotary stage + gobo screen + sensor card + conical beam dump.
  * A dedicated ``studio_camera_head`` mounted on ``studio_mounts.on_tripod``
    framed directly onto the optical bench and gobo/sensor plane.
  * A 16U Dark Studio optics rack mirroring ``photo_rack.py``: switched power
    PDU, shutter/laser sync distributor, and the 3U Adaptive Volumetric Light
    Processor machine (``nodus.studio.volumetric.adaptive_grid``).
  * Unified photo-config export supporting both Studio Phong + native T5 laser
    ribbons (``marble_laser_ribbons.js`` / ``studio_beam_preview_worker.py``)
    and native Ray Tracing + T4 wave route (``studio_wave_route.py``).
"""
from __future__ import annotations

from dataclasses import asdict
import math

import numpy as np

import connector_bin as cbin
import lab_instrument as lab
import light_table_parts as ltp
import optical_bench_parts as obp
from light_table_scene import Placement, compose, compose_programmed_lasers, yaw
from modular_assembly import AssembledMachine
from photo_desk import CRYSTAL
from room_parts import _box
from studio_mounts import on_tripod
from studio_room_parts import (
    DARK_BACK,
    DARK_DEPTH,
    DARK_FRONT,
    DARK_WIDTH,
    floor_opening,
    product_stage,
    studio_camera_head,
)
from studio_service_parts import signal_patch

RACK_IDENTITY = "dark-studio-optics-rack"
VOLUMETRIC_IDENTITY = "adaptive-volumetric-light"
VOLUMETRIC_ROW_SOURCE = "nodus.studio.volumetric.adaptive_grid"
OPTICS_SYNC_SOURCE = "nodus.studio.dark_optics_sync"

#: Beam axis height above the optical breadboard deck (metres).
#: Chosen so the rail + carrier + XYZ micrometer stage + SM1 achromat doublet
#: aligns coaxially with all lasers, beamsplitter, mirrors, iris, grating & prism.
BEAM_HEIGHT_ABOVE_BOARD_M = 0.116


def volumetric_light_card(name: str = VOLUMETRIC_IDENTITY):
    """PCB card for the 3U Adaptive Volumetric Light Processor rack unit."""
    import pcb

    signal_f64 = lambda meaning: pcb.Signal("f64", 1, 1, 60.0, meaning)  # noqa: E731
    pins = (
        pcb.Pin("brick_order", "in", pcb.TENSOR_HANDLE),
        pcb.Pin("brick_reply", "out", pcb.TENSOR_HANDLE),
        pcb.Pin("wave_tick", "in", pcb.Signal("i64", 1, 1, 60.0, "greedy wave trigger")),
        pcb.Pin("haze_sigma", "in", signal_f64("atmospheric extinction sigma_t (m^-1)")),
        pcb.Pin("scatter_albedo", "in", signal_f64("single-scattering albedo")),
        pcb.Pin("phase_g", "in", signal_f64("Henyey-Greenstein asymmetry g")),
        pcb.Pin("lod_mode", "in", pcb.Signal("i32", 1, 1, 60.0, "adaptive brick bin mode")),
        pcb.Pin("t4_boundary", "in", pcb.Signal("i32", 1, 1, 60.0, "T4 wave boundary toggle")),
    )
    chip = pcb.Chip(
        "volumetric_router", "nodus", pins,
        source=VOLUMETRIC_ROW_SOURCE,
        settings={"xtal": True, "clock": CRYSTAL, "bins": [4, 8, 16], "batches": [1, 4, 16, 64]},
    )
    return pcb.Machine(
        name,
        [pcb.Board("card", [chip])],
        [
            pcb.Connector("haze", "volumetric_router.haze_sigma", f"{name}.knob_haze", "panel-control"),
            pcb.Connector("albedo", "volumetric_router.scatter_albedo", f"{name}.knob_albedo", "panel-control"),
            pcb.Connector("phase", "volumetric_router.phase_g", f"{name}.knob_phase_g", "panel-control"),
            pcb.Connector("lod", "volumetric_router.lod_mode", f"{name}.button_lod", "panel-control"),
            pcb.Connector("t4", "volumetric_router.t4_boundary", f"{name}.button_t4", "panel-control"),
        ],
    )


def adaptive_volumetric_light_unit() -> object:
    """3U rack machine hosting the SymPy -> AbstractTensor adaptive volumetric grid router."""
    import fabricator

    units = 3
    name = VOLUMETRIC_IDENTITY
    m = ltp._machine(
        name,
        "Adaptive Volumetric Light Processor",
        "3U binned-brick radiative transfer processor (SymPy -> AbstractTensor -> LLVM) for Dark Studio.",
    )
    half_h = 0.5 * (units * lab.RACK_U - lab.RACK_CLEARANCE) - 0.001
    depth = 0.18
    front = 0.5 * depth
    y = half_h + 0.006

    chassis = fabricator._box(f"{name}.chassis", (0.0, y, 0.0), (0.205, half_h, front - 0.004),
                              "black_anodize", hull="wrapper", role="structure")
    fascia = fabricator._box(
        f"{name}.fascia", (0.0, y, front), (0.207, half_h, 0.003),
        "black_anodize", hull="front-panel", role="structure",
        shape="rounded-loft", loft_half_m=[0.207, half_h],
        loft_normal=[0.0, 0.0, 1.0], loft_u=[1.0, 0.0, 0.0],
        loft_radius_m=0.003, loft_profile_m=[[0.0, -0.003], [0.0, 0.002]], loft_cap=True,
    )
    card = _box(f"{name}.card", (-0.14, 0.018, -0.06), (0.14, 0.020, 0.06), "fr4-laminate",
                role="circuit-board", pcb_machine=asdict(volumetric_light_card(name)),
                volumetric_processor=True)
    crystal = _box(f"{name}.card.Y1", (-0.11, 0.020, 0.03), (-0.099, 0.0235, 0.0346),
                   "nickel-plate", role="pcb-component", component=CRYSTAL,
                   timing_crystal={"reference": "Y1", "frequency": CRYSTAL})
    m.parts.extend([chassis, fascia, card, crystal])

    # Front-panel rotary knobs for physical medium parameters (sigma_t, albedo, HG g).
    for idx, (setting, label, x) in enumerate((
        ("haze", "SIGMA T", -0.125),
        ("albedo", "ALBEDO", -0.055),
        ("phase_g", "HG ASYM", 0.015),
    )):
        knob = cbin._lathe(
            f"{name}.knob_{setting}", (x, y, front + 0.003), (0.0, 0.0, 1.0),
            [[0.0, 0.0], [0.0, 0.012], [0.015, 0.012], [0.016, 0.010], [0.016, 0.0]],
            "aluminium", role="control-knob", segments=36,
            control_role=setting, control_label=label, setting=setting,
            control_sweep_deg=270.0, pointer_angle_deg=0.0,
        )
        m.parts.append(knob)
        m.parts.append(fabricator._label(f"{name}.{setting}_label", label, x - 0.022, y - 0.026, front + 0.0035, 0.004))

    # Mode buttons: Adaptive LOD bin selector & T4 wave-route boundary enable.
    for setting, label, x in (("lod", "ADAPT LOD", 0.090), ("t4", "T4 WAVE", 0.150)):
        m.parts.append(lab.push_button(
            name, setting, x, y, front + 0.003,
            {"setting": setting, "law_column": setting, "control_role": "button",
             "control_label": label, "volumetric_control": setting},
        ))
        m.parts.append(fabricator._label(f"{name}.{setting}_label", label, x - 0.024, y - 0.026, front + 0.0035, 0.004))

    m.parts.append(fabricator._label(f"{name}.title", "ADAPTIVE VOLUMETRIC GRID", -0.175, y + 0.044, front + 0.0035, 0.0045))
    for part in m.parts[1:]:
        m.lines.append(ltp._contact(f"{part.identity}.in_unit", chassis.identity, part.identity))
    return lab.rack_form(m, units=units)


def optics_power():
    """Eight switched circuits for Dark Studio lasers/lamps/processor with one rear multipin loom."""
    from fab_support import switched_pdu

    m = switched_pdu(name="optics-power", on=tuple(range(8)))
    m.label = "Optics power"
    m.note = "Eight switched circuits for lasers, lab lamp, bench supply and volumetric grid."
    sockets = [p for p in m.parts if ".socket_" in p.identity]
    held = {p.identity for p in sockets}
    centre = np.mean([p.position for p in sockets if p.identity.count(".") == 1], axis=0)
    m.parts = [p for p in m.parts if p.identity not in held]
    m.lines = [line for line in m.lines if line.a not in held and line.b not in held]
    for part in m.parts:
        name = part.identity.rsplit(".", 1)[-1]
        if name.startswith("button_outlet_"):
            part.attributes["optics_rack_control"] = "circuit_" + name.removeprefix("button_outlet_")
    m.parts.append(cbin._lathe(
        "optics-power.multipin", centre, (0.0, 0.0, -1.0),
        [[0.0, 0.0], [0.0, 0.0165], [0.014, 0.0165], [0.014, 0.0145], [0.004, 0.0145], [0.004, 0.0]],
        "nickel-plate", role="mains-multipin", circuits=8, amps=15.0,
    ))
    return m


def dark_studio_optics_rack():
    """16U open optics rack mirroring Bright Studio's ``photo_rack``."""
    import crt_bench
    import dark_photo_server
    from fab_support import blank
    from flash_parts import sync_distributor

    power = optics_power()
    sync = sync_distributor(outputs=5, rack=True)
    sync.label = "Optics sync"
    sync.note = "Triggers laser bank, lab lamp, and Dark Studio camera shutter in lockstep."

    vol = adaptive_volumetric_light_unit()
    rows = [
        [("blank_0", blank(3, name="optics-blank-0"))],
        [("photo_server", dark_photo_server.dark_photo_server())],
        [("blank_1", blank(4, name="optics-blank-1"))],
        [("optics_power", power)],
        [("optics_sync", sync)],
        [("volumetric_grid", vol)],
    ]
    return crt_bench.racked_bench(
        RACK_IDENTITY, "Dark Studio optics rack",
        "Photo server, power, shutter/laser sync, and the Adaptive Volumetric Light Processor.",
        16, rows, [], rack_style="open", keep_order=True, mau=False, binder=False, remote_wall=True,
    )


def dark_studio_optics_bench(*, floor_y_m: float = 0.014, cable_routing: str = "relaxed") -> AssembledMachine:
    """Complete laboratory optical bench on the black-felt product stage."""
    placements, stage_top, deck_y, beam_y = dark_studio_bench_placements(floor_y_m=floor_y_m)
    # Real bench-supply -> programmer -> 3-laser + 3-pot cables.
    doc = compose_programmed_lasers(
        placements,
        laser_channels={0: "laser_green", 1: "laser_red", 2: "laser_cyan"},
        pot_channels={0: "pot_green", 1: "pot_red", 2: "pot_cyan"},
        floor_y_m=stage_top + 0.002 if cable_routing == "relaxed" else None,
        slack_fraction=0.10,
    )
    doc.update(
        identity="dark-optics-bench",
        label="Dark Studio optical lens, lamp and laser bench",
        automation=False,
        beam_height_m=beam_y,
        breadboard_deck_m=deck_y,
    )
    return AssembledMachine(doc["identity"], doc["label"], "Laboratory optical bench with programmed lasers, lenses, grating, prism and cabling.", doc)


#: The Studio catalogue entry (studio_parts.studio_part_catalog) each
#: optically declared bench placement was built from. Its declarations are
#: the ones the native beam route lowers.
BENCH_CATALOGUE_KEYS = {
    "laser_green": "laser-module/laser_532nm_green",
    "laser_red": "laser-module/laser_633nm_HeNe",
    "laser_cyan": "laser-module/laser_488nm_cyan",
    "lab_lamp": "collimated-lab-lamp",
    "achromat_lens": "achromat-lens-housing",
    "spectrum_lens": "achromat-lens-housing/100mm",
    "iris_diaphragm": "iris-diaphragm/opening-0.35",
    "diffraction_grating": "diffraction-grating-mount",
    "phase_slits": "phase-slit-slide",
    "beamsplitter": "beamsplitter-cube",
    "steer_mirror": "kinematic-mirror-mount",
    "dichroic_mirror": "kinematic-mirror-mount/dichroic-550nm",
    "equilateral_prism": "equilateral-prism/50mm",
}


def dark_studio_bench_placements(*, floor_y_m: float = 0.014):
    """The bench's placements and heights: (placements, stage_top, deck_y, beam_y).

    All optical axes share ``beam_y = stage_top + board_deck + BEAM_HEIGHT_ABOVE_BOARD_M``
    so the 532 nm green, 633 nm red, and 488 nm cyan lasers, beamsplitter,
    achromat doublet, variable iris, diffraction grating, equilateral prism,
    gobo screen, sensor card, and beam dump align coaxially.
    """
    stage = product_stage(optics_table=True)
    stage_top = 1.219
    board = obp.optical_breadboard(width_m=1.20, depth_m=0.75)
    board_deck = next(p for p in board.parts if "breadboard" in p.attributes).attributes["breadboard"]["deck_y_m"]
    deck_y = stage_top + board_deck
    beam_y = deck_y + BEAM_HEIGHT_ABOVE_BOARD_M

    def _stand_for(machine, axis_y_local: float) -> float:
        """Height of a post/riser so ``axis_y_local`` lands on ``beam_y``."""
        return max(0.015, BEAM_HEIGHT_ABOVE_BOARD_M - axis_y_local)

    # Pre-compute optical element heights so every optic sits cleanly on beam_y.
    laser_green = ltp.laser_module(profile="laser_532nm_green")
    laser_red = ltp.laser_module(profile="laser_633nm_HeNe")
    laser_cyan = ltp.laser_module(profile="laser_488nm_cyan")
    laser_axis_y = next(p.attributes["emitter"]["face_center_m"][1]
                        for p in laser_green.parts if "emitter" in p.attributes)

    rail = obp.optical_rail(length_m=0.65)
    rail_h = obp.lab_kit("rail_height")
    carrier_h = 0.004 + obp.lab_kit("carrier_deck_above_rail")
    carrier_top = rail_h + carrier_h

    achromat = obp.achromat_lens_housing(focal_length_m=0.150)
    achromat_cy = 0.5 * ltp.kit("sm1_tube_od")

    iris = obp.iris_diaphragm(opening_fraction=0.35)
    iris_cy = 0.5 * obp.lab_kit("iris_od") + 0.001

    grating = obp.diffraction_grating_mount(lines_per_mm=600.0)
    grating_cy = next(p.position[1] for p in grating.parts if p.part_role == "optic")

    splitter = obp.beamsplitter_cube(split_ratio=0.5)
    splitter_cy = next(p.position[1] for p in splitter.parts if p.part_role == "optic")

    mirror_m = obp.kinematic_mirror_mount(reflectance=0.995)
    mirror_cy = next(p.position[1] for p in mirror_m.parts if p.part_role == "optic")

    dichroic = obp.kinematic_mirror_mount(reflectance=0.95, dichroic_cutoff_nm=550.0)

    # The lamp's beam is 25 mm wide and meets the face at a slant: 50 mm of face takes all of it.
    prism = ltp.equilateral_prism(side_m=0.050, height_m=0.050, glass="SF5")
    prism_optic = next(p.attributes["optic"] for p in prism.parts if p.part_role == "optic")
    prism_cy = 0.5 * prism_optic["height_m"]
    rot_stage = obp.rotation_stage(angle_deg=22.0)
    rot_h = obp.lab_kit("rotary_h")

    slits = obp.phase_slit_slide()
    slits_cy = next(p.position[1] for p in slits.parts if p.part_role == "optic")
    # The cyan laser has its own track across the table, between the grating and the gobo.
    track_x = 2.44 + 0.34

    dump = obp.beam_dump()
    dump_cy = 0.5 * obp.lab_kit("beam_dump_od") + 0.005

    lab_lamp = obp.collimated_lab_lamp(profile="tungsten_3200k")
    lamp_cy = next(p.attributes["emitter"]["face_center_m"][1]
                   for p in lab_lamp.parts if "emitter" in p.attributes)
    lamp_front = next(port.position[2] for p in lab_lamp.parts for port in p.ports if port.role == "beam-front")

    # XYZ micrometer stage carries the achromat along the main optical rail axis (+X).
    xyz = obp.xyz_translation_stage()
    xyz_h = 0.008 + 3.0 * obp.lab_kit("stage_layer_h")

    # Bench-frame centre of the product stage is (2.44, 0, 1.75), long axis along X.
    bx, bz = 2.44, 1.75
    turn_x = yaw(math.pi / 2.0)        # local +Z -> +X along the bench
    turn_neg_z = yaw(math.pi)          # local +Z -> -Z across the bench
    turn_45 = yaw(math.pi / 4.0)       # 45 deg steering mirror / combiner

    # Electrical bench supply, 3-channel stage programmer, and 3 convenience pots on the rear edge.
    supply = ltp.bench_supply(volts=5.0, output_enabled=True)
    programmer = ltp.stage_programmer(laser_channels=3)
    pots = [ltp.convenience_pot(fraction=f) for f in (0.95, 0.85, 0.80)]

    # Minimum deviation: sin(i) = n sin(30 deg), the lamp's beam on the middle of the entrance
    # face and bent toward -Z. Nearer square to the face, the glass reflects it all back inside.
    incidence = math.asin(ltp.kit("sf5_nd") * 0.5)
    entrance = np.array([-math.cos(incidence), 0.0, math.sin(incidence)])    # the face's outward normal
    prism_turn = yaw(math.atan2(entrance[0], entrance[2]))                   # the +Z face onto it
    prism_x, _, prism_z = (np.array([bx + 0.02, 0.0, bz - 0.18])
                           - entrance * prism_optic["side_m"] / (2.0 * math.sqrt(3.0)))
    # The spectrum leaves the prism turned by 2 i - 60 deg. A lens a little way on brings each colour to its own
    # place one focal length further, where the sensor card stands facing it.
    spectrum_lens = obp.achromat_lens_housing(focal_length_m=0.100)
    deviation = 2.0 * incidence - math.pi / 3.0
    outgoing = np.array([math.cos(deviation), 0.0, -math.sin(deviation)])
    exit_face = np.array([outgoing[0] * math.cos(incidence) - outgoing[2] * math.sin(incidence), 0.0,
                          outgoing[2] * math.cos(incidence) + outgoing[0] * math.sin(incidence)])
    exit_at = np.array([prism_x, 0.0, prism_z]) + exit_face * prism_optic["side_m"] / (2.0 * math.sqrt(3.0))
    spectrum_turn = yaw(math.atan2(outgoing[0], outgoing[2]))                # local +Z along the spectrum
    lens_x, _, lens_z = exit_at + 0.080 * outgoing
    card_x, _, card_z = exit_at + 0.180 * outgoing
    # The mount turns about its own origin, and its mirror stands in front of that: put the face on the beam.
    steer_turn = yaw(3.0 * math.pi / 4.0)
    steer_face = next(p.attributes["optic"]["face_center_m"] for p in mirror_m.parts if p.part_role == "optic")
    steer_x, _, steer_z = np.asarray((bx - 0.30, 0.0, bz + 0.22)) - np.asarray(steer_turn) @ (steer_face[0], 0.0, steer_face[2])

    placements = [
        Placement("product_stage", stage, (bx, 0.0, bz)),
        Placement("breadboard", board, (bx, stage_top, bz)),
        # Electrical control rail on the back-west edge of the table (clear of beam paths).
        Placement("supply", supply, (bx - 0.96, stage_top, bz - 0.36)),
        Placement("programmer", programmer, (bx - 0.82, stage_top, bz + 0.32), yaw(-math.pi / 2.0)),
        Placement("pot_green", pots[0], (bx - 0.62, deck_y, bz + 0.30)),
        Placement("pot_red", pots[1], (bx - 0.54, deck_y, bz + 0.30)),
        Placement("pot_cyan", pots[2], (bx - 0.46, deck_y, bz + 0.30)),
        # Coaxial dovetail rail running along +X down the centre of the breadboard.
        Placement("main_rail", rail, (bx - 0.05, deck_y, bz), turn_x),
        # Primary 532 nm green laser on an aligned post mount, firing along +X down the rail.
        Placement("laser_green_post", ltp.optical_block(0.06, _stand_for(laser_green, laser_axis_y), 0.06),
                  (bx - 0.50, deck_y, bz)),
        Placement("laser_green", laser_green, (bx - 0.50, beam_y - laser_axis_y, bz), turn_x),
        # 633 nm HeNe red laser from the -Z branch into the 50:50 beamsplitter cube.
        Placement("laser_red_post", ltp.optical_block(0.06, _stand_for(laser_red, laser_axis_y), 0.06),
                  (bx - 0.30, deck_y, bz - 0.25)),
        Placement("laser_red", laser_red, (bx - 0.30, beam_y - laser_axis_y, bz - 0.25)),
        # 488 nm cyan laser through the phase slits onto its own screen: one pair's bands are bright where the
        # other's are dark, because a film holds one slit's wave back half a cycle.
        Placement("laser_cyan_post", ltp.optical_block(0.06, _stand_for(laser_cyan, laser_axis_y), 0.06),
                  (track_x, deck_y, bz - 0.33)),
        Placement("laser_cyan", laser_cyan, (track_x, beam_y - laser_axis_y, bz - 0.33)),
        Placement("phase_slits_riser", ltp.optical_block(0.03, _stand_for(slits, slits_cy), 0.03),
                  (track_x, deck_y, bz - 0.24)),
        Placement("phase_slits", slits, (track_x, beam_y - slits_cy, bz - 0.24)),
        Placement("fringe_screen", ltp.gobo_screen(screen_height_m=BEAM_HEIGHT_ABOVE_BOARD_M),
                  (track_x, deck_y, bz + 0.33)),
        # Broadband collimated lab lamp aimed at the SF5 dispersing prism on the rear track.
        Placement("lab_lamp_post", ltp.optical_block(0.06, _stand_for(lab_lamp, lamp_cy), 0.06),
                  (bx - 0.4125 - lamp_front, deck_y, bz - 0.18)),
        Placement("lab_lamp", lab_lamp, (bx - 0.4125 - lamp_front, beam_y - lamp_cy, bz - 0.18), turn_x),
        # 50:50 beamsplitter cube combining green (+X) and red (+Z) beams.
        Placement("splitter_riser", ltp.optical_block(0.05, _stand_for(splitter, splitter_cy), 0.05),
                  (bx - 0.30, deck_y, bz)),
        Placement("beamsplitter", splitter, (bx - 0.30, beam_y - splitter_cy, bz), turn_x),
        # Kinematic dichroic combiner mirror at (bx - 0.14, bz) + steering mirror on the reflected arm.
        Placement("dichroic_riser", ltp.optical_block(0.05, _stand_for(dichroic, mirror_cy), 0.05),
                  (bx - 0.14, deck_y, bz)),
        Placement("dichroic_mirror", dichroic, (bx - 0.14, beam_y - mirror_cy, bz), turn_45),
        Placement("steer_mirror_riser", ltp.optical_block(0.05, _stand_for(mirror_m, mirror_cy), 0.05),
                  (steer_x, deck_y, steer_z)),
        Placement("steer_mirror", mirror_m, (steer_x, beam_y - mirror_cy, steer_z), steer_turn),
        # Rail carrier + XYZ micrometer translation stage + N-BK7/SF5 achromat doublet.
        Placement("achromat_carrier", obp.rail_carrier(0.65, position_m=0.05),
                  (bx + 0.00, deck_y + rail_h, bz), turn_x),
        Placement("achromat_xyz", xyz, (bx + 0.00, deck_y + carrier_top, bz), turn_x),
        Placement("achromat_lens", achromat, (bx + 0.00, deck_y + carrier_top + xyz_h, bz), turn_x),
        # Variable leaf iris diaphragm (T4 wave aperture) on a rail carrier.
        Placement("iris_carrier", obp.rail_carrier(0.65, position_m=0.14),
                  (bx + 0.14, deck_y + rail_h, bz), turn_x),
        Placement("iris_diaphragm", iris, (bx + 0.14, max(deck_y + carrier_top, beam_y - iris_cy), bz), turn_x),
        # 600 lines/mm diffraction grating (T4 wave target) on a rail carrier.
        Placement("grating_carrier", obp.rail_carrier(0.65, position_m=0.24),
                  (bx + 0.24, deck_y + rail_h, bz), turn_x),
        Placement("diffraction_grating", grating, (bx + 0.24, max(deck_y + carrier_top, beam_y - grating_cy), bz), turn_x),
        # SF5 equilateral dispersing prism on a precision rotation stage on the broadband lamp track.
        Placement("prism_riser", ltp.optical_block(0.07, max(0.015, BEAM_HEIGHT_ABOVE_BOARD_M - rot_h - prism_cy), 0.07),
                  (prism_x, deck_y, prism_z)),
        Placement("prism_rotary", rot_stage, (prism_x, beam_y - prism_cy - rot_h, prism_z)),
        Placement("equilateral_prism", prism, (prism_x, beam_y - prism_cy, prism_z), prism_turn),
        # Target gobo screen (photographed by the tripod camera) and optical sensor card.
        Placement("gobo_screen", ltp.gobo_screen(screen_height_m=BEAM_HEIGHT_ABOVE_BOARD_M),
                  (bx + 0.46, deck_y, bz), turn_x),
        Placement("spectrum_lens_post", ltp.optical_block(0.03, _stand_for(spectrum_lens, achromat_cy), 0.03),
                  (lens_x, deck_y, lens_z), spectrum_turn),
        Placement("spectrum_lens", spectrum_lens, (lens_x, beam_y - achromat_cy, lens_z), spectrum_turn),
        Placement("sensor_card", ltp.sensor_card(sensor_height_m=BEAM_HEIGHT_ABOVE_BOARD_M),
                  (card_x, deck_y, card_z), spectrum_turn),
        # Conical beam dump catching the unused split branch at the rear edge.
        Placement("beam_dump_riser", ltp.optical_block(0.05, _stand_for(dump, dump_cy), 0.05),
                  (bx - 0.30, deck_y, bz + 0.32)),
        Placement("beam_dump", dump, (bx - 0.30, beam_y - dump_cy, bz + 0.32), turn_neg_z),
    ]
    return placements, stage_top, deck_y, beam_y


def dark_studio_camera_placements(bench_center_xz: tuple[float, float], beam_y_m: float) -> list[Placement]:
    """Frame a dedicated ``studio_camera_head`` on a real tripod aimed at the bench & gobo."""
    bx, bz = bench_center_xz
    # Stand west-south of the bench looking toward the beam line & gobo screen (camera looks along -Z).
    cam_at = (bx + 0.10, beam_y_m + 0.14, bz + 1.15)
    aim_yaw = math.atan2(cam_at[0] - bx, cam_at[2] - bz)
    rot = yaw(aim_yaw)
    head = studio_camera_head(sync_channel=1)
    return [
        Placement("dark_studio_camera", head, cam_at, rot),
        *on_tripod("dark_camera", head, cam_at, rot),
    ]


def _aim_plus_z(origin, target) -> tuple[tuple[float, float, float], ...]:
    """Column-vector rotation matrix mapping local +Z to ``target - origin``."""
    f = np.asarray(target, float) - np.asarray(origin, float)
    f = f / max(1e-9, float(np.linalg.norm(f)))
    up_ref = np.array([0.0, 1.0, 0.0]) if abs(float(f[1])) < 0.98 else np.array([0.0, 0.0, -1.0])
    r = np.cross(up_ref, f)
    r = r / max(1e-9, float(np.linalg.norm(r)))
    u = np.cross(f, r)
    # light_table_scene.compose applies R @ v_local (columns are local X, Y, Z in world).
    mat = np.column_stack((r, u, f))
    return tuple(tuple(float(c) for c in row) for row in mat)


def optics_rack_station() -> list[Placement]:
    """The optics rack against the west wall and the readout on its pedestal beside it."""
    from dyno_desk import readout

    # Compact studio monitor pedestal beside the optics rack for the live volumetric readout.
    mon_pedestal = ltp._machine("optics-monitor-stand", "Optics monitor console", "Pedestal for the Dark Studio live readout.")
    mon_pedestal.parts.extend((
        _box("optics-monitor-stand.base", (-0.22, 0.0, -0.18), (0.22, 0.025, 0.18), "black_anodize"),
        _box("optics-monitor-stand.column", (-0.035, 0.025, -0.035), (0.035, 0.96, 0.035), "black_anodize"),
        _box("optics-monitor-stand.top", (-0.24, 0.96, -0.16), (0.24, 0.99, 0.16), "studio-oak"),
    ))
    mon_screen = readout(
        "dark-studio-screen", "Dark Studio volumetric readout",
        {"object": "dark_studio_volumetric"}, width=0.34, height=0.21, pixels=(960, 600),
    )
    return [
        Placement("optics_rack", dark_studio_optics_rack(), (0.74, 0.014, 0.88), yaw(math.pi / 2.0)),
        Placement("monitor_stand", mon_pedestal, (0.98, 0.014, 1.62), yaw(math.radians(52.0))),
        Placement("dark_monitor", mon_screen, (0.98, 1.004, 1.62), yaw(math.radians(52.0))),
    ]


def laboratory_station() -> list[Placement]:
    """What the House's Dark Studio holds beside its product bench: the laboratory bench, 0.72 m in front of the
    product bench's stage, the optics rack and the readout."""
    return [Placement("laboratory_bench", dark_studio_optics_bench(), (0.45, 0.014, -0.40)), *optics_rack_station()]


def dark_studio_laboratory(
    height: float = 3.14,
    riser_aperture: tuple[float, float, float, float] = (1.47, 1.69, 0.035, 0.24),
    *,
    east_wall: bool = True,
    west_shared: bool = False,
    west_open: bool = False,
    lighting: str = "laser",
) -> AssembledMachine:
    """Upgraded Dark Studio room with laboratory bench, framed tripod camera, studio softboxes and optics rack."""
    from house_parts import room_light, shop_light
    from studio_room_parts import studio_flash

    shell = ltp._machine("dark-studio-shell", "Dark optics room", "Felt-lined optics laboratory behind the stairwell partition.")
    floor_opening(shell, "deck", (0, DARK_WIDTH, -0.16, 0, DARK_BACK - 0.115, DARK_FRONT), riser_aperture, "studio-oak")
    floor_opening(shell, "felt", (0, DARK_WIDTH, 0, 0.014, DARK_BACK, DARK_FRONT), riser_aperture, "darkroom-felt")
    a, b, c, d = riser_aperture
    shell.parts.append(_box("dark-studio-shell.riser_plate", (a, 0.002, c), (b, 0.014, d), "darkroom-felt",
                            role="riser-plate", opening_floor="dark_studio"))
    shell.parts.extend((
        _box("dark-studio-shell.rear", (0, 0, DARK_BACK - 0.115), (DARK_WIDTH, height, DARK_BACK), "darkroom-felt"),
        _box("dark-studio-shell.roof", (0, height, DARK_BACK - 0.115),
             (DARK_WIDTH, height + 0.13, DARK_FRONT - 0.50), "darkroom-felt"),
        _box("dark-studio-shell.roof_at_cut", (0, height, DARK_FRONT - 0.50),
             (DARK_WIDTH, height + 0.13, DARK_FRONT), "darkroom-felt", cutaway_hidden=True),
        _box("dark-studio-shell.stair_partition", (0.046, 0.014, DARK_FRONT - 0.12),
             (DARK_WIDTH - 0.046, height - 0.042, DARK_FRONT),
             "darkroom-felt", role="room-wall", separates="stairwell", cutaway_material="cutaway-section-wall"),
        _box("dark-studio-shell.partition_header", (0, height - 0.042, DARK_FRONT - 0.12),
             (DARK_WIDTH, height, DARK_FRONT), "darkroom-felt", role="partition-frame"),
        _box("dark-studio-shell.partition_left", (0, 0, DARK_FRONT - 0.12),
             (0.046, height - 0.042, DARK_FRONT), "darkroom-felt", role="partition-frame"),
        _box("dark-studio-shell.partition_right", (DARK_WIDTH - 0.046, 0, DARK_FRONT - 0.12),
             (DARK_WIDTH, height - 0.042, DARK_FRONT), "darkroom-felt", role="partition-frame"),
    ))
    if not west_open:
        shell.parts.append(_box("dark-studio-shell.west_rear", (-0.11, 0, DARK_BACK),
                                (0, height, 0 if west_shared else DARK_FRONT), "darkroom-felt"))
    if east_wall:
        shell.parts.append(_box("dark-studio-shell.east", (DARK_WIDTH, 0, DARK_BACK),
                                (DARK_WIDTH + 0.110, height, DARK_FRONT), "darkroom-felt"))

    bench = dark_studio_optics_bench()
    stand = ltp._machine("patch-stand", "Optics patch stand", "Floor mount for the signal riser patch panel.")
    stand.parts.extend((
        _box("patch-stand.foot", (-0.135, 0, -0.12), (0.135, 0.025, 0.12), "black_anodize"),
        _box("patch-stand.upright", (-0.022, 0.025, -0.04), (0.022, 0.76, 0.008), "black_anodize"),
    ))
    utility = shop_light(model="4ft-2tube", drop_feet=0.13, power=0.70)
    narrow = room_light("darkroom-amber", power=0.31)
    lens = next(p for p in narrow.parts if p.part_role == "emitter")
    amber_on = lighting in ("laser", "display")
    lens.material = "led-lens-amber" if amber_on else "white-stucco"
    lens.attributes["studio_exposure"].update(
        profile="laser_594nm_amber", wavelength_nm=594, coherent=False,
        power=0.31 if amber_on else 0.0,
    )
    if lighting != "utility":
        for part in utility.parts:
            if part.part_role == "emitter":
                part.material = "white-stucco"
                part.attributes["studio_exposure"]["power"] = 0.0

    # Place the bench centered in the dark room, camera on tripod, 16U rack clear of west wall,
    # live volumetric display monitor on a studio console, and Bright-Studio-grade gridded softboxes.
    bench_origin = (0.45, 0.014, -1.10)
    bench_world_center = (2.89, 0.65)
    beam_world_y = 0.014 + float(bench.document["beam_height_m"])
    bench_aim = (bench_world_center[0], beam_world_y, bench_world_center[1])

    # Gridded softboxes give metallic specular modeling on the anodized bench, chrome posts, and glass optics.
    key_level = 0.85 if lighting == "display" else (0.18 if lighting == "laser" else 0.0)
    rim_level = 0.70 if lighting == "display" else (0.14 if lighting == "laser" else 0.0)
    top_level = 0.85 if lighting == "display" else (0.12 if lighting == "laser" else 0.0)
    key_at = (1.35, 2.15, 2.15)
    rim_at = (4.45, 2.08, -0.55)
    top_at = (2.89, 2.62, 0.65)
    down_rot = _aim_plus_z(top_at, (2.89, 1.25, 0.65))

    place = [
        Placement("shell", shell, (0.0, 0.0, 0.0)),
        Placement("optics_bench", bench, bench_origin),
        *optics_rack_station(),
        *dark_studio_camera_placements(bench_world_center, beam_world_y),
        *studio_flash("dark_key", 1, key_at, _aim_plus_z(key_at, bench_aim),
                      size=(0.68, 0.46), depth=0.24, power=0.65, stand=True, power_stops=-2,
                      full=1.8, level=key_level),
        *studio_flash("dark_rim", 2, rim_at, _aim_plus_z(rim_at, bench_aim),
                      size=(0.36, 0.78), depth=0.24, power=0.55, stand=True, power_stops=-2,
                      full=1.5, level=rim_level),
        *studio_flash("dark_overhead", 3, top_at, down_rot,
                      size=(1.10, 0.50), depth=0.22, power=0.50, stand=False, power_stops=-2,
                      full=1.2, level=top_level),
        Placement("signal_patch", signal_patch(), (1.58, 0.76, 0.055)),
        Placement("patch_stand", stand, (1.58, 0.014, 0.055)),
        Placement("utility_ceiling", utility, (2.93, height, 0.10)),
        Placement("amber_ceiling", narrow, (2.36, height, 1.35)),
    ]
    doc = compose(place)
    doc.update(
        identity="dark-studio-laboratory",
        label="Dark laser, lamp and lens laboratory studio",
        automation=False,
        dark_studio_lighting={
            "mode": lighting,
            "bench_lasers_nm": [532, 633, 488],
            "visibility_nm": 594,
            "modes": ["display", "laser", "utility", "off"],
        },
        room={
            "size_m": [DARK_WIDTH, height, DARK_DEPTH],
            "back_m": DARK_BACK,
            "level": "ground",
            "contents": [item.name for item in place],
        },
        sensor_signal="Studio optical sensor",
    )
    return AssembledMachine(doc["identity"], doc["label"],
                            "Felt-lined Dark Studio laboratory with optical bench, tripod camera, studio softboxes and optics rack.", doc)


__all__ = [
    "BEAM_HEIGHT_ABOVE_BOARD_M",
    "OPTICS_SYNC_SOURCE",
    "RACK_IDENTITY",
    "VOLUMETRIC_IDENTITY",
    "VOLUMETRIC_ROW_SOURCE",
    "adaptive_volumetric_light_unit",
    "dark_studio_camera_placements",
    "dark_studio_laboratory",
    "dark_studio_optics_bench",
    "dark_studio_optics_rack",
    "laboratory_station",
    "optics_rack_station",
    "volumetric_light_card",
]
