# Only the changed sources, linked against the finished libraries of studio-game/build-next (read only). All output is scratch.
$ErrorActionPreference='Stop'
$n='F:/nogodsnomasters/srv/state/content/checkouts/17/nodus/claude__python-row-order'; $o='F:/scratch/python-rows/obj'; $r='C:/dev/Powershell/studio-game/build-next/Release'
$vc='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat'
cmd /c "`"$vc`" >nul && set" | ForEach-Object { if ($_ -match '^([^=]+)=(.*)$') { Set-Item "env:$($matches[1])" $matches[2] } }
$inc=@("/I$n","/I$n/include","/I$n/src","/external:IC:/VulkanSDK/1.4.335.0/include","/external:IC:/dev/Powershell/studio-game/inputs/vcpkg/x64-windows/include","/external:IC:/dev/Powershell/fftfree/build/_deps/eigen-src")
$def=@('/DWIN32','/D_WINDOWS','/DNDEBUG','/DNOMINMAX','/DNODUS_HAVE_VULKAN=1','/DNODUS_ENABLE_TORCH=0','/DNODUS_DEBUG_PLUGIN_DEPLOY=0','/DNODUS_DEBUG_MOUSE_LISTENER=0','/DNODUS_DEBUG_SERIALIZE=0','/DCANVAS_TABLES_STATIC','/FIF:/scratch/python-rows/defs.h')
$src=@("$n/src/artifact_importer.cpp","$n/src/python_row_workflow.cpp","$n/src/python_row_results.cpp","$n/src/turing_product_adopter.cpp","$n/tools/row_build/row_build.cpp","$n/tools/row_build/python_row.cpp")
& cl /nologo /c /std:c++20 /O2 /MD /EHsc /bigobj /MP /external:W0 @def @inc "/Fo$o/" @src; if($LASTEXITCODE){exit 1}
$py='C:/Users/alber/AppData/Local/Programs/Python/Python311'
& cl /nologo /LD /std:c++20 /O2 /MD /EHsc /bigobj @def @inc /DNODUS_PYTHON_ROW_BUILD /Dnodus_python_row_EXPORTS "/I$py/include" "/Fo$o/" "$n/src/python_row_tool.cpp" /link "/OUT:F:/scratch/python-rows/bin/nodus_python_row.dll" "/IMPLIB:$o/nodus_python_row.lib" "/LIBPATH:$py/libs" "$r/nodus_tensor_core.lib"; if($LASTEXITCODE){exit 1}
$libs="$r/nodus_headless.lib","$r/canvas_tables_static.lib","$r/nodus_runtime.lib","$r/nodus_python_row.lib","$r/nodus_tensor_core.lib",'C:/VulkanSDK/1.4.335.0/Lib/vulkan-1.lib'
$v='C:/dev/Powershell/studio-game/inputs/vcpkg/x64-windows/lib'
& link /nologo "/OUT:F:/scratch/python-rows/bin/nodus_row_build.exe" ($src | % { "$o/" + [IO.Path]::GetFileNameWithoutExtension($_) + '.obj' }) @libs "$v/libpng16.lib" "$v/zlib.lib" "$v/harfbuzz.lib" "$v/freetype.lib" ws2_32.lib bcrypt.lib winhttp.lib crypt32.lib kernel32.lib user32.lib gdi32.lib winspool.lib shell32.lib ole32.lib oleaut32.lib uuid.lib comdlg32.lib advapi32.lib
if($LASTEXITCODE){exit 1}
foreach($x in 'python_row_workflow_test','turing_product_adopter_test'){
 & cl /nologo /c /std:c++20 /O2 /MD /EHsc /bigobj @def @inc '/FIF:/scratch/python-rows/testdefs.h' "/Fo$o/" "$n/tests/$x.cpp"; if($LASTEXITCODE){exit 1}
 & link /nologo "/OUT:F:/scratch/python-rows/bin/$x.exe" "$o/$x.obj" "$o/artifact_importer.obj" "$o/python_row_workflow.obj" "$o/python_row_results.obj" "$o/turing_product_adopter.obj" @libs "$v/libpng16.lib" "$v/zlib.lib" "$v/harfbuzz.lib" "$v/freetype.lib" ws2_32.lib bcrypt.lib winhttp.lib crypt32.lib kernel32.lib user32.lib gdi32.lib winspool.lib shell32.lib ole32.lib oleaut32.lib uuid.lib comdlg32.lib advapi32.lib
 if($LASTEXITCODE){exit 1}
}
