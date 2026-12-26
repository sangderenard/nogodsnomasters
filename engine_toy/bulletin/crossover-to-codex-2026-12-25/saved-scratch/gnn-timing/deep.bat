@rem deep.bat <nodus checkout> <build folder>, both with backslashes; start it in a scratch folder
@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
cl /nologo /std:c++20 /O2 /EHsc /MD /DNOMINMAX /I%1\include /I%1 %~dp0deep.cpp /Fe%2\Release\deep.exe /link %2\Release\nodus_tensor_core.lib
echo cl %errorlevel%
%2\Release\deep.exe
