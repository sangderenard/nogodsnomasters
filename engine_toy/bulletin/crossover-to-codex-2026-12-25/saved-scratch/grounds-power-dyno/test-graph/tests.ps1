# pwsh -Command "& <this file> -Nodus <checkout> -Work <folder> -Names hotbar_test,inventory_pickup_test"
param([string[]]$Names,[Parameter(Mandatory)][string]$Nodus,[Parameter(Mandatory)][string]$Work)
$vs='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat'
$Repo=(Resolve-Path $Nodus).Path; $T="$Repo\module_library\source\tools"; $H="$T\house"
$O="$Work\tests"; New-Item -ItemType Directory -Force $O | Out-Null
$L='F:\nogodsnomasters\studio-game\build-next\Release'
$extra=@{hotbar_test="$H\inventory.cpp $H\game_io_rows.cpp"; inventory_pickup_test="$H\inventory.cpp $H\inventory_poses.cpp"; work_view_test=''; rear_rocker_rows_test=''; carried_view_test=''; pond_ground_dig_test="$H\pond_ground.cpp $H\wall_press.cpp";
 house_use_test="$H\game_io_rows.cpp $H\walk_world.cpp $H\house_map.cpp $H\avatar_projector.cpp"}
foreach($t0 in $Names){
 New-Item -ItemType Directory -Force "$O\$t0" | Out-Null
 Set-Content "$O\$t0.bat" "@echo off`r`ncall `"$vs`" >nul 2>nul`r`ncl /nologo /std:c++20 /O2 /EHsc /GR /W3 /MD /MP4 /bigobj /DNOMINMAX /DSTUDIO_MACHINE_ROW /Fo$O\$t0\ /Fe$O\$t0.exe /I$Repo /I$Repo\include /I$T /I$H /I$Repo\src /IF:\nogodsnomasters\fftfree\build\_deps\eigen-src $Repo\tests\$t0.cpp $($extra[$t0]) /link $L\nodus_tensor_core.lib ws2_32.lib || exit /b 1`r`n" -Encoding ascii
 cmd /c "$O\$t0.bat" > "$O\$t0.log" 2>&1; $b=$LASTEXITCODE
 if($b){ "$t0 BUILD FAILED"; Select-String -Path "$O\$t0.log" -Pattern 'error' | Select-Object -First 8 | % Line; continue }
 $env:PATH="$L;$env:PATH"; & "$O\$t0.exe" 2>&1 | Select-Object -Last 12; "$t0 exit $LASTEXITCODE"
}
