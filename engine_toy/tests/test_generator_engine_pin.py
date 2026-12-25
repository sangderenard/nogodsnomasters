"""The generator card's `engine` pin is the whole engine.

A pin handed to another process has to go on exactly as the process that
wrote it would have: that is what reopening a saved house does, and what
moving the row to another machine does. In one process the chip keeps its
sim object, which hides anything the pin leaves out, so every test here
crosses a process boundary, and each process hashes names differently.
"""
from pathlib import Path
import pickle
import subprocess
import sys
import os

import pytest

ROOT = Path(__file__).resolve().parents[1]

CHILD = '''
import pickle, sys
import generator_engine_chip as chip
engine_id, first, last, stop, source, target = sys.argv[1], *map(int, sys.argv[2:5]), *sys.argv[5:7]
load = 20000. if engine_id == chip.PLANT_ENGINE else 900.
engine, seen = ((bytes(8 * chip.state_doubles(engine_id)), 0) if source == "-"
                else pickle.load(open(source, "rb"))["at"][first])
calls, at = [], {}
for call in range(first, last):
    at[call] = (engine, seen)
    out = chip._step(engine_id, .02, int(1 < call < stop), load * (1 + call // 60 % 4), engine, seen, load / 4)
    calls.append(out); engine, seen = out[8], out[9]
pickle.dump({"calls": calls, "at": at}, open(target, "wb"))
'''


def _run(tmp_path, name, seed, engine_id, first, last, stop, source="-"):
    target = tmp_path / f"{name}.pkl"
    env = {**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONPATH": os.pathsep.join(
        [str(ROOT), os.environ.get("PYTHONPATH", "")])}
    done = subprocess.run([sys.executable, "-c", CHILD, engine_id, str(first), str(last), str(stop),
                           str(source), str(target)], cwd=ROOT, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-2000:]
    return target


@pytest.mark.parametrize("engine_id", ("cat-c18-industrial-diesel-500kw-three-phase",
                                       "genset-420cc-ohv-single-5500w-split-phase"))
def test_another_process_goes_on_exactly_from_the_pin(tmp_path, engine_id):
    """Handed over while cranking, while carrying a load, and while running
    down after the stop, the next 13 calls are the same bytes: every output,
    and the pin itself."""
    whole = _run(tmp_path, "whole", 1, engine_id, 0, 233, 200)
    calls = pickle.loads(whole.read_bytes())["calls"]
    assert any(call[2] for call in calls), "the engine never ran"
    for first in (12, 150, 220):
        part = pickle.loads(_run(tmp_path, f"from{first}", 2, engine_id, first, first + 13, 200,
                                 whole).read_bytes())["calls"]
        for call, (got, want) in enumerate(zip(part, calls[first:first + 13]), first):
            assert got == want, (first, call, [n for n, (a, b) in enumerate(zip(got, want)) if a != b])


CANVAS = '''
import ctypes as C, os, pickle, sys
class Module(C.Structure): _fields_ = [("x", C.c_int32), ("y", C.c_int32), ("w", C.c_int32), ("h", C.c_int32), ("label", C.c_char * 64)]
dll, verb, canvas, source, target = sys.argv[1:6]
os.add_dll_directory(os.path.dirname(os.path.abspath(dll))); n = C.CDLL(os.path.abspath(dll))
n.nodus_headless_create.restype = n.nodus_headless_module_object_field.restype = C.c_void_p
for name in ("destroy", "add_module", "set_module_class", "module_object_field", "save_file", "load_file"):
    getattr(n, "nodus_headless_" + name).argtypes = {"destroy": [C.c_void_p], "add_module": [C.c_void_p, C.POINTER(Module)],
        "set_module_class": [C.c_void_p, C.c_int32, C.c_char_p], "save_file": [C.c_void_p, C.c_char_p], "load_file": [C.c_void_p, C.c_char_p],
        "module_object_field": [C.c_void_p, C.c_int32, C.c_char_p, C.POINTER(C.c_uint64), C.POINTER(C.c_char_p)]}[name]
def field(graph, table, name):
    count, storage = C.c_uint64(), C.c_char_p()
    at = n.nodus_headless_module_object_field(graph, table, name.encode(), C.byref(count), C.byref(storage)); assert at, name
    return at, count.value * {b"float64": 8, b"int64": 8, b"int32": 4, b"uint8": 1}[storage.value]
g = n.nodus_headless_create()
if verb == "save":
    text, values = pickle.load(open(source, "rb")); table = n.nodus_headless_add_module(g, C.byref(Module(0, 0, 160, 80, b"engine card")))
    assert n.nodus_headless_set_module_class(g, table, text.encode())
    for name, data in values.items():
        at, size = field(g, table, name); assert size == len(data), (name, size, len(data)); C.memmove(at, data, size)
    assert n.nodus_headless_save_file(g, canvas.encode())
else:
    assert n.nodus_headless_load_file(g, canvas.encode()), "the saved canvas did not open"
    names = pickle.load(open(source, "rb"))[1]; pickle.dump({k: C.string_at(*field(g, 0, k)) for k in names}, open(target, "wb"))
n.nodus_headless_destroy(g)
'''


@pytest.mark.parametrize("engine_id", ("cat-c18-industrial-diesel-500kw-three-phase",
                                       "genset-420cc-ohv-single-5500w-split-phase"))
def test_a_canvas_saved_and_reopened_goes_on_exactly(tmp_path, engine_id):
    """The card keeps its pins as the fields of its own table, and a canvas
    save carries every field of a table. The card's exported class, holding a
    running engine, is saved by Nodus, opened by another process, and handed
    to a third: its next 13 calls are the uninterrupted run's. No graph is
    stepped here. NODUS_HEADLESS_DLL names the Nodus library to save with."""
    dll = os.environ.get("NODUS_HEADLESS_DLL")
    if not dll:
        pytest.skip("NODUS_HEADLESS_DLL names no Nodus library")
    from generator_engine_chip import export_generator_card
    card = export_generator_card(engine_id, "board", tmp_path / "card")
    text = (tmp_path / "card" / card["class"]).read_text(encoding="utf-8")
    fields = {line.split()[1]: line.split()[2:] for line in text.splitlines() if line.startswith("field ")}
    whole = _run(tmp_path, "whole", 1, engine_id, 0, 163, 200)
    run = pickle.loads(whole.read_bytes())
    engine, seen = run["at"][150]
    assert fields["engine"] == ["float64", str(len(engine) // 8)]
    given, back, canvas = tmp_path / "given.pkl", tmp_path / "back.pkl", tmp_path / "house.canvas"
    given.write_bytes(pickle.dumps((text, {"engine": engine})))
    for verb in ("save", "open"):
        done = subprocess.run([sys.executable, "-c", CANVAS, dll, verb, str(canvas), str(given), str(back)],
                              capture_output=True, text=True)
        assert done.returncode == 0, done.stderr[-2000:]
    reopened = pickle.loads(back.read_bytes())["engine"]
    assert reopened == engine
    run["at"][150] = (reopened, seen)
    house = tmp_path / "house.pkl"
    house.write_bytes(pickle.dumps(run))
    part = pickle.loads(_run(tmp_path, "part", 2, engine_id, 150, 163, 200, house).read_bytes())["calls"]
    assert part == run["calls"][150:163]


def test_an_engine_that_has_not_started_comes_back_unstarted(tmp_path):
    """A stopped engine has published nothing. Its pin must say so, and not
    hand back zeros for a temperature nobody has measured."""
    engine_id = "genset-420cc-ohv-single-5500w-split-phase"
    whole = _run(tmp_path, "whole", 1, engine_id, 0, 15, 200)
    calls = pickle.loads(whole.read_bytes())["calls"]
    part = pickle.loads(_run(tmp_path, "part", 2, engine_id, 1, 14, 200, whole).read_bytes())["calls"]
    assert part == calls[1:14]
