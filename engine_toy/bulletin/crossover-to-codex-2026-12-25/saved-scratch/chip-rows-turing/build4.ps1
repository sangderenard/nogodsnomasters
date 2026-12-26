# python_row_tool_test against the scratch build of the Python row library
$ErrorActionPreference='Stop'
$n='F:/scratch/n1'; $o='F:/scratch/python-rows/obj'; $r='C:/dev/Powershell/studio-game/build-next/Release'; $py='C:/Users/alber/AppData/Local/Programs/Python/Python311'
$vc='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat'
cmd /c "`"$vc`" >nul && set" | ForEach-Object { if ($_ -match '^([^=]+)=(.*)$') { Set-Item "env:$($matches[1])" $matches[2] } }
& cl /nologo /c /std:c++20 /O2 /MD /EHsc /bigobj /UNDEBUG /DNOMINMAX "/I$n" "/I$n/include" "/I$n/src" "/FoF:/scratch/python-rows/obj2/" "$n/tests/python_row_tool_test.cpp"; if($LASTEXITCODE){exit 1}
& link /nologo "/OUT:F:/scratch/python-rows/bin/python_row_tool_test.exe" "F:/scratch/python-rows/obj2/python_row_tool_test.obj" "$o/nodus_python_row.lib" "$r/nodus_tensor_core.lib" "/LIBPATH:$py/libs"; if($LASTEXITCODE){exit 1}
