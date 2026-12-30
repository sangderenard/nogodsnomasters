"""The sand-well breadboard: tapped border, untapped sand well, rails bolted round it and spanning it."""
import numpy as np
import pytest

import light_table_breadboard as lb
import light_table_rails as ltr
import material_physics as mp
import optical_bench_parts as obp
import studio_materials
from light_table_scene import Placement, compose

STAGE_TOP_Y = 1.219


def _board():
    return Placement("board", lb.sand_well_breadboard(), (0.0, STAGE_TOP_Y, 0.0))


def test_board_fits_the_stage_and_every_material_is_bridged():
    board = lb.sand_well_breadboard()
    assert board.build_graph()["nodes"]
    assert {p.material for p in board.parts} <= set(studio_materials.BRIDGE)
    boxes = [p for p in board.parts if p.part_role != "isolation-foot"]
    lo = np.min([np.asarray(p.position) - p.half_extent_m for p in boxes], axis=0)
    hi = np.max([np.asarray(p.position) + p.half_extent_m for p in boxes], axis=0)
    assert hi[0] - lo[0] <= 2.438 and hi[2] - lo[2] <= 1.219        # inside the 8 x 4 ft felt top
    anchor = next(port for p in board.parts for port in p.ports if port.role == "ground-anchor")
    assert anchor.position[1] == pytest.approx(0.0)                   # it stands on its feet at Y = 0


def test_sand_bed_is_light_table_sand_below_the_deck():
    board = lb.sand_well_breadboard()
    bed = lb.sand_bed(board)
    meta = next(p for p in board.parts if "breadboard" in p.attributes).attributes["breadboard"]
    assert bed["material"] == "light-table-sand"
    assert bed["contact"] in mp.CONTACT_PROFILES
    assert bed["surface_y_m"] == pytest.approx(meta["deck_y_m"] - lb.SAND_BELOW_DECK_M)
    sand = next(p for p in board.parts if p.part_role == "sand-bed")
    volume = float(np.prod(2.0 * np.asarray(sand.half_extent_m)))
    assert sand.mass_kg == pytest.approx(volume * mp.AGGREGATES["silica-sand"].dry_density_kg_m3)


def test_holes_exist_on_the_border_and_not_in_the_well():
    board = lb.sand_well_breadboard()
    assert obp.breadboard_hole(board, 0, 18)[2] == pytest.approx(0.45)
    for hole in ((0, 0), (20, 10), (-24, -12)):
        with pytest.raises(ValueError, match="well"):
            obp.breadboard_hole(board, *hole)


def test_rails_bolt_round_the_well_and_a_cross_rail_spans_it():
    board = _board()
    north = ltr.rail_on_table("rail_n", ltr.table_rail(.6), board, (0, 18), along="x")
    south = ltr.rail_on_table("rail_s", ltr.table_rail(.6), board, (0, -18), along="x")
    with pytest.raises(ValueError, match="well"):
        ltr.rail_on_table("rail_in", ltr.table_rail(.6), board, (0, 0), along="x")
    car_n = ltr.carrier_on_rail("car_n", ltr.bound_carrier(.6, 0.0), north)
    car_s = ltr.carrier_on_rail("car_s", ltr.bound_carrier(.6, 0.0), south)
    span = ltr.rail_on_carriers("span", ltr.table_rail(1.0), [car_n, car_s], carried_by="car_n")
    doc = compose([board, north, south, car_n, car_s, span])
    crown = next(n for n in doc["nodes"] if n["identity"] == "span/optical-rail.dovetail_crown")
    assert crown["reference_position"][2] == pytest.approx(0.0, abs=1e-9)     # centred over the well
    rails = {r["rail"]: r for r in ltr.bound_axes(doc)["rails"]}
    assert rails["span"]["bolted_to"]["carriers"] == ["car_n", "car_s"]
    sand_top = STAGE_TOP_Y + lb.sand_bed(board.machine)["surface_y_m"]
    assert crown["reference_position"][1] > sand_top                         # it spans above the sand
