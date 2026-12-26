"""The saved house map as the pather reads it: rooms, doorways, solids (door leaves fully open), and a clear/blocked picture per floor height."""
import struct, math, os, numpy as np
from scipy import ndimage as nd
H=os.path.dirname(os.path.abspath(__file__)); B=open(H+"/pather.state","rb").read(); U=struct.unpack_from
RADIUS,STEP,HEAD=.25,.202,1.65+.25; CELL=.025
def boxes(o,n):
    b=np.dtype([("pose","<i4"),("surface","?"),("support","?"),("_","V2"),("rs","<f8"),("c","<f8",3),("r","<f8",3),("lo","<f8",3),("hi","<f8",3),("ax","<f8",(3,3))]); assert b.itemsize==184
    return np.frombuffer(B,b,n,o).copy()
def place(b,R=np.eye(3),pivot=np.zeros(3),to=np.zeros(3)):
    c=(b["c"]-pivot)@R.T+to; e=(np.abs(b["ax"]@R.T)*b["r"][:,:,None]).sum(1); b["lo"],b["hi"]=c-e,c+e; return b
o=8; spawn,n=U("<iQ",B,o); o+=12; rooms=[]
for _ in range(n):
    k,=U("<Q",B,o); name=B[o+8:o+8+k].decode(); o+=8+k; m,=U("<Q",B,o); o+=8
    rooms.append((name,np.array([U("<9d",B,o+80*i) for i in range(m)]).reshape(-1,9))); o+=80*m
m,=U("<Q",B,o); o+=8; doors=[U("<2i3d?7x7d",B,o+96*i) for i in range(m)]; o+=96*m
m,=U("<Q",B,o); o+=8; solids=place(boxes(o,m)); o+=184*m
def rot(axis,a):
    x,y,z=axis; K=np.array([[0,-z,y],[z,0,-x],[-y,x,0]]); return np.eye(3)+math.sin(a)*K+(1-math.cos(a))*K@K
def tail(p):
    count,n=U("<IQ",B,p); p+=12; got=[]
    if not(0<count<1000 and 0<n<1000): return None
    for _ in range(n):
        portal,ordinal,pose,panels=U("<4i",B,p); axis=np.array(U("<3d",B,p+16)); hinge=np.array(U("<3d",B,p+40)); ini,opn=U("<2d",B,p+64); p+=80
        if not(-1<=portal<1000 and 0<=ordinal<count and 0<=panels<64): return None
        t,=U("<Q",B,p); p+=8; track=[]
        if t>5000: return None
        for _ in range(t):
            q,=U("<Q",B,p); p+=8
            if q>100: return None
            track.append(np.array(U("<%dd"%(2*q),B,p)).reshape(-1,2)); p+=16*q
        c,=U("<Q",B,p); p+=8
        if c>5000: return None
        got.append((pose,panels,axis,hinge,ini,opn,track,boxes(p,c))); p+=184*c
    return got if p==len(B) else None
leaves=None
for p in range(len(B)-100,o,-1):
    if B[p+2:p+4]==b"\0\0" and B[p+6:p+12]==b"\0"*6:
        try: leaves=tail(p)
        except struct.error: leaves=None
        if leaves: break
moved=[]
for pose,panels,axis,hinge,ini,opn,track,b in leaves:
    for q in np.unique(b["pose"]):
        s=b[b["pose"]==q].copy()
        if not track: moved.append(place(s,rot(axis,math.radians(opn-ini)),hinge,hinge)); continue
        def frame(ph,k):
            x=ph*(len(track)-1); i=int(x); j=min(i+1,len(track)-1); g=track[i]+(track[j]-track[i])*(x-i); a,c=g[k],g[k+1]
            return np.array([*(a+c)/2,0]),math.atan2(c[1]-a[1],c[0]-a[0])
        k=int(q-pose); (a,aa),(c,cc)=frame(ini,k),frame(opn,k); moved.append(place(s,rot((0,0,1),cc-aa),a,c))
S=np.concatenate([solids]+moved); print(len(rooms),"rooms",len(doors),"doorways",len(solids),"solids",len(leaves),"door leaves",flush=True) if __name__=="__main__" else None
F=np.concatenate([f for _,f in rooms if len(f)])
X0,Z0=-15.,-26.; W,D=int(62/CELL),int(60/CELL); cx=X0+(np.arange(W)+.5)*CELL; cz=Z0+(np.arange(D)+.5)*CELL; _maps={}
def level(y):
    """True where a walker's centre may stand with feet at y, and the distance in metres to the nearest blocked spot."""
    key=round(y/.05)
    if key in _maps: return _maps[key]
    ok=np.zeros((D,W),bool)
    for f in F[np.abs(F[:,1]-y)<=STEP+1e-6]:
        o_,u,v=f[:3],f[3:6],f[6:]; xs=[o_[0]+a*u[0]+b*v[0] for a in(0,1) for b in(0,1)]; zs=[o_[2]+a*u[2]+b*v[2] for a in(0,1) for b in(0,1)]
        i0,i1=np.searchsorted(cx,[min(xs)-CELL,max(xs)+CELL]); j0,j1=np.searchsorted(cz,[min(zs)-CELL,max(zs)+CELL]); gx,gz=np.meshgrid(cx[i0:i1]-o_[0],cz[j0:j1]-o_[2])
        a=(gx*u[0]+gz*u[2])/(u@u); b=(gx*v[0]+gz*v[2])/(v@v); e=CELL
        ok[j0:j1,i0:i1]|=(a>=-e)&(a<=1+e)&(b>=-e)&(b<=1+e)
    hi,lo=S["hi"],S["lo"]
    hit=(hi[:,1]>y+1e-5)&(lo[:,1]<y+HEAD)&~(S["support"]&(hi[:,1]<=y+STEP))
    for b in S[hit]:
        p=RADIUS*b["rs"]; i0,i1=np.searchsorted(cx,[b["lo"][0]-p,b["hi"][0]+p]); j0,j1=np.searchsorted(cz,[b["lo"][2]-p,b["hi"][2]+p]); ok[j0:j1,i0:i1]=False
    dist=nd.distance_transform_edt(ok).astype("f4")*CELL
    _maps[key]=(ok,dist); return _maps[key]
def cell(p): return np.clip(((p[:,1]-Z0)/CELL).astype(int),0,D-1),np.clip(((p[:,0]-X0)/CELL).astype(int),0,W-1)
if __name__=="__main__":
    import json,glob,time
    t=time.time(); R=json.load(open(H+"/points.json"))["routes"]+sum((json.load(open(f))["routes"] for f in glob.glob(H+"/fill-*.json")),[])
    good=bad=0; where={}; worst=[]
    for r,i,pts in R[::5]:
        for a,b in zip(pts,pts[1:]):
            a,b=np.array(a),np.array(b)
            if abs(a[1]-b[1])>.25: continue
            k=max(2,int(np.hypot(*(b-a)[[0,2]])/.05)); q=a+(b-a)*np.linspace(0,1,k)[:,None]; ok,_=level(min(a[1],b[1])); f=ok[cell(q[:,[0,2]])]
            if f.mean()>.97: good+=1
            else: bad+=1; where[rooms[r][0]]=where.get(rooms[r][0],0)+1; worst.append((rooms[r][0],i,a.round(2).tolist(),b.round(2).tolist(),round(float(f.mean()),2)))
    print("pather legs clear by my reading",good,"not",bad,where,"%.0f s"%(time.time()-t),len(_maps),"heights"); [print(w) for w in worst[::max(1,len(worst)//12)]]
