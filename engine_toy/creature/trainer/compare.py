"""The native loop beside the same try in Python, after `export.py all` and build/check.exe."""
import csv, pathlib
import numpy as np
at = pathlib.Path(__file__).parent/"build"; theirs, rows = np.load(at/"reference.npz"), list(csv.reader(open(at/"native.csv")))
for n in theirs.files:
    d = np.abs(np.array([x[1:] for x in rows if x[0] == n], float)-theirs[n])
    print(n, "apart at most: upright %.1e, along %.1e m, height %.1e m, hurt %.1e, effort %.1e" % tuple(d.max(0)), "| within 1e-9 for the first", int(np.argmax(d.max(1) > 1e-9)) or len(d), "ticks of", len(d))
