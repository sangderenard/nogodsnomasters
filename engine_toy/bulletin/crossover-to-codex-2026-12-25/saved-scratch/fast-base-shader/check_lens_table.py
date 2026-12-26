import sys, ast, pathlib, math, itertools
# check_lens_table.py <empty output folder>: the Player Camera's lens table as a package would get it.
T=W="F:/nogodsnomasters"; T+="/turing"   # or the folders of your own checkouts
sys.path[:0]=[T,W,W+"/engine_toy"]
import importlib.util
src=pathlib.Path(W+"/engine_toy/house_resident.py").read_text(encoding="utf-8")
tree=ast.parse(src); found=None
for n in ast.walk(tree):
    if isinstance(n,ast.Dict) and any(isinstance(k,ast.Constant) and k.value=="lenses" for k in n.keys):
        found=n
print(ast.unparse(found)[:600])
optics=eval(compile(ast.Expression(found),"d","eval"),{})
from src.compiler.machine_studio_property_target import _package_camera_optics
out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
r=_package_camera_optics(optics,out,pathlib.Path("F:/nogodsnomasters/spectral-analyzer"))
print("returned",r)
t=(out/"camera-optics.txt").read_text().splitlines()
print(t[:3],len(t)-2)
rows=[list(map(float,l.split())) for l in t[2:]]
seen={}
for r in rows: seen.setdefault(r[0],[set(),set()]); seen[r[0]][0].add(r[2]); seen[r[0]][1].add(r[1])
for f,(n,u) in seen.items(): print(f,"mm stops",sorted(n),"focus",sorted(u))
print("largest pupil radius mm",max(r[6] for r in rows)*1000)
