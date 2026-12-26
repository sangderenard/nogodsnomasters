@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
set TMP=F:\scratch\nodus-eigen\tmp
set F=F:\scratch\nodus-eigen\fft
cl /nologo /O2 /Ob2 /GL /MD /DNDEBUG /EHsc /std:c++17 /fp:fast /DNOMINMAX /bigobj /arch:%1 /IC:\dev\Powershell\fftfree /IC:\dev\Powershell\fftfree\build\_deps\eigen-src %F%\cc.cpp /Fo%F%\%1\cc.obj /Fe%F%\%1\cc.exe /link /LTCG
echo %1 %errorlevel%
