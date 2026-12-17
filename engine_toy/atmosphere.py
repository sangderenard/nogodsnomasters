"""The heavens' atmosphere board: the sky's radiance in any direction, and the sun's light at the ground.

A planet of radius 6360 km under an atmosphere 60 km deep, seen from 2 m above the ground. Single scattering,
integrated along the view ray with the sun's transmittance to each sample (Nishita 1993; the constants are
Bruneton's 2017 reference model):

    Rayleigh   scattering 5.802, 13.558, 33.1 per 10^6 m (680, 550, 440 nm), scale height 8 km,
               phase 3/(16 pi) (1 + nu^2)
    Mie        aerosol scattering 3.996e-6 /m, extinction 4.440e-6 /m (both times the aerosol amount),
               scale height 1.2 km, Henyey-Greenstein phase with g = 0.8
    ozone      absorption 0.650, 1.881, 0.085 per 10^6 m, a tent 30 km wide centred at 25 km

The sky law is the integrand of the view ray at one point: the fraction s of the way along the ray. Every other
input is a cosine, so the law needs no frame: mu the view direction's elevation sine (its y in a y-up frame), mu_s
the sun's, nu the cosine between the view direction and the sun. At that point it gives

    ray_m           the view ray's length: to the ground if it meets it, else to the top of the atmosphere
    scatter_*       the light scattered toward the observer per metre of ray, per unit of the sun's irradiance at
                    the top of the atmosphere: the sun's transmittance to the point (LIGHT_STEPS midpoint steps,
                    zero in the planet's shadow) times the two scatterings and their phase functions
    extinction_*    the extinction per metre there
    ground_*        the radiance of the ground where the ray ends (albedo 0.3, Lambertian, lit by the sun's light
                    reaching it), before the view path's attenuation; zero if the ray reaches the sky

`radiance` integrates it along the ray: a midpoint sum of VIEW_STEPS steps, each step's in-scattering attenuated by
the optical depth to its middle, then the ground attenuated by the whole path. The heavens' atmosphere board
integrates the same way. The integration is the board's (a runner integrating its law), so the law stays one
point's physics: written out over the whole ray, each step's optical depth repeats every earlier step's and the
law grows with the square of the step count.

The sunlight law gives the sun's transmittance from the top of the atmosphere to the observer (the colour the
sun's light arrives with) from mu_s alone.
"""

from dataclasses import asdict
from pathlib import Path

import sympy as sp

import pcb


NAME = "sky"
SUN_NAME = "sunlight"
INPUTS = ("mu", "mu_s", "nu", "aerosol", "s")
OUTPUTS = ("ray_m", "scatter_r", "scatter_g", "scatter_b", "extinction_r", "extinction_g", "extinction_b",
           "ground_r", "ground_g", "ground_b")
SUN_INPUTS = ("mu_s", "aerosol")
SUN_OUTPUTS = ("sun_r", "sun_g", "sun_b")
SIGNAL = pcb.Signal("f64", rate_hz=4., meaning="Atmosphere scalar")

GROUND_M = 6_360_000.
TOP_M = 6_420_000.
OBSERVER_M = GROUND_M + 2.
RAYLEIGH = (5.802e-6, 13.558e-6, 33.1e-6)
RAYLEIGH_HEIGHT_M = 8_000.
MIE_SCATTERING = 3.996e-6
MIE_EXTINCTION = 4.440e-6
MIE_HEIGHT_M = 1_200.
MIE_G = 0.8
OZONE = (0.650e-6, 1.881e-6, 0.085e-6)
OZONE_CENTRE_M = 25_000.
OZONE_HALF_WIDTH_M = 15_000.
GROUND_ALBEDO = 0.3
VIEW_STEPS = 8
LIGHT_STEPS = 4


def _altitude(radius_squared_minus_ground, radius):
    """Altitude from r^2 - R^2 without subtracting the planet's radius from a radius: (r^2 - R^2) / (r + R).
    Written so the law holds no 6.36e6-metre constant inside an exponent (SymPy would fold it out as exp(795))."""
    return radius_squared_minus_ground / (radius + GROUND_M)


def _densities(altitude):
    rayleigh = sp.exp(-altitude / RAYLEIGH_HEIGHT_M)
    mie = sp.exp(-altitude / MIE_HEIGHT_M)
    ozone = sp.Max(0, 1 - sp.Abs(altitude - OZONE_CENTRE_M) / OZONE_HALF_WIDTH_M)
    return rayleigh, mie, ozone


def _extinction(densities, aerosol, channel):
    rayleigh, mie, ozone = densities
    return RAYLEIGH[channel] * rayleigh + MIE_EXTINCTION * aerosol * mie + OZONE[channel] * ozone


def _to_top(radius, cosine):
    """The distance from a point at `radius` along a ray at zenith cosine `cosine` to the top of the atmosphere."""
    return -radius * cosine + sp.sqrt(sp.Max(0, radius**2 * cosine**2 - radius**2 + TOP_M**2))


def _transmittance(radius, altitude, cosine, aerosol):
    """Transmittance per channel from a point (its radius and altitude) to the top of the atmosphere along a ray;
    zero if the ray meets the ground (the point is in the planet's shadow)."""
    length = _to_top(radius, cosine)
    step = length / LIGHT_STEPS
    above = altitude * (radius + GROUND_M)      # r^2 - R^2 at the point
    depth = [0, 0, 0]
    for k in range(LIGHT_STEPS):
        s = (k + sp.Rational(1, 2)) * step
        squared = above + 2 * radius * s * cosine + s**2
        densities = _densities(_altitude(squared, sp.sqrt(squared + GROUND_M**2)))
        for channel in range(3):
            depth[channel] += _extinction(densities, aerosol, channel) * step
    shadowed = sp.And(cosine < 0, radius**2 * cosine**2 - above > 0)
    return [sp.Piecewise((0, shadowed), (sp.exp(-d), True)) for d in depth]


def equations():
    mu, mu_s, nu, aerosol, fraction = sp.symbols(INPUTS, real=True)
    r0 = OBSERVER_M
    r0_above = (OBSERVER_M - GROUND_M) * (OBSERVER_M + GROUND_M)      # r0^2 - R^2, exactly
    # Where the view ray ends: the ground if it meets it, else the top of the atmosphere.
    ground_discriminant = r0**2 * mu**2 - r0_above
    hits_ground = sp.And(mu < 0, ground_discriminant > 0)
    to_ground = -r0 * mu - sp.sqrt(sp.Max(0, ground_discriminant))
    length = sp.Piecewise((to_ground, hits_ground), (_to_top(r0, mu), True))
    rayleigh_phase = 3 / (16 * sp.pi) * (1 + nu**2)
    mie_phase = (1 - MIE_G**2) / (4 * sp.pi * (1 + MIE_G**2 - 2 * MIE_G * nu) ** sp.Rational(3, 2))
    # The point a fraction of the way along the view ray.
    t = fraction * length
    squared = r0_above + 2 * r0 * t * mu + t**2
    radius = sp.sqrt(squared + GROUND_M**2)
    altitude = _altitude(squared, radius)
    sun_cosine = (r0 * mu_s + t * nu) / radius
    densities = _densities(altitude)
    to_sun = _transmittance(radius, altitude, sun_cosine, aerosol)
    scatter = [to_sun[c] * (RAYLEIGH[c] * densities[0] * rayleigh_phase
                            + MIE_SCATTERING * aerosol * densities[1] * mie_phase) for c in range(3)]
    extinction = [_extinction(densities, aerosol, c) for c in range(3)]
    # The ground where the view ray meets it: Lambertian, lit by the sun's light reaching it.
    end_radius = sp.sqrt(r0_above + 2 * r0 * length * mu + length**2 + GROUND_M**2)
    end_cosine = (r0 * mu_s + length * nu) / end_radius
    ground_sun = _transmittance(sp.Float(GROUND_M + 1), sp.Float(1), end_cosine, aerosol)
    ground = [sp.Piecewise((GROUND_ALBEDO / sp.pi * sp.Max(0, end_cosine) * ground_sun[c], hits_ground), (0, True))
              for c in range(3)]
    values = [length, *scatter, *extinction, *ground]
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in zip(OUTPUTS, values, strict=True))


def radiance(law, mu, mu_s, nu, aerosol=1., steps=VIEW_STEPS):
    """The sky's radiance along one view direction, from the sky law `law` (any callable of INPUTS returning
    OUTPUTS): the midpoint sum the heavens' atmosphere board makes."""
    import math

    total, depth = [0., 0., 0.], [0., 0., 0.]
    ground = (0., 0., 0.)
    for k in range(steps):
        ray, *rest = law(mu, mu_s, nu, aerosol, (k + .5) / steps)
        scatter, extinction, ground = rest[0:3], rest[3:6], rest[6:9]
        step = ray / steps
        for c in range(3):
            total[c] += math.exp(-(depth[c] + extinction[c] * step / 2)) * scatter[c] * step
            depth[c] += extinction[c] * step
    return [total[c] + math.exp(-depth[c]) * ground[c] for c in range(3)]


def sun_equations():
    mu_s, aerosol = sp.symbols(SUN_INPUTS, real=True)
    light = _transmittance(sp.Float(OBSERVER_M), sp.Float(OBSERVER_M - GROUND_M), mu_s, aerosol)
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in zip(SUN_OUTPUTS, light, strict=True))


def machine():
    chips = [pcb.Chip("sky", "sympy", tuple(pcb.Pin(pin, direction, SIGNAL) for direction, pins in
                                            (("in", INPUTS), ("out", OUTPUTS)) for pin in pins),
                      source="atmosphere:equations", settings={"entry": NAME}),
             pcb.Chip("sunlight", "sympy", tuple(pcb.Pin(pin, direction, SIGNAL) for direction, pins in
                                                 (("in", SUN_INPUTS), ("out", SUN_OUTPUTS)) for pin in pins),
                      source="atmosphere:sun_equations", settings={"entry": SUN_NAME})]
    connectors = [pcb.Connector(f"{chip.name}_{pin.name}", f"{chip.name}.{pin.name}", kind="board-header")
                  for chip in chips for pin in chip.pins]
    board = pcb.Machine("heavens-atmosphere", [pcb.Board("main", chips)], connectors, klass="normal")
    pcb.plan(pcb.Bench([board]))
    return board


def build(directory, chips=("sky", "sunlight")):
    """The atmosphere's native law tables, by chip: the sky's integrand and the sun's transmittance."""
    from bench_canvas import bench_canvas
    from src.compiler.machine_product import write_machine_origin
    from tools.build_machine_table import build as build_table

    directory = Path(directory)
    board = machine()
    schedule = pcb.schedule(board)
    tables = {}
    for chip_name, law_name, inputs, outputs, law in (("sky", NAME, INPUTS, OUTPUTS, equations),
                                                      ("sunlight", SUN_NAME, SUN_INPUTS, SUN_OUTPUTS, sun_equations)):
        if chip_name not in chips:
            continue
        kind = f"heavens-{chip_name}"
        sockets = {pin: {"flow": flow, "column": pin} for flow, pins in (("in", inputs), ("out", outputs))
                   for pin in pins}
        instances = {kind: kind}
        canvas, contacts, modules = bench_canvas({"instances": instances,
            "sockets": {f"{kind}/{name}": {**socket, "placement": kind} for name, socket in sockets.items()},
            "steps": [{"key": law_name, "placement": kind}]}, [])
        spec = {"stages": [{"stage": law_name, "run": "sample"}], "state": {}, "sockets": sockets,
                "parameters": {}, "schedule": {"class": schedule.klass, "period_s": schedule.period_s,
                                               "deadline_s": schedule.deadline_s}}
        origin = directory / chip_name / "origin"
        write_machine_origin(origin, identity=kind, label=f"Heavens {chip_name}", frame=1, canvas=canvas,
                             contacts=contacts, modules=modules, kinds={kind: spec}, laws={(kind, law_name): law()},
                             instances=instances, settings={}, model={"pcb_machine": asdict(board)}, views=[])
        tables[chip_name] = build_table(origin, kind, directory / chip_name / "native", rate=SIGNAL.rate_hz)
    return tables
