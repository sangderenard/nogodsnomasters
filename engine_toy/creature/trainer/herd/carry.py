"""A brain saved before tokens were added, carried over: the old rows as they were, the new ones fresh.   carry.py <old board.txt> <old brain> <new brain>"""
import pathlib, sys
from cards import *
old = next(l.split() for l in open(sys.argv[1]) if l.startswith("weights ")); was = {old[i]: int(old[i+1]) for i in range(2, 2+2*int(old[1]), 2)}
raw = np.fromfile(sys.argv[2]); many = sum(was.values()); assert raw.size == 2+3*many, "that brain is not that board's"
new = fresh(); out = [raw[:2]]
for k in range(3):                                                           # the weights, and Adam's two memories of each
    at = 2+k*many
    for name, v in new.items():
        row = raw[at:at+was[name]]; at += was[name]; grown = v.size-row.size; assert grown == 0 or name == "token" and grown > 0 and row.size % TOKEN == 0, name
        out.append(np.r_[row, v.ravel()[row.size:]*(1. if k == 0 else 0.)])
pathlib.Path(sys.argv[3]).parent.mkdir(exist_ok=True); np.concatenate(out).tofile(sys.argv[3]); print("carried", many, "weights into", sum(v.size for v in new.values()), "after", int(raw[1]), "rounds")
