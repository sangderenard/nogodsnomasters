"""Drone fluid hardware for Machine Sim. Drive terminals take voltages, not flight commands."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy.spatial.transform import Rotation

from automation import POT_GEARBOX, POT_MOTOR
from connector_bin import _box, _lathe, _tube, molex
from light_table_parts import _contact, _machine, _port
from linkage import Linkage
from machines import MachineLine
from servo_card import Bank, Motor
from throttle_body import BUTTERFLY_MAX_ANGLE_DEG, ThrottleBarrel


X, Y, Z = FRAME = np.eye(3)
BANKS = 3
OUTLETS = 10
BORE = .0045
PITCH = .024
TRAVEL = np.radians(BUTTERFLY_MAX_ANGLE_DEG)
BARREL = ThrottleBarrel(2000. * BORE, Linkage())
METER_MOTOR = replace(Motor(), travel_rad=TRAVEL)
METER_INDUCTANCE_H = .018
COIL_OHMS = 36.
COIL_H = .055
COIL_PULL_IN_A = .21
COIL_DROP_OUT_A = .12


def _ring(name, mouth, axis, span, bore=BORE):
    wall = bore + .0018
    return _lathe(name, mouth, axis, [(0., bore), (0., wall), (span, wall),
                                     (span, bore), (0., bore)], "aluminium", role="fluid-bore")


def _fit(machine, part, parent=None):
    machine.parts.append(part)
    if parent is not None:
        machine.lines.append(_contact(f"{part.identity}.seat", parent.identity, part.identity))
    return part


def _terminal(part, pin, location):
    _port(part, str(pin), "electrical-contact", location, Z, .00045, mating=False,
          role="electrical-terminal")
    return part.ports[-1]


def _lead(machine, label, first, second, via, material):
    _fit(machine, _tube(label, [first.position, *via, second.position],
                        .0005, material, role="actuator-harness"))
    machine.lines.append(MachineLine(f"{label}.conductor", first.part, second.part, constraint="electrical",
                                     radius=.00032, material="copper", circuit_identity=label,
                                     attributes={"a_port": first.identity, "b_port": second.identity,
                                                 "in_view": False}))


def _connector(machine, parent, origin, channels):
    names = [f"{channel} {sign}" for channel in channels for sign in ("+", "−")]
    parts = molex(f"{machine.identity}.harness_socket", origin, -Z, Y, family="Micro-Fit-3.0",
                  rows=2, cols=len(channels), gender="female", side="board",
                  pinout=[{"label": label} for label in names])
    housing, *contacts = parts
    _fit(machine, housing, parent)
    for part in contacts:
        _fit(machine, part, housing)
    sockets = {int(p.identity.rsplit("_", 1)[1]): p for p in contacts if ".socket_" in p.identity}
    return [_terminal(sockets[pin], pin, sockets[pin].position) for pin in range(1, len(names) + 1)]


def _opening_array(positions, count):
    values = np.asarray(positions, dtype=float)
    if values.shape != (count,) or not np.isfinite(values).all() or np.any((values < 0.) | (values > 1.)):
        raise ValueError(f"Supply {count} independent opening fractions between zero and one")
    return values


def metering_bank(number, positions=None):
    """A ten-outlet gallery with ten separate butterfly shafts and motor pairs."""
    if number not in range(1, BANKS + 1):
        raise ValueError("Bank number must be 1, 2 or 3")
    positions = _opening_array(np.zeros(OUTLETS) if positions is None else positions, OUTLETS)
    name = f"drone-meter-bank-{number}"
    machine = _machine(name, f"Metering bank {number}", "Ten independently driven butterfly valves.")
    x0 = -.5 * (OUTLETS - 1) * PITCH
    span = -2. * x0 + .032
    gallery = _fit(machine, _ring(f"{name}.gallery", (x0 - .016, 0., 0.), X, span, bore=.006))
    _port(gallery, "inlet", "fluid-inlet", gallery.position, -X, .006, role="bank-inlet")
    _fit(machine, _lathe(f"{name}.end_cap", (x0 - .016 + span, 0., 0.), X,
                         [(0., .0078), (.002, .0078), (.002, 0.)], "aluminium"), gallery)
    plug_support = _fit(machine, _box(f"{name}.plug_support", (0., .016, -.008),
                                       (.019, .004, .005), FRAME, "black_anodize"), gallery)
    pins = _connector(machine, plug_support, (0., .022, -.012),
                      [f"M{channel}" for channel in range(1, OUTLETS + 1)])
    for index, position in enumerate(positions):
        x = x0 + index * PITCH
        ctr = np.array((x, 0., .014))
        valve = f"{name}.meter_{index + 1:02}"
        body = _fit(machine, _ring(valve, (x, 0., .003), Z, .025), gallery)
        _port(gallery, f"branch_{index + 1}", "fluid-outlet", (x, 0., .003), Z, BORE,
              mating=False, role="gallery-branch")
        _port(body, "inlet", "fluid-inlet", (x, 0., .003), -Z, BORE,
              mating=False, role="valve-inlet")
        machine.lines.append(MachineLine(f"{valve}.feed", gallery.identity, body.identity,
                                         radius=BORE, material="aluminium", circuit_identity=name,
                                         attributes={"a_port": gallery.ports[-1].identity,
                                                     "b_port": body.ports[-1].identity, "in_view": False}))
        _port(body, "outlet", "fluid-outlet", (x, 0., .028), Z, BORE, role="metered-outlet")
        body.attributes.update(shaft=f"{valve}.shaft",
                               maximum_travel_deg=BUTTERFLY_MAX_ANGLE_DEG)
        normal = Rotation.from_rotvec(Y * (TRAVEL * position)).apply(Z)
        plate = _fit(machine, _lathe(f"{valve}.plate", ctr, normal,
                                     [(-.0003, 0.), (-.0003, BORE - .0001),
                                      (.0003, BORE - .0001), (.0003, 0.)],
                                     "stainless-steel", role="butterfly-plate"))
        plate.attributes["joint"] = {"type": "revolute", "axis": Y.tolist(), "origin_offset": [0., 0., 0.],
                                     "limit_deg": [0., BUTTERFLY_MAX_ANGLE_DEG], "action": f"meter-{index + 1}"}
        shaft = _fit(machine, _lathe(f"{valve}.shaft", ctr - .006 * Y, Y,
                                     [(0., .001), (.016, .001)], "stainless-steel"), plate)
        machine.lines.append(MachineLine(f"{valve}.bearing", body.identity, shaft.identity,
                                         constraint="pinned-clevis", radius=.001,
                                         circuit_identity="valve-shaft", attributes={"in_view": False}))
        gear = _fit(machine, _box(f"{valve}.gearbox", ctr + .012 * Y,
                                  (POT_GEARBOX[0], POT_GEARBOX[2], POT_GEARBOX[1]), FRAME,
                                  "black_matte_paint", role="servo-gearbox"), body)
        motor = _fit(machine, _lathe(f"{valve}.motor", ctr + .016 * Y, Y,
                                    [(0., POT_MOTOR[0]), (POT_MOTOR[1], POT_MOTOR[0])],
                                    "stainless-steel", role="servo-motor",
                                    winding_ohm=METER_MOTOR.r_ohm, inductance_h=METER_INDUCTANCE_H,
                                    back_emf_v_s_rad=METER_MOTOR.k), gear)
        for side, color in enumerate(("cable-band-blue", "black-nylon")):
            lug = _terminal(motor, side + 1, ctr + .036 * Y + (.0018 * (2 * side - 1)) * X)
            socket = pins[2 * index + side]
            _lead(machine, f"{motor.identity}.lead_{side + 1}", lug, socket,
                  [(lug.position[0], .039, -.003), (socket.position[0], .037, -.007)], color)
    return machine


def isolation_manifold(open_channels=(False, False, False)):
    """Three isolated galleries and three spring-return, normally closed cartridges."""
    if len(open_channels) != BANKS or any(type(state) is not bool for state in open_channels):
        raise ValueError("Supply one open or closed position per isolation cartridge")
    name = "drone-solenoid-manifold"
    machine = _machine(name, "Solenoid isolation manifold", "Three separate normally closed circuits.")
    mount = _fit(machine, _box(f"{name}.carrier", (0., -.009, 0.), (.047, .002, .014), FRAME,
                                "black_anodize", role="manifold-carrier"))
    pins = _connector(machine, mount, (0., .012, -.021), ["S1", "S2", "S3"])
    for index, opened in enumerate(open_channels):
        x = (index - 1) * .029
        valve = f"{name}.isolation_{index + 1}"
        body = _fit(machine, _ring(valve, (x, 0., -.016), Z, .033), mount)
        body.attributes.update(normally_closed=True, poppet=f"{valve}.poppet",
                               coil=f"{valve}.coil", open=opened)
        _port(body, "inlet", "fluid-inlet", (x, 0., -.016), -Z, BORE, role="source-inlet")
        _port(body, "outlet", "fluid-outlet", (x, 0., .017), Z, BORE, role="bank-feed")
        _fit(machine, _lathe(f"{valve}.poppet", (x, .003 if opened else 0., 0.), Y,
                            [(-.002, 0.), (-.002, .004), (0., .002), (.012, .002)],
                            "stainless-steel", role="solenoid-poppet", normally_closed=True), body)
        coil = _fit(machine, _lathe(f"{valve}.coil", (x, .006, 0.), Y,
                                    [(0., .0025), (0., .008), (.015, .008), (.015, .0025), (0., .0025)],
                                    "black-nylon", role="solenoid-coil",
                                    winding_ohm=COIL_OHMS, inductance_h=COIL_H), body)
        phase = np.linspace(0., 12. * np.pi, 73)
        spring = np.column_stack((x + .0015 * np.cos(phase), np.linspace(.014 + .003 * opened, .021, len(phase)),
                                  .0015 * np.sin(phase)))
        _fit(machine, _tube(f"{valve}.spring", spring, .0002, "stainless-steel",
                            role="normally-closed-return-spring"), body)
        diode = _fit(machine, _lathe(f"{valve}.flyback", (x - .0025, .023, .006), X,
                                     [(0., .0013), (.005, .0013)], "black-nylon", role="flyback-diode"), coil)
        _fit(machine, _lathe(f"{diode.identity}.cathode_band", (x - .002, .023, .006), X,
                             [(0., .00131), (.00065, .00131)], "white-enamel"), diode)
        for side, color in enumerate(("cable-band-blue", "black-nylon")):
            lug = _terminal(coil, side + 1, (x + .002 * (2 * side - 1), .021, 0.))
            socket = pins[2 * index + side]
            _lead(machine, f"{coil.identity}.lead_{side + 1}", lug, socket,
                  [(lug.position[0], .026, -.01), (socket.position[0], .025, -.019)], color)
            end = _terminal(diode, ("cathode", "anode")[side], (x + .0025 * (2 * side - 1), .023, .006))
            _lead(machine, f"{diode.identity}.lead_{side + 1}", lug, end, [], "tinned-copper")
    return machine


def manifold_assembly(positions=None, open_channels=(False, False, False)):
    """Seat the four components on a carrier and plumb each shutoff to its own bank."""
    from house_parts import assembled
    from light_table_scene import Placement, yaw

    choices = np.zeros((BANKS, OUTLETS)) if positions is None else np.asarray(positions)
    if choices.shape != (BANKS, OUTLETS):
        raise ValueError("Supply ten valve positions for each of three banks")
    banks = [Placement(f"B{index + 1}", metering_bank(index + 1, opening), (0., 0., .155 - index * .053))
             for index, opening in enumerate(choices)]
    cutoff = Placement("S", isolation_manifold(open_channels), (-.197, 0., .102), rotation=yaw(np.pi / 2.))
    carrier = _machine("carrier", "Manifold carrier", "Support plate for three metering banks.")
    carrier.parts.append(_box("carrier.plate", (-.05, -.0135, .105), (.190, .0025, .088), FRAME,
                              "black_anodize", role="manifold-carrier"))
    for side in (-1, 1):
        rail = _box(f"carrier.rail_{side}", (side * .09, -.0094, .105), (.008, .0016, .075),
                    FRAME, "black_anodize")
        _fit(carrier, rail, carrier.parts[0])
    group = assembled("drone-manifolds", "Drone manifold assembly",
                      [*banks, cutoff, Placement("carrier", carrier, (0., 0., 0.))])
    graph = group.document
    ports = {(part["placement"], port["port_role"]): port for part in graph["nodes"]
             for port in part.get("ports", ()) if port.get("port_role") == "bank-inlet"}
    feeds = [port for part in graph["nodes"] if part["placement"] == "S" for port in part.get("ports", ())
             if port.get("port_role") == "bank-feed"]
    hoses = _machine("feeds", "Bank feeds", "Three separate gallery supply hoses.")
    for bank, feed in zip(banks, feeds, strict=True):
        inlet = ports[bank.name, "bank-inlet"]
        a, b = np.asarray(feed["position"]), np.asarray(inlet["position"])
        name = f"feed-{bank.name}"
        _fit(hoses, _tube(name, [a, a + .012 * X, b - .012 * X, b],
                          .0052, "black-nylon", role="fluid-hose"))
        hoses.lines.append(MachineLine(f"{name}.channel", feed["part"], inlet["part"], radius=BORE,
                                       material="black-nylon", circuit_identity=f"{bank.name}-supply",
                                       attributes={"a_port": feed["identity"], "b_port": inlet["identity"],
                                                   "in_view": False}))
    harness = hoses.build_graph()
    for key in ("nodes", "edges"):
        graph[key].extend(harness[key])
    return group


class ManifoldBench:
    """Electrofluid winding current advances the shafts. No autopilot or fuel model."""

    def __init__(self, hz=480):
        from pcb_sim.pcb_sim import Diode, L, PCB, R, Switch, VSource

        if not np.isfinite(hz) or hz <= 0.:
            raise ValueError("Use a positive electrical sample rate")
        self.dt = 1. / hz
        self.meters = Bank(BANKS * OUTLETS, METER_MOTOR)
        board = PCB()
        ground = board.ground()
        supply = board.net("solenoid-bus")
        self.supply = VSource(board, supply, ground, Vdc=12., name="coil-supply")
        self.motor_drives = []
        for index in range(BANKS * OUTLETS):
            name = f"M{index + 1}"
            drive, winding, emf = (board.net(f"{name}.{pin}") for pin in ("drive", "winding", "emf"))
            self.motor_drives.append((VSource(board, drive, ground, name=f"{name}.drive"),
                                      VSource(board, emf, ground, name=f"{name}.emf"), drive, winding))
            R(board, drive, winding, METER_MOTOR.r_ohm, name=f"{name}.resistance")
            L(board, winding, emf, METER_INDUCTANCE_H, name=f"{name}.inductance")
        self.coils = []
        self.isolated = np.ones(BANKS, dtype=bool)
        for index in range(BANKS):
            name = f"S{index + 1}"
            switched, winding = (board.net(f"{name}.{pin}") for pin in ("switched", "winding"))
            switch = Switch(board, supply, switched, name=f"{name}.switch")
            R(board, switched, winding, COIL_OHMS, name=f"{name}.resistance")
            L(board, winding, ground, COIL_H, name=f"{name}.inductance")
            Diode(board, ground, switched, name=f"{name}.flyback")
            self.coils.append((switch, switched, winding))
        self.sim = board.build_sim(hz)

    def step(self, motor_drive_v, isolation_enable, bus_v=12.):
        drives = np.asarray(motor_drive_v, dtype=float)
        switches = np.asarray(isolation_enable)
        if (drives.shape != (BANKS, OUTLETS) or not np.isfinite(drives).all()
                or not np.isfinite(bus_v) or bus_v < 0. or np.any(abs(drives) > bus_v)
                or switches.shape != (BANKS,) or switches.dtype != bool):
            raise ValueError("Supply three coil switch states and three banks of ten bounded winding voltages")
        self.supply.Vdc = bus_v
        for (source, emf, _, _), voltage, speed in zip(self.motor_drives, drives.flat, self.meters.omega, strict=True):
            source.Vdc = voltage
            emf.Vdc = METER_MOTOR.k * speed
        for (switch, _, _), enabled in zip(self.coils, switches, strict=True):
            switch.closed = bool(enabled)
        solved = self.sim.step()
        motor_a = np.array([(self.sim.node_voltage(solved, drive) - self.sim.node_voltage(solved, winding))
                            / METER_MOTOR.r_ohm for _, _, drive, winding in self.motor_drives])
        coil_a = np.array([(self.sim.node_voltage(solved, switched) - self.sim.node_voltage(solved, winding))
                           / COIL_OHMS for _, switched, winding in self.coils])
        self.isolated = coil_a < np.where(self.isolated, COIL_PULL_IN_A, COIL_DROP_OUT_A)
        self.meters.move(self.dt, motor_a, 0.)
        position = (self.meters.theta / TRAVEL).reshape(BANKS, OUTLETS)
        area = np.array([BARREL.bore_area_m2 * BARREL.open_area_frac(value)
                         for value in position.flat]).reshape(BANKS, OUTLETS)
        area[self.isolated] = 0.
        return {"opening": position, "effective_area_m2": area, "motor_a": motor_a.reshape(BANKS, OUTLETS),
                "coil_a": coil_a, "isolated": self.isolated.copy()}
