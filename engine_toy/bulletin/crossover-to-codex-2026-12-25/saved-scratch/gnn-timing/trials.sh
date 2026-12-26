# bash trials.sh <build folder>/Release <empty work folder> : the 13 mock networks, about 14 minutes
# Paths like F:/scratch/yours/work. Stops nothing and starts nothing else. Read the results with: grep -ah '^proof' <work>/m/*.log
B=${1:?the folder with mock_network_test.exe}; W=${2:?a work folder}
mkdir -p "$W/m" /f/scratch/tmp && cd "$W" || exit 1
export TMP='F:\scratch\tmp' TEMP='F:\scratch\tmp' MOCK_PAGE='F:/nogodsnomasters/turing/build/meowdoku/web/nodus-trials/index.html'
N=$B/mock_network_test.exe
t(){ timeout $4 "$N" new tune:$3 "$2" > m/t$1.log 2>&1; echo "$2 exit $?"; }
i=0; for n in line decoy "late join" loop "newest only" "nobody reads" "rare control" bursts "nothing to gain" "lost packets" "two lines" "long chain" ; do i=$((i+1)); t $i "$n" 40 700 & sleep 1.3; done; wait; t 0 crowd 90 1500
[ -n "$UNSEEN" ] && { for n in wild "two speeds" "loop in a loop"; do i=$((i+1)); t $i "$n" 40 900 & sleep 1.3; done; wait; }   # UNSEEN=1: the three later ones too
grep -ah '^proof\|^FAIL' m/*.log | cut -c1-420
