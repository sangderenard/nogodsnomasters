cd /f/scratch/hl
rm -rf tree/nodus/tools tree/nodus/tests; cp -r "$1/tools" "$1/tests" tree/nodus/
powershell -NoProfile -ExecutionPolicy Bypass -File build_keys.ps1 > press/kbuild.log 2>&1; grep -n ': error\|build exit' press/kbuild.log | head -8 | cut -c1-260
cd press; python -B listen.py > listen_4.txt 2>&1 &
cd /f/scratch/hl/press
PATH="$PATH:/f/nogodsnomasters/studio-game/build-next/Release" timeout 900 ./keys.exe F:/nogodsnomasters/studio-game/lit-full-house/game F:/scratch/hl/lib 1.5 4 head > keys_4.log 2>&1; echo "exit $?" >> keys_4.log
wait
echo "== window"; grep -a '^PASS\|^FAIL\|^REFUSED\|^wrong\|^exit\|^  in the\|the head laid\|rror' keys_4.log | cut -c1-220 | tail -40; echo "== heard 4"; cut -c1-240 listen_4.txt
