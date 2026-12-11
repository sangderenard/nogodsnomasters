"""A circuit as a law: circuit_graph's nodal solve, stated for Turing.

A board may be a SymPy law or an electrical circuit; both sit behind the
same ports. This is the second kind's law: a circuit_graph-shaped network of
conductances and Norton sources between named nodes, whose node potentials
are ``Y phi = i`` (the weighted graph Laplacian, circuit_graph's own
statement), solved with ``symbolic_linalg.linear_solve``, which Turing lowers
to AbstractTensor's solver (LU with partial pivoting) once per law, the
matrix and right-hand side built from the law's columns. Every branch's
conductance and every source's current is a column (a parameter, or a wire
from another law: a law port's published tangent), so the one compiled law
solves the network whatever its values.

    branches   [(identity, tail, head, conductance)]: conductance a SymPy
               expression of columns (zero allowed: an open branch)
    sources    [(node, current)]: Norton current into `node` (out of the
               reference)
    reference  the node held at 0 V
    outputs    {column: expression of node potentials, by name}

`nodal_law` returns the equations ``column = expression`` with every node
potential replaced by its component of the one solve. The network is real
(resistive: DC, or the RMS solution of a resistive AC network).
"""
from __future__ import annotations

import sympy as sp

from src.common.tensors.symbolic_linalg import linear_solve


def nodal_law(branches, sources, reference, outputs):
    nodes = []
    for _ident, tail, head, _g in branches:
        for n in (tail, head):
            if n != reference and n not in nodes:
                nodes.append(n)
    index = {n: i for i, n in enumerate(nodes)}
    size = len(nodes)
    y = [[sp.Integer(0)] * size for _ in range(size)]
    for _ident, tail, head, g in branches:
        for a, b in ((tail, head), (head, tail)):
            if a == reference:
                continue
            y[index[a]][index[a]] += g
            if b != reference:
                y[index[a]][index[b]] -= g
    i = [sp.Integer(0)] * size
    for node, current in sources:
        if node != reference:
            i[index[node]] += current
    phi = linear_solve(sp.Matrix(y), sp.Matrix(i))
    potential = {n: phi[index[n]] for n in nodes}
    potential[reference] = sp.Integer(0)
    symbols = {sp.Symbol(f"phi_{n}", real=True): potential[n] for n in potential}
    return [sp.Eq(sp.Symbol(name, real=True), sp.sympify(expr).xreplace(symbols), evaluate=False)
            for name, expr in outputs.items()]


def phi(node):
    """A node's potential, as `outputs` expressions name it."""
    return sp.Symbol(f"phi_{node}", real=True)


def complex_nodal_law(branches, sources, reference, outputs):
    """A phasor network's law: `nodal_law` at one frequency, its admittances
    complex. ``(G + jB)(phi_re + j phi_im) = i_re + j i_im`` is stated as
    the real system of twice the size,

        [ G  -B ] [phi_re]   [i_re]
        [ B   G ] [phi_im] = [i_im]

    and solved by the same one linear_solve.

        branches   [(identity, tail, head, conductance, susceptance)]: the
                   branch's admittance G + jB, expressions of columns
        sources    [(node, current_re, current_im)]: phasor current into
                   `node` (out of the reference)
        outputs    {column: expression of phi_re(node), phi_im(node)}
    """
    nodes = []
    for _ident, tail, head, _g, _b in branches:
        for n in (tail, head):
            if n != reference and n not in nodes:
                nodes.append(n)
    index = {n: i for i, n in enumerate(nodes)}
    size = len(nodes)
    g = [[sp.Integer(0)] * size for _ in range(size)]
    b = [[sp.Integer(0)] * size for _ in range(size)]
    for _ident, tail, head, cond, susc in branches:
        for p, q in ((tail, head), (head, tail)):
            if p == reference:
                continue
            g[index[p]][index[p]] += cond
            b[index[p]][index[p]] += susc
            if q != reference:
                g[index[p]][index[q]] -= cond
                b[index[p]][index[q]] -= susc
    matrix = [[g[r][c] for c in range(size)] + [-b[r][c] for c in range(size)] for r in range(size)]
    matrix += [[b[r][c] for c in range(size)] + [g[r][c] for c in range(size)] for r in range(size)]
    rhs = [sp.Integer(0)] * (2 * size)
    for node, cur_re, cur_im in sources:
        if node != reference:
            rhs[index[node]] += cur_re
            rhs[size + index[node]] += cur_im
    x = linear_solve(sp.Matrix(matrix), sp.Matrix(rhs))
    symbols = {phi_re(n): x[index[n]] for n in nodes}
    symbols.update({phi_im(n): x[size + index[n]] for n in nodes})
    symbols.update({phi_re(reference): sp.Integer(0), phi_im(reference): sp.Integer(0)})
    return [sp.Eq(sp.Symbol(name, real=True), sp.sympify(expr).xreplace(symbols), evaluate=False)
            for name, expr in outputs.items()]


def phi_re(node):
    """A node's potential's real part, as `complex_nodal_law` outputs name it."""
    return sp.Symbol(f"phi_re_{node}", real=True)


def phi_im(node):
    """A node's potential's imaginary part."""
    return sp.Symbol(f"phi_im_{node}", real=True)
