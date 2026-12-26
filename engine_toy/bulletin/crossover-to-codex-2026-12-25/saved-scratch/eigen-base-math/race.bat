@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
set S=F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__tensor-store-lookups
set W=F:\scratch\nodus-eigen
set TMP=%W%\tmp
cl /nologo /std:c++20 /O2 /EHsc /MD /DNOMINMAX /I%S%\include /I%S%\src %W%\race.cpp /Fo%W%\tmp\race.obj /Fe%W%\race.exe /link %W%\v-old\nodus_tensor_core.lib
echo race %errorlevel%
