Small tools of the eigen-base-math lane, copied from F:\scratch\nodus-eigen. They still name that folder and the
checkout claude__eigen-engine: change both before use.

- configure-engine.ps1, build-engine.ps1 -Target a,b: the build tree.
- oldcore.bat: the core with the old math (needs `git archive 57d1c18 include src` unpacked in base-src), and plain.exe, dump.exe.
- lock.bat: the core with e2b307c's in_memory_backend.cpp.
- plain.cpp, pt.py: time every operation through the calls that name no engine; the table old / new. pt-all.txt is the result.
- dump.cpp, diff.py, numpy_check.py (uses diff_load.py): write every answer; compare two cores; compare with NumPy.
- bench.cpp, tab.py, widths.bat: one engine by name; the SSE2, AVX2 and AVX-512 builds.
- old.cpp, old.bat: a stand-in for a processor older than the build. gcc/: the kernels under GCC in WSL.
- fft/ff.cpp, cc.cpp: Eigen's FFT against fft_cffi.dll by the row's call, and complex to complex.
- dual-ir-to-nodus-rows-proposal.md: the proposal for the second task.
- race.cpp, race.bat: 22 threads looking up, adding, replacing and destroying the same tensors (`race.exe 7`, `race.exe 7 small`). few.cpp: large F64 calls, repeated.
