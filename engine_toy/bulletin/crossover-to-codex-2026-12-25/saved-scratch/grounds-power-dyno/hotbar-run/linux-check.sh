N=/mnt/f/nogodsnomasters/srv/state/content/checkouts/17/nodus/claude__house-next-lay; T=$N/module_library/source/tools; H=$T/house; O=/mnt/f/scratch/hl/linux
I="-I$N -I$N/include -I$T -I$H -I$N/src -I$N/tools/house_build -isystem /mnt/f/nogodsnomasters/fftfree/build/_deps/eigen-src"
one() { local n=$(basename $1); if timeout 400 g++ -std=c++20 -fsyntax-only -w -DSTUDIO_MACHINE_ROW -DNODUS_REPO_ROOT='"/x"' $I $1 > $O/$n.log 2>&1; then echo "ok   $n"; else echo "FAIL $n"; grep -m3 'error' $O/$n.log; fi; }
export -f one; export N T H O I
printf '%s\n' $T/hotbar.cpp $T/game_controller.cpp $T/sdl_input.cpp $H/inventory.cpp $N/tests/hotbar_test.cpp $N/tools/house_build/build_objects.cpp $N/tools/house_build/build_offices.cpp | xargs -P 4 -I{} bash -c 'one {}'
