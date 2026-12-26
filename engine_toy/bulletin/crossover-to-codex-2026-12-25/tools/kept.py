# Reads only: the two tables' settings now, ticks a second, and ms a tick by run mode.
import sys,gzip,json,time,urllib.request,collections
def rd(): return json.loads(gzip.decompress(urllib.request.urlopen('http://127.0.0.1:8767/api/graph',timeout=30).read()))
a=rd(); time.sleep(12); b=rd(); n=b['ticks']-a['ticks']; print('ticks/s %.1f'%(n/(b['run']-a['run'])))
by=collections.Counter(); T=[]
for c,d in zip(a['canvases'],b['canvases']):
    for x,y in zip(c['tables'],d['tables']):
        if y['kids']: continue
        ms=1000*(y['s']-x['s'])/n; by[y['mode']]+=ms; T.append((ms,(y['runs']-x['runs'])/n,y['mode'],y['name']))
        
print({k:round(v,2) for k,v in by.items()})
for c in b['canvases']:
    for t in c['tables']:
        if t['name'] in ('house-map-server','house-map-server/place/clinical_lab'): print(t['name'],t['mode'],{k:v for k,v in t.items() if k not in('rows','kids','name')})
for t in sorted(T,reverse=True)[:8]: print('%.2f ms %.2f runs mode %d %s'%t)
