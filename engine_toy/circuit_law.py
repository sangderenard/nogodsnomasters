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
