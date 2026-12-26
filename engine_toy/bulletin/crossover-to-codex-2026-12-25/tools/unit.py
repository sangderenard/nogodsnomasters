import json,urllib.request,sys
def kit(d):
    q=urllib.request.Request('http://127.0.0.1:8767/api/graph/kit',json.dumps(d).encode(),{'Content-Type':'application/json'})
    try: return urllib.request.urlopen(q,timeout=100).read().decode()
    except urllib.error.HTTPError as x: return str(x.code)+x.read().decode()
print(kit(json.loads(sys.argv[1]))[:600])
