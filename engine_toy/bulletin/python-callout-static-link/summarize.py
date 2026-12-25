"""Median and range per form from wsl_measure.sh output. usage: summarize.py FILE"""
import re, statistics, sys
rows = {}
for line in open(sys.argv[1], encoding="utf-8"):
    m = re.match(r"(\S+) round=\d+ dlopen_ms=([\d.]+) first_call_ms=([\d.]+) ok=1 out=1 .* per_call_ns_median=([\d.]+)", line)
    if m:
        rows.setdefault(m.group(1), []).append(tuple(map(float, m.groups()[1:])))
print(f"{'form':15} {'runs':>4} {'dlopen ms':>22} {'first call ms':>22} {'load+first ms':>22} {'per call ns':>22}")
def cell(values):
    return f"{statistics.median(values):8.2f} ({min(values):.2f}-{max(values):.2f})"
for form, values in rows.items():
    d = [v[0] for v in values]; f = [v[1] for v in values]; p = [v[2] for v in values]
    print(f"{form:15} {len(values):>4} {cell(d):>22} {cell(f):>22} {cell([a + b for a, b in zip(d, f)]):>22} {cell(p):>22}")
