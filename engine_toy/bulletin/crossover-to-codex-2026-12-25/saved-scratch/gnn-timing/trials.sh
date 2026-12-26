cd /f/scratch/gnn-timing/work; export TMP='F:\scratch\tmp' TEMP='F:\scratch\tmp' MOCK_PAGE='F:/nogodsnomasters/turing/build/meowdoku/web/nodus-trials/index.html'
N=../build/Release/mock_network_test.exe
t(){ timeout $4 $N new tune:$3 "$2" > m/t$1.log 2>&1; echo "$2 exit $?"; }
i=0; for n in line decoy "late join" loop "newest only" "nobody reads" "rare control" bursts "nothing to gain" "lost packets" "two lines" "long chain"; do i=$((i+1)); t $i "$n" 40 700 & sleep 1.3; done; wait; t 0 crowd 90 1500
