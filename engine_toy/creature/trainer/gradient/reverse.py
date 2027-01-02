"""The reverse of a chip's program, written into the same program. The graph system names every operation of the forward and how its
adjoint rule is bound (process_graph_autograd); each rule is the backward registry's own AbstractTensor text, run on the chip's tensors."""
import inspect
import networkx as nx
from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations as O, SSATensorProgram, SSATensorValue
from src.common.tensors.backward import BACKWARD_REGISTRY
from src.common.tensors.backward_registry import BACKWARD_RULES, coerce_to_tensor, unbroadcast
from src.compiler.process_graph_autograd import (abstract_tensor_program_to_process_graph, graph_adjoint_rule_name, reverse_compile_book, _metadata_argument,
    _operation, _parameter_spec, _parents, _AdjointBindingGraphBuilder, ProcessGraphAutogradError)


FIXED = set()                                                                  # the values `still` was said of, of the program being written


class Program(SSATensorProgram):
    """A chip's program that can say which tensor a value is."""
    def __init__(self, name): super().__init__(name); self.tensor_of = {}; FIXED.clear()
    def _tensor(self, value, **k): made = super()._tensor(value, **k); self.tensor_of.setdefault(int(value.id), made); return made


def still(t):
    """The same tensor, taken as it is: nothing is handed back through it."""
    FIXED.add(int(t.data.value.id)); return t


# The registry's own two rules, but for what they leave beside a divisor to keep it from nothing: 1e-12 is more than the whole divisor where a solve has
# converged (resonance._solved) or a length is small, and the gradient was off by up to a third there. NEVER is only for a divisor that is nothing at all.
NEVER = 1e-200
def _div(g, x, y): ys = y+NEVER; each = g/ys; return unbroadcast(each, x.shape), unbroadcast(-1.*each*(x/ys), y.shape)
def _sqrt(g, x): return unbroadcast(.5*g/(x.detach().sqrt()+NEVER), x.shape)
NEAR = {"div": _div, "sqrt": _sqrt}


def tensor(program, value): t = O(); t._program = program; t.data = value; return t


def reverse(program, bindings, seeds, wrt):
    """`seeds`: (output, its gradient) pairs. The gradients of `wrt`, as tensors of the same program."""
    with reverse_compile_book(): graph = abstract_tensor_program_to_process_graph([o for o, _ in seeds], bindings=bindings).G
    number = lambda t: int(t.data.value.id)
    wanted = {number(w) for w in wrt}; moved = set(wanted)
    order = list(nx.topological_sort(graph)); parents = {n: tuple(int(p) for p, _ in graph.nodes[n].get("parents", ())) for n in order}
    for n in order: moved |= {n} if n not in FIXED and moved.intersection(parents[n]) else set()
    got = {}
    def give(n, g): got[n] = got[n]+g if n in got else g
    for o, g in seeds: give(number(o), g)
    def value(n):
        data = graph.nodes[n]
        return data["constant"] if _operation(data) == "const" and n not in program.tensor_of else tensor(program, program.tensor_of[n])
    refused = {}
    for n in reversed(order):
        if n not in got or n not in moved or n in wanted: continue
        data = graph.nodes[n]; op = _operation(data); says = data.get("attributes") or {}; g = got.pop(n)
        if op in ("input", "const") or op in _AdjointBindingGraphBuilder._PREDICATE_OPERATIONS or says.get("predicate"): continue
        name = graph_adjoint_rule_name(op)
        if name not in BACKWARD_RULES: refused[name] = refused.get(name, 0)+1; continue
        names, args, left = [], [g], list(parents[n])
        for spec in BACKWARD_RULES[name]["python"]["parameters"][1:]:
            formal, many, default = _parameter_spec(spec)
            if many: args += [coerce_to_tensor(value(p)) for p in left]; names += [formal]*len(left); left = []; continue
            known, meta = _metadata_argument(formal, says)
            if known: args.append(meta)
            elif left: args.append(coerce_to_tensor(value(left.pop(0)))); names.append(formal)
            elif formal == "y": args.append(coerce_to_tensor(value(n)))
            elif default is not ...: args.append(default)
            else: raise ProcessGraphAutogradError(f"{name} has no {formal}")
        back = (NEAR.get(name) or inspect.unwrap(BACKWARD_REGISTRY._methods[name]))(*args)          # the rule itself: what is metadata is known here by its binding, not its name
        back = back if isinstance(back, (tuple, list)) else (back,)
        for p, b in zip(parents[n], back):
            if b is not None and p in moved: give(p, b)
    if refused: raise ProcessGraphAutogradError(f"no adjoint rule for {refused}")
    return [got[number(w)] for w in wrt]
