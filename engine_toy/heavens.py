"""The heavens' ephemeris board: where the sun and the moon are, for a place on Earth, a date and a time.

One SymPy law, built into a native Nodus law table the way the timing card is (timing_card.build). Its inputs
are the property's place and the moment:

    latitude_deg, longitude_deg   where the property stands (the weather vane's settings)
    heading_deg                   the compass bearing of the house's +z axis (its front)
    days                          the moment, in days since J2000.0 (2000-01-01 12:00 UT), as universal time

and its outputs, every direction in the house frame (y up, +z the front, +x the bearing 90 degrees
counterclockwise from the front seen from above, which makes the frame right-handed), each a unit vector
pointing from the property toward the body:

    sun_x, sun_y, sun_z           toward the sun
    sun_elevation_deg, sun_azimuth_deg   the sun's altitude and its compass bearing (from true north, eastward)
    sun_declination_deg           the sun's declination
    moon_x, moon_y, moon_z        toward the moon
    moon_elevation_deg, moon_azimuth_deg
    moon_illuminated              the moon's lit fraction, 0 new to 1 full
    local_sidereal_deg            the local sidereal angle, for the stars

THE EQUATIONS, by source:

  Sun: the Astronomical Almanac's low-precision solar coordinates (the formulae the NOAA calculator and
  Meeus chapter 25 reduce to; about 0.01 degree from 1950 to 2050):
      g = 357.529 + 0.98560028 d        mean anomaly
      q = 280.459 + 0.98564736 d        mean longitude
      L = q + 1.915 sin g + 0.020 sin 2g    ecliptic longitude
      e = 23.439 - 0.00000036 d         obliquity of the ecliptic
      RA = atan2(cos e sin L, cos L),   dec = asin(sin e sin L)
  Moon: the Almanac's low-precision lunar coordinates (about 0.3 degree): mean longitude, mean anomaly and
  argument of latitude, the principal terms of longitude and latitude, then to the equator by the obliquity.
  Sidereal time: GMST = 280.46061837 + 360.98564736629 d degrees (IAU 1982, at UT).
  Horizon: sin h = sin phi sin dec + cos phi cos dec cos H;  A = atan2(-sin H cos dec, cos phi sin dec -
  sin phi cos dec cos H), the bearing from north eastward.
  Moon's parallax (the Almanac's horizontal parallax series): pi = 0.9508 + 0.0518 cos M + 0.0095 cos(2D - M)
  + 0.0078 cos 2D + 0.0028 cos 2M degrees; seen from the ground the moon stands lower by asin(sin pi cos h).
  Refraction (Bennett 1982, for 10 C and 1010 hPa): R = 1 / tan(h + 7.31 / (h + 4.4)) arcminutes, h in degrees,
  applied above -1 degree, where the formula holds; the elevations and directions are the apparent ones.
"""

from dataclasses import asdict
from pathlib import Path

import sympy as sp

import pcb


NAME = "ephemeris"
INPUTS = ("latitude_deg", "longitude_deg", "heading_deg", "days")
OUTPUTS = ("sun_x", "sun_y", "sun_z", "sun_elevation_deg", "sun_azimuth_deg", "sun_declination_deg",
           "moon_x", "moon_y", "moon_z", "moon_elevation_deg", "moon_azimuth_deg", "moon_illuminated",
           "local_sidereal_deg")
SIGNAL = pcb.Signal("f64", rate_hz=4., meaning="Ephemeris scalar")


def equations():
    latitude, longitude, heading, d = sp.symbols(INPUTS, real=True)
    rad = sp.pi / 180
    deg = 180 / sp.pi
    phi = latitude * rad
    # The sun.
    g = (357.529 + 0.98560028 * d) * rad
    q = 280.459 + 0.98564736 * d
    sun_longitude = (q + 1.915 * sp.sin(g) + 0.020 * sp.sin(2 * g)) * rad
    e = (23.439 - 0.00000036 * d) * rad
    sun_ra = sp.atan2(sp.cos(e) * sp.sin(sun_longitude), sp.cos(sun_longitude))
    sun_dec = sp.asin(sp.sin(e) * sp.sin(sun_longitude))
    # The moon: mean longitude, mean anomaly, argument of latitude, and the sun's mean anomaly and elongation.
    moon_mean = (218.316 + 13.176396 * d) * rad
    moon_anomaly = (134.963 + 13.064993 * d) * rad
    moon_argument = (93.272 + 13.229350 * d) * rad
    elongation_mean = (297.850 + 12.190749 * d) * rad
    moon_longitude = (moon_mean + (6.289 * sp.sin(moon_anomaly) + 1.274 * sp.sin(2 * elongation_mean - moon_anomaly)
                      + 0.658 * sp.sin(2 * elongation_mean) - 0.186 * sp.sin(g)) * rad)
    moon_latitude = 5.128 * sp.sin(moon_argument) * rad
    moon_parallax = (0.9508 + 0.0518 * sp.cos(moon_anomaly) + 0.0095 * sp.cos(2 * elongation_mean - moon_anomaly)
                     + 0.0078 * sp.cos(2 * elongation_mean) + 0.0028 * sp.cos(2 * moon_anomaly)) * rad
    # tan(beta) written as sin/cos: the compiler spells no tangent.
    moon_ra = sp.atan2(sp.sin(moon_longitude) * sp.cos(e) * sp.cos(moon_latitude) - sp.sin(moon_latitude) * sp.sin(e),
                       sp.cos(moon_longitude) * sp.cos(moon_latitude))
    moon_dec = sp.asin(sp.sin(moon_latitude) * sp.cos(e)
                       + sp.cos(moon_latitude) * sp.sin(e) * sp.sin(moon_longitude))
    # The moon's lit fraction from its elongation from the sun.
    cos_elongation = sp.cos(moon_latitude) * sp.cos(moon_longitude - sun_longitude)
    illuminated = (1 - cos_elongation) / 2
    # Local sidereal angle and the horizon.
    sidereal = (280.46061837 + 360.98564736629 * d + longitude) * rad

    def refraction(altitude):
        # Bennett's formula, tangent written as sin/cos (the compiler spells no tangent), above -1 degree.
        h = altitude * deg
        argument = (h + 7.31 / (h + 4.4)) * rad
        return sp.Piecewise(((sp.cos(argument) / sp.sin(argument)) / 60 * rad, h > -1), (0, True))

    def horizon(ra, dec, parallax=0):
        hour = sidereal - ra
        geocentric = sp.asin(sp.sin(phi) * sp.sin(dec) + sp.cos(phi) * sp.cos(dec) * sp.cos(hour))
        topocentric = geocentric - sp.asin(sp.sin(parallax) * sp.cos(geocentric)) if parallax != 0 else geocentric
        altitude = topocentric + refraction(topocentric)
        bearing = sp.atan2(-sp.sin(hour) * sp.cos(dec),
                           sp.cos(phi) * sp.sin(dec) - sp.sin(phi) * sp.cos(dec) * sp.cos(hour))
        # The bearing relative to the house's front, then the house frame: +z the front, +x the bearing 90 degrees
        # counterclockwise from it (right-handed, y up), so a body at bearing B has x = -cos(alt) sin(B - heading).
        relative = bearing - heading * rad
        return (-sp.cos(altitude) * sp.sin(relative), sp.sin(altitude), sp.cos(altitude) * sp.cos(relative),
                altitude * deg, sp.Mod(bearing * deg, 360))

    sun = horizon(sun_ra, sun_dec)
    moon = horizon(moon_ra, moon_dec, moon_parallax)
    values = (*sun, sun_dec * deg, *moon, illuminated, sp.Mod(sidereal * deg, 360))
    return tuple(sp.Eq(sp.Symbol(key), value) for key, value in zip(OUTPUTS, values, strict=True))


def machine():
    chip = pcb.Chip("ephemeris", "sympy",
                    tuple(pcb.Pin(pin, direction, SIGNAL) for direction, pins in
                          (("in", INPUTS), ("out", OUTPUTS)) for pin in pins),
                    source="heavens:equations", settings={"entry": NAME})
    connectors = [pcb.Connector(pin, f"ephemeris.{pin}", kind="board-header") for pin in INPUTS + OUTPUTS]
    board = pcb.Machine("heavens-ephemeris", [pcb.Board("main", [chip])], connectors, klass="normal")
    pcb.plan(pcb.Bench([board]))
    return board


def build(board, directory):
    """The ephemeris board's native Nodus law table, from its one law."""
    from bench_canvas import bench_canvas
    from src.compiler.machine_product import write_machine_origin
    from tools.build_machine_table import build as build_table

    directory = Path(directory)
    chip = board.chips()["ephemeris"]
    sockets = {pin.name: {"flow": pin.direction, "column": pin.name} for pin in chip.pins}
    kind = board.name
    instances = {kind: kind}
    canvas, contacts, modules = bench_canvas({"instances": instances,
        "sockets": {f"{kind}/{name}": {**socket, "placement": kind} for name, socket in sockets.items()},
        "steps": [{"key": NAME, "placement": kind}]}, [])
    schedule = pcb.schedule(board)
    spec = {"stages": [{"stage": NAME, "run": "sample"}], "state": {}, "sockets": sockets,
            "parameters": {}, "schedule": {"class": schedule.klass, "period_s": schedule.period_s,
                                           "deadline_s": schedule.deadline_s}}
    origin = directory / "origin"
    write_machine_origin(origin, identity=kind, label="Heavens ephemeris", frame=1, canvas=canvas,
                         contacts=contacts, modules=modules, kinds={kind: spec}, laws={(kind, NAME): equations()},
                         instances=instances, settings={}, model={"pcb_machine": asdict(board)}, views=[])
    return build_table(origin, kind, directory / "native", rate=SIGNAL.rate_hz)
