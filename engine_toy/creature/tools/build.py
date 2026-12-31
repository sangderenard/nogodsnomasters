import sys,time; sys.path[:0]=['.']
from creature import hair,live,native
from concurrent.futures import ThreadPoolExecutor
e=live.extents(); t=time.time()
names=list(dict.fromkeys(k.split(':')[0] for k in live.ORDER))
slow=['wants','solves','motion','drives','launch','plan','goals','contact','masses']
names.sort(key=lambda k:slow.index(k) if k in slow else 99)
def one(k):
    try: native.kernels(e,(k,)); print('OK',k,round(time.time()-t),flush=True)
    except Exception as x: print('BAD',k,str(x)[-600:],flush=True)
with ThreadPoolExecutor(4) as p: list(p.map(one,names))
print('DONE',round(time.time()-t),flush=True)
