# Builds one of the test graph programs from any Nodus checkout, in a work folder of your own. Changes nothing in the checkout.
#   pwsh -File build.ps1 -Program rockers -Nodus <checkout> -Work <folder>
# Programs: keys (hotbar, keys, carried page), visit (a browser player), rockers (rear switches).
param([Parameter(Mandatory)][ValidateSet('keys','visit','rockers')][string]$Program,[Parameter(Mandatory)][string]$Nodus,[Parameter(Mandatory)][string]$Work,[int]$Compiles=2)
$ErrorActionPreference='Stop'
$vs='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat'
$N=(Resolve-Path $Nodus).Path; $root='F:\nogodsnomasters'; $L="$root\studio-game\build-next\Release"; $V="$root\studio-game\inputs\vcpkg\x64-windows"
New-Item -ItemType Directory -Force "$Work\press","$Work\lib" | Out-Null; $O=(Resolve-Path "$Work\press").Path; $W=(Resolve-Path $Work).Path -replace '\\','/'
Get-ChildItem $PSScriptRoot -Filter *.cpp | ForEach-Object { [IO.File]::WriteAllText("$O\$($_.Name)", [IO.File]::ReadAllText($_.FullName).Replace('@WORK@',$W)) }
# The builder's own file with its TCP ports moved from 188xx to 198xx, so that a running house is never met.
[IO.File]::WriteAllText("$O\offices_copy.inc", ([IO.File]::ReadAllText("$N\tools\house_build\build_offices.cpp") -replace '1881(\d)','1981$1' -replace '1883(\d)','1983$1'))
$own=@{keys='objects_x','offices_x','cables_x','timing_x','outdoors_x','walk_x'; visit='objects_x','offices_x','cables_x','timing_x','outdoors_x','walk_x'; rockers='objects_x','offices_x','cables_x','compute_x','timing_x','outdoors_x','walk_x'}[$Program]
$src=@("$O\$Program.cpp")+($own|ForEach-Object{"$O\$_.cpp"})
# Every builder file that is not wrapped by one of ours goes in as it is.
foreach($b in 'cables','compute','fabricators','machines','offices','power','records'){ if($own -notcontains "${b}_x"){ $src+="$N\tools\house_build\build_$b.cpp" } }
$src+="$N\module_library\source\tools\house\pond_ground.cpp","$N\src\headless\machine_table.cpp","$N\module_library\source\tools\house\walk_world.cpp"
$inc="/I$N /I$N\include /I$N\module_library\source\tools /I$N\src /I$N\tools\house_build /IC:\VulkanSDK\1.4.335.0\include /I$V\include /I$root\fftfree\build\_deps\eigen-src /I$V\include\libpng16 /I$V\include\harfbuzz"
$def="/DSTUDIO_MACHINE_ROW /DWIN32 /D_WINDOWS /DNDEBUG /DNODUS_REPO_ROOT=\`"$($N -replace '\\','/')\`" /DNOMINMAX /DNODUS_HAVE_VULKAN=1 /DNODUS_ENABLE_TORCH=0 /DNODUS_DEBUG_PLUGIN_DEPLOY=0 /DNODUS_DEBUG_MOUSE_LISTENER=0 /DNODUS_DEBUG_SERIALIZE=0"
$libs="$L\nodus_headless.lib $L\canvas_tables_static.lib ws2_32.lib bcrypt.lib winhttp.lib crypt32.lib $L\nodus_runtime.lib $V\lib\libpng16.lib $V\lib\zlib.lib $V\lib\harfbuzz.lib $V\lib\freetype.lib $L\nodus_python_row.lib $L\nodus_tensor_core.lib C:\VulkanSDK\1.4.335.0\Lib\vulkan-1.lib kernel32.lib user32.lib gdi32.lib shell32.lib ole32.lib oleaut32.lib uuid.lib advapi32.lib"
$cl="cl /nologo /std:c++20 /Od /EHsc /GR /W0 /MD /bigobj /Fd$O\"
Set-Content "$O\$Program.bat" "@echo off`r`ncall `"$vs`" >nul 2>nul`r`nset TMP=$O`r`nset TEMP=$O`r`n$cl /c /Dmain=house_build_main /Fo$O\house_build_lib.obj $def $inc $N\tools\house_build\house_build.cpp || exit /b 1`r`n$cl /MP$Compiles /Fo$O\ /Fe$O\$Program.exe $def $inc $($src -join ' ') $O\house_build_lib.obj /link $libs || exit /b 1`r`n" -Encoding ascii
cmd /c "$O\$Program.bat" > "$O\$Program-build.log" 2>&1; $code=$LASTEXITCODE
if($code){ Select-String -Path "$O\$Program-build.log" -Pattern 'error' | Select-Object -First 10 | ForEach-Object Line }
"build exit $code"; exit $code
