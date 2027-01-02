"""The ring of card slots and the NN machine built round it: every contact reaches the net it is meant to, and the round plates are cut."""
import math

import numpy as np
import pytest

import board_layout as bl
import fab_chips as fc
import nn_carousel as nn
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
