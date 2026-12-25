"""Light's conductive and radiative thermal transition."""
from sympy import Eq, Rational, symbols


def _compile(equations, name, destination, *, passthrough=False, batch=1):
    """A law as the product of a Nodus CPU law row: lowered by Turing's law-to-row lane
    (tools/build_law_nodus_row.build), whose entry takes the law's buffers -- its arguments, then its
    outputs, float64[batch] each -- as the row calls it. Every caller lays the law as a law row over a
    table's fields. Returns the library (copied into ``destination``), the entry, and the input and
    output columns in buffer order. An output that is one of the law's inputs unchanged has no buffer: a caller
    whose builder copies it (``passthrough=True``) gets it in ``passthrough`` ({output: input}); any other
    caller is refused."""
    from pathlib import Path
    from types import SimpleNamespace

    from tools.build_law_nodus_row import build

    # Every column is a table field the builder lays; the manifest's parameter values are not read.
    columns = {str(symbol) for equation in equations for symbol in equation.free_symbols}
    product = build(name, equations, {}, (), dict.fromkeys(columns, 0.0), Path(destination) / f"{name}.row", batch=batch)
    if product["output_aliases"]:
        raise RuntimeError(f"{name}: outputs {sorted(product['output_aliases'])} share another output's value; "
                           "a law row writes each output from its own buffer")
    if product["passthrough"] and not passthrough:
        raise RuntimeError(f"{name}: outputs {sorted(product['passthrough'])} are inputs unchanged, and this "
                           "law's builder does not copy them")
    library = Path(destination) / Path(product["dll"]).name
    library.write_bytes(Path(product["dll"]).read_bytes())
    return SimpleNamespace(library_path=library, name=product["entry"],
                           input_names=tuple(product["inputs"]), output_names=tuple(product["outputs"]),
                           passthrough=dict(product["passthrough"]))


def compile_thermal(destination):
    temperature, neighbors, load, radius, dt, diffusion_gain, cooling_gain, temperature_next = symbols(
        "temperature neighbors load radius dt diffusion_gain cooling_gain temperature_next", real=True)
    ambient = 295
    # The mesh chip supplies the neighbor mean and the distance from its center
    # of mass. The watt-to-kelvin factors describe the display sample's thermal
    # mass and conductivity, with radiative loss relative to the chamber.
    diffusion = 3 * (neighbors - temperature)
    heating = load * (1 - Rational(3, 5) * radius)
    radiation = 70 * ((temperature / 1000)**4 - Rational(ambient, 1000)**4)
    convection = Rational(1, 8) * (temperature - ambient)
    equations = (Eq(temperature_next, temperature+dt*(diffusion_gain*diffusion+heating-cooling_gain*(radiation+convection))),)
    return _compile(equations,"light_thermal_step",destination)


def compile_panel_servo(destination):
    from sympy import Integer
    from crt_law_kit import LawSystem, s
    from servo_chip import CV_UNPLUGGED, SERVO_RATE, servo

    law = LawSystem()
    servo(law,"position",Integer(0),Integer(1))
    equation, = law.system
    equation = equation.subs({s("servo_rate"):SERVO_RATE,s("cv_position"):CV_UNPLUGGED})
    return _compile((equation,),"light_panel_servo_step",destination)
