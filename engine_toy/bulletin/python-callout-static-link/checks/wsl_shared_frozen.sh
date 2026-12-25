S=/mnt/c/Users/alber/AppData/Local/Temp/claude/s/665465805327/scratchpad/contract; W=~/callout-link/final; cd $W || exit 1
sed -e 's/^static const struct _frozen table\[\]/const struct _frozen turing_measure_table[]/' -e '/^__attribute__((constructor))/d' -e '/^extern const struct/d' frozen.c > frozen_table.c
gcc -O2 -fPIC -c frozen_table.c -o frozen_table.o && gcc -O2 -fPIC -c $S/kit/shared_support.c -o shared_support.o || exit 1
bash $S/wsl_build.sh shared_frozen --c-object $W/frozen_table.o --c-object $W/shared_support.o | head -1
cd ~/callout-link; rm -rf ship_shared_frozen; mkdir ship_shared_frozen; cp shared_frozen/callout_node.so ship_dyn/libpython3.12.so.1.0 ship_shared_frozen/
stat -c '%s %n' ship_shared_frozen/*
cat > sf.sh <<'R'
export PATH=/usr/bin:/bin; cd ~/callout-link
for r in 1 2 3 4 5 6 7 8 9 10; do for f in ship_dyn ship_shared_frozen ship_final; do echo "$f round=$r $(cd $f && ../final/host ./callout_node.so 11 100000 --local 2>&1)"; done; done > measure_shared_frozen.txt
cd ship_shared_frozen && ../final/host ./callout_node.so 1 1000 --local --run "import time, encodings; print('alone', time.perf_counter() > 0, encodings.__spec__.origin)" | tail -2
R
unshare -m bash -c 'mount -t tmpfs none /usr/lib/python3.12 && mount -t tmpfs none /usr/lib/python3 && mount --bind /dev/null /usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0 && mount --bind /dev/null /usr/bin/python3.12 && bash sf.sh'
python3 $S/summarize.py measure_shared_frozen.txt; grep -v "ok=1 out=1 python_in_global_scope=1 initialized=1" measure_shared_frozen.txt | head -3; cp measure_shared_frozen.txt $S/
