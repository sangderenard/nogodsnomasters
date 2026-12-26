# Every cable and wire of the tables whose name holds one of the given words, with counts: near.py wall inventory
import gzip,json,urllib.request,sys
b=urllib.request.urlopen('http://127.0.0.1:47651/api/graph',timeout=20).read(); e=json.loads(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b); e=e if 'canvases' in e else e['page']
W=[w.lower() for w in sys.argv[1:]]; C=e['canvases']
name=lambda c,t:(C[c]['tables'][t]['name'] if 0<=t<len(C[c]['tables']) else 'edge of canvas %d (%s)'%(c,C[c].get('name','')))
hit=lambda *n:any(w in x.lower() for w in W for x in n)
for ci,c in enumerate(C):
    for t in c['tables']:
        if hit(t['name']): print('TABLE',ci,t['name'][-70:],t['mode'],'runs',t['runs'],t.get('rows'),t.get('fused'))
    for x in c.get('edges',[]):
        r=x[4] if len(x)>4 else []
        if hit(name(ci,x[0]),name(ci,x[1])): print('  cable',name(ci,x[0])[-46:],'>',name(ci,x[1])[-46:],r[:5])
for w in e.get('wires',[]):
    if hit(name(w[0],w[1]),name(w[2],w[3])): print('  wire',name(w[0],w[1])[-46:],'>',name(w[2],w[3])[-46:],(w[6] or [])[:5])
