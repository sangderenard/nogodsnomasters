# drives only the head's own window: python headctl.py <action>...   key:<vk>[:scan] wait:<s> shot:<name> click:x,y move:dx,dy
import ctypes, sys, time, subprocess
from ctypes import wintypes as w
from PIL import Image
u=ctypes.WinDLL('user32'); g=ctypes.WinDLL('gdi32')
for f in ('PostMessageW',): getattr(u,f).argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
u.GetDC.restype=w.HDC; u.GetDC.argtypes=[w.HWND]; u.PrintWindow.argtypes=[w.HWND,w.HDC,w.UINT]
g.CreateCompatibleDC.restype=w.HDC; g.CreateCompatibleDC.argtypes=[w.HDC]
g.CreateCompatibleBitmap.restype=w.HBITMAP; g.CreateCompatibleBitmap.argtypes=[w.HDC,ctypes.c_int,ctypes.c_int]
g.SelectObject.argtypes=[w.HDC,w.HGDIOBJ]
g.GetDIBits.argtypes=[w.HDC,w.HBITMAP,w.UINT,w.UINT,ctypes.c_void_p,ctypes.c_void_p,w.UINT]
pid=int(subprocess.check_output(['powershell','-NoProfile','-Command','(Get-Process studio_shell).Id']).split()[0])
hw=[]
@ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
def each(h,_):
    p=w.DWORD(); u.GetWindowThreadProcessId(w.HWND(h),ctypes.byref(p))
    if p.value==pid and u.IsWindowVisible(w.HWND(h)): hw.append(h)
    return True
u.EnumWindows(each,0); h=hw[0]
def shot(n):
    r=w.RECT(); u.GetClientRect(w.HWND(h),ctypes.byref(r)); W,H=r.right,r.bottom
    d=u.GetDC(None); m=g.CreateCompatibleDC(d); b=g.CreateCompatibleBitmap(d,W,H); g.SelectObject(m,b); u.PrintWindow(h,m,3)
    head=(ctypes.c_int32*10)(40,W,-H,1|32<<16,0,0,0,0,0,0); buf=ctypes.create_string_buffer(W*H*4)
    g.GetDIBits(m,b,0,H,buf,head,0); Image.frombuffer('RGB',(W,H),buf.raw,'raw','BGRX',0,1).save(fr'C:\Users\alber\AppData\Local\Temp\claude\s\276566799266\scratchpad\head\{n}.png'); print(n,W,H)
for a in sys.argv[1:]:
    k,_,v=a.partition(':')
    if k=='wait': time.sleep(float(v))
    elif k=='shot': shot(v)
    elif k=='key':
        vk=int(v.split(':')[0],0); sc=u.MapVirtualKeyW(vk,0)
        u.PostMessageW(h,0x100,vk,1|sc<<16); time.sleep(.15); u.PostMessageW(h,0x101,vk,(1|sc<<16|3<<30)-(1<<32) if False else 1|sc<<16|3<<30)
