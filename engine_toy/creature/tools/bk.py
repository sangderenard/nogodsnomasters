import sys,time,json; sys.path[:0]=['.']
from creature import hair,live,native
t=time.time(); k=sys.argv[1]; e=live.extents()
if native._load(k,e) is None: native.compile_kernel(k,e)
print("OK",k,round(time.time()-t),"s")
