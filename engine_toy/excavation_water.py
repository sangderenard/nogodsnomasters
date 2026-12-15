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


def compile_excavation_water(destination):
    """Build the AOT products used by the standalone property."""
    result = {}
    for name, law in (("balance", water_balance), ("collapse", wet_collapse), ("port", permeable_port)):
        row = _compile(law(), f"excavation_water_{name}", destination)
        result[name] = {"library": row.library_path.name, "entry": row.name,
                        "inputs": row.input_names, "outputs": row.output_names}
    return result
