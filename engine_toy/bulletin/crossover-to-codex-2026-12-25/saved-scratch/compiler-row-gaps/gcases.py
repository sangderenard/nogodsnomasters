CASES["g_list_float"] = ("""
def step(dt, flow):
    return [flow * .5, dt * flow]
def root(x, dt):
    s = step(dt, 2.)
    return x * s[0] + s[1]
""", F2)
CASES["g_list_int"] = ("""
def step(n, m):
    return [n, m + 1]
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s[0] * 100 + s[1]
""", None)
CASES["g_dict_int"] = ("""
def step(n, m):
    return {1: n, 2: m + 1}
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s[1] * 100 + s[2]
""", None)
CASES["g_dict_str_int"] = ("""
def step(n, m):
    return {"a": n, "b": m + 1}
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s["a"] * 100 + s["b"]
""", None)
CASES["g_dict_str_ann"] = ("""
def step(n: int, m: int) -> dict[str, int]:
    return {"a": n, "b": m + 1}
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s["a"] * 100 + s["b"]
""", None)
CASES["g_dict_len"] = ("""
def step(n, m):
    return {"a": n, "b": m + 1}
def root(a: int, b: int) -> int:
    s = step(a, b)
    return len(s) * 100 + a
""", None)
CASES["g_list_ann"] = ("""
def step(n: int, m: int) -> list[int]:
    return [n, m + 1]
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s[0] * 100 + s[1]
""", None)
CASES["g_list_one"] = ("""
def pick(n: int):
    return [n]
def root(a: int, b: int) -> int:
    t = pick(a)
    return len(t) * 10 + t[0] + b
""", None)
CASES["h_mixed"] = ("""
def step(p: float, q: float):
    served = p * q
    return {"flow": served, "starved": served < 1.0, "temp": p + 3.0}
def root(a: float, b: float) -> float:
    s = step(a, b)
    if s["starved"]:
        return s["temp"]
    return s["flow"]
""", F2)
CASES["h_two_calls"] = ("""
def step(n, m):
    return {"a": n, "b": m + 1}
def root(a: int, b: int) -> int:
    s = step(a, b)
    t = step(b, a)
    return s["a"] * 1000 + t["a"] * 100 + s["b"] * 10 + t["b"]
""", None)
CASES["h_store_after"] = ("""
def step(n, m):
    return {"a": n, "b": m + 1}
def root(a: int, b: int) -> int:
    s = step(a, b)
    s["a"] = 7
    s["c"] = b
    return s["a"] * 1000 + s["b"] * 100 + s["c"] * 10 + len(s)
""", None)
CASES["h_loop"] = ("""
def step(n, m):
    return {"a": n, "b": m + 1}
def root(a: int, b: int) -> int:
    t = 0
    for i in range(4):
        s = step(a + i, b)
        t += s["a"] * 10 + s["b"]
    return t
""", None)
CASES["h_formal"] = ("""
def same(d: dict[str, int]):
    return d
def root(a: int, b: int) -> int:
    d = {"a": a, "b": b}
    s = same(d)
    s["a"] = 5
    return d["a"] * 10 + s["b"]
""", None)
CASES["h_two_returns"] = ("""
def step(n, m):
    if n > 2:
        return {"a": n, "b": m}
    return {"a": m, "b": 9}
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s["a"] * 100 + s["b"]
""", None)
CASES["h_get"] = ("""
def step(n, m):
    return {"a": n, "b": m}
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s.get("a", 4) * 100 + s.get("zz", 7) + (1 if "b" in s else 0)
""", None)
CASES["h_missing"] = ("""
def step(n, m):
    return {"a": n, "b": m}
def root(a: int, b: int) -> int:
    s = step(a, b)
    return s["zz"]
""", None)
