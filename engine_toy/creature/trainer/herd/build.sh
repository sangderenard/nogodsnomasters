#!/bin/sh
# The window, the trainer with no window, and the check of a whole try's gradient, into build/herd.
set -e; cd "$(dirname "$0")/.."; mkdir -p build/herd/brains; PATH="/c/Program Files/LLVM/bin:$PATH"; W=${WORKSPACE:-../../..}; V=$W/nodus/build/vcpkg_installed/x64-windows; C="clang++ -std=c++20 -O2 -march=native -Wno-deprecated-declarations -D_CRT_SECURE_NO_WARNINGS -Iherd -I. -Wl,/STACK:67108864"
$C herd/train.cpp -o build/herd/train.exe & a=$!; $C herd/check.cpp -o build/herd/check.exe & b=$!
$C herd/prove.cpp -o build/herd/prove.exe & d=$!
$C herd/bodies.cpp -o build/herd/bodies.exe & g=$!
$C -shared herd/try_law.cpp -o build/herd/creature_try.dll & e=$!; $C herd/try_check.cpp -o build/herd/try_check.exe & f=$!
$C -I$V/include -I$W/nodus/include herd/herd_shell.cpp $V/lib/SDL3.lib -lopengl32 -luser32 -o build/herd/herd_shell.exe & c=$!; wait $a; wait $b; wait $c; wait $d; wait $e; wait $f; wait $g; cp -u $V/bin/SDL3.dll build/herd/
