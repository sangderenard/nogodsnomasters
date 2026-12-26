"""The built PATHER row, on its own: for every room of the saved house map, the row's own journeys from spot to doorway.
Every point a journey passes becomes a new starting spot, until no journey gives a new one. Writes points.json."""
import ctypes as C, ctypes, struct, json, sys, time, os, collections
H=os.path.dirname(os.path.abspath(__file__)); LIMIT=float(sys.argv[1]) if len(sys.argv)>1 else 60; CELL=float(sys.argv[2]) if len(sys.argv)>2 else .5
U8,F64=int(sys.argv[3]),int(sys.argv[4])
os.add_dll_directory(H); core=C.CDLL(H+"/nodus_tensor_core.dll"); row=C.CDLL(H+"/pather.dll")
core.nodus_tensor_create.restype=C.c_uint64; core.nodus_tensor_create.argtypes=[C.c_int,C.c_int,C.POINTER(C.c_uint64)]
for f in ("read","write"):
    g=getattr(core,"nodus_tensor_"+f); g.restype=C.c_int64; g.argtypes=[C.c_uint64,C.c_uint64,C.c_void_p,C.c_uint64]
core.nodus_tensor_destroy.argtypes=[C.c_uint64]
def tensor(dtype,b,n):
    h=core.nodus_tensor_create(dtype,1,C.byref(C.c_uint64(n))); assert h
    if b: assert core.nodus_tensor_write(h,0,b,len(b))==len(b)
    return struct.pack("<Q",h)
row.create_tool.restype=C.c_void_p; tool=row.create_tool()
vt=C.cast(C.cast(tool,C.POINTER(C.c_void_p))[0],C.POINTER(C.c_void_p))
def method(i,res,*a): return C.CFUNCTYPE(res,C.c_void_p,*a)(vt[i])
assert method(1,C.c_char_p)(tool)==b"pather"
state=open(os.path.join(H,"pather.state"),"rb").read(); at=0
READ=C.CFUNCTYPE(C.c_bool,C.c_void_p,C.c_void_p,C.c_size_t)
@READ
def read(_,p,n):
    global at
    if at+n>len(state): return False
    C.memmove(p,state[at:at+n],n); at+=n; return True
table=(C.c_void_p*2)(None,C.cast(read,C.c_void_p)); archive=(C.c_void_p*1)(C.addressof(table))
assert method(15,C.c_bool,C.c_void_p)(tool,C.addressof(archive)),"map refused"; print("map taken,",at,"of",len(state),"bytes",flush=True)
# rooms and doorways, from the head of the same saved state
o=8; spawn,n=struct.unpack_from("<iQ",state,o); o+=12; rooms=[]
for _ in range(n):
    k,=struct.unpack_from("<Q",state,o); name=state[o+8:o+8+k].decode(); o+=8+k; m,=struct.unpack_from("<Q",state,o); o+=8
    rooms.append((name,[struct.unpack_from("<9d",state,o+80*i) for i in range(m)])); o+=80*m
m,=struct.unpack_from("<Q",state,o); o+=8; doors=[struct.unpack_from("<2i3d?7x7d",state,o+96*i) for i in range(m)]
print(len(rooms),"rooms",m,"doorways",flush=True)
inp=collections.defaultdict(collections.deque); out=collections.defaultdict(list)
P=C.CFUNCTYPE(C.c_int32,C.c_void_p,C.c_int32,C.c_void_p,C.c_size_t); Q=C.CFUNCTYPE(C.c_int32,C.c_void_p,C.c_int32,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t))
R=C.CFUNCTYPE(C.c_int32,C.c_void_p,C.c_int32,C.c_int32); K=C.CFUNCTYPE(C.c_int32,C.c_void_p,C.c_int32)
@P
def publish(_,p,b,n): out[p].append(C.string_at(b,n)) if p in(13,) else None; return 1
@Q
def consume(_,p,b,cap,w):
    q=inp[p]
    if not q or len(q[0])>cap: return 0
    d=q.popleft(); C.memmove(b,d,len(d)); w[0]=len(d); return 1
@R
def can(_,p,c): return 1
@K
def conn(_,p): return 0
class Ports(C.Structure): _fields_=[("host",C.c_void_p),("a",P),("b",Q),("c",R),("d",K),("rest",C.c_void_p*3)]
ports=Ports(None,publish,consume,can,conn)
class Ctx(C.Structure): _fields_=[("raw",C.c_void_p),("t",C.c_uint64),("input",C.c_void_p),("ok",C.c_bool),("ports",C.POINTER(Ports)),("returns",C.c_void_p),("dt",C.c_double),("tick",C.c_uint64),("object",C.c_void_p),("fa",C.c_int32),("ft",C.c_bool),("fv",C.c_double)]
execute=method(13,None,C.c_void_p)
def run():
    c=Ctx(); c.ok=True; c.ports=C.pointer(ports); execute(tool,C.byref(c)); assert c.ok
one=struct.pack("<16f",*[1. if i%5==0 else 0. for i in range(16)]); N=60000
inp[19].append(tensor(U8,b"".join(struct.pack("<II",i,0)+one for i in range(1,N+1)),72*N))     # everything where the plan put it
for k in range(1,1200): inp[17].append(tensor(F64,struct.pack("<%dd"%k,*[1.]*k),k))              # every door open
run(); EYE=float(sys.argv[5]) if len(sys.argv)>5 else 1.6
ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x4000); ticket=0
def journey(room,portal,foot):
    global ticket; ticket+=1
    pos=struct.pack("<5di6?6x",foot[0],foot[1]+EYE,foot[2],EYE,0.,0,True,False,True,False,True,True)
    actor=pos+struct.pack("<iI?7x",room,0,True); result=bytes(struct.calcsize("<QiiIi3diI"))
    inp[11].append(actor+result+b"\0"*8); inp[12].append(struct.pack("<QiiQ",ticket,room,portal,0))
    for _ in range(200000):
        run()
        if out[13]:
            h,=struct.unpack("<Q",out[13].pop()); size=4+HEAD; b=C.create_string_buffer(size); core.nodus_tensor_read(h,0,b,size)
            action,=struct.unpack_from("<i",b,4+20); count,=struct.unpack_from("<Q",b,4+24); pts=[]
            if count: d=(C.c_double*(3*count))(); core.nodus_tensor_read(h,4+HEAD,d,24*count); pts=[tuple(d[3*i:3*i+3]) for i in range(count)]
            core.nodus_tensor_destroy(h); return action,pts
    raise SystemExit("no plan came")
HEAD=8+4+4+4+4+8+24+24+128
key=lambda r,p:(r,round(p[0]/CELL),round(p[1]/1.),round(p[2]/CELL))
seen={}; queue=collections.deque(); of=collections.defaultdict(list)
for i,d in enumerate(doors): of[d[0]].append(i); of[d[1]].append(i)
def spot(i,r): d=doors[i]; return d[2:5] if d[12]<=0 else (d[6:9] if r==d[0] else d[9:12])
stats=collections.Counter(); routes=[]; began=time.time(); per=collections.Counter()
inside=lambda r,p:any(abs(f[1]-p[1])<=.5 and (lambda dx,dz,u,v:-1e-6<=(dx*u[0]+dz*u[1])/(u[0]**2+u[1]**2 or 1)<=1+1e-6 and -1e-6<=(dx*v[0]+dz*v[1])/(v[0]**2+v[1]**2 or 1)<=1+1e-6)(p[0]-f[0],p[2]-f[2],(f[3],f[5]),(f[6],f[8])) for f in rooms[r][1])
def add(r,p,gen):
    k=key(r,p)
    if k not in seen: seen[k]=(r,*p,gen); queue.append((r,p,gen))
K,NK=int(sys.argv[6]),int(sys.argv[7]); jobs=[]
OUT={r for r,x in enumerate(rooms) if x[0] in ("driveway","rear_path","front_path","private_garden","west_courtyard","east_courtyard","street_verge")}
for r,(name,floor) in enumerate(rooms):
    if not floor: continue
    g=1. if r in OUT else .5; cells=set()
    for f in floor:
        xs=[f[0]+a*f[3]+b*f[6] for a in(0,1) for b in(0,1)]; zs=[f[2]+a*f[5]+b*f[8] for a in(0,1) for b in(0,1)]
        for ix in range(int(min(xs)//g)-1,int(max(xs)//g)+2):
            for iz in range(int(min(zs)//g)-1,int(max(zs)//g)+2):
                p=((ix+.5)*g,f[1],(iz+.5)*g)
                if (ix,iz,round(f[1])) not in cells and inside(r,p): cells.add((ix,iz,round(f[1]))); jobs.append((r,p))
jobs=[(r,tuple(q)) for r,q in json.load(open(H+"/stands.json"))["starts"]]
mine=jobs[K::NK]; good=[]; bad=[]; done=0
for r,p in mine:
    if time.time()-began>LIMIT: break
    done+=1; ok=False
    for i in of[r]:
        action,pts=journey(r,i,p); stats["journeys"]+=1
        if pts: ok=True; routes.append((r,i,[p]+pts))
    (good if ok else bad).append((r,*p))
print(K,"starts",len(mine),"done",done,"walkable",len(good),"journeys",stats["journeys"],"routes",len(routes),"%.0f s"%(time.time()-began),flush=True)
json.dump({"good":good,"bad":bad,"routes":routes,"left":len(mine)-done},open(H+"/object-%d.json"%K,"w"))
