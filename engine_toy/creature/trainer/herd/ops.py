"""The operations law.tick is given, for a chip: law.py's own AbstractTensor set, its few contractions as matrix products, and the solve
for what it is asked to solve: M plus the drives' diagonal, symmetric and positive, which needs no search for a pivot."""
import numpy as np
from creature import law
from reverse import still
from wide import refined
class Route:
    """Which row each row is taken from, as a chip's input: a matrix with a single 1 in every row. Indexing with it is a product with it, so the
    same chip serves any tree of joints."""
    def __init__(self, rows): self.rows = rows; self.shape = (rows.shape[0],)
    def __len__(self): return self.shape[0]
    def of(self, x):
        m = self.rows; kept = m.shape[1]; assert x.shape[0] == kept, (x.shape, m.shape); wide = int(np.prod(x.shape[1:]))
        return (m @ x.reshape(kept, wide)).reshape(m.shape[0], *x.shape[1:])
def routed():
    """Teach the chip's tensors to be indexed by a Route."""
    from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations as O
    if getattr(O, "_routed", False): return
    plain = O.__getitem__; O.__getitem__ = lambda self, key: key.of(self) if isinstance(key, Route) else plain(self, key); O._routed = True
def chip_ops(eye, counted=None):
    """`eye(n)`: the identity, an input of the chip. `counted`: which rows and columns of the contact's matrix are points the body has."""
    base = law.tensors("abstract"); known = {}
    def sweep(a):
        """Every row swept once: a <- a - (column - e)(row + e)/pivot. Each freedom in its own measure first, so every pivot starts at 1. Then mended in
        Turing's Precision (wide.py), which is also what is reversed: the sweeps themselves are not."""
        n = a.shape[0]; one = eye(n); diag = a.reshape(n*n)[np.arange(n)*(n+1)]; s = still((1./diag).sqrt()); whole = a = a*s.reshape(n, 1)*s.reshape(1, n)
        for k in range(n):
            e = one[k:k+1]; down = e.reshape(n, 1); row, column = e@a, a@down
            a = a - ((column-down)/(row@down)) @ (row+e)
        return refined(whole, a, one, still)*s.reshape(n, 1)*s.reshape(1, n)
    class Chip(base):
        name = "chip"; inverse = staticmethod(sweep)
        @staticmethod
        def einsum(says, *xs):
            if says == "bij,bj->bi": m, v = xs; return (m @ v.reshape(v.shape[0], v.shape[1], 1)).reshape(m.shape[0], m.shape[1])
            if says == "bij,bjk->bik": return xs[0] @ xs[1]
            if says == "bij,bkj->bik": return xs[0] @ xs[1].swapaxes(1, 2)
            if says == "ii->i": a, = xs; n = a.shape[0]; return a.reshape(n*n)[np.arange(n)*(n+1)]
            raise KeyError(says)
        @staticmethod
        def sum(x, axis=None): return (x if counted is None or axis != 1 else x*counted).sum(dim=axis)          # law.tick's one sum along rows finds the pace of its contact rounds
        @staticmethod
        def solve(a, b):
            if id(a) not in known: known[id(a)] = a, sweep(a)
            i = known[id(a)][1]; return (i @ b.reshape(b.shape[0], 1)).reshape(b.shape[0]) if len(b.shape) == 1 else i @ b
    return Chip
