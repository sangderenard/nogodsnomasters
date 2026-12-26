@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
if not defined NODUS_WORK (echo set NODUS_WORK to a scratch folder & exit /b 1)
if not exist %NODUS_WORK%\tmp mkdir %NODUS_WORK%\tmp
set TMP=%NODUS_WORK%\tmp
for %%P in (loops-sky-sums-radio loops-gamma-clouds-mic loops-hdr-curve) do cl /nologo /std:c++20 /O2 /Ob2 /EHsc /MD /fp:precise /arch:AVX512 /DNOMINMAX /IC:\dev\Powershell\fftfree\build\_deps\eigen-src %~dp0%%P.cpp /Fo%NODUS_WORK%\tmp\%%P.obj /Fe%NODUS_WORK%\%%P.exe
