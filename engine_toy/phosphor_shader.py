"""The scope screen's laws as the shader text the row phosphor_screen draws with (nodus house/phosphor_screen.h).

The laws are crt_screen's, unchanged: Turing writes each as a GLSL function
(ssa_glsl_compute_backend.emit_ssa_scalar_to_glsl_function). The shader calls them by
their columns' names; a column it does not work out itself (LOCAL) is one of the tube's,
given to it as a uniform with the panel's value.
"""
from __future__ import annotations

from pathlib import Path

#: the columns the row's shaders have of their own, by law
LOCAL = {
    "crt_texel": {"screen_x", "screen_y", "screen_previous_x", "screen_previous_y", "sigma_x", "sigma_y", "stretch_x", "stretch_y",
                  "cos_incidence", "deposited_energy", "texel_x", "texel_y", "texel_area"},
    "crt_phosphor": {"fast_population", "slow_population", "dose", "texel_energy", "hit_time", "frame_interval"},
}


def phosphor_shader(parameters=None):
    """{"functions", "crt_texel", "crt_phosphor", "parameters"}: the text, the two calls, and the tube's columns with their values."""
    import crt_screen
    import crt_scope_panel
    from src.compiler.ssa_glsl_compute_backend import emit_ssa_scalar_to_glsl_function
    from src.compiler.symbolic_equation_compiler import compile_sympy_equations

    values = {**crt_scope_panel.PARAMS, **(parameters or {})}
    laws, outputs = crt_screen.stage_laws(), dict(crt_screen.STAGES)
    texts, given, shader = [], {}, {}
    for name in ("crt_texel", "crt_phosphor"):
        compiled = compile_sympy_equations(tuple(laws[name]), name=name)
        arguments = tuple(compiled.function.metadata["argument_names"])
        # The law returns its columns in the order of its equations.
        results = tuple(str(equation.lhs) for equation in laws[name])
        if set(results) != set(outputs[name]):
            raise RuntimeError(f"{name} writes {results}, not {outputs[name]}")
        texts.append(emit_ssa_scalar_to_glsl_function(compiled.function, arguments, results, name=name))
        shader[name] = f"{name}({', '.join((*arguments, *results))});"
        given.update({a: float(values[a]) for a in arguments if a not in LOCAL[name]})
    # A column of one law is another's local (the dose the phosphor keeps): the calls name what is in reach, the functions their own.
    return {"functions": "\n".join(texts), "parameters": given, **shader}


def scope_tensor_shader(shader=None):
    """Build the tensor-library compute stage from the fitted tube's generated laws."""
    if shader is None:
        shader = phosphor_shader()
    parameters = "\n".join(f"const float {name} = {value!r};" for name, value in shader["parameters"].items())
    template = Path(__file__).with_name("scope_tensor.comp").read_text(encoding="utf-8")
    return template.replace('#include "scope-phosphor.glsl"', parameters + "\n" + shader["functions"]).replace(
        "SCOPE_PHOSPHOR_STEP", shader["crt_phosphor"]
    )
