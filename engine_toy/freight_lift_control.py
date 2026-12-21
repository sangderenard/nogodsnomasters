"""Freight elevator control board, operated on its own Nodus clock.

The car is a single-acting direct plunger. Raising admits pump oil;
lowering meters the loaded full-bore chamber back to the cooler and tank.
All persistent state belongs to the Python row.
"""
import math

from actuators import BREAKAWAY_MULTIPLIER, STICTION_SPEED_M_S
from bench import ATM_PA, OIL_DENSITY_KG_M3, OIL_SPECIFIC_HEAT_J_PER_KG_K
from freight_access import freight_plunger, freight_lift_cabinet, TRAVEL, SHAFT_X

IDLE, UP, DOWN, STOP, RAIL_LOCK = range(5)
CAR_MASS_KG = 2600.0
PERSON_MASS_KG = 80.0
SPEED_M_S = 0.15
GRAVITY_M_S2 = 9.81


def step(dt_s, command, occupied, keyed, position_m, direction, rail_locked,
         command_seen, oil_temp_k, accumulator_oil_l, velocity_m_s):
    """One timed control cycle, with momentary keyed station commands.

    Position is extension above the freight hall floor. The rail stops
    are applied before the car leaves the bottom; withdrawal is permitted
    only while stopped at the bottom. The sidewalk leaves are opened by
    the bow iron. The gate output is the leaf angle as a fraction of 90°.
    """
    dt = max(0.0, float(dt_s))
    ram = freight_plunger()
    ram.position_m = max(0.0, min(TRAVEL, position_m))
    ram.velocity_m_s = velocity_m_s
    area = ram.area_extend_m2
    pack = freight_lift_cabinet().hpu
    pack.temp_k = max(293.15, oil_temp_k)
    pack.accumulator_oil_l = max(0.0, accumulator_oil_l)

    if keyed and command != command_seen:
        if command == UP and ram.position_m < TRAVEL:
            direction = 1
            rail_locked = 1
        elif command == DOWN and ram.position_m > 0.0:
            direction = -1
            rail_locked = 1
        elif command == STOP:
            direction = 0
        elif command == RAIL_LOCK and direction == 0 and ram.position_m == 0.0:
            rail_locked = int(not rail_locked)
    # A station release rearms every button. Removal of its key doesn't
    # interrupt a trip already started with the key.
    command_seen = command
    if ram.position_m > 0.0:
        rail_locked = 1

    load = (CAR_MASS_KG + PERSON_MASS_KG * bool(occupied)) * GRAVITY_M_S2
    hold_pressure = load / area
    motor_w = flow = down_valve = up_valve = 0.0
    pressure = hold_pressure
    old_position = ram.position_m

    if direction > 0 and ram.position_m < TRAVEL and dt > 0.0:
        up_valve = 1.0
        requested_flow = min(SPEED_M_S, (TRAVEL - ram.position_m) / dt) * area * 60_000.0
        friction = ram.seal_friction_frac
        if abs(ram.velocity_m_s) < STICTION_SPEED_M_S:
            friction *= BREAKAWAY_MULTIPLIER
        supply = pack.step(dt, requested_flow, hold_pressure / (1.0 - friction) + ATM_PA)
        ram.step(dt, supply["pressure_pa"], supply["delivered_l_min"], 1.0, load)
        pressure = supply["pressure_pa"]
        flow = (ram.position_m - old_position) * area * 60_000.0 / dt
        motor_w = pressure * (supply["delivered_l_min"] + pack.over_relief_l_min) / (60_000.0 * 0.85)
    elif direction < 0 and ram.position_m > 0.0 and dt > 0.0:
        # The ram has no annulus. Its weight drives flow through the down
        # valve; available full-bore head after seal drag drives the oil.
        # The proportional valve meters this flow to the rated speed.
        down_valve = 1.0
        friction = ram.friction_n(hold_pressure)
        pressure = max(ATM_PA, (load - friction) / area)
        speed = min(SPEED_M_S, ram.position_m / dt)
        if ram.position_m < ram.cushion_m:
            speed *= max(0.08, ram.position_m / ram.cushion_m)
        ram.position_m = max(0.0, ram.position_m - speed * dt)
        flow = (old_position - ram.position_m) * area * 60_000.0 / dt
        pack.heat_w = pressure * flow / 60_000.0

    if up_valve == 0.0:
        # Motor off. The down valve's pressure loss heats returning oil;
        # cooling continues while the check valve holds the car stationary.
        mass = pack.oil_l * OIL_DENSITY_KG_M3 / 1000.0
        rejected = pack.cooler_ua_w_per_k * (pack.temp_k - 293.15)
        pack.temp_k = max(293.15, pack.temp_k +
                          (pack.heat_w - rejected) * dt /
                          (mass * OIL_SPECIFIC_HEAT_J_PER_KG_K))

    # The metered landing at the mechanical ends has finished once it
    # reaches the final millimetre.
    if direction > 0 and ram.position_m >= TRAVEL - 0.001:
        ram.position_m = TRAVEL
        direction = 0
    if direction < 0 and ram.position_m <= 0.001:
        ram.position_m = 0.0
        direction = 0
    velocity_m_s = (ram.position_m - old_position) / dt if dt else 0.0
    at_bottom = int(ram.position_m == 0.0)
    at_top = int(ram.position_m == TRAVEL)
    if at_bottom and direction == 0 and old_position > 0.0:
        rail_locked = 0

    # The top of the bow iron described in freight_access is 4.30 m
    # above the platform. Its contact lifts each leaf about its hinge.
    leaf_length = (SHAFT_X[1] - SHAFT_X[0]) / 2.0
    lift = max(0.0, min(leaf_length, ram.position_m + 4.30 - TRAVEL))
    gate_open = 2.0 / math.pi * math.asin(lift / leaf_length)
    return (ram.position_m, int(direction), int(rail_locked), gate_open,
            motor_w, pressure, flow, at_bottom, at_top, down_valve, up_valve,
            ram.position_m, int(direction), int(rail_locked), int(command_seen),
            pack.temp_k, pack.accumulator_oil_l, velocity_m_s)


def controller_machine():
    """The same board and pin definitions serve the hall and the row exporter."""
    import pcb

    inputs = ("dt_s", "command", "occupied", "keyed")
    outputs = ("position_out_m", "movement", "rail_locked_out", "gate_open",
               "motor_w", "pressure_pa", "flow_l_min", "at_bottom", "at_top",
               "down_valve", "up_valve")
    states = ("position_m", "direction", "rail_locked", "command_seen",
              "oil_temp_k", "accumulator_oil_l", "velocity_m_s")
    pins = tuple(pcb.Pin(name, direction, pcb.Signal("f64", rate_hz=60.0))
                 for direction, names in (("in", inputs), ("out", outputs),
                                          ("state", states))
                 for name in names)
    chip = pcb.Chip("controller", "python", pins, source="freight_lift_control:step")
    machine = pcb.Machine("freight_lift_control", [pcb.Board("card", [chip])])
    return machine


def write_controller(out):
    """Export the represented controller chip's row descriptor and schema."""
    import pathlib
    import pcb

    machine = controller_machine()
    chip = machine.boards[0].chips[0]
    pins = chip.pins
    pcb.check_python_chips(machine)
    folder = pathlib.Path(out) / "freight-lift"
    folder.mkdir(parents=True, exist_ok=True)
    descriptor = folder / "controller.pyrow"
    descriptor.write_text(pcb.python_row_descriptor(chip, machine.name,
                                                    str(pathlib.Path(__file__).resolve())),
                          encoding="utf-8")
    schema = folder / "controller.class.txt"
    schema.write_text("nodus.table-class.v1\nclass FreightLiftController\n" +
                      "".join(f"field {pin.name} float64 1\n" for pin in pins),
                      encoding="utf-8")
    return descriptor, schema
