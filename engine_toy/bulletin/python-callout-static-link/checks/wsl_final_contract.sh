S=/mnt/c/Users/alber/AppData/Local/Temp/claude/s/665465805327/scratchpad/contract; cd ~/callout-link
bash $S/wsl_build.sh static_final --native-library /root/callout-link/final/static_python.ld --c-object /root/callout-link/final/frozen.o --c-object /root/callout-link/final/support.o | head -6
rm -rf ship_final; mkdir ship_final; cp static_final/callout_node.so ship_final/
for r in 1 2 3 4 5 6 7 8 9 10; do
 echo "dyn round=$r $(cd ship_dyn && PATH=/usr/bin:/bin ../final/host ./callout_node.so 11 100000 --local 2>&1)"
 echo "static round=$r $(cd ship_final && PATH=/usr/bin:/bin ../final/host ./callout_node.so 11 100000 --local 2>&1)"
done > measure_final_contract.txt
stat -c '%s %n' ship_final/* ; python3 $S/summarize.py measure_final_contract.txt; cp measure_final_contract.txt $S/
unshare -m bash -c 'mount -t tmpfs none /usr/lib/python3.12 && mount -t tmpfs none /usr/lib/python3 && mount --bind /dev/null /usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0 && mount --bind /dev/null /usr/bin/python3.12 && cd ship_final && PATH=/usr/bin:/bin ../final/host ./callout_node.so 1 1000 --local --run "import time; print(\"alone\", time.perf_counter() > 0)"' 2>&1 | tail -2
