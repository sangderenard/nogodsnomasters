#!/bin/bash
# usage: time_forms.sh NODE.c NODE.f90 WORK_DIR     (x86-64 or ARM64 Ubuntu 24.04, Python 3.12)
# Links the compiler's generated node source in the Python-calling and the static form with the compiler's own
# flags, then times both loaded as Nodus loads a plugin (RTLD_NOW | RTLD_LOCAL). About 20 s. Writes only WORK_DIR.
set -e
K=$(cd "$(dirname "$0")" && pwd); c=$(realpath "$1"); f=$(realpath "$2"); mkdir -p "$3"; cd "$3"
M=$(uname -m)-linux-gnu; A=/usr/lib/python3.12/config-3.12-$M/libpython3.12-pic.a; L=/usr/lib/$M/libpython3.12.so.1.0
for need in "$A" "$L" /usr/lib/$M/libexpat.so /usr/lib/$M/libz.so; do [ -e "$need" ] || { echo "missing $need"; exit 1; }; done
command -v gfortran >/dev/null || { echo "missing gfortran"; exit 1; }
O="-O3 -march=native -flto=auto -funroll-loops -fomit-frame-pointer"; mkdir -p dyn/lib static
gfortran $O -ffree-line-length-none -fPIC -c "$f" -o node.f.o; gcc $O -fPIC -std=c11 -c "$c" -o node.c.o
/usr/bin/python3.12 "$K/make_frozen.py" frozen.c encodings encodings.aliases encodings.utf_8 encodings.ascii encodings.latin_1
gcc -O2 -fPIC -c frozen.c -o frozen.o; gcc -O2 -fPIC -c "$K/static_support.c" -o support.o; gcc -O2 "$K/host.c" -o host -ldl
sed "s#@ARCHIVE@#$A#" "$K/static_python.ld.in" > static_python.ld
R="-flto=auto -Wl,-rpath,\$ORIGIN -Wl,--disable-new-dtags -ldl"
gfortran -shared node.c.o node.f.o -o dyn/callout_node.so $R
gfortran -shared node.c.o node.f.o frozen.o support.o "$PWD/static_python.ld" -o static/callout_node.so $R
cp "$L" dyn/
/usr/bin/python3.12 - <<'P'
# the archive stage_cpython_runtime writes: same exclusions, same compression
import sysconfig, zipfile; from pathlib import Path
s = Path(sysconfig.get_path("stdlib")); x = {"site-packages","dist-packages","__pycache__","test","tests","tkinter","idlelib","ensurepip","lib-dynload"}
with zipfile.ZipFile("dyn/lib/python312.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for p in sorted(s.rglob("*")):
        r = p.relative_to(s)
        if not x.intersection(r.parts) and p.suffix not in {".pyc",".so"} and p.is_file(): z.write(p, r.as_posix())
P
uname -mr; /usr/bin/python3.12 -V; find dyn static -type f -printf '%s  %p\n' | sort -k2
export PATH=/usr/bin:/bin
for r in 1 2 3 4 5 6 7 8 9 10; do for d in dyn static; do echo "$d round=$r $(cd $d && ../host ./callout_node.so 11 100000 --local 2>&1)"; done; done > times.txt
/usr/bin/python3.12 "$K/summarize.py" times.txt; grep -vc "ok=1 out=1 python_in_global_scope=1 initialized=1" times.txt || true
