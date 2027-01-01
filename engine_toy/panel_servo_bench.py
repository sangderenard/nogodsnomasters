"""A fabricated motor-pot channel with a two-pole slew/circuit selector."""
from __future__ import annotations

from math import isfinite

import numpy as np
from pcb_sim.pcb_sim import C, PCB, R, Switch, VCVS, VSource

import board_layout as layout
from connector_bin import _box, _lathe
import front_panel
from light_table_parts import _contact, _machine, _port
from servo_card import Bank, C_FB, R_IN, RAIL, VREF
from servo_chip import SERVO_RATE


# ST L272M, minidip pins in the manufacturer's datasheet. Matched networks set the
# gain to 2.2 so the full reference swing stays inside the split supply.
FEEDBACK_OHMS = 22_000.
OPEN_LOOP_GAIN = 10. ** (70. / 20.)
CONTACT_OHMS = .01
# C&K 7201, solder-lug selector: 2/5 are common, 3/6 select CIRCUIT.
TOGGLE = ((2, 3), (5, 6))
TOGGLE_PINS = {2: "AMP_OUT", 3: "MOTOR", 5: "VREF", 6: "MODE"}
PANEL_SIGNALS = {"VREF": "VREF", "GND": "GND", "W_knob": "WIPER",
                 "M+_knob": "MOTOR", "M-_knob": "GND", "SIG_monitor": "WIPER"}


def mode_toggle(circuit=False):
    """Panel-mounted 7201 and the four solder lugs used by the driver loom."""
    name = "servo-test-mode"
    switch = _machine(name, "Slew / Circuit", "Maintained two-pole servo diagnostic switch.")
    up = np.array((0., 1., 0.))
    body = _box(f"{name}.body", (0., 0., -.007), (.0064, .0064, .0045), np.eye(3),
                "black-nylon", role="toggle-switch-body", part_number="7201SYZQE")
    bushing = _lathe(f"{name}.bushing", (0., 0., -.003), (0., 0., 1.),
                     [(0., .003175), (.007, .003175)], "nickel-plate", role="threaded-bushing")
    angle = np.radians(22. if circuit else -22.)
    direction = np.array((0., np.sin(angle), np.cos(angle)))
    lever = _lathe(f"{name}.lever", (0., 0., .004), direction, [(0., .0016), (.010668, .0016)],
                   "nickel-plate", role="control-lever", control_role="switch",
                   control_positions=["Slew", "Circuit"], control_position=float(circuit),
                   panel_mount={"diameter_m": .00635}, switch_poles=[list(pole) for pole in TOGGLE])
    switch.parts.extend((body, bushing, lever))
    for part in (bushing, lever):
        switch.lines.append(_contact(f"{part.identity}_seat", body.identity, part.identity))
    for pin, signal in TOGGLE_PINS.items():
        loc = np.array((-.0024 if pin < 4 else .0024, 0., -.012)) + (0. if pin in (2, 5) else .003) * up
        lug = _lathe(f"{name}.lug_{pin}", loc, (0., 0., -1.),
                     [(0., .0008), (.004, .0008)], "tinned-copper", role="solder-lug")
        _port(lug, f"terminal-{pin}", "electrical-contact", loc + (0., 0., -.004),
              (0., 0., -1.), .0008, mating=False, role=signal)
        switch.parts.append(lug)
        switch.lines.append(_contact(f"{lug.identity}_seat", body.identity, lug.identity))
    return switch


def panel_layout():
    """Route a motor pot and its wiper monitor through Front Panel Maker."""
    job, _, _ = front_panel.lay_out("servo-test-panel", [("knob", "pot", 0., 0., {}),
                                                       ("monitor", "bnc", .042, 0., {})],
                                   floor=-.024, ceiling=.024)
    return job


def _ribbon(panel):
    header, = (part for part in panel.design.components if part.kind == "header")
    pins = {pin: (net, PANEL_SIGNALS[net]) for net, contacts in panel.design.nets.items()
            for ref, pin in contacts if ref == header.ref}
    return header.footprint, pins


def driver_layout(panel):
    """The split-supply amplifier, feedback parts and off-board toggle header."""
    parts = []
    nets = {}
    values = {}

    def fit(ref, footprint, kind, value, at, pins):
        parts.append(layout.Component(ref, footprint, str(value), at, kind=kind))
        if kind in {"resistor", "capacitor"}:
            values[ref] = {"value_si": value}
        for pin, net in pins.items():
            nets.setdefault(net, []).append((ref, str(pin)))

    fit("U1", layout.dip(8), "ic", "L272M", (35., 25.),
        {1: "AMP_OUT", 2: "VPLUS", 3: "PARK", 4: "VMINUS",
         5: "PARK", 6: "GND", 7: "PLUS", 8: "MINUS"})
    fit("J1", layout.idc(6), "header", "POWER / TARGET", (17., 6.),
        {1: "VPLUS", 2: "GND", 3: "VMINUS", 4: "VREF", 5: "TARGET", 6: "MODE"})
    ribbon, ribbon_pins = _ribbon(panel)
    fit("J2", ribbon, "header", "FRONT PANEL", (19., 42.),
        {pin: driver_net for pin, (_, driver_net) in ribbon_pins.items()})
    fit("J3", layout.idc(4), "header", "7201 TOGGLE LUGS 2 3 5 6", (52., 6.),
        dict(enumerate(TOGGLE_PINS.values(), 1)))
    for ref, at, value, a, b in (
        ("R1", (13., 14.), R_IN, "TARGET", "PLUS"),
        ("R2", (13., 22.), FEEDBACK_OHMS, "PLUS", "GND"),
        ("R3", (13., 32.), R_IN, "WIPER", "MINUS"),
        ("R4", (51., 24.), FEEDBACK_OHMS, "AMP_OUT", "MINUS"),
        ("R5", (51., 15.), R_IN, "MODE", "GND"),
    ):
        fit(ref, layout.axial(), "resistor", value, at, {1: a, 2: b})
    for ref, at, value, a, b in (
        ("C1", (23., 16.), C_FB, "PLUS", "GND"),
        ("C2", (50., 32.), C_FB, "AMP_OUT", "MINUS"),
        ("C3", (33., 15.), .1e-6, "VPLUS", "GND"),
        ("C4", (33., 35.), .1e-6, "VMINUS", "GND"),
    ):
        fit(ref, layout.disc(), "capacitor", value, at, {1: a, 2: b})
    design = layout.Design("front-panel-servo-driver", 70., 50., parts, nets,
                           title="FRONT PANEL SERVO", component_models=values)
    job = layout.route(design, passes=8)
    job.panel_circuit = front_panel.circuit_design(design)
    return job


class PanelServoBench:
    """Drive the fitted motor pot through both workpieces and the selector contacts."""

    def __init__(self, panel, driver, *, hz=480):
        if panel.unrouted or driver.unrouted or not isfinite(hz) or hz < 240:
            raise ValueError("Use routed boards and a bench clock of at least 240 Hz")
        self.dt = 1. / hz
        self.motor = Bank(1)
        self.motor.enabled[:] = self.motor.hold[:] = True
        pcb = PCB()
        ground = pcb.ground()
        self.nets = {name: pcb.net(name) for name in driver.design.nets}
        copper = self.nets
        parts = {part.ref: part for part in driver.design.components}
        pads = {tuple(pin): copper[name] for name, pins in driver.design.nets.items() for pin in pins}
        for ref, part in parts.items():
            if part.kind in {"capacitor", "resistor"}:
                component = C if part.kind == "capacitor" else R
                component(pcb, pads[ref, "1"], pads[ref, "2"],
                          driver.design.component_models[ref]["value_si"], name=ref)
        positive = VSource(pcb, copper["VPLUS"], ground, Vdc=RAIL, name="positive-rail")
        negative = VSource(pcb, copper["VMINUS"], ground, Vdc=-RAIL, name="negative-rail")
        VSource(pcb, copper["VREF"], ground, Vdc=VREF, name="pot-reference")
        self.target = VSource(pcb, copper["TARGET"], ground, name="target-dac")
        VCVS(pcb, pads["U1", "1"], ground, pads["U1", "7"], pads["U1", "8"],
             OPEN_LOOP_GAIN, name="U1A")
        VCVS(pcb, pads["U1", "3"], ground, pads["U1", "6"], pads["U1", "5"],
             OPEN_LOOP_GAIN, name="U1B")
        # The bench runs the linear amplifier inside its split-rail headroom.
        self.rails = positive, negative

        self.switches = []
        for a, b in TOGGLE:
            common = pcb.net(f"SW1.{a}")
            switch = Switch(pcb, copper[TOGGLE_PINS[a]], common, name=f"SW1.{a}-{b}")
            R(pcb, common, copper[TOGGLE_PINS[b]], CONTACT_OHMS, name=f"SW1.{b}-contact")
            self.switches.append(switch)

        panel_nets = {name: pcb.net(f"panel:{name}") for name in panel.design.nets}
        panel_pads = {tuple(pin): panel_nets[name] for name, pins in panel.design.nets.items() for pin in pins}
        _, ribbon = _ribbon(panel)
        for pin, (panel_net, driver_net) in ribbon.items():
            if pads["J2", pin] is not copper[driver_net]:
                raise ValueError(f"Ribbon contact {pin} does not reach {driver_net}")
            pcb.trace(panel_nets[panel_net], copper[driver_net])
        pot, = (part for part in panel.panel_circuit["parts"] if part["kind"] == "pot")
        ref = pot["ref"]
        self.track_ohms = pot["track_ohms"]
        self.low = R(pcb, panel_pads[ref, "2"], panel_pads[ref, "1"], 1., name=f"{ref}-lower-track")
        self.high = R(pcb, panel_pads[ref, "3"], panel_pads[ref, "2"], self.track_ohms, name=f"{ref}-upper-track")
        self.motor_pair = panel_pads[ref, "M+"], panel_pads[ref, "M-"]
        self.emf_terminal = pcb.net(f"{ref}-motor-emf")
        self.emf = VSource(pcb, self.emf_terminal, self.motor_pair[1], name=f"{ref}-back-emf")
        R(pcb, self.motor_pair[0], self.emf_terminal, self.motor.motor.r_ohm, name=f"{ref}-winding")
        self.sim = pcb.build_sim(hz)

    def throw(self, circuit):
        """Move the two poles of the maintained SLEW / CIRCUIT contact together."""
        if type(circuit) is not bool:
            raise ValueError("Choose one position of the two-pole toggle")
        for contact in self.switches:
            contact.closed = circuit

    def step(self, target):
        """Read the contact and move the same fitted knob in the selected mode."""
        if not isfinite(target) or not 0. <= target <= 1.:
            raise ValueError("Use a target within the knob travel")
        motor = self.motor
        travel_rad = motor.motor.travel_rad
        before = float(motor.theta[0]) / travel_rad
        # Use a finite contact resistance at the wiper even at the track stops.
        self.low.R = max(CONTACT_OHMS, self.track_ohms * before)
        self.high.R = max(CONTACT_OHMS, self.track_ohms * (1. - before))
        self.target.Vdc = VREF * target
        self.emf.Vdc = motor.motor.k * float(motor.omega[0])
        solved = self.sim.step()
        volts = lambda name: self.sim.node_voltage(solved, self.nets[name])  # noqa: E731
        current = (self.sim.node_voltage(solved, self.motor_pair[0]) -
                   self.sim.node_voltage(solved, self.emf_terminal)) / motor.motor.r_ohm
        sensed = volts("WIPER")
        drive = volts("AMP_OUT")
        if not isfinite(drive) or not volts("VMINUS") < drive < volts("VPLUS"):
            raise ValueError("The amplifier left the bench model's linear rail range")
        mode = volts("MODE") > .5 * volts("VREF")
        if mode:
            motor.move(self.dt, np.array([current]), self.target.Vdc - sensed)
        else:
            reach = SERVO_RATE * self.dt
            motor.theta[0] = (before + min(reach, max(-reach, target - before))) * travel_rad
            motor.omega[0] = 0.
        return {"mode": "circuit" if mode else "slew", "position": float(motor.theta[0]) / travel_rad,
                "wiper_v": sensed, "drive_v": drive, "winding_a": current}
