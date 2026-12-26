@call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
if not defined NODUS_SRC (echo set NODUS_SRC to a Nodus checkout and NODUS_WORK to a scratch folder & exit /b 1)
if not defined NODUS_WORK (echo set NODUS_WORK to a scratch folder & exit /b 1)
if not exist %NODUS_WORK%\tmp mkdir %NODUS_WORK%\tmp
set S=%NODUS_SRC%
set W=%NODUS_WORK%
set TMP=%W%\tmp
if not exist %W%\v-lock mkdir %W%\v-lock
cl /nologo /std:c++20 /O2 /Ob2 /EHsc /MD /DWIN32 /D_WINDOWS /DNDEBUG /DNOMINMAX /c /GS /fp:precise /openmp /D_WINDLL /I%S%\include /I%S%\src /I%S%\src\common\tensors\abstraction %W%\lock-src\in_memory_backend.cpp /Fo%W%\v-lock\
if errorlevel 1 exit /b 1
cd /d %W%\build-engine\nodus_tensor_core.dir\Release
(for %%F in (*.obj) do @if /i not %%F==in_memory_backend.obj echo %%F)>%W%\v-lock\o.rsp
link /nologo /DLL /DEF:%W%\plain.def /OUT:%W%\v-lock\nodus_tensor_core.dll /IMPLIB:%W%\v-lock\nodus_tensor_core.lib @%W%\v-lock\o.rsp %W%\v-lock\in_memory_backend.obj %W%\build-engine\Release\nodus_tensor_eigen.lib C:\VulkanSDK\1.4.335.0\Lib\vulkan-1.lib user32.lib gdi32.lib advapi32.lib opengl32.lib
echo lock core %errorlevel%
