@echo off
set TEMP=F:\scratch\modal-worker\tmp
set TMP=%TEMP%
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" -vcvars_ver=14.44 >nul
set S=F:\nogodsnomasters\nodus
set V=C:\dev\Powershell\studio-game\inputs\vcpkg\x64-windows
set L=F:\nogodsnomasters\studio-game\build-next\Release
cd /d F:\scratch\modal-worker
start /belownormal /b /wait cl /nologo /c /MP2 /std:c++20 /O2 /Ob2 /EHsc /GR /MD /openmp /W0 /bigobj /I%S% /I%S%\tests /I%S%\include /I%S%\module_library\source\tools /I%S%\src /external:W0 /external:I C:\VulkanSDK\1.4.335.0\include /external:I %V%\include /external:I C:\dev\Powershell\fftfree\build\_deps\eigen-src /external:I %V%\include\libpng16 /external:I %V%\include\harfbuzz /DWIN32 /D_WINDOWS /DNDEBUG /DNOMINMAX /DWIN32_LEAN_AND_MEAN /DNODUS_HAVE_VULKAN=1 /DNODUS_ENABLE_TORCH=0 /DNODUS_DEBUG_PLUGIN_DEPLOY=0 /DNODUS_DEBUG_MOUSE_LISTENER=0 /DNODUS_DEBUG_SERIALIZE=0 %S%\tests\path_work_test.cpp %S%\tests\pather_test.cpp %S%\module_library\source\tools\house\walk_world.cpp || exit /b 1
link /nologo /machine:x64 /out:path_work_test.exe /implib:path_work_test.lib path_work_test.obj %L%\nodus_headless.lib %L%\canvas_tables_static.lib ws2_32.lib bcrypt.lib winhttp.lib crypt32.lib %L%\nodus_runtime.lib %V%\lib\libpng16.lib %V%\lib\zlib.lib %V%\lib\harfbuzz.lib %V%\lib\freetype.lib %L%\nodus_python_row.lib %L%\nodus_tensor_core.lib C:\VulkanSDK\1.4.335.0\Lib\vulkan-1.lib kernel32.lib user32.lib gdi32.lib winspool.lib shell32.lib ole32.lib oleaut32.lib uuid.lib comdlg32.lib advapi32.lib || exit /b 1
link /nologo /machine:x64 /out:pather_test.exe /implib:pather_test.lib pather_test.obj walk_world.obj %L%\nodus_headless.lib %L%\canvas_tables_static.lib ws2_32.lib bcrypt.lib winhttp.lib crypt32.lib %L%\nodus_runtime.lib %V%\lib\libpng16.lib %V%\lib\zlib.lib %V%\lib\harfbuzz.lib %V%\lib\freetype.lib %L%\nodus_python_row.lib %L%\nodus_tensor_core.lib C:\VulkanSDK\1.4.335.0\Lib\vulkan-1.lib kernel32.lib user32.lib gdi32.lib winspool.lib shell32.lib ole32.lib oleaut32.lib uuid.lib comdlg32.lib advapi32.lib || exit /b 1
echo built
