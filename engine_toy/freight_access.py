"""Freight access to the plant room (2026-12-19): how a C18 set, a generator head or any large item that is bought
rather than made gets in and out of the plant room, 4.4 m below the basement.

  * FREIGHT HALL: a concrete passage at the plant room's floor, through the plant room's rear wall and back under the
    back yard to the elevator. A runway beam (a monorail, W12 section) runs along its ceiling from over the set's
    centre of mass, through the hall, to the shaft; the plant room's trolley and 5 t chain hoist ride it.
  * FREIGHT ELEVATOR: a sidewalk freight elevator in the back yard, behind the garage. A direct-plunger hydraulic car,
    2.4 x 3.6 m, 5 t. Its car top is a bow iron (an arch) that pushes the two steel sidewalk doors open as the car
    rises through grade, and two crossbars that carry a rail section in line with the hall's runway: with the car at
    the bottom, the car rail meets the runway, both ends' locks withdraw, and the trolley rolls onto the car. The car
    takes the trolley, its hoist and its load up to the yard, where a forklift takes the load. The hoist on the car
    top is then an engine stand for a C18 taken out whole.
  * PLANT STAIRWELL: the plant room's stair, to American residential code (IRC R311.7): risers 191 mm (at most 196),
    treads 260 mm (at least 254), 0.914 m wide (36 in), handrails 0.90 m above the nosings (34 to 38 in), a landing at
    least 0.914 m deep at the top, the middle and the bottom, at most 3.835 m of rise in a flight (so two flights for
    the 4.4 m), and at least 2.03 m of headroom over every tread and landing. It is a U-stair in its own vault beside
    the hall: down from a door in the cellar's rear wall to a door in the hall's side.

Coordinates are the basement's (the cellar's origin: x from its west wall, y from the basement floor, z the house's).
"""
from __future__ import annotations

import math

import numpy as np

import connector_bin as cbin
from house_parts import assembled
from light_table_parts import _machine
from light_table_scene import Placement, yaw
from room_parts import _box
from studio_room_parts import party_wall
from actuators import LinearActuator
from bench import HydraulicPowerUnit
from machines import Machine, MachineLine, MachinePart

# -- the plant room it serves (house_program: PLANT_DEPTH, the plant room's rear wall)
FLOOR = -4.40                   # the plant room's and the hall's floor
GRADE = 3.00                    # the yard's grade above the basement floor
PLANT_REAR = -3.30              # the plant room's rear wall, its inside face
WALL = .25                      # cast-in-place concrete walls
# -- the hall and its runway
HALL_X = (2.13, 4.53)           # clear width 2.40 m, centred on the runway
RUNWAY_X = 3.33                 # over the set's centre of mass (between the C18 and its head)
HALL_HEIGHT = 3.60
RUNWAY_BOTTOM = FLOOR + 3.45    # the beam's lower flange; the trolley and hoist hang below it
RUNWAY_START_Z = .85            # over the far side of the set
# -- the shaft and car
SHAFT_X = (2.03, 4.63)
SHAFT_Z = (-6.40, -10.40)
CAR_X = (2.13, 4.53)
CAR_Z = (-6.55, -10.15)         # 2.40 x 3.60 m platform
TRAVEL = GRADE - FLOOR          # 7.40 m
APRON_TO_Z = -4.88              # the apron runs out to the rear path along the house's back
# -- the stair (IRC R311.7)
RISERS = 23
RISE = (0 - FLOOR) / RISERS     # 0.1913 m
GOING = .26
STAIR_W = .914
LANDING = .94
FLIGHT_A = 12                   # bottom flight: 12 risers up to the middle landing (2.30 m of rise)
FLIGHT_B = RISERS - FLIGHT_A    # top flight: 11 risers up to the top landing (2.10 m)
STRIP_A = (SHAFT_X[1] + WALL, SHAFT_X[1] + WALL + STAIR_W)   # the bottom flight, against the shaft and hall walls
VAULT_EAST = 6.95                                 # the vault's east wall: the cellar door's whole width lands
STRIP_B = (STRIP_A[1] + .04, VAULT_EAST)         # the top flight, wall to wall
TOP_Z = (-3.71, -3.71 - 1.30)                    # the top landing, outside the cellar's rear wall (1.30 m deep)
MID_Z0 = TOP_Z[1] - (FLIGHT_B - 1) * GOING       # where the top flight starts, the middle landing's edge
MID_Z = (MID_Z0, MID_Z0 - LANDING)
BOTTOM_Z0 = MID_Z[0] + (FLIGHT_A - 1) * GOING    # the bottom flight's foot (it climbs toward -z to the landing)
BOTTOM_Z = (BOTTOM_Z0, BOTTOM_Z0 + LANDING)      # the bottom landing, toward the house
VAULT_ROOF = 2.20                                # under 0.8 m of yard
HANDRAIL = .90
assert RISE <= .1969 and GOING >= .254 and STAIR_W >= .914 and STRIP_B[1] - STRIP_B[0] >= .914 and LANDING >= .914
assert FLIGHT_A * RISE <= 3.835 and FLIGHT_B * RISE <= 3.835
assert VAULT_ROOF - 0 >= 2.03 and VAULT_ROOF - (FLOOR + FLIGHT_A * RISE) >= 2.03

STAIR_DOOR_Z = (BOTTOM_Z[0] + BOTTOM_Z[1]) / 2   # the hall's door to the stair, at the bottom landing
CELLAR_DOOR_X = STRIP_B[0] + .01                 # the cellar's rear door (its left jamb), onto the top landing
HALL_Z = (PLANT_REAR - WALL, SHAFT_Z[0] + WALL)  # from the plant room's rear wall to the shaft's wall


def _c(m, name, lo, hi, material="concrete", **attrs):
    lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
    m.parts.append(_box(f"{m.identity}.{name}", lo, hi, material, **attrs))


# ---------------------------------------------------------------------------------------------- the lift's cabinet
# The car, its 5 t load, the plunger and the bow iron: about 7.6 t on a 200 mm plunger is 2.4 MPa; 0.15 m/s on it is
# 283 L/min, which a 210 cc/rev pump makes at 1450 rpm. 11 kW of lift at the plunger, 22 kW installed.
PLUNGER = dict(bore_m=.200, rod_m=.200, stroke_m=TRAVEL, rated_pressure_pa=5.0e6)


def freight_plunger():
    """The direct plunger: single-acting, raised by oil and lowered by the car's weight through the down valve."""
    return LinearActuator(identity="freight-plunger", kind="single-acting-spring", spring_force_n=0.0,
                          mounting="flange-rigid", **PLUNGER)


def freight_lift_cabinet() -> Machine:
    """The elevator's hydraulic power unit in its cabinet, an Engine Sim hydraulic machine: tank, motor, pump, relief,
    up and down valves (the down valve lets the car's weight push the oil back), rupture valve, cooler, accumulator
    for the rail locks' solenoid pilots, and the manifold to the plunger line."""
    m = Machine(identity="freight-lift-cabinet", label="Freight elevator power unit", power="shore-supplied",
                note="the car goes up on oil and down on its own weight; the down valve is what meters it",
                hpu=HydraulicPowerUnit(identity="freight-hpu", motor_kw=22.0, pump_displacement_cc_rev=210.0,
                                       relief_pressure_pa=4.0e6, reservoir_l=400.0, oil_l=360.0,
                                       cooler_ua_w_per_k=120.0, accumulator_l=4.0,
                                       accumulator_precharge_pa=2.0e6))
    m.parts = [
        MachinePart("cabinet.enclosure", "enclosure", (0.0, .70, 0.0), (.60, .70, .40), mass_kg=95.0,
                    material="steel-sheet", part_role="enclosure"),
        MachinePart("cabinet.reservoir", "fluid-reservoir", (0.0, .30, 0.0), (.55, .28, .36), mass_kg=60.0,
                    fluid="hydraulic-oil", fluid_volume_l=360.0, part_role="reservoir"),
        MachinePart("cabinet.motor", "electric-motor", (-.22, .80, 0.0), (.20, .16, .16), mass_kg=150.0,
                    material="cast-iron", part_role="prime-mover"),
        MachinePart("cabinet.pump", "screw-pump", (.10, .80, 0.0), (.12, .10, .10), mass_kg=32.0,
                    material="cast-iron", fluid="hydraulic-oil", fluid_volume_l=1.0, part_role="pump"),
        MachinePart("cabinet.relief_valve", "relief-valve", (.34, 1.02, .10), (.04, .05, .04), mass_kg=2.0,
                    part_role="relief"),
        MachinePart("cabinet.up_valve", "solenoid-valve", (.34, 1.02, -.10), (.05, .06, .05), mass_kg=4.0,
                    part_role="valve"),
        MachinePart("cabinet.down_valve", "proportional-valve", (.46, 1.02, -.10), (.05, .06, .05), mass_kg=4.0,
                    part_role="valve"),
        MachinePart("cabinet.manifold", "manifold", (.42, .86, 0.0), (.08, .08, .14), mass_kg=18.0,
                    material="steel-plate", part_role="manifold"),
        MachinePart("cabinet.rupture_valve", "check-valve", (.54, .86, 0.0), (.04, .04, .04), mass_kg=3.0,
                    part_role="safety"),
        MachinePart("cabinet.cooler", "fluid-cooler", (0.0, 1.20, -.34), (.28, .14, .04), mass_kg=9.0,
                    fluid="hydraulic-oil", fluid_volume_l=2.0, part_role="cooler"),
        MachinePart("cabinet.accumulator", "high-pressure-canister", (-.45, 1.05, .20), (.08, .20, .08),
                    mass_kg=14.0, material="pressed-steel", capacity_kg=3.5, part_role="accumulator"),
    ]
    m.lines = [
        MachineLine("cabinet.tank_to_pump", "cabinet.reservoir", "cabinet.pump", radius=.025),
        MachineLine("cabinet.motor_to_pump", "cabinet.motor", "cabinet.pump", constraint="torque-shaft",
                    radius=.024, circuit_identity="drive", material="steel-shaft"),
        MachineLine("cabinet.pump_to_up", "cabinet.pump", "cabinet.up_valve", radius=.020),
        MachineLine("cabinet.up_to_manifold", "cabinet.up_valve", "cabinet.manifold", radius=.020),
        MachineLine("cabinet.manifold_to_relief", "cabinet.manifold", "cabinet.relief_valve", radius=.012),
        MachineLine("cabinet.manifold_to_down", "cabinet.manifold", "cabinet.down_valve", radius=.020),
        MachineLine("cabinet.down_to_cooler", "cabinet.down_valve", "cabinet.cooler", radius=.020),
        MachineLine("cabinet.relief_to_cooler", "cabinet.relief_valve", "cabinet.cooler", radius=.012),
        MachineLine("cabinet.cooler_to_tank", "cabinet.cooler", "cabinet.reservoir", radius=.020),
        MachineLine("cabinet.manifold_to_rupture", "cabinet.manifold", "cabinet.rupture_valve", radius=.020),
        MachineLine("cabinet.manifold_to_accumulator", "cabinet.manifold", "cabinet.accumulator", radius=.008),
    ]
    return m


# ---------------------------------------------------------------------------------------------- the freight hall
def freight_hall():
    """The hall: floor slab, walls, roof slab, the runway beam with its hangers and end lock, the elevator's hydraulic
    power unit and its bottom control station."""
    m = _machine("freight-hall-shell", "Freight hall", "Concrete passage from the plant room to the freight elevator.")
    (x0, x1), (z0, z1) = HALL_X, HALL_Z
    _c(m, "floor", (x0, FLOOR - .25, z1), (x1, FLOOR, z0), role="floor-slab", room_finish="floor")
    _c(m, "roof", (x0 - WALL, FLOOR + HALL_HEIGHT, z1), (x1 + WALL, FLOOR + HALL_HEIGHT + .30, z0), role="roof-slab")
    _c(m, "west_wall", (x0 - WALL, FLOOR - .25, z1), (x0, FLOOR + HALL_HEIGHT, z0), role="room-wall",
       home_module="underground-retaining-wall")
    # the east wall, as thick as the shaft's (to the stair's strip), cut through where the stair door's framed wall
    # stands at the bottom landing
    mid = (BOTTOM_Z[0] + BOTTOM_Z[1]) / 2
    d1, d0 = mid - .69, mid + .69
    xe = STRIP_A[0]
    _c(m, "east_wall_rear", (x1, FLOOR - .25, z1), (xe, FLOOR + HALL_HEIGHT, d1), role="room-wall")
    _c(m, "east_wall_front", (x1, FLOOR - .25, d0), (xe, FLOOR + HALL_HEIGHT, z0), role="room-wall")
    _c(m, "east_wall_header", (x1, FLOOR + 2.70, d1), (xe, FLOOR + HALL_HEIGHT, d0), role="room-wall")
    # the runway: from over the set, through the plant room's rear wall, to the shaft
    flange, web = .15, .30
    b = RUNWAY_BOTTOM
    m.parts.append(_box("freight-hall-shell.runway", (RUNWAY_X - flange, b, z1 + .05), (RUNWAY_X + flange, b + web, RUNWAY_START_Z),
                        "blackened_steel", role="runway-beam",
                        runway={"section": "W12x26", "rated_kg": 5000, "bottom_y_m": b, "x_m": RUNWAY_X,
                                "meets": "freight-elevator car rail", "lock": "freight-hall-shell.runway_lock"}))
    for i, z in enumerate(np.arange(RUNWAY_START_Z - .3, z1, -1.5)):
        m.parts.append(cbin._tube(f"freight-hall-shell.hanger_{i}", [(RUNWAY_X, b + web, z), (RUNWAY_X, FLOOR + 4.05, z)],
                                  .02, "steel-plate", role="runway-hanger"))
    m.parts.append(_box("freight-hall-shell.runway_lock", (RUNWAY_X - .06, b - .10, z1 + .05), (RUNWAY_X + .06, b, z1 + .17),
                        "cable-band-red", role="rail-lock",
                        lock={"kind": "spring-applied rail stop, solenoid withdrawn", "withdrawn_when": "car at bottom"}))
    _c(m, "controller", (x0 + .02, FLOOR + 1.20, z1 + 1.55), (x0 + .17, FLOOR + 1.80, z1 + 2.05), "black_matte_paint",
       role="elevator-controller", controller="freight elevator controller", network="rj45")
    from dataclasses import asdict
    from freight_lift_control import controller_machine
    m.parts[-1].attributes["pcb_machine"] = asdict(controller_machine())
    _c(m, "bottom_station", (x0 + .02, FLOOR + 1.10, z1 + 2.20), (x0 + .10, FLOOR + 1.45, z1 + 2.40),
       "cable-band-yellow", role="control-station", station={"buttons": ["UP", "DOWN", "STOP", "RAIL LOCK"], "keyed": True})
    # Brass key on a hook at the lower station, picked up as a single inventory entity.
    _c(m, "lift_key", (x0 + .137, FLOOR + 1.372, z1 + 2.24),
       (x0 + .143, FLOOR + 1.388, z1 + 2.36), "brass",
       role="lift-key", freight_lift_key=True)
    _c(m, "lift_key.bow", (x0 + .135, FLOOR + 1.35, z1 + 2.24),
       (x0 + .145, FLOOR + 1.41, z1 + 2.28), "brass", role="lift-key")
    _c(m, "lift_key.tooth", (x0 + .136, FLOOR + 1.35, z1 + 2.34),
       (x0 + .144, FLOOR + 1.388, z1 + 2.36), "brass", role="lift-key")
    parts = [Placement("shell", m, (0, 0, 0)),
             Placement("lift_cabinet", freight_lift_cabinet(), (x0 + .45, FLOOR, z1 + .75), yaw(math.pi / 2)),
             Placement("stair_door", party_wall("freight-stair-door", d0 - d1, 2.70, (d0 - d1 - 1.04) / 2,
                                                open_deg=0, finishes=("utility-plaster", "utility-plaster")),
                       ((x1 + xe) / 2, FLOOR, d1))]
    return assembled("freight-hall", "Freight hall", parts,
                     room={"level": "basement", "size_m": [x1 - x0, HALL_HEIGHT, z0 - z1], "back_m": z1,
                           "contents": [p.name for p in parts]})


# ---------------------------------------------------------------------------------------------- the freight elevator
def freight_elevator(*, car_up=False):
    """The shaft, pit and plunger casing, the car (platform, bow iron, crossbars and rail with its lock), the guide
    rails, and at grade the sidewalk doors in their frame, the top control station and the warning bell."""
    m = _machine("freight-elevator", "Freight elevator",
                 "Sidewalk freight elevator: direct-plunger hydraulic, 5 t, 2.4 x 3.6 m, 7.4 m travel.")
    (sx0, sx1), (sz0, sz1) = SHAFT_X, SHAFT_Z
    pit = FLOOR - .60
    _c(m, "pit_floor", (sx0, pit - .30, sz1), (sx1, pit, sz0), role="pit-floor")
    # the bottom landing's sill: the hall's floor carried through the shaft's front wall to the car, over the pit
    _c(m, "landing_sill", (CAR_X[0], FLOOR - .05, CAR_Z[0]), (CAR_X[1], FLOOR, sz0 + WALL), "galvanized-steel",
       role="landing-sill")
    for name, lo, hi in (("west", (sx0 - WALL, pit - .30, sz1 - WALL), (sx0, GRADE - .05, sz0 + WALL)),
                         ("east", (sx1, pit - .30, sz1 - WALL), (sx1 + WALL, GRADE - .05, sz0 + WALL)),
                         ("rear", (sx0, pit - .30, sz1 - WALL), (sx1, GRADE - .05, sz1)),
                         ("front_header", (sx0, FLOOR + HALL_HEIGHT, sz0), (sx1, GRADE - .05, sz0 + WALL))):
        _c(m, f"{name}_wall", lo, hi, role="room-wall", home_module="underground-retaining-wall")
    xc = (CAR_X[0] + CAR_X[1]) / 2
    zc = (CAR_Z[0] + CAR_Z[1]) / 2
    # the plunger line: from the cabinet's rupture valve, along the hall's west wall, to the casing head
    m.parts.append(cbin._tube("freight-elevator.plunger_line",
                              [(HALL_X[0] + 1.05, FLOOR + .86, HALL_Z[0] + .75), (HALL_X[0] + .08, FLOOR + .10, HALL_Z[0] + .75),
                               (HALL_X[0] + .08, FLOOR + .10, sz0 - .30), (xc, pit + .05, sz0 - .30), (xc, pit + .05, zc)],
                              .025, "steel-pipe", role="hydraulic-line",
                              hydraulic_line={"from": "freight_hall/lift_cabinet/cabinet.rupture_valve",
                                              "to": "freight-elevator-car.plunger", "nominal_mm": 50}))
    m.parts.append(cbin._lathe("freight-elevator.plunger_casing", (xc, pit, zc), (0, -1, 0),
                               [(0, 0), (0, .16), (TRAVEL + .6, .16), (TRAVEL + .6, 0)], "steel-pipe",
                               role="plunger-casing"))
    for side in (-1, 1):
        x = (sx0 + .04) if side < 0 else (sx1 - .04)
        _c(m, f"guide_{'w' if side < 0 else 'e'}", (x - .03, pit, zc - .05), (x + .03, GRADE - .05, zc + .05),
           "steel-plate", role="guide-rail")
    # the car, at the bottom (its platform flush with the hall floor) or at the top (flush with grade)
    y = GRADE if car_up else FLOOR
    car = _machine("freight-elevator-car", "Freight elevator car", "Platform, bow iron, crossbars and rail.")
    (cx0, cx1), (cz0, cz1) = CAR_X, CAR_Z
    car.parts.append(_box("freight-elevator-car.platform", (cx0, y - .20, cz1), (cx1, y, cz0), "steel-plate",
                          role="car-platform", car={"rated_kg": 5000, "travel_m": TRAVEL, "speed_m_s": .15,
                                                    "plunger_mm": 200, "persons": True}))
    plunger = cbin._lathe("freight-elevator-car.plunger", (xc, y - .20, zc), (0, -1, 0),
                          [(0, 0), (0, .10), (TRAVEL, .10), (TRAVEL, 0)], "steel-plate", role="plunger")
    plunger.actuator = freight_plunger()
    plunger.actuator.position_m = TRAVEL if car_up else 0.0
    car.parts.append(plunger)
    top = y + (RUNWAY_BOTTOM - FLOOR) + .30           # the crossbars carry the rail at the runway's height
    for side in (-1, 1):
        x = cx0 + .05 if side < 0 else cx1 - .05
        for k, z in (("f", cz0 - .10), ("r", cz1 + .10)):
            car.parts.append(_box(f"freight-elevator-car.post_{'w' if side < 0 else 'e'}{k}", (x - .05, y, z - .05),
                                  (x + .05, top + .20, z + .05), "cable-band-yellow", role="bow-iron-post"))
    for k, z in (("f", cz0 - .10), ("r", cz1 + .10)):
        car.parts.append(_box(f"freight-elevator-car.crossbar_{k}", (cx0, top, z - .08), (cx1, top + .20, z + .08),
                              "cable-band-yellow", role="car-crossbar"))
    # the bow iron: the arch over the car's middle that lifts the sidewalk doors as the car comes up through grade
    car.parts.append(cbin._tube("freight-elevator-car.bow_iron",
                                [(cx0 + .05, top + .20, zc), (xc, top + .55, zc), (cx1 - .05, top + .20, zc)], .04,
                                "cable-band-yellow", role="bow-iron"))
    rb = top - .30
    car.parts.append(_box("freight-elevator-car.rail", (RUNWAY_X - .15, rb, cz1 + .02), (RUNWAY_X + .15, rb + .30, cz0 + .15),
                          "blackened_steel", role="car-rail",
                          runway={"section": "W12x26", "rated_kg": 5000, "x_m": RUNWAY_X,
                                  "meets": "freight-hall-shell.runway", "lock": "freight-elevator-car.rail_lock",
                                  "aligned_when": "car at bottom"}))
    car.parts.append(_box("freight-elevator-car.rail_lock", (RUNWAY_X - .06, rb - .10, cz0 + .03), (RUNWAY_X + .06, rb, cz0 + .15),
                          "cable-band-red", role="rail-lock",
                          lock={"kind": "spring-applied rail stop, solenoid withdrawn",
                                "withdrawn_when": "car at bottom and the hall's lock withdrawn"}))
    car.parts.append(_box("freight-elevator-car.gate", (cx0, y, cz0 - .02), (cx1, y + 1.10, cz0), "steel-mesh",
                          role="car-gate"))
    _c(car, "car_station", (cx0 + .10, y + 1.12, cz0 - .34),
       (cx0 + .27, y + 1.48, cz0 - .12), "cable-band-yellow",
       role="control-station", station={"buttons": ["UP", "DOWN", "STOP"], "keyed": True})
    # at grade: the frame and the two diamond-plate leaves, hinged on the shaft's long sides, flat while the car is down
    frame = _machine("freight-elevator-doors", "Sidewalk doors", "Two diamond-plate leaves in a curbed steel frame.")
    _c(frame, "frame", (sx0 - .10, GRADE - .05, sz1 - .10), (sx0, GRADE + .02, sz0 + .10),
       "galvanized-steel", role="door-frame", garden_zone="private_garden")
    _c(frame, "frame_east", (sx1, GRADE - .05, sz1 - .10), (sx1 + .10, GRADE + .02, sz0 + .10),
       "galvanized-steel", role="door-frame", garden_zone="private_garden")
    _c(frame, "frame_rear", (sx0, GRADE - .05, sz1 - .10), (sx1, GRADE + .02, sz1),
       "galvanized-steel", role="door-frame", garden_zone="private_garden")
    # the front sill's two ends, beside the landing threshold
    for side, a, b in (("w", sx0, cx0), ("e", cx1, sx1)):
        _c(frame, f"frame_front_{side}", (a, GRADE - .05, sz0), (b, GRADE, sz0 + .10),
           "galvanized-steel", role="door-frame", garden_zone="private_garden")
    half = (sx1 - sx0) / 2
    for side in (-1, 1):
        hinge_x = sx0 if side < 0 else sx1
        if car_up:
            lo, hi = (hinge_x - .02, GRADE, sz1), (hinge_x + .02, GRADE + half, sz0)
        else:
            lo, hi = ((sx0, GRADE, sz1), (sx0 + half, GRADE + .02, sz0)) if side < 0 else \
                     ((sx1 - half, GRADE, sz1), (sx1, GRADE + .02, sz0))
        frame.parts.append(_box(f"freight-elevator-doors.leaf_{'w' if side < 0 else 'e'}", lo, hi, "galvanized-steel",
                                role="sidewalk-door", sidewalk_door={"hinge_x_m": hinge_x, "opened_by": "bow iron",
                                                                     "rated_kg_m2": 1500}))
    # the forklift apron: a concrete hardstand at grade on three sides of the frame, out to the rear path
    for name, lo, hi in (("apron_north", (sx0 - 1.50, GRADE - .15, sz0 + .10), (sx1 + 1.50, GRADE, APRON_TO_Z)),
                         ("apron_west", (sx0 - 1.50, GRADE - .15, sz1 - 1.20), (sx0 - .10, GRADE, sz0 + .10)),
                         ("apron_east", (sx1 + .10, GRADE - .15, sz1 - 1.20), (sx1 + 1.50, GRADE, sz0 + .10)),
                         ("apron_south", (sx0 - .10, GRADE - .15, sz1 - 1.20), (sx1 + .10, GRADE, sz1 - .10))):
        frame.parts.append(_box(f"freight-elevator-doors.{name}", lo, hi, "concrete", role="forklift-apron",
                                garden_zone="private_garden", apron={"rated_kg_m2": 2500}))
    _c(frame, "landing_threshold", (cx0, GRADE - .05, CAR_Z[0]), (cx1, GRADE, sz0 + .10),
       "galvanized-steel", role="forklift-apron", garden_zone="private_garden")
    frame.parts.append(_box("freight-elevator-doors.top_station", (sx1 + .40, GRADE, sz0 + .30), (sx1 + .55, GRADE + 1.10, sz0 + .45),
                            "cable-band-yellow", role="control-station",
                            station={"buttons": ["UP", "DOWN", "STOP"], "keyed": True, "weatherproof": True}))
    frame.parts.append(cbin._lathe("freight-elevator-doors.bell", (sx1 + .475, GRADE + 1.15, sz0 + .375), (0, 1, 0),
                                   [(0, 0), (0, .06), (.05, .06), (.05, 0)], "cable-band-red", role="warning-bell"))
    parts = [Placement("shaft", m, (0, 0, 0)), Placement("car", car, (0, 0, 0)), Placement("doors", frame, (0, 0, 0))]
    return assembled("freight-elevator", "Freight elevator", parts)


# ---------------------------------------------------------------------------------------------- the plant stairwell
def _flight(m, name, strip, z_start, y_start, risers, direction):
    """A flight of `risers` risers of RISE, its treads GOING apart along `direction` (+1 toward +z, -1 toward -z),
    from z_start at y_start: risers - 1 treads, the landing above it is the last step. Stringers and a handrail."""
    x0, x1 = strip
    for i in range(risers - 1):
        top = y_start + (i + 1) * RISE
        a, b = z_start + direction * i * GOING, z_start + direction * (i + 1) * GOING
        m.parts.append(_box(f"{m.identity}.{name}.tread_{i}", (x0, top - .045, min(a, b)), (x1, top, max(a, b)),
                            "galvanized-steel", role="stair-tread"))
    for i in range(risers):
        top = y_start + (i + 1) * RISE
        z = z_start + direction * i * GOING
        m.parts.append(_box(f"{m.identity}.{name}.riser_{i}", (x0, top - RISE, min(z, z + direction * .02)),
                            (x1, top - (.045 if i < risers - 1 else 0), max(z, z + direction * .02)), "galvanized-steel",
                            role="stair-riser"))
    end = z_start + direction * (risers - 1) * GOING
    for k, x in (("w", x0 + .03), ("e", x1 - .03)):
        m.parts.append(cbin._tube(f"{m.identity}.{name}.stringer_{k}", [(x, y_start, z_start), (x, y_start + risers * RISE - .12, end)],
                                  .04, "galvanized-steel", role="stringer"))
    rail_x = x1 - .05
    m.parts.append(cbin._tube(f"{m.identity}.{name}.handrail",
                              [(rail_x, y_start + RISE + HANDRAIL, z_start), (rail_x, y_start + (risers - 1) * RISE + HANDRAIL, end)],
                              .02, "galvanized-steel", role="handrail", handrail={"height_m": HANDRAIL, "grip_mm": 40}))


def plant_stairwell():
    """The U-stair's vault: the bottom landing (the room's floor, at the hall's door), the bottom flight up to the
    middle landing, the top flight up to the top landing at the cellar's rear door. Walls, the roof slab, the
    middle landing's guard and a light."""
    m = _machine("plant-stairwell-shell", "Plant stairwell", "A code U-stair from the cellar to the freight hall.")
    xa0, xa1 = STRIP_A
    xb0, xb1 = STRIP_B
    x0, x1 = xa0, VAULT_EAST
    zback, zfront = MID_Z[1] - WALL, TOP_Z[0]
    # the bottom landing's floor runs through the hall's door to the hall's floor
    _c(m, "floor", (HALL_X[1], FLOOR - .25, BOTTOM_Z[0]), (xa1, FLOOR, BOTTOM_Z[1]), "concrete", role="floor-slab",
       room_finish="floor")
    _c(m, "landing", (x0, FLOOR + FLIGHT_A * RISE - .20, MID_Z[1]), (x1, FLOOR + FLIGHT_A * RISE, MID_Z[0]), "concrete",
       role="stair-landing")
    _c(m, "east_wall", (x1, FLOOR - .25, zback), (x1 + WALL, VAULT_ROOF, zfront), role="room-wall",
       home_module="underground-retaining-wall")
    _c(m, "rear_wall", (x0 - .20, FLOOR - .25, zback), (x1 + WALL, VAULT_ROOF, MID_Z[1]), role="room-wall")
    _c(m, "roof", (x0 - .20, VAULT_ROOF, zback), (x1 + WALL, VAULT_ROOF + .30, zfront), role="roof-slab")
    # the wall between the flights, floor to roof: the drop beside the top flight is up to 4.2 m
    _c(m, "divider", (xa1, FLOOR, BOTTOM_Z[1]), (xb0, VAULT_ROOF, MID_Z[0]), "concrete", role="room-wall")
    # the vault's front under the top landing, closing the bottom landing toward the house
    _c(m, "front_wall", (x0, FLOOR - .25, BOTTOM_Z[1]), (x1, -.20, zfront), role="room-wall")
    # over the freight hall, whose wall stops at its own roof
    _c(m, "west_wall", (x0 - .20, FLOOR + HALL_HEIGHT, SHAFT_Z[0] + WALL), (x0, VAULT_ROOF, TOP_Z[1]), role="room-wall")
    _flight(m, "flight_a", STRIP_A, BOTTOM_Z[0], FLOOR, FLIGHT_A, -1)
    _flight(m, "flight_b", STRIP_B, MID_Z[0], FLOOR + FLIGHT_A * RISE, FLIGHT_B, +1)
    m.parts.append(_box("plant-stairwell-shell.light", (x0 + .6, VAULT_ROOF - .06, MID_Z[1] + .3),
                        (x0 + 1.2, VAULT_ROOF - .01, MID_Z[1] + .5), "white-stucco", role="light-fixture"))
    parts = [Placement("shell", m, (0, 0, 0))]
    return assembled("plant-stairwell", "Plant stairwell", parts,
                     room={"level": "basement", "size_m": [x1 - x0, VAULT_ROOF - FLOOR, zfront - zback], "back_m": zback,
                           "contents": [p.name for p in parts]})


def stair_head():
    """The top landing outside the cellar's rear door: 0.94 m deep, the stair's width, under the vault's roof."""
    m = _machine("stair-head-shell", "Stair head", "The plant stair's top landing.")
    xb0, xb1 = STRIP_B
    _c(m, "floor", (xb0, -.20, TOP_Z[1]), (VAULT_EAST, 0, TOP_Z[0]), "concrete", role="floor-slab", room_finish="floor")
    _c(m, "west_wall", (STRIP_A[0] - .20, -.20, TOP_Z[1]), (xb0, VAULT_ROOF, TOP_Z[0]), role="room-wall")
    return assembled("stair-head", "Stair head", [Placement("shell", m, (0, 0, 0))],
                     room={"level": "basement", "size_m": [VAULT_EAST - xb0, VAULT_ROOF, TOP_Z[0] - TOP_Z[1]], "back_m": TOP_Z[1],
                           "contents": ["shell"]})


def placements(origin_x):
    """The three rooms and the elevator, for basement_program (`origin_x` the cellar's x in the basement's frame)."""
    return (Placement("freight_hall", freight_hall(), (origin_x, 0, 0)),
            Placement("freight_elevator", freight_elevator(), (origin_x, 0, 0)),
            Placement("plant_stairwell", plant_stairwell(), (origin_x, 0, 0)),
            Placement("stair_head", stair_head(), (origin_x, 0, 0)))
