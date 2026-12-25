"""Writes Nodus tests/soil_laws_reference.h, which its ground test answers the law rows with, from the symbols in
excavation_water: python soil_laws_reference.py <that file>. Run it again when a law changes. The house does not use it."""
import sys

import sympy as sp

import excavation_water as e
out = ["#pragma once",
 "// The ground's laws in plain C++ doubles, for tests that run pond_ground without its law rows. Written by",
 "// engine_toy/soil_laws_reference.py from the symbols of excavation_water.py; the house runs the compiled law rows, not this.",
 "#include <algorithm>", "#include <cmath>", "", "namespace soil_laws {"]
for name, law, ins, outs in (("balance", e.water_balance, e.BALANCE_INPUTS, e.BALANCE_OUTPUTS),
                             ("collapse", e.wet_collapse, e.COLLAPSE_INPUTS, e.COLLAPSE_OUTPUTS),
                             ("press", e.soil_press, e.PRESS_INPUTS, e.PRESS_OUTPUTS)):
    eqs = law(); assert tuple(str(q.lhs) for q in eqs) == tuple(outs)
    temps, values = sp.cse([sp.sympify(q.rhs) for q in eqs], symbols=sp.numbered_symbols("t"))
    out += [f"// in: {', '.join(ins)}", f"// out: {', '.join(outs)}", f"inline void {name}(const double* in, double* out) {{"]
    used = {str(s) for q in eqs for s in q.rhs.free_symbols}
    out.append("    const double " + ", ".join(f"{n} = in[{i}]" for i, n in enumerate(ins) if n in used) + ";")
    code = lambda x: sp.cxxcode(x, standard="C++17").replace("std::min(", "std::min<double>(").replace("std::max(", "std::max<double>(").replace("M_LN10", "std::log(10.)")
    out += [f"    const double {a} = {code(b)};" for a, b in temps]
    out += [f"    out[{i}] = {code(v)};" for i, v in enumerate(values)] + ["}"]
out += ["}  // namespace soil_laws", ""]
open(sys.argv[1], "w", newline="\n").write("\n".join(out))
