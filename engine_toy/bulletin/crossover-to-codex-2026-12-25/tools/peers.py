import gzip,json,urllib.request,ssl,sys,re
c=ssl.create_default_context(); c.check_hostname=False; c.verify_mode=ssl.CERT_NONE
def rd(u):
    b=urllib.request.urlopen(u,timeout=12,context=c).read(); return json.loads(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b)
def show(n,u):
    try:
        e=rd(u); e=e.get('capture') or e
        print(n,'| keys',list(e)[:8],'| own tables',sum(len(x['tables']) for x in e.get('canvases',[])),'| peers',[(p.get('name'),sum(len(x.get('tables',[])) for x in p.get('canvases',[]) if isinstance(x,dict)) if isinstance(p.get('canvases'),list) else p.get('canvases')) for p in e.get('peers',[])])
    except Exception as x: print(n,'|',str(x)[:120])
for _ in range(2):
    show('house',"http://127.0.0.1:47651/api/graph"); show('Meowdoku',"http://127.0.0.1:47650/api/graph"); show('public',"https://stichka.duckdns.org:8766/marble-studio/api/graph")
    import time; time.sleep(4)
