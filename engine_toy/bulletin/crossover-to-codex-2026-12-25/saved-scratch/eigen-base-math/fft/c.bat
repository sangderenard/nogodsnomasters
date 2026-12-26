@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
if not defined NODUS_SRC (echo set NODUS_SRC to a Nodus checkout and NODUS_WORK to a scratch folder & exit /b 1)
if not defined NODUS_WORK (echo set NODUS_WORK to a scratch folder & exit /b 1)
if not exist %NODUS_WORK%\tmp mkdir %NODUS_WORK%\tmp
set TMP=%NODUS_WORK%\tmp
set F=%NODUS_WORK%\fft
cl /nologo /O2 /Ob2 /GL /MD /DNDEBUG /EHsc /std:c++17 /fp:fast /DNOMINMAX /bigobj /arch:%1 /IC:\dev\Powershell\fftfree /IC:\dev\Powershell\fftfree\build\_deps\eigen-src %F%\cc.cpp /Fo%F%\%1\cc.obj /Fe%F%\%1\cc.exe /link /LTCG
echo %1 %errorlevel%
