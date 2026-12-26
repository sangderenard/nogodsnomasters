"""freight_lift_control.step: lower the row's module as written, with the engine_toy modules it reaches admitted by name and path."""
import sys, pathlib, time, traceback, threading
sys.path.insert(0, str(pathlib.Path(__file__).parent))
ROOT = pathlib.Path.cwd(); sys.path.insert(0, str(ROOT))
import probe, faulthandler; faulthandler.cancel_dump_traceback_later()
def _watch(seconds, main=threading.main_thread().ident):
    import traceback as _tb
    for mark in seconds:
        time.sleep(mark)
        frames = _tb.extract_stack(sys._current_frames()[main])
        print(f"WATCH +{mark}s depth {len(frames)}: " + " <- ".join(f"{f.name}:{f.lineno}" for f in reversed(frames[-12:])), flush=True)
threading.Thread(target=_watch, args=([40, 30, 30],), daemon=True).start()
PYABI = "C:/dev/Powershell/nodus/module_library/products/house/freight-lift/module_library/source/tools/freight_lift_control.pyabi"
abi = probe.read_pyabi(PYABI); E = pathlib.Path("C:/dev/Powershell/engine_toy")
sys.path[:0] = [str(E), str(pathlib.Path(abi["source"]).parent)]
from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
from src.compiler.extraction_contract import ExtractionContract
values = [{"function": abi["callable"], "parameter": n, "storage": "scalar", "dtype": k, "rank": 0, "python_type": "builtins.float"} for n, k in abi["inputs"]]
contract = ExtractionContract(ROOT / "extraction_contracts" / "program_extraction.yaml").with_sources(
    [(name, E / f"{name}.py") for name in sys.argv[1].split(",")]).with_program_abi({"records": {}, "bindings": [], "values": values})
text = pathlib.Path(abi["source"]).read_text(encoding="utf-8")
began = time.time(); last = [began]
def progress(line):
    now = time.time()
    if now - last[0] > 4.: print(f"[{now-began:6.1f}] {str(line)[:200]}", flush=True)
    last[0] = now
try:
    module, outputs, exports = lower_ast_source_to_ssa(text, abi["callable"], name=abi["module"], source_module=abi["module"],
                                                       extraction_contract=contract, progress=progress, progress_bars=False)
    print(f"LOWERED in {time.time()-began:.1f}s; functions {len(module.functions)}", flush=True)
except BaseException as error:
    tb = traceback.extract_tb(error.__traceback__)
    print(f"STOP {time.time()-began:.1f}s {type(error).__name__}: {str(error)[:2500]}", flush=True)
    print("  at " + " <- ".join(f"{f.name}:{f.lineno}" for f in reversed(tb[-8:])), flush=True)
    walk2 = error.__traceback__; f2 = None
    while walk2 is not None:
        if walk2.tb_frame.f_code.co_name == "_refuse_unsettled_host_scalars": f2 = walk2.tb_frame
        walk2 = walk2.tb_next
    if f2 is not None:
        from src.compiler.concordance_declarations import SOURCE_VALUE_CLASS
        from src.compiler.identity_concordance import current_identity_book
        L2 = f2.f_locals; g2 = L2["graph"]; scope2 = L2.get("scope"); bk = current_identity_book()
        todo = [int(L2["value_id"])]; done = set()
        while todo and len(done) < 14:
            n = todo.pop(0)
            if n in done or n not in g2.G: continue
            done.add(n); d = g2.G.nodes[n]
            fact = bk.page(SOURCE_VALUE_CLASS).latest((scope2, int(d.get("value_id", n))))
            attrs = {k: (str(v)[:90]) for k, v in (d.get("attributes") or {}).items() if k in ("attribute", "binding_name", "callee", "function", "name", "target", "value", "record_type", "class_identity", "qualified_name")}
            print(f"  CHAIN node {n} op={d.get('op') or d.get('type')} attrs={attrs} class={str(fact)[:200]} parents={[(int(p), str(r)) for p, r in d.get('parents') or ()]}", flush=True)
            todo += [int(p) for p, _ in d.get("parents") or ()]
    walk = error.__traceback__; frame = None
    while walk is not None:
        if walk.tb_frame.f_code.co_name == "strategize_shell_deployment": frame = walk.tb_frame
        walk = walk.tb_next
    if frame is not None:
        L = frame.f_locals; graph = L["graph"]; ft = L.get("function_table"); shells = L.get("function_shell_types") or {}
        print("LOCALS runtime_closure_only", L.get("runtime_closure_only"), "shell refs", sorted(shells)[:40], "n", len(shells), flush=True)
        from src.compiler.concordance_declarations import SOURCE_PURSUIT_ACTIVATION
        from src.compiler.identity_concordance import current_identity_book
        book = current_identity_book()
        for entry in (ft or ()):
            node = entry.metadata.get("source_node")
            inside = node is not None and int(node) in graph.G
            d = graph.G.nodes[int(node)].get("expr_obj") if inside else None
            ident = getattr(d, "_python_source_identity", None) or (getattr(d, "_turing_source_module", None), getattr(d, "_turing_source_qualname", None))
            try: cell = book.latest_ref(SOURCE_PURSUIT_ACTIVATION, tuple(map(str, ident)))
            except Exception as e: cell = repr(e)
            print(f"  FT name={getattr(entry, 'name', None)!r} ref={int(entry.reference.address)} source_node={node} in_graph={inside} ident={ident} activation={'yes' if cell is not None and not isinstance(cell, str) else cell} in_shells={int(entry.reference.address) in shells} meta_keys={sorted(entry.metadata)[:12]}", flush=True)
