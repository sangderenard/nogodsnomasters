"""Turing-authored water balance and wet soil collapse laws."""

import sympy as sp

from light_thermal import _compile


BALANCE_INPUTS = (
    "pore_water_l", "free_water_l", "pore_capacity_l", "incoming_l",
    "infiltration_limit_l", "drainage_limit_l", "free_capacity_l",
)
BALANCE_OUTPUTS = ("pore_next_l", "free_next_l", "spill_l", "drained_l")
COLLAPSE_INPUTS = (
    "donor_mass", "donor_water_l", "donor_pore_capacity_l", "receiver_mass",
    "gravity_open", "exposed", "saturation_limit", "motion_limit", "packing",
)
COLLAPSE_OUTPUTS = ("moved_mass", "moved_water_l", "packed_height")


def water_balance():
    """Partition water among pore storage, free surface, spill and underdrain."""
    pore, surface, pore_capacity, incoming, infiltration, drainage, free_capacity = sp.symbols(
        BALANCE_INPUTS, nonnegative=True)
    retained = sp.Min(pore, pore_capacity)
    drained = sp.Min(retained, drainage)
    available = surface + incoming + sp.Max(0, pore - pore_capacity)
    pore_room = sp.Max(0, pore_capacity - retained) + drained
    absorbed = sp.Min(available, infiltration, pore_room)
    unabsorbed = sp.Max(0, available - absorbed)
    free = sp.Min(unabsorbed, free_capacity)
    values = (sp.Min(pore_capacity, sp.Max(0, retained - drained + absorbed)),
              free, sp.Max(0, unabsorbed - free_capacity), drained)
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in zip(BALANCE_OUTPUTS, values, strict=True))


def wet_collapse():
    """Report bounded transfers from one donor into a connected receiver."""
    solid, water, pore_capacity, occupied, gravity, exposed, threshold, budget, packing = sp.symbols(
        COLLAPSE_INPUTS, nonnegative=True)
    epsilon = sp.Rational(1, 10**12)
    pore_saturation = sp.Min(1, water / sp.Max(pore_capacity, epsilon))
    weakening = sp.Min(1, sp.Max(0, pore_saturation - threshold) / sp.Max(1 - threshold, epsilon))
    space = sp.Max(0, 1 - occupied)
    vertical = sp.Min(1, gravity) * solid
    slump = sp.Min(1, exposed) * weakening * budget
    moved = sp.Min(solid, space, sp.Max(vertical, slump))
    entrained = water * moved / sp.Max(solid, epsilon)
    wet_packing = sp.Min(sp.Rational(19, 20), packing + sp.Rational(7, 50) * weakening)
    values = (moved, entrained, moved * (1 - wet_packing))
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in zip(COLLAPSE_OUTPUTS, values, strict=True))


# A door and its backing material are two separate hydraulic restrictions.
# Opening the leaf uncovers a fraction of the orifice, even for a perfect seal.
PORT_INPUTS = ("source_l", "room_l", "head_m", "area_m2", "dt_s", "open_fraction",
               "closed_permeability", "backing_permeability")
PORT_OUTPUTS = ("transfer_l", "port_permeability")


def permeable_port():
    source, room, head, area, dt, opened, seal, backing = sp.symbols(PORT_INPUTS, nonnegative=True)
    seal = sp.Min(1, seal)
    passage = seal + (1-seal)*sp.Min(1, opened)
    flow = 1000*dt*area*passage*sp.Min(1, backing)*sp.sqrt(sp.Rational(981, 50)*head)
    return (sp.Eq(sp.Symbol("transfer_l"), sp.Min(source, room, flow)),
            sp.Eq(sp.Symbol("port_permeability"), passage))


# ---------------------------------------------------------------------------------------------------------- packing
# One number per cell, its packing: how much solid soil stands in a given space, against the same soil as it lies in
# the ground (1). Loose fill is below 1, soil a wall or a wheel has pressed is above. `solid` is the cell's soil in
# cells of natural ground (the ground machine's `mass`), so a cell's height is solid / packing, and nothing here
# makes or loses solid.
#
# How far a pressure packs a soil is the one-dimensional compression line of soil mechanics: the void ratio falls by
# the compression index for each tenfold rise in pressure, and does not come back when the pressure goes. The fall starts at
# the greatest pressure the soil has carried before: its own weight, or more near the grade, where feet, rain and drying
# have pressed it (without that, a car would leave an 8 cm rut in a lawn). Where the numbers come from (`packing_settings`):
#   - natural void ratio, grain density, friction and cohesion: this project's own soil table, material_physics.AGGREGATES;
#   - compression index: Hough (1957), Cc = 0.30 (e0 - 0.27), which surveys of such relations list for silty clays. It
#     is a fine-soil relation: for sand it is used without a source of its own;
#   - the pressure carried before: the one with which that index gives the strain measured on about 930 cores of Danish sandy
#     and loamy topsoil (Schjonning 2023, Soil & Tillage Research 227, 105589, equation 6), read at 120 kPa for the soil's
#     own density at field capacity. The cores held 4 to 16 % clay and were loaded with 30 to 180 kPa: the pond liner
#     clay is outside what was measured;
#   - densest state: the top of the Standard Proctor maximum dry density range, UFC 3-220-01N table 8-3.1;
#   - what a wall can press with: the Rankine-Bell passive earth pressure, and the soil it presses: the passive wedge,
#     whose plane rises from the wall's foot at 45 - phi/2 degrees;
#   - what a wheel presses with at a depth: Boussinesq's stress under the middle of a round, evenly loaded patch.
# These laws are written and checked as symbols. compile_excavation_water does not build them and no row calls them yet.
PROCTOR_DENSEST_KG_M3 = {"SW": 2080., "SM": 2000., "ML": 1920., "CL": 1920., "CH": 1680.}

WALL_PRESS_INPUTS = ("resting_pa", "friction_rad", "cohesion_pa", "distance_m", "rise_m", "cell_m")
WALL_PRESS_OUTPUTS = ("pressure_pa", "reach")
WHEEL_PRESS_INPUTS = ("resting_pa", "contact_pa", "contact_radius_m", "depth_m")
WHEEL_PRESS_OUTPUTS = ("pressure_pa",)
PACKING_INPUTS = ("solid", "packing", "room", "settle", "reach", "pressure_pa", "resting_pa", "past_pa",
                  "void_ratio", "compression_index", "densest_void_ratio", "water_l", "cell_l")
PACKING_OUTPUTS = ("solid_next", "packing_next", "pushed_on", "water_next_l", "water_on_l", "height")


def wall_press():
    """The most a wall can press a cell with before the soil shears and rises, and how much of the cell it reaches.

    `resting_pa` is the weight of the ground above the cell's middle, `distance_m` its middle's distance from the wall's
    face, `rise_m` its middle's height above the wall's foot."""
    resting, friction, cohesion, distance, rise, cell = sp.symbols(WALL_PRESS_INPUTS, nonnegative=True)
    passive = (1 + sp.sin(friction)) / (1 - sp.sin(friction))
    wedge = rise * sp.sqrt(passive)                 # rise / tan(45 deg - phi / 2)
    return (sp.Eq(sp.Symbol("pressure_pa"), resting * passive + 2 * cohesion * sp.sqrt(passive)),
            sp.Eq(sp.Symbol("reach"), sp.Min(1, sp.Max(0, (wedge - distance) / cell + sp.Rational(1, 2)))))


def wheel_press():
    """The pressure at a depth under the middle of a wheel's contact patch, the ground's own weight included."""
    resting, contact, radius, depth = sp.symbols(WHEEL_PRESS_INPUTS, nonnegative=True)
    share = 1 - (depth**2 / (depth**2 + radius**2)) ** sp.Rational(3, 2)
    return (sp.Eq(sp.Symbol("pressure_pa"), resting + contact * share),)


def soil_packing():
    """Press one cell: it packs as far as it must and can, and hands on only the soil that still has no room.

    `room` is the share of the cell the soil may stand in (less than 1 where a wall has entered it); `solid` is the
    cell's own soil and what the cell before it handed on. `settle` is 1 under a wheel, where the pressure alone packs
    the cell, and 0 before a wall, where it packs only to make room."""
    (solid, packing, room, settle, reach, pressure, resting, past, natural, index, densest, water, cell) = sp.symbols(
        PACKING_INPUTS, nonnegative=True)
    epsilon = sp.Rational(1, 10**12)
    void_now = (1 + natural) / packing - 1
    line = natural - index * sp.log(sp.Max(pressure, 1) / sp.Max(resting, past, 1)) / sp.log(10)
    void_least = void_now - reach * sp.Max(0, void_now - sp.Max(line, densest))
    most = (1 + natural) / (1 + void_least)
    kept = sp.Min(solid, room * most)
    packed = sp.Max(packing, sp.Min(most, sp.Max(kept / sp.Max(room, epsilon), sp.Min(1, settle) * most)))
    pores = kept * cell * ((1 + natural) / packed - 1) / (1 + natural)
    held = sp.Min(water * kept / sp.Max(solid, epsilon), pores)
    values = (kept, packed, solid - kept, held, water - held, kept / packed)
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in zip(PACKING_OUTPUTS, values, strict=True))


def packing_settings(material):
    """A soil's numbers for the packing laws, from the project's soil table. Rock does not pack: it has no entry."""
    from math import radians

    from material_physics import AGGREGATES

    soil = AGGREGATES[material]
    void_ratio = soil.porosity / (1. - soil.porosity)
    grain = soil.dry_density_kg_m3 / (1. - soil.porosity)
    index = .30 * (void_ratio - .27)
    # equation 6: the strain at 120 kPa of the measured soils' median organic matter and clay, at 100 hPa
    strain = 1.02 * 10. ** (.677 + .00524 * 120. - 6.272 * .027 - 1.443 * soil.dry_density_kg_m3 / 1000.
                            - .392 * 2. + .408 * 2. * .107)
    return {"dry_density_kg_m3": soil.dry_density_kg_m3, "void_ratio": void_ratio,
            "compression_index": index, "past_pa": 120e3 / 10. ** (strain * (1. + void_ratio) / index),
            "densest_void_ratio": min(void_ratio, grain / PROCTOR_DENSEST_KG_M3[soil.uscs] - 1.),
            "friction_rad": radians(soil.friction_deg), "cohesion_pa": soil.cohesion_pa}


def compile_excavation_water(destination):
    """Build the AOT products used by the standalone property."""
    result = {}
    for name, law in (("balance", water_balance), ("collapse", wet_collapse), ("port", permeable_port)):
        row = _compile(law(), f"excavation_water_{name}", destination)
        result[name] = {"library": row.library_path.name, "entry": row.name,
                        "inputs": row.input_names, "outputs": row.output_names}
    return result
