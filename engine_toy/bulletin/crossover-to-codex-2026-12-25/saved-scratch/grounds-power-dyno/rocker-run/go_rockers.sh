cd /f/scratch/hl && powershell -NoProfile -ExecutionPolicy Bypass -File build_rockers.ps1 > press/rbuild.log 2>&1; grep -n 'error\|build exit' press/rbuild.log | cut -c1-230 | head -20
cd press; PATH="$PATH:/f/nogodsnomasters/studio-game/build-next/Release" timeout 500 ./rockers.exe F:/nogodsnomasters/studio-game/lit-full-house/game F:/scratch/hl/lib $1 > rockers.log 2>&1; echo "exit $?" >> rockers.log
grep -a '^PASS\|^FAIL\|^REFUSED\|^wrong\|^exit\|^laid\|^circuit\|^TV\|^paddles\|^no table\|doubled\|build refused' rockers.log | cut -c1-260
