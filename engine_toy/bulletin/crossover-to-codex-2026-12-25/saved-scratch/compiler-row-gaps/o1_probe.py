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
exec(open(pathlib.Path(__file__).with_name("gcases.py"), encoding="utf-8").read())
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
HOLD.update({
"f_two": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    q = make(b)\n    add(p, 5)\n    return p.total * 100 + q.total\n"),
"f_two_same": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    q = make(a)\n    add(q, b)\n    return p.total * 100 + q.total\n"),
"f_same": ("def same(acc: Acc) -> Acc:\n    return acc\n", "    p = Acc(a)\n    q = same(p)\n    add(q, b)\n    return p.total * 100 + q.total\n"),
"f_same_back": ("def same(acc: Acc) -> Acc:\n    return acc\n", "    p = Acc(a)\n    q = same(p)\n    add(p, b)\n    return p.total * 100 + q.total\n"),
"f_chain": ("def make(v: int) -> Acc:\n    return Acc(v)\ndef outer(v: int) -> Acc:\n    acc = make(v)\n    add(acc, 7)\n    return acc\n", "    p = outer(a)\n    add(p, b)\n    return p.total * 100 + a\n"),
"f_stored_inside": ("def made(v: int) -> Acc:\n    acc = Acc(v)\n    add(acc, 7)\n    return acc\n", "    p = made(a)\n    add(p, b)\n    return p.total * 100 + a\n"),
"f_alias": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    q = p\n    add(q, b)\n    return p.total * 100 + q.total\n"),
"f_arm": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    if a > b:\n        add(p, 5)\n    return p.total * 100 + a\n"),
"f_loop": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    t = 0\n    for i in range(3):\n        p = make(i + a)\n        add(p, b)\n        t = t * 10 + p.total\n    return t\n"),
"f_loop_store": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    for i in range(3):\n        add(p, b)\n    return p.total * 100 + a\n"),
"f_rebound": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    q = p\n    p = make(b)\n    add(p, 5)\n    return p.total * 100 + q.total\n"),
"f_kept_after": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    n = p.total\n    add(p, b)\n    return p.total * 100 + n\n"),
})
HOLD.update({
"d_kept_after": ("", "    p = Acc(a)\n    n = p.total\n    add(p, b)\n    return p.total * 100 + n\n"),
})
HOLD.update({
"f_loop_read": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    t = 0\n    for i in range(3):\n        t = t * 10 + p.total\n        add(p, b)\n    return t * 100 + p.total\n"),
"f_arm_kept": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    n = p.total\n    if a > b:\n        add(p, 5)\n    return p.total * 100 + n\n"),
"f_write": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    n = p.total\n    p.total = n + b\n    return p.total * 100 + n\n"),
})
HOLD.update({
"d_loop_read": ("", "    p = Acc(a)\n    t = 0\n    for i in range(3):\n        t = t * 10 + p.total\n        add(p, b)\n    return t * 100 + p.total\n"),
"d_arm_kept": ("", "    p = Acc(a)\n    n = p.total\n    if a > b:\n        add(p, 5)\n    return p.total * 100 + n\n"),
"d_write": ("", "    p = Acc(a)\n    n = p.total\n    p.total = n + b\n    return p.total * 100 + n\n"),
})
HOLD.update({
"d_loop_read_then_store": ("", "    p = Acc(a)\n    t = 0\n    for i in range(3):\n        t = t * 10 + p.total\n    add(p, b)\n    return t * 100 + p.total\n"),
"f_loop_read_then_store": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    t = 0\n    for i in range(3):\n        t = t * 10 + p.total\n    add(p, b)\n    return t * 100 + p.total\n"),
"d_nested_loops": ("", "    p = Acc(a)\n    t = 0\n    for i in range(2):\n        t = t * 7 + p.total\n        for j in range(2):\n            add(p, b)\n            t = t + p.total\n    return t * 100 + p.total\n"),
"f_nested_loops": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    t = 0\n    for i in range(2):\n        t = t * 7 + p.total\n        for j in range(2):\n            add(p, b)\n            t = t + p.total\n    return t * 100 + p.total\n"),
"d_after_loop_store": ("", "    p = Acc(a)\n    for i in range(2):\n        add(p, b)\n    n = p.total\n    add(p, 5)\n    return p.total * 100 + n\n"),
"f_after_loop_store": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    for i in range(2):\n        add(p, b)\n    n = p.total\n    add(p, 5)\n    return p.total * 100 + n\n"),
})
HOLD.update({
"d_write_then_store": ("", "    p = Acc(a)\n    p.total = p.total + b\n    add(p, 5)\n    return p.total * 100 + a\n"),
"f_write_then_store": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    p.total = p.total + b\n    add(p, 5)\n    return p.total * 100 + a\n"),
"f_write_arm": ("def make(v: int) -> Acc:\n    return Acc(v)\n", "    p = make(a)\n    if a > b:\n        p.total = b\n    return p.total * 100 + a\n"),
"f_same_write": ("def same(acc: Acc) -> Acc:\n    return acc\n", "    p = Acc(a)\n    q = same(p)\n    q.total = a + b\n    return p.total * 100 + q.total\n"),
})
HOLD.update({
"d_write_then_peek": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    p.total = p.total + b\n    return peek(p) * 100 + a\n"),
"d_peek_write_peek": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    n = peek(p)\n    p.total = b\n    return peek(p) * 100 + n\n"),
"d_arm_write_peek": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    if a > b:\n        p.total = b\n    return peek(p) * 100 + a\n"),
})
HOLD.update({
"d_result_kept": ("", "    p = Acc(a)\n    n = add(p, b)\n    add(p, 5)\n    return p.total * 100 + n\n"),
"d_two_results": ("", "    p = Acc(a)\n    n = add(p, b)\n    m = add(p, 5)\n    return m * 100 + n\n"),
"d_peek_store": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    n = peek(p)\n    add(p, b)\n    return p.total * 100 + n\n"),
})
HOLD.update({
"w_alias": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    q = p\n    q.total = q.total + b\n    return peek(p) * 100 + p.total\n"),
"w_loop": ("", "    p = Acc(a)\n    for i in range(3):\n        p.total = p.total + b\n        add(p, 1)\n    return p.total\n"),
"w_loop_after": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    for i in range(3):\n        p.total = p.total + b\n    return peek(p) * 100 + p.total\n"),
"w_loop_call_first": ("", "    p = Acc(a)\n    for i in range(3):\n        add(p, 1)\n        p.total = p.total * 2 + b\n    return p.total\n"),
"w_both_arms": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    if b > 0:\n        p.total = p.total + b\n    else:\n        p.total = p.total - 7\n    return peek(p) * 100 + p.total\n"),
"w_arm_call_in_arm": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    n = 0\n    if b > 0:\n        p.total = p.total + b\n        n = peek(p)\n    return n * 100 + p.total\n"),
"w_two_writes": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    p.total = p.total + b\n    p.total = p.total * 3\n    return peek(p) * 100 + p.total\n"),
"w_store_write_store": ("", "    p = Acc(a)\n    add(p, b)\n    p.total = p.total * 3\n    add(p, 5)\n    return p.total\n"),
"w_two_objects": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    q = Acc(b)\n    p.total = p.total + 1\n    q.total = p.total * 2\n    return peek(p) * 100 + peek(q)\n"),
"w_const": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    p.total = 7\n    return peek(p) * 100 + b\n"),
"w_port": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    p.total = b\n    return peek(p) * 100 + a\n"),
"w_param": ("def peek(acc: Acc) -> int:\n    return acc.total\ndef bump(acc: Acc, by: int) -> int:\n    acc.total = acc.total + by\n    return peek(acc) * 100 + acc.total\n", "    p = Acc(a)\n    n = bump(p, b)\n    return n * 100 + p.total\n"),
"w_result_loop": ("", "    p = Acc(a)\n    s = 0\n    for i in range(3):\n        n = add(p, b)\n        add(p, 1)\n        s = s * 10 + n\n    return s * 100 + p.total\n"),
})
HOLD.update({
"w_param_loop": ("def rep(acc: Acc, by: int) -> int:\n    for i in range(3):\n        acc.total = acc.total * 2 + by\n    return acc.total\n", "    p = Acc(a)\n    n = rep(p, b)\n    return n * 100 + p.total\n"),
"w_param_loop_call": ("def rep(acc: Acc, by: int) -> int:\n    for i in range(3):\n        acc.total = acc.total * 2 + by\n        add(acc, 1)\n    return acc.total\n", "    p = Acc(a)\n    n = rep(p, b)\n    return n * 100 + p.total\n"),
"w_long_loop": ("", "    p = Acc(a)\n    for i in range(40):\n        p.total = p.total + b\n        add(p, 1)\n    return p.total\n"),
"w_run_loop": ("", "    p = Acc(a)\n    for i in range(b + 3):\n        p.total = p.total + b\n        add(p, 1)\n    return p.total\n"),
"w_while": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    i = 0\n    while i < 3:\n        p.total = p.total + b\n        i = i + 1\n    return peek(p) * 100 + p.total\n"),
"w_loop_arm": ("", "    p = Acc(a)\n    for i in range(3):\n        if i > 0:\n            p.total = p.total + b\n        add(p, 1)\n    return p.total\n"),
})
HOLD.update({
"c_flat": ("", "    p = Acc(a)\n    n = add(p, b)\n    add(p, 1)\n    s = n * 10\n    m = add(p, b)\n    add(p, 1)\n    return (s + m) * 100 + p.total\n"),
"c_peek_between": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    n = peek(p)\n    add(p, 1)\n    s = n * 10\n    m = peek(p)\n    add(p, 1)\n    return (s + m) * 100 + p.total\n"),
"c_arg_dep": ("", "    p = Acc(a)\n    n = add(p, b)\n    s = n * 10\n    add(p, s)\n    m = add(p, b)\n    add(p, 1)\n    return m * 100 + p.total\n"),
"c_loop_peek": ("def peek(acc: Acc) -> int:\n    return acc.total\n", "    p = Acc(a)\n    s = 0\n    for i in range(3):\n        s = s * 10 + peek(p)\n        add(p, 1)\n    return s * 100 + p.total\n"),
})
HOLD.update({
"n_direct": ("@dataclass\nclass Box:\n    acc: Acc\n", "    box = Box(Acc(a))\n    add(box.acc, b)\n    return box.acc.total * 100 + a\n"),
"n_box_store": ("@dataclass\nclass Box:\n    acc: Acc\ndef touch(box: Box, v: int):\n    box.acc.total = box.acc.total + v\n", "    box = Box(Acc(a))\n    touch(box, b)\n    return box.acc.total * 100 + a\n"),
"n_box_write": ("@dataclass\nclass Box:\n    acc: Acc\n", "    box = Box(Acc(a))\n    box.acc.total = box.acc.total + b\n    add(box.acc, 1)\n    return box.acc.total * 100 + a\n"),
"n_shared": ("@dataclass\nclass Box:\n    acc: Acc\n", "    acc = Acc(a)\n    box = Box(acc)\n    add(acc, b)\n    return box.acc.total * 100 + a\n"),
"n_shared_back": ("@dataclass\nclass Box:\n    acc: Acc\n", "    acc = Acc(a)\n    box = Box(acc)\n    add(box.acc, b)\n    return acc.total * 100 + a\n"),
"n_loop": ("@dataclass\nclass Box:\n    acc: Acc\n", "    box = Box(Acc(a))\n    t = 0\n    for i in range(3):\n        t = t * 10 + box.acc.total\n        add(box.acc, b)\n    return t * 100 + box.acc.total\n"),
"m_write_name": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    acc.total = acc.total + 5\n    return p.total * 100 + q.total\n"),
"m_write_member": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    p.total = p.total + 5\n    return acc.total * 100 + a\n"),
"m_store_before": ("", "    p = Acc(a)\n    add(p, 5)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    return acc.total * 100 + a\n"),
})
HOLD.update({
"m_loop_after": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    t = 0\n    for i in range(3):\n        t = t * 10 + p.total\n        if a > b:\n                acc = p\n        else:\n                acc = q\n        add(acc, 1)\n    return t\n"),
"m_ifexp": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    acc = p if a > b else q\n    add(acc, 5)\n    return p.total * 100 + q.total\n"),
"m_rebind_arm": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        q = p\n    add(q, 5)\n    return p.total * 100 + q.total\n"),
"m_own_only": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    add(acc, 5)\n    acc.total = acc.total + 1\n    return acc.total * 100 + a\n"),
"m_arm_built": ("", "    if a > b:\n        acc = Acc(a)\n    else:\n        acc = Acc(b)\n    add(acc, 5)\n    return acc.total * 100 + a\n"),
"m_loop_carried": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    acc = p\n    for i in range(3):\n        add(acc, 1)\n        acc = q\n    return p.total * 100 + q.total\n"),
"m_pass_other": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    add(acc, 5)\n    add(p, 1)\n    return p.total\n"),
"n_arm": ("@dataclass\nclass Box:\n    acc: Acc\n", "    box = Box(Acc(a))\n    if a > b:\n        add(box.acc, b)\n    return box.acc.total * 100 + a\n"),
"n_touch_shared": ("@dataclass\nclass Box:\n    acc: Acc\ndef touch(box: Box, v: int):\n    box.acc.total = box.acc.total + v\n", "    acc = Acc(a)\n    box = Box(acc)\n    touch(box, b)\n    return acc.total * 100 + a\n"),
"n_two": ("@dataclass\nclass Box:\n    acc: Acc\n", "    x = Box(Acc(a))\n    y = Box(Acc(b))\n    add(x.acc, 5)\n    return x.acc.total * 100 + y.acc.total\n"),
"n_replace": ("@dataclass\nclass Box:\n    acc: Acc\n", "    box = Box(Acc(a))\n    old = box.acc\n    box.acc = Acc(b)\n    add(box.acc, 5)\n    return box.acc.total * 100 + old.total\n"),
"n_alias": ("@dataclass\nclass Box:\n    acc: Acc\n", "    box = Box(Acc(a))\n    q = box.acc\n    add(q, b)\n    return box.acc.total * 100 + a\n"),
})
HOLD.update({
"m_carried_read": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    acc = p\n    t = 0\n    for i in range(3):\n        t = t * 10 + acc.total\n        acc = q\n    return t\n"),
"m_carried_long": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    acc = p\n    for i in range(20):\n        add(acc, 1)\n        acc = q\n    return p.total * 100 + q.total\n"),
"m_carried_swap": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    for i in range(3):\n        add(p, 1)\n        p, q = q, p\n    return p.total * 100 + q.total\n"),
"m_loop_fresh": ("", "    p = Acc(a)\n    t = 0\n    for i in range(3):\n        p = Acc(i)\n        add(p, b)\n        t = t * 10 + p.total\n    return t\n"),
"m_loop_last": ("", "    p = Acc(a)\n    for i in range(3):\n        p = Acc(i)\n        add(p, b)\n    return p.total * 100 + a\n"),
})
HOLD.update({
"c_read_nested": ("@dataclass\nclass Box:\n    acc: Acc\ndef look(box: Box) -> int:\n    return box.acc.total\n", "    box = Box(Acc(a))\n    return look(box) * 100 + a\n"),
"c_store_read_nested": ("@dataclass\nclass Box:\n    acc: Acc\ndef look(box: Box) -> int:\n    return box.acc.total\n", "    box = Box(Acc(a))\n    add(box.acc, b)\n    return look(box) * 100 + a\n"),
"c_nested_add": ("@dataclass\nclass Box:\n    acc: Acc\ndef deep(box: Box, v: int):\n    add(box.acc, v)\n", "    acc = Acc(a)\n    box = Box(acc)\n    deep(box, b)\n    return acc.total * 100 + a\n"),
"c_box_k": ("@dataclass\nclass Box:\n    acc: Acc\n    k: int\ndef bump(box: Box, v: int):\n    box.k = box.k + v\n", "    box = Box(Acc(a), b)\n    bump(box, 5)\n    return box.k * 100 + a\n"),
"c_read_k": ("@dataclass\nclass Box:\n    acc: Acc\n    k: int\ndef getk(box: Box) -> int:\n    return box.k\n", "    box = Box(Acc(a), b)\n    return getk(box) * 100 + a\n"),
})
HOLD.update({
"c_set_nested": ("@dataclass\nclass Box:\n    acc: Acc\ndef put(box: Box, v: int):\n    box.acc.total = v\n", "    acc = Acc(a)\n    box = Box(acc)\n    put(box, b)\n    return acc.total * 100 + a\n"),
"c_touch_twice": ("@dataclass\nclass Box:\n    acc: Acc\ndef touch(box: Box, v: int):\n    box.acc.total = box.acc.total + v\n", "    acc = Acc(a)\n    box = Box(acc)\n    for i in range(3):\n        touch(box, b)\n    add(acc, 1)\n    return acc.total * 100 + a\n"),
"c_method_nested": ("@dataclass\nclass Box:\n    acc: Acc\n    def push(self, v: int):\n        self.acc.total = self.acc.total + v\n", "    acc = Acc(a)\n    box = Box(acc)\n    box.push(b)\n    return acc.total * 100 + a\n"),
})
HOLD.update({
"l_step": ("def step(acc: Acc, v: int) -> Acc:\n    return Acc(acc.total + v)\n", "    p = Acc(a)\n    for i in range(3):\n        p = step(p, b)\n    return p.total * 100 + a\n"),
"l_step_long": ("def step(acc: Acc, v: int) -> Acc:\n    return Acc(acc.total + v)\n", "    p = Acc(a)\n    for i in range(20):\n        p = step(p, b)\n    return p.total * 100 + a\n"),
"l_step_n": ("def step(acc: Acc, v: int) -> Acc:\n    return Acc(acc.total + v)\n", "    p = Acc(a)\n    for i in range(n):\n        p = step(p, b)\n    return p.total * 100 + a\n"),
"l_ctor": ("", "    p = Acc(a)\n    for i in range(3):\n        p = Acc(p.total + b)\n    return p.total * 100 + a\n"),
"l_ctor_long": ("", "    p = Acc(a)\n    for i in range(20):\n        p = Acc(p.total + b)\n    return p.total * 100 + a\n"),
"l_step_store": ("def step(acc: Acc, v: int) -> Acc:\n    return Acc(acc.total + v)\n", "    p = Acc(a)\n    for i in range(3):\n        add(p, 1)\n        p = step(p, b)\n    return p.total * 100 + a\n"),
})
HOLD.update({
"m_write_then_add": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    acc.total = acc.total + 1\n    add(acc, 5)\n    return acc.total * 100 + a\n"),
"m_write_only": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    acc.total = acc.total + 1\n    return acc.total * 100 + a\n"),
"m_loop_add": ("", "    p = Acc(a)\n    q = Acc(b * 2)\n    if a > b:\n        acc = p\n    else:\n        acc = q\n    for i in range(3):\n        add(acc, b)\n    return acc.total * 100 + a\n"),
"m_arm_step": ("def step(acc: Acc, v: int) -> Acc:\n    return Acc(acc.total + v)\n", "    p = Acc(a)\n    if a > b:\n        p = step(p, 5)\n    return p.total * 100 + a\n"),
})
HOLD.update({
"n_loop_named": ("@dataclass\nclass Box:\n    acc: Acc\n", "    acc = Acc(a)\n    box = Box(acc)\n    t = 0\n    for i in range(3):\n        t = t * 10 + box.acc.total\n        add(box.acc, b)\n    return t * 100 + box.acc.total\n"),
"n_loop_named_nobox": ("", "    acc = Acc(a)\n    t = 0\n    for i in range(3):\n        t = t * 10 + acc.total\n        add(acc, b)\n    return t * 100 + acc.total\n"),
})
HOLD.update({
"n_named_read": ("@dataclass\nclass Box:\n    acc: Acc\n", "    acc = Acc(a)\n    box = Box(acc)\n    n = box.acc.total\n    add(acc, b)\n    return acc.total * 100 + n\n"),
"n_named_second": ("@dataclass\nclass Box:\n    acc: Acc\n", "    acc = Acc(a)\n    add(acc, 1)\n    box = Box(acc)\n    n = acc.total\n    add(acc, b)\n    return box.acc.total * 100 + n\n"),
})
HOLD.update({
"w_param_then_read": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    box.acc.total = box.acc.total + v\n    return box.acc.total * 2\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
"w_param_store_read": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    n = box.acc.total\n    add(box.acc, v)\n    return box.acc.total * 2 + n\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
"w_param_twice": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    box.acc.total = box.acc.total + v\n    box.acc.total = box.acc.total * 2\n    return box.acc.total\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
"p_read": ("@dataclass\nclass Box:\n    acc: Acc\ndef make(v: int) -> Box:\n    return Box(Acc(v))\n", "    p = make(a)\n    return p.acc.total * 100 + b\n"),
"p_store": ("@dataclass\nclass Box:\n    acc: Acc\ndef make(v: int) -> Box:\n    return Box(Acc(v))\n", "    p = make(a)\n    add(p.acc, b)\n    return p.acc.total * 100 + a\n"),
"p_named": ("@dataclass\nclass Box:\n    acc: Acc\ndef make(v: int) -> Box:\n    return Box(Acc(v))\n", "    q = make(a).acc\n    n = q.total\n    add(q, b)\n    return q.total * 100 + n\n"),
"p_named_loop": ("@dataclass\nclass Box:\n    acc: Acc\ndef make(v: int) -> Box:\n    return Box(Acc(v))\n", "    q = make(a).acc\n    t = 0\n    for i in range(3):\n        t = t * 10 + q.total\n        add(q, b)\n    return t * 100 + q.total\n"),
"p_write": ("@dataclass\nclass Box:\n    acc: Acc\ndef make(v: int) -> Box:\n    return Box(Acc(v))\n", "    p = make(a)\n    p.acc.total = p.acc.total + b\n    return p.acc.total * 100 + a\n"),
"p_write_add": ("@dataclass\nclass Box:\n    acc: Acc\ndef make(v: int) -> Box:\n    return Box(Acc(v))\n", "    p = make(a)\n    p.acc.total = p.acc.total + b\n    add(p.acc, 1)\n    return p.acc.total * 100 + a\n"),
"p_two": ("@dataclass\nclass Box:\n    acc: Acc\n    k: int\ndef make(v: int) -> Box:\n    return Box(Acc(v), v + 1)\n", "    p = make(a)\n    add(p.acc, b)\n    return p.acc.total * 100 + p.k\n"),
"p_two_makes": ("@dataclass\nclass Box:\n    acc: Acc\ndef make(v: int) -> Box:\n    return Box(Acc(v))\n", "    p = make(a)\n    q = make(b)\n    add(p.acc, 5)\n    return p.acc.total * 100 + q.acc.total\n"),
})
HOLD.update({
"v_write_read": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    box.acc.total = box.acc.total + v\n    return box.acc.total * 2\n", "    box = Box(Acc(a))\n    return wr(box, b)\n"),
"v_store_read": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    n = box.acc.total\n    add(box.acc, v)\n    return box.acc.total * 2 + n\n", "    box = Box(Acc(a))\n    return wr(box, b)\n"),
"v_twice": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    box.acc.total = box.acc.total + v\n    box.acc.total = box.acc.total * 2\n    return box.acc.total\n", "    box = Box(Acc(a))\n    return wr(box, b)\n"),
"v_named": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    q = box.acc\n    n = q.total\n    q.total = n + v\n    return box.acc.total * 100 + n\n", "    box = Box(Acc(a))\n    return wr(box, b)\n"),
"v_plain": ("def wr(q: Acc, v: int) -> int:\n    n = q.total\n    add(q, v)\n    return q.total * 100 + n\n", "    q = Acc(a)\n    return wr(q, b)\n"),
"v_made": ("def mk(v: int) -> Acc:\n    return Acc(v)\n", "    q = mk(a)\n    n = q.total\n    add(q, b)\n    return q.total * 100 + n\n"),
})
HOLD.update({
"s_self": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def step(self, v: int) -> int:\n        was = self.n\n        self.bump(v)\n        return self.n * 100 + was\n", "    c = Ctr(a, b)\n    return c.step(b)\n"),
"s_self_then": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def step(self, v: int) -> int:\n        was = self.n\n        self.bump(v)\n        return self.n * 100 + was\n", "    c = Ctr(a, b)\n    r = c.step(b)\n    return r * 100 + c.n\n"),
"s_held": ("@dataclass\nclass Rig:\n    acc: Acc\n    k: int\n    def step(self, v: int) -> int:\n        was = self.acc.total\n        add(self.acc, v)\n        return self.acc.total * 100 + was\n", "    r = Rig(Acc(a), b)\n    return r.step(b)\n"),
"v_after": ("def wr(q: Acc, v: int) -> int:\n    add(q, v)\n    return q.total * 100\n", "    q = Acc(a)\n    return wr(q, b)\n"),
"v_write_store": ("def wr(q: Acc, v: int) -> int:\n    q.total = q.total * 2\n    n = q.total\n    add(q, v)\n    return q.total * 100 + n\n", "    q = Acc(a)\n    return wr(q, b)\n"),
"v_loop": ("def wr(q: Acc, v: int) -> int:\n    t = 0\n    for i in range(3):\n        t = t * 10 + q.total\n        add(q, v)\n    return t * 100 + q.total\n", "    q = Acc(a)\n    return wr(q, b)\n"),
})
HOLD.update({
"v_snap": ("def wr(q: Acc, v: int) -> int:\n    n = q.total\n    q.total = v * 3\n    return q.total * 100 + n\n", "    q = Acc(a)\n    return wr(q, b)\n"),
"v_snap_unread": ("def wr(q: Acc, v: int) -> int:\n    n = q.total\n    add(q, v)\n    return n\n", "    q = Acc(a)\n    return wr(q, b)\n"),
})
HOLD.update({
"r_hpu": ("@dataclass\nclass Hpu:\n    oil: int\n    temp: int\n    def step(self, v: int) -> int:\n        was = self.temp\n        self.temp = self.temp + v\n        self.oil = self.oil - 1\n        return was\n@dataclass\nclass Rig:\n    hpu: Hpu\n    def run(self, v: int) -> int:\n        s = self.hpu.step(v)\n        return s * 10 + self.hpu.temp\n    def pass_on(self, v: int) -> int:\n        return self.hpu.step(v)\n", "    h = Hpu(a, b)\n    s = h.step(a)\n    return h.oil * 10000 + h.temp * 100 + s\n"),
"r_run": ("@dataclass\nclass Hpu:\n    oil: int\n    temp: int\n    def step(self, v: int) -> int:\n        was = self.temp\n        self.temp = self.temp + v\n        self.oil = self.oil - 1\n        return was\n@dataclass\nclass Rig:\n    hpu: Hpu\n    def run(self, v: int) -> int:\n        s = self.hpu.step(v)\n        return s * 10 + self.hpu.temp\n    def pass_on(self, v: int) -> int:\n        return self.hpu.step(v)\n", "    r = Rig(Hpu(a, b))\n    s = r.run(a)\n    return r.hpu.temp * 100 + s\n"),
"r_pass": ("@dataclass\nclass Hpu:\n    oil: int\n    temp: int\n    def step(self, v: int) -> int:\n        was = self.temp\n        self.temp = self.temp + v\n        self.oil = self.oil - 1\n        return was\n@dataclass\nclass Rig:\n    hpu: Hpu\n    def run(self, v: int) -> int:\n        s = self.hpu.step(v)\n        return s * 10 + self.hpu.temp\n    def pass_on(self, v: int) -> int:\n        return self.hpu.step(v)\n", "    r = Rig(Hpu(a, b))\n    s = r.pass_on(a)\n    return r.hpu.temp * 1000 + r.hpu.oil * 100 + s\n"),
"r_factory": ("@dataclass\nclass Hpu:\n    oil: int\n    temp: int\n    def step(self, v: int) -> int:\n        was = self.temp\n        self.temp = self.temp + v\n        self.oil = self.oil - 1\n        return was\n@dataclass\nclass Rig:\n    hpu: Hpu\n    def run(self, v: int) -> int:\n        s = self.hpu.step(v)\n        return s * 10 + self.hpu.temp\n    def pass_on(self, v: int) -> int:\n        return self.hpu.step(v)\ndef cab(v: int, w: int) -> Rig:\n    return Rig(Hpu(v, w))\n", "    pack = cab(a, b).hpu\n    n = pack.oil\n    s = pack.step(a)\n    return (pack.temp * 100 + s) * 100 + n * 10 + pack.oil\n"),
})
HOLD.update({
"e_arm_store": ("def wr(q: Acc, v: int) -> int:\n    n = q.total\n    if v > 0:\n        add(q, v)\n    return q.total * 10 + n\n", "    q = Acc(a)\n    return wr(q, b) * 100 + q.total\n"),
"e_arm_read": ("def wr(q: Acc, v: int) -> int:\n    n = 0\n    if v > 0:\n        n = q.total\n    add(q, v)\n    return q.total * 10 + n\n", "    q = Acc(a)\n    return wr(q, b) * 100 + q.total\n"),
"e_prev": ("def wr(q: Acc, v: int) -> int:\n    prev = 0\n    t = 0\n    for i in range(3):\n        add(q, v)\n        t = t * 10 + prev\n        prev = q.total\n    return t\n", "    q = Acc(a)\n    return wr(q, b) * 100 + q.total\n"),
"e_alias": ("def wr(q: Acc, v: int) -> int:\n    r = q\n    n = q.total\n    add(r, v)\n    return r.total * 10 + n\n", "    q = Acc(a)\n    return wr(q, b) * 100 + q.total\n"),
"e_same": ("def two(q: Acc, r: Acc, v: int) -> int:\n    n = q.total\n    add(r, v)\n    return q.total * 10 + n\n", "    q = Acc(a)\n    return two(q, q, b)\n"),
"e_expr": ("def wr(q: Acc, v: int) -> int:\n    n = q.total * 3 + 1\n    add(q, v)\n    return n + q.total\n", "    q = Acc(a)\n    return wr(q, b) * 100 + q.total\n"),
"e_pass": ("def wr(q: Acc, v: int) -> int:\n    n = add(q, q.total)\n    m = q.total\n    add(q, m)\n    return n * 10 + m\n", "    q = Acc(a)\n    return wr(q, b) * 100 + q.total\n"),
"e_other": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def other(self, v: int) -> None:\n        self.k = self.k * 2 + v\n    def go(self, v: int) -> int:\n        was = self.n\n        self.other(v)\n        return self.n * 100 + was + self.k\n", "    c = Ctr(a, b)\n    return c.go(b)\n"),
"e_marm": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def other(self, v: int) -> None:\n        self.k = self.k * 2 + v\n    def go(self, v: int) -> int:\n        was = self.n\n        if v > 0:\n            self.bump(v)\n        return self.n * 100 + was\n", "    c = Ctr(a, b)\n    return c.go(b)\n"),
"e_mloop": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def other(self, v: int) -> None:\n        self.k = self.k * 2 + v\n    def go(self, v: int) -> int:\n        t = 0\n        for i in range(3):\n            was = self.n\n            self.bump(v)\n            t = t * 10 + was\n        return t * 100 + self.n\n", "    c = Ctr(a, b)\n    return c.go(b)\n"),
"e_mlong": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def other(self, v: int) -> None:\n        self.k = self.k * 2 + v\n    def go(self, v: int) -> int:\n        t = 0\n        for i in range(v):\n            was = self.n\n            self.bump(1)\n            t = t + was\n        return t * 100 + self.n\n", "    c = Ctr(a, b)\n    return c.go(b)\n"),
"e_mprev": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def other(self, v: int) -> None:\n        self.k = self.k * 2 + v\n    def go(self, v: int) -> int:\n        was = self.n\n        self.bump(v)\n        mid = self.n\n        self.bump(1)\n        return (self.n * 10 + mid) * 10 + was\n", "    c = Ctr(a, b)\n    return c.go(b)\n"),
})
HOLD.update({
"g_ret_inline": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    return add(box.acc, v)\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
"g_ret_named": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    return add(box.acc, v)\n", "    q = Acc(a)\n    box = Box(q)\n    n = wr(box, b)\n    return q.total * 100 + n\n"),
"g_ret_unused": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    return add(box.acc, v)\n", "    box = Box(Acc(a))\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_kept": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    n = add(box.acc, v)\n    return n\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
"g_stmt": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    add(box.acc, v)\n    return v\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
})
HOLD.update({
"g_named_boxread": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    add(box.acc, v)\n    return v\n", "    q = Acc(a)\n    box = Box(q)\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_touch_inline": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    box.acc.total = box.acc.total + v\n    return v\n", "    box = Box(Acc(a))\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_direct_inline": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    add(box.acc, v)\n    return v\n", "    box = Box(Acc(a))\n    add(box.acc, b)\n    return box.acc.total * 100 + a\n"),
})
HOLD.update({
"g_alias_write": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    q = box.acc\n    q.total = v\n    return v\n", "    box = Box(Acc(a))\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_alias_call": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    q = box.acc\n    add(q, v)\n    return v\n", "    box = Box(Acc(a))\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_alias_arm": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    q = box.acc\n    if v > 0:\n        q.total = v\n    return v\n", "    box = Box(Acc(a))\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_kw": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    add(acc=box.acc, v=v)\n    return v\n", "    box = Box(Acc(a))\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_deep3": ("@dataclass\nclass Box:\n    acc: Acc\ndef mid(box: Box, v: int) -> int:\n    return add(box.acc, v)\ndef wr(box: Box, v: int) -> int:\n    return mid(box, v)\n", "    box = Box(Acc(a))\n    wr(box, b)\n    return box.acc.total * 100 + a\n"),
"g_readonly": ("@dataclass\nclass Box:\n    acc: Acc\ndef seen(acc: Acc) -> int:\n    return acc.total\ndef wr(box: Box, v: int) -> int:\n    return seen(box.acc) + v\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
"g_self": ("@dataclass\nclass Box:\n    acc: Acc\n    def put(self, v: int) -> None:\n        add(self.acc, v)\n", "    box = Box(Acc(a))\n    box.put(b)\n    return box.acc.total * 100 + a\n"),
})
HOLD.update({
"g_deep4": ("@dataclass\nclass Box:\n    acc: Acc\ndef low(box: Box, v: int) -> int:\n    n = box.acc.total\n    add(box.acc, v)\n    return n\ndef mid(box: Box, v: int) -> int:\n    return low(box, v)\ndef wr(box: Box, v: int) -> int:\n    k = mid(box, v)\n    return mid(box, 1) * 7 + k\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
"g_two_held": ("@dataclass\nclass Box:\n    acc: Acc\n@dataclass\nclass Outer:\n    box: Box\ndef wr(o: Outer, v: int) -> int:\n    return add(o.box.acc, v)\n", "    o = Outer(Box(Acc(a)))\n    n = wr(o, b)\n    return o.box.acc.total * 100 + n\n"),
"g_pass_box": ("@dataclass\nclass Box:\n    acc: Acc\n@dataclass\nclass Outer:\n    box: Box\ndef low(box: Box, v: int) -> int:\n    return add(box.acc, v)\ndef wr(o: Outer, v: int) -> int:\n    return low(o.box, v)\n", "    o = Outer(Box(Acc(a)))\n    n = wr(o, b)\n    return o.box.acc.total * 100 + n\n"),
"g_ret_held": ("@dataclass\nclass Box:\n    acc: Acc\ndef got(box: Box) -> Acc:\n    return box.acc\n", "    box = Box(Acc(a))\n    r = got(box)\n    add(r, b)\n    return box.acc.total * 100 + r.total\n"),
"g_loop_pass": ("@dataclass\nclass Box:\n    acc: Acc\ndef wr(box: Box, v: int) -> int:\n    t = 0\n    for i in range(3):\n        t = t * 10 + add(box.acc, v)\n    return t\n", "    box = Box(Acc(a))\n    n = wr(box, b)\n    return box.acc.total * 100 + n\n"),
})
HOLD.update({
"b_len": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    return len(m.parts) * 100 + m.n\n"),
"b_len_empty": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    m = Mac(a)\n    return len(m.parts) * 100 + m.n\n"),
"b_truth": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    if m.parts:\n        return m.n + 100\n    return m.n\n"),
"b_truth_empty": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    m = Mac(a)\n    if m.parts:\n        return m.n + 100\n    return m.n\n"),
"b_index": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    return m.parts[2] * 100 + m.n\n"),
"b_sum": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    t = 0\n    for x in m.parts:\n        t = t + x\n    return t * 100 + m.n\n"),
"b_append": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    m = Mac(a)\n    m.parts.append(b)\n    return len(m.parts) * 100 + m.n\n"),
"b_append_call": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef put(m: Mac, v: int):\n    m.parts.append(v)\n", "    m = Mac(a)\n    put(m, b)\n    return len(m.parts) * 100 + m.n\n"),
"b_dict_set": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    m = Mac(a)\n    m.names[3] = b\n    return m.names[3] * 100 + m.n\n"),
"b_dict_in": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    m = Mac(a)\n    if 3 in m.names:\n        return 1000 + m.n\n    return m.n\n"),
"b_none": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    if m.acc is None:\n        return -1\n    return m.acc.total * 100 + b\n"),
"b_none_yes": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    m = Mac(a)\n    if m.acc is None:\n        return b\n    return m.acc.total * 100 + b\n"),
"b_eq": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    q = made(a)\n    if m.parts == q.parts:\n        return m.n + 100\n    return m.n\n"),
"b_local_list": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    xs = [a, b]\n    m = Mac(a, parts=xs)\n    return xs[1] * 100 + m.n\n"),
"b_share": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\n", "    xs = [a, b]\n    m = Mac(a, parts=xs)\n    xs.append(4)\n    return len(m.parts) * 100 + m.n\n"),
"b_store": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    add(m.acc, b)\n    m.n = m.n + 1\n    return m.acc.total * 100 + m.n\n"),
"b_param": ("from dataclasses import field\n@dataclass\nclass Mac:\n    n: int\n    parts: list = field(default_factory=list)\n    names: dict = field(default_factory=dict)\n    acc: Acc | None = None\ndef made(v: int) -> Mac:\n    m = Mac(v, acc=Acc(v))\n    m.parts = [v, 2, 7]\n    return m\ndef cnt(m: Mac) -> int:\n    return len(m.parts)\n", "    m = made(a)\n    return cnt(m) * 100 + m.n\n"),
})
for _k in [k for k in HOLD if k.startswith("b_")]:
    HOLD["bb" + _k[1:]] = (HOLD[_k][0].replace("    acc: Acc | None = None\n", "").replace(", acc=Acc(v)", ""), HOLD[_k][1])
HOLD.update({
"t_duo": ("@dataclass\nclass Duo:\n    n: int\n    k: int\n    def bump(self, v: int) -> int:\n        self.n = self.n + v\n        return self.k\ndef cab(v: int, w: int) -> Duo:\n    return Duo(v, w)\n", "    d = cab(a, b)\n    k = d.bump(b)\n    return d.n * 100 + k\n"),
})
HOLD.update({
"t_big": ("@dataclass\nclass Duo:\n    n: int\n    k: int\n@dataclass\nclass Big:\n    k: int\n    duo: Duo\n    j: int\n    acc: Acc\ndef put(d: Duo, v: int) -> int:\n    d.n = d.n + v\n    d.k = d.k * 2\n    return d.n\ndef made(v: int, w: int) -> Big:\n    return Big(v + 1, Duo(v, w), w * 3, Acc(v - w))\n", "    p = made(a, b)\n    s = put(p.duo, b)\n    add(p.acc, 5)\n    return ((p.k * 7 + p.duo.n) * 7 + p.duo.k) * 7 + p.j * 11 + p.acc.total * 13 + s\n"),
"t_big_two": ("@dataclass\nclass Duo:\n    n: int\n    k: int\n@dataclass\nclass Big:\n    k: int\n    duo: Duo\n    j: int\n    acc: Acc\ndef put(d: Duo, v: int) -> int:\n    d.n = d.n + v\n    d.k = d.k * 2\n    return d.n\ndef made(v: int, w: int) -> Big:\n    return Big(v + 1, Duo(v, w), w * 3, Acc(v - w))\n", "    p = made(a, b)\n    q = made(b, a)\n    put(q.duo, 3)\n    return ((p.k * 7 + p.duo.n) * 7 + p.duo.k) * 7 + q.duo.n * 11 + q.j * 13 + q.duo.k\n"),
"t_big_write": ("@dataclass\nclass Duo:\n    n: int\n    k: int\n@dataclass\nclass Big:\n    k: int\n    duo: Duo\n    j: int\n    acc: Acc\ndef put(d: Duo, v: int) -> int:\n    d.n = d.n + v\n    d.k = d.k * 2\n    return d.n\ndef made(v: int, w: int) -> Big:\n    return Big(v + 1, Duo(v, w), w * 3, Acc(v - w))\n", "    p = made(a, b)\n    p.k = p.k + b\n    p.duo.k = 9\n    put(p.duo, b)\n    return (p.k * 7 + p.duo.n) * 7 + p.duo.k + p.j\n"),
"t_big_loop": ("@dataclass\nclass Duo:\n    n: int\n    k: int\n@dataclass\nclass Big:\n    k: int\n    duo: Duo\n    j: int\n    acc: Acc\ndef put(d: Duo, v: int) -> int:\n    d.n = d.n + v\n    d.k = d.k * 2\n    return d.n\ndef made(v: int, w: int) -> Big:\n    return Big(v + 1, Duo(v, w), w * 3, Acc(v - w))\n", "    t = 0\n    for i in range(3):\n        p = made(a, i)\n        t = t * 3 + put(p.duo, b) + p.j\n    return t\n"),
"t_big_pass": ("@dataclass\nclass Duo:\n    n: int\n    k: int\n@dataclass\nclass Big:\n    k: int\n    duo: Duo\n    j: int\n    acc: Acc\ndef put(d: Duo, v: int) -> int:\n    d.n = d.n + v\n    d.k = d.k * 2\n    return d.n\ndef made(v: int, w: int) -> Big:\n    return Big(v + 1, Duo(v, w), w * 3, Acc(v - w))\ndef go(p: Big, v: int) -> int:\n    return put(p.duo, v) + p.j\n", "    p = made(a, b)\n    s = go(p, b)\n    return p.duo.n * 100 + s\n"),
})
HOLD.update({
"u_plain": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    p.x = p.x + b\n    return p.x * 10 + p.y\n"),
"u_const": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    p.x = b\n    return p.x * 10 + p.y\n"),
"u_built": ("@dataclass\nclass Box:\n    acc: Acc\n    k: int\ndef mk(v: int) -> Box:\n    return Box(Acc(v), v + 1)\n", "    p = Box(Acc(a), b)\n    p.k = p.k + 1\n    add(p.acc, b)\n    return p.k * 100 + p.acc.total\n"),
"u_mixed": ("@dataclass\nclass Box:\n    acc: Acc\n    k: int\ndef mk(v: int) -> Box:\n    return Box(Acc(v), v + 1)\n", "    p = mk(a)\n    p.k = p.k + b\n    return p.k * 10 + p.acc.total\n"),
"u_loop": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    for i in range(3):\n        p.x = p.x + b\n    return p.x * 10 + p.y\n"),
"u_arm": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    if b > 0:\n        p.x = b\n    return p.x * 10 + p.y\n"),
})
HOLD.update({
"u_held_local": ("@dataclass\nclass Pt:\n    x: int\n    y: int\n@dataclass\nclass Hold:\n    pt: Pt\n    k: int\ndef mk(v: int) -> Hold:\n    return Hold(Pt(v, v + 1), v * 2)\ndef see(p: Pt) -> int:\n    return p.x * 3 + p.y\n", "    h = Hold(Pt(a, b), 4)\n    h.pt.x = h.pt.x + b\n    return h.pt.x * 10 + h.pt.y + h.k\n"),
"u_held_made": ("@dataclass\nclass Pt:\n    x: int\n    y: int\n@dataclass\nclass Hold:\n    pt: Pt\n    k: int\ndef mk(v: int) -> Hold:\n    return Hold(Pt(v, v + 1), v * 2)\ndef see(p: Pt) -> int:\n    return p.x * 3 + p.y\n", "    h = mk(a)\n    h.pt.x = h.pt.x + b\n    return see(h.pt) * 10 + h.k\n"),
"u_held_alias": ("@dataclass\nclass Pt:\n    x: int\n    y: int\n@dataclass\nclass Hold:\n    pt: Pt\n    k: int\ndef mk(v: int) -> Hold:\n    return Hold(Pt(v, v + 1), v * 2)\ndef see(p: Pt) -> int:\n    return p.x * 3 + p.y\n", "    q = mk(a).pt\n    q.x = b\n    return see(q) * 10 + q.y\n"),
"u_see": ("@dataclass\nclass Pt:\n    x: int\n    y: int\n@dataclass\nclass Hold:\n    pt: Pt\n    k: int\ndef mk(v: int) -> Hold:\n    return Hold(Pt(v, v + 1), v * 2)\ndef see(p: Pt) -> int:\n    return p.x * 3 + p.y\ndef mp(v: int):\n    return Pt(v, 5)\n", "    q = mp(a)\n    q.x = q.x + b\n    return see(q) * 10 + q.y\n"),
"u_indirect": ("@dataclass\nclass Pt:\n    x: int\n    y: int\n@dataclass\nclass Hold:\n    pt: Pt\n    k: int\ndef mk(v: int) -> Hold:\n    return Hold(Pt(v, v + 1), v * 2)\ndef see(p: Pt) -> int:\n    return p.x * 3 + p.y\ndef mp(v: int) -> Pt:\n    p = Pt(v, 5)\n    return p\n", "    q = mp(a)\n    q.y = b\n    return see(q) * 10 + q.y\n"),
"u_noann": ("@dataclass\nclass Pt:\n    x: int\n    y: int\n@dataclass\nclass Hold:\n    pt: Pt\n    k: int\ndef mk(v: int) -> Hold:\n    return Hold(Pt(v, v + 1), v * 2)\ndef see(p: Pt) -> int:\n    return p.x * 3 + p.y\ndef mp(v: int):\n    p = Pt(v, 5)\n    return p\n", "    q = mp(a)\n    q.y = b\n    return see(q) * 10 + q.y\n"),
})
HOLD.update({
"u_loop_read": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    t = 0\n    for i in range(3):\n        t = t * 3 + p.x\n        p.x = p.x + b\n        t = t + p.x\n    return t * 10 + p.x + p.y\n"),
"u_loop_long": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    for i in range(b):\n        p.x = p.x + 2\n    return p.x * 10 + p.y\n"),
"u_loop_const": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    for i in range(3):\n        p.x = b\n    p.y = p.x + 1\n    return p.x * 10 + p.y\n"),
"u_loop_before": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    p.x = b\n    n = p.x\n    for i in range(3):\n        p.x = p.x + 1\n    return p.x * 10 + n\n"),
"u_while": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    while p.x < 9:\n        p.x = p.x + 2\n    return p.x * 10 + p.y\n"),
"u_loop_two": ("@dataclass\nclass Pt:\n    x: int\n    y: int\ndef mk(v: int) -> Pt:\n    return Pt(v, v + 1)\n", "    p = mk(a)\n    q = mk(b)\n    for i in range(3):\n        p.x = p.x + q.y\n        q.y = q.y + 1\n    return p.x * 10 + q.y\n"),
})
HOLD.update({
"x_built": ("", "    p = Acc(a)\n    while p.total < 9:\n        add(p, 2)\n    return p.total\n"),
"x_made": ("def mk(v: int) -> Acc:\n    return Acc(v)\n", "    p = mk(a)\n    while p.total < 9:\n        add(p, 2)\n    return p.total\n"),
"x_param": ("def go(p: Acc) -> int:\n    while p.total < 9:\n        p.total = p.total + 2\n    return p.total\n", "    p = Acc(a)\n    return go(p) + b\n"),
"x_param_call": ("def go(p: Acc) -> int:\n    while p.total < 9:\n        add(p, 2)\n    return p.total\n", "    p = Acc(a)\n    return go(p) + b\n"),
})
HOLD.update({
"x_method": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def go(self) -> int:\n        while self.n < 9:\n            self.n = self.n + 2\n        return self.n\n", "    c = Ctr(a, b)\n    return c.go() * 100 + c.n + c.k\n"),
"x_method_call": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def bump(self, v: int) -> None:\n        self.n = self.n + v\n    def go(self) -> int:\n        t = 0\n        while self.n < 9:\n            self.bump(2)\n            t = t + 1\n        return self.n * 10 + t\n", "    c = Ctr(a, b)\n    return c.go() * 100 + c.n + c.k\n"),
"x_named": ("def go(p: Acc, v: int) -> int:\n    n = p.total\n    t = 0\n    while t < n:\n        add(p, 1)\n        t = t + 1\n    return t * 10 + n\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"x_and": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while p.total < 9 and i < 3:\n        add(p, 2)\n        i = i + 1\n    return i\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"x_break": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while p.total < 9:\n        add(p, 2)\n        i = i + 1\n        if i > 2:\n            break\n    return i\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"x_two": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while p.total < i + 5:\n        add(p, 7)\n        i = i + 1\n    return i\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"x_nested": ("def go(p: Acc, v: int) -> int:\n    t = 0\n    for i in range(3):\n        while p.total < i * 5:\n            add(p, 2)\n            t = t + 1\n    return t\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"x_expr": ("", "    p = Acc(a)\n    i = 0\n    while p.total + p.total * 2 < 20:\n        add(p, 3)\n        i = i + p.total\n    return p.total * 100 + i\n"),
"x_const": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while i < p.total:\n        i = i + 1\n    add(p, v)\n    return i\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
})
HOLD.update({
"y_method": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def go(self) -> int:\n        while self.n < 9:\n            self.n = self.n + 2\n        return self.n\n", "    c = Ctr(a, b)\n    return c.go() * 100 + b\n"),
"y_method_aug": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def go(self) -> int:\n        t = 0\n        while self.n < 9:\n            t = t + self.n\n            self.n += 2\n        return self.n * 10 + t\n", "    c = Ctr(a, b)\n    return c.go() * 100 + b\n"),
"y_and": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while p.total < 9 and i < 3:\n        p.total = p.total + 2\n        i = i + 1\n    return i * 10 + p.total\n", "    p = Acc(a)\n    return go(p, b) * 100 + b\n"),
"y_noloopstore": ("@dataclass\nclass Ctr:\n    n: int\n    k: int\n    def go(self) -> int:\n        t = 0\n        i = 0\n        while i < self.n:\n            t = t + self.n\n            i = i + 1\n        self.n = t\n        return t\n", "    c = Ctr(a, b)\n    return c.go() * 100 + b\n"),
})
HOLD.update({
"y_and2": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while i < 3 and p.total < 9:\n        add(p, 2)\n        i = i + 1\n    return i\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"y_and3": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while p.total > -9 and p.total < 9:\n        add(p, 2)\n        i = i + 1\n    return i\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"y_or": ("def go(p: Acc, v: int) -> int:\n    i = 0\n    while p.total < 9 or i < 2:\n        p.total = p.total + 2\n        i = i + 1\n    return i\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
"y_innested": ("def go(p: Acc, v: int) -> int:\n    t = 0\n    while t < 3:\n        while p.total < t * 5:\n            p.total = p.total + 2\n        t = t + 1\n    return t\n", "    p = Acc(a)\n    return go(p, b) * 100 + p.total\n"),
})
HOLD.update({
"c_len": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts = [v, 2]\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef madei(v: int) -> Lot:\n    return Lot(v)\n", "    m = made(a)\n    return len(m.parts) * 100 + m.n\n"),
"c_len_ann": ("class Lot:\n    n: int\n    parts: list\n    def __init__(self, v: int):\n        self.n = v\n        self.parts = [v, 2]\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef madei(v: int) -> Lot:\n    return Lot(v)\n", "    m = made(a)\n    return len(m.parts) * 100 + m.n\n"),
"c_leni": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts = [v, 2]\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef madei(v: int) -> Lot:\n    return Lot(v)\n", "    m = madei(a)\n    return len(m.parts) * 100 + m.n\n"),
"c_leni_ann": ("class Lot:\n    n: int\n    parts: list\n    def __init__(self, v: int):\n        self.n = v\n        self.parts = [v, 2]\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef madei(v: int) -> Lot:\n    return Lot(v)\n", "    m = madei(a)\n    return len(m.parts) * 100 + m.n\n"),
"c_idx": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts = [v, 2]\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef madei(v: int) -> Lot:\n    return Lot(v)\n", "    m = madei(a)\n    return m.parts[0] * 100 + m.n\n"),
"c_dc_nested": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"c_dc_named": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    xs = m.parts\n    return len(xs) * 100 + m.n\n"),
"c_dc_bool": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    return m.n if not m.parts else m.n + 100\n"),
"c_dc_noann": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int):\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    return len(m.parts) * 100 + m.n\n"),
"c_dc_ret": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef got(m: Lot) -> int:\n    return m.n\n", "    m = made(a)\n    q = Lot(b, parts=m.parts)\n    return got(q) * 100 + m.n\n"),
"c_dc_direct": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n", "    return len(made(a).parts) * 100 + b\n"),
"c_dc_while": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    i = 0\n    while i < len(m.parts):\n        i = i + 1\n    return i * 100 + m.n\n"),
})
HOLD.update({
"d_li": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list[int] = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_dii": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: dict[int, int] = field(default_factory=dict)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = {1: v, 2: 7}\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_set": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: set = field(default_factory=set)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = {1, 2, 7}\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_tup": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: tuple = field(default_factory=tuple)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = (v, 2, 7)\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_dict": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: dict = field(default_factory=dict)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = {1: v, 2: 7}\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_held": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n@dataclass\nclass Rig:\n    lot: Lot\ndef rig(v: int) -> Rig:\n    return Rig(made(v))\n", "    r = rig(a)\n    return len(r.lot.parts) * 100 + r.lot.n\n"),
"d_heldname": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n@dataclass\nclass Rig:\n    lot: Lot\ndef rig(v: int) -> Rig:\n    return Rig(made(v))\ndef cnt(v: int) -> int:\n    q = rig(v).lot\n    return len(q.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_li_sum": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list[int] = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    t = 0\n    for x in m.parts:\n        t = t + x\n    return t\n", "    return cnt(a) * 100 + b\n"),
"d_opt": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list | None = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_quoted": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: \"list\" = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
})
HOLD.update({
"d_init_li": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\ndef made(v: int) -> Lot:\n    return Lot(v)\ndef cnt(v: int) -> int:\n    m = made(v)\n    return len(m.parts)\n", "    return cnt(a) * 100 + b\n"),
"d_init_li_root": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\ndef made(v: int) -> Lot:\n    return Lot(v)\n", "    m = made(a)\n    return len(m.parts) * 100 + m.n\n"),
"d_init_li_idx": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\ndef made(v: int) -> Lot:\n    return Lot(v)\n", "    m = made(a)\n    return m.parts[0] * 100 + m.n\n"),
"d_init_local": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\n", "    m = Lot(a)\n    return len(m.parts) * 100 + m.parts[0]\n"),
"d_init_meth": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\n    def cnt(self) -> int:\n        return len(self.parts) + self.parts[0]\ndef made(v: int) -> Lot:\n    return Lot(v)\n", "    m = made(a)\n    return m.cnt() * 100 + b\n"),
})
HOLD.update({
"p2_same": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\ndef same(m: Lot) -> Lot:\n    return m\n", "    m = Lot(a)\n    return len(same(m).parts) * 100 + m.n\n"),
"p2_get": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\nclass Bag:\n    def __init__(self, v: int):\n        self.lot = Lot(v)\n    def get(self) -> Lot:\n        return self.lot\n", "    g = Bag(a)\n    return len(g.get().parts) * 100 + b\n"),
"p2_getidx": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\nclass Bag:\n    def __init__(self, v: int):\n        self.lot = Lot(v)\n    def get(self) -> Lot:\n        return self.lot\n", "    g = Bag(a)\n    return g.get().parts[0] * 100 + b\n"),
"p2_put": ("class Lot:\n    def __init__(self, v: int):\n        self.n = v\n        self.parts: list[int] = [v, 2, 7]\ndef put(m: Lot, v: int) -> Lot:\n    m.parts.append(v)\n    return m\n", "    m = Lot(a)\n    q = put(m, b)\n    return len(q.parts) * 100 + q.parts[3]\n"),
"p2_dcsame": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list[int] = field(default_factory=list)\ndef same(m: Lot) -> Lot:\n    return m\n", "    m = Lot(a, [a, b])\n    return len(same(m).parts) * 100 + m.n\n"),
})
HOLD.update({
"l1_v1": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    return m.n * 100 + b\n"),
"l1_c1": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [1, 2]\n    return m\n", "    m = made(a)\n    return m.n * 100 + b\n"),
"l1_v2": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    q = made(b)\n    return m.n * 100 + q.n\n"),
"l1_c2": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    m.parts = [1, 2]\n    return m\n", "    m = made(a)\n    q = made(b)\n    return m.n * 100 + q.n\n"),
"l1_none2": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v)\n    return m\n", "    m = made(a)\n    q = made(b)\n    return m.n * 100 + q.n\n"),
})
HOLD.update({
"l2_v2": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    k: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v, v + 1)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    q = made(b)\n    return (m.n * 10 + q.k) * 10 + q.n\n"),
"l2_one": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    k: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v, v + 1)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    return m.n * 100 + m.k + b\n"),
"l2_onek": ("from dataclasses import field\n@dataclass\nclass Lot:\n    n: int\n    k: int\n    parts: list = field(default_factory=list)\ndef made(v: int) -> Lot:\n    m = Lot(v, v + 1)\n    m.parts = [v, 2, 7]\n    return m\n", "    m = made(a)\n    return m.k + b\n"),
})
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
if "--audit" in flags:
    # Observation: show the module the final audit reads.
    from src.compiler import identity_concordance as _ic
    _findings = _ic.CorrelationTable.findings
    def _shown(self, module, *a, **k):
        for fname, function in module.functions.items():
            if "planned_region" in fname: continue
            print(f"--- {fname} args={[(x.id, x.dtype) for x in function.args]}")
            for label, block in function.blocks.items():
                print(f"  [{label}] -> {block.successors}")
                for i in block.instrs:
                    print(f"    {None if i.res is None else (i.res.id, i.res.dtype)} = {i.op} {[x.id for x in i.args]} " + str({k: str(v)[:90] for k, v in (i.attributes or {}).items() if k in ("value", "callee", "source_callsite_id", "callsite_id", "field_slot", "binding", "plan_callsite_id")}))
        return _findings(self, module, *a, **k)
    _ic.CorrelationTable.findings = _shown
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
