# every network through the real tuner, four at a time, 2 minutes to search; crowd by itself
# as it was run; section 4 of gnn-timing.md says how to run one network
cd /f/scratch/gnn-timing/work; export MOCK_PAGE='F:/nogodsnomasters/turing/build/meowdoku/web/nodus-trials/index.html'
W=$1; rm -rf $W; mkdir -p $W; cp -r r7/module_library $W/; T=../build/Release/mock_network_test.exe; A=F:/scratch/gnn-timing/work/$W; S="solve:F:/scratch/gnn-timing/build/Release/nodus_graph_solve.exe:2"
$T $A rows > $W/rows.log 2>&1; echo "rows $?"
one() { f="$W/$(echo $2 | tr ' ' '_').$3log"; timeout 900 $T $A "$1" "$2" > $f 2>&1; grep -ah "^proof\|^FAIL" $f | cut -c1-600; }
some() { for n in "$@"; do one "$S" "$n" & sleep 0.5; done; }
some decoy line loop "two speeds"; wait
some "lost packets" "nobody reads" "newest only" "late join"; wait
some "long chain" "rare control" "two lines"; one "direct:F:/scratch/gnn-timing/build/Release/nodus_graph_solve.exe:2" bursts direct. & wait
some "loop in a loop" wild bursts "nothing to gain"; wait
S="solve:F:/scratch/gnn-timing/build/Release/nodus_graph_solve.exe:4"; some crowd; wait
echo finished
