#!/bin/sh
# The window, the trainer with no window, and the check of a whole try's gradient. After ../build.sh, whose kernels draw the animals.
set -e; cd "$(dirname "$0")/.."; PATH="/c/Program Files/LLVM/bin:$PATH"; W=${WORKSPACE:-../../..}; V=$W/nodus/build/vcpkg_installed/x64-windows; C="clang++ -std=c++20 -O2 -march=native -Wno-deprecated-declarations -D_CRT_SECURE_NO_WARNINGS -Igradient -I. -Ibuild -Wl,/STACK:67108864"
$C gradient/train.cpp -o build/gradient/train.exe & a=$!; $C gradient/check.cpp -o build/gradient/check.exe & b=$!
$C -I$V/include -I$W/nodus/include gradient/gradient_shell.cpp build/obj/*.obj $V/lib/SDL3.lib -lopengl32 -luser32 -o build/gradient/gradient_shell.exe & c=$!; wait $a; wait $b; wait $c
