#!/bin/bash
# Which modules can the static node's interpreter import?  Installed Python hidden.
S=/mnt/c/Users/alber/AppData/Local/Temp/claude/s/665465805327/scratchpad/contract
cd ~/callout-link || exit 1
gcc -O2 $S/host.c -o host -ldl || exit 1
for d in ship_dyn ship_static; do
  rm -rf ${d}_ext; cp -r $d ${d}_ext; cp host ${d}_ext/
  mkdir -p ${d}_ext/lib/python3.12; cp -r /usr/lib/python3.12/lib-dynload ${d}_ext/lib/python3.12/
done
echo "lib-dynload: $(ls /usr/lib/python3.12/lib-dynload | wc -l) files, $(du -sb /usr/lib/python3.12/lib-dynload | cut -f1) bytes"
echo "numpy in the scratch environment: $(du -sb venv/lib/python3.12/site-packages/numpy venv/lib/python3.12/site-packages/numpy.libs 2>/dev/null | cut -f1 | paste -sd+ | bc) bytes"
export NUMPY_SITE=$HOME/callout-link/venv/lib/python3.12/site-packages
tests=(
"import sys; print('builtin modules', len(sys.builtin_module_names), [m for m in ('time','math','zlib','_socket','_ssl','_sha2','_struct','select') if m in sys.builtin_module_names])"
"import _ssl, ssl, _socket, urllib.request; print('ssl ok', ssl.OPENSSL_VERSION, _ssl.__file__.rsplit('/',1)[1])"
"import sys; sys.path.append('$NUMPY_SITE'); import numpy; print('numpy ok', numpy.__version__, int(numpy.arange(5).sum()), numpy.linalg.det(numpy.eye(3)))"
"import hashlib; print('hashlib.sha256', hashlib.sha256(b'x').hexdigest()[:8], type(hashlib.sha256(b'x')).__module__)"
"import _sha2; print('_sha2.sha256', _sha2.sha256(b'x').hexdigest()[:8])"
)
run_tests() {
  for d in ship_dyn_ext ship_static_ext; do
    extra=""; [ $d = ship_static_ext ] && extra="--lazy --set-home $HOME/callout-link/$d"
    for t in "${tests[@]}"; do
      echo "--- $d: ${t:0:60}"
      (cd $d && ./host ./callout_node.so 0 0 $extra --run "$t" 2>&1 | grep -v "^dlopen_ms" | cut -c1-300; echo "exit=${PIPESTATUS[0]}")
    done
    (cd $d && ./host ./callout_node.so 0 0 $extra --report --run "import sys; sys.path.append('$NUMPY_SITE'); import numpy, _ssl" 2>&1 | grep "^mapped" | sed 's#.*/##' | sort | uniq -c | tr '\n' ' '; echo)
  done
}
export -f run_tests; export tests_str="$(declare -p tests)"
unshare -m bash -c 'eval "$tests_str"; mount -t tmpfs none /usr/lib/python3.12 && mount -t tmpfs none /usr/lib/python3 && mount --bind /dev/null /usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0 && mount --bind /dev/null /usr/bin/python3.12 && PATH=/usr/bin:/bin run_tests'
