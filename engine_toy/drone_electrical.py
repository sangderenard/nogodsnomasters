"""The passive flight-processor daughterboard and the drone's first power motherboard."""
from functools import lru_cache

import numpy as np

import avatar_drone
import board_from_pcb
import board_layout as layout
import pcb
from pcb_sim.pcb_sim import Component, _kcl_stamp_conductance, _kcl_stamp_current, _node_index
from battery_cells import Battery, CellBank
from drone_manifolds import (COIL_DROP_OUT_A, COIL_H, COIL_OHMS, COIL_PULL_IN_A, METER_INDUCTANCE_H,
                             METER_MOTOR, OUTLETS, SOURCES, TRAVEL)
from servo_card import Bank


PACK = Battery("drone-flight-pack", "lfp-32700", 4)
SHUNT_OHMS = .025
MOTOR_BALLAST_OHMS = 4.7
SENSE_TOP_OHMS, SENSE_BOTTOM_OHMS = 33_000., 10_000.
RESERVED_CONTACTS = 8


class FlybackClamp(Component):
    """Piecewise-linear silicon clamp for the driver ICs at actuator currents."""

    def __init__(self, circuit, anode, cathode):
        super().__init__(circuit)
        self.anode = self.lead("A", anode)
        self.cathode = self.lead("K", cathode)

    def stamp_nonlinear(self, matrix, rhs, sample, state, dt):
        anode, cathode = self.anode.net, self.cathode.net
        voltage = state["node_voltage"]
        knee_v, slope_ohm = .76, .85
        if voltage(sample, anode) - voltage(sample, cathode) > knee_v:
            a, b = _node_index(state, anode), _node_index(state, cathode)
            _kcl_stamp_conductance(matrix, a, b, 1. / slope_ohm)
            _kcl_stamp_current(rhs, a, b, knee_v / slope_ohm)


@lru_cache(maxsize=1)
def socket_device():
    """The existing pin allocation. A blank socket provides no controller or flight law."""
    drone = avatar_drone.drone()
    pins = []

    def contact(name, direction, meaning, frame=1):
        pins.append(pcb.Pin(name, direction, pcb.Signal("f64", frame=frame, rate_hz=60., meaning=meaning)))

    for part in drone.parts:
        if thruster := part.attributes.get("thruster_id"):
            for name, direction in (("throttle", "out"), ("flow", "in"), ("load", "in"),
                                    ("vector_x", "out"), ("vector_z", "out"),
                                    ("ignition", "out"), ("fuel_source", "out")):
                contact(f"{thruster}_{name}", direction, name)
    for name, count, direction in (("tank_level", 3, "in"), ("camera_feed", 6, "in"),
                                    ("landing_strut", 3, "out")):
        for index in range(1, count + 1):
            contact(f"{name}_{index}", direction, name)
    for part in drone.parts:
        if part.part_role.startswith("grasper") and isinstance(part.attributes.get("joint"), dict):
            contact(f"servo_{part.identity.rpartition('.')[2]}", "out", "arm_servo")
    for name, direction in (("voltage", "in"), ("current", "in"), ("battery_charge", "in"), ("hose_motor", "out")):
        contact(name, direction, name)
    contact("raw", "out", "raw", frame=3)
    contact("integrated", "out", "integrated", frame=3)
    return pcb.Chip("drone-autopilot", "python", tuple(pins))


@lru_cache(maxsize=1)
def daughterboard():
    """Fabricator socket card, with gold contacts, mating landings and open spare pads."""
    job = board_from_pcb.cpu_contact_card(socket_device(), RESERVED_CONTACTS)
    if job.unrouted:
        raise ValueError(f"Unrouted daughterboard contacts: {job.unrouted}")
    return job


@lru_cache(maxsize=1)
def motherboard():
    """Fabricator layout for battery telemetry and the manifold's three coils and ten motors."""
    parts, nets = [], {}
    component_models = {}

    def fit(ref, footprint, value, at, pin_nets, *, kind="header", value_si=None):
        parts.append(layout.Component(ref, footprint, value, at, kind=kind))
        for number, net in pin_nets.items():
            nets.setdefault(net, []).append((ref, str(number)))
        if value_si is not None:
            component_models[ref] = {"value_si": value_si}

    fit("J1", layout.idc(2), "4S PACK", (16., 7.), {1: "PACK_IN", 2: "GND"})
    fit("RS", layout.axial(), "25mR", (32., 7.), {1: "PACK_IN", 2: "ACT_BUS"},
        kind="resistor", value_si=SHUNT_OHMS)
    fit("R1", layout.axial(), "33K", (53., 7.), {1: "ACT_BUS", 2: "BUS_SENSE"},
        kind="resistor", value_si=SENSE_TOP_OHMS)
    fit("R2", layout.axial(), "10K", (68., 7.), {1: "BUS_SENSE", 2: "GND"},
        kind="resistor", value_si=SENSE_BOTTOM_OHMS)
    fit("J2", layout.idc(6), "BENCH LOGIC / TELEMETRY", (91., 7.),
        {1: "GND", 2: "LOGIC_5V", 3: "BUS_SENSE", 4: "PACK_IN", 5: "ACT_BUS"})

    for index in range(OUTLETS // 2):
        x = 14. + 20. * index
        names = [f"M{2 * index + motor + 1}{terminal}" for motor in range(2) for terminal in ("+", "-")]
        ref = f"U{index + 1}"
        fit(ref, layout.dip(16), "L293D", (x, 38.), {
            1: "LOGIC_5V", 2: names[0] + "_CMD", 3: names[0], 4: "GND", 5: "GND",
            6: names[1] + "_DRIVE", 7: names[1] + "_CMD", 8: "ACT_BUS", 9: "LOGIC_5V",
            10: names[2] + "_CMD", 11: names[2], 12: "GND", 13: "GND",
            14: names[3] + "_DRIVE", 15: names[3] + "_CMD", 16: "LOGIC_5V",
        }, kind="ic")
        fit(f"JC{index + 1}", layout.idc(6), "BRIDGE COMMAND", (x, 20.),
            {**{pin: name + "_CMD" for pin, name in enumerate(names, 1)}, 5: "GND"})
        fit(f"JM{index + 1}", layout.idc(4), "MOTOR PAIRS", (x, 58.), dict(enumerate(names, 1)))
        for channel, terminal in enumerate((names[1], names[3]), 1):
            fit(f"RB{2 * index + channel}", layout.axial(), "4R7 2W", (x, 45. + 5. * channel),
                {1: terminal + "_DRIVE", 2: terminal}, kind="resistor", value_si=MOTOR_BALLAST_OHMS)
    solenoids = {index: f"S{index}_CMD" for index in range(1, SOURCES + 1)}
    returns = {index: f"S{index}_RET" for index in range(1, SOURCES + 1)}
    fit("U6", layout.dip(16), "ULN2003A", (115., 38.),
        {**solenoids, **{17 - index: net for index, net in returns.items()}, 8: "GND", 9: "ACT_BUS"}, kind="ic")
    fit("JC6", layout.idc(4), "SOURCE SOLENOID COMMAND", (115., 20.), {**solenoids, 4: "GND"})
    feed = [net for index in range(1, SOURCES + 1) for net in ("ACT_BUS", returns[index])]
    fit("JS", layout.idc(6), "SOURCE SOLENOID HARNESS", (115., 58.), dict(enumerate(feed, 1)))
    fit("C1", layout.radial(), "100uF 25V", (113., 8.), {1: "ACT_BUS", 2: "GND"},
        kind="capacitor", value_si=100e-6)
    fit("C2", layout.disc(), "100nF", (117., 13.), {1: "LOGIC_5V", 2: "GND"},
        kind="capacitor", value_si=100e-9)
    design = layout.Design("drone-motherboard", 130., 67., parts, nets,
                           title="DRONE ELECTRICAL", component_models=component_models)
    job = layout.route(design, passes=6)
    if job.unrouted:
        raise ValueError(f"Unrouted motherboard contacts: {job.unrouted}")
    return job


class MotherboardBench:
    """Drive the fitted manifold from the routed pads and the same battery bus sensed by telemetry."""

    def __init__(self, job, *, hz=480, soc=.8):
        from pcb_sim.pcb_sim import C, L, PCB, R, Switch, VSource

        if job.unrouted or not np.isfinite(hz) or hz <= 0.:
            raise ValueError("Use a routed motherboard and a positive electrical sample rate")
        self.dt = 1. / hz
        self.cells = CellBank()
        self.cells.add(PACK.name, PACK, soc=soc)
        self.mechanics = Bank(OUTLETS, METER_MOTOR)
        self.isolated = np.ones(SOURCES, dtype=bool)
        circuit = PCB()
        ground = circuit.ground()
        self.nets = nets = {name: ground if name == "GND" else circuit.net(name) for name in job.design.nets}
        contact = {tuple(pad): nets[net] for net, pads in job.design.nets.items() for pad in pads}
        for ref, kind in (("RS", R), ("R1", R), ("R2", R), ("C1", C), ("C2", C)):
            kind(circuit, contact[ref, "1"], contact[ref, "2"],
                 job.design.component_models[ref]["value_si"], name=ref)
        pack = circuit.net("sealed-pack")
        self.battery = VSource(circuit, pack, ground, name="battery OCV")
        R(circuit, pack, contact["J1", "1"], PACK.r_ohm, name="cell string resistance")
        self.logic = VSource(circuit, contact["J2", "2"], ground, name="5V logic feed")

        self.motors = []
        for index in range(OUTLETS):
            ref = f"U{index // 2 + 1}"
            ac, bc = ((3, 6), (11, 14))[index % 2]
            header = f"JM{index // 2 + 1}"
            first = 1 + 2 * (index % 2)
            landing_a, landing_b = (contact[header, str(pin)] for pin in (first, first + 1))
            ballast = f"RB{index + 1}"
            bridge_b = contact[ref, str(bc)]
            if (landing_a, bridge_b, landing_b) != (contact[ref, str(ac)], contact[ballast, "1"], contact[ballast, "2"]):
                raise ValueError(f"{header} is wired to the wrong bridge outputs")
            R(circuit, bridge_b, landing_b, job.design.component_models[ballast]["value_si"], name=ballast)
            bridges = []
            for output, port in enumerate((landing_a, bridge_b), 1):
                sides = []
                for label, rail in (("high", contact[ref, "8"]), ("low", ground)):
                    finger = circuit.net(f"motor-{index + 1}:{output}:{label}")
                    R(circuit, rail, finger, 3.)
                    sides.append(Switch(circuit, finger, port))
                FlybackClamp(circuit, port, contact[ref, "8"])
                FlybackClamp(circuit, ground, port)
                bridges.append(sides)
            winding, induced = (circuit.net(f"motor-{index + 1}:{end}") for end in ("winding", "induced"))
            R(circuit, landing_a, winding, METER_MOTOR.r_ohm)
            L(circuit, winding, induced, METER_INDUCTANCE_H)
            emf = VSource(circuit, induced, landing_b)
            self.motors.append((bridges, emf, landing_a, winding))
        self.coils = []
        for index in range(1, SOURCES + 1):
            supply, collector = (contact["JS", str(pin)] for pin in (2 * index - 1, 2 * index))
            if (supply, collector) != (contact["U6", "9"], contact["U6", str(17 - index)]):
                raise ValueError(f"JS solenoid {index} is wired to the wrong driver")
            winding, finger = (circuit.net(f"solenoid-{index}:{end}") for end in ("winding", "emitter"))
            R(circuit, supply, winding, COIL_OHMS)
            L(circuit, winding, collector, COIL_H)
            R(circuit, finger, contact["U6", "8"], 3.)
            FlybackClamp(circuit, collector, supply)
            self.coils.append((Switch(circuit, collector, finger), supply, winding))
        self.sim = circuit.build_sim(hz)
        self.shunt_ohms = job.design.component_models["RS"]["value_si"]

    def step(self, motor_polarity, source_switches, *, logic_power=True, battery_connected=True):
        """Tick one electrical sample. Commands are physical bridge inputs supplied by the caller."""
        motors, sources = np.asarray(motor_polarity), np.asarray(source_switches)
        if (motors.shape != (OUTLETS,) or not np.isin(motors, (-1, 0, 1)).all()
                or sources.shape != (SOURCES,) or sources.dtype != bool):
            raise ValueError("Supply ten bridge polarities and three independent solenoid switches")
        self.battery.Vdc = self.cells.open_circuit(PACK.name) if battery_connected else 0.
        self.logic.Vdc = 5. if logic_power else 0.
        for (bridge, emf, _, _), command, speed in zip(self.motors, motors, self.mechanics.omega, strict=True):
            for (high, low), forward in zip(bridge, (command == 1, command == -1), strict=True):
                high.closed = bool(logic_power and forward)
                low.closed = bool(logic_power and not forward)
            emf.Vdc = METER_MOTOR.k * speed
        for (switch, _, _), enabled in zip(self.coils, sources, strict=True):
            switch.closed = bool(logic_power and enabled)
        solved = self.sim.step()
        voltage = lambda net: self.sim.node_voltage(solved, net)  # noqa: E731
        motor_a = np.array([(voltage(a) - voltage(w)) / METER_MOTOR.r_ohm for _, _, a, w in self.motors])
        coil_a = np.array([(voltage(a) - voltage(w)) / COIL_OHMS for _, a, w in self.coils])
        self.isolated = coil_a < np.where(self.isolated, COIL_PULL_IN_A, COIL_DROP_OUT_A)
        self.mechanics.move(self.dt, motor_a, 0.)
        bus_v = voltage(self.nets["ACT_BUS"])
        current_a = (voltage(self.nets["PACK_IN"]) - bus_v) / self.shunt_ohms
        if battery_connected:
            self.cells.step({PACK.name: current_a}, self.dt)
        return {"bus_v": bus_v, "sense_v": voltage(self.nets["BUS_SENSE"]), "current_a": current_a,
                "motor_a": motor_a, "coil_a": coil_a, "isolated": self.isolated.copy(),
                "opening": self.mechanics.theta / TRAVEL}
