# The fuse test's parts side by side, each in its own folder: ft.sh part...
export TMP='F:\scratch\tmp' TEMP='F:\scratch\tmp'; R=/f/nogodsnomasters/studio-game/build-next/Release
for p in "$@"; do mkdir -p /f/scratch/fuse-test/$p; cd /f/scratch/fuse-test/$p; (timeout 170 $R/fuse_test.exe $p > out.txt 2>&1; echo "rc=$?" >> out.txt) & done; wait
for p in "$@"; do echo "== $p"; grep -av DEBUG /f/scratch/fuse-test/$p/out.txt | grep -a 'FAIL\|us a tick\|fused as\|refused\|speed\|failures\|rc=\|error\|\[fuse\]\|case' | cut -c1-240 | tail -${TAIL:-30}; done
