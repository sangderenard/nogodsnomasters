@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
cd /d F:\nogodsnomasters\studio-game\build-next
link.exe /nologo @F:\scratch\stacks\link.rsp
