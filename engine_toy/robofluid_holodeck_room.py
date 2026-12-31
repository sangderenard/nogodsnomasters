"""Sealed Robofluid Holodeck Composite Room with External Custom-Cased Rack
and Hydraulic Automatic Car-Trunk Wall Door.

Constructs a complete Machine Sim composite room archetype ready for Nodus /
Machine Sim World via ``compound_archetype.save_compound(..., canvas=..., pose_products=...)``:

  - **Sealed 4m x 4m x 3m Holodeck Chamber** sitting on a 0.42m mechanical
    under-floor Robofluid actuator pit plinth (all geometry y >= 0 so it drops
    cleanly onto Blank / Machine Sim World flat ground).
  - **Seamless Hidden Door Wall (-x wall):** flush with zero interior frame,
    handle, or visible seam when ``pose="sealed"``. Mounted externally on twin
    **4-bar gooseneck automatic car-trunk support arms** and **twin external
    hydraulic lift cylinders** driven by Machine Sim's real
    ``engine_toy/hydraulics.py`` ``HydraulicCircuit``.
  - **Sinister External Custom-Cased Rack** (``robofluid_holodeck_rack.py``):
    bolted to the OUTSIDE of the +z armor bulkhead, holding the 5
    Fabricator-built chip-on-board machines + 40L hydraulic oil reservoir &
    cooler sidecar, with external armored hydraulic lines and fiber conduits.
  - **Devious Center-Wall Wide-Lens Camera Housing** mounted on the exterior
    center of the -z display wall peering through its translucent backface.
  - **Full Machine Sim Baked Poses:** ``holodeck-trunk-poses.npz`` (49-frame
    hydraulic lift kinematics + pressure/temp/viscosity telemetry) and
    ``holodeck-floor-poses.npz`` (LLVM piecewise bicubic Bezier floor sweep).
  - **Real Nodus ``CANVAS V4`` Capsule** exported via ``nodus_headless.dll``
    in a clean pure-stdlib subprocess (zero hand-authored canvas syntax).
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import numpy as np

_ENGINE_TOY = Path(__file__).resolve().parent
_REPO_ROOT = _ENGINE_TOY.parent
_TURING = _REPO_ROOT / "turing"
for _p in (_ENGINE_TOY, _TURING, _TURING / "examples", _TURING / "examples" / "meowdoku"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import connector_bin as cbin  # noqa: E402
import engine_mesh  # noqa: E402
from light_table_parts import _contact, _machine  # noqa: E402
from light_table_scene import Placement, compose, yaw  # noqa: E402
from machines import Machine  # noqa: E402
from modular_assembly import AssembledMachine  # noqa: E402
from room_parts import _box  # noqa: E402

import robofluid_holodeck_laws as laws  # noqa: E402
import robofluid_holodeck_rack as rack_mod  # noqa: E402

ROOM_IDENTITY = "robofluid-holodeck-room"
ROOM_SIZE = 4.0
ROOM_HEIGHT = 3.0
PIT_HEIGHT = 0.42            # Under-floor Robofluid actuator pit plinth (y in [0, 0.42])
WALL_THICK = laws.WALL_THICKNESS_X
HALF = 0.5 * ROOM_SIZE


def _oriented_bar(
    identity: str,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    half_width: float,
    half_depth: float,
    material: str,
    **attrs,
):
    """Build a rigid structural bar/link spanning strictly from 3D point p0 to p1."""
    a = np.asarray(p0, dtype=np.float64)
    b = np.asarray(p1, dtype=np.float64)
    vec = b - a
    length = float(np.linalg.norm(vec))
    if length < 1e-6:
        raise ValueError(f"Degenerate bar {identity}")
    axis_u = vec / length
    ref = np.array([0.0, 0.0, 1.0]) if abs(axis_u[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    axis_v = np.cross(ref, axis_u)
    axis_v /= np.linalg.norm(axis_v)
    axis_w = np.cross(axis_u, axis_v)
    axes = np.stack((axis_u, axis_v, axis_w))
    center = 0.5 * (a + b)
    return cbin._box(identity, center, (0.5 * length, half_width, half_depth), axes, material, **attrs)


# =====================================================================
# 1. SEALED 4x4x3m CHAMBER SHELL + UNDER-FLOOR ROBOFLUID PIT + WALL-CAM
# =====================================================================

def holodeck_chamber_shell(*, floor_heights: np.ndarray | None = None) -> Machine:
    """Three sealed outer walls (+x, -z, +z), ceiling, under-floor Robofluid
    actuator pit plinth, piecewise Bezier floor tiles, and exterior -z wide-lens cam."""
    m = _machine(
        "holodeck-chamber-shell",
        "Sealed Robofluid Holodeck Chamber",
        "4m x 4m x 3m sealed 6-screen holodeck chamber with under-floor Robofluid pit and exterior wide-lens cam.",
    )
    y0 = PIT_HEIGHT
    y1 = PIT_HEIGHT + ROOM_HEIGHT
    ext = HALF + WALL_THICK

    # 1. Under-floor Robofluid hydraulic actuator pit plinth (y in [0, 0.42])
    m.parts.append(_box(
        f"{m.identity}.pit_base", (-ext, 0.0, -ext), (ext, 0.06, ext), "steel-plate", role="pit-base",
    ))
    for side, x0, x1, z0, z1 in (
        ("north", -ext, ext, -ext, -HALF),
        ("south", -ext, ext, HALF, ext),
        ("east", HALF, ext, -HALF, HALF),
        ("west", -ext, -HALF, -HALF, HALF),
    ):
        m.parts.append(_box(
            f"{m.identity}.pit_skirt_{side}", (x0, 0.06, z0), (x1, y0, z1), "black_matte_paint", role="pit-skirt",
        ))

    # 2. Piecewise bicubic Bezier Robofluid floor membrane (6x6 patch tiles rising from pit)
    n_p = 6
    tile_w = ROOM_SIZE / float(n_p)
    for ix in range(n_p):
        for iz in range(n_p):
            tx0 = -HALF + ix * tile_w + 0.004
            tx1 = tx0 + tile_w - 0.008
            tz0 = -HALF + iz * tile_w + 0.004
            tz1 = tz0 + tile_w - 0.008
            h_lift = 0.0
            if floor_heights is not None:
                mi = min(floor_heights.shape[0] - 1, int((ix + 0.5) * floor_heights.shape[0] / n_p))
                mj = min(floor_heights.shape[1] - 1, int((iz + 0.5) * floor_heights.shape[1] / n_p))
                h_lift = float(floor_heights[mi, mj])
            # Rising actuator piston column underneath each Bezier patch + glowing display top skin
            m.parts.append(_box(
                f"{m.identity}.floor_actuator_{ix}_{iz}",
                (tx0 + 0.06, 0.06, tz0 + 0.06), (tx1 - 0.06, y0 + h_lift - 0.02, tz1 - 0.06),
                "steel-plate", role="robofluid-actuator",
            ))
            m.parts.append(_box(
                f"{m.identity}.floor_patch_{ix}_{iz}",
                (tx0, y0 + h_lift - 0.02, tz0), (tx1, y0 + h_lift, tz1),
                "black_anodize", role="holodeck-floor-screen",
                bezier_patch=[ix, iz],
            ))

    # 3. Three permanent armored walls (+x, -z, +z) + ceiling (each with outer armor & inner LED screen)
    # +x back wall
    m.parts.append(_box(f"{m.identity}.wall_px_armor", (HALF + 0.02, y0, -ext), (ext, y1 + WALL_THICK, ext), "black_matte_paint", role="exterior-armor"))
    m.parts.append(_box(f"{m.identity}.wall_px_screen", (HALF, y0, -HALF), (HALF + 0.02, y1, HALF), "smoked-glass", role="holodeck-screen", screen_face="+x"))
    # -z side wall (carries the devious center-wall wide-lens camera peering through backface!)
    m.parts.append(_box(f"{m.identity}.wall_nz_armor", (-HALF, y0, -ext), (HALF, y1 + WALL_THICK, -HALF - 0.02), "black_matte_paint", role="exterior-armor"))
    m.parts.append(_box(f"{m.identity}.wall_nz_screen", (-HALF, y0, -HALF - 0.02), (HALF, y1, -HALF), "smoked-glass", role="holodeck-screen", screen_face="-z"))
    # +z side wall (supports the sinister external custom-cased rack on the outside!)
    m.parts.append(_box(f"{m.identity}.wall_pz_armor", (-HALF, y0, HALF + 0.02), (HALF, y1 + WALL_THICK, ext), "black_matte_paint", role="exterior-armor"))
    m.parts.append(_box(f"{m.identity}.wall_pz_screen", (-HALF, y0, HALF), (HALF, y1, HALF + 0.02), "smoked-glass", role="holodeck-screen", screen_face="+z"))
    # Ceiling (y1 .. y1 + WALL_THICK)
    m.parts.append(_box(f"{m.identity}.ceiling_armor", (-HALF, y1 + 0.02, -HALF), (HALF, y1 + WALL_THICK, HALF), "black_matte_paint", role="exterior-armor"))
    m.parts.append(_box(f"{m.identity}.ceiling_screen", (-HALF, y1, -HALF), (HALF, y1 + 0.02, HALF), "technical-opal-emitter", role="holodeck-screen", screen_face="+y"))

    # Exterior welded structural vertical stiffener ribs around the sealed box
    for rz in (-1.62, 0.0, 1.62):
        m.parts.append(_box(f"{m.identity}.rib_px_{rz:+.2f}", (ext, 0.0, rz - 0.04), (ext + 0.05, y1 + WALL_THICK, rz + 0.04), "steel-plate", role="armor-rib"))
    for rx in (-1.35, 0.0, 1.35):
        m.parts.append(_box(f"{m.identity}.rib_nz_{rx:+.2f}", (rx - 0.04, 0.0, -ext - 0.05), (rx + 0.04, y1 + WALL_THICK, -ext), "steel-plate", role="armor-rib"))
        m.parts.append(_box(f"{m.identity}.rib_pz_{rx:+.2f}", (rx - 0.04, 0.0, ext), (rx + 0.04, y1 + WALL_THICK, ext + 0.05), "steel-plate", role="armor-rib"))

    # 4. Devious Center-Wall Wide-Lens Camera Housing mounted outside the -z wall!
    cam_y = y0 + 1.48
    m.parts.append(_box(
        f"{m.identity}.wall_cam_housing", (-0.11, cam_y - 0.11, -ext - 0.20), (0.11, cam_y + 0.11, -ext),
        "black_anodize", role="wall-camera", camera_mode="wide_lens_backface_alpha_fresnel", fov_deg=136.0,
    ))
    m.parts.append(cbin._lathe(
        f"{m.identity}.wall_cam_lens", (0.0, cam_y, -ext - 0.02), (0.0, 0.0, 1.0),
        [(0.0, 0.068), (0.05, 0.055)], "N-BK7", role="camera-lens",
    ))

    # 5. External roof/side structural buttress brackets supporting the twin trunk-lift arms!
    #    Brackets mount cleanly on the outside of the -z / +z roof edge so the arms stay 100% exterior.
    for side_idx, sz in enumerate(laws.TRUNK_ARM_Z):
        z_sign = -1.0 if sz < 0 else 1.0
        # Heavy exterior truss beam running along the roof & side wall to anchor the 4-bar pivots & cylinder base
        bz0 = sz - 0.08 if z_sign < 0 else sz - 0.08
        bz1 = sz + 0.08
        m.parts.append(_box(
            f"{m.identity}.trunk_buttress_roof_{side_idx}",
            (-1.92, y1 + WALL_THICK, bz0), (-1.05, y1 + WALL_THICK + 0.22, bz1),
            "steel-plate", role="trunk-buttress",
        ))
        m.parts.append(_box(
            f"{m.identity}.trunk_buttress_side_{side_idx}",
            (-1.42, y0 + 1.00, z_sign * (ext + 0.01)),
            (-1.02, y1 + WALL_THICK + 0.22, z_sign * (ext + 0.16)),
            "steel-plate", role="trunk-buttress",
        ))

    # 6. Exterior armored hydraulic hoses & fiber conduits linking the +z rack to the -x lift cylinders & -z cam
    for side_idx, sz in enumerate(laws.TRUNK_ARM_Z):
        z_out = -ext - 0.11 if sz < 0 else ext + 0.11
        hose_pts = [
            (0.65, 0.72, ext + 0.22),
            (-1.20, 0.72, ext + 0.22),
            (-1.20, y0 + 1.18, z_out),
        ]
        m.parts.append(cbin._tube(f"{m.identity}.hydraulic_hose_{side_idx}", hose_pts, 0.016, "black-nylon", role="hydraulic-hose"))

    # Armored fiber conduit from external +z rack over roof to -z center-wall wide-lens camera
    cam_conduit = [
        (0.0, y1 + 0.08, ext + 0.18),
        (0.0, y1 + 0.24, ext + 0.18),
        (0.0, y1 + 0.24, -ext - 0.14),
        (0.0, cam_y + 0.11, -ext - 0.14),
    ]
    m.parts.append(cbin._tube(f"{m.identity}.wall_cam_conduit", cam_conduit, 0.014, "galvanized-steel", role="fiber-conduit"))

    for part in m.parts[1:]:
        m.lines.append(_contact(f"{m.identity}.join_{part.identity.rsplit('.', 1)[1]}", m.parts[0].identity, part.identity))
    return m


# =====================================================================
# 2. SEAMLESS HIDDEN WALL DOOR + EXTERNAL AUTOMATIC CAR-TRUNK LIFT ARMS
# =====================================================================

def hydraulic_trunk_wall(pose: str | float = "sealed") -> Machine:
    """Entire 4.0m x 3.0m -x wall slab mounted on twin external 4-bar gooseneck
    automatic car-trunk support arms and twin external hydraulic lift cylinders."""
    kin = laws.trunk_wall_kinematics(pose)
    m = _machine(
        "holodeck-trunk-wall",
        "Seamless Hydraulic Trunk-Lift Wall",
        "Full 4m x 3m seamless holodeck wall lifted up and away on external 4-bar trunk arms and hydraulic cylinders.",
    )

    # Shift all kinematic XY points up by PIT_HEIGHT so the sealed wall seats flush at y = PIT_HEIGHT!
    def pt3(xy: tuple[float, float], z: float) -> tuple[float, float, float]:
        return (float(xy[0]), float(xy[1]) + PIT_HEIGHT, float(z))

    # Wall local orthonormal frame: (outward, up, lateral +z)
    nx, ny = kin.wall_outward_xy
    ux, uy = kin.wall_up_xy
    wall_axes = np.array([
        [nx, ny, 0.0],
        [ux, uy, 0.0],
        [0.0, 0.0, 1.0],
    ], dtype=np.float64)
    wall_center = np.array(pt3(kin.wall_center_xy, 0.0), dtype=np.float64)

    # 1. Outer steel armor slab + completely seamless inner LED screen face (ZERO interior frame or knob!)
    armor_c = wall_center + np.array([nx, ny, 0.0]) * 0.01
    screen_c = wall_center - np.array([nx, ny, 0.0]) * (0.5 * WALL_THICK - 0.01)
    slab = cbin._box(
        f"{m.identity}.wall_armor", armor_c,
        (0.5 * WALL_THICK - 0.01, 0.5 * ROOM_HEIGHT, 0.5 * ROOM_SIZE + WALL_THICK),
        wall_axes, "black_matte_paint", role="trunk-wall-slab",
        trunk_wall_door={
            "pose": pose if isinstance(pose, str) else round(float(pose), 4),
            "openness": kin.openness,
            "wall_angle_rad": kin.wall_angle_rad,
            "cyl_stroke_m": kin.cyl_stroke_m,
            "mass_kg": laws.WALL_MASS_KG,
            "requires_treadmill_overcome": True,
            "poses": {k: laws.trunk_wall_kinematics(v).wall_angle_rad for k, v in laws.TRUNK_WALL_POSES.items()},
        },
    )
    screen = cbin._box(
        f"{m.identity}.wall_screen", screen_c,
        (0.01, 0.5 * ROOM_HEIGHT, 0.5 * ROOM_SIZE),
        wall_axes, "smoked-glass", role="holodeck-screen", screen_face="-x", seamless_hidden_door=True,
    )
    m.parts.extend([slab, screen])

    # 2. Twin external gooseneck 4-bar support arms + twin hydraulic lift cylinders (OUTSIDE the wall!)
    for idx, sz in enumerate(laws.TRUNK_ARM_Z):
        z_arm = sz * 1.32   # Mounted cleanly OUTSIDE the +-2.14m exterior side armor!
        pu_fix = pt3(kin.pivot_upper_xy, z_arm)
        pl_fix = pt3(kin.pivot_lower_xy, z_arm)
        pu_wall = pt3(kin.wall_pin_upper_xy, z_arm)
        pl_wall = pt3(kin.wall_pin_lower_xy, z_arm)
        c_base = pt3(kin.cyl_base_xy, z_arm + (0.09 if sz > 0 else -0.09))
        c_rod = pt3(kin.cyl_rod_xy, z_arm + (0.09 if sz > 0 else -0.09))

        # Forged exterior clevis outriggers bridging from wall armor edge out to the gooseneck arm plane
        edge_z = (HALF + WALL_THICK) * (1.0 if sz > 0 else -1.0)
        m.parts.append(_oriented_bar(
            f"{m.identity}.wall_clevis_u_{idx}", pt3(kin.wall_pin_upper_xy, edge_z), pu_wall,
            0.045, 0.045, "steel-plate", role="trunk-clevis",
        ))
        m.parts.append(_oriented_bar(
            f"{m.identity}.wall_clevis_l_{idx}", pt3(kin.wall_pin_lower_xy, edge_z), pl_wall,
            0.045, 0.045, "steel-plate", role="trunk-clevis",
        ))

        # Upper gooseneck trunk crank arm & lower follower support arm (constant length across ALL poses!)
        m.parts.append(_oriented_bar(
            f"{m.identity}.arm_upper_{idx}", pu_fix, pu_wall,
            0.042, 0.026, "steel-plate", role="trunk-arm-upper",
        ))
        m.parts.append(_oriented_bar(
            f"{m.identity}.arm_lower_{idx}", pl_fix, pl_wall,
            0.036, 0.024, "steel-plate", role="trunk-arm-lower",
        ))

        # Nickel hinge pivot pins at all 4 joints of the 4-bar linkage
        for pname, pxyz in (
            ("pin_u_fix", pu_fix), ("pin_l_fix", pl_fix),
            ("pin_u_wall", pu_wall), ("pin_l_wall", pl_wall),
        ):
            m.parts.append(cbin._lathe(
                f"{m.identity}.{pname}_{idx}",
                (pxyz[0], pxyz[1], pxyz[2] - 0.04), (0.0, 0.0, 1.0),
                [(0.0, 0.022), (0.08, 0.022)], "nickel-plate", role="hinge-pin",
            ))

        # External Hydraulic Lift Cylinder: fixed dark steel barrel + gleaming telescoping chrome rod!
        cb = np.asarray(c_base)
        cr = np.asarray(c_rod)
        c_dir = (cr - cb) / max(float(np.linalg.norm(cr - cb)), 1e-6)
        barrel_end = tuple((cb + c_dir * 0.92).tolist())
        m.parts.append(_oriented_bar(
            f"{m.identity}.hyd_barrel_{idx}", c_base, barrel_end,
            0.052, 0.052, "black_anodize", role="hydraulic-cylinder-barrel",
        ))
        m.parts.append(_oriented_bar(
            f"{m.identity}.hyd_rod_{idx}", barrel_end, c_rod,
            0.026, 0.026, "nickel-plate", role="hydraulic-piston-rod",
        ))

    for part in m.parts[1:]:
        m.lines.append(_contact(f"{m.identity}.link_{part.identity.rsplit('.', 1)[1]}", slab.identity, part.identity))
    return m


# =====================================================================
# 3. FULL COMPOSITE ROOM ASSEMBLY (CHAMBER + TRUNK DOOR + EXTERNAL RACK)
# =====================================================================

def robofluid_holodeck_room(
    *,
    door_pose: str | float = "sealed",
    rack_door_open_deg: float = 0.0,
    floor_heights: np.ndarray | None = None,
    external_rack: Machine | None = None,
) -> Machine:
    """Compose the complete sealed Robofluid Holodeck composite room:
      - 4x4x3m sealed chamber + under-floor Bezier pit + exterior wide-lens cam
      - Full-wall seamless hydraulic trunk-lift door + external 4-bar support arms
      - Sinister external custom-cased Fabricator rack + 40L hydraulic bay on +z exterior
    """
    chamber = holodeck_chamber_shell(floor_heights=floor_heights)
    wall_door = hydraulic_trunk_wall(pose=door_pose)
    ext_rack = external_rack if external_rack is not None else rack_mod.custom_holodeck_rack(
        door_open_deg=rack_door_open_deg, cabled=False
    )

    # Mount the sinister external rack flush against the OUTSIDE of the +z armor wall, facing +z!
    ext_z = HALF + WALL_THICK + 0.74
    doc = compose([
        Placement("chamber", chamber, (0.0, 0.0, 0.0)),
        Placement("trunk_wall", wall_door, (0.0, 0.0, 0.0)),
        Placement("external_rack", ext_rack, (-0.15, 0.0, ext_z)),
    ])
    doc["holodeck_composite_room"] = {
        "room_size_m": [ROOM_SIZE, ROOM_HEIGHT, ROOM_SIZE],
        "pit_height_m": PIT_HEIGHT,
        "door_pose": door_pose,
        "shader": "engine_toy/shaders/robofluid_holodeck.frag",
        "escape_rule": "treadmill_en == False OR belt_slew < walk_speed * 0.55",
    }
    return AssembledMachine(
        ROOM_IDENTITY,
        "Sealed Robofluid Holodeck Room",
        "4m x 4m x 3m sealed 6-screen Robofluid holodeck composite room with an external custom-cased "
        "Fabricator-built rack and hydraulic automatic car-trunk wall lift.",
        doc,
    )


# =====================================================================
# 4. BAKED POSES EXPORT (HYDRAULIC TRUNK LIFT + LLVM BEZIER FLOOR)
# =====================================================================

def export_holodeck_baked_poses(
    destination: str | Path,
    *,
    llvm_kernel: laws.HolodeckLLVMFloorKernel | None = None,
) -> dict[str, Path]:
    """Bake & export both:
      1. ``holodeck-trunk-poses.npz``: 49 frames of exact 4-bar trunk wall lift +
         real ``hydraulics.HydraulicCircuit`` pressure/temp/viscosity telemetry.
      2. ``holodeck-floor-poses.npz``: 16 frames of live LLVM piecewise bicubic
         Bezier floor deformation (smooth C1 hill + sharp C0 step + pit clamp).
    """
    dst = Path(destination)
    dst.mkdir(parents=True, exist_ok=True)

    # 1. Hydraulic trunk-lift poses via Machine Sim's real HydraulicCircuit
    hyd = laws.simulate_hydraulic_trunk_lift(frames=49, lift_seconds=4.0, pump_rpm=1450.0)
    trunk_npz = dst / "holodeck-trunk-poses.npz"
    np.savez_compressed(
        trunk_npz,
        openness=hyd["openness"].astype(np.float32),
        wall_centers_xy=hyd["wall_centers_xy"].astype(np.float32),
        wall_angles_rad=hyd["wall_angles_rad"].astype(np.float32),
        wall_pin_upper_xy=hyd["wall_pin_upper_xy"].astype(np.float32),
        wall_pin_lower_xy=hyd["wall_pin_lower_xy"].astype(np.float32),
        cyl_rod_xy=hyd["cyl_rod_xy"].astype(np.float32),
        cyl_stroke_m=hyd["cyl_stroke_m"].astype(np.float32),
        pressure_bar=hyd["pressure_bar"].astype(np.float32),
        oil_temp_c=hyd["oil_temp_c"].astype(np.float32),
        viscosity_cst=hyd["viscosity_cst"].astype(np.float32),
        relief_heat_w=hyd["relief_heat_w"].astype(np.float32),
    )

    # 2. Live LLVM piecewise bicubic Bezier floor sweep
    kernel = llvm_kernel or laws.HolodeckLLVMFloorKernel()
    cfg = kernel.cfg
    gx, gz = np.meshgrid(kernel.coords_1d, kernel.coords_1d, indexing="ij")
    smooth_x = np.ones((cfg.num_patches - 1, cfg.K), dtype=np.float64)
    smooth_z = np.ones((cfg.K, cfg.num_patches - 1), dtype=np.float64)
    smooth_x[cfg.num_patches // 2 - 1, :] = 0.0  # Unlocked C0 jagged crease

    kernel.C.fill(0.0)
    kernel.V.fill(0.0)
    floor_frames = []
    stretch_frames = []
    cage_frames = []
    for f in range(16):
        phase = f * 0.16
        hill = 0.48 * np.exp(-((gx + 0.85 - 0.35 * phase) ** 2 + (gz + 0.75) ** 2) / 0.85)
        step = np.where((gx > -0.15) & (gz > -0.45) & (gz < 0.75), 0.62, 0.0)
        target = np.clip(hill + step, 0.0, cfg.z_max)
        for _ in range(4):
            res = kernel.step_floor(target, np.ones_like(target), smooth_x, smooth_z)
        floor_frames.append(res["S"].astype(np.float32))
        stretch_frames.append(res["stretch"].astype(np.float32))
        cage_frames.append(kernel.C.astype(np.float32))

    floor_npz = dst / "holodeck-floor-poses.npz"
    np.savez_compressed(
        floor_npz,
        height_m=np.stack(floor_frames, axis=0),
        area_stretch=np.stack(stretch_frames, axis=0),
        control_cage=np.stack(cage_frames, axis=0),
    )
    return {"trunk_poses": trunk_npz, "floor_poses": floor_npz, "hydraulics_summary": {
        "peak_pressure_bar": hyd["peak_pressure_bar"],
        "max_stroke_m": hyd["max_stroke_m"],
        "pilot_available": hyd["pilot_available"],
        "cleanliness_code": hyd["cleanliness_code"],
    }}


# =====================================================================
# 5. REAL NODUS CANVAS V4 EXPORT VIA nodus_headless.dll (PURE STDLIB SUBPROC)
# =====================================================================

_NODUS_EXPORT_SCRIPT = r'''
import ctypes, json, os, sys
from pathlib import Path

bin_dir = Path(sys.argv[1])
out_canvas = Path(sys.argv[2])
spec = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))

os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
if hasattr(os, "add_dll_directory"):
    os.add_dll_directory(str(bin_dir))

dll = ctypes.CDLL(str(bin_dir / "nodus_headless.dll"))

class GP_CanvasModuleDesc(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int32),
        ("y", ctypes.c_int32),
        ("w", ctypes.c_int32),
        ("h", ctypes.c_int32),
        ("label", ctypes.c_char * 64),
    ]

dll.nodus_headless_create.restype = ctypes.c_void_p
dll.nodus_headless_destroy.argtypes = [ctypes.c_void_p]
dll.nodus_headless_add_module.argtypes = [ctypes.c_void_p, ctypes.POINTER(GP_CanvasModuleDesc)]
dll.nodus_headless_add_module.restype = ctypes.c_int32
dll.nodus_headless_set_module_class.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p]
dll.nodus_headless_set_module_class.restype = ctypes.c_int32
dll.nodus_headless_module_object_field.argtypes = [
    ctypes.c_void_p, ctypes.c_int32, ctypes.c_char_p,
    ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_char_p),
]
dll.nodus_headless_module_object_field.restype = ctypes.c_void_p
dll.nodus_headless_save_file.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
dll.nodus_headless_save_file.restype = ctypes.c_int32

g = dll.nodus_headless_create()
if not g:
    raise RuntimeError("nodus_headless_create failed")
try:
    for m in spec["modules"]:
        desc = GP_CanvasModuleDesc(
            int(m["x"]), int(m["y"]), int(m["w"]), int(m["h"]),
            m["label"].encode("utf-8")[:63],
        )
        mid = dll.nodus_headless_add_module(g, ctypes.byref(desc))
        if mid < 0:
            raise RuntimeError(f"add_module failed for {m['label']}")
        rc = dll.nodus_headless_set_module_class(g, mid, m["class_text"].encode("utf-8"))
        if rc == 0:
            raise RuntimeError(f"set_module_class failed for {m['label']} (rc={rc})")
        for fname, ftype, init in m["fields"]:
            cnt = ctypes.c_uint64(0)
            kind = ctypes.c_char_p()
            ptr = dll.nodus_headless_module_object_field(
                g, mid, fname.encode("utf-8"), ctypes.byref(cnt), ctypes.byref(kind)
            )
            if not ptr or int(cnt.value) < 1:
                raise RuntimeError(f"missing field {fname} on {m['label']}")
            if kind.value == b"float64":
                (ctypes.c_double * 1).from_address(ptr)[0] = float(init)
            elif kind.value == b"int64":
                (ctypes.c_int64 * 1).from_address(ptr)[0] = int(init)

    out_canvas.parent.mkdir(parents=True, exist_ok=True)
    ok = dll.nodus_headless_save_file(g, str(out_canvas).encode("utf-8"))
    if not ok:
        raise RuntimeError(f"nodus_headless_save_file failed for {out_canvas}")
finally:
    dll.nodus_headless_destroy(g)

print(f"NODUS_CANVAS_SAVED {out_canvas}")
'''


def _table_class_text(name: str, fields: list[tuple[str, str, str]]) -> str:
    """Format a valid ``nodus.table-class.v1`` state table schema."""
    lines = ["nodus.table-class.v1", f"class {name}"]
    for fname, ftype, _init in fields:
        storage = "float64" if ftype in ("f64", "float64") else "int64"
        lines.append(f"field {fname} {storage} 1")
    return "\n".join(lines) + "\n"


def export_holodeck_nodus_canvas(out_canvas: str | Path) -> Path:
    """Export the 5-machine Holodeck rack Nodus ``CANVAS V4`` capsule via the real
    ``studio-game/build-next/Release/nodus_headless.dll`` in a clean stdlib subprocess."""
    bin_dir = _REPO_ROOT / "studio-game/build-next/Release"
    if not (bin_dir / "nodus_headless.dll").is_file():
        raise FileNotFoundError(f"Missing nodus_headless.dll in {bin_dir}")

    out_canvas = Path(out_canvas).resolve()
    out_canvas.parent.mkdir(parents=True, exist_ok=True)

    module_defs = [
        (rack_mod.BEZIER_ID, "HolodeckBezierProgrammerState", 40, 40, 260, 180, [
            ("gain", "float64", "4400.0"),
            ("damping", "float64", "14.5"),
            ("slew_vmax", "float64", "0.88"),
            ("c1_weight", "float64", "0.085"),
            ("retract_behind", "int64", "1"),
            ("front_lag_mm", "float64", "0.0"),
            ("energy", "float64", "0.0"),
        ]),
        (rack_mod.TREADMILL_ID, "HolodeckTreadmillCtrlState", 340, 40, 260, 180, [
            ("treadmill_en", "int64", "1"),
            ("belt_slew", "float64", "1.60"),
            ("mu_grip", "float64", "0.85"),
            ("mu_slide", "float64", "0.16"),
            ("terrain_phase_x", "float64", "0.0"),
            ("terrain_phase_z", "float64", "0.0"),
            ("friction_power_w", "float64", "0.0"),
            ("escape_unlocked", "int64", "0"),
        ]),
        (rack_mod.SHADER_ID, "HolodeckShaderDriverState", 640, 40, 260, 180, [
            ("view_mode", "int64", "1"),
            ("backface_alpha", "float64", "0.22"),
            ("fresnel_refl", "float64", "0.56"),
            ("corner_seam", "int64", "1"),
            ("shadow_pass", "int64", "1"),
        ]),
        (rack_mod.HPU_ID, "HolodeckHydraulicHpuState", 180, 270, 260, 180, [
            ("wall_release", "int64", "0"),
            ("pump_run", "int64", "0"),
            ("door_pose", "int64", "0"),
            ("openness", "float64", "0.0"),
            ("pressure_bar", "float64", "0.0"),
            ("oil_temp_c", "float64", "21.0"),
            ("viscosity_cst", "float64", "46.0"),
        ]),
        (rack_mod.SUPERVISOR_ID, "HolodeckSupervisorState", 500, 270, 260, 180, [
            ("override_active", "int64", "0"),
            ("automation_enabled", "int64", "1"),
            ("wall_cam_online", "int64", "1"),
        ]),
    ]
    modules = [
        {
            "label": label, "x": x, "y": y, "w": w, "h": h,
            "class_text": _table_class_text(cls_name, fields),
            "fields": fields,
        }
        for label, cls_name, x, y, w, h, fields in module_defs
    ]
    spec_path = out_canvas.parent / "_holodeck_canvas_spec.json"
    spec_path.write_text(json.dumps({"modules": modules}, indent=2), encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, "-c", _NODUS_EXPORT_SCRIPT, str(bin_dir), str(out_canvas), str(spec_path)],
        capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0 or not out_canvas.is_file():
        raise RuntimeError(f"nodus_headless export failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    spec_path.unlink(missing_ok=True)
    return out_canvas


def smoke_test_canvas_in_frontend_shell(canvas_path: str | Path, *, run_seconds: float = 1.5) -> dict[str, object]:
    """Run the exported Nodus canvas live inside ``frontend_shell.exe --offscreen --rate 60``
    with stdout/stderr redirected to disk (avoiding Windows 4KB pipe deadlock)."""
    bin_dir = _REPO_ROOT / "studio-game/build-next/Release"
    exe = bin_dir / "frontend_shell.exe"
    if not exe.is_file():
        raise FileNotFoundError(f"Missing {exe}")

    canvas_path = Path(canvas_path).resolve()
    log_out = canvas_path.parent / "frontend_smoke.stdout.log"
    log_err = canvas_path.parent / "frontend_smoke.stderr.log"

    with log_out.open("wb") as fout, log_err.open("wb") as ferr:
        proc = subprocess.Popen(
            [str(exe), "--canvas", str(canvas_path), "--offscreen", "--rate", "60"],
            cwd=str(bin_dir), stdout=fout, stderr=ferr,
        )
        try:
            import time as _t
            _t.sleep(run_seconds)
            rc = proc.poll()
            stayed_alive = (rc is None)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5.0)

    err_txt = log_err.read_text(encoding="utf-8", errors="replace")
    out_txt = log_out.read_text(encoding="utf-8", errors="replace")
    return {
        "stayed_alive": stayed_alive,
        "exit_code": rc,
        "stdout_bytes": len(out_txt),
        "stderr_bytes": len(err_txt),
        "has_missing_tool": ("missing tool" in err_txt.lower() or "missing tool" in out_txt.lower()),
    }


# =====================================================================
# 6. COMPOSITE OBJECT ARCHETYPE PACKAGE + VISUAL PROOF RENDERER
# =====================================================================

def render_room_pose_proof(output_png: str | Path, *, external_rack: Machine | None = None) -> Path:
    """Render a crisp 3-panel 3D software-rasterized visual proof of the composite
    room in ``sealed``, ``cracked``, and ``lifted`` hydraulic trunk-door poses,
    showing the seamless wall, external gooseneck 4-bar arms, hydraulic cylinders,
    and sinister external custom-cased rack."""
    from PIL import Image, ImageDraw
    import studio_materials

    poses = [
        ("sealed", "1. SEALED (0 deg | Seamless Wall Flush | Treadmill Active)"),
        ("cracked", "2. CRACKED (Hydraulic 185 bar HPU Unlatching Wall)"),
        ("lifted", "3. LIFTED (Automatic Car-Trunk 4-Bar Arms Overhead!)"),
    ]

    pw, ph = 400, 320
    panels: list[Image.Image] = []

    # Pre-solve a representative deformed floor heightfield for visual drama
    gx, gz = np.meshgrid(np.linspace(-2, 2, 18), np.linspace(-2, 2, 18), indexing="ij")
    sample_h = np.clip(
        0.44 * np.exp(-((gx + 0.8) ** 2 + (gz + 0.7) ** 2) / 0.9)
        + np.where((gx > -0.1) & (gz > -0.5) & (gz < 0.7), 0.52, 0.0),
        0.0, 1.2,
    )

    # Fixed 3/4 exterior camera looking at the -x trunk-door face AND +z external custom rack!
    cam = np.array([-6.4, 4.4, 6.2], dtype=np.float64)
    tgt = np.array([-0.2, 1.85, 0.45], dtype=np.float64)
    fwd = tgt - cam; fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, np.array([0.0, 1.0, 0.0])); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    tan_h = math.tan(math.radians(24.0))
    aspect = pw / float(ph)
    light = np.array([-0.42, 0.82, 0.39]); light /= np.linalg.norm(light)

    mat_rgb = {
        "black_matte_paint": np.array([0.14, 0.16, 0.20]),
        "black_anodize": np.array([0.20, 0.24, 0.30]),
        "steel-plate": np.array([0.52, 0.58, 0.64]),
        "nickel-plate": np.array([0.84, 0.88, 0.92]),
        "aluminium": np.array([0.74, 0.78, 0.82]),
        "cast-iron": np.array([0.30, 0.32, 0.35]),
        "smoked-glass": np.array([0.12, 0.36, 0.44]),
        "technical-opal-emitter": np.array([0.76, 0.88, 0.94]),
        "black-nylon": np.array([0.22, 0.22, 0.24]),
        "galvanized-steel": np.array([0.62, 0.66, 0.70]),
        "N-BK7": np.array([0.35, 0.78, 0.95]),
    }

    shared_rack = external_rack if external_rack is not None else rack_mod.custom_holodeck_rack(
        door_open_deg=25.0, cabled=False
    )
    for pose_key, subtitle in poses:
        room = robofluid_holodeck_room(
            door_pose=pose_key, rack_door_open_deg=25.0, floor_heights=sample_h, external_rack=shared_rack
        )
        doc = room.document
        s_mesh, m_mesh = engine_mesh.build_engine_mesh(doc)
        merged = engine_mesh.merge_engine_meshes([s_mesh, m_mesh])

        # Fast painter's algorithm over triangles for crisp CAD preview
        verts = np.asarray(merged.vertices, dtype=np.float64)
        tris = np.asarray(merged.triangles, dtype=np.int32)
        t_v = verts[tris]  # (T, 3, 3)
        # Camera space projection
        rel = t_v - cam[None, None, :]
        cz = np.einsum("ijk,k->ij", rel, fwd)
        cx = np.einsum("ijk,k->ij", rel, right)
        cy = np.einsum("ijk,k->ij", rel, up)
        valid = np.all(cz > 0.2, axis=1)
        t_v = t_v[valid]; cz = cz[valid]; cx = cx[valid]; cy = cy[valid]

        e1 = t_v[:, 1] - t_v[:, 0]
        e2 = t_v[:, 2] - t_v[:, 0]
        norms = np.cross(e1, e2)
        nlen = np.linalg.norm(norms, axis=1, keepdims=True)
        norms = np.where(nlen > 1e-12, norms / np.maximum(nlen, 1e-12), np.array([[0.0, 1.0, 0.0]]))
        # Face color from mesh colors or steel/dark palette based on role/position
        cent = np.mean(t_v, axis=1)
        depths = np.mean(cz, axis=1)
        order = np.argsort(-depths)

        px = ((cx / (cz * tan_h * aspect)) * 0.5 + 0.5) * (pw - 1)
        py = (0.5 - (cy / (cz * tan_h)) * 0.5) * (ph - 1)

        img = Image.new("RGB", (pw, ph), (14, 18, 25))
        draw = ImageDraw.Draw(img)
        # Subtle floor reference grid on y=0
        for g in range(-4, 5):
            for a3, b3 in (((g, 0.0, -4.0), (g, 0.0, 4.0)), ((-4.0, 0.0, g), (4.0, 0.0, g))):
                pts2 = []
                for pt in (np.array(a3), np.array(b3)):
                    r = pt - cam
                    zz = float(np.dot(r, fwd))
                    if zz > 0.2:
                        pts2.append(((float(np.dot(r, right)) / (zz * tan_h * aspect) * 0.5 + 0.5) * (pw - 1),
                                     (0.5 - float(np.dot(r, up)) / (zz * tan_h) * 0.5) * (ph - 1)))
                if len(pts2) == 2:
                    draw.line(pts2, fill=(24, 32, 44), width=1)

        face_cols = getattr(merged, "colors", None)
        for idx in order:
            n = norms[idx]
            nd = abs(float(np.dot(n, light)))
            c_xyz = cent[idx]
            if face_cols is not None and idx < len(face_cols):
                base = np.asarray(face_cols[idx][:3], dtype=np.float64)
                if np.max(base) > 1.0:
                    base = base / 255.0
            else:
                # Color-code external rack (+z), hydraulic arms/cylinders, and chamber armor clearly
                if c_xyz[2] > 2.25:
                    base = np.array([0.38, 0.48, 0.58])  # External custom rack & hydraulic sidecar
                elif c_xyz[0] < -2.02 and (abs(c_xyz[2]) > 1.75 or c_xyz[1] > 3.50):
                    base = np.array([0.82, 0.62, 0.28])  # External gooseneck trunk arms & pistons
                elif abs(c_xyz[0]) < 1.98 and abs(c_xyz[2]) < 1.98 and c_xyz[1] < 1.4:
                    base = np.array([0.18, 0.72, 0.82])  # Glowing Robofluid Bezier floor inside!
                else:
                    base = np.array([0.22, 0.26, 0.32])
            shade = 0.34 + 0.66 * nd
            col = tuple(int(max(0, min(255, v * shade * 255))) for v in base)
            poly = [(float(px[idx, 0]), float(py[idx, 0])),
                    (float(px[idx, 1]), float(py[idx, 1])),
                    (float(px[idx, 2]), float(py[idx, 2]))]
            draw.polygon(poly, fill=col)

        draw.rectangle([(0, 0), (pw, 22)], fill=(10, 14, 20))
        draw.text((8, 5), subtitle, fill=(215, 238, 250))
        panels.append(img)

    out_png = Path(output_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    pad = 8
    total_w = pw * 3 + pad * 4
    total_h = ph + 52
    sheet = Image.new("RGB", (total_w, total_h), (8, 11, 16))
    for i, pimg in enumerate(panels):
        sheet.paste(pimg, (pad + i * (pw + pad), 26))
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 6), "SEALED ROBOFLUID HOLODECK COMPOSITE ROOM  —  External Custom-Cased Rack (+Z) & Automatic Car-Trunk Wall Lift (-X)", fill=(155, 235, 210))
    draw.text((pad, ph + 32), "Amber/Gold = External 4-Bar Gooseneck Trunk Arms & Hydraulic Cylinders  |  Blue-Gray (+Z) = External Fabricator Rack + 40L HPU  |  Cyan Interior = Rising Bezier Floor", fill=(185, 205, 220))
    sheet.save(out_png)
    return out_png


def export_holodeck_compound_archetype(
    output_dir: str | Path | None = None,
    *,
    fabricate_boards: bool = True,
    smoke_test_shell: bool = True,
    llvm_build_dir: str | Path | None = None,
) -> dict[str, object]:
    """Build, fabricate, bake poses, export Nodus canvas, smoke-test live, and
    save the complete composite room archetype via ``compound_archetype.save_compound``."""
    from compound_archetype import load_compound, load_runtime, save_compound
    from machine_object_export import json_graph

    out_root = Path(output_dir or (_REPO_ROOT / "studio-game/artifacts/robofluid-holodeck-room")).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    # 1. Real House Fabricator board build
    fab_summary = rack_mod.fabricate_holodeck_rack_boards(out_root / "fabricator") if fabricate_boards else None

    # 2. Baked hydraulic trunk-lift poses + LLVM Robofluid floor poses
    kernel = laws.HolodeckLLVMFloorKernel(build_dir=Path(llvm_build_dir) if llvm_build_dir else (out_root / "llvm_build"))
    poses = export_holodeck_baked_poses(out_root / "baked_poses", llvm_kernel=kernel)

    # 3. Verify treadmill escape lockout physics via compiled LLVM treadmill law
    tread_dll = kernel.laws["callables"]["treadmill"]
    esc_trapped = laws.simulate_escape_attempt(tread_dll, treadmill_en=True, belt_vmax=1.60)
    esc_low_slew = laws.simulate_escape_attempt(tread_dll, treadmill_en=True, belt_vmax=0.35)
    esc_disabled = laws.simulate_escape_attempt(tread_dll, treadmill_en=False, belt_vmax=1.60)
    assert not esc_trapped["reached_wall"], f"Should be trapped when treadmill active: {esc_trapped}"
    assert esc_low_slew["reached_wall"], f"Should overcome low slew: {esc_low_slew}"
    assert esc_disabled["reached_wall"], f"Should reach wall when treadmill off: {esc_disabled}"

    # 4. Export real Nodus CANVAS V4 capsule via nodus_headless.dll
    canvas_path = export_holodeck_nodus_canvas(out_root / "robofluid-holodeck-room.canvas")
    smoke = smoke_test_canvas_in_frontend_shell(canvas_path) if smoke_test_shell else None

    # 5. Build sealed composite room graph & save via compound_archetype.save_compound
    shared_rack = rack_mod.custom_holodeck_rack(door_open_deg=0.0, cabled=False)
    room = robofluid_holodeck_room(door_pose="sealed", external_rack=shared_rack)
    graph = json_graph(room.build_graph())
    graph["provenance"] = {
        "factory": "robofluid_holodeck_room.robofluid_holodeck_room",
        "object": ROOM_IDENTITY,
        "shader": "engine_toy/shaders/robofluid_holodeck.frag",
        "fabricator_boards": sorted(fab_summary["boards"]) if fab_summary else [],
        "escape_verification": {
            "trapped": esc_trapped, "low_slew": esc_low_slew, "disabled": esc_disabled,
        },
        "hydraulics": poses["hydraulics_summary"],
    }
    catalogue_dir = out_root / "catalogue"
    revision = save_compound(
        catalogue_dir, "rooms", ROOM_IDENTITY, room.label, graph,
        group="dev", tool=False,
        provenance=graph["provenance"],
        canvas=canvas_path,
        pose_products=(poses["trunk_poses"], poses["floor_poses"]),
    )

    # 6. Round-trip verification via load_compound, load_runtime & mount_record
    from compound_archetype import mount_record
    loaded = load_compound(catalogue_dir, ROOM_IDENTITY, revision, {"dev"})
    runtime_canvas, runtime_poses = load_runtime(catalogue_dir, ROOM_IDENTITY, revision, {"dev"})
    mount_line = mount_record(catalogue_dir, ROOM_IDENTITY, revision, {"dev"}, room.label)

    # 7. Render 3-pose visual proof PNG
    proof_png = render_room_pose_proof(
        out_root / "robofluid_holodeck_room_poses.png", external_rack=shared_rack
    )

    result = {
        "revision": revision,
        "catalogue": str(catalogue_dir),
        "canvas": str(canvas_path),
        "runtime_canvas": str(runtime_canvas),
        "mount_record": mount_line,
        "loaded_nodes": len(loaded.document["nodes"]),
        "runtime_files": sorted([runtime_canvas.name, *(p.name for p in runtime_poses)]),
        "proof_png": str(proof_png),
        "hydraulics": poses["hydraulics_summary"],
        "escape": {"trapped": esc_trapped, "low_slew": esc_low_slew, "disabled": esc_disabled},
        "smoke": smoke,
        "fabricator_board_count": len(fab_summary["boards"]) if fab_summary else 0,
    }
    (out_root / "export-receipt.json").write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    return result


if __name__ == "__main__":
    summary = export_holodeck_compound_archetype()
    print(json.dumps(summary, indent=2, sort_keys=True))
