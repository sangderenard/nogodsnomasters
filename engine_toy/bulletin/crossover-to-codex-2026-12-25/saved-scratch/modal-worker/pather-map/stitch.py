import json,os,sys,time,numpy as np
from PIL import Image
from multiprocessing import Pool
R=json.load(open("../pather/runs.json")); N=1024; W,H=4096,2048; T=np.tan(np.radians(46)); D={"px":(1,0,0),"nx":(-1,0,0),"pz":(0,0,1),"nz":(0,0,-1),"py":(0,1,1e-3),"ny":(0,-1,1e-3)}
lon=(np.arange(W)+.5)/W*2*np.pi-np.pi; lat=np.pi/2-(np.arange(H)+.5)/H*np.pi; lo,la=np.meshgrid(lon,lat); V=np.stack([np.cos(la)*np.sin(lo),np.sin(la),-np.cos(la)*np.cos(lo)],-1)
def sphere(i):
    out=np.zeros((H,W,3),"f4"); best=np.full((H,W),-9.)
    for k,d in D.items():
        f=np.array(d,float); f/=np.linalg.norm(f); r=np.cross(f,(0,1,0)); r/=np.linalg.norm(r); u=np.cross(r,f); c=V@f; m=c>best; best[m]=c[m]
        a=np.fromfile(f"f{i}-{k}.f32","f4").reshape(N,N,4)[:,:,:3]; p=V[m]; q=c[m]*T
        x=((p@r)/q+1)*.5*N-.5; y=((p@u)/q+1)*.5*N-.5; x=np.clip(x,0,N-1.001); y=np.clip(y,0,N-1.001); x0=x.astype(int); y0=y.astype(int); fx=(x-x0)[:,None]; fy=(y-y0)[:,None]
        out[m]=(a[y0,x0]*(1-fx)+a[y0,x0+1]*fx)*(1-fy)+(a[y0+1,x0]*(1-fx)+a[y0+1,x0+1]*fx)*fy
    l=out@np.array([.2126,.7152,.0722]); return i,out,float(np.percentile(l[l>0],99)) if (l>0).any() else 1e-6
def work(i): i,o,w=sphere(i); np.save(f"s{i}.npy",o.astype("f2")*0+0) if False else None; return i,o,w
if __name__=="__main__":
    for name,ids in [(n,v) for n,v in R.items() if n in sys.argv[1:]]:
        if not all(os.path.exists(f'f{i}-{k}.f32') for i in ids for k in D): print(name,'not ready'); continue
        with Pool(6) as p: L=p.map(sphere,ids)
        white=np.median([w for _,_,w in L]); print(name,"white spread %.3g..%.3g"%(min(w for *_,w in L),max(w for *_,w in L)))
        for n,(i,o,w) in enumerate(L):
            a=np.clip(o*2**-.5/white,0,1); a=np.where(a<=.0031308,a*12.92,1.055*a**(1/2.4)-.055); Image.fromarray((a*255+.5).astype("u1")).save(f"{name}-{n:03d}.png",compress_level=1)
    want=[(n,k) for n,k in (("indoor",0),("indoor",1),("indoor",8),("garden",0),("garden",1),("garden",5)) if os.path.exists(f"{n}-{k:03d}.png")]
    a=[Image.open(f"{n}-{k:03d}.png").resize((1000,500)) for n,k in want]; s=Image.new("RGB",(2000,1500)); [s.paste(x,(1000*(j%2),500*(j//2))) for j,x in enumerate(a)]; s.save("sheet.png")
