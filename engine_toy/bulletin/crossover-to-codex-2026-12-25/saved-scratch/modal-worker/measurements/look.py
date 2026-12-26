import sys,json,glob,os,math,random
from PIL import Image
import numpy as np
H=sys.argv[1]; out=sys.argv[2]
P=[]
for d in glob.glob(H+"/vcr/places/place-*"):
    j=json.load(open(d+"/panorama.json",encoding="utf-8")); P.append((d,j["room"],j["eye"],os.path.getsize(d+"/panorama.webp"),j["width"],j["height"]))
print(len(P),"places; sizes",{(p[4],p[5]) for p in P},"MB",sum(p[3] for p in P)/1e6,"min/max kB",min(p[3] for p in P)/1e3,max(p[3] for p in P)/1e3)
fl={}
for p in P: fl.setdefault(round(p[2][1]-1.65,1),[]).append(p)
print({k:len(v) for k,v in sorted(fl.items())},"rooms",len({p[1] for p in P}))
nn=[]
for p in P:
    q=[math.dist(p[2],o[2]) for o in P if o is not p and o[1]==p[1]]
    if q: nn.append(min(q))
print("nearest place same room, m: min %.2f median %.2f p90 %.2f max %.2f; rooms with one place %d"%(min(nn),np.median(nn),np.percentile(nn,90),max(nn),len(P)-len(nn)))
m=[]
for p in P: m.append(np.asarray(Image.open(p[0]+"/panorama.webp").convert("RGB").resize((128,64))).mean())
print("mean brightness: min %.1f median %.1f max %.1f; under 8: %d"%(min(m),np.median(m),max(m),sum(x<8 for x in m)))
random.seed(4); s=random.sample(P,8); W=Image.new("RGB",(1640,1640))
for i,p in enumerate(s): W.paste(Image.open(p[0]+"/panorama.webp").convert("RGB").resize((820,410)),((i%2)*820,(i//2)*410))
W.save(out)
# order: nearest next, room by room, for the encode
left=sorted(P,key=lambda p:(p[1],p[2][0])); order=[left.pop(0)]
while left:
    a=order[-1]; k=min(range(len(left)),key=lambda i:(left[i][1]!=a[1],math.dist(left[i][2],a[2]))); order.append(left.pop(k))
open(os.path.dirname(out)+"/order.txt","w").write("".join("file '%s/panorama.webp'\nduration 0.0333333\n"%p[0].replace("\\","/") for p in order))
