import json,gzip,urllib.request,subprocess,re
b=urllib.request.urlopen("http://127.0.0.1:8767/api/graph",timeout=30).read(); e=json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
print({k:(type(v).__name__,len(v) if hasattr(v,'__len__') else v) for k,v in e.items()})
c0=e['canvases'][0]; print(list(c0.keys())); print({k:c0['tables'][0][k] for k in c0['tables'][0]})
dead=[l.split()[2] for l in subprocess.run(["python","F:/scratch/hl/rockers.py"],capture_output=True,text=True).stdout.splitlines() if l.startswith("dead")]
names=[(i,j,t['name']) for i,c in enumerate(e['canvases']) for j,t in enumerate(c['tables'])]
json.dump(e,open("F:/scratch/hl/graph.json","w"))
for d in dead:
    m=[n for n in names if n[2].startswith(d+"/") or n[2]==d]
    print("\n"+d,len(m)); [print("   ",n) for n in m[:9]]
