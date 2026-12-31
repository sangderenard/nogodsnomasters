"""Electrofluid evaluation of the exact nets produced by the Front Panel Maker."""

from copy import deepcopy
from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType

from pcb_sim.pcb_sim import Diode, PCB, R, VSource
from panel_button import ButtonSpec
from panel_lighting import LEDLamp, powered_display_brightness
from rotary_selector import contacts


@dataclass(frozen=True)
class PinDrive:
    """A source and impedance between two physical connector contacts."""

    volts: float
    resistance: float
    return_pin: tuple[str, str]

    def __post_init__(self):
        if not isfinite(self.volts) or not isfinite(self.resistance) or self.resistance <= 0.:
            raise ValueError("A panel drive needs finite volts and positive source impedance")


@dataclass(frozen=True)
class LampReading:
    current_a: float
    power_w: float
    relative_brightness: float


class FrontPanelCircuit:
    """Resolve physical state changes, then expose a read-only pin snapshot."""

    def __init__(self, design, *, winding_ohms=None):
        if design.get("schema") != "machine-sim.front-panel-circuit.v1":
            raise ValueError("Expected a Front Panel Maker circuit design")
        self._design = deepcopy(design)
        self._parts = {part["ref"]: part for part in self._design["parts"]}
        self._pins = {(ref, pad) for ref, part in self._parts.items() for pad in part["pads"]}
        self._ports = {pin for pin in self._pins if self._parts[pin[0]]["kind"] in ("header", "bnc", "rca")}
        self._rotating = {ref for ref, part in self._parts.items() if part["kind"] in ("pot", "fader", "selector")}
        self._buttons = {ref: ButtonSpec(**part["button"]) for ref, part in self._parts.items() if "button" in part}
        self._lamps = {ref: LEDLamp(**part["lamp"]) for ref, part in self._parts.items() if "lamp" in part}
        self._resistors = {ref: part["resistance_ohms"] for ref, part in self._parts.items()
                           if "resistance_ohms" in part}
        self._motors = self._rotating | {ref for ref, spec in self._buttons.items() if spec.actuator == "solenoid"}
        unsupported = sorted({part["kind"] for part in self._parts.values()}
                             - {"pot", "fader", "selector", "button", "led", "resistor", "header", "bnc", "rca"})
        if any(part["kind"] == "button" and ref not in self._buttons for ref, part in self._parts.items()):
            unsupported.append("button without a mechanism declaration")
        if any(part["kind"] == "led" and ref not in self._lamps for ref, part in self._parts.items()):
            unsupported.append("LED without an electrical rating")
        if any(part["kind"] == "resistor" and ref not in self._resistors for ref, part in self._parts.items()):
            unsupported.append("resistor without a declared resistance")
        if unsupported:
            raise ValueError(f"No panel circuit model for {', '.join(unsupported)}")
        self._winding_ohms = dict(winding_ohms or {})
        if self._winding_ohms.keys() - self._motors or any(
            not isfinite(value) or value <= 0. for value in self._winding_ohms.values()
        ):
            raise ValueError("Winding resistance must be declared for a fitted motor")
        without_model = self._motors - self._winding_ohms.keys()
        undriven_nets = {name for name, members in design["nets"].items() if any(
            ref in without_model and pad in ("M+", "M-", "S+", "S-") for ref, pad in members
        )}
        self._unmodeled_ports = {tuple(pin) for name in undriven_nets for pin in design["nets"][name]} & self._ports
        self._last_inputs = None
        self.pins = MappingProxyType({})
        self.currents = MappingProxyType({})
        self.source_watts = MappingProxyType({})
        self.lamps = MappingProxyType({})
        self.solve_count = 0

    def display_brightness(self, lamp_ref, commanded=1.):
        """Read a logical display's brightness from its resolved lamp power."""
        lamp = self._lamps[lamp_ref]
        reading = self.lamps[lamp_ref]
        watts = reading.power_w if reading.current_a > 0. else 0.
        return powered_display_brightness(watts, lamp.forward_v * lamp.rated_a, commanded)

    def resolve(self, *, drives, positions, button_contacts=None, open_pins=(), back_emf=None):
        """Solve a new terminal/physical state. Reading returned pins never solves."""
        drives, positions = dict(drives), dict(positions)
        button_contacts = dict(button_contacts or {})
        open_pins = frozenset(open_pins)
        back_emf = dict(back_emf or {})
        if (drives.keys() - self._ports or open_pins - self._pins or
                any(drive.return_pin not in self._ports or drive.return_pin == pin for pin, drive in drives.items())):
            raise ValueError("Panel drives must enter fitted connectors and opens must name fitted pins")
        if self._unmodeled_ports & (drives.keys() | {drive.return_pin for drive in drives.values()}):
            raise ValueError("Declare the fitted actuator's winding model before driving its pins")
        if positions.keys() != self._rotating or any(not 0. <= value <= 1. for value in positions.values()):
            raise ValueError("Supply the physical travel of every panel pot, fader and selector")
        if button_contacts.keys() != self._buttons.keys() or any(type(closed) is not bool for closed in button_contacts.values()):
            raise ValueError("Supply the mechanical contact state of every fitted button")
        if back_emf.keys() - (self._rotating & self._winding_ohms.keys()) or any(
            not isfinite(value) for value in back_emf.values()
        ):
            raise ValueError("Motor back EMF requires a fitted motor with declared winding resistance")
        selector_contacts = {ref: contacts(positions[ref], self._parts[ref]["throws"])
                             for ref in self._rotating if self._parts[ref]["kind"] == "selector"}
        tracks = {ref: position for ref, position in positions.items() if ref not in selector_contacts}
        inputs = (drives, tracks, selector_contacts, button_contacts, open_pins, back_emf)
        if inputs == self._last_inputs:
            return self.pins

        board = PCB()
        board.ground()
        terminals = {pin: board.net(f"pad:{pin[0]}.{pin[1]}") for pin in sorted(self._pins)}
        for name, members in self._design["nets"].items():
            net = board.net(name)
            for member in members:
                pin = tuple(member)
                if pin not in open_pins:
                    board.trace(terminals[pin], net)

        meters = {}
        for ref in sorted(self._rotating):
            part = self._parts[ref]
            terminal = {pin: terminals[ref, pin] for pin in part["pads"]}
            if ref in selector_contacts:
                contact = selector_contacts[ref]
                if contact is not None:
                    throw, resistance = contact
                    R(board, terminal["C"], terminal[f"T{throw + 1}"], resistance, name=f"{ref}.contact")
            else:
                ohms = part["track_ohms"]
                lower = positions[ref] * ohms
                for first, second, resistance, name in (("1", "2", lower, "lower"),
                                                         ("2", "3", ohms - lower, "upper")):
                    if resistance:
                        R(board, terminal[first], terminal[second], resistance, name=f"{ref}.{name}")
                    else:
                        board.trace(terminal[first], terminal[second])
        for ref, closed in button_contacts.items():
            board.trace(terminals[ref, "1"], terminals[ref, "2"])
            board.trace(terminals[ref, "3"], terminals[ref, "4"])
            spec = self._buttons[ref]
            if spec.actuator == "logic":
                R(board, terminals[ref, "D+"], terminals[ref, "D-"], spec.logic_input_ohms, name=f"{ref}.input")
            if closed:
                R(board, terminals[ref, "1"], terminals[ref, "3"], spec.contact_ohms, name=ref)

        for ref, resistance in self._resistors.items():
            R(board, terminals[ref, "1"], terminals[ref, "2"], resistance, name=ref)
        diodes = {ref: Diode(board, terminals[ref, "A"], terminals[ref, "K"],
                             Is=lamp.saturation_a, n=lamp.ideality, name=f"{ref}.led")
                  for ref, lamp in self._lamps.items()}

        for ref, resistance in self._winding_ohms.items():
            p, n = ("M+", "M-") if ref in self._rotating else ("S+", "S-")
            positive, negative = terminals[ref, p], terminals[ref, n]
            internal = board.net(f"{ref}.winding") if ref in self._rotating else negative
            if internal is not negative:
                VSource(board, internal, negative, Vdc=back_emf.get(ref, 0.), name=f"{ref}.emf")
            R(board, positive, internal, resistance, name=f"{ref}.winding")
            meters[ref] = (positive, internal, resistance)

        for pin, drive in drives.items():
            if pin in open_pins or drive.return_pin in open_pins:
                continue
            feed = board.net(f"source:{pin[0]}.{pin[1]}")
            VSource(board, feed, terminals[drive.return_pin], Vdc=drive.volts)
            R(board, feed, terminals[pin], drive.resistance)

        simulator = board.build_sim(120.)
        result = simulator.step(newton_max=100 if diodes else 12)
        voltages = {pin: simulator.node_voltage(result, net) for pin, net in terminals.items()}
        currents = {ref: (simulator.node_voltage(result, positive) - simulator.node_voltage(result, negative)) / ohms
                    for ref, (positive, negative, ohms) in meters.items()}
        lamps = {}
        for ref, diode in diodes.items():
            volts = voltages[ref, "A"] - voltages[ref, "K"]
            current = diode.current(volts)
            lamps[ref] = LampReading(current, volts * current, self._lamps[ref].brightness(current))
        if not all(isfinite(value) for value in (*voltages.values(), *currents.values(),
                                                  *(reading.power_w for reading in lamps.values()))):
            raise ValueError("Front-panel circuit did not produce finite pin values")
        self.pins = MappingProxyType(voltages)
        self.currents = MappingProxyType(currents)
        self.lamps = MappingProxyType(lamps)
        self.source_watts = MappingProxyType({pin: (
            drive.volts * (drive.volts - (voltages[pin] - voltages[drive.return_pin])) / drive.resistance
            if pin not in open_pins and drive.return_pin not in open_pins else 0.0
        ) for pin, drive in drives.items()})
        self._last_inputs = inputs
        self.solve_count += 1
        return self.pins
