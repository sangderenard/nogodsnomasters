cd /f/scratch/hl/press
python -B listen.py > listen_$1.txt 2>&1 &
PATH="$PATH:/f/nogodsnomasters/studio-game/build-next/Release" timeout 900 ./visit.exe F:/nogodsnomasters/studio-game/lit-full-house/game F:/scratch/hl/lib 1.5 $1 > visit_$1.log 2>&1; echo "exit $?" >> visit_$1.log
wait
