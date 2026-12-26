import pickle,numpy as np
M=[(n,v.reshape(-1,3,3)) for n,v,_,_ in pickle.load(open("F:/scratch/house-next-lay/meshes.pkl","rb")) if len(v)]
d=pickle.load(open("F:/scratch/house-next-lay/studio.pkl","rb"))
key=lambda i:i.replace("/","_").replace(".","_")
where={"node_"+key(n["identity"]):n["placement"] for n in d["nodes"]}
where.update({"edge_"+key(e["identity"]):e["identity"].split("/")[0] for e in d["edges"] if e.get("in_view",True) is not False})
M=[(n,t) for n,t in M if n in where]
def grp(n): return where[n]
def hits(A,B):
    # edges of A through triangles of B
    out=[]
    lo,hi=B.min((0,1)),B.max((0,1))
    A=A[(A.max(1)>=lo-1e-6).all(1)&(A.min(1)<=hi+1e-6).all(1)]
    if not len(A): return out
    la,ha=A.min((0,1)),A.max((0,1)); B=B[(B.max(1)>=la-1e-6).all(1)&(B.min(1)<=ha+1e-6).all(1)]
    if not len(B): return out
    P=np.concatenate([A[:,0],A[:,1],A[:,2]]);Q=np.concatenate([A[:,1],A[:,2],A[:,0]])
    for i in range(0,len(P),4000):
        p=P[i:i+4000,None];D=Q[i:i+4000,None]-p
        e1=(B[:,1]-B[:,0])[None];e2=(B[:,2]-B[:,0])[None]
        h=np.cross(D,e2);a=(e1*h).sum(-1);ok=np.abs(a)>1e-14
        f=np.where(ok,1/np.where(ok,a,1),0);s=p-B[None,:,0]
        u=f*(s*h).sum(-1);q=np.cross(s,np.broadcast_to(e1,s.shape));v=f*(D*q).sum(-1);t=f*(e2*q).sum(-1)
        g=ok&(u>1e-4)&(v>1e-4)&(u+v<1-1e-4)&(t>1e-3)&(t<1-1e-3)
        ii,jj=np.nonzero(g); 
        if len(ii): out.append((p[ii,0]+D[ii,0]*t[ii,jj][:,None]))
    return out
groups={}
for n,t in M: groups.setdefault(grp(n),[]).append((n,t))
print({k:len(v) for k,v in groups.items()})
box={n:(t.min((0,1)),t.max((0,1))) for n,t in M}
K=sorted(groups)
for i,a in enumerate(K):
    for b in K[i+1:]:
        for na,ta in groups[a]:
            for nb,tb in groups[b]:
                if (box[na][1]<box[nb][0]).any() or (box[nb][1]<box[na][0]).any(): continue
                h=hits(ta,tb)+hits(tb,ta)
                if h:
                    h=np.concatenate(h); print(na[5:60],"x",nb[5:62],((h.max(0)-h.min(0))*1000).round(1),"overlap",((np.minimum(box[na][1],box[nb][1])-np.maximum(box[na][0],box[nb][0]))*1000).round(1))
