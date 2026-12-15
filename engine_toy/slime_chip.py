"""SymPy laws for Nyx's ooze, in pixels and seconds."""

from pathlib import Path

import sympy as sp

NAME = "slime_core"
INPUTS = ("x", "y", "vx", "vy", "fill", "size", "length", "pointer_x", "pointer_y", "held", "drop")
OUTPUTS = ("dx_dt", "dy_dt", "dvx_dt", "dvy_dt", "dfill_dt", "floor_y", "break_length",
           "drop_radius", "reset_x", "reset_y", "reset_vx", "reset_vy", "reset_fill")


def equations():
    x, y, vx, vy, fill, size, length, px, py, held, drop = sp.symbols(INPUTS, real=True)
    dx, dy = px - x, py - y
    reach = sp.Max(0, 1 - sp.sqrt(dx**2 + dy**2) / 150)
    pull = sp.Rational(209, 2) * reach * sp.sqrt(reach)
    rest = length * (sp.Rational(2, 5) + sp.Rational(3, 5) * fill)
    acc_x = sp.Piecewise((420 * dx - 34 * vx, sp.Eq(held, 1)),
                         (0, sp.Eq(drop, 1)), (-95 * x + pull * dx - sp.Rational(26, 5) * vx, True))
    acc_y = sp.Piecewise((420 * dy - 34 * vy, sp.Eq(held, 1)),
                         (2600, sp.Eq(drop, 1)), (95 * (rest - y) + pull * dy - sp.Rational(26, 5) * vy, True))
    refill = sp.Piecewise((sp.Rational(9, 20), fill < 1), (0, True))
    values = (vx, vy, acc_x, acc_y, refill, sp.Rational(3, 5) * size, length + 150 + 7 * size,
              sp.Rational(43, 50) * size * (sp.Rational(9, 20) + sp.Rational(11, 20) * fill),
              sp.Rational(9, 20) * x, sp.Rational(9, 20) * y, 0, -500, 0)
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in zip(OUTPUTS, values, strict=True))


def chip():
    """The program and its named pins as seated on the Slime Core board."""
    import pcb

    signal = pcb.Signal("f64", rate_hz=250., meaning="Slime law scalar")
    pins = tuple(pcb.Pin(pin, direction, signal) for direction, names in
                 (("in", INPUTS), ("out", OUTPUTS)) for pin in names)
    return pcb.Chip("slime-law", "sympy", pins, source="slime_chip:equations", settings={
        "entry": NAME,
        "wasm_notes": (
            "Slime positions, strand length and radius are in pixels. Time is in seconds.\n"
            "Set held to 1 for a grabbed strand or drop, and drop to 1 for a drop.\n"
            "Fill is in [0, 1]. For the original motion, use semi-implicit Euler with a\n"
            "fixed 1/250 s step. Clamp the strand y to floor_y and fill to 1. When the\n"
            "updated distance from the origin exceeds break_length, spawn a drop at the\n"
            "strand tip with half its velocity and the pre-step fill's drop_radius.\n"
            "Evaluate the reset outputs at the updated tip, then apply them to the strand.\n"
        ),
    })


def compile_chip(destination):
    """Burn the symbolic board chip to Turing's named LLVM buffer boundary."""
    from src.compiler.ssa_llvm_backend import compile_artifact, emit_ssa_function_to_llvm
    from src.compiler.symbolic_equation_compiler import compile_sympy_equations

    law = compile_sympy_equations(equations(), name=NAME)
    artifact = emit_ssa_function_to_llvm(law.module, NAME)
    names = {value: name for name, value in reversed((*law.input_ids.items(), *law.output_ids.items()))}
    if (artifact.extent_order or set(names) != set(artifact.buffer_order)
            or any(shape != () for shape in artifact.buffer_shapes)
            or set(artifact.buffer_dtypes) != {"double"}):
        raise ValueError(f"Slime Core requires a named scalar f64 ABI: {artifact.buffer_shapes!r}")
    product = compile_artifact(artifact, directory=Path(destination))
    return {"library": product.library_path.name, "entry": product.name,
            "ports": [names[value] for value in product.buffer_order], "llvm": f"{product.name}.ll"}
