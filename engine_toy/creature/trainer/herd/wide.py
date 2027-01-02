"""Products and inverses with more digits than a double has, for the one place where the body's own sums lose them: the balance solver's matrices, where a joint's
motor and a whole body's weight stand side by side. Turing's Precision does it: limbs, and the plain adds and multiplies between them, so the graph records it
and reverses it like anything else.

A product of matrices is cut first, as Precision cuts a number to multiply it: into slices of so few bits that every product of two slices is exact in doubles,
however many are added. Those exact products are then added up as Precision values, and rounded once."""
import numpy as np
LIMBS, SLICES, BITS = 2, 3, 21                                                # 2*BITS and what adding up 72 of them takes stay under a double's 53


def slices(a, still):
    """`a` as SLICES matrices that add up to it, each with few enough bits."""
    n, m = a.shape; big = still(((a*a).sqrt().reshape(1, n*m)).max(dim=1).reshape(1, 1)); out, left, grid = [], a, 2.**(53-BITS)
    for _ in range(SLICES-1): held = grid*big; cut = (left+held)-held; out.append(cut); left = left-cut; grid = grid*2.**-BITS
    return out+[left]


def less(minus, a, b, still):
    """minus - a@b, as if in twice the digits, rounded once at the end."""
    from src.common.tensors.extended_precision import Precision
    total = Precision.of(minus, LIMBS); A, B = slices(a, still), slices(b, still)
    for i, j in sorted(((i, j) for i in range(SLICES) for j in range(SLICES)), key=sum): total = total-A[i]@B[j]
    return total.collapse()


def refined(a, rough, one, still):
    """The inverse of `a` from a rough one. The first step only mends the value; the second is what is reversed, and its slope is the inverse's own, -x da x."""
    x = still(rough); x = still(x+x@less(one, a, x, still)); return x+x@less(one, a, x, still)
