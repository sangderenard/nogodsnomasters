"""SymPy laws for Nyx's ooze, in pixels and seconds."""

from pathlib import Path

import sympy as sp

NAME = "slime_core"
INPUTS = ("x", "y", "vx", "vy", "fill", "size", "length", "pointer_x", "pointer_y", "held", "drop",
          "break_margin", "drop_scale", "drop_carry", "reset_scale", "reset_kick", "refill_after_break")
OUTPUTS = ("dx_dt", "dy_dt", "dvx_dt", "dvy_dt", "dfill_dt", "floor_y", "break_length",
           "drop_radius", "reset_x", "reset_y", "reset_vx", "reset_vy", "reset_fill", "drop_vx", "drop_vy")


def equations():
    (x, y, vx, vy, fill, size, length, px, py, held, drop,
     break_margin, drop_scale, drop_carry, reset_scale, reset_kick, refill_after_break) = sp.symbols(INPUTS, real=True)
    dx, dy = px - x, py - y
    reach = sp.Max(0, 1 - sp.sqrt(dx**2 + dy**2) / 150)
    pull = sp.Rational(209, 2) * reach * sp.sqrt(reach)
    rest = length * (sp.Rational(2, 5) + sp.Rational(3, 5) * fill)
    acc_x = sp.Piecewise((420 * dx - 34 * vx, sp.Eq(held, 1)),
                         (0, sp.Eq(drop, 1)), (-95 * x + pull * dx - sp.Rational(26, 5) * vx, True))
    acc_y = sp.Piecewise((420 * dy - 34 * vy, sp.Eq(held, 1)),
                         (2600, sp.Eq(drop, 1)), (95 * (rest - y) + pull * dy - sp.Rational(26, 5) * vy, True))
    refill = sp.Piecewise((sp.Rational(9, 20), fill < 1), (0, True))
    values = (vx, vy, acc_x, acc_y, refill, sp.Rational(3, 5) * size, length + break_margin + 7 * size,
              drop_scale * size * (sp.Rational(9, 20) + sp.Rational(11, 20) * fill),
              reset_scale * x, reset_scale * y, 0, sp.Min(1200, sp.Max(-1200, reset_kick)),
              sp.Min(1, sp.Max(0, refill_after_break)), drop_carry * vx, drop_carry * vy)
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
            "For the original events, set break_margin=150, drop_scale=.86, drop_carry=.5,\n"
            "reset_scale=.45, reset_kick=-500, refill_after_break=0.\n"
            "Fill is in [0, 1]. For the original motion, use semi-implicit Euler with a\n"
            "fixed 1/250 s step. Clamp the strand y to floor_y and fill to 1. When the\n"
            "updated distance from the origin exceeds break_length, evaluate again at\n"
            "the updated tip and velocity with the pre-step fill. Apply the reset outputs\n"
            "to the strand and, if enabled, spawn a drop at the updated tip using\n"
            "drop_vx, drop_vy and drop_radius. The controller selects the break mode.\n"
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


def compile_particle_chip(destination):
    """Bake the same symbolic law with one AbstractTensor lane per particle.

    The lowered piece is kept in the catalogue's piece cache under its
    equations and served again while the compiler that built it is the one on
    disk (`piece_staleness`), as `profile_memory_n2.compile_rule_pieces` keeps
    its laws. `destination` receives a copy of the library and its LLVM text.
    """
    import shutil

    import honorary_engine_equation_catalogue as honorary
    from src.compiler.native_law_kernels import LLVMPiece, piece_staleness, post_piece_book
    from src.compiler.native_package import pieces_from_equations

    destination = Path(destination).resolve()
    count = 2**16
    name = f"{NAME}_{count}"
    law = tuple(equations())
    key = honorary._llvm_piece_cache_key(name, count, law)
    root = honorary._LLVM_LAW_CACHE_DIR / name / f"b{count}" / key
    kept = root / f"{name}.piece"
    piece = LLVMPiece.load(kept) if kept.is_file() else None
    if (piece is None or piece_staleness(piece) or piece.artifact.library_path is None
            or not Path(piece.artifact.library_path).is_file()):
        root.mkdir(parents=True, exist_ok=True)
        with honorary._PieceLock(root / f"{name}.lock"):
            piece = pieces_from_equations({name: law}, count, directory=root / "build")[name]
            honorary._save_piece_index(piece, kept)
            post_piece_book(root, name, count, key, built=piece)
    built = Path(piece.artifact.library_path)
    shutil.copytree(built.parent, destination / name, dirs_exist_ok=True)
    artifact = piece.artifact
    names = {value: pin for pin, value in piece.output_ids.items()}
    names.update(zip(piece.argument_ids, piece.argument_names, strict=True))
    if (artifact.extent_order or set(artifact.buffer_order) != set(names)
            or any(shape != (() if names[value] == "reset_vx" else (count,))
                   for value, shape in zip(artifact.buffer_order, artifact.buffer_shapes, strict=True))
            or set(artifact.buffer_dtypes) != {"double"}):
        raise ValueError("Slime particle card does not have its fixed float64 column ABI")
    return {"library": f"{name}/{built.name}", "entry": artifact.name,
            "ports": [names[value] for value in artifact.buffer_order],
            "llvm": f"{name}/{artifact.name}.ll", "batch": count}
