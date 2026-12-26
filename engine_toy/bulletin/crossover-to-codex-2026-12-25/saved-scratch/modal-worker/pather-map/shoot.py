"""Real pictures at the ordered places: six 92-degree views each through the built raster test program, stitched to 4096x2048."""
import json,subprocess,sys,time,numpy as np
from concurrent.futures import ThreadPoolExecutor
F=json.load(open("../pather/frames.json")); R=json.load(open("../pather/runs.json")); PK="F:/nogodsnomasters/studio-game/lit-lab-house/game"; N=1024
D={"px":(1,0,0),"nx":(-1,0,0),"pz":(0,0,1),"nz":(0,0,-1),"py":(0,1,1e-3),"ny":(0,-1,1e-3)}
def one(j):
    i,k=j; _,x,y,z,_=F[i]; d=D[k]
    a=subprocess.run(["./phong_raster_test.exe",PK,f"f{i}-{k}.f32","--view",str(x),str(y+1.65),str(z),*map(str,d),"92","0","0",str(N),str(N),"1"],capture_output=True,text=True).stdout
    return float(a.split(" ms with its load")[0].split()[-1]) if "ms with its load" in a else None
if __name__=="__main__":
    t=time.time(); J=[(i,k) for r in R.values() for i in r for k in D]
    with ThreadPoolExecutor(6) as p: ms=list(p.map(one,J))
    print(len(J),"views, failed",sum(m is None for m in ms),"%.0f s"%(time.time()-t),"each",np.median([m for m in ms if m]),"ms with its load")
