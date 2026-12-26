# bash run.sh <Nodus checkout> <folder for the results>, both as WSL sees them (/mnt/f/...).
S=$1; H=$(cd "$(dirname "$0")" && pwd); E=/mnt/c/dev/Powershell/fftfree/build/_deps/eigen-src; mkdir -p "$2"; cd "$2" || exit 1
g++ --version | head -1; command -v aarch64-linux-gnu-g++
one() { n=$1; shift; g++ -std=c++20 -O2 -fPIC -Wall -Wextra -ffp-contract=off "$@" -I$S/include -I$S/src -isystem $E -c $S/src/common/tensors/abstraction/tensor_math_eigen.cpp -o $n.o 2>$n.log && g++ -std=c++20 -O2 -I$S/include -I$S/src "$H/check.cpp" $n.o -o $n.out 2>>$n.log && ./$n.out >$n.txt 2>&1; echo "rc $?" >>$n.txt; }
one native -march=native & one avx2 -mavx2 -mfma & one base & wait
for n in native avx2 base; do echo "== $n"; cat $n.txt; grep -m6 "warning\|error" $n.log; done
