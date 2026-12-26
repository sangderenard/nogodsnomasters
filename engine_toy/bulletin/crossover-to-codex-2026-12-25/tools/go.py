import urllib.request,json,time,sys
B='http://127.0.0.1:8767/'
def get(p):
    r=urllib.request.urlopen(B+p,timeout=20); return r.status,r.read()
def post(p,d):
    q=urllib.request.Request(B+p,json.dumps(d).encode(),{'Content-Type':'application/json'})
    try: r=urllib.request.urlopen(q,timeout=60); return r.status,r.read()
    except urllib.error.HTTPError as x: return x.code,x.read()
def go(limit=60):
    p=json.loads(get('api/decisions')[1]); e=[x for x in p['exits'] if x['available']]
    t=int(time.time()*1e6); began=time.time(); print(p['name'],'->',e[0]['destination_name'],post('api/decisions',dict(ticket=t,room=p['room'],portal=e[0]['portal']))[0],flush=True)
    s=0;b=b''
    while time.time()-began<limit:
        s,b=get('api/results/%d'%t)
        if s==200: print('  arrived after %.1f s'%(time.time()-began),flush=True); return True
        time.sleep(1)
    print('  NOT arrived in',limit,s,b[:200],flush=True); return False
if __name__=='__main__':
    for _ in range(int(sys.argv[1])): go(int(sys.argv[2]) if len(sys.argv)>2 else 60)
