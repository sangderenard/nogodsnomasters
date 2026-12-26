@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
cl /nologo /std:c++20 /O2 /EHsc /MD /IC:\dev\Powershell\nodus /IC:\dev\Powershell\nodus\include row_harness.cpp /Fe:row_harness.exe /link C:\dev\Powershell\studio-game\build-next\Release\nodus_python_row.lib
