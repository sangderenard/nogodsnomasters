S=/mnt/c/Users/alber/AppData/Local/Temp/claude/s/665465805327/scratchpad/contract; cd ~/callout-link
bash $S/wsl_build.sh static_final_b --name callout_node_b --native-library /root/callout-link/final/static_python.ld --c-object /root/callout-link/final/frozen.o --c-object /root/callout-link/final/support.o | head -1
rm -rf ship_final_b; mkdir ship_final_b; cp static_final_b/callout_node_b.so ship_final_b/
sed 's/RTLD_LAZY | /RTLD_NOW | /' $S/two_nodes.c > two_now.c; grep -c "RTLD_NOW |" two_now.c; gcc -O2 two_now.c -o two_now -ldl
for i in 1 2 3; do PATH=/usr/bin:/bin ./two_now ship_final/callout_node.so callout_node__root__packed ship_final_b/callout_node_b.so callout_node_b__root__packed local; echo "exit=$?"; done
echo "== shared form, two nodes"; PATH=/usr/bin:/bin ./two_now ship_dyn/callout_node.so callout_node__root__packed ship_dyn/callout_node.so callout_node__root__packed local; echo "exit=$?"
