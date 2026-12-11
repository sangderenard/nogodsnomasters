"""What holds a racked unit up at the back (rack_parts, lab_instrument)."""
import pytest

import cooling_parts as cp
import fasteners
import lab_instrument as lab
import rack_parts as rack
import synth_rack_parts as srp


@pytest.fixture(scope="module")
def synth_rack_doc():
    return srp.synth_rack().build_graph()


def test_rear_rails_carry_the_same_holes_and_mounts_as_the_front():
    m = rack.equipment_rack(4)
    names = {p.identity for p in m.parts}
    for side in ("left", "right"):
        for u in range(4):
            for k in range(3):
                assert f"equipment-rack.hole_{side}_{u}_{k}" in names
                assert f"equipment-rack.rear_hole_{side}_{u}_{k}" in names
    roles = [q.role for p in m.parts for q in p.ports]
    assert roles.count("rack-rail") == roles.count("rack-rail-rear") == 8


def test_every_cased_unit_is_held_at_the_back_by_slides_or_angles(synth_rack_doc):
    doc = synth_rack_doc
    held = [n for n in doc["nodes"] if n.get("rack_support") in ("angle", "slide")]
    by = {}
    for n in held:
        by.setdefault(n["supports"], set()).add(n["rack_support"])
    # the fader units are deep enough for a 12" slide: they ride on slides;
    # the insert-built units rest their host's pan on a pair of angles
    slid = ("band_split", "band_combine", "fft_split", "fft_combine")
    assert {k: v for k, v in by.items() if k in slid} == {k: {"slide"} for k in slid}
    rest = {k: v for k, v in by.items() if k not in slid}
    assert rest and all(v == {"angle"} for v in rest.values())
    assert len(held) == 4 * 2 + 2 * len(rest)


def test_a_short_unit_rests_on_angles_under_its_case():
    import crt_bench
    import led_parts
    unit = led_parts.signal_router()
    graph = unit.build_graph()
    front = next(n for n in graph["nodes"] if n.get("hull") == "front-panel" and n.get("rack"))
    import numpy as np
    at = np.asarray(rack.slot(0)) - np.asarray(front["rack"]["origin_m"])
    held = crt_bench._rack_support("router", unit, at, 0, front["rack"], 4)
    pan = next(n for n in graph["nodes"] if n.get("hull") == "bottom-pan")
    under = pan["reference_position"][1] - pan["body_half_extent_m"][1] + at[1]
    pair = [p for p in held.parts if p.attributes.get("rack_support") == "angle"]
    assert len(pair) == 2
    for p in pair:
        assert p.position[1] + p.half_extent_m[1] == pytest.approx(under, abs=1e-9)
        assert abs(p.position[0]) - p.half_extent_m[0] < pan["body_half_extent_m"][0]
        assert p.position[2] + p.half_extent_m[2] <= -rack.RAIL_SHEET
        assert p.position[2] - p.half_extent_m[2] >= -rack.REAR_RAILS


def test_a_right_angle_stacks_on_the_earth_bar_and_skips_its_bolt():
    parts, _lines = rack.support_angles("unit", 0, 1, rack.bottom_of_units() + 0.008, rack_units=4)
    names = {p.identity for p in parts}
    assert "unit.support_right_screw_0" not in names          # the bar's own bolt is there
    assert "unit.support_left_screw_0" in names
    rear_l = next(p for p in parts if p.identity == "unit.support_left_rear_flange")
    rear_r = next(p for p in parts if p.identity == "unit.support_right_rear_flange")
    assert rear_r.position[2] - rear_l.position[2] == pytest.approx(2 * rack.EARTH_BAR_HALF[2])


def test_a_ledge_with_no_room_under_the_case_is_refused():
    with pytest.raises(ValueError):
        rack.support_angles("unit", 0, 1, rack.bottom_of_units() + 0.001, rack_units=4)


def test_only_a_case_deep_enough_for_a_slide_is_tapped_and_its_taps_are_flush():
    import led_parts
    short = led_parts.signal_router()                  # 240 mm: shorter than any slide
    assert not [p for p in short.parts if p.part_role == "slide-tap"]
    assert lab.slide_length(0.30) is None and lab.slide_length(0.31) == pytest.approx(12 * 0.0254)
    m, _xy, _z = srp.rack_chassis("deep", "deep", "", units=2, depth=0.20, rated_w=30.0)
    taps = [p for p in m.parts if p.identity.startswith("deep.slide_tap_")]
    assert taps and len(taps) % 2 == 0
    panel = next(p for p in m.parts if p.attributes.get("hull") == "back-panel")
    hx = panel.half_extent_m[0] + lab.SHEET
    for t in taps:
        assert abs(t.position[0]) + t.half_extent_m[0] <= hx + 0.0002     # nothing proud for the rail
    nuts = [p for p in m.parts if p.identity.startswith("deep.slide_nut_")]
    assert all(abs(p.position[0]) < hx - lab.SHEET for p in nuts)
    # the side the slide runs down takes no fan; the fan goes on the back
    assert not [p for p in m.parts if p.part_role == "fan" and abs(p.attributes["fan"]["axis"][0]) > 0.5]
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    assert front.attributes["rack"]["slides_m"] == pytest.approx(lab.slide_length(0.40))


def test_slides_run_beside_the_case_inside_the_opening():
    parts, _ = rack.slides("unit", 0, 2, 0.216, 0.15, 0.0, -0.4, rack_units=4)
    for p in parts:
        assert abs(p.position[0]) - p.half_extent_m[0] >= 0.216 - 1e-9
    inner = [p for p in parts if p.attributes.get("rack_support") == "slide"]
    assert len(inner) == 2 and all(abs(p.position[0]) + p.half_extent_m[0] <= 0.5 * 0.450 for p in inner)


def test_with_the_cover_off_its_grilles_taps_flanges_and_screws_go_and_the_air_is_shared():
    m, _xy, _z = srp.rack_chassis("deep", "deep", "", units=2, depth=0.20, rated_w=30.0, cooling="passive")
    closed = fasteners.detailed(m.build_graph())
    assert [n for n in closed["nodes"] if n.get("thermal", {}).get("open_area_m2")]
    opened = lab.case_open(closed)
    nodes = opened["nodes"]
    for hull in lab.COVER_HULLS:
        assert not [n for n in nodes if n.get("hull") == hull], hull
    # no vent declares an opening any more: the case is gone, its air the rack's
    assert not [n for n in nodes if n.get("grille")]
    assert next(n for n in nodes if n.get("hull") == "bottom-pan")["air_volume"] == "shared"


def test_an_enclosed_rack_passes_its_cables_through_a_brush_panel_and_an_open_one_round_its_side():
    import crt_bench as cb
    import rack_parts as rk
    back = -rk.REAR_RAILS
    front = {"position": (0.1, 0.6, 0.016)}
    rear = {"position": (-0.1, 0.5, -0.25)}
    through = cb._passage(front, rear, back, "enclosed", (0.05, 0.9))
    assert [p[0][0] for p in through] == [0.05, 0.05] and all(p[1][2] < 0 for p in through)
    round_side = cb._passage(front, rear, back, "open", None)
    assert all(abs(p[0][0]) > rk.OUTSIDE_HALF for p in round_side)
    assert cb._passage(rear, front, back, "enclosed", (0.0, 0.9))[0][1][2] > 0    # b toward a: the other way
    beside = cb._passage(rear, {"position": (0.5, 0.3, -0.2)}, back, "enclosed", None)
    assert len(beside) == 1 and beside[0][0][0] > rk.OUTSIDE_HALF


def test_an_open_rack_has_no_side_panels_and_a_brush_panel_fills_a_free_unit():
    import rack_parts as rk
    open_rack = rk.equipment_rack(8, style="open")
    assert not any(p.identity.endswith(("side_left", "side_right")) for p in open_rack.parts)
    panel, centre = rk.brush_panel("b", 3)
    assert abs(centre[1] - (rk.bottom_of_units() + 3.5 * 0.04445)) < 1e-9
    assert {p.identity.rsplit(".", 1)[1] for p in panel.parts} >= {"brush_top", "brush_bottom", "plate_top"}


def test_a_patch_panel_feeds_each_coupler_through_from_front_to_back():
    import rack_parts as rk
    panel, couplers = rk.bnc_patch_panel("pp", 3)
    assert len(couplers) == rk.PATCH_COUPLERS
    xs = [x for _, _, x in couplers]
    assert xs == sorted(xs) and abs(xs[1] - xs[0] - rk.PATCH_PITCH) < 1e-9
    feeds = {n["identity"]: n["feeds_through"] for n in panel.build_graph()["nodes"] if n.get("feeds_through")}
    assert len(feeds) == 2 * rk.PATCH_COUPLERS
    assert feeds["pp.front_1"] == "rear_1" and feeds["pp.rear_1"] == "front_1"


def test_front_to_back_patches_land_on_the_patch_panel_and_their_laws_and_shields_pass_through():
    import crt_bench as cb
    import bench_laws as bl
    import rack_ground as rg
    via_panel = cb.whole_bench(cabled=True).build_graph()
    via_brush = cb.whole_bench(cabled=True, passage="brush").build_graph()
    assert any("patch_panel" in n["identity"] for n in via_panel["nodes"])
    wires = lambda g: {(a, b) for _, a, b in bl.law_port_cables(g)}
    assert wires(via_panel) == wires(via_brush)
    shields = lambda g: {frozenset((a, b)) for _, a, b, _ in rg._shield_runs(g)}
    assert shields(via_panel) == shields(via_brush)
