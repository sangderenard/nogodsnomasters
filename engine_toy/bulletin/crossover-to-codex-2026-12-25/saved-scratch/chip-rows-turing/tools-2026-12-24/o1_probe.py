"""Observation only: run one program through the one entry, optionally with
the class-schema helper hooked so dataclass fields carry instance storage.

usage (from the Turing checkout): python o1_probe.py <case> [--hook] [--build]
"""
import os as _os, sys as _s
if _os.environ.get("O1_HEAD"):
    _s.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import head_plugin
import ast, sys, time, pathlib, threading, traceback, os
sys.path.insert(0, str(pathlib.Path.cwd()))
TOOLS = pathlib.Path(r"C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\python-rows-tools")
sys.path.insert(0, str(TOOLS))

CASES = {}
exec(open(TOOLS / "mini.py").read().split("for name in (sys.argv[1:] or CASES):")[0].split("CASES = {", 1)[0])
exec("CASES = {" + open(TOOLS / "mini.py").read().split("CASES = {", 1)[1].split("for name in (sys.argv[1:] or CASES):")[0])

PRE = '''
from dataclasses import dataclass
@dataclass
class Acc:
    total: int
def add(acc: Acc, v: int) -> int:
    acc.total = acc.total + v
    return acc.total
'''
CASES["O1_min"] = ('''
from dataclasses import dataclass
@dataclass
class Pack:
    oil_l: float = 0.
    temp_k: float = 293.15
    def step(self, dt, flow):
        self.temp_k += dt * flow
        return flow * .5
def root(x, dt):
    pack = Pack(oil_l=360.)
    s = pack.step(dt, 2.)
    return (pack.oil_l * s, pack.temp_k)
''', {"x": "float64", "dt": "float64"})
CASES["pin_free"] = (PRE + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    add(acc, b)
    return acc.total
''', None)
CASES["pin_alias"] = (PRE + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    old = acc
    add(acc, b)
    return old.total
''', None)
CASES["pin_alias_rebound"] = (PRE + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    old = acc
    add(acc, b)
    acc = Acc(b * 3)
    return old.total * 100 + acc.total
''', None)
CASES["pin_alias_loop"] = (PRE + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    old = acc
    t = 0
    for _ in range(3):
        t = t * 10 + old.total
        add(acc, b)
    return t
''', None)
CASES["pin_method"] = ('''
class Acc:
    def __init__(self, start: int):
        self.total = start
    def add(self, v: int) -> int:
        self.total = self.total + v
        return self.total
def root(a: int, b: int) -> int:
    acc = Acc(a)
    acc.add(b)
    return acc.total
''', None)

INIT = '''
class Acc:
    def __init__(self, start: int):
        self.total = start
def add(acc: Acc, v: int) -> int:
    acc.total = acc.total + v
    return acc.total
'''
CASES["init_free"] = (INIT + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    add(acc, b)
    return acc.total
''', None)
CASES["init_alias_loop"] = (INIT + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    old = acc
    t = 0
    for _ in range(3):
        t = t * 10 + old.total
        add(acc, b)
    return t
''', None)
CASES["init_loop"] = (INIT + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    t = 0
    for _ in range(3):
        t = t * 10 + acc.total
        add(acc, b)
    return t
''', None)
CASES["dc_loop"] = (PRE + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    t = 0
    for _ in range(3):
        t = t * 10 + acc.total
        add(acc, b)
    return t
''', None)
CASES["init_seq"] = (INIT + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    add(acc, b)
    x = acc.total
    add(acc, b)
    return x * 100 + acc.total
''', None)
CASES["dc_seq"] = (PRE + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    add(acc, b)
    x = acc.total
    add(acc, b)
    return x * 100 + acc.total
''', None)
for _n, _pre in (("dc", PRE), ("init", INIT)):
    CASES[_n + "_argkept"] = (_pre + '''
def root(a: int, b: int) -> int:
    acc = Acc(a)
    add(acc, b)
    return acc.total * 100 + a
''', None)
    CASES[_n + "_two"] = (_pre + '''
def root(a: int, b: int) -> int:
    p = Acc(a)
    q = Acc(a)
    add(p, b)
    return p.total * 100 + q.total
''', None)
    CASES[_n + "_const"] = (_pre + '''
def root(a: int, b: int) -> int:
    acc = Acc(7)
    add(acc, b)
    return acc.total * 100 + a
''', None)
F2 = {"x": "float64", "dt": "float64"}
CASES["d_free"] = ('''
def step(dt, flow):
    return {"delivered": flow * .5, "t": dt * flow}
def root(x, dt):
    s = step(dt, 2.)
    return x * s["delivered"]
''', F2)
CASES["d_free_both"] = ('''
def step(dt, flow):
    return {"delivered": flow * .5, "t": dt * flow}
def root(x, dt):
    s = step(dt, x)
    return (s["t"], s["delivered"])
''', F2)
CASES["d_init_method"] = ('''
class Pack:
    def __init__(self, t: float):
        self.t = t
    def step(self, dt, flow):
        self.t += dt * flow
        return {"delivered": flow * .5, "t": self.t}
def root(x, dt):
    pack = Pack(x)
    s = pack.step(dt, 2.)
    return (x * s["delivered"], pack.t)
''', F2)
CASES["d_local"] = ('''
def root(x, dt):
    s = {"delivered": x * .5, "t": dt * x}
    return x * s["delivered"]
''', F2)

for _n, _pre in (("dc", PRE), ("init", INIT)):
    CASES[_n + "_put_plain"] = (_pre + """
def put(record, v):
    record.total = record.total + v
def root(a: int, b: int) -> int:
    acc = Acc(a)
    put(acc, b)
    return acc.total * 100 + a
""", None)
    CASES[_n + "_put_noreturn"] = (_pre + """
def put(record: Acc, v: int):
    record.total = record.total + v
def root(a: int, b: int) -> int:
    acc = Acc(a)
    put(acc, b)
    return acc.total * 100 + a
""", None)
    CASES[_n + "_put_return"] = (_pre + """
def put(record, v):
    record.total = record.total + v
    return record.total
def root(a: int, b: int) -> int:
    acc = Acc(a)
    put(acc, b)
    return acc.total * 100 + a
""", None)
_M = CASES["J_factory_plain_field"][0]
CASES["R_read_list"] = (_M.split("def root")[0].replace("    pass\n", "    m.parts = [7, 2]\n") + """def root(x, dt):
    m = cabinet()
    return (x + m.parts[0], dt)
""", F2)
CASES["R_len_default"] = (_M.split("def root")[0] + """def root(x, dt):
    m = cabinet()
    return (x + len(m.parts), dt)
""", F2)
CASES["R_len_given"] = (_M.split("def root")[0].replace("identity=\"x\",", "identity=\"x\", parts=[4, 5, 6],") + """def root(x, dt):
    m = cabinet()
    return (x + len(m.parts), dt)
""", F2)
HI = """
class Box:
    def __init__(self, acc: Acc):
        self.acc = acc
"""
HD = """
@dataclass
class Box:
    acc: Acc
"""
for _n, _pre, _h in (("dc", PRE, HD), ("init", INIT, HI), ("mix", INIT.replace("class Acc", "from dataclasses import dataclass\nclass Acc", 1), HD)):
    CASES[_n + "_make_store"] = (_pre + """
def make(v: int) -> Acc:
    return Acc(v)
def root(a: int, b: int) -> int:
    acc = make(a)
    add(acc, b)
    return acc.total * 100 + a
""", None)
    CASES[_n + "_make_read"] = (_pre + """
def make(v: int) -> Acc:
    return Acc(v)
def root(a: int, b: int) -> int:
    acc = make(a)
    return acc.total * 100 + b
""", None)
    CASES[_n + "_nest_read"] = (_pre + _h + """
def root(a: int, b: int) -> int:
    box = Box(Acc(a))
    return box.acc.total * 100 + b
""", None)
    CASES[_n + "_nest_store"] = (_pre + _h + """
def root(a: int, b: int) -> int:
    box = Box(Acc(a))
    acc = box.acc
    add(acc, b)
    return box.acc.total * 100 + a
""", None)
    CASES[_n + "_nest_make"] = (_pre + _h + """
def make(v: int) -> Box:
    return Box(Acc(v))
def root(a: int, b: int) -> int:
    acc = make(a).acc
    add(acc, b)
    return acc.total * 100 + a
""", None)
HOLD = {
"merge_kept_put": ("def put(acc: Acc, v: int):\n    acc.total = acc.total + v\n", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    put(acc, 5)\n    return p.total * 100 + q.total\n"),
"merge_then_arm": ("def put(acc: Acc, v: int):\n    acc.total = acc.total + v\n", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    put(p, 5)\n    return acc.total * 100 + a\n"),
"merge_kept": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    add(acc, 5)\n    return p.total * 100 + q.total\n"),
"ifelse_put": ("def put(acc: Acc, v: int):\n    acc.total = acc.total + v\n", "    if a > b:\n        acc = Acc(a)\n    else:\n        acc = Acc(b * 2)\n    put(acc, 5)\n    return acc.total * 100 + a\n"),
"const_arg": ("", "    acc = Acc(a)\n    add(acc, 5)\n    return acc.total * 100 + b\n"),
"if_store_var": ("", "    acc = Acc(a)\n    if a > b:\n        add(acc, b)\n    return acc.total * 100 + a\n"),
"ifelse_store_var": ("", "    if a > b:\n        acc = Acc(a)\n    else:\n        acc = Acc(b * 2)\n    add(acc, b)\n    return acc.total * 100 + a\n"),
"ifelse_store": ("", "    if a > b:\n        acc = Acc(a)\n    else:\n        acc = Acc(b * 2)\n    add(acc, 5)\n    return acc.total * 100 + a\n"),
"if_rebind": ("", "    acc = Acc(a)\n    if a > b:\n        acc = Acc(b * 2)\n    return acc.total * 100 + a\n"),
"if_rebind_stored": ("", "    acc = Acc(a)\n    add(acc, b)\n    if a > b:\n        acc = Acc(b * 2)\n    return acc.total * 100 + a\n"),
"loop_rebind": ("", "    acc = Acc(a)\n    t = 0\n    for i in range(3):\n        t = t * 10 + acc.total\n        acc = Acc(i + b)\n    return t * 100 + acc.total\n"),
"if_store_one": ("", "    acc = Acc(a)\n    if a > b:\n        add(acc, 5)\n    return acc.total * 100 + a\n"),
"tuple": ("", "    pair = (Acc(a), Acc(b))\n    return pair[0].total * 100 + pair[1].total\n"),
"list_for": ("", "    t = 0\n    for acc in [Acc(a), Acc(b)]:\n        t = t * 10 + acc.total\n    return t\n"),
"ifexp": ("", "    acc = Acc(a) if a > b else Acc(b)\n    return acc.total * 100 + a\n"),
"ifelse": ("", "    if a > b:\n        acc = Acc(a)\n    else:\n        acc = Acc(b * 2)\n    return acc.total * 100 + a\n"),
"ret_pair": ("def make(v: int):\n    return (Acc(v), v + 1)\n", "    acc, n = make(a)\n    return acc.total * 100 + n\n"),
"direct_arg": ("", "    return add(Acc(a), b) * 100 + a\n"),
"in_loop": ("", "    t = 0\n    for i in range(3):\n        acc = Acc(i + a)\n        t = t * 10 + acc.total\n    return t\n"),
"direct_write": ("", "    acc = Acc(a)\n    acc.total = acc.total + b\n    return acc.total * 100 + a\n"),
"keyword": ("", "    acc = Acc(total=a)\n    return acc.total * 100 + b\n"),
"opt_child": ("@dataclass\nclass Box:\n    n: int\n    acc: Acc | None = None\n", "    box = Box(b, Acc(a))\n    return box.acc.total * 100 + box.n\n"),
"opt_absent": ("@dataclass\nclass Box:\n    n: int\n    acc: Acc | None = None\n", "    box = Box(b)\n    return box.n * 100 + a\n"),
"read_fn": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    acc = Acc(a)\n    return peek(acc) * 100 + b\n"),
}
for _n, (_defs, _body) in HOLD.items():
    CASES["hi_" + _n] = (INIT.replace("start", "total").replace("class Acc", "from dataclasses import dataclass\nclass Acc", 1) + _defs + "def root(a: int, b: int) -> int:\n" + _body, None)
    CASES["h_" + _n] = (PRE + _defs + "def root(a: int, b: int) -> int:\n" + _body, None)
args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = {a for a in sys.argv[1:] if a.startswith("--")}

def watchdog(limit=110.0):
    began = time.time()
    while time.time() - began < limit:
        time.sleep(5)
    print(f"WATCHDOG {limit}s: stacks", flush=True)
    for ident, frame in sys._current_frames().items():
        if ident == threading.get_ident():
            continue
        print("".join(traceback.format_stack(frame)[-25:]), flush=True)
    os._exit(3)
threading.Thread(target=watchdog, daemon=True).start()

from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
from src.compiler.extraction_contract import ExtractionContract
import src.transmogrifier.graph.graph_express2 as gx
SHEET = pathlib.Path.cwd() / "extraction_contracts" / "program_extraction.yaml"

if "--hook" in flags:
    # Observation: what the existing slot route does when a @dataclass's
    # annotated class-body fields are numbered as instance storage.
    original_add = gx._class_schema_from_ast
    def hooked(definition, **kw):
        schema = original_add(definition, **kw)
        decorated = any(
            (d.id if isinstance(d, ast.Name) else d.attr if isinstance(d, ast.Attribute)
             else (d.func.id if isinstance(d.func, ast.Name) else getattr(d.func, "attr", "")) if isinstance(d, ast.Call) else "") == "dataclass"
            for d in getattr(definition, "_turing_declared_decorators", definition.decorator_list))
        if decorated:
            annotated = {m.target.id for m in definition.body if isinstance(m, ast.AnnAssign) and isinstance(m.target, ast.Name)}
            schema["attributes"] = tuple(
                {**a, "storage": "instance"} if a["name"] in annotated else a
                for a in schema["attributes"])
        return schema
    gx._class_schema_from_ast = hooked
if "--inject" in flags:
    import src.compiler.precompile_to_ssa as pts
    original_inject = pts._inject_field_slot_access
    def seen_inject(function, **kw):
        if kw.get("resident_field_locations") is not None:
            caller = sys._getframe(1).f_locals
            print("INJECT", function.name, "ops", kw["field_ops"], "self", kw["self_value_id"],
                  "causal", sorted(caller.get("causal_calls", ())), "receiver_origin", caller.get("receiver_origin_id"),
                  "arena", [(s, int(v.id), o) for s, (v, o, _d) in kw["resident_field_locations"].items()], flush=True)
            for label, block in function.blocks.items():
                for i in block.instrs:
                    if i.op == "Call":
                        print("   ", label, "Call", [int(a.id) for a in i.args], "site", (i.attributes or {}).get("plan_callsite_id"), (i.attributes or {}).get("callee"), flush=True)
        return original_inject(function, **kw)
    pts._inject_field_slot_access = seen_inject
if "--listref" in flags:
    # Observation: a bare ``list`` field given the receipt a bare ``tuple`` has.
    import src.compiler.fortran_c_shell as fcs
    original_receipt = fcs._authored_annotation_field_receipt
    def with_list(annotation, *a, **k):
        if isinstance(annotation, ast.Name) and annotation.id == "list":
            return {"storage": "reference", "dtype": "opaque_ref", "rank": 0, "mutable": False}
        return original_receipt(annotation, *a, **k)
    fcs._authored_annotation_field_receipt = with_list
if "--schema" in flags:
    original = gx._class_schema_from_ast
    def shown(definition, **kw):
        schema = original(definition, **kw)
        print("SCHEMA", schema["class_name"], [(a["name"], a["storage"], a["annotation"]) for a in schema["attributes"]], flush=True)
        return schema
    gx._class_schema_from_ast = shown

for name in args:
    text, kinds = CASES[name]
    began = time.time()
    try:
        if kinds is None:
            module, outputs, exports = lower_ast_source_to_ssa(text, "root", name=name, extraction_contract=str(SHEET), progress=lambda _: None, progress_bars=False)
        else:
            values = [{"function": "root", "parameter": p, "storage": "scalar", "dtype": k, "rank": 0,
                       "python_type": "builtins.float" if k == "float64" else "builtins.int"} for p, k in kinds.items()]
            contract = ExtractionContract(SHEET).with_program_abi({"records": {}, "bindings": [], "values": values})
            module, outputs, exports = lower_ast_source_to_ssa(text, "root", name="mini", extraction_contract=contract, progress=lambda _: None, progress_bars=False)
        print(f"{name}: LOWERED {time.time()-began:.1f}s exports={exports}", flush=True)
        if "--dump" in flags:
            for fname, function in module.functions.items():
                print(f"--- {fname} args={[(a.id, a.dtype) for a in function.args]}")
                for label, block in function.blocks.items():
                    print(f"  [{label}] -> {block.successors}")
                    for i in block.instrs:
                        shown_attrs = dict((k, v) for k, v in (i.attributes or dict()).items() if k in ('value', 'callee', 'field_slot', 'binding'))
                        print(f"    {None if i.res is None else (i.res.id, i.res.dtype)} = {i.op} {[a.id for a in i.args]} {shown_attrs}")
        if "--build" in flags:
            import parity, tempfile, itertools, shutil
            folder = pathlib.Path(tempfile.mkdtemp(prefix="o1_"))
            built = parity.build(module, exports, outputs, folder)
            call = parity.runner(module, exports, outputs, built)
            ns = {"__name__": "mini"}; exec(compile(text, "<mini>", "exec"), ns)
            names = list(kinds) if kinds else list(ns["root"].__code__.co_varnames[:ns["root"].__code__.co_argcount])
            grid = ((-1., .5, 2.5, 300., 400.) if kinds else (-3, 0, 4, 11))
            bad = n = 0
            for combo in itertools.product(grid, repeat=len(names)):
                kw = dict(zip(names, combo))
                want = ns["root"](**kw); got = call(**kw); n += 1
                want = want if isinstance(want, tuple) else (want,)
                if tuple(map(float, want)) != tuple(map(float, got)) or [type(w) for w in want] != [type(g) for g in got]:
                    bad += 1
                    if bad <= 4: print(f"  MISMATCH {kw}: python {want} native {got}")
            print(f"{name}: BUILT and RAN {n} cases, {bad} mismatches, {time.time()-began:.1f}s", flush=True)
            del call, built
            shutil.rmtree(folder, ignore_errors=True)
    except Exception as error:
        print(f"{name}: STOP {time.time()-began:.1f}s {type(error).__name__}: {str(error)[:900]}", flush=True)
        if "--trace" in flags:
            traceback.print_exc()
