"""The stable: creatures of your own, beside those that come with the house.

    python -m creature.stable                       # the maker and the shove page, here; "Send to the stable" puts one in
    python -m creature.stable add mine.glb          # any skinned character file, from the maker, Blender or elsewhere
    python -m creature.stable list

    python -m creature.stable pack mine.glb         # mine.creature beside it, for "Add a creature" on a shove page anywhere

Each is a `.glb` in `stock/stable/`, so the window shows them together on key 6, and they are recorded and trained with the others.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = HERE/"stock"/"stable"
MOST = 64*1024*1024                                # the largest file taken (bytes)


def tidy(name):
    """A name that is only a name."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "creature"


def names():
    return sorted(f.stem for f in HOME.glob("*.glb"))


def packed(file):
    """What a shove page needs to take this creature in: weighed and laid out for the law, as text."""
    from . import anybody, live
    herd = live.Herd([anybody.load(file)])
    return json.dumps(herd.packed(0, tidy(Path(file).stem).replace("-", " ").capitalize()), separators=(",", ":"))


def add(data, name):
    """Keep it, once it has been weighed and laid out without trouble. The name it got: a new one if that was taken."""
    name = plain = tidy(name)
    HOME.mkdir(parents=True, exist_ok=True)
    k = 2
    while (HOME/f"{name}.glb").exists():
        name, k = f"{plain}-{k}", k+1
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder)/f"{name}.glb"
        file.write_bytes(data)
        text = packed(file)
    (HOME/f"{name}.glb").write_bytes(data)
    _at(name).write_text(text, encoding="utf-8")
    return name


def _code():
    import hashlib
    sources = [f for kind in ("*.py", "*.html", "*.json", "maker/*.js") for f in sorted(HERE.glob(kind))]
    return hashlib.sha256(b"".join(f.read_bytes() for f in sources)).hexdigest()[:16]


def _at(name):
    """Where what a page needs of it is kept, for this code and this file."""
    import hashlib

    from .native import cache
    cache().mkdir(parents=True, exist_ok=True)
    return cache()/f"{name}-{hashlib.sha256((HOME/f'{name}.glb').read_bytes()).hexdigest()[:12]}-{_code()}.creature"


def kept(name):
    if not _at(name).is_file():
        _at(name).write_text(packed(HOME/f"{name}.glb"), encoding="utf-8")
    return _at(name).read_text(encoding="utf-8")


def shove_page(folder):
    """The shove page of everything that comes with the house, built once for as long as the code stays the same."""
    from . import anybody, live, nerves, taxonomy, toys, window
    page = Path(folder)/f"shove-{_code()}.html"
    if not page.is_file():
        print("building the shove page: a few minutes, once", flush=True)
        stock = [x for g in (4, 3, 0, 1, 2) for x in window.stock() if x[1] == g]
        herd = live.Herd([(toys if g == 2 else anybody).load(f) for _, g, f in stock])
        for one, (_, g, f) in zip(herd, stock):
            weights = nerves.known(("house-" if g == 2 else "")+f.stem)
            if weights:
                one.learn(weights)
        page.write_text(herd.page([n.replace(" (mech)", "") if g in (2, 3, 4) else taxonomy.at(n) for n, g, _ in stock]), encoding="utf-8")
    return page.read_text(encoding="utf-8")


def serve(port=8790):
    """The maker at /maker and the shove page at /, for this machine only."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Lock

    from .maker import page as maker
    from .native import cache
    own, one_at_a_time = (f"http://127.0.0.1:{port}", f"http://localhost:{port}"), Lock()

    class Hand(BaseHTTPRequestHandler):
        def say(self, code, body, kind="application/json"):
            body = body.encode() if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", kind+"; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                with one_at_a_time:
                    text = shove_page(cache())
                return self.say(200, text, "text/html")
            if path == "/maker":
                return self.say(200, maker(), "text/html")
            if path == "/stable":
                return self.say(200, json.dumps(names()))
            if path.startswith("/stable/") and path[8:] in names():
                with one_at_a_time:
                    text = kept(path[8:])
                return self.say(200, text)
            self.say(404, "{}")

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if not self.path.startswith("/stable/") or self.headers.get("Origin") not in own or not 0 < size <= MOST:
                return self.say(403, json.dumps({"why": "only this machine's own maker puts creatures in"}))
            data = self.rfile.read(size)
            try:
                with one_at_a_time:
                    self.say(200, json.dumps({"name": add(data, self.path[8:])}))
            except Exception as why:
                self.say(422, json.dumps({"why": f"{type(why).__name__}: {why}"[:300]}))

        def log_message(self, *_):
            pass

    print(f"the shove page: http://127.0.0.1:{port}/    the maker: http://127.0.0.1:{port}/maker", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Hand).serve_forever()


if __name__ == "__main__":
    if sys.argv[1:2] == ["add"]:
        for file in map(Path, sys.argv[2:]):
            print(add(file.read_bytes(), file.stem))
    elif sys.argv[1:2] == ["pack"]:
        for file in map(Path, sys.argv[2:]):
            file.with_suffix(".creature").write_text(packed(file), encoding="utf-8")
            print(file.with_suffix(".creature"))
    elif sys.argv[1:] == ["list"]:
        print("\n".join(names()))
    else:
        serve(*map(int, sys.argv[1:2]))
