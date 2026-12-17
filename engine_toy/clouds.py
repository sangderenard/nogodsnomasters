"""The heavens' cloud board: a cloud layer over the property, lit by the sun and the sky.

One layer of cloud, its base 1500 m above the house. The board holds the field (a fractal noise, 0 to 1, carried by
the wind and slowly changing in time); the roof station's cloud card says how much of the sky it covers and how much
rain falls. The law is one point of the layer, seen along one view direction:

    inputs  noise   the field's value where the view ray meets the layer
            cover   the share of the sky the clouds cover (the cloud card's light loss), 0 to 1
            rain    the rain, mm/h: raining clouds are deeper
            mu      the view direction's elevation sine
            mu_s    the sun's elevation sine
            nu      the cosine between the view direction and the sun

    density             the cloud there, 0 to 1: the noise above the cover's threshold, with a soft edge
    tau                 its vertical optical depth: DEPTH_FAIR, up to DEPTH_FAIR + DEPTH_RAIN in heavy rain
    transmittance       what the cloud lets through along the view ray: exp(-tau / mu)
    sun_transmittance   what it lets through of the sun's beam: exp(-tau / mu_s)
    lit                 the sunlight it sends toward the viewer, pi L / E, per unit of the sun's irradiance on a
                        surface facing it (the board's texture is multiplied by the light's colour)
    ambient             the sky's light it sends down, per unit of the sky's irradiance on the layer

The light it sends is the sun's once-scattered light (single scattering albedo 0.99; seen from the middle of the
cloud). Its phase function: half of a droplet's extinction is diffraction, a narrow forward lobe (Henyey-Greenstein
g = 0.9, about ten degrees wide), which makes a thin cloud near the sun blaze while a deep one swallows it; the other
half two broad Henyey-Greenstein lobes, forward g = 0.6 for the silver lining and backward g = -0.25 plus the light the slab passes on diffusely: a non-absorbing slab's two-stream diffuse transmission
1 / (1 + 3/4 (1 - g) tau) with g = 0.85 (the cloud droplets' asymmetry), less its direct part. A deep raining cloud
transmits little of either, so its belly goes grey and dark; a thin one is bright, and at sunset it takes the
sun's colour from the light it is multiplied by.
"""

from dataclasses import asdict
from pathlib import Path

import sympy as sp

import pcb

NAME = "clouds"
INPUTS = ("noise", "cover", "rain", "mu", "mu_s", "nu")
OUTPUTS = ("density", "tau", "transmittance", "sun_transmittance", "lit", "ambient")
SIGNAL = pcb.Signal("f64", rate_hz=4., meaning="Cloud scalar")

BASE_M = 1_500.
EDGE = 0.02                 # the soft edge of the cover threshold, in noise units
DEPTH_FAIR = 6.             # a fair-weather cloud's vertical optical depth
DEPTH_RAIN = 40.            # the extra depth of a raining cloud, half of it at RAIN_HALF_MM_H
RAIN_HALF_MM_H = 3.
ALBEDO = 0.99
FORWARD_G, BACKWARD_G, FORWARD_SHARE = 0.6, -0.25, 0.7
DIFFRACTION_G, DIFFRACTION_SHARE = 0.9, 0.5
DIFFUSE_G = 0.85
MIN_SINE = 0.05             # the slant path's cap near the horizon


def _henyey_greenstein(g, nu):
    """The phase function relative to isotropic scattering (1 everywhere for g = 0)."""
    return (1 - g**2) / (1 + g**2 - 2 * g * nu) ** sp.Rational(3, 2)


def equations():
    noise, cover, rain, mu, mu_s, nu = sp.symbols(INPUTS, real=True)
    threshold = 1 - cover
    density = cover / (1 + sp.exp(-(noise - threshold) / EDGE))
    tau = density * (DEPTH_FAIR + DEPTH_RAIN * rain / (rain + RAIN_HALF_MM_H))
    view = tau / sp.Max(mu, MIN_SINE)
    sun = tau / sp.Max(mu_s, MIN_SINE)
    transmittance = sp.exp(-view)
    sun_transmittance = sp.exp(-sun)
    broad = FORWARD_SHARE * _henyey_greenstein(FORWARD_G, nu) + (1 - FORWARD_SHARE) * _henyey_greenstein(BACKWARD_G, nu)
    phase = DIFFRACTION_SHARE * _henyey_greenstein(DIFFRACTION_G, nu) + (1 - DIFFRACTION_SHARE) * broad
    single = phase / 4 * (1 - transmittance) * sp.exp(-tau / 2)
    diffuse = 1 / (1 + sp.Rational(3, 4) * (1 - DIFFUSE_G) * tau) - sp.exp(-tau)
    lit = ALBEDO * (single + sp.Max(mu_s, 0) * diffuse)
    ambient = ALBEDO * diffuse
    values = (density, tau, transmittance, sun_transmittance, lit, ambient)
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in zip(OUTPUTS, values, strict=True))


def machine():
    chip = pcb.Chip("clouds", "sympy", tuple(pcb.Pin(pin, direction, SIGNAL) for direction, pins in
                                             (("in", INPUTS), ("out", OUTPUTS)) for pin in pins),
                    source="clouds:equations", settings={"entry": NAME})
    connectors = [pcb.Connector(f"clouds_{pin.name}", f"clouds.{pin.name}", kind="board-header") for pin in chip.pins]
    board = pcb.Machine("heavens-clouds", [pcb.Board("main", [chip])], connectors, klass="normal")
    pcb.plan(pcb.Bench([board]))
    return board


def build(directory):
    """The cloud law's native table."""
    from bench_canvas import bench_canvas
    from src.compiler.machine_product import write_machine_origin
    from tools.build_machine_table import build as build_table

    directory = Path(directory)
    board = machine()
    schedule = pcb.schedule(board)
    kind = "heavens-clouds"
    sockets = {pin: {"flow": flow, "column": pin} for flow, pins in (("in", INPUTS), ("out", OUTPUTS)) for pin in pins}
    instances = {kind: kind}
    canvas, contacts, modules = bench_canvas({"instances": instances,
        "sockets": {f"{kind}/{name}": {**socket, "placement": kind} for name, socket in sockets.items()},
        "steps": [{"key": NAME, "placement": kind}]}, [])
    spec = {"stages": [{"stage": NAME, "run": "sample"}], "state": {}, "sockets": sockets, "parameters": {},
            "schedule": {"class": schedule.klass, "period_s": schedule.period_s, "deadline_s": schedule.deadline_s}}
    origin = directory / "origin"
    write_machine_origin(origin, identity=kind, label="Heavens clouds", frame=1, canvas=canvas, contacts=contacts,
                         modules=modules, kinds={kind: spec}, laws={(kind, NAME): equations()}, instances=instances,
                         settings={}, model={"pcb_machine": asdict(board)}, views=[])
    return build_table(origin, kind, directory / "native", rate=SIGNAL.rate_hz)
