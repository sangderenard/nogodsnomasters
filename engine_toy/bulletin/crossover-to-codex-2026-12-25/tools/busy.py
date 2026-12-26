import sys,time
import gzip,json,urllib.request
def rd():
    b=urllib.request.urlopen("http://127.0.0.1:8767/api/graph",timeout=30).read(); return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
def T():
    e=rd(); return e,{(i,j):t for i,c in enumerate(e['canvases']) for j,t in enumerate(c['tables'])}
a,x=T(); t0=time.time(); time.sleep(12); b,y=T(); dt=time.time()-t0
r=[]
for k,t in y.items():
    if k in x and isinstance(t.get('s'),(int,float)): r.append(((t['s']-x[k]['s'])/dt*100,(t['runs']-x[k]['runs'])/dt,t.get('mode'),t['name'][-70:]))
print('table time, percent of one core; total %.0f'%sum(v[0] for v in r))
for v in sorted(r,reverse=True)[:14]: print('%5.0f%% %7.0f runs/s mode %s %s'%v)
