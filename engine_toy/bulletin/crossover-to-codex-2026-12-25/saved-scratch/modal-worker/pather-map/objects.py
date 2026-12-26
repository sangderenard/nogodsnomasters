"""The pather's named object faces and what can hide them, out of the saved map -> objects.pkl"""
import walkmap as M, struct, re, pickle
B,o=M.B,M.o
for m in re.finditer(rb"[A-Za-z]:[\\/][ -~]{5,200}?",B[o:]):
    q=o+m.start(); n,=struct.unpack_from("<Q",B,q-8)
    if 0<n<400 and all(32<=c<127 for c in B[q:q+n]): break
else: raise SystemExit("the map names no object archive")
p=q+n; c,=struct.unpack_from("<Q",B,p); p+=8; occ=M.boxes(p,c); p+=184*c; f,=struct.unpack_from("<Q",B,p); p+=8; F=[]
def st(p): n,=struct.unpack_from("<Q",B,p); return B[p+8:p+8+n].decode("utf8","replace"),p+8+n
for _ in range(f): a,p=st(p); b,p=st(p); F.append((a,b,*struct.unpack_from("<2i7d",B,p))); p+=64
print(f,"object faces,",len({x[1] for x in F}),"objects"); pickle.dump((occ,F),open("objects.pkl","wb"))
