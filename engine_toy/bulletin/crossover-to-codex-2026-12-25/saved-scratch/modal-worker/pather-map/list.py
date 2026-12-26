"""The laundry list: every map node (doorways, call buttons), every object side, every dense grid point. from = a starting place, to = a destination."""
import json,sys,numpy as np,walkmap as M,struct
G=float(sys.argv[1]); out=[]; nf=nt=0
D=[(d[0],d[1],d[2:5],d[6:9],d[9:12],d[12]) for d in M.doors]
for i,(a,b,t,s,e,tr) in enumerate(D):
    for r,q in ((a,s if tr>0 else t),(b,e if tr>0 else t)): out.append("from %d %.3f %.3f %.3f node"%(r,*q)); nf+=1
for r,q in json.load(open("stands.json"))["starts"]: out.append("from %d %.3f %.3f %.3f object"%(r,*q)); nf+=1
for r,(n,fl) in enumerate(M.rooms):
    seen=set()
    for f in fl:
        o,u,v=f[:3],f[3:6],f[6:]; xs=[o[0]+a*u[0]+b*v[0] for a in(0,1) for b in(0,1)]; zs=[o[2]+a*u[2]+b*v[2] for a in(0,1) for b in(0,1)]
        ix=np.arange(int(np.floor(min(xs)/G)),int(np.ceil(max(xs)/G))+1); iz=np.arange(int(np.floor(min(zs)/G)),int(np.ceil(max(zs)/G))+1); X,Z=np.meshgrid((ix+.5)*G,(iz+.5)*G)
        a=((X-o[0])*u[0]+(Z-o[2])*u[2])/(u@u); b=((X-o[0])*v[0]+(Z-o[2])*v[2])/(v@v); k=(a>=0)&(a<=1)&(b>=0)&(b<=1)
        ok=M.level(o[1])[0][M.cell(np.stack([X[k],Z[k]],1))]
        for x,z in zip(X[k][ok],Z[k][ok]):
            key=(round(x/G-.5),round(z/G-.5),round(o[1]))
            if key not in seen: seen.add(key); out.append("to %d %.3f %.3f %.3f"%(r,x,o[1],z)); nt+=1
open("list.txt","w",newline="\n").write("\n".join(out)+"\n"); print(nf,"starting places",nt,"grid points at",G,"m")
from scipy import ndimage as nd
for y in sorted({round(float(f[1])/.05)*.05 for _,fl in M.rooms for f in fl}):      # clearance pictures the line bending keeps to
    ok,d=M.level(y); s=nd.gaussian_filter(d-nd.distance_transform_edt(~ok).astype("f4")*M.CELL,2).astype("f4")
    open("clear_%d.bin"%round(y/.05),"wb").write(struct.pack("<2i3d",M.W,M.D,M.X0,M.Z0,M.CELL)+ok.astype("u1").tobytes()+s.tobytes())
