"""What every CRT subunit law shares: constants, vector helpers, and the
staging of one SymPy system into serial stage laws.

The CRT is assembled from subunits (`crt_products`): a drive board, an
emitter, a deflector, the envelope the beam flies through and the screen.
Each subunit's law is its own module with its own `LawSystem`; a symbol is
the same column in every module (`sp.Symbol(name, real=True)`), so a stage
of one subunit reads what an earlier subunit's stage published.

Moved from crt_scope_law (2026-12-09), itself moved unchanged from
E:/SpeakToMe/temp/crt-scope/launcher/crt_system.py (2026-12-03).
"""
import sympy as sp

e = sp.Rational(1602176634, 10**28)
c = sp.Integer(299792458)
me = sp.Float("9.1093837015e-31", 30)
eps0 = sp.Float("8.8541878128e-12", 30)
mu0 = sp.Float("1.25663706212e-6", 30)
kB = sp.Rational(1380649, 10**29)
NA = sp.Integer(602214076) * sp.Integer(10)**15
mc2 = me*c**2


def s(name):
    """A column: the same symbol in every subunit's law."""
    return sp.Symbol(name, real=True)


def dot(a, b): return sum(x*y for x, y in zip(a, b))
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def norm(a): return sp.sqrt(dot(a, a))
def sinh(x): return (sp.exp(x) - sp.exp(-x))/2
def cosh_minus_one_over(x):            # (cosh x - 1)/x, exact, no 0/0
    return sp.Piecewise((x/2 + x**3/24 + x**5/720, sp.Abs(x) < sp.Float("1e-3")),
                        (2*sinh(x/2)**2/x, True))
def sinh_over(x):                      # sinh(x)/x
    return sp.Piecewise((1 + x**2/6 + x**4/120, sp.Abs(x) < sp.Float("1e-3")), (sinh(x)/x, True))
def xyz(name): return [f"{name}_{a}" for a in "xyz"]


class LawSystem:
    """One subunit's equations: every equation is Eq(variable, expression);
    later equations use earlier variables."""

    def __init__(self):
        self.system = []

    def let(self, name, expr):
        self.system.append(sp.Eq(s(name), expr, evaluate=False))
        return s(name)

    def vec(self, prefix, *names):
        return [self.let(f"{prefix}_{n}", e) for n, e in names]

    def stage_laws(self, stages):
        """A serial kernel sequence: each stage is one law. Its outputs are
        columns the later stages read as inputs; inside a stage every
        intermediate is inlined (one invocation is one simultaneous
        transition). A symbol this system does not define is a column some
        other subunit (or the panel) provides."""
        definitions = {eq.lhs: eq.rhs for eq in self.system}
        laws, earlier = {}, set()
        for stage, outputs in stages:
            memo = {}

            def expand(symbol):
                if symbol not in definitions or str(symbol) in earlier:
                    return symbol
                if symbol not in memo:
                    rhs = definitions[symbol]
                    memo[symbol] = rhs.xreplace({f: expand(f) for f in rhs.free_symbols})
                return memo[symbol]

            laws[stage] = tuple(sp.Eq(s(n), expand(s(n)), evaluate=False) for n in outputs)
            earlier |= set(outputs)
        return laws
