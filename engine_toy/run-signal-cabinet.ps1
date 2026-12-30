# The signal cabinet's bench (lab oscilloscope, two tone generators) on Nodus, as a live feed on the graph page.
#   -Build  write the origin, the compiled bench and the phosphor's shader again (Turing; minutes)   -Lay  lay the canvas again
#   -Stop   end it                                                                -Always  run whether anybody looks or not
# It serves its graph page on this machine (http://127.0.0.1:47668/graph) and dials Meowdoku's Nodus, which shows it as the feed
# "Oscilloscope" (turing/examples/meowdoku/deploy/instances.json, link scope, port 47669). With Real data on, the cable from
# "scope screen" is the tube's face: its phosphor, drawn by the row phosphor_screen. The bench rests until somebody looks.
param([switch]$Build, [switch]$Lay, [switch]$Stop, [switch]$Always, [double]$Rate = 1000)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..").Path
$bin = "$root\studio-game\build-next\Release"; $here = "$root\studio-game\artifacts\signal-cabinet"
$canvas = "$here\signal-cabinet.canvas"; $key = "$root\srv\state\secrets\nodus-links\scope.key"; $pidFile = "$here\running.pid"
New-Item -ItemType Directory -Force $here | Out-Null
if (Test-Path $pidFile) {
    $was = Get-Process -Id (Get-Content $pidFile) -ErrorAction SilentlyContinue
    if ($was -and $was.ProcessName -like 'frontend_shell*') { $was | Stop-Process -Force; $was.WaitForExit(10000) | Out-Null }
    Remove-Item $pidFile
}
if ($Stop) { 'stopped'; return }
if ($Build -or -not (Test-Path "$here\scene.txt")) {
    python -B "$PSScriptRoot\signal_cabinet.py" $here
    if ($LASTEXITCODE) { throw 'the bench was not built' }
    $Lay = $true
}
if ($Lay -or -not (Test-Path $canvas)) {
    & "$bin\nodus_house_build.exe" "$here\scene.txt" $here "$root\nodus\module_library" $canvas --bench *> "$here\lay.log"
    if ($LASTEXITCODE) { Get-Content "$here\lay.log" -Tail 5; throw 'the canvas was not laid' }
}
if (-not (Test-Path $key)) {
    $bytes = [byte[]]::new(32); [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes); [IO.File]::WriteAllBytes($key, $bytes)
}
# the host is the one Meowdoku's own Nodus runs, so the graph page and what it shows are always the same version; that instance's
# --fuse-itself names the checkout an administrator's "fusing on" uses here too
$page = (Get-Content "$root\turing\examples\meowdoku\deploy\instances.json" -Raw | ConvertFrom-Json).instances | Where-Object name -eq 'nodus-messenger'
$hostExe = $page.nodus.tool; $fuse = $page.args[[array]::IndexOf($page.args, '--fuse-itself') + 1]
if (-not (Test-Path $hostExe) -or $page.args -notcontains '--fuse-itself' -or -not (Test-Path $fuse)) { throw "instances.json names no host or no fusing checkout for nodus-messenger" }
$arguments = @('--canvas', $canvas, '--offscreen', '--rate', $Rate, '--serve-graph', 47668,
               '--keep-link', "scope:ws:127.0.0.1:47669:scope:$($key.Replace('\','/'))", '--share-control', 'scope', '--share-samples', 'scope',
               '--may-fuse', $fuse)
if (-not $Always) { $arguments += '--rest-unwatched', '"Signal cabinet"' }
$p = Start-Process $hostExe -ArgumentList $arguments -WindowStyle Hidden -PassThru -WorkingDirectory $here `
     -RedirectStandardOutput "$here\out.log" -RedirectStandardError "$here\err.log"
[IO.File]::WriteAllText($pidFile, [string]$p.Id)
"running as $($p.Id): http://127.0.0.1:47668/graph"
