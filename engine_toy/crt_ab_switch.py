"""The A/B switch's law: two channels, each passing its A or its B input to
its output as its switch is thrown. Passive and instant: the output is the
selected input in the same step.

Columns, for each channel n (1, 2): `in_a_n`, `in_b_n` (the rear inputs,
0 V unpatched), `select_n` (0 A, 1 B: the front switch), `out_n`.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

LAW = LawSystem()
for n in (1, 2):
    LAW.let(f"out_{n}", sp.Piecewise((s(f"in_b_{n}"), s(f"select_{n}") > sp.Rational(1, 2)),
                                     (s(f"in_a_{n}"), True)))

STAGES = (("ab_switch", ["out_1", "out_2"]),)

PARAMS = dict(in_a_1=0.0, in_b_1=0.0, select_1=0.0, in_a_2=0.0, in_b_2=0.0, select_2=0.0)


def stage_laws():
    return LAW.stage_laws(STAGES)
