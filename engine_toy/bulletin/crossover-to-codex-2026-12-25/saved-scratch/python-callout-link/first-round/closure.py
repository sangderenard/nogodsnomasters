import sys, importlib.util, pathlib, collections, sysconfig, time
sys.path.insert(0, "C:/dev/Powershell/turing")
base0 = set(sys.modules)
t = time.perf_counter()
spec = importlib.util.spec_from_file_location("_nodus_dt_policy", "C:/dev/Powershell/nodus/module_library/source/tools/_nodus_dt_policy.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print("import seconds", round(time.perf_counter() - t, 2))
home = pathlib.Path(sys.base_prefix).resolve()
groups = collections.defaultdict(lambda: [0, 0]); builtin = 0; tops = collections.Counter()
seen = set()
for name, mod in list(sys.modules.items()):
    f = getattr(mod, "__file__", None)
    if not f:
        builtin += 1; continue
    p = pathlib.Path(f).resolve()
    if not p.is_file(): builtin += 1; continue
    if p in seen: continue
    seen.add(p)
    ext = p.suffix.lower() in (".pyd", ".dll", ".so")
    s = str(p).replace("\\", "/")
    if "site-packages" in s:
        g = "site-packages extension" if ext else "site-packages pure Python"; tops[s.split("site-packages/")[1].split("/")[0]] += p.stat().st_size
    elif s.startswith("C:/dev/Powershell/turing"): g = "turing source"
    elif s.startswith("C:/dev/Powershell/nodus"): g = "row source"
    elif str(home).replace("\\", "/") in s: g = "stdlib extension" if ext else "stdlib pure Python"
    else: g = "other"
    groups[g][0] += 1; groups[g][1] += p.stat().st_size
print("modules loaded", len(sys.modules), "built-in/frozen (no file)", builtin)
for g, (n, b) in sorted(groups.items()): print(f"  {g:28s} files {n:4d}  bytes {b:>10d}")
print("site-packages packages touched:", dict(tops.most_common(12)))
# whole installed size of each touched distribution directory
sp = home / "Lib" / "site-packages"
for top in tops:
    d = sp / top
    if d.is_dir():
        print(f"  whole package {top}: {sum(f.stat().st_size for f in d.rglob('*') if f.is_file())} bytes")
import ctypes, ctypes.wintypes as w, os
ps = ctypes.WinDLL("psapi"); k = ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = w.HANDLE
ps.EnumProcessModules.argtypes = [w.HANDLE, ctypes.POINTER(w.HMODULE), w.DWORD, ctypes.POINTER(w.DWORD)]
ps.GetModuleFileNameExW.argtypes = [w.HANDLE, w.HMODULE, w.LPWSTR, w.DWORD]
arr = (w.HMODULE * 4096)(); need = w.DWORD(); h = k.GetCurrentProcess()
ps.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
by = collections.defaultdict(lambda: [0, 0])
for i in range(need.value // ctypes.sizeof(w.HMODULE)):
    buf = ctypes.create_unicode_buffer(1024); ps.GetModuleFileNameExW(h, arr[i], buf, 1024)
    p = buf.value.replace("\\", "/"); low = p.lower()
    g = ("Windows" if low.startswith("c:/windows") else "site-packages/" + p.split("site-packages/")[1].split("/")[0] if "site-packages/" in p
         else "Python311 (interpreter, DLLs)" if "/python311/" in low else "other")
    by[g][0] += 1; by[g][1] += os.path.getsize(p)
print("native images mapped in the process after the row's import:")
for g, (n, b) in sorted(by.items(), key=lambda kv: -kv[1][1]): print(f"  {g:36s} images {n:3d}  bytes {b:>11d}")
