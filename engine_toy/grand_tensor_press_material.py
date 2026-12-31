"""SymPy material equations for Turing's AbstractTensor press tile."""

from functools import lru_cache


@lru_cache(maxsize=1)
def material_stages():
    """Materialize the authored equations as AbstractTensor operations."""
    import sympy as sp
    from src.common.tensors import AbstractTensor
    from src.compiler.symbolic_equation_compiler import SymbolicPublication, compile_sympy_equations
    from src.compiler.vehicle_python_compilation import symbolic_abstract_tensor_source

    plate, ground, mask, contact, center, wick, soak, soak_density, density, paper = sp.symbols(
        "plate ground mask contact center wick soak soak_density density paper", real=True)
    equations = (
        ("transfer", (plate * mask + ground * (1 - mask)) * contact),
        ("optical_kernel", center * (1 - soak) + wick * soak * soak_density),
        ("reflectance", paper * sp.exp(-density)),
    )
    stages, sources = {}, []
    for name, expression in equations:
        entry = f"press_{name}"
        output = f"{entry}_out"
        equation = sp.Eq(sp.Symbol(output, real=True), expression, evaluate=False)
        compilation = compile_sympy_equations(
            (equation,), name=entry, dtype="float64",
            publications=(SymbolicPublication(output, f"printing.press.{name}"),))
        parameters = tuple(compilation.function.metadata["argument_names"])
        source = symbolic_abstract_tensor_source(compilation, entry)
        namespace = {"AbstractTensor": AbstractTensor}
        exec(source, namespace)
        stages[name] = (namespace[entry], parameters)
        sources.append(source)
    return stages, "\n".join(sources)


def apply_stage(stages, name, **ports):
    stage, parameters = stages[name]
    return stage(*(ports[parameter] for parameter in parameters))
