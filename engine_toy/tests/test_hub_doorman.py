"""The nexus's doorman: a bay for every running service, and the way out through a door."""
from struct import pack, unpack

import numpy as np

import hub_doorman as hub
import hub_room

B = hub.BAYS


def _names(*names):
    return b"".join(n.encode().ljust(hub.LETTERS, b"\0") for n in names).ljust(hub.NAMES * hub.LETTERS, b"\0")


class Ring:
    def __init__(self):
        self.bays, self.silent, self.out = bytes(B * hub.LETTERS), pack(f"{B}d", *(0.0,) * B), [0.0] * B

    def hears(self, *names, dt=1.0, came=1.0):
        present, leads, self.bays, self.silent = hub.admit(_names(*names), came, hub.directory(), dt, pack(f"{B}d", *self.out), self.bays, self.silent)
        self.present, self.leads = unpack(f"{B}d", present), unpack(f"{B}d", leads)
        return [self.bays[k * hub.LETTERS:(k + 1) * hub.LETTERS].rstrip(b"\0").decode() for k in range(B)]


def test_the_doorman_and_the_ring_agree():
    assert B == hub_room.MOST and hub.REACH < hub_room.DOOR_AT - 0.24


def test_every_service_has_a_bay_and_the_hub_has_none():
    ring = Ring()
    assert ring.hears("signal", "nexus", "holodeck")[:3] == ["holodeck", "signal", ""]
    assert ring.present[:3] == (1, 1, 0) and ring.leads[:3] == (19120, 0, 0)


def test_a_bay_is_kept_until_its_door_is_in_the_wall():
    ring = Ring()
    ring.hears("holodeck", "signal")
    ring.out[:2] = 1.0, 1.0
    for _ in range(5):
        assert ring.hears("signal")[0] == "holodeck" and ring.present[0] == 1        # it may only have been late
    ring.hears("signal"), ring.hears("signal")
    assert ring.present[:2] == (0, 1)
    assert ring.hears("signal", "house")[:3] == ["holodeck", "signal", "house"]
    ring.out[0] = 0.0
    assert ring.hears("signal", "house", "coop")[:3] == ["coop", "signal", "house"] and ring.present[:3] == (1, 1, 1)


def test_nothing_is_forgotten_between_two_rounds():
    ring = Ring()
    ring.hears("holodeck")
    assert ring.hears(came=0.0)[0] == "holodeck" and ring.present[0] == 1


def test_more_services_than_bays():
    ring = Ring()
    assert ring.hears(*(f"service {k:02}" for k in range(15))) == [f"service {k:02}" for k in range(B)]


HOME = pack("6d", 10.0, 1.6, -4.0, 0.5, 0.0, 1.6)


def _at(ahead, aside, a, rested=9.0, clear=1.0, port=19120.0, came=1.0):
    turns, doors, ports = [0.0] * B, [0.0] * B, [0.0] * B
    turns[3], doors[3], ports[3] = a, clear, port
    x, z = 10.0 + ahead * np.sin(a) + aside * np.cos(a), -4.0 + ahead * np.cos(a) - aside * np.sin(a)
    return hub.through(pack("10d", x, 1.6, z, *(0.0,) * 7), came, *(pack(f"{B}d", *v) for v in (turns, doors, ports)), 0.1, HOME, rested)


def test_one_goes_through_a_door_and_not_past_it():
    for a in (0.0, 1.0, 2.5, -2.0):
        due, service, back, home, rested = _at(4.2, 0.1, a)
        assert due == 1 and bytes(int(v) for v in unpack("4d", service)) == (19120).to_bytes(4, "little") and rested == 0 and home == HOME
        assert unpack("<Ii", back[:8]) == (2, -1) and unpack("6d", back[16:64]) == unpack("6d", HOME)
        for no in (_at(3.9, 0.1, a), _at(4.2, 0.6, a), _at(-4.2, 0.1, a), _at(4.2, 0.1, a, clear=0.0), _at(4.2, 0.1, a, port=0.0), _at(4.2, 0.1, a, rested=1.0), _at(4.2, 0.1, a, came=0.0)):
            assert no[0] == 0


def test_home_is_where_somebody_first_stood():
    nobody = [pack(f"{B}d", *(0.0,) * B)] * 3
    *_, home, _ = hub.through(pack("10d", 1, 1.62, 3, 0.7, 0.1, 0, 0, 0.02, 0, 0), 1.0, *nobody, 0.1, bytes(48), 0.0)
    assert np.allclose(unpack("6d", home), (1, 1.62, 3, 0.7, 0.1, 1.6))
