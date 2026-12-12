# Hosts

Programs that run a lowered machine bench on Nodus and do what the room around it would.

* `record_bench.cpp`: runs a bench (`nodus.machine-bench.v1`, from Turing's `tools/build_machine_bench.py`) and writes
  the A/V sampler's take (its drive's `take_left`, `take_right` ports, recording with REC latched) to a WAV file.

Build against a Nodus build tree `$B` (configured from `$NODUS`), with the same flags as Nodus's `machine_bench_test`.
On Linux, Nodus's `src/headless/machine_table.cpp` passes an `unsigned long long*` where the ABI takes a `uint64_t*`
(the same type on Windows, not on Linux), so compile it on its own with `-fpermissive` until Nodus fixes it:

    F="-O3 -std=c++20 -DNODUS_HEADLESS_BUILD=1 -DNOMINMAX -I$NODUS -I$NODUS/include -I$NODUS/src -isystem /usr/include/eigen3"
    c++ $F -fpermissive -w -c $NODUS/src/headless/machine_table.cpp -o machine_table.o
    c++ $F record_bench.cpp $B/CMakeFiles/machine_bench_test.dir/src/headless/nodus_headless_abi.cpp.o machine_table.o \
        $B/libcanvas_tables_static.a -L$B -lnodus_runtime -lnodus_python_row -lnodus_tensor_core \
        -lssl -lcrypto -lpng16 -lfreetype -lharfbuzz -ldl -Wl,-rpath,$B -o record_bench

    ./record_bench <bench file> take.wav 30
