"""Light-table rails: bolt friction joints, carriers bound to rail axes, rails bolted crosswise on carriers."""
import copy
import math

import numpy as np
import pytest

import light_table_rails as ltr
import optical_bench_parts as obp
from light_table_scene import Placement, compose


def _table():
    board = Placement("board", obp.optical_breadboard(1.2, .75), (0.0, 0.0, 0.0))
    rail = ltr.rail_on_table("rail_a", ltr.table_rail(.6), board, (0, 0), along="x")
    carrier = ltr.carrier_on_rail("car_a", ltr.bound_carrier(.6, 0.0), rail)
    cross = ltr.rail_on_carriers("rail_x", ltr.table_rail(.3), [carrier], carried_by="car_a")
    cross_carrier = ltr.carrier_on_rail("car_x", ltr.bound_carrier(.3, 0.0), cross)
    return compose([board, rail, carrier, cross, cross_carrier])


def _at(doc, identity):
    return np.asarray(next(n for n in doc["nodes"] if n["identity"] == identity)["reference_position"])


def test_bolt_preload_follows_torque_and_stops_at_proof():
    d, p = 0.006, 0.001
    assert ltr.stress_area_m2("M6") == pytest.approx(math.pi / 4 * (d - .9382 * p) ** 2)
    assert ltr.preload_n(5.0) == pytest.approx(5.0 / (.20 * d))
    proof = .9 * ltr.stress_area_m2("M6") * 580e6
    assert ltr.preload_n(50.0) == pytest.approx(proof)


def test_faying_friction_is_the_coat_when_coated():
    assert ltr.faying_friction("black_anodize") == pytest.approx(.60)     # anodic oxide over aluminium
    assert ltr.faying_friction("aluminium") == pytest.approx(1.05)         # bare 6061


def test_table_rail_bolts_land_on_breadboard_holes():
    board = Placement("board", obp.optical_breadboard(1.2, .75), (0.0, 0.0, 0.0))
    rail = ltr.table_rail(.6)
    bolting = next(p for p in rail.parts if "rail_bolting" in p.attributes).attributes["rail_bolting"]
    assert bolting["slip_n"] == pytest.approx(.60 * ltr.preload_n(5.0) * bolting["bolts"])
    placed = ltr.rail_on_table("rail_a", rail, board, (0, 0), along="x")
    doc = compose([board, placed])
    pitch = obp.lab_kit("breadboard_pitch_m6")
    for node in doc["nodes"]:
        if node.get("part_role") == "rail-bolt":
            x, _, z = node["reference_position"]
            assert x / pitch == pytest.approx(round(x / pitch), abs=1e-9)
            assert z == pytest.approx(0.0, abs=1e-12)
    with pytest.raises(ValueError):          # the rail would reach past the tapped area
        ltr.rail_on_table("rail_b", ltr.table_rail(.6), board, (20, 0), along="x")


def test_carrier_slide_is_the_rail_axis_with_the_rail_travel():
    axes = ltr.bound_axes(_table())
    lower = next(s for s in axes["slides"] if s["carrier"] == "car_a")
    assert lower["rail"] == "rail_a" and lower["parent"] == "base"
    assert np.allclose(lower["axis"], [1.0, 0.0, 0.0])
    travel = .5 * .6 - .5 * obp.lab_kit("carrier_length")
    assert (lower["lower"], lower["upper"]) == (pytest.approx(-travel), pytest.approx(travel))
    assert lower["clamp_slip_n"] > 0.0
    with pytest.raises(ValueError):          # a carrier made for another rail length does not seat
        board = Placement("board", obp.optical_breadboard(1.2, .75), (0.0, 0.0, 0.0))
        rail = ltr.rail_on_table("rail_a", ltr.table_rail(.6), board, (0, 0), along="x")
        ltr.carrier_on_rail("car", ltr.bound_carrier(.3), rail)


def test_cross_rail_rides_its_carrier_and_has_its_own_axis():
    doc = _table()
    axes = ltr.bound_axes(doc)
    upper = next(s for s in axes["slides"] if s["carrier"] == "car_x")
    assert abs(float(np.dot(upper["axis"], [1.0, 0.0, 0.0]))) < 1e-12     # crosswise
    assert upper["parent"] == "rail_x/optical-rail.base_link"
    crown, cross_car, base = ("rail_x/optical-rail.dovetail_crown", "car_x/rail-carrier.carriage",
                              "rail_a/optical-rail.base")
    moved = obp.pose_bench_joint(copy.deepcopy(doc), "car_a/rail-carrier.carriage", .1)
    for identity in (crown, cross_car):
        assert np.allclose(_at(moved, identity) - _at(doc, identity), [.1, 0.0, 0.0])
    assert np.allclose(_at(moved, base), _at(doc, base))
    slid = obp.pose_bench_joint(copy.deepcopy(doc), "car_x/rail-carrier.carriage", .05)
    assert np.allclose(_at(slid, cross_car) - _at(doc, cross_car), .05 * np.asarray(upper["axis"]))
    assert np.allclose(_at(slid, crown), _at(doc, crown))
    rails = {r["rail"]: r for r in axes["rails"]}
    assert rails["rail_x"]["bolted_to"] == {"carriers": ["car_a"], "carried_by": "car_a"}


def test_a_bench_nested_in_a_room_keeps_its_joint_chain():
    """compose() rewrites joint parents when a composite is placed inside another (the house bench in its room)."""
    import light_table_parts as ltp
    from modular_assembly import AssembledMachine

    board = Placement("board", obp.optical_breadboard(1.2, .75), (0.0, 0.0, 0.0))
    rail = ltr.rail_on_table("rail_a", ltr.table_rail(.6), board, (0, 0), along="x")
    carrier = ltr.carrier_on_rail("car_a", ltr.bound_carrier(.6, 0.0), rail)
    post = ltr.mount_on_carrier("post", ltp.optical_block(.13, .091, .13), carrier)
    bench = compose([board, rail, carrier, post])
    bench.update(identity="bench", label="bench", automation=False)
    room = compose([Placement("bench", AssembledMachine("bench", "bench", "nested", bench), (2.0, .5, 1.0))])
    axes = ltr.bound_axes(room)                     # raised StopIteration before the parents were rewritten
    slide = next(s for s in axes["slides"] if s["carrier"] == "bench/car_a")
    assert slide["rail"] == "bench/rail_a"
    assert slide["joint"] == "bench/car_a/rail-carrier.carriage"
    knob = next(n for n in room["nodes"] if n["identity"].endswith("rail-carrier.carriage.lock_knob"))
    assert knob["joint"]["parent"] == "bench/car_a/rail-carrier.carriage"
    block = next(n for n in room["nodes"] if n["identity"].startswith("bench/post/") and "joint" in n)
    moved = obp.pose_bench_joint(copy.deepcopy(room), slide["joint"], .1)
    assert np.allclose(_at(moved, block["identity"]) - _at(room, block["identity"]), .1 * np.asarray(slide["axis"]))


def test_a_mounted_machine_sits_at_the_rest_deck_and_the_station_moves_it_once():
    import light_table_parts as ltp

    board = Placement("board", obp.optical_breadboard(1.2, .75), (0.0, 0.0, 0.0))
    rail = ltr.rail_on_table("rail_a", ltr.table_rail(.6), board, (0, 0), along="x")
    carrier = ltr.carrier_on_rail("car_a", ltr.bound_carrier(.6, .2), rail)
    post = ltr.mount_on_carrier("post", ltp.optical_block(.13, .091, .13), carrier)
    deck = next(port for p in carrier.machine.parts for port in p.ports if port.role == "deck")
    rest = np.asarray(carrier.at_m) + carrier.matrix() @ np.asarray(deck.position)
    assert np.allclose(post.at_m, rest)                       # the station is not added here
