import json,math,os,numpy as np
H=os.path.dirname(os.path.abspath(__file__))
from PIL import Image
F=json.load(open(H+"/../pather-map/frames.json")); R=json.load(open(H+"/runs.json"))
load=lambda n:np.asarray(Image.open(n).convert("RGB").resize((2048,1024),Image.BOX)).astype("f4")
psnr=lambda a,b:10*math.log10(255**2/max(1e-9,float(((a-b)**2).mean())))
for name in ("indoor","garden"):
    ids=R[name]; pos=[(F[i][1],F[i][2],F[i][3]) for i in ids]; A=[load(H+f"/trial/{name}-{k:03d}.webp") for k in range(len(ids))]
    for step in (1,2):
        g=[];near=[];fade=[]
        for k in range(step,len(ids)-step,1):
            a,b,c=k-step,k,k+step; da,dc=math.dist(pos[a],pos[b]),math.dist(pos[c],pos[b])
            if da+dc<.05: continue
            t=da/(da+dc); g.append(da+dc); near.append(max(psnr(A[a],A[b]),psnr(A[c],A[b]))); fade.append(psnr(A[a]*(1-t)+A[c]*t,A[b]))
        print(name,"ends apart m: %.2f..%.2f median %.2f | nearest dB median %.1f | fade dB median %.1f (%.1f..%.1f) n=%d"%(min(g),max(g),np.median(g),np.median(near),np.median(fade),min(fade),max(fade),len(g)))
