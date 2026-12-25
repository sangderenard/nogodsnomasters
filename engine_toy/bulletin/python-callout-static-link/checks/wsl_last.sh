#!/bin/bash
S=/mnt/c/Users/alber/AppData/Local/Temp/claude/s/665465805327/scratchpad/contract
cd ~/callout-link || exit 1
bash $S/wsl_build.sh static_b --name callout_node_b --native-library /root/callout-link/static_python_needed.ld | head -1
gcc -O2 $S/two_nodes.c -o two_nodes -ldl
for m in global local; do echo "== two static nodes, $m"; PYTHONHOME=$HOME/callout-link/ship_static ./two_nodes ship_static/callout_node.so callout_node__root__packed static_b/callout_node_b.so callout_node_b__root__packed $m 2>&1 | cut -c1-230 | uniq -c | head -8; done
cat > last_ns.sh <<'R'
export PATH=/usr/bin:/bin H=$HOME/callout-link
for r in 1 2 3 4 5 6 7 8 9 10; do
 (cd $H/ship_dyn && echo "dyn round=$r $(./host ./callout_node.so 11 100000 --lazy 2>&1)")
 (cd $H/ship_static && echo "static_needed round=$r $(./host ./callout_node.so 11 100000 --lazy --set-home $H/ship_static 2>&1)")
 (cd $H/ship_static_frozen && echo "static_frozen round=$r $(./host ./callout_node.so 11 100000 --lazy --set-home $H/ship_static_frozen 2>&1)")
done > $H/measure_frozen.txt
imp() { (cd $H/ship_static_ext && ./host ./callout_node.so 0 0 --lazy --set-home $H/ship_static_ext --run "$1" 2>&1 | grep -v "^dlopen_ms" | tail -4 | cut -c1-260); }
V=$H/venv/lib/python3.12/site-packages; W=/mnt/c/dev/Powershell
echo "== bridge row, static interpreter"; imp "import sys; sys.dont_write_bytecode=True; sys.path[:0]=['$W/engine_toy','$W/speaktome']; import speaktome_bridge, speaktome_mcp.rest; print('import ok; refusal:', speaktome_bridge.exchange(b'not json', 1, bytes(96), 0)[0].rstrip(bytes(1))); print('extension files', sorted(m.__file__.rsplit('/',1)[1] for m in list(sys.modules.values()) if (getattr(m,'__file__',None) or '').endswith('.so')))"
echo "== fab_chips row without numpy"; imp "import sys; sys.dont_write_bytecode=True; sys.path[:0]=['$W/engine_toy']; import fab_chips"
echo "== fab_chips row with numpy shared modules beside it"; imp "import sys; sys.dont_write_bytecode=True; sys.path[:0]=['$W/engine_toy','$V']; import fab_chips, numpy; print('import ok', callable(fab_chips.fabricator_pickup_row), numpy.__version__)"
echo "== sampled_visibility row, numpy but no torch"; imp "import sys; sys.dont_write_bytecode=True; sys.path[:0]=['$W/nodus/module_library/source/tools','$W/spectral-analyzer','$V']; import _nodus_studio_sampled_visibility"
R
unshare -m bash -c "mount -t tmpfs none /usr/lib/python3.12 && mount -t tmpfs none /usr/lib/python3 && mount --bind /dev/null /usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0 && mount --bind /dev/null /usr/bin/python3.12 && bash last_ns.sh"
python3 $S/summarize.py measure_frozen.txt; cp measure_frozen.txt $S/
stat -Lc '%s %n' /usr/lib/python3.12/lib-dynload/_ssl*.so /lib/x86_64-linux-gnu/libssl.so.3 /lib/x86_64-linux-gnu/libcrypto.so.3
find /usr/lib -name "libnumpy*.a" -o -name "lib_ssl*.a" -o -name "*_multiarray*.a" -o -name "libtorch*.a" 2>/dev/null | wc -l; find venv -name "*.a" | head
