"""The gateway's own port client on the scratch lanes: what it hears of the visitor's belongings."""
import sys,time,struct
sys.path.insert(0,sys.argv[1])   # the tools folder of a Nodus checkout
import house_remote as r
def ports(): return r.DataPort(dict(port=19870,bytes=-1,outgoing=True,slots=1)),r.DataPort(dict(port=19871,bytes=32,outgoing=False,slots=4))
told,ask=ports(); asked=False; last=None; heard=0; again=False; start=gone=time.time(); was=False
while time.time()-start<300:
    for p in (told,ask): p.connect(); p.poll()
    if told.socket is None or ask.socket is None:
        asked=False
        if was: print('%.1f s closed'%(time.time()-start),flush=True); was=False; again=True; gone=time.time()
        elif heard>2 and time.time()-gone>8: break
    else:
        if not was: print('%.1f s both connected'%(time.time()-start),flush=True)
        was=True; gone=time.time()
        if not asked: asked=ask.publish(struct.pack("<4q",0,0,11,0))
    while (packet:=told.consume()) is not None:
        b=r.native_belongings(packet); heard+=1
        if b is None: print("REFUSED",len(packet)); continue
        now={k:v for k,v in b.items() if v["carried"] or v["selected"]!=1}
        if now!=last or again: print("%.1f"%(time.time()-start),"again " if again else "",len(packet),"bytes",now,flush=True)
        again=False; last=now
        if any(len(v["carried"])==2 for v in b.values()) and not globals().get("dropped"):
            dropped=True; told.close(); ask.close(); told,ask=ports(); asked=False; again=True; was=False; gone=time.time(); break
    time.sleep(.005)
print("records",heard)
