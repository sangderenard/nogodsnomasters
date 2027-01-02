"""A free survey drone in the existing machine-craft dynamics. No flight computer."""
from copy import deepcopy
import numpy as np
from orbital_craft_machine import CraftMachine, MachineCraft, THRUSTER_ROLE, TANK_ROLE, FEED_LINE
from turret_production import ProductionGraph
from drivetrain_graph import PNEUMATIC_RESERVE_PRESSURE_PA
from drone_thruster_pack import TRAVEL_DEG


def flight_article(machine, *, source=0, fraction=1.):
    """Plumb one selected compressed-air bottle to the ten takeoffs for this run.

    The valve selection is fixed before the run. This is the cold-gas test
    configuration only. No combustion, automatic pilot or external force.
    """
    from drone_flight import THRUST_PER_ACTUATOR, NOZZLE_RATE, VALVE_OPEN_RATE
    doc = deepcopy(machine.document)
    if doc["dock_connected"] or doc["hull_height_m"]!=0 or any(
            n.get("part_role")=="stand-coupler" for n in doc["nodes"]):
        raise ValueError("Release the stand and cargo before free flight")
    if not 0<=fraction<=1 or source not in (0,1,2):
        raise ValueError("Select an installed bottle and a valid charge")
    graph = ProductionGraph(doc["identity"],nodes=doc["nodes"],edges=doc["edges"])
    tanks = {n["tank_index"]:n for n in graph.nodes if n.get("part_role")==TANK_ROLE}
    if set(tanks)!={0,1,2}:
        raise ValueError("Incomplete propellant rack")
    for i,tank in tanks.items():
        # Same dry air and reference pressure as the game's pneumatic reserve.
        capacity = PNEUMATIC_RESERVE_PRESSURE_PA*tank["capacity_l"]*.001/(287.*tank["temperature_k"])
        tank.update(fluid="air",capacity_kg=capacity,fill_kg=capacity*fraction if i==source else 0.,
                    supply_kind="pressure-fed-tank")
    graph.assembly = "feed-system"
    outlets = [n for n in graph.nodes if n.get("part_role")=="thruster-nozzle"]
    if len(outlets)!=10:
        raise ValueError("Fit the complete thruster set")
    for node in outlets:
        family = node["thruster_id"].split("_")[0]
        role = {"lift":"main","retro":"brake","rcs":"navigation"}[family]
        axis = np.asarray(node["thruster_axis"])
        np.testing.assert_allclose(axis,-np.array(node["lathe_axis"]),rtol=0,atol=1e-12)
        np.testing.assert_allclose(node["thruster_arm_m"],node["reference_position"],rtol=0,atol=1e-12)
        node.update(part_role=THRUSTER_ROLE,thruster=dict(
            role=role,position_m=tuple(node["reference_position"]),direction=tuple(axis),
            kind="cold-gas",max_thrust_n=THRUST_PER_ACTUATOR,
            cone_half_angle_rad=np.deg2rad(TRAVEL_DEG),gimbal_axis=tuple(node["lathe_u"]),
            gimbal_slew_rad_s=NOZZLE_RATE,throttle_slew_per_s=VALVE_OPEN_RATE))
        graph.edge("supply."+node["thruster_id"],tanks[source]["identity"],node["identity"],
                   FEED_LINE,radius=.0015,circuit_identity="propellant-air",fluid="air",feed_share=1.)
    return CraftMachine(graph,identity=doc["identity"],label="Free survey drone")


def release(article,position_m,velocity_m_s,*,window_s):
    return MachineCraft([],article,position_m=position_m,velocity_m_s=velocity_m_s,
                        length_scale_m=max(article.body_size_m),window_s=window_s)

