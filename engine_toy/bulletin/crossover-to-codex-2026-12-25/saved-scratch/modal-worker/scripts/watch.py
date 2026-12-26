"""One line per change in which peers the house lists; ends when Modal is listed (or gone, with 'gone'), or after N seconds."""
import sys,time,json,gzip,urllib.request
want,limit=sys.argv[1],float(sys.argv[2]); began=time.monotonic(); last=None
def graph(u="http://127.0.0.1:8767/api/graph"):
    b=urllib.request.urlopen(urllib.request.Request(u,headers={"Accept-Encoding":"gzip"}),timeout=20).read()
    return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
count=lambda p:sum(len(c["tables"]) if isinstance(c.get("tables"),list) else c.get("tables",0) for c in p.get("canvases",[]))
while time.monotonic()-began<limit:
    try: g=graph(); now={p["name"]:(count(p),p.get("here"),p.get("there")) for p in g.get("peers",[])}; ticks=g["ticks"]
    except Exception as e: now,ticks="no answer: "+type(e).__name__,None
    if now!=last: print(time.strftime("%H:%M:%S"),"ticks",ticks,"peers",now,flush=True); last=now
    if isinstance(now,dict) and (("Modal" in now)==(want=="listed")): sys.exit(0)
    time.sleep(3)
sys.exit(1)
