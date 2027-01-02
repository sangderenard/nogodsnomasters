import pytest

from board_layout import hole_points
from drone_delivery_card import (BOARD_SIZE, COMMAND_PINS, OUTPUT_PINS, POWER_PINS, card, demonstration_drivers, measure)


def test_delivery_driver_pinout_and_sense_returns():
    job = card()
    assert not job.unrouted
    assert [p.at for p in job.design.components if p.kind == "mount-hole"] == list(hole_points(*BOARD_SIZE))
    contacts = {(ref, int(pin)): name for name, pads in job.design.nets.items() for ref, pin in pads}
    for ref, names in (("JIN", POWER_PINS), ("JCMD", COMMAND_PINS), ("JOUT", OUTPUT_PINS)):
        assert tuple(contacts[ref, pin] for pin in range(1, len(names)+1)) == names
    for channel in range(1, 6):
        connector = f"JDRV{channel}"
        assert contacts[connector, 5] == contacts["JOUT", 2*channel]
        assert contacts[connector, 4] == contacts[connector, 6] == contacts[f"RS{channel}", 1]


def test_five_cps_commands_use_their_own_returns():
    settings = {0: .25, 1: .5, 2: 0., 3: 1., 4: 0.}
    reading = measure(card(), settings, lead_ohms=dict.fromkeys(range(5), (.03, .02)),
                      feed_ohms=(.04, .025))
    assert not reading["limited"]
    assert reading["rail_v"] < reading["source_v"] == 5.
    assert 0. < reading["amps"][0] < reading["amps"][1] < reading["amps"][3] < .15
    assert reading["amps"][2] < 1.e-10 and reading["amps"][4] < 1.e-10
    assert reading["gains"][2] == reading["gains"][4] == 0.
    assert reading["supply_w"] == pytest.approx(reading["common_feed_loss_w"] + sum(
        row["load_w"] + row["lead_w"] + row["driver_w"] for row in reading["channels"]))


def test_shared_source_load_step_costs_held_channel_compliance():
    circuit = card(demonstration_drivers())
    feed = (.04, .035)
    leads = dict.fromkeys(range(5), (.025, .02))
    held = measure(circuit, {0: 1., 1: 0., 2: 0., 3: 0., 4: 0.}, lead_ohms=leads, feed_ohms=feed)
    loaded = measure(circuit, dict.fromkeys(range(5), 1.), lead_ohms=leads, feed_ohms=feed)
    assert not held["limited"] and held["channels"][0]["state"] == "regulated"
    assert loaded["limited"] and loaded["supply_w"] == pytest.approx(20.)
    assert loaded["requested_w"] > loaded["supply_w"]
    assert loaded["rail_v"] < held["rail_v"] and loaded["common_feed_drop_v"] > held["common_feed_drop_v"]
    assert loaded["channels"][0]["compliance_headroom_v"] < 0.
    assert loaded["channels"][0]["state"] == "compliance" and loaded["amps"][0] < held["amps"][0]
    assert all(row["optical_w"] == 0. for row in loaded["channels"])
