param([Parameter(Mandatory)][string]$Work, [string[]]$Target)
$env:TMP = $env:TEMP = "$Work/tmp"
cmake --build "$Work/build-engine" --config Release --target ($Target -split ",") -- /m:4 /p:CL_MPCount=1 /v:m /nologo
exit $LASTEXITCODE
