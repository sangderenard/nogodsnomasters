#!/bin/sh
# After export.py: Turing's LLVM to this machine's code (only what changed), then the window, the trainer with no window, and the checks.
# WORKSPACE is the folder nodus/ is in, for SDL3 and its font; LLVM's clang is used.
set -e; cd "$(dirname "$0")"; PATH="/c/Program Files/LLVM/bin:$PATH"; W=${WORKSPACE:-../../..}; V=$W/nodus/build/vcpkg_installed/x64-windows; mkdir -p build/obj build/brains
for o in build/obj/*.obj; do [ -f "build/law/$(basename "$o" .obj).ll" ] || rm -f "$o"; done
ls build/law/*.ll | xargs -P 10 -I{} sh -c 'o=build/obj/$(basename {} .ll).obj; h=$(md5sum < {}); [ -f $o ] && [ "$(cat $o.md5 2>/dev/null)" = "$h" ] || { clang --target=x86_64-pc-windows-msvc -O3 -march=native -Wno-override-module -c {} -o $o && echo "$h" > $o.md5; }'
C="clang++ -std=c++20 -O2 -march=native -Wno-deprecated-declarations -D_CRT_SECURE_NO_WARNINGS -Ibuild"
$C train.cpp build/obj/*.obj -o build/train.exe & a=$!; $C check.cpp build/obj/*.obj -o build/check.exe & b=$!
$C -I$V/include -I$W/nodus/include trainer_shell.cpp build/obj/*.obj $V/lib/SDL3.lib -lopengl32 -luser32 -o build/trainer_shell.exe & c=$!
$C versus.cpp build/obj/*.obj -o build/versus.exe & d=$!
wait $a; wait $b; wait $c; wait $d; cp -u $V/bin/SDL3.dll build/
