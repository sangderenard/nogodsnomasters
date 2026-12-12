"""The studio's radio: the sync distributor's built-in receiver, the receiver dongle, the camera's transmitter."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import flash_parts as fp  # noqa: E402


def _nodes(machine):
    return machine.build_graph()["nodes"]


def _boxes_overlap(a, b):
    ca, cb = np.asarray(a["reference_position"]), np.asarray(b["reference_position"])
    ha, hb = np.asarray(a["body_half_extent_m"]), np.asarray(b["body_half_extent_m"])
    return bool(np.all(np.abs(ca - cb) < ha + hb - 1e-4))


def test_the_distributor_listens_on_its_input_channel():
    for rack in (False, True):
        m = fp.sync_distributor(outputs=8, rack=rack, in_channel=11, analysis_tap=not rack)
        nodes = _nodes(m)
        law = next(n for n in nodes if (n.get("law") or {}).get("module") == "sync_distributor_law")["law"]
        assert law["parameters"]["in_channel"] == 11.0
        dip = next(n for n in nodes if n.get("law_column") == "in_channel" and "control_value" in n)
        assert dip["control_value"] == 10 and dip["control_label"] == "RX CH 11"
        rx = next(n for n in nodes if n["identity"].endswith(".rx_antenna"))
        tx = next(n for n in nodes if n["identity"].endswith(".antenna"))
        assert rx["radio"] == "receiver" and rx["channel"] == 11 and tx["radio"] == "transmitter"
        backs = [n for n in nodes if n["reference_position"][2] < -0.05 and n is not rx
                 and not n["identity"].startswith(rx["identity"])]
        # clear of everything on the back but what it is mounted through (the panel the transmitter's is in too)
        assert not [n["identity"] for n in backs if _boxes_overlap(rx, n) and not _boxes_overlap(tx, n)], rack


def test_the_dongle_plugs_into_a_sync_jack_and_the_transmitter_rides_a_hot_shoe():
    rx = _nodes(fp.radio_receiver(channel=3))
    plug = next(n for n in rx if n.get("connector") == "phone-3.5mm")
    assert plug["connector_gender"] == "male" and plug["carries"] == "sync_out"
    assert plug["reference_position"][1] < 0 < next(n for n in rx if n.get("radio") == "receiver"
                                                      and n.get("part_role") == "housing")["reference_position"][1]
    tx = _nodes(fp.radio_transmitter(channel=3))
    foot = next(n for n in tx if n.get("connector") == "hot-shoe-ISO518")
    assert foot["carries"] == "sync_in" and abs(2 * foot["body_half_extent_m"][0] - 0.018) < 1e-9
    assert abs(foot["reference_position"][1] - foot["body_half_extent_m"][1]) < 1e-12   # the foot's underside at y=0
    for nodes in (rx, tx):
        dip = next(n for n in nodes if n.get("law_column") == "channel" and "control_value" in n)
        assert dip["control_value"] == 2
