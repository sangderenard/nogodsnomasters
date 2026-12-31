import ctypes
import csv
import subprocess
import time

k = ctypes.WinDLL('kernel32', use_last_error=True)
FILETIME = ctypes.c_ulonglong

def proc_times(pid):
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return None
    created, exited, kernel, user = (FILETIME() for _ in range(4))
    ok = k.GetProcessTimes(h, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user))
    k.CloseHandle(h)
    return (kernel.value + user.value) if ok else None

rows = list(csv.reader(subprocess.check_output(['tasklist','/fo','csv','/nh'], text=True).splitlines()))
names = {int(row[1]): row[0] for row in rows if len(row) >= 2 and row[1].isdigit()}
before = {pid: proc_times(pid) for pid in names}
start = time.monotonic()
time.sleep(2)
elapsed = time.monotonic() - start
after = {pid: proc_times(pid) for pid in names}
usage = sorted(((round((after[pid]-before[pid])/1e7/elapsed*100,1), pid, names[pid]) for pid in names if before[pid] is not None and after[pid] is not None), reverse=True)
print('ELAPSED', round(elapsed,2))
print('TOP_CPU_ONE_CORE_PERCENT', usage[:25])
print('SUM_CPU_ONE_CORE_PERCENT', round(sum(row[0] for row in usage),1))

class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [('dwLength',ctypes.c_ulong),('dwMemoryLoad',ctypes.c_ulong),('ullTotalPhys',ctypes.c_ulonglong),('ullAvailPhys',ctypes.c_ulonglong),('ullTotalPageFile',ctypes.c_ulonglong),('ullAvailPageFile',ctypes.c_ulonglong),('ullTotalVirtual',ctypes.c_ulonglong),('ullAvailVirtual',ctypes.c_ulonglong),('ullAvailExtendedVirtual',ctypes.c_ulonglong)]

mem=MEMORYSTATUSEX()
mem.dwLength=ctypes.sizeof(mem)
k.GlobalMemoryStatusEx(ctypes.byref(mem))
print('MEMORY',mem.dwMemoryLoad,'%',round(mem.ullAvailPhys/2**30,2),'GiB free of',round(mem.ullTotalPhys/2**30,2))
