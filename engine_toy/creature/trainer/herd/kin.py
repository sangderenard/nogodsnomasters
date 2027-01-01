"""The bodies that share the one chip, and the order their joints are laid in: every pin in a slot after the pin it hangs on, so that one layout holds them all."""
from body import *
import json
from creature import toys
#: the name here, the file's name in window.stock, and its branch of the family tree
CAST = {"Dog": ("Dog", "Dog"), "Horse": ("Horse", "Horse"), "Hen": ("Hen", "Hen"), "Person": ("Person", "Person"), "Theropod": ("Theropod", "Theropod"), "Frog": ("Frog", "Frog"), "Lizard": ("Lizard", "Lizard"),
        "Elephant": ("Elephant", "Elephant"), "Bear": ("Black bear", "Black bear"), "Hare": ("Hare", "Hare"), "Cartoon-fox": ("House red fox", "Red fox"), "Cartoon-hare": ("House hare", "Hare")}
KINDS = {n: (g, f) for n, g, f in window.stock()}; made = {}
def whole(name):
    """The file's body, with its mesh and its skeleton."""
    if name not in made: group, file = KINDS[CAST[name][0]]; made[name] = toys.load(file) if group == 2 else anybody.load(file)
    return made[name]
def kin(name): return dynamics.Dynamics(whole(name).skeleton, tensors="numpy")
def parents(d): return [int(b)-1 for b in d.plan["before"]]
def depths(up):
    out = [0]*len(up)
    for i, p in enumerate(up): out[i] = out[p]+1 if p >= 0 else 0
    return out
def lay(up, widths):
    """A level for every pin, the ones with the longest chain beyond them first; None when they do not fit."""
    n = len(up); tail = [0]*n
    for i in sorted(range(n), key=lambda i: -depths(up)[i]):
        if up[i] >= 0: tail[up[i]] = max(tail[up[i]], tail[i]+1)
    at, left = [None]*n, set(range(n))
    for l, w in enumerate(widths):
        ready = sorted((i for i in left if up[i] < 0 or (at[up[i]] is not None and at[up[i]] < l)), key=lambda i: (-tail[i], i))[:w]
        for i in ready: at[i] = l
        left -= set(ready)
    return None if left else at
def layout(ups):
    L = max(max(depths(u)) for u in ups)+1; W = [max(sum(x == l for x in depths(u)) for u in ups) for l in range(L)]; ok = lambda w: all(lay(u, w) for u in ups)
    better = True
    while better:
        better = False
        for l in sorted(range(L), key=lambda l: -W[l]):
            if W[l] > 1:
                W[l] -= 1
                if ok(W): better = True
                else: W[l] += 1
    return W
if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    ds = {}
    for k in CAST:
        try: ds[k] = kin(k)
        except Exception as e: print(k, "FAILED", type(e).__name__, str(e)[:150], flush=True)
    ups = {k: parents(d) for k, d in ds.items()}; W = layout(list(ups.values()))
    for k, d in ds.items(): print(f"{k:14s} pins {len(d.pins)} parts {len(d.mass)} touches {len(d.contact_n)} deep {max(depths(ups[k]))+1} tall {d.tall:.2f} dt {d.sample/2:.5f}")
    print("levels", len(W), "slots", sum(W), W, "parts", max(len(d.mass) for d in ds.values()), "touches", max(len(d.contact_n) for d in ds.values()))
    json.dump({"widths": W, "parts": max(len(d.mass) for d in ds.values()), "touches": max(len(d.contact_n) for d in ds.values()), "slots": {k: lay(u, W) for k, u in ups.items()}}, open("layout.json", "w"))
