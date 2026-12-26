param([string[]]$Target)
$env:TMP = $env:TEMP = 'F:\scratch\nodus-eigen\tmp'
cmake --build F:/scratch/nodus-eigen/build-engine --config Release --target ($Target -split ",") -- /m:4 /p:CL_MPCount=1 /v:m /nologo
exit $LASTEXITCODE
