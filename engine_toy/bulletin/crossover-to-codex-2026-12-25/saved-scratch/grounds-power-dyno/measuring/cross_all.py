import sys,pickle,re,numpy as np; sys.path.insert(0,"."); sys.path.insert(0,"tests")
src=open("F:/scratch/house-next-lay/cross.py").read(); exec("import numpy as np\n"+src[src.index("def hits"):src.index("groups={}")])
import vehicle_mesh as vm
def check(g,label,pre=""):
    pos={n["identity"]:np.asarray(n["reference_position"],float) for n in g["nodes"]}
    T={}
    for n in g["nodes"]:
        if n.get("render_primitive") is False or n.get("drawn_by") or n.get("in_view") is False: continue
        try: v=np.asarray(vm._node_solid_geometry(n)[0],float)
        except Exception as e: print("skip",n["identity"],e); continue
        if len(v): T[n["identity"]]=v.reshape(-1,3,3)
    for e in g["edges"]:
        if e.get("in_view",True) is False or e.get("drawn_by") or e["a"] not in pos or e["b"] not in pos: continue
        v,_=vm._edge_tube_mesh(pos[e["a"]],pos[e["b"]],e,float(e.get("radius",.004)),8); T[e["identity"]]=np.asarray(v,float).reshape(-1,3,3)
    own=lambda k:k.removeprefix(pre).split("/")[0]
    mount=lambda k:own(k).endswith(("_stand","_bracket","_geared_head","_panorama","_plate","_tripod")) and own(k)!="lamp_stand"
    box={k:(t.min((0,1)),t.max((0,1))) for k,t in T.items()}
    names=list(T); lo=np.array([box[k][0] for k in names]); hi=np.array([box[k][1] for k in names]); n=0
    for i,a in enumerate(names):
        if not mount(a): continue
        for j in np.nonzero((lo<=box[a][1]).all(1)&(hi>=box[a][0]).all(1))[0]:
            b=names[j]
            if own(a)==own(b) or (mount(b) and j<=i): continue
            h=hits(T[a],T[b])+hits(T[b],T[a])
            if h: h=np.concatenate(h); n+=1; print(label,a,"x",b,((h.max(0)-h.min(0))*1000).round(1))
    print(label,"parts",len(T),"mount parts",sum(map(mount,names)),"clashes",n)
for g,l in zip(pickle.load(open("F:/scratch/house-next-lay/after.pkl","rb")),("open","close")): check(g,l)
import test_studio_cords as t
f=t.cabled; f=getattr(f,"__wrapped__",None) or f._get_wrapped_function()
check(f(),"cabled","photo_studio/")
