@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
if not defined NODUS_SRC (echo set NODUS_SRC to a Nodus checkout and NODUS_WORK to a scratch folder & exit /b 1)
if not defined NODUS_WORK (echo set NODUS_WORK to a scratch folder & exit /b 1)
if not exist %NODUS_WORK%\tmp mkdir %NODUS_WORK%\tmp
setlocal enabledelayedexpansion
set S=%NODUS_WORK%\base-src
set W=%NODUS_WORK%
set TMP=%W%\tmp
set FL=/nologo /std:c++20 /O2 /Ob2 /EHsc /MD /DWIN32 /D_WINDOWS /DNDEBUG /DNOMINMAX
if not exist %W%\v-old mkdir %W%\v-old
cl %FL% /c /MP2 /GS /fp:precise /openmp /D_WINDLL /I%S%\include /I%S%\src %S%\src\common\tensors\abstraction\tensor_math.cpp %S%\src\common\tensors\abstraction\tensor_abi.cpp %S%\src\vocabulary_actualizer.cpp /Fo%W%\v-old\
if errorlevel 1 exit /b 1
cd /d %W%\build-engine\nodus_tensor_core.dir\Release
(for %%F in (*.obj) do @if /i not %%F==tensor_math.obj if /i not %%F==tensor_abi.obj if /i not %%F==vocabulary_actualizer.obj echo %%F)>%W%\v-old\o.rsp
link /nologo /DLL /DEF:%W%\plain.def /OUT:%W%\v-old\nodus_tensor_core.dll /IMPLIB:%W%\v-old\nodus_tensor_core.lib @%W%\v-old\o.rsp %W%\v-old\tensor_math.obj %W%\v-old\tensor_abi.obj %W%\v-old\vocabulary_actualizer.obj C:\VulkanSDK\1.4.335.0\Lib\vulkan-1.lib user32.lib gdi32.lib advapi32.lib opengl32.lib
echo old core %errorlevel%
cd /d %W%
for %%P in (plain dump) do cl %FL% /I%S%\include %%P.cpp /Fov-old\%%P.obj /Fe%%P.exe /link v-old\nodus_tensor_core.lib
echo programs %errorlevel%
