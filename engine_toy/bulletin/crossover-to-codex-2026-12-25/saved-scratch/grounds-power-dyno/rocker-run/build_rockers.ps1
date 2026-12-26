$vs='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat'
$N='F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__house-next-lay'
$O='F:\scratch\hl\press'; $L='F:\nogodsnomasters\studio-game\build-next\Release'; $V='F:\nogodsnomasters\studio-game\inputs\vcpkg\x64-windows'
$R=$N -replace '\\','/'
$src=@("$O\rockers.cpp","$O\objects_x.cpp","$O\offices_x.cpp","$O\cables_x.cpp","$O\compute_x.cpp","$O\timing_x.cpp","$O\outdoors_x.cpp","$O\walk_x.cpp","$N\module_library\source\tools\house\pond_ground.cpp","$N\src\headless\machine_table.cpp","$N\module_library\source\tools\house\walk_world.cpp")
foreach($b in 'fabricators','machines','power','records'){ $src+="$N\tools\house_build\build_$b.cpp" }
$inc="/I$N /I$N\include /I$N\module_library\source\tools /I$N\src /I$N\tools\house_build /IC:\VulkanSDK\1.4.335.0\include /I$V\include /IF:\nogodsnomasters\fftfree\build\_deps\eigen-src /I$V\include\libpng16 /I$V\include\harfbuzz"
$def="/DSTUDIO_MACHINE_ROW /DWIN32 /D_WINDOWS /DNDEBUG /DNODUS_REPO_ROOT=\`"$R\`" /DNOMINMAX /DNODUS_HAVE_VULKAN=1 /DNODUS_ENABLE_TORCH=0 /DNODUS_DEBUG_PLUGIN_DEPLOY=0 /DNODUS_DEBUG_MOUSE_LISTENER=0 /DNODUS_DEBUG_SERIALIZE=0"
$libs="$L\nodus_headless.lib $L\canvas_tables_static.lib ws2_32.lib bcrypt.lib winhttp.lib crypt32.lib $L\nodus_runtime.lib $V\lib\libpng16.lib $V\lib\zlib.lib $V\lib\harfbuzz.lib $V\lib\freetype.lib $L\nodus_python_row.lib $L\nodus_tensor_core.lib C:\VulkanSDK\1.4.335.0\Lib\vulkan-1.lib kernel32.lib user32.lib gdi32.lib shell32.lib ole32.lib oleaut32.lib uuid.lib advapi32.lib"
Set-Content "$O\rargs.rsp" ("/nologo /std:c++20 /Od /EHsc /GR /W0 /MD /MP4 /bigobj /Fo$O\ /Fe$O\rockers.exe $def $inc " + ($src -join ' ') + " `"$N\tools\house_build\house_build.cpp`"") -Encoding ascii
Set-Content "$O\rb.bat" "@echo off`r`ncall `"$vs`" >nul 2>nul`r`nset TMP=$O`r`nset TEMP=$O`r`ncl /nologo /c /std:c++20 /Od /EHsc /GR /W0 /MD /bigobj /Dmain=house_build_main /Fo$O\house_build_lib.obj $def $inc $N\tools\house_build\house_build.cpp || exit /b 1`r`ncl /nologo /std:c++20 /Od /EHsc /GR /W0 /MD /MP4 /bigobj /Fo$O\ /Fe$O\rockers.exe $def $inc $($src -join ' ') $O\house_build_lib.obj /link $libs || exit /b 1`r`n" -Encoding ascii
cmd /c "$O\rb.bat"; "build exit $LASTEXITCODE"
