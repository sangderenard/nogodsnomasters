# Only the changed sources, linked against the finished libraries of studio-game/build-next (read only). All output is scratch.
$ErrorActionPreference='Stop'
$n='F:/nogodsnomasters/srv/state/content/checkouts/17/nodus/claude__python-row-order'; $o='F:/scratch/python-rows/obj'; $r='C:/dev/Powershell/studio-game/build-next/Release'
$vc='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat'
cmd /c "`"$vc`" >nul && set" | ForEach-Object { if ($_ -match '^([^=]+)=(.*)$') { Set-Item "env:$($matches[1])" $matches[2] } }
$inc=@("/I$n","/I$n/include","/I$n/src","/external:IC:/VulkanSDK/1.4.335.0/include","/external:IC:/dev/Powershell/studio-game/inputs/vcpkg/x64-windows/include","/external:IC:/dev/Powershell/fftfree/build/_deps/eigen-src")
$def=@('/DWIN32','/D_WINDOWS','/DNDEBUG','/DNOMINMAX','/DNODUS_HAVE_VULKAN=1','/DNODUS_ENABLE_TORCH=0','/DNODUS_DEBUG_PLUGIN_DEPLOY=0','/DNODUS_DEBUG_MOUSE_LISTENER=0','/DNODUS_DEBUG_SERIALIZE=0','/DCANVAS_TABLES_STATIC','/FIF:/scratch/python-rows/defs_short.h')
$libs="$r/nodus_headless.lib","$r/canvas_tables_static.lib","$r/nodus_runtime.lib","$r/nodus_python_row.lib","$r/nodus_tensor_core.lib",'C:/VulkanSDK/1.4.335.0/Lib/vulkan-1.lib'
$v='C:/dev/Powershell/studio-game/inputs/vcpkg/x64-windows/lib'
foreach($x in 'turing_product_adopter_test'){
 & cl /nologo /c /std:c++20 /O2 /MD /EHsc /bigobj @def @inc '/FIF:/scratch/python-rows/testdefs.h' "/FoF:/scratch/python-rows/obj2/" "$n/tests/$x.cpp"; if($LASTEXITCODE){exit 1}
 & link /nologo "/OUT:F:/scratch/python-rows/bin/$x.exe" "F:/scratch/python-rows/obj2/$x.obj" "$o/artifact_importer.obj" "$o/python_row_workflow.obj" "$o/python_row_results.obj" "$o/turing_product_adopter.obj" @libs "$v/libpng16.lib" "$v/zlib.lib" "$v/harfbuzz.lib" "$v/freetype.lib" ws2_32.lib bcrypt.lib winhttp.lib crypt32.lib kernel32.lib user32.lib gdi32.lib winspool.lib shell32.lib ole32.lib oleaut32.lib uuid.lib comdlg32.lib advapi32.lib
 if($LASTEXITCODE){exit 1}
}
