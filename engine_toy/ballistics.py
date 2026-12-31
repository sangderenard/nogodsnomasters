"""Fast deterministic terminal-ballistics rules for engine impacts.

The model is intentionally compact rather than empirical ammunition-table
fitting. It preserves the useful physical relationships needed by the engine
simulation: kinetic energy and momentum, impact obliquity, yaw/tumble,
projected area, target strength/ductility, projectile deformation, and drag
through a contained fluid.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
import math
from typing import Sequence


ATMOSPHERIC_PRESSURE_PA = 101_325.0


class DamageMode(str, Enum):
    DENT = "dent"
    CRATER = "crater"
    PUNCTURE = "puncture"
    SPALLING_PUNCTURE = "spalling-puncture"
    RICOCHET = "ricochet"


@dataclass(frozen=True)
class MaterialProfile:
    toughness_j_m3: float
    yield_strength_pa: float
    hardness_pa: float
    density_kg_m3: float
    ductility: float
    ricochet_angle_deg: float
    shell_wall_m: float | None = None


@dataclass(frozen=True)
class FluidLayer:
    name: str
    density_kg_m3: float
    pressure_pa: float = ATMOSPHERIC_PRESSURE_PA
    drag_coefficient: float = 0.8


@dataclass(frozen=True)
class ProjectileState:
    mass_kg: float
    diameter_m: float
    speed_m_s: float
    direction: tuple[float, float, float]
    length_m: float
    yaw_rad: float = 0.0
    tumble_rad_s: float = 0.0
    hardness_pa: float = 1.2e9
    integrity: float = 1.0

    @classmethod
    def from_energy(
        cls,
        energy_j: float,
        diameter_m: float,
        *,
        mass_kg: float = 0.0095,
        direction: Sequence[float] = (1.0, 0.0, 0.0),
        yaw_rad: float = 0.0,
        tumble_rad_s: float = 0.0,
    ) -> "ProjectileState":
        mass = max(float(mass_kg), 1e-9)
        speed = math.sqrt(max(0.0, 2.0 * float(energy_j) / mass))
        return cls(
            mass_kg=mass,
            diameter_m=max(float(diameter_m), 1e-6),
            speed_m_s=speed,
            direction=_unit(direction),
            length_m=max(float(diameter_m) * 3.5, 1e-6),
            yaw_rad=float(yaw_rad),
            tumble_rad_s=float(tumble_rad_s),
        )

    @property
    def energy_j(self) -> float:
        return 0.5 * self.mass_kg * self.speed_m_s * self.speed_m_s

    @property
    def momentum_kg_m_s(self) -> float:
        return self.mass_kg * self.speed_m_s

    @property
    def presented_area_m2(self) -> float:
        from projectile_laws import presented_area_equations, scalar

        return scalar(presented_area_equations(), diameter_m=self.diameter_m,
                      length_m=self.length_m, yaw_rad=self.yaw_rad)["presented_area_m2"]


@dataclass(frozen=True)
class ImpactResult:
    mode: DamageMode
    perforated: bool
    ricocheted: bool
    incidence_angle_deg: float
    effective_thickness_m: float
    penetration_depth_m: float
    energy_before_j: float
    energy_spent_j: float
    fluid_energy_spent_j: float
    speed_before_m_s: float
    speed_after_m_s: float
    diameter_after_m: float
    yaw_after_rad: float
    integrity_after: float
    projectile_disrupted: bool
    projectile_after: ProjectileState


MATERIAL_PROFILES: dict[str, MaterialProfile] = {
    # CANVAS IS NOT A WALL. A proofed cotton or polyester shelter keeps
    # weather off equipment and stops nothing else: a round crosses it
    # having lost effectively none of its energy, and what it leaves is
    # a TEAR that runs, not a neat hole that stays the size of the
    # projectile. Toughness three orders below sheet steel is the point
    # of the material, not an approximation of one -- an enclosure like
    # this is cover from rain and from being seen, and from nothing at
    # all that is being shot at it.
    "canvas": MaterialProfile(2.0e6, 30e6, 4.0e6, 380.0, 0.95, 88.0, 0.0006),
    "flame": MaterialProfile(1.0e3, 1.0e3, 1.0e3, 0.8, 1.0, 90.0),
    "smoke": MaterialProfile(1.0e3, 1.0e3, 1.0e3, 1.2, 1.0, 90.0),
    "cover": MaterialProfile(0.4e9, 180e6, 0.7e9, 2700.0, 0.75, 68.0, 0.0015),
    "intake": MaterialProfile(0.3e9, 160e6, 0.6e9, 2700.0, 0.70, 67.0, 0.0030),
    "fuel": MaterialProfile(0.8e9, 220e6, 0.9e9, 7800.0, 0.70, 66.0, 0.0015),
    "lube": MaterialProfile(0.8e9, 220e6, 0.9e9, 7800.0, 0.70, 66.0, 0.0020),
    "ignition": MaterialProfile(0.2e9, 80e6, 0.3e9, 1600.0, 0.65, 70.0, 0.0010),
    "exhaust": MaterialProfile(0.9e9, 260e6, 1.0e9, 7800.0, 0.55, 64.0, 0.0025),
    "head": MaterialProfile(2.2e9, 240e6, 0.9e9, 2700.0, 0.35, 62.0, 0.0100),
    "piston": MaterialProfile(1.8e9, 260e6, 1.0e9, 2700.0, 0.45, 62.0),
    "case": MaterialProfile(2.5e9, 300e6, 1.4e9, 7100.0, 0.25, 58.0, 0.0060),
    "cylinder": MaterialProfile(2.5e9, 300e6, 1.4e9, 7100.0, 0.25, 58.0, 0.0080),
    "casting_port": MaterialProfile(2.0e9, 280e6, 1.2e9, 6500.0, 0.30, 60.0),
    "intake_port": MaterialProfile(2.0e9, 240e6, 0.9e9, 2700.0, 0.35, 62.0),
    "exhaust_port": MaterialProfile(2.0e9, 280e6, 1.2e9, 6500.0, 0.30, 60.0),
    "rod": MaterialProfile(5.0e9, 700e6, 2.2e9, 7850.0, 0.45, 55.0),
    "crank": MaterialProfile(6.0e9, 850e6, 2.6e9, 7850.0, 0.38, 53.0),
    "valve": MaterialProfile(6.0e9, 900e6, 2.8e9, 7900.0, 0.30, 52.0),
    "cam": MaterialProfile(5.0e9, 750e6, 2.5e9, 7800.0, 0.30, 54.0),
    "spring": MaterialProfile(3.0e9, 1000e6, 3.0e9, 7800.0, 0.55, 50.0),
    "follower": MaterialProfile(4.0e9, 650e6, 2.2e9, 7800.0, 0.40, 55.0),
    "rotor": MaterialProfile(4.0e9, 550e6, 1.8e9, 7600.0, 0.35, 56.0),
    "other": MaterialProfile(1.0e9, 250e6, 1.0e9, 5000.0, 0.40, 62.0, 0.0030),
}

_PROFILE_ALIASES = {
    "igniter": ("other", 1.0e9),
    "injector": ("case", 2.0e9),
    "expander_port": ("case", 2.0e9),
    "air_filter": ("cover", 0.08e9),
    "throttle_plate": ("follower", 1.5e9),
    "throttle_body": ("intake", 0.7e9),
    "magneto": ("cover", 0.5e9),
    "compression_brake": ("case", 2.5e9),
    "pneumatic": ("fuel", 1.2e9),
    "mount": ("other", 0.12e9),
    "pulley": ("follower", 3.0e9),
    "damper": ("follower", 2.0e9),
    "starter": ("case", 1.8e9),
    "coolant_gear": ("cover", 0.35e9),
    "egr": ("exhaust", 1.1e9),
    "pcv": ("cover", 0.15e9),
    "housing": ("case", 1.8e9),
    "blower": ("head", 1.4e9),
    "burst_panel": ("cover", 0.25e9),
    "blower_pulley": ("follower", 3.0e9),
    "charge_side": ("head", 1.2e9),
    "hot_side": ("case", 2.0e9),
    "barrel_valve": ("follower", 2.0e9),
    "prop_drive": ("crank", 5.0e9),
    "governor": ("follower", 2.0e9),
    "injection_pump": ("case", 2.5e9),
    "oil_cooler": ("cover", 0.5e9),
    "cooling_tin": ("cover", 0.25e9),
    "gas_path": ("head", 2.0e9),
    "turbine_accessory": ("case", 1.8e9),
    "drive_unit": ("case", 2.5e9),
    "power_electronics": ("cover", 0.45e9),
    "boiler": ("case", 3.0e9),
    "plant_fittings": ("follower", 2.0e9),
    "otto_mechanism": ("follower", 2.0e9),
    "small_engine_kit": ("case", 1.2e9),
    "transaxle": ("case", 2.5e9),
    "halfshaft": ("crank", 5.0e9),
}
for _name, (_base, _toughness) in _PROFILE_ALIASES.items():
    MATERIAL_PROFILES[_name] = replace(MATERIAL_PROFILES[_base], toughness_j_m3=_toughness)


# ---------------------------------------------------------------------
# MACHINE MATERIALS. Everything above is keyed by the render row an
# ENGINE part draws with, which is why a turret's armour reported as
# "other" and was stopped by a default: the profiles simply had no row
# for it. These are the same kind of entry for the materials machines
# (machines.py, turret_production.py) actually declare.
#
# The numbers are ordinary published ones for the alloys concerned, and
# the relationships between them are the point:
#
#   RHA (rolled homogeneous armour) is not remarkable steel. Its yield
#   is a little over twice mild plate and its toughness about three
#   times -- armour works by being THICK and SLOPED far more than by
#   being exotic, which is why the ricochet angle matters as much as
#   the toughness.
#
#   Gun steel is harder and stronger than armour but LESS tough: it is
#   built to contain pressure and resist erosion, not to absorb a hit.
#   A barrel is a bad place to be shot.
#
#   Cast iron is stiff, cheap and brittle -- high hardness, low
#   ductility -- so it cracks rather than dents, which is exactly how a
#   holed pump housing behaves.
#
#   Aluminium tanks and covers are a third the density and a fraction
#   of the toughness: they stop very little, and their value is that
#   they are light.
MATERIAL_PROFILES.update({
    "armour": MaterialProfile(
        toughness_j_m3=3_400e6, yield_strength_pa=1_100e6, hardness_pa=3.6e9,
        density_kg_m3=7850.0, ductility=0.12, ricochet_angle_deg=42.0,
        shell_wall_m=0.020),
    "gun_steel": MaterialProfile(
        toughness_j_m3=2_600e6, yield_strength_pa=1_250e6, hardness_pa=4.1e9,
        density_kg_m3=7850.0, ductility=0.08, ricochet_angle_deg=50.0),
    "hardened": MaterialProfile(
        toughness_j_m3=3_000e6, yield_strength_pa=950e6, hardness_pa=3.2e9,
        density_kg_m3=7850.0, ductility=0.10, ricochet_angle_deg=52.0),
    "plate": MaterialProfile(
        toughness_j_m3=1_600e6, yield_strength_pa=350e6, hardness_pa=1.4e9,
        density_kg_m3=7850.0, ductility=0.22, ricochet_angle_deg=58.0,
        shell_wall_m=0.008),
    "pressed": MaterialProfile(
        toughness_j_m3=1_200e6, yield_strength_pa=300e6, hardness_pa=1.2e9,
        density_kg_m3=7850.0, ductility=0.26, ricochet_angle_deg=62.0,
        shell_wall_m=0.004),
    "cast_iron": MaterialProfile(
        toughness_j_m3=700e6, yield_strength_pa=250e6, hardness_pa=2.0e9,
        density_kg_m3=7100.0, ductility=0.02, ricochet_angle_deg=58.0),
    "pipe": MaterialProfile(
        toughness_j_m3=1_400e6, yield_strength_pa=310e6, hardness_pa=1.3e9,
        density_kg_m3=7850.0, ductility=0.24, ricochet_angle_deg=60.0,
        shell_wall_m=0.003),
    "shaft": MaterialProfile(
        toughness_j_m3=4_200e6, yield_strength_pa=850e6, hardness_pa=2.8e9,
        density_kg_m3=7850.0, ductility=0.16, ricochet_angle_deg=53.0),
    "airline": MaterialProfile(
        toughness_j_m3=160e6, yield_strength_pa=60e6, hardness_pa=0.12e9,
        density_kg_m3=1150.0, ductility=0.60, ricochet_angle_deg=74.0,
        shell_wall_m=0.0015),
    "leak_gear_oil": MaterialProfile(
        toughness_j_m3=1e6, yield_strength_pa=1e5, hardness_pa=1e6,
        density_kg_m3=900.0, ductility=1.0, ricochet_angle_deg=88.0),
})

# Fictional avatar calibration. Its bulk carrier is the already authored
# elastomer; the existing flexible canvas damage thresholds supply the
# game response. Unlike the canvas enclosure, the avatar is a bulk material.
# These are game material values, not biological or clinical measurements.
from material_physics import SUBSTANCES as _STOCK_SUBSTANCES
_avatar_substance = _STOCK_SUBSTANCES["elastomer"]
MATERIAL_PROFILES["avatar_sim_tissue"] = replace(
    MATERIAL_PROFILES["canvas"],
    density_kg_m3=_avatar_substance.density_kg_m3,
    yield_strength_pa=_avatar_substance.yield_pa,
    shell_wall_m=None,
)

# What a DECLARED material is called, versus the render row it draws
# with. A part says "armour-plate"; the mesh draws it as "armour"; the
# ballistics looks up "armour". One mapping, so the three can never
# drift apart.
DECLARED_MATERIAL_ROWS = {
    "armour-plate": "armour",
    "gun-steel": "gun_steel",
    "hardened-steel": "hardened",
    "steel-plate": "plate",
    "pressed-steel": "pressed",
    "cast-iron": "cast_iron",
    "steel-pipe": "pipe",
    "steel-shaft": "shaft",
    "nylon-airline": "airline",
    "avatar-sim-tissue": "avatar_sim_tissue",
}


def profile_for_declared(declared: str) -> MaterialProfile:
    """The physical profile behind a declared material name."""
    return material_profile(DECLARED_MATERIAL_ROWS.get(str(declared), str(declared)))


def declared_terminal_profile(declared: str):
    """Return the actual authored terminal profile, with its original identity.

    A live material query needs to distinguish an uncharacterized material from
    the deliberately authored ``other`` material row.
    """
    key=DECLARED_MATERIAL_ROWS.get(str(declared),str(declared))
    profile=MATERIAL_PROFILES.get(key)
    return (key,profile) if profile is not None else None


def mass_of(declared: str, volume_m3: float, *, hollow_fraction: float = 0.0) -> float:
    """Mass from geometry and material, rather than a number somebody
    typed.

    `hollow_fraction` is how much of the envelope is air: a tank, a
    tube or a shell is mostly empty, and treating it as solid steel
    gives a mount that weighs more than a car. Declaring the fraction
    keeps the estimate honest without needing a wall-by-wall model."""
    profile = profile_for_declared(declared)
    solid = max(0.0, float(volume_m3)) * max(0.0, 1.0 - float(hollow_fraction))
    return solid * profile.density_kg_m3


def material_profile(name: str, toughness_override_j_m3: float | None = None) -> MaterialProfile:
    profile = MATERIAL_PROFILES.get(name)
    if profile is None:
        profile = replace(MATERIAL_PROFILES["other"], shell_wall_m=None)
    if toughness_override_j_m3 is None:
        return profile
    return replace(profile, toughness_j_m3=max(float(toughness_override_j_m3), 1e-9))


def resisting_thickness_columns(crossed_m: float, has_shell: bool, shell_wall_m: float) -> float:
    crossed = max(0.0, float(crossed_m))
    if not has_shell:
        return crossed
    return min(crossed, 2.0 * shell_wall_m)


def resisting_thickness(profile: MaterialProfile, crossed_m: float) -> float:
    return resisting_thickness_columns(
        crossed_m, profile.shell_wall_m is not None, profile.shell_wall_m or 0.0)


def impact_path_lengths(crossed_m: float, incidence_cos: float,
                        has_shell: bool, shell_wall_m: float) -> tuple[float, float]:
    """The traversal's solid normal thickness and remaining fluid path."""
    normal_crossed_m = crossed_m * incidence_cos
    normal_resisting_m = resisting_thickness_columns(normal_crossed_m, has_shell, shell_wall_m)
    fluid_path_m = max(0.0, crossed_m - normal_resisting_m / incidence_cos)
    return normal_resisting_m, fluid_path_m


def impact_incidence(direction: Sequence[float], surface_normal: Sequence[float]) -> tuple[float, float]:
    incidence_cos = min(1.0, max(0.0, abs(_dot(_unit(direction), _unit(surface_normal)))))
    return incidence_cos, math.acos(incidence_cos) * (180.0 / math.pi)


def impact_direction_after(direction: Sequence[float], surface_normal: Sequence[float],
                           ricocheted: bool) -> Sequence[float]:
    return _reflect(_unit(direction), _unit(surface_normal)) if ricocheted else direction


def resolve_impact(
    projectile: ProjectileState,
    target: MaterialProfile,
    crossed_thickness_m: float,
    surface_normal: Sequence[float],
    *,
    fluid: FluidLayer | None = None,
    fluid_path_m: float = 0.0,
) -> ImpactResult:
    """Resolve one wall traversal and return the next projectile state."""
    incidence_cos, incidence_angle = impact_incidence(projectile.direction, surface_normal)
    from projectile_laws import impact_equations, scalar

    values = scalar(
        impact_equations(),
        mass_kg=projectile.mass_kg, diameter_m=projectile.diameter_m,
        length_m=projectile.length_m, speed_m_s=projectile.speed_m_s,
        yaw_rad=projectile.yaw_rad, tumble_rad_s=projectile.tumble_rad_s,
        hardness_pa=projectile.hardness_pa, integrity=projectile.integrity,
        crossed_thickness_m=crossed_thickness_m, incidence_cos=incidence_cos,
        incidence_angle_deg=incidence_angle, target_toughness_j_m3=target.toughness_j_m3,
        target_hardness_pa=target.hardness_pa, target_ductility=target.ductility,
        target_ricochet_angle_deg=target.ricochet_angle_deg,
        fluid_density_kg_m3=fluid.density_kg_m3 if fluid else 0.0,
        fluid_drag_coefficient=fluid.drag_coefficient if fluid else 0.0,
        fluid_pressure_pa=fluid.pressure_pa if fluid else ATMOSPHERIC_PRESSURE_PA,
        fluid_path_m=fluid_path_m if fluid else 0.0,
    )
    return classify_impact(projectile, target, surface_normal, incidence_angle, values)


def impact_classification_columns(
    incidence_angle: float, critical_angle: float, normal_energy: float,
    work_required: float, energy_before: float, ductility: float,
    effective_thickness: float, partial_depth: float,
    ricochet_energy_spent: float, ricochet_speed: float, ricochet_yaw: float,
    ricochet_integrity: float, solid_energy_spent: float, fluid_energy: float,
    penetration_speed: float, penetration_yaw: float, penetration_tumble: float,
    penetration_integrity: float, tumble_before: float,
) -> tuple:
    """The authored terminal decision, exposed as numerical result columns.

    Mode codes follow DamageMode's declaration order. The same branch owns
    the energy, depth, velocity, yaw, tumble and integrity outcome.
    """
    ricocheted = incidence_angle >= critical_angle and normal_energy < work_required * 1.5
    if ricocheted:
        return (4, False, True, 0.0, ricochet_energy_spent, 0.0,
                ricochet_speed, ricochet_yaw, tumble_before,
                ricochet_integrity, ricochet_integrity <= 0.1)
    perforated = energy_before >= work_required
    penetration_depth = effective_thickness if perforated else partial_depth
    if perforated:
        mode = 3 if ductility < 0.35 and energy_before > work_required * 1.4 else 2
    else:
        mode = 1 if penetration_depth >= effective_thickness * 0.2 else 0
    return (mode, perforated, False, penetration_depth, solid_energy_spent + fluid_energy,
            fluid_energy, penetration_speed, penetration_yaw, penetration_tumble,
            penetration_integrity, penetration_integrity <= 0.1)


def classify_impact(projectile: ProjectileState, target: MaterialProfile,
                    surface_normal: Sequence[float], incidence_angle: float, values) -> ImpactResult:
    """Apply the existing damage decision to one completed numerical impact."""
    effective_thickness = values["effective_thickness_m"]
    energy_before = values["energy_before_j"]
    speed_before = projectile.speed_m_s
    diameter_after = values["diameter_after_m"]
    (mode, perforated, ricocheted, penetration_depth, energy_spent, fluid_energy,
     speed_after, yaw_after, tumble_after, integrity, disrupted) = impact_classification_columns(
        incidence_angle, values["critical_angle_deg"], values["normal_energy_j"],
        values["work_required_j"], energy_before, target.ductility,
        effective_thickness, values["penetration_partial_depth_m"],
        values["ricochet_energy_spent_j"], values["ricochet_speed_after_m_s"],
        values["ricochet_yaw_after_rad"], values["ricochet_integrity_after"],
        values["solid_energy_spent_j"], values["fluid_energy_spent_j"],
        values["penetration_speed_after_m_s"], values["penetration_yaw_after_rad"],
        values["penetration_tumble_after_rad_s"], values["penetration_integrity_after"],
        projectile.tumble_rad_s)
    direction = impact_direction_after(projectile.direction, surface_normal, ricocheted)
    after = replace(
        projectile, speed_m_s=speed_after, direction=direction,
        diameter_m=diameter_after, yaw_rad=yaw_after,
        tumble_rad_s=tumble_after, integrity=integrity,
    )
    return ImpactResult(
        mode=tuple(DamageMode)[mode],
        perforated=perforated,
        ricocheted=ricocheted,
        incidence_angle_deg=incidence_angle,
        effective_thickness_m=effective_thickness,
        penetration_depth_m=penetration_depth,
        energy_before_j=energy_before,
        energy_spent_j=energy_spent,
        fluid_energy_spent_j=fluid_energy,
        speed_before_m_s=speed_before,
        speed_after_m_s=after.speed_m_s,
        diameter_after_m=diameter_after,
        yaw_after_rad=yaw_after,
        integrity_after=integrity,
        projectile_disrupted=disrupted,
        projectile_after=after,
    )


def inferred_fluid(part: str, material: str, pressure_pa: float = ATMOSPHERIC_PRESSURE_PA) -> FluidLayer | None:
    lowered = part.lower()
    if "water_jacket" in lowered or "coolant" in lowered:
        return FluidLayer("coolant", 1050.0, pressure_pa, 0.85)
    if material == "lube" or "oil" in lowered:
        return FluidLayer("engine-oil", 850.0, pressure_pa, 1.2)
    if material == "fuel" or "fuel" in lowered:
        return FluidLayer("fuel", 760.0, pressure_pa, 0.9)
    if material == "pneumatic" or "air_reservoir" in lowered:
        return FluidLayer("compressed-air", 1.2 * pressure_pa / ATMOSPHERIC_PRESSURE_PA, pressure_pa, 0.6)
    if material in ("intake", "intake_port"):
        return FluidLayer("intake-gas", 1.2 * pressure_pa / ATMOSPHERIC_PRESSURE_PA, pressure_pa, 0.5)
    if material in ("exhaust", "exhaust_port"):
        return FluidLayer("exhaust-gas", 0.7 * pressure_pa / ATMOSPHERIC_PRESSURE_PA, pressure_pa, 0.6)
    return None


def advance_projectile(projectile: ProjectileState, dt: float, medium: FluidLayer | None = None) -> ProjectileState:
    """Advance yaw and quadratic fluid drag for one inexpensive time step."""
    from projectile_laws import scalar, tumble_equations

    values = scalar(
        tumble_equations(), dt_s=dt, mass_kg=projectile.mass_kg,
        diameter_m=projectile.diameter_m, length_m=projectile.length_m,
        speed_m_s=projectile.speed_m_s, yaw_rad=projectile.yaw_rad,
        tumble_rad_s=projectile.tumble_rad_s,
        fluid_density_kg_m3=medium.density_kg_m3 if medium else 0.0,
        fluid_drag_coefficient=medium.drag_coefficient if medium else 0.0,
    )
    return replace(projectile, speed_m_s=values["speed_next_m_s"],
                   yaw_rad=values["yaw_next_rad"])


def _speed_from_energy(energy_j: float, mass_kg: float) -> float:
    return math.sqrt(max(0.0, 2.0 * energy_j / max(mass_kg, 1e-12)))


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return float(a[0]) * float(b[0]) + float(a[1]) * float(b[1]) + float(a[2]) * float(b[2])


def _unit(value: Sequence[float]) -> tuple[float, float, float]:
    x, y, z = value
    x = float(x)
    y = float(y)
    z = float(z)
    norm = math.sqrt(x * x + y * y + z * z)
    if norm <= 1e-12:
        return (1.0, 0.0, 0.0)
    return (x / norm, y / norm, z / norm)


def _reflect(direction: Sequence[float], normal: Sequence[float]) -> tuple[float, float, float]:
    scale = 2.0 * _dot(direction, normal)
    return _unit((
        float(direction[0]) - scale * float(normal[0]),
        float(direction[1]) - scale * float(normal[1]),
        float(direction[2]) - scale * float(normal[2]),
    ))
