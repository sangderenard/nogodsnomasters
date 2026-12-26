import ast, sys, time
sys.path.insert(0, ".")
from src.compiler import identity_concordance as concordance
from src.compiler.assignment_normalization import normalize_destructuring_assignments
from src.compiler.concordance_declarations import CLASS_FIELD_DECLARATION
from src.compiler.project_compilation_product import partition_authored_source
from src.compiler.fortran_c_shell import _authored_dataclass_record_views
src = open("F:/nogodsnomasters/engine_toy/engine_cycle_sim.py", encoding="utf-8").read()
ROW = ("engine_cycle_sim", "EngineCycleSim", "_node_conditions")
def view(text):
    tree = ast.parse(text); normalize_destructuring_assignments(tree)
    _authored_dataclass_record_views(tree, source_module="engine_cycle_sim")
def cited(book):
    c = book.latest_ref(CLASS_FIELD_DECLARATION, ROW)
    return [s.row[1:] for s, _ in book.edges_into(c)] if c else None
whole = src
apply_, _ = partition_authored_source(src, "EngineCycleSim._apply_node_effects")
reset, _ = partition_authored_source(src, "EngineCycleSim.reset_damage")
post, _ = partition_authored_source(src, "EngineCycleSim.__post_init__")
print("cut to _apply_node_effects keeps __post_init__:", "def __post_init__" in apply_)
for name, views in {"original whole, then _apply cut": (None, apply_), "original whole, then reset cut": (None, reset), "post_init cut, then _apply cut": (post, apply_), "_apply cut, then post_init cut": (apply_, post), "normalized whole, then _apply cut": (whole, apply_)}.items():
    book, token = concordance.begin_identity_book()
    try:
        for v in views:
            if v is None: _authored_dataclass_record_views(ast.parse(whole), source_module="engine_cycle_sim")
            else: view(v)
        print(name, "-> accepted", book.page(CLASS_FIELD_DECLARATION).latest(ROW).annotation)
    except Exception as e: print(name, "->", type(e).__name__, str(e)[:260])
    finally:
        print("    recorded cites", cited(book)); concordance.end_identity_book(token)
print("=== revisions")
from src.compiler.concordance_declarations import SOURCE_SPAN
book, token = concordance.begin_identity_book()
try:
    view(whole)
    c = book.latest_ref(CLASS_FIELD_DECLARATION, ROW)
    print("recorded:", [(s.row[1:], s.column) for s, _ in book.edges_into(c)])
    try: view(apply_)
    except ValueError: pass
    r = ("engine_cycle_sim", "EngineCycleSim._apply_node_effects", (("body", 3),))
    print("cut view's span now:", book.latest_ref(SOURCE_SPAN, r).column, [book.page(SOURCE_SPAN).cell(r, k) for k in range(2)])
finally: concordance.end_identity_book(token)
for t in (whole, apply_):
    tree = ast.parse(t); normalize_destructuring_assignments(tree)
    f = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_apply_node_effects"); print([ast.unparse(s) for s in f.body[2:5]])
