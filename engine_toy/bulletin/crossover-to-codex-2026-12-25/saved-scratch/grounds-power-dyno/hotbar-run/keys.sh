cd /f/scratch/hl/press
PATH="$PATH:/f/nogodsnomasters/studio-game/build-next/Release" timeout 900 ./keys.exe F:/nogodsnomasters/studio-game/lit-full-house/game F:/scratch/hl/lib 1.5 $1 > keys_$1.log 2>&1; echo "exit $?" >> keys_$1.log
