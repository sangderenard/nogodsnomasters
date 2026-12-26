@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
setlocal enabledelayedexpansion
set S=F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__eigen-base-math
set W=F:\scratch\nodus-eigen
set V=%1
set TMP=%W%\tmp
if not exist %W%\w-%V% mkdir %W%\w-%V%
set A=/arch:AVX512
if %V%==SSE2 set A=
cl /nologo /c /std:c++20 /O2 /Ob2 /EHsc /MD /GS /fp:precise /openmp /D_WINDLL /DWIN32 /D_WINDOWS /DNDEBUG /I%S%\include /I%S%\src /I%S%\src\common\tensors\abstraction /IC:\dev\Powershell\fftfree\build\_deps\eigen-src %A% %W%\w-OLDCPU\tensor_math_eigen.cpp /Fo%W%\w-%V%\tensor_math_eigen.obj
if errorlevel 1 exit /b 1
cd /d %W%\build\nodus_tensor_core.dir\Release
(for %%F in (*.obj) do @if /i not %%F==tensor_math_eigen.obj echo %%F)>%W%\w-%V%\o.rsp
link /nologo /DLL /DEF:%W%\short.def /OUT:%W%\w-%V%\nodus_tensor_core.dll /IMPLIB:%W%\w-%V%\nodus_tensor_core.lib @%W%\w-%V%\o.rsp %W%\w-%V%\tensor_math_eigen.obj C:\VulkanSDK\1.4.335.0\Lib\vulkan-1.lib user32.lib gdi32.lib advapi32.lib opengl32.lib
echo %V% %errorlevel%
