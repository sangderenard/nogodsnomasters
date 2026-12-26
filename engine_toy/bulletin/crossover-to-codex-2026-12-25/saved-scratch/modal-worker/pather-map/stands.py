"""Where the pather would stand to look at each object face: .65 to 1.5 m out along the face, floor below, body clear, face in view."""
import pickle,json,time,numpy as np,collections
from multiprocessing import Pool
import walkmap as M
EYE=1.65; occ,named=pickle.load(open("objects.pkl","rb")); occ=M.place(occ); DIST=(.65,.8,1.,1.25,1.5)
L=np.sqrt((occ["ax"]**2).sum(2)); AX=occ["ax"]/np.maximum(L,1e-12)[:,:,None]; HALF=occ["r"]*L; C=occ["c"]; BR=np.sqrt((HALF**2).sum(1))
def seen(a,c,pose):
    d=c-a; n=np.linalg.norm(d); reach=n-.02
    if reach<=.02: return False
    d=d/n; near=((np.abs(C-(a+c)/2)<n/2+BR[:,None]).all(1))&((occ["pose"]!=pose) if pose else True); k=np.flatnonzero(near)
    f=np.einsum("nij,nj->ni",AX[k],a-C[k]); g=AX[k]@d; g=np.where(np.abs(g)<1e-12,1e-12,g); t1=(-HALF[k]-f)/g; t2=(HALF[k]-f)/g
    lo=np.minimum(t1,t2).max(1); hi=np.maximum(t1,t2).min(1); return not ((hi>=np.maximum(lo,0))&(lo<=reach)&(hi>0)).any()
def stand(job):
    who,r,pose,c,n=job; c,n=np.array(c),np.array([n[0],0,n[2]]); l=np.hypot(n[0],n[2])
    if l<.2: return None
    n/=l
    for dist in DIST:
        q=c+n*dist
        for f in M.rooms[r][1]:
            if f[1]>c[1]+.05 or c[1]-f[1]>2.5: continue
            u,v=f[3:6],f[6:]; a=(q-f[:3]); 
            if not(0<=a@u/(u@u)<=1 and 0<=a@v/(v@v)<=1): continue
            q=np.array([q[0],f[1],q[2]])
            if not M.level(q[1])[0][M.cell(q[None,[0,2]])][0]: continue
            if seen(q+[0,EYE,0],c,pose): return who,r,q.round(3).tolist(),c.round(3).tolist()
    return None
if __name__=="__main__":
    t=time.time(); jobs=[(a,r,p,v[:3],v[3:6]) for a,b,r,p,*v in named]; N=len(jobs)
    # every other solid: its upright faces, by the room whose floor lies in front
    big=np.flatnonzero((occ["hi"]-occ["lo"]).max(1)>.12); keys={}
    for i in big:
        for k in range(3):
            for s in(-1,1):
                n=AX[i,k]*s
                if np.hypot(n[0],n[2])<.9: continue
                c=C[i]+n*HALF[i,k]; q=c+n*.8
                for r,(name,fl) in enumerate(M.rooms):
                    if len(fl)==0: continue
                    if r in(19,20,21,31,32,33,34) and False: continue
                    a=q-fl[:,:3]; u,v=fl[:,3:6],fl[:,6:]; e=(a*u).sum(1)/(u*u).sum(1); g=(a*v).sum(1)/(v*v).sum(1); y=c[1]-fl[:,1]
                    if ((e>=0)&(e<=1)&(g>=0)&(g<=1)&(y>=-.05)&(y<=2.5)).any(): keys.setdefault((r,*np.round(q[[0,2]]/.3).astype(int),round(np.degrees(np.arctan2(n[2],n[0]))/45)),("solid %d"%i,r,int(occ["pose"][i]),c.tolist(),n.tolist()))
    jobs+=list(keys.values())
    with Pool(8) as p: R=p.map(stand,jobs,chunksize=20)
    names=[x for x in R[:N] if x]; solid=[x for x in R[N:] if x]; own={a:b for a,b,*_ in named}
    print("named faces",N,"with a standing place",len(names),"; objects",len(set(own.values())),"reached",len({own[x[0]] for x in names}),"; other solid faces",len(jobs)-N,"with a standing place",len(solid),"%.0f s"%(time.time()-t))
    un={}
    for who,r,q,c in names+solid: un.setdefault((r,round(q[0]/.2),round(q[1]),round(q[2]/.2)),[r,q])
    print("different standing places",len(un),collections.Counter(M.rooms[k[0]][0] for k in un).most_common(8)); json.dump({"starts":list(un.values()),"named":names,"solid":solid,"owners":own},open("stands.json","w"))
