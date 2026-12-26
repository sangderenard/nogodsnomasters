import sys, time, pathlib, faulthandler
faulthandler.enable()
sys.path.insert(0, str(pathlib.Path.cwd()))
from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
from src.compiler.extraction_contract import ExtractionContract
SHEET = pathlib.Path.cwd() / "extraction_contracts" / "program_extraction.yaml"
CASES = {
"A_branch_const_then_int": ('''
GRID, PARALLEL, ISLAND = 0, 1, 2
def root(a, mode):
    if not (a > 1.):
        mode = GRID
    elif a <= .9:
        mode = ISLAND
    else:
        mode = PARALLEL
    return (int(mode), a*2.)
''', {"a": "float64", "mode": "float64"}),
"B_compare_and_assign": ('''
GRID, PARALLEL, ISLAND = 0, 1, 2
def root(a, mode):
    cheaper = a < 2.*(1.-.05 if mode == GRID else 1.+.05)
    if not cheaper:
        mode = GRID
    elif a <= .9:
        mode = ISLAND
    else:
        mode = PARALLEL
    out = a if mode == ISLAND else a*.8 if mode == PARALLEL else 0.
    return (int(mode), out)
''', {"a": "float64", "mode": "float64"}),
"C_through_helper": ('''
GRID, PARALLEL, ISLAND = 0, 1, 2
def _step(a, mode):
    cheaper = a < 2.*(1.-.05 if mode == GRID else 1.+.05)
    if not cheaper:
        mode = GRID
    elif a <= .9:
        mode = ISLAND
    else:
        mode = PARALLEL
    out = a if mode == ISLAND else a*.8 if mode == PARALLEL else 0.
    return (int(mode), out)
def root(a, mode):
    return _step(a, mode)
''', {"a": "float64", "mode": "float64"}),
"D_uint8_and_not": ('''
def root(flag, seen, x):
    if flag and not seen:
        x += 1.
    seen = int(bool(flag))
    return (x, seen)
''', {"flag": "uint8", "seen": "uint8", "x": "float64"}),
"E_int64_and_not": ('''
def root(flag, seen, x):
    if flag and not seen:
        x += 1.
    seen = int(bool(flag))
    return (x, seen)
''', {"flag": "int64", "seen": "int64", "x": "float64"}),
"F_range_unpack": ('''
IDLE, UP, DOWN = range(3)
def root(command, x):
    if command == UP:
        x += 1.
    return (x, int(command))
''', {"command": "float64", "x": "float64"}),
"G_literal_unpack": ('''
IDLE, UP, DOWN = 0, 1, 2
def root(command, x):
    if command == UP:
        x += 1.
    return (x, int(command))
''', {"command": "float64", "x": "float64"}),
"H_direct_object_fields": ('\nfrom dataclasses import dataclass, field\n@dataclass\nclass Pack:\n    oil_l: float = 0.\n    temp_k: float = 293.15\n    heat_w: float = 0.\n    def step(self, dt, flow):\n        self.temp_k += dt * flow\n        return {"delivered": flow * .5, "t": self.temp_k}\n@dataclass\nclass Machine:\n    identity: str\n    parts: list = field(default_factory=list)\n    hpu: Pack | None = None\ndef cabinet() -> Machine:\n    m = Machine(identity="x", hpu=Pack(oil_l=360.))\n    pass\n    return m\ndef root(x, dt):\n    pack = Pack(oil_l=360.)\n    pack.temp_k = max(293.15, x)\n    pack.heat_w = dt * 3.\n    return (pack.oil_l * 2., pack.temp_k + pack.heat_w)\n', {"x": "float64", "dt": "float64"}),
"I_factory_optional_field": ('\nfrom dataclasses import dataclass, field\n@dataclass\nclass Pack:\n    oil_l: float = 0.\n    temp_k: float = 293.15\n    heat_w: float = 0.\n    def step(self, dt, flow):\n        self.temp_k += dt * flow\n        return {"delivered": flow * .5, "t": self.temp_k}\n@dataclass\nclass Machine:\n    identity: str\n    parts: list = field(default_factory=list)\n    hpu: Pack | None = None\ndef cabinet() -> Machine:\n    m = Machine(identity="x", hpu=Pack(oil_l=360.))\n    pass\n    return m\ndef root(x, dt):\n    pack = cabinet().hpu\n    pack.temp_k = max(293.15, x)\n    pack.heat_w = dt * 3.\n    return (pack.oil_l * 2., pack.temp_k + pack.heat_w)\n', {"x": "float64", "dt": "float64"}),
"J_factory_plain_field": ('\nfrom dataclasses import dataclass, field\n@dataclass\nclass Pack:\n    oil_l: float = 0.\n    temp_k: float = 293.15\n    heat_w: float = 0.\n    def step(self, dt, flow):\n        self.temp_k += dt * flow\n        return {"delivered": flow * .5, "t": self.temp_k}\n@dataclass\nclass Machine:\n    identity: str\n    parts: list = field(default_factory=list)\n    hpu: Pack = None\ndef cabinet() -> Machine:\n    m = Machine(identity="x", hpu=Pack(oil_l=360.))\n    pass\n    return m\ndef root(x, dt):\n    pack = cabinet().hpu\n    pack.temp_k = max(293.15, x)\n    pack.heat_w = dt * 3.\n    return (pack.oil_l * 2., pack.temp_k + pack.heat_w)\n', {"x": "float64", "dt": "float64"}),
"K_factory_mutated_list": ('\nfrom dataclasses import dataclass, field\n@dataclass\nclass Pack:\n    oil_l: float = 0.\n    temp_k: float = 293.15\n    heat_w: float = 0.\n    def step(self, dt, flow):\n        self.temp_k += dt * flow\n        return {"delivered": flow * .5, "t": self.temp_k}\n@dataclass\nclass Machine:\n    identity: str\n    parts: list = field(default_factory=list)\n    hpu: Pack | None = None\ndef cabinet() -> Machine:\n    m = Machine(identity="x", hpu=Pack(oil_l=360.))\n    m.parts = [1, 2]\n    return m\ndef root(x, dt):\n    pack = cabinet().hpu\n    pack.temp_k = max(293.15, x)\n    pack.heat_w = dt * 3.\n    return (pack.oil_l * 2., pack.temp_k + pack.heat_w)\n', {"x": "float64", "dt": "float64"}),
"L_method_dict_result": ('\nfrom dataclasses import dataclass, field\n@dataclass\nclass Pack:\n    oil_l: float = 0.\n    temp_k: float = 293.15\n    heat_w: float = 0.\n    def step(self, dt, flow):\n        self.temp_k += dt * flow\n        return {"delivered": flow * .5, "t": self.temp_k}\n@dataclass\nclass Machine:\n    identity: str\n    parts: list = field(default_factory=list)\n    hpu: Pack | None = None\ndef cabinet() -> Machine:\n    m = Machine(identity="x", hpu=Pack(oil_l=360.))\n    pass\n    return m\ndef root(x, dt):\n    pack = Pack(oil_l=360.)\n    pack.temp_k = max(293.15, x)\n    s = pack.step(dt, 2.)\n    return (pack.oil_l * s["delivered"], pack.temp_k)\n', {"x": "float64", "dt": "float64"}),
"M_factory_method_dict": ('\nfrom dataclasses import dataclass, field\n@dataclass\nclass Pack:\n    oil_l: float = 0.\n    temp_k: float = 293.15\n    heat_w: float = 0.\n    def step(self, dt, flow):\n        self.temp_k += dt * flow\n        return {"delivered": flow * .5, "t": self.temp_k}\n@dataclass\nclass Machine:\n    identity: str\n    parts: list = field(default_factory=list)\n    hpu: Pack | None = None\ndef cabinet() -> Machine:\n    m = Machine(identity="x", hpu=Pack(oil_l=360.))\n    m.parts = [1, 2]\n    return m\ndef root(x, dt):\n    pack = cabinet().hpu\n    pack.temp_k = max(293.15, x)\n    s = pack.step(dt, 2.)\n    return (pack.oil_l * s["delivered"], pack.temp_k)\n', {"x": "float64", "dt": "float64"}),
}
for name in (sys.argv[1:] or CASES):
    text, kinds = CASES[name]
    values = [{"function": "root", "parameter": p, "storage": "scalar", "dtype": k, "rank": 0,
               "python_type": "builtins.float" if k == "float64" else "builtins.int"} for p, k in kinds.items()]
    contract = ExtractionContract(SHEET).with_program_abi({"records": {}, "bindings": [], "values": values})
    began = time.time()
    try:
        module, outputs, exports = lower_ast_source_to_ssa(text, "root", name="mini", extraction_contract=contract, progress=lambda _: None, progress_bars=False)
        print(f"{name}: LOWERED {time.time()-began:.1f}s", flush=True)
    except Exception as error:
        print(f"{name}: STOP {time.time()-began:.1f}s {type(error).__name__}: {str(error)[:330]}", flush=True)
