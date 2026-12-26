@echo off
set TEMP=F:\scratch\modal-worker\tmp
set TMP=%TEMP%
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" -vcvars_ver=14.44 >nul
set S=F:\nogodsnomasters\nodus
set V=C:\dev\Powershell\studio-game\inputs\vcpkg\x64-windows
set L=F:\nogodsnomasters\studio-game\build-next\Release
cd /d F:\scratch\modal-worker
start /belownormal /b /wait cl /nologo /c /MP2 /std:c++20 /O2 /Ob2 /EHsc /GR /MD /openmp /W0 /bigobj /I%S% /I%S%\include /I%S%\module_library\source\tools /I%S%\src /external:W0 /external:I C:\VulkanSDK\1.4.335.0\include /external:I %V%\include /external:I C:\dev\Powershell\fftfree\build\_deps\eigen-src /external:I %V%\include\libpng16 /external:I %V%\include\harfbuzz /DWIN32 /D_WINDOWS /DNDEBUG /DNOMINMAX /DWIN32_LEAN_AND_MEAN /DNODUS_HAVE_VULKAN=1 /DNODUS_ENABLE_TORCH=0 /DNODUS_DEBUG_PLUGIN_DEPLOY=0 /DNODUS_DEBUG_MOUSE_LISTENER=0 /DNODUS_DEBUG_SERIALIZE=0 /DNODUS_REPO_ROOT=\"%S:\=/%\" %S%\tools\house_build\build_compute.cpp %S%\tools\house_build\build_cables.cpp || exit /b 1
echo compiled
