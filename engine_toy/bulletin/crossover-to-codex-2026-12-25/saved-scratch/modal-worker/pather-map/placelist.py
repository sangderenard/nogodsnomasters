"""frames.json (the places in walking order) -> the list the house's panorama_places row reads: placelist.py <set number> <out>.
Tickets are set*10000 + the place's turn, so the pictures' names keep the order. The room is the one whose floor is under the place."""
import json,sys,numpy as np,walkmap as M
SET,OUT=int(sys.argv[1]),sys.argv[2]; EYE=1.65; F=json.load(open("frames.json")); out=[]; off=0
def room(x,y,z):
    best=(9e9,-1)
    for r,(name,fl) in enumerate(M.rooms):
        if not len(fl): continue
        a=np.array([x,0,z])-fl[:,:3]; u,v=fl[:,3:6],fl[:,6:]; e=(a[:,[0,2]]*u[:,[0,2]]).sum(1)/(u[:,[0,2]]**2).sum(1); g=(a[:,[0,2]]*v[:,[0,2]]).sum(1)/(v[:,[0,2]]**2).sum(1)
        d=np.hypot(np.maximum(np.maximum(-e,e-1),0)*np.hypot(u[:,0],u[:,2]),np.maximum(np.maximum(-g,g-1),0)*np.hypot(v[:,0],v[:,2]))+np.abs(fl[:,1]-y)
        best=min(best,(float(d.min()),r))
    return best
for i,(k,x,y,z,g) in enumerate(F):
    d,r=room(x,y,z); off+=d>.3; out.append("place %d %d %.4f %.4f %.4f"%(SET*10000+i+1,r,x,y+EYE,z))
open(OUT,"w",newline="\n").write("# %d places, set %d\n"%(len(out),SET)+"\n".join(out)+"\n"); print(len(out),"places,",off,"more than 30 cm from any room's floor")
