"""Light's conductive and radiative thermal transition."""
from sympy import Eq, Rational, symbols


def _compile(equations, name, destination):
    from src.compiler.ssa_c_backend import emit_ssa_function_to_c
    from src.compiler.symbolic_equation_compiler import compile_sympy_equations

    compiled = compile_sympy_equations(equations, name=name)
    return emit_ssa_function_to_c(compiled.module, compiled.function.name).compile(destination)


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
