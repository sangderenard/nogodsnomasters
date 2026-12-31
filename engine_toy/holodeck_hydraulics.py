"""The hydraulic power unit's chip: the wall is lifted by oil, out of the engine shop's own hydraulic circuit.

The pump runs while the wall is wanted somewhere it is not. What the pump gives, less what the relief valve takes when the
wall's weight asks for more than its setting, goes into the two lift cylinders, and the wall opens as fast as they fill.
It comes down by its own weight through a throttled valve. The oil's temperature, dirt and life stay with the unit.
"""

from hydraulics import HydraulicCircuit

PUMP_RPM, AMBIENT_K = 1450.0, 294.15
LOWERING = 0.12                    # openness a second, through the lowering valve


def circuit(temp_k, particulate_kg, oil_life_frac):
    """The unit: a 28 cc pump, a 185 bar relief, 36 l of oil behind a bladder, a 35 bar pilot supply."""
    unit = HydraulicCircuit(pump_displacement_cc_rev=28.0, relief_pressure_pa=18.5e6, tank_capacity_l=40.0, oil_l=36.0,
                            oil_grade_vg=46.0, pilot_pressure_pa=3.5e6, cooler_ua_w_per_k=140.0, cylinder_swing_l=6.4,
                            bladder_separated=True)
    unit.temp_k, unit.particulate_kg, unit.oil_life_frac = temp_k, particulate_kg, oil_life_frac
    return unit


def lift(door_order, load_pa, swept_m3, elapsed, openness, temp_k, particulate_kg, oil_life_frac):
    """One turn: what the gauges read, then the wall's openness and the oil as they are left."""
    dt = min(max(float(elapsed), 1e-4), 0.05)
    wanted = 1.0 if door_order > 0.5 else 0.0
    unit = circuit(temp_k, particulate_kg, oil_life_frac)
    lifting = wanted > openness
    given_m3s = unit.pump_displacement_cc_rev * PUMP_RPM / 60.0 * 1e-6
    load = max(load_pa, 0.0) / unit.relief_pressure_pa
    # over nine tenths of its setting the relief valve begins to take the flow, and at it all of it
    share = min(max((1.0 - load) / 0.1, 0.0), 1.0) if lifting else 0.0
    unit.commanded_flow_frac, unit.load_frac = share, min(load, 1.0) if lifting else 0.0
    unit.step(dt, PUMP_RPM if lifting else 0.0, ambient_k=AMBIENT_K, chiller_cooling_w=0.0)
    if lifting:
        openness = min(1.0, openness + share * given_m3s * dt / max(swept_m3, 1e-4))
    elif wanted < openness:                 # and where it is wanted its check valve holds it, with the pump at rest
        openness = max(0.0, openness - LOWERING * dt)
    return (unit.pressure_pa / 1e5, unit.temp_k - 273.15,
            openness, unit.temp_k, unit.particulate_kg, unit.oil_life_frac)
