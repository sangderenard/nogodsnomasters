@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
if not defined NODUS_SRC (echo set NODUS_SRC to a Nodus checkout and NODUS_WORK to a scratch folder & exit /b 1)
if not defined NODUS_WORK (echo set NODUS_WORK to a scratch folder & exit /b 1)
if not exist %NODUS_WORK%\tmp mkdir %NODUS_WORK%\tmp
set S=%NODUS_SRC%
set W=%NODUS_WORK%
set TMP=%W%\tmp
cl /nologo /std:c++20 /O2 /EHsc /MD /DNOMINMAX /I%S%\include /I%S%\src %W%\race.cpp /Fo%W%\tmp\race.obj /Fe%W%\race.exe /link %W%\v-old\nodus_tensor_core.lib
echo race %errorlevel%
