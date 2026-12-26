@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
if not defined NODUS_SRC (echo set NODUS_SRC to a Nodus checkout and NODUS_WORK to a scratch folder & exit /b 1)
if not defined NODUS_WORK (echo set NODUS_WORK to a scratch folder & exit /b 1)
if not exist %NODUS_WORK%\tmp mkdir %NODUS_WORK%\tmp
set TMP=%NODUS_WORK%\tmp
set F=%NODUS_WORK%\fft
set E=C:\dev\Powershell\fftfree\build\_deps\eigen-src
if not exist %F%\%1 mkdir %F%\%1
if %2==dll cl /nologo /O2 /Ob2 /GL /MD /DNDEBUG /EHsc /std:c++17 /fp:fast /openmp /bigobj /arch:%1 /DFFT_CFFI_BUILD /DFFT_CFFI_EXPORTS /IC:\dev\Powershell\fftfree /I%E% C:\dev\Powershell\fftfree\fft_cffi.cpp /LD /Fo%F%\%1\ /Fe%F%\%1\fft_cffi.dll /link /LTCG
if %2==exe cl /nologo /O2 /Ob2 /MD /DNDEBUG /EHsc /std:c++17 /fp:fast /DNOMINMAX /bigobj /arch:%1 /I%E% %F%\ff.cpp /Fo%F%\%1\ff.obj /Fe%F%\%1\ff.exe
echo %1 %2 %errorlevel%
