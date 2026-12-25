#!/bin/bash
# The Nodus Python row support library in both forms, same object file, same Python 3.12.3; ten alternating rounds.
S=/mnt/c/Users/alber/AppData/Local/Temp/claude/s/665465805327/scratchpad/contract
N=/mnt/c/dev/Powershell/nodus; E=/mnt/c/dev/Powershell/engine_toy
cd ~/callout-link/row || exit 1
rm -rf dyn static; mkdir -p dyn/lib static/lib
# nodus_tensor_core stays unresolved (lazy): only Bytes ports call it, and no Bytes port is timed here.
g++ -shared -o dyn/libnodus_python_row.so python_row_tool.o -L$HOME/callout-link/ship_dyn -l:libpython3.12.so.1.0 -Wl,-rpath,'$ORIGIN' -Wl,-z,lazy || exit 1
g++ -shared -o static/libnodus_python_row.so python_row_tool.o ~/callout-link/static_python_needed.ld -Wl,-z,lazy || exit 1
cp ~/callout-link/ship_dyn/libpython3.12.so.1.0 dyn/
for d in dyn static; do
  cp ~/callout-link/ship_dyn/lib/python312.zip $d/lib/; mkdir -p $d/lib/python3.12; cp -r /usr/lib/python3.12/lib-dynload $d/lib/python3.12/
  g++ -std=c++20 -O2 -I$N -I$N/include $S/row_linux/row_host.cpp -o $d/row_host -L$d -lnodus_python_row -Wl,-rpath,'$ORIGIN' -Wl,-z,lazy -Wl,--unresolved-symbols=ignore-in-shared-libs || exit 1
  stat -c '%s  %n' $d/*.so*
done
cp $S/../row/trivial_row.py $E/speaktome_bridge.py .
hide='mount -t tmpfs none /usr/lib/python3.12 && mount -t tmpfs none /usr/lib/python3 && mount --bind /dev/null /usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0 && mount --bind /dev/null /usr/bin/python3.12'
cat > rounds.sh <<'R'
export PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1
for r in 1 2 3 4 5 6 7 8 9 10; do for row in trivial bridge; do for d in dyn static; do
  src=trivial_row.py; [ $row = bridge ] && src=speaktome_bridge.py
  echo "$row/$d $(PYTHONHOME=$PWD/$d ./$d/row_host $row $PWD/$src 500000 2>&1 | tail -1)"
done; done; done
R
unshare -m bash -c "$hide && bash rounds.sh" > row_times.txt 2>&1
python3 - <<'P'
import re,statistics as s
rows={}
for l in open("row_times.txt"):
    m=re.match(r"(\S+) initialize_ms=([\d.]+) first_call_ms=([\d.]+) per_call_ns=([\d.]+) ok=1",l)
    if m: rows.setdefault(m[1],[]).append([float(x) for x in m.groups()[1:]])
    else: print("BAD",l.strip()[:300])
for k,v in rows.items():
    a,b,c=zip(*v); print(f"{k:16} runs={len(v)} initialize ms {s.median(a):.2f} ({min(a):.2f}-{max(a):.2f})  first ms {s.median(b):.3f}  per call ns {s.median(c):.1f} ({min(c):.1f}-{max(c):.1f})")
P
cp row_times.txt $S/row_linux/
