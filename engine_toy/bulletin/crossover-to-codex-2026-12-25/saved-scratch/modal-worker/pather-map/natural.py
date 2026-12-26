"""Pather routes (corner points, straight legs) -> one natural walking line each: least change of curvature, kept clear of walls,
furniture and open door leaves by the pather's own body width, and a hand's width more where there is room."""
import json,glob,sys,time,numpy as np
from multiprocessing import Pool
from scipy.linalg import solveh_banded
from scipy import ndimage as nd
import walkmap as M
GAP=.1; ROOM=.15; _sd={}
def signed(y):
    k=round(y/.05)
    if k not in _sd:
        ok,d=M.level(y); s=d-nd.distance_transform_edt(~ok).astype("f4")*M.CELL; s=nd.gaussian_filter(s,2); gz,gx=np.gradient(s,M.CELL); _sd[k]=(ok,s,gx.astype("f4"),gz.astype("f4"))
    return _sd[k]
def resample(p,gap=GAP):
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(p[:,[0,-1]],axis=0).T))]; keep=np.r_[True,np.diff(s)>1e-9]; p,s=p[keep],s[keep]
    n=max(2,int(round(s[-1]/gap))+1) if len(s)>1 else 1
    return np.stack([np.interp(np.linspace(0,s[-1],n),s,p[:,j]) for j in range(p.shape[1])],1) if n>1 else p
def banded(n,w2,w3):
    A=np.zeros((4,n)) # upper form
    for c,w in (((1,-2,1),w2),((-1,3,-3,1),w3)):
        c=np.array(c,float); k=len(c)
        for i in range(k):
            for j in range(i,k): A[3-(j-i),j:n-k+1+j]+=w*c[i]*c[j]
    return A
def bend(q,y,rounds=60):
    """q: N x 2, ends held."""
    _,s,gx,gz=signed(y); 
    for it in range(rounds):
        if it%15==0: q=resample(q); n=len(q); A=banded(n,40.,400.) if n>=5 else None
        if A is None: return q
        z=q.copy(); c=M.cell(z); d=s[c]; need=np.clip(ROOM-d,0,.12)[:,None]; z+=need*np.stack([gx[c],gz[c]],1); w=1+30*(need[:,0]>0)
        T=A.copy(); w[:2]=w[-2:]=1e6; T[3]+=w; z[0],z[-1]=q[0],q[-1]
        z[1]=q[1]; z[-2]=q[-2]; q=solveh_banded(T,z*w[:,None])
    return q
def fit(q,y):
    ok=signed(y)[0]; raw=resample(q); base=(~ok[M.cell(resample(raw,.04))]).sum()
    for rounds in (60,25,10,4):
        n=resample(bend(raw,y,rounds)); 
        if (~ok[M.cell(resample(n,.04))]).sum()<=base: return n,rounds
    return raw,0
def turn(p):
    d=np.diff(p[:,[0,2]],axis=0); a=np.arctan2(d[:,1],d[:,0]); return np.abs(np.angle(np.exp(1j*np.diff(a)))) if len(a)>1 else np.zeros(1)
def line(job):
    r,i,pts,pre=job; p=np.array(pre+pts,float); keep=np.r_[True,np.abs(np.diff(p,axis=0)).sum(1)>1e-6]; p=p[keep]; out=[]; level=[]; a=0
    for b in range(1,len(p)+1):
        if b==len(p) or abs(p[b,1]-p[b-1,1])>.25:
            q=p[a:b]
            if len(q)>2 or len(q)==2:
                y=float(q[:,1].min()); n,k=fit(q[:,[0,2]],y); s=np.linspace(0,1,len(n)); t=np.linspace(0,1,len(q)); out.append(np.c_[n[:,0],np.interp(s,t,q[:,1]),n[:,1]]); level.append(k)
            else: out.append(q)
            a=b
    n=np.concatenate(out); raw=np.concatenate([p]); return r,i,n.round(3).tolist(),min(level or [0]),float(turn(raw).max()),float(turn(n).max())
if __name__=="__main__":
    t=time.time(); D=json.load(open("points.json")); tails={}; doors=D["doors"]
    for r,i,p in D["routes"]:
        if len(p)>=4 and i not in(None,): tails.setdefault((r,i),p[-3:])
    # through routes: in by one doorway, across the room, out by another
    spot=lambda i,r:np.array(doors[i][2:5] if doors[i][12]<=0 else (doors[i][6:9] if r==doors[i][0] else doors[i][9:12]))
    jobs=[]; seen=set()
    for r,i,p in D["routes"]:
        for e in range(len(doors)):
            if e!=i and r in doors[e][:2] and (r,e,i) not in seen and doors[e][12]<=0 and (r,e) in tails:
                ap=np.array(tails[r,e][0])
                if np.linalg.norm(np.array(p[0])-spot(e,r))<.02: seen.add((r,e,i)); jobs.append((r,i,p[1:],[tails[r,e][2],tails[r,e][1]] if np.linalg.norm(ap-spot(e,r))<1.2 else [p[0]]))
    through=len(jobs)
    if "objects" in sys.argv: jobs=[];through=0
    for f in sorted(glob.glob("object-*.json" if "objects" in sys.argv else "fill-*.json")): jobs+=[(r,i,p[1:],[p[0]]) for r,i,p in json.load(open(f))["routes"]]
    with Pool(8) as pool: L=pool.map(line,jobs,chunksize=40)
    k=np.array([x[3] for x in L]); a=np.degrees([x[4] for x in L]); b=np.degrees([x[5] for x in L])
    print("lines",len(L),"through",through,"fully bent",int((k==60).sum()),"less",int(((k>0)&(k<60)).sum()),"left as the pather gave",int((k==0).sum()),"%.0f s"%(time.time()-t))
    for n,s in (("through",slice(0,through)),("all",slice(None)))[0 if through else 1:]: print(n,"sharpest turn, degrees, before: median %.0f p95 %.0f; after, per 10 cm: median %.1f p95 %.1f"%(np.median(a[s]),np.percentile(a[s],95),np.median(b[s]),np.percentile(b[s],95)))
    json.dump({"through":through,"lines":[x[:4] for x in L],"raw":[(j[3]+j[2]) for j in jobs[:through]]},open("natural-objects.json" if "objects" in sys.argv else "natural.json","w"))
