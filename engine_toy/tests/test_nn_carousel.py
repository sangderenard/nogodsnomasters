"""The ring of card slots and the NN machine built round it: every contact reaches the net it is meant to, and the round plates are cut."""
import math

import numpy as np
import pytest

import board_layout as bl
import fab_chips as fc
import nn_carousel as nn
import nn_carousel_lift as gear
import slot_ring as ring


def _edge(job):
    return next(text for name, text in bl.fabrication_files(job).items() if name.endswith("Edge_Cuts.gbr"))


def _pads(job, ref):
    return {int(p[1]): (np.array(p[2:4]), p[7]) for p in job.pads if p[0] == ref}


@pytest.mark.parametrize("plate", (ring.power_plate, ring.middle_plate, nn.signal_plate))
def test_a_plate_is_routed_and_cut_round(plate):
    job = plate()
    assert not job.unrouted
    outer, inner = fc.edge_cuts(_edge(job))
    for path, radius in ((outer, ring.RING[1] + .5), (inner, ring.RING[0] - .5)):       # the bit's half width off the board
        assert all(math.hypot(*xy) == pytest.approx(radius, abs=.06) for xy in path)
    for net, pads in job.design.nets.items():
        assert pads, net


def test_a_square_board_has_no_outline_to_cut():
    assert fc.edge_cuts(_edge(nn.controller_board())) == []


def test_every_slot_has_every_bus_and_a_line_of_its_own():
    job = ring.power_plate()
    for place in range(1, ring.SLOTS_PER_TILE + 1):
        nets = {pin: net for pin, (_, net) in _pads(job, f"J{place}").items() if net}
        assert nets == {**ring.BUS_NETS, ring.ACTIVE: f"A{place}"}


def test_the_middle_plate_meets_the_tops_of_the_cards_below():
    """Where the plate over the cards, turned to face down, meets a finger, the middle plate has a contact with that finger's net."""
    middle, over = ring.middle_plate(), nn.signal_plate()
    for place in range(1, ring.SLOTS_PER_TILE + 1):
        bay = ring.Bay.at(place)
        under = list(_pads(middle, f"B{bay.slot[1:]}").values())
        for finger, (at, _) in _pads(over, bay.above).items():
            gap, net = min((np.hypot(*(xy - at[::-1])), net) for xy, net in under)
            assert gap < 1e-6
            assert net == {**ring.BUS_NETS, ring.ACTIVE: f"B{place}"}.get(finger, "")
        upper = {pin: net for pin, (_, net) in _pads(middle, bay.slot).items() if net}
        assert upper == {**ring.BUS_NETS, ring.ACTIVE: f"A{place}"}


def test_the_machine_seats_its_cards_top_and_bottom():
    machine = nn.nn_carousel()                              # it refuses a contact that misses its spring or meets another net
    cards = [p for p in machine.parts if p.attributes.get("nn_network")]
    assert [p.attributes["nn_network"] for p in cards] == list(nn.NETWORKS)
    joined = {line.identity for line in machine.lines}
    for card in cards:
        assert {f"{card.identity}.J1_{pin}" for pin in (*nn.SUPPLY, *nn.RETURN, ring.ACTIVE)} <= joined
        assert {f"{card.identity}.JTOP_{pin}" for pin in nn.CONTACTS.values()} <= joined
    front = next(p for p in machine.parts if p.attributes.get("hull") == "front-panel")
    assert front.attributes["rack"]["units"] == nn.UNITS


def _solid(node):
    from vehicle_mesh import _node_solid_geometry
    return np.asarray(_node_solid_geometry(node)[0], float).reshape(-1, 3)


def _marks(node):
    """The corners of a part; of a round one, whose corners may be anywhere round it, two points on its axis."""
    way = node.get("lathe_axis") if node.get("lathe_axis") is not None else node.get("annulus_axis")
    if way is None:
        return _solid(node)
    at = np.asarray(node["reference_position"], float)
    return np.array((at, at + .01 * np.asarray(way, float)))


def _about(points, origin, axis, angle):
    k, p = np.asarray(axis, float), points - origin
    return origin + p * np.cos(angle) + np.cross(k, p) * np.sin(angle) + np.outer(p @ k, k) * (1. - np.cos(angle))


def test_its_joints_move_it_to_where_it_is_built():
    """The lever, lift, ring, door and tie rod say how they move: moving the closed machine by that gives the open one."""
    import part_motion
    at = {"lever": gear.LEVER_DEG, "turn": 150., "door": 105.}
    shut, opened = (nn.nn_carousel(**where).build_graph() for where in ({}, at))
    joints = {j["name"].split("nn-carousel.")[-1]: j for j in part_motion.articulation(shut)["joints"]}
    ends = {j["name"].split("nn-carousel.")[-1]: j["value"] for j in part_motion.articulation(opened)["joints"]}
    solids, final = ({n["identity"]: n for n in g["nodes"]} for g in (shut, opened))
    astray = []
    for name in ("lever", "follower", "tie", "lift", "turn", "door"):
        joint = joints[name]
        assert joint["parts"] and ends[name] > 0.
        for part in joint["parts"]:
            try:
                points, there = _marks(solids[part]), _marks(final[part])
            except (KeyError, ValueError):
                continue                                    # a part with no solid of its own
            if len(points) != len(there):                   # a notched disc is cut into other triangles once turned: its middle
                points, there = (np.asarray(n[part]["reference_position"], float)[None] for n in (solids, final))
            origin = np.array(joint["origin"])
            if joint["type"] == "prismatic":
                points = points + ends[name] * np.array(joint["axis"])
            else:
                points = _about(points, origin, joint["axis"], ends[name])
                if name == "tie":                           # carried round on the lever's crank
                    points = _about(points, np.array(joints["lever"]["origin"]), joints["lever"]["axis"], ends["lever"])
            if np.abs(points - there).max() >= 2e-4:
                astray.append((name, part, round(1e3 * float(np.abs(points - there).max()), 3)))
    assert not astray, astray[:6]


def test_the_power_is_off_before_a_card_lets_go():
    nodes = {n["identity"].split("nn-carousel.")[-1]: n for n in nn.nn_carousel().build_graph()["nodes"]}
    finger = _solid(nodes["turn.card1.pad_JTOP_1_f"])[:, 1]
    spring = np.concatenate([_solid(n)[:, 1] for key, n in nodes.items() if key.startswith("lift.ring") and "_spring_" in key])
    engaged = finger.max() - .5 * (spring.min() + spring.max())
    assert gear.raised(gear.CUT_DEG) < .5 * engaged
    assert nodes["cutoff"]["contactor"]["closed"]
    for where in ({"lever": gear.CUT_DEG}, {"door": 5.}, {"lever": gear.LEVER_DEG, "turn": 60., "door": 105.}):
        parts = {p.identity.split("nn-carousel.")[-1]: p for p in nn.nn_carousel(**where).parts}
        assert not parts["cutoff"].attributes["contactor"]["closed"]


def test_every_seat_comes_round_to_the_door():
    x, _, w, _ = gear.DOOR
    half, clear = np.radians(180. / ring.BAYS), np.degrees(np.arctan2(w, .32 - nn.CENTRE[2]))
    for quarter in range(nn.QUADRANTS):
        for bay in range(ring.BAYS // nn.QUADRANTS):
            angle = 90. * quarter + np.degrees(half) * (2 * bay + 1)
            turns = np.arange(-gear.TURN_DEG, gear.TURN_DEG + 1., 360. / ring.BAYS)
            assert np.abs((angle + turns + 180.) % 360. - 180.).min() < .5 * clear


@pytest.mark.parametrize("where", ({"turn": 20.}, {"lever": 40., "turn": 5.}, {"turn": 180.}, {"lever": 120.}))
def test_it_refuses_to_stand_where_it_cannot(where):
    with pytest.raises(ValueError):
        nn.nn_carousel(**where)


def test_a_card_stands_in_any_holder_of_its_side_and_a_holder_may_be_empty():
    keys = list(nn.NETWORKS)
    machine = nn.nn_carousel(seats={keys[0]: 25, keys[1]: 48, keys[3]: None})
    cards = {p.identity.split(".")[-1]: p for p in machine.parts if p.attributes.get("nn_network")}
    assert len(cards) == 2 and sorted(p.attributes["nn_seat"] for p in cards.values()) == [25, 48]
    disc = next(p for p in machine.parts if p.identity == "nn-carousel.turn")
    assert len(disc.attributes["card_holders"]) == 48            # there with a card or without
    for wrong in ({keys[0]: 2}, {keys[0]: 3, keys[2]: 3}):
        with pytest.raises(ValueError):
            nn.nn_carousel(seats=wrong)
