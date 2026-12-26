@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
cl /nologo /std:c++20 /O2 /EHsc /MD /DNOMINMAX /I%1\include /I%1 F:\scratch\gnn-timing\same.cpp /FoF:\scratch\gnn-timing\same.obj /FeF:\scratch\gnn-timing\newcore\same.exe /link F:\scratch\gnn-timing\build\Release\nodus_tensor_core.lib
echo cl %errorlevel%
