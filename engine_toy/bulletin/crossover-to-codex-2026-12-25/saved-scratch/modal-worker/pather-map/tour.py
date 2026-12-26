"""The density places in walking order: nearest next place first, then untangled (2-opt); a step through a wall counts four times."""
import json,time,numpy as np,walkmap as M
P=json.load(open("places-density.json"))["floors"]; Y={"base":0.,"ground":3.,"up":6.31,"plant":-4.4}; frames=[]
for k in ("ground","base","plant","up"):
    q=np.array(P[k]); xy=q[:,:2]; n=len(q); D=np.hypot(*(xy[:,None]-xy[None]).transpose(2,0,1)); ok=M.level(Y[k])[0]
    if k=="plant": ok=ok|M.level(-2.1)[0]
    iu,ju=np.nonzero(np.triu(D<9,1)); t=np.linspace(0,1,90)[None,:,None]; seg=(xy[iu][:,None]*(1-t)+xy[ju][:,None]*t).reshape(-1,2); vis=(ok[M.cell(seg)].reshape(-1,90).mean(1)>.97)
    W=D*4; W[iu[vis],ju[vis]]=W[ju[vis],iu[vis]]=D[iu[vis],ju[vis]]
    left=np.ones(n,bool); o=[0]; left[0]=False
    while left.any(): w=np.where(left,W[o[-1]],np.inf); o.append(int(w.argmin())); left[o[-1]]=False
    o=np.array(o); began=time.time(); better=True
    while better and time.time()-began<12:
        better=False
        for i in range(1,n-2):
            a,b=o[i-1],o[i]; c=o[i+1:n-1]; d=o[i+2:n]; g=W[a,c]+W[b,d]-W[a,b]-W[c,d]; j=int(g.argmin()) if len(g) else 0
            if len(g) and g[j]<-1e-9: o[i:i+2+j]=o[i:i+2+j][::-1]; better=True
    s=D[o[:-1],o[1:]]; v=W[o[:-1],o[1:]]>D[o[:-1],o[1:]]+1e-9
    print(k,n,"places, step median %.2f m, 90%% under %.2f m, steps through a wall or over 9 m: %d"%(np.median(s),np.percentile(s,90),v.sum()))
    frames+=[(k,float(x),Y[k],float(z),float(g)) for x,z,g in q[o]]
json.dump(frames,open("frames.json","w")); print(len(frames),"frames")
F=[(i,f) for i,f in enumerate(frames)]
import collections
def run(n,test):
    best=None
    for i in range(len(frames)-n):
        w=frames[i:i+n]
        if all(test(f) for f in w):
            d=[np.hypot(a[1]-b[1],a[3]-b[3]) for a,b in zip(w,w[1:])]
            if max(d)<4.5 and (best is None or sum(d)<best[0]): best=(sum(d),i,max(d))
    return best
inside=lambda f:f[0]=="ground" and 2.4<f[1]<25.8 and -3.6<f[3]<4.4
garden=lambda f:f[0]=="ground" and f[3]<-6 and f[4]>1.5
a,b=run(16,inside),run(8,garden); print("indoor run",a,"garden run",b); json.dump({"indoor":list(range(a[1],a[1]+16)),"garden":list(range(b[1],b[1]+8))},open("runs.json","w"))
