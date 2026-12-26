import gzip,json,urllib.request
b=urllib.request.urlopen('http://127.0.0.1:8767/api/graph',timeout=30).read(); p=json.loads(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b)
f=p.get('fusing'); print({k:(v if k!='tables' else len(v)) for k,v in f.items()} if f else None, 'units',[len(u[1]) for u in p['units']],'ticks',p['ticks'])
