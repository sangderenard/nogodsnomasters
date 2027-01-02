"""Small-current winding and unloaded-rotor check for the telemetry roll drives."""
import json
import math

from pcb_sim.pcb_sim import ISource, L, PCB, R, VSource

from drone_telemetry_rack import front_roll, head_coupling, source_roll
from light_table_scene import Placement, compose
from part_motion import articulation
from post_nodus_canvas import TrackedGimbalJoint


def measure():
    rate = 50_000
    board = PCB()
    ground = board.ground()
    stages = []
    machines = (source_roll(), head_coupling(.017), front_roll())
    for machine, command in zip(machines, (.050, .035, -.015), strict=True):
        graph = compose([Placement("test", machine, (0., 0., 0.))])
        motion, = articulation(graph)["joints"]
        motor, = (part for part in machine.parts if part.actuator is not None)
        assert len(motor.ports) == 2 and motion["type"] == "continuous"
        shaft = TrackedGimbalJoint(machine,motor,motor.actuator,"roll",-math.inf,math.inf,0.)
        name = motion["action"]
        high, winding, back = (board.net(f"{name}.{port}") for port in ("high","winding","emf"))
        ISource(board, high, ground, command, name=f"{name}.source")
        R(board, high, winding, shaft.actuator.winding_ohm, name=f"{name}.R")
        L(board, winding, back, shaft.actuator.inductance_h, name=f"{name}.L")
        emf = VSource(board, back, ground, Vdc=0., name=f"{name}.emf")
        stages.append((name, shaft, high, winding, emf, command))

    # This is an isolated component check. The tuner and any running world
    # keep their own clocks.
    sim = board.build_sim(rate)
    for _ in range(rate // 50):
        for _, shaft, _, _, emf, _ in stages:
            emf.Vdc = shaft.actuator.back_emf_v_s_rad * shaft.velocity
        solved = sim.step()
        for _, shaft, high, winding, _, _ in stages:
            volts = sim.node_voltage(solved,high) - sim.node_voltage(solved,winding)
            shaft.current_a = volts / shaft.actuator.winding_ohm
            shaft.move(1/rate,shaft.actuator.torque_constant_nm_a*shaft.current_a)

    report = {}
    for name, shaft, high, _, _, command in stages:
        assert math.isclose(shaft.current_a, command, abs_tol=1e-7)
        assert shaft.angle_rad * command > 0.
        report[name] = dict(current_a=shaft.current_a, angle_deg=math.degrees(shaft.angle_rad),
                            supply_v=sim.node_voltage(solved, high))
    return dict(duration_s=1/50, sample_rate_hz=rate, unloaded_rotors=report)


if __name__ == "__main__":
    print(json.dumps(measure(),indent=2))
