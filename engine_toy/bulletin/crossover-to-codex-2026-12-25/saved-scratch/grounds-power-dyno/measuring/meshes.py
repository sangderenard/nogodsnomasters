import sys,pickle,numpy as np; sys.path.insert(0,".")
import vehicle_mesh as vm
d=pickle.load(open("F:/scratch/house-next-lay/studio.pkl","rb"))
want=lambda p: p and p.split("_")[0] in("camera","oblique","studio","key","fill","kicker","background")
g={**d,"nodes":[n for n in d["nodes"] if want(n["placement"])]}
ids={n["identity"] for n in g["nodes"]}
g["edges"]=[e for e in d["edges"] if e["a"] in ids and e["b"] in ids]
parts=vm.build_drivetrain_solid_parts(g)
out=[]
for p in parts:
    out.append((getattr(p,"name",None) or getattr(p,"identity",None),np.asarray(p.vertices,float),np.asarray(p.normals,float),p.declared_material))
print(len(out),out[0][0],out[0][1].shape); print([k for k in vars(parts[0])])
pickle.dump(out,open("F:/scratch/house-next-lay/meshes.pkl","wb"))
