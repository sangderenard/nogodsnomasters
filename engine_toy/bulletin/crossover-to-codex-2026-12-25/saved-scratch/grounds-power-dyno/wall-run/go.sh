cd /f/scratch/hl/press
PATH="$PATH:/f/nogodsnomasters/studio-game/build-next/Release" timeout 2400 ./press.exe F:/nogodsnomasters/studio-game/lit-full-house/game F:/scratch/hl/lib ${1:-1.5} > run.log 2>&1; echo "exit $?" >> run.log
grep -v 'DEBUG\|gp_\|rope\|bound canvas\|artifact\|MSB\|MSBuild\|CMake\|Build files\|Checking\|Building\|Creating library\|vcxproj\|^ *$\|\.cpp$\|CMAKE_\|^-- \|Manually' run.log | cut -c1-300 | tail -90
