"""Projectile numerical laws shared by Engine Sim and Nodus native law rows.

The Poncelet catalogue documents the terminal model's perforation,
presented area, ricochet, mushrooming and fluid work. The existing
Engine Sim bounds and empirical damage terms specialize those relations.
Collision geometry, classification, material ownership and puncture
bookkeeping remain with their existing owners.
"""
from functools import lru_cache
from pathlib import Path
import sys

import sympy as sp


def _symbols(names):
    return dict(zip(names.split(), sp.symbols(names, real=True)))


def _equations(values):
    return tuple(sp.Eq(sp.Symbol(name, real=True), value, evaluate=False)
                 for name, value in values.items())


def _catalogue(name, **bindings):
    import honorary_engine_equation_catalogue as catalogue

    expression = getattr(catalogue, name).rhs
    replacements = {symbol: bindings[str(symbol)] for symbol in expression.free_symbols
                    if str(symbol) in bindings}
    return expression.xreplace(replacements)


def _area(diameter, length, yaw):
    factor = _catalogue("eq_PO1_6", A_0=sp.Integer(1),
                        **{"s_{L/D}": sp.Max(1, length / diameter), "\\psi_{yaw}": yaw})
    return sp.pi * (diameter / 2)**2 * sp.Min(4, sp.Max(1, factor))


@lru_cache(maxsize=1)
def presented_area_equations():
    s = _symbols("diameter_m length_m yaw_rad")
    return _equations({"presented_area_m2": _area(*s.values())})


@lru_cache(maxsize=1)
def impact_equations():
    s = _symbols("mass_kg diameter_m length_m speed_m_s yaw_rad tumble_rad_s "
                 "hardness_pa integrity crossed_thickness_m incidence_cos incidence_angle_deg "
                 "target_toughness_j_m3 target_hardness_pa target_ductility target_ricochet_angle_deg "
                 "fluid_density_kg_m3 fluid_drag_coefficient fluid_pressure_pa fluid_path_m")
    mass, diameter, speed, yaw = (s[name] for name in
                                  ("mass_kg", "diameter_m", "speed_m_s", "yaw_rad"))
    thickness = sp.Max(0, s["crossed_thickness_m"]) / sp.Max(s["incidence_cos"], .15)
    angle = s["incidence_angle_deg"] * sp.pi / 180
    energy = mass * speed**2 / 2
    area = _area(diameter, s["length_m"], yaw)
    hardness_ratio = s["target_hardness_pa"] / sp.Max(s["hardness_pa"], 1e-9)
    drive = _catalogue("eq_PO3_1", **{
        "H_{target}": s["target_hardness_pa"], "H_{proj}": sp.Max(s["hardness_pa"], 1e-9),
        "v_n": speed * s["incidence_cos"], "v_{ref}": 800})
    diameter_factor = sp.Min(1.8, _catalogue("eq_PO3_2", **{
        "D_{p0}": 1, "k_{mush}": .28, "\\Pi_{def}": drive, "\\Pi_0": .15}))
    deformation = 1 + (diameter_factor - 1) * 1.5

    work = _catalogue("eq_PO1_3", **{
        "U_{tough}": s["target_toughness_j_m3"], "A_{pres}": area,
        "t_{plate}": thickness, "k_{def}": deformation, "\\theta_i": 0})
    normal_energy = _catalogue("eq_PO2_1", **{
        "E_{k}": energy, "\\theta_i": sp.acos(s["incidence_cos"])})
    critical = _catalogue("eq_PO2_3", **{
        "\\theta_{c0}": s["target_ricochet_angle_deg"], "k_{hard}": 8,
        "H_{proj}": sp.Max(s["hardness_pa"] / s["target_hardness_pa"], .25),
        "H_{target}": 1}) - sp.Min(10, sp.Abs(yaw) * 20)

    ricochet_spent = sp.Min(energy, sp.Max(work * .08, energy * .18))
    ricochet_integrity = sp.Max(0, s["integrity"] - .08 - .12 * sp.Min(1, drive))
    solid_spent = sp.Min(energy, work)
    remaining = sp.Max(0, energy - solid_spent)
    # Preserve the floor on the whole resistance from the traversal model.
    depth = _catalogue("eq_PO1_5", **{
        "E_{k}": energy,
        "U_{tough}": sp.Max(s["target_toughness_j_m3"] * area * deformation, 1e-12),
        "A_{pres}": 1, "k_{def}": 1})
    speed_after_solid = sp.sqrt(sp.Max(0, 2*remaining / sp.Max(mass, 1e-12)))
    drag_force = _catalogue("eq_PO4_1", **{
        "\\rho_{l}": s["fluid_density_kg_m3"],
        "C_{D;l}": s["fluid_drag_coefficient"], "A_{pres}": area, "v_{proj}": speed_after_solid})
    path = sp.Max(0, s["fluid_path_m"])
    fluid_work = _catalogue("eq_PO4_2", **{
        "F_{drag;l}": drag_force, "L_{fluid}": path, "A_{pres}": area,
        "p_{fluid}": sp.Max(101325, s["fluid_pressure_pa"]), "p_{atm}": 101325})
    fluid_energy = sp.Min(remaining, fluid_work)
    fluid_energy = sp.Piecewise((fluid_energy, (remaining > 0) & (path > 0)), (0, True))
    transit = thickness / sp.Max(speed, 1e-9)
    integrity_loss = sp.Min(.85, (solid_spent / sp.Max(energy, 1e-9))
                            * (.35 + .45 * (1 - s["target_ductility"]))
                            * sp.Max(.5, hardness_ratio))
    return _equations({
        "effective_thickness_m": thickness,
        "energy_before_j": energy,
        "work_required_j": work,
        "normal_energy_j": normal_energy,
        "critical_angle_deg": critical,
        "diameter_after_m": diameter * diameter_factor,
        "ricochet_energy_spent_j": ricochet_spent,
        "ricochet_speed_after_m_s": sp.sqrt(sp.Max(0, 2 * sp.Max(0, energy-ricochet_spent) / sp.Max(mass, 1e-12))),
        "ricochet_yaw_after_rad": sp.Min(sp.pi/2, sp.Abs(yaw) + sp.pi/9),
        "ricochet_integrity_after": ricochet_integrity,
        "penetration_partial_depth_m": depth,
        "solid_energy_spent_j": solid_spent,
        "fluid_energy_spent_j": fluid_energy,
        "penetration_speed_after_m_s": sp.sqrt(sp.Max(0, 2*(remaining-fluid_energy) / sp.Max(mass, 1e-12))),
        "penetration_yaw_after_rad": sp.Min(sp.pi/2, sp.Abs(yaw + s["tumble_rad_s"]*transit)
                                           + angle*integrity_loss*.15),
        "penetration_tumble_after_rad_s": s["tumble_rad_s"] + angle*integrity_loss*50,
        "penetration_integrity_after": sp.Max(0, s["integrity"] - integrity_loss),
    })


@lru_cache(maxsize=1)
def tumble_equations():
    s = _symbols("dt_s mass_kg diameter_m length_m speed_m_s yaw_rad tumble_rad_s "
                 "fluid_density_kg_m3 fluid_drag_coefficient")
    elapsed = sp.Max(0, s["dt_s"])
    area = _area(s["diameter_m"], s["length_m"], s["yaw_rad"])
    # Exact integration of the catalogue's eq_PO4_3 quadratic-drag ODE:
    # evaluate its -dv/dt at unit speed to obtain k in dv/dt = -k v².
    from honorary_engine_equation_catalogue import eq_PO4_3

    velocity_function = next(iter(eq_PO4_3.rhs.atoms(sp.Function)))
    drag_k = -_catalogue("eq_PO4_3", **{
        "\\rho_{l}": s["fluid_density_kg_m3"], "C_{D;l}": s["fluid_drag_coefficient"],
        "A_{pres}": area, "m_p": sp.Max(s["mass_kg"], 1e-12)}).xreplace({velocity_function: 1})
    speed = s["speed_m_s"]
    yaw = s["yaw_rad"] + s["tumble_rad_s"] * elapsed
    return _equations({
        "speed_next_m_s": sp.Piecewise((speed / (1 + drag_k * speed * elapsed),
                                       (speed > 0) & (elapsed > 0)), (speed, True)),
        "yaw_next_rad": sp.Mod(yaw, sp.pi),
    })


@lru_cache(maxsize=None)
def _scalar(equations):
    arguments = tuple(sorted(set().union(*(eq.rhs.free_symbols for eq in equations)), key=str))
    output_names = tuple(str(eq.lhs) for eq in equations)
    fn = sp.lambdify(arguments, [eq.rhs for eq in equations], modules="math", cse=True)
    return tuple(map(str, arguments)), output_names, fn


def scalar(equations, **values):
    """The existing scalar simulation evaluates the same authored equations."""
    input_names, output_names, fn = _scalar(equations)
    return dict(zip(output_names, fn(*(values[name] for name in input_names))))


def trajectory_equations():
    from symbolic_parts import symbolic_trajectory_equations
    return symbolic_trajectory_equations()[0]


LAWS = {
    "projectile_trajectory_step": trajectory_equations,
    "projectile_impact": impact_equations,
    "projectile_tumble_step": tumble_equations,
    "projectile_presented_area": presented_area_equations,
}


def compile_law(name, destination, batch=1):
    """One native batch product, built through the existing Nodus law-row lane."""
    turing_root = Path(__file__).resolve().parents[1] / "turing"
    if str(turing_root) not in sys.path:
        sys.path.insert(0, str(turing_root))
    from tools.build_law_nodus_row import build

    equations = LAWS[name]()
    inputs = sorted({str(symbol) for eq in equations for symbol in eq.rhs.free_symbols})
    return build(name, equations, {}, inputs, {}, Path(destination), batch=batch)
