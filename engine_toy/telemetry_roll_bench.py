"""Electrical position commands and shutter events for the telemetry roll bench."""
from itertools import count
import math

from pcb_sim.pcb_sim import L, PCB, R, VSource

from diagram_pose_schedule import AXES, SCHEMA, compile_schedule
from drone_telemetry_rack import front_roll, head_coupling, source_roll
from post_nodus_canvas import TrackedGimbalJoint


def full_turn(samples=24, period_s=24.):
    """One source-bank turn, including the closing reference exposure."""
    if samples < 2 or period_s <= 0.:
        raise ValueError("A full turn needs a positive period and at least two intervals")
    names = [f"radial-{index:02}" for index in range(samples+1)]
    return dict(schema=SCHEMA, loop=False,
                poses={name: {AXES[0]: 360.*index/samples} for index,name in enumerate(names)},
                schedule=[dict(pose=name,dt_s=period_s/samples) for name in names])


class RollBench:
    """Drive the three fitted winding circuits and read the existing rotary plant."""
    def __init__(self, *, rate_hz=2000):
        self.rate_hz = rate_hz
        self.dt = 1./rate_hz
        self.tick = 0
        self.channels = {}
        board = PCB()
        ground = board.ground()
        machines = (source_roll(), head_coupling(.017), front_roll())
        # Bench load estimates, in kg m², for each attached assembly.
        self.load_inertia = (.000040, .000035, .000007)
        for name, machine, load in zip(AXES,machines,self.load_inertia,strict=True):
            stator, = (part for part in machine.parts if part.actuator is not None)
            joint = TrackedGimbalJoint(machine,stator,stator.actuator,"roll",-math.inf,math.inf,load)
            high, winding, back = (board.net(f"{name}.{tag}") for tag in ("drive","winding","emf"))
            drive = VSource(board, high, ground, Vdc=0., name=f"{name}.drive")
            R(board, high, winding, joint.actuator.winding_ohm, name=f"{name}.R")
            L(board, winding, back, joint.actuator.inductance_h, name=f"{name}.L")
            emf = VSource(board, back, ground, Vdc=0., name=f"{name}.emf")
            self.channels[name] = (joint, high, winding, drive, emf)
        self.circuit = board.build_sim(rate_hz)

    def step(self, target, rates):
        for name,(joint,_,_,drive,emf) in self.channels.items():
            motor = joint.actuator
            error = target[name] - joint.angle_rad
            command_speed = rates[name]+4.*error
            requested_torque = motor.bearing_drag_nm_s_rad*command_speed
            requested_torque = max(-motor.output_torque_nm,min(motor.output_torque_nm,requested_torque))
            emf.Vdc = motor.back_emf_v_s_rad*motor.gear_ratio*joint.velocity
            drive.Vdc = motor.winding_ohm*joint.current_from_effort(requested_torque)+emf.Vdc
        solved = self.circuit.step()
        for joint,high,winding,_,_ in self.channels.values():
            volts = self.circuit.node_voltage(solved,high)-self.circuit.node_voltage(solved,winding)
            joint.current_a = volts/joint.actuator.winding_ohm
            inputs = joint.drive_inputs()
            joint.move(self.dt, joint.current_a*math.prod(inputs.values()))
        self.tick += 1

    def shutter_events(self, document, *, continuous=False):
        """Interpolate commands between triggers. Expose only an actual clock tick."""
        samples = compile_schedule(document)["samples"]
        if continuous:
            period = samples[-1]["t_s"]
            increment = {axis:samples[-1]["positions_deg"][axis]-samples[0]["positions_deg"][axis]
                         for axis in AXES}
            ordered = (dict(sample,t_s=turn*period+sample["t_s"],turn=turn,
                            positions_deg={axis:sample["positions_deg"][axis]+turn*increment[axis]
                                           for axis in AXES})
                       for turn in count() for sample in samples[:-1])
        else:
            ordered = (dict(sample,turn=0) for sample in samples)
        previous = samples[0]
        for sample in ordered:
            start_tick = round(previous["t_s"]*self.rate_hz)
            end_tick = round(sample["t_s"]*self.rate_hz)
            if abs(end_tick/self.rate_hz-sample["t_s"])>1.e-10:
                raise ValueError("An exposure trigger must fall on a motor circuit tick")
            start = previous["positions_deg"]
            target = sample["positions_deg"]
            span = end_tick-start_tick
            rates = {axis: math.radians(target[axis]-start[axis])/(span*self.dt) if span else 0.
                     for axis in AXES}
            while self.tick < end_tick:
                elapsed = (self.tick-start_tick)*self.dt
                command = {axis: math.radians(start[axis])+elapsed*rates[axis] for axis in AXES}
                self.step(command,rates)
            yield dict(t_s=self.tick/self.rate_hz, tick=self.tick, target_deg=target, turn=sample['turn'],
                       angle_deg={name: math.degrees(channel[0].angle_rad)
                                  for name,channel in self.channels.items()},
                       current_a={name: channel[0].current_a for name,channel in self.channels.items()})
            previous = sample
