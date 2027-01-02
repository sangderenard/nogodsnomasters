import numpy as np
import pytest

from drone_drive_card import converter_card, measure_converter
from drone_instruments import socket_margins
from drone_loop_card import (ADDRESS_BITS, ADDRESS_PINS, AXES, COMPARE_A, COMPARE_B,
                             MONITOR_LINES, MONITOR_SWITCHES, SELECT_LINES, SECTIONS, pid_card)


@pytest.mark.parametrize("seat", (1, 2))
@pytest.mark.parametrize("rail, voltage", (("VCC", 5.), ("SERVO_6V", 6.), ("COIL_12V", 12.)))
def test_converter_delivers_to_the_zone_plug(rail, voltage, seat):
    job = converter_card(rail, seat)
    assert not job.unrouted
    assert min(socket_margins(job).values()) > 0.
    assert all(ref != "E1" for pads in job.design.nets.values() for ref, _ in pads)
    meter = measure_converter(job, rail, voltage)
    assert meter["volts"] == pytest.approx(voltage)
    assert meter["amps"] == pytest.approx(1.)
    assert meter["pack_a"] > 0.


@pytest.mark.parametrize("seat", (1, 2))
def test_the_bank_address_only_selects_monitor_taps(seat):
    job = pid_card(seat)
    assert not job.unrouted
    assert min(socket_margins(job).values()) > 0.
    pin = {(ref, int(number)): net for net, pads in job.design.nets.items() for ref, number in pads}
    assert tuple(pin.get(("JADDR", n)) for n in range(1, 13)) == ADDRESS_PINS
    assert tuple(pin["U4", n] for n in COMPARE_A) == SELECT_LINES
    assert tuple(pin["U4", n] for n in COMPARE_B) == ADDRESS_BITS
    assert pin["U4", 3] == "SELECT_ENABLE"
    assert pin["U4", 6] == "BANK_SELECTED"
    for bit, net in enumerate(ADDRESS_BITS):
        assert (pin["JID", 2 * bit + 1], pin["JID", 2 * bit + 2]) == (net, "VCC")
        assert (pin[f"RA{bit + 1}", 1], pin[f"RA{bit + 1}", 2]) == (net, "LOGIC_RETURN")
    for idx, (axis, monitor, (source, sink, enable)) in enumerate(zip(AXES, MONITOR_LINES, MONITOR_SWITCHES), 1):
        drive = f"{axis}_drive_request"
        assert pin[f"U{idx}", 7] == pin["J1", 3 * idx] == pin[f"RM{idx}", 1] == drive
        assert pin[f"RM{idx}", 2] == pin["U5", source] == f"{axis}_monitor_tap"
        assert pin["U5", sink] == monitor
        assert pin["U5", enable] == "BANK_SELECTED"


def test_monitor_load_leaves_the_analog_loops_running():
    from pcb_sim.pcb_sim import C, PCB, R, Switch, VCVS, VSource

    job = pid_card(1)
    circuit = PCB()
    ground = circuit.ground()
    nets = {name: ground if name == "LOGIC_RETURN" else circuit.net(name) for name in job.design.nets}
    contacts = {(ref, int(number)): nets[net] for net, pads in job.design.nets.items() for ref, number in pads}
    VSource(circuit, nets["VCC"], ground, Vdc=5.)
    for part in job.design.components:
        if part.ref not in job.design.component_models:
            continue
        stamp = {"resistor": R, "capacitor": C}[part.kind]
        stamp(circuit, contacts[part.ref, 1], contacts[part.ref, 2],
              job.design.component_models[part.ref]["value_si"], name=part.ref)
    switches = []
    offsets = (.040, .025, -.030)
    for idx, (axis, offset, (source, sink, _)) in enumerate(zip(AXES, offsets, MONITOR_SWITCHES), 1):
        for output, minus, plus in SECTIONS:
            VCVS(circuit, contacts[f"U{idx}", output], ground, contacts[f"U{idx}", plus],
                 contacts[f"U{idx}", minus], A_gain=1e5)
        VSource(circuit, contacts["J1", 3 * idx - 1], ground, Vdc=2.5)
        VSource(circuit, contacts["J1", 3 * idx - 2], ground, Vdc=2.5 + offset)
        R(circuit, contacts["J1", 3 * idx], ground, 1.e6)
        R(circuit, contacts["U5", sink], ground, 1.e6)
        switches.append(Switch(circuit, contacts["U5", source], contacts["U5", sink]))
    sim = circuit.build_sim(480.)
    drive = tuple(contacts["J1", 3 * index] for index in (1, 2, 3))
    monitors = tuple(nets[name] for name in MONITOR_LINES)

    def settle():
        for _ in range(320):
            sample = sim.step()
        return [sim.node_voltage(sample, node) for node in drive], [sim.node_voltage(sample, node) for node in monitors]

    hardwired, open_monitor = settle()
    for switch in switches:
        switch.closed = True
    selected, closed_monitor = settle()
    np.testing.assert_allclose(hardwired, 2.5 + 11. * np.asarray(offsets), atol=.002)
    np.testing.assert_allclose(selected, hardwired, atol=.0001)
    np.testing.assert_allclose(open_monitor, 0., atol=1e-8)
    np.testing.assert_allclose(closed_monitor, selected, rtol=.002)
