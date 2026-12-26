# Switch the live house's cable metering on and off, as opening and leaving the status page does, and watch its threads.
import sys,time,subprocess; sys.path.insert(0,'F:/nogodsnomasters/nodus/tools')
import house_graph as h, ctypes
from ctypes import wintypes as w
k=ctypes.windll.kernel32
class TE(ctypes.Structure): _fields_=[('dwSize',w.DWORD),('u',w.DWORD),('tid',w.DWORD),('pid',w.DWORD),('p',w.LONG),('d',w.LONG),('f',w.DWORD)]
k.CreateToolhelp32Snapshot.restype=w.HANDLE
def threads(pid):
    s=k.CreateToolhelp32Snapshot(4,0); t=TE(); t.dwSize=ctypes.sizeof(t); out=set(); ok=k.Thread32First(w.HANDLE(s),ctypes.byref(t))
    while ok:
        if t.pid==pid: out.add(t.tid)
        ok=k.Thread32Next(w.HANDLE(s),ctypes.byref(t))
    k.CloseHandle(w.HANDLE(s)); return out
pid=int(sys.argv[1]); end=time.time()+float(sys.argv[2]); first=last=threads(pid); born=died=0; n=0; worst=0
print('threads',len(first),flush=True)
port=None
def ask(ticks):
    global worst
    t=time.time()
    with h.PolicyPort() as p: r=p.ask(h.METER_EDGES,h.WINDOW.encode(),a=ticks,b=1000)
    worst=max(worst,time.time()-t); return r[0]
while time.time()<end:
    a=ask(3); time.sleep(.25); n+=1        # three ticks of metering, then it lapses: on and off
    now=threads(pid); born+=len(now-last); died+=len(last-now); last=now
print(n,'times on and off; last status',a,'; threads now',len(last),'; ended',died,'started',born,'; slowest answer %.2f s'%worst)
