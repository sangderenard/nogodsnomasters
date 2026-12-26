Small tools of the eigen-base-math lane. They need no other folder of the lane that wrote them.

Copy this folder's files into a scratch folder of your own on F: (the .bat files compile the .cpp beside them there), then:

    powershell -NoProfile -File configure-engine.ps1 -Source <Nodus checkout> -Work <scratch folder>
    powershell -NoProfile -File build-engine.ps1 -Work <scratch folder> -Target tensor_engine_compare_test,test_eigen_kernel
    set NODUS_SRC=<Nodus checkout>      (for the .bat files, with \ in the names)
    set NODUS_WORK=<scratch folder>

They also read what is on this PC: Visual Studio 2022, `C:\dev\Powershell\fftfree\build\_deps\eigen-src` (Eigen's source) and
`C:\dev\Powershell\studio-game\inputs\vcpkg`.

- configure-engine.ps1, build-engine.ps1: the build tree, `<scratch folder>/build-engine`.
- loops.py <checkout>: finds loops that do arithmetic on arrays. loops.bat: builds the three timing programs behind the list in
  section 6 of `eigen-base-math.md`: loops-hdr-curve.cpp, loops-gamma-clouds-mic.cpp, loops-sky-sums-radio.cpp. They hold copies of
  the loops as they stood, so they time without the house.
- oldcore.bat: the core with the math from before Eigen, plus plain.exe and dump.exe. First unpack
  `git archive 57d1c18 include src` into `<scratch folder>/base-src`. It links the other objects of `build-engine`.
- plain.cpp, pt.py: time every operation through the calls that name no engine; the table old / new. pt-all.txt is the result.
- dump.cpp, diff.py, numpy_check.py (uses diff_load.py): write every answer; compare two cores; compare with NumPy.
- bench.cpp, tab.py, widths.bat <SSE2|AVX2|AVX512>: one engine by name; the three widths.
- old.cpp, old.bat: a stand-in for a processor older than the build. Put tensor_math_eigen.cpp with old-cpu.patch applied into
  `<scratch folder>/w-OLDCPU` first.
- race.cpp, race.bat (after oldcore.bat): 22 threads looking up, adding, replacing and destroying the same tensors (`race.exe 7`,
  `race.exe 7 small`). few.cpp: large F64 calls, repeated.
- gcc/run.sh <checkout> <results folder>: the kernels under GCC in WSL.
- fft/ff.cpp, cc.cpp, b.bat, c.bat: Eigen's FFT against fft_cffi.dll by the row's call, and complex to complex.
- dual-ir-to-nodus-rows-proposal.md: the proposal for the second task.
- lock.bat: a record only. It built the core with the lock fix before that was merged.
