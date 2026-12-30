"""The Dark Studio light table's breadboard: a tapped steel deck round a holography sand well.

The owner chose (2026-12-29) "Sand well in the board": one breadboard sized to the house's eight-by-four-foot
product stage, a tapped M6 border for the bolted rails (``light_table_rails``), and a recessed bed of light-table
sand in the middle where free parts stand. A holography sand table seats its optics in dry sand for the sand's
damping; here the bed is the material ``light-table-sand`` (``material_physics``: silica sand, its contact profile
for the rigid-body laws). Cross rails on carriers span the well from border to border.

Built as ``optical_bench_parts.optical_breadboard`` is built, in its conventions and kit (Thorlabs-class honeycomb:
58 mm thick on 12 mm elastomer isolation feet, a 5 mm skin, M6 on 25 mm): it stands on Y = 0, its frame is the
board's centre, its ``breadboard`` declaration is the one ``breadboard_hole`` reads, with the well declared as an
untapped opening (``wells``) so no hole and no rail bolt lands in it.

SIZE. 2.40 x 1.20 m, the largest standard optical-table top inside the stage's 2.438 x 1.219 m felt top. The well is
1.20 x 0.60 m in the middle: a 0.30 m tapped border front and back (room for a rail and its carriers) and 0.60 m at
each end. The sand stands 2 mm below the deck in a stainless pan the depth of the honeycomb under the skin (51 mm
of sand); the well's walls are the core's sealed edge.
"""
from __future__ import annotations

import math

import material_physics
import optical_bench_parts as obp
from light_table_parts import BENCH_MATERIAL, DOWN, STEEL_KG_M3, UP, _machine, _port
from studio_mounts import _bar, _drum, _joined

#: the board, its well, and how far the sand stands below the deck
BOARD_M = (2.40, 1.20)
WELL_M = (1.20, 0.60)
SAND_BELOW_DECK_M = 0.002
SAND_MATERIAL = "light-table-sand"
#: the granular record the sand bed is (its dry density is the bed's mass)
SAND_GRANULAR = material_physics.GRANULAR_OF[SAND_MATERIAL]
#: the honeycomb core's density (as optical_breadboard's)
CORE_KG_M3 = 420.0
PAN_T_M = 0.0015


def sand_well_breadboard(width_m: float = BOARD_M[0], depth_m: float = BOARD_M[1], *,
                         well_m: tuple[float, float] = WELL_M, pitch_m: float | None = None):
    """A honeycomb breadboard with a tapped M6 border round a recessed sand well."""
    w, d = float(width_m), float(depth_m)
    ww, wd = float(well_m[0]), float(well_m[1])
    t = obp.lab_kit("breadboard_thickness")
    pitch = float(pitch_m) if pitch_m is not None else obp.lab_kit("breadboard_pitch_m6")
    foot_h = obp.lab_kit("breadboard_foot_h")
    skin = 0.005
    if not all(math.isfinite(v) and v > 0.0 for v in (w, d, ww, wd, pitch)):
        raise ValueError("board, well and pitch must be positive")
    border = min(0.5 * (w - ww), 0.5 * (d - wd))
    if border < 4.0 * pitch:
        raise ValueError("the tapped border round the well must be at least four hole pitches wide")
    deck_y = foot_h + t
    floor_y = foot_h + skin
    sand_top = deck_y - SAND_BELOW_DECK_M
    x0, x1, z0, z1 = -0.5 * ww, 0.5 * ww, -0.5 * wd, 0.5 * wd
    meta = {"width_m": w, "depth_m": d, "deck_y_m": deck_y, "pitch_m": pitch, "thread": "M6",
            "cols": int(math.floor((w - 2.0 * pitch) / pitch)) + 1,
            "rows": int(math.floor((d - 2.0 * pitch) / pitch)) + 1,
            "wells": [[x0, z0, x1, z1]]}

    name = "sand-well-breadboard"
    m = _machine(name, f"Sand-well breadboard ({w * 1e3:.0f} x {d * 1e3:.0f} mm, M6 {pitch * 1e3:.0f} mm)",
                 "Honeycomb optical breadboard with a tapped M6 border round a recessed holography sand well.")

    # six elastomer isolation feet: the four corners and the middle of each long side
    foot_r = 0.024
    fx, fz = 0.5 * w - 0.06, 0.5 * d - 0.06
    for idx, (x, z) in enumerate(((-fx, -fz), (fx, -fz), (-fx, fz), (fx, fz), (0.0, -fz), (0.0, fz))):
        foot = _drum(f"{name}.foot_{idx}", (x, 0.0, z), UP, foot_h, foot_r, "elastomer", density=1200.0,
                     role="isolation-foot")
        if idx == 0:
            _port(foot, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, foot_r, role="ground-anchor")
        m.parts.append(foot)

    bottom = _bar(f"{name}.bottom_skin", (-0.5 * w, foot_h, -0.5 * d), (0.5 * w, floor_y, 0.5 * d),
                  "stainless-plate", density=STEEL_KG_M3)
    m.parts.append(bottom)
    # the core and the tapped deck: four strips round the well
    strips = {
        "north": ((-0.5 * w, z1), (0.5 * w, 0.5 * d)),
        "south": ((-0.5 * w, -0.5 * d), (0.5 * w, z0)),
        "west": ((-0.5 * w, z0), (x0, z1)),
        "east": ((x1, z0), (0.5 * w, z1)),
    }
    for side, ((a, b), (c, e)) in strips.items():
        m.parts.append(_bar(f"{name}.core_{side}", (a, floor_y, b), (c, deck_y - skin, e), "black_anodize",
                            density=CORE_KG_M3, role="honeycomb-core"))
    decks = []
    for side, ((a, b), (c, e)) in strips.items():
        attrs = {"breadboard": meta} if side == "north" else {"breadboard_of": f"{name}.top_north"}
        deck = _bar(f"{name}.top_{side}", (a, deck_y - skin, b), (c, deck_y, e), BENCH_MATERIAL,
                    density=STEEL_KG_M3, role="optical-deck", **attrs)
        decks.append(deck)
    _port(decks[0], "deck", "structural-mount", (0.0, deck_y, 0.5 * (z1 + 0.5 * d)), UP, 0.5 * (0.5 * d - z1),
          role="breadboard-deck")
    m.parts.extend(decks)

    # the well: a stainless pan on the bottom skin, filled with sand to just under the deck
    m.parts.append(_bar(f"{name}.well_pan", (x0, floor_y, z0), (x1, floor_y + PAN_T_M, z1), "stainless-plate",
                        density=STEEL_KG_M3, role="sand-pan"))
    for side, lo, hi in (("north", (x0, floor_y, z1 - PAN_T_M), (x1, deck_y, z1)),
                         ("south", (x0, floor_y, z0), (x1, deck_y, z0 + PAN_T_M)),
                         ("west", (x0, floor_y, z0), (x0 + PAN_T_M, deck_y, z1)),
                         ("east", (x1 - PAN_T_M, floor_y, z0), (x1, deck_y, z1))):
        m.parts.append(_bar(f"{name}.well_wall_{side}", lo, hi, "stainless-plate", density=STEEL_KG_M3,
                            role="sand-pan"))
    bed_lo = (x0 + PAN_T_M, floor_y + PAN_T_M, z0 + PAN_T_M)
    bed_hi = (x1 - PAN_T_M, sand_top, z1 - PAN_T_M)
    granular = material_physics.AGGREGATES[SAND_GRANULAR]
    sand = _bar(f"{name}.sand_bed", bed_lo, bed_hi, SAND_MATERIAL, density=granular.dry_density_kg_m3,
                role="sand-bed",
                sand_bed={"material": SAND_MATERIAL, "granular": SAND_GRANULAR,
                          "contact": material_physics.CONTACT_OF[SAND_MATERIAL],
                          "surface_y_m": sand_top, "depth_m": sand_top - bed_lo[1],
                          "extent_m": [bed_lo[0], bed_lo[2], bed_hi[0], bed_hi[2]]})
    _port(sand, "surface", "structural-mount", (0.0, sand_top, 0.0), UP, 0.5 * min(ww, wd), mating=False,
          role="sand-surface")
    m.parts.append(sand)

    # perimeter trim, as optical_breadboard's
    rail_t = 0.004
    for side, a, c, b, e in (("west", -0.5 * w, -0.5 * w + rail_t, -0.5 * d, 0.5 * d),
                             ("east", 0.5 * w - rail_t, 0.5 * w, -0.5 * d, 0.5 * d),
                             ("north", -0.5 * w + rail_t, 0.5 * w - rail_t, 0.5 * d - rail_t, 0.5 * d),
                             ("south", -0.5 * w + rail_t, 0.5 * w - rail_t, -0.5 * d, -0.5 * d + rail_t)):
        m.parts.append(_bar(f"{name}.trim_{side}", (a, floor_y, b), (c, deck_y - skin, e), "aluminium"))
    return _joined(m, first=decks[0].identity)


def sand_bed(board) -> dict:
    """The board's sand-bed declaration (material, granular record, contact profile, surface height, extent)."""
    return next(p for p in board.parts if "sand_bed" in p.attributes).attributes["sand_bed"]
