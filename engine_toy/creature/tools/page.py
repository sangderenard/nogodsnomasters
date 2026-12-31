import sys,json,os; sys.path[:0]=['.']
import numpy as np
from creature import live, taxonomy as T, toys, anybody as A, window, nerves
import os; S=os.environ.get('CREATURE_OUT','.')+'/'
K=window.stock(); K=[x for g in (4,3,0,1,2) for x in K if x[1]==g]
h=live.Herd([(toys if g==2 else A).load(f) for _,g,f in K])
for c,(_,g,f) in zip(h,K):
    w=nerves.known(('house-' if g==2 else '')+f.stem)
    if w: c.learn(w)
plan=lambda n,g,f: n.replace(" (mech)","") if g in (2,3,4) else T.at(n)
open(S+'live.html','w').write(h.page([plan(*x) for x in K])); print("STEP page",os.path.getsize(S+'live.html')/1e6,[x[0] for x in K],flush=True)
