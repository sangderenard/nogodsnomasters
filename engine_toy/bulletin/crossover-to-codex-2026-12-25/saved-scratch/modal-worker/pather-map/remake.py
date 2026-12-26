"""Makes the walked map and the panorama places again from a saved house. Reads the house's files, writes only to <new folder>.
   python remake.py <house.canvas> <pather-HASH.dll> <nodus_tensor_core.dll> <new folder>
Needs Python 3.11 with numpy, scipy and matplotlib. Everything runs at low priority."""
import sys,os,shutil,subprocess,time,hashlib,glob
canvas,row,core,out=sys.argv[1:]; here=os.path.dirname(os.path.abspath(__file__)); os.makedirs(out); began=time.time()
for f in glob.glob(here+"/*.py"): shutil.copy(f,out)
shutil.copy(row,out+"/pather.dll"); shutil.copy(core,out+"/nodus_tensor_core.dll")
b=open(canvas,"rb").read(); i=b.find(b"\nPATH")+1; head=b[max(0,i-60):i-1].split(b"\n")[-1]
if not i or not head.startswith(b"ROW_STATE_BYTES"): raise SystemExit("no saved pather row in this canvas")
n=int(head.split()[-1]); open(out+"/pather.state","wb").write(b[i:i+n])
print("house",canvas,time.strftime("%Y-%m-%d %H:%M",time.localtime(os.path.getmtime(canvas))),"sha256",hashlib.sha256(b).hexdigest()[:16],"| map",n,"bytes, sha256",hashlib.sha256(b[i:i+n]).hexdigest()[:16],flush=True)
def go(*jobs):
    P=[(j,subprocess.Popen([sys.executable,*map(str,j)],cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,creationflags=0x4000)) for j in jobs]
    for j,p in P:
        t=p.communicate()[0]
        print("%4.0f s"%(time.time()-began),*j[:1],"|",(t.strip().splitlines() or [""])[-1] if len(jobs)>2 else t.strip(),flush=True)
        if p.returncode: raise SystemExit("stopped: %s\n%s"%(j,t[-1500:]))
A=(".5",7,2,"1.65")                                   # start spacing, the U8 and F64 type numbers, eye height
go(["crank.py",300,*A],["objects.py"]); go(["stands.py"]); go(*[["fill.py",300,*A,k,8] for k in range(8)]); go(*[["fillobjects.py",300,*A,k,8] for k in range(8)])
go(["natural.py"]); go(["natural.py","objects"]); go(["draw.py"],["dense.py"]); go(["tour.py"])
print("done: pather-map.png, pather-places-density.png, places.json, places-density.json, frames.json in",out)
