"""The operations law.tick is given, for a chip: law.py's own AbstractTensor set, its few contractions as matrix products, and the solve
for what it is asked to solve: M plus the drives' diagonal, symmetric and positive, which needs no search for a pivot."""
import numpy as np
from creature import law
def chip_ops(eye):
    """`eye(n)`: the identity, an input of the chip."""
    base = law.tensors("abstract"); known = {}
    def inverse(a):
        """Every row swept once: a <- a - (column - e)(row + e)/pivot. Each freedom in its own measure first, so every pivot starts at 1."""
        n = a.shape[0]; one = eye(n); diag = a.reshape(n*n)[np.arange(n)*(n+1)]; s = (1./diag).sqrt(); a = a*s.reshape(n, 1)*s.reshape(1, n)
        for k in range(n):
            e = one[k:k+1]; down = e.reshape(n, 1); row, column = e@a, a@down
            a = a - ((column-down)/(row@down)) @ (row+e)
        return a*s.reshape(n, 1)*s.reshape(1, n)
    class Chip(base):
        name = "chip"
        @staticmethod
        def einsum(says, *xs):
            if says == "bij,bj->bi": m, v = xs; return (m @ v.reshape(v.shape[0], v.shape[1], 1)).reshape(m.shape[0], m.shape[1])
            if says == "bij,bjk->bik": return xs[0] @ xs[1]
            if says == "bij,bkj->bik": return xs[0] @ xs[1].swapaxes(1, 2)
            if says == "ii->i": a, = xs; n = a.shape[0]; return a.reshape(n*n)[np.arange(n)*(n+1)]
            raise KeyError(says)
        @staticmethod
        def solve(a, b):
            if id(a) not in known: known[id(a)] = a, inverse(a)
            i = known[id(a)][1]; return (i @ b.reshape(b.shape[0], 1)).reshape(b.shape[0]) if len(b.shape) == 1 else i @ b
    return Chip
