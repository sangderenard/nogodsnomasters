# The chicken coop as a live feed on the graph page, from the coop map's newest save.   -Stop ends it   -Always runs it unwatched too
# It is a second host beside whatever plays the map: it takes a copy of play/coop-map.canvas and moves the copy's own device ports
# (18940..18947) up by 40, so both can run. It serves its graph page on this machine (http://127.0.0.1:47664/graph) and dials Meowdoku's
# Nodus, which shows it as the feed "Chicken coop" (turing/examples/meowdoku/deploy/instances.json, link coop, port 47665).
# The hens, the service cabinet and the renderer rest until somebody has this feed on a page; the camera is then told of a
# 640x360 display. A player at the head counts as somebody.
param([switch]$Stop, [switch]$Always, [string]$Display = '640x360')
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..").Path
$play = "$root\studio-game\artifacts\chicken-coop\map"; $here = "$root\studio-game\artifacts\coop-feed"
$key = "$root\srv\state\secrets\nodus-links\coop.key"; $pidFile = "$here\running.pid"; $canvas = "$here\coop-map.canvas"
New-Item -ItemType Directory -Force $here | Out-Null
if (Test-Path $pidFile) {
    $was = Get-Process -Id (Get-Content $pidFile) -ErrorAction SilentlyContinue
    if ($was -and $was.ProcessName -like 'frontend_shell*') { $was | Stop-Process -Force; $was.WaitForExit(10000) | Out-Null }
    Remove-Item $pidFile
}
if ($Stop) { 'stopped'; return }
if (-not (Test-Path $key)) { throw "no key at $key" }

$bytes = [IO.File]::ReadAllBytes("$play\coop-map.canvas"); $name = 'tcp_byte_stream'; $moved = 0
$text = [Text.Encoding]::Latin1.GetString($bytes)
for ($at = $text.IndexOf("TCB1", [StringComparison]::Ordinal); $at -ge 0; $at = $text.IndexOf("TCB1", $at + 4, [StringComparison]::Ordinal)) {
    $n = $text.IndexOf($name, $at, [Math]::Min(40, $text.Length - $at), [StringComparison]::Ordinal)
    if ($n -lt 0) { continue }
    $p = $n + $name.Length; $port = [BitConverter]::ToUInt32($bytes, $p)
    if ($port -ge 18940 -and $port -le 18947) { [BitConverter]::GetBytes([uint32]($port + 40)).CopyTo($bytes, $p); ++$moved }
}
[IO.File]::WriteAllBytes($canvas, $bytes)
if (Test-Path "$play\coop-map.canvas.modules") { Copy-Item "$play\coop-map.canvas.modules" "$here\" -Recurse -Force }

$env:PYTHONPATH = "$root\engine_toy;$root\turing;$root\pcb"      # the hens' controller is a Python row
# the host is the one Meowdoku's own Nodus runs, so the graph page and what it shows are always the same version; that instance's
# --fuse-itself names the checkout an administrator's "fusing on" uses here too
$page = (Get-Content "$root\turing\examples\meowdoku\deploy\instances.json" -Raw | ConvertFrom-Json).instances | Where-Object name -eq 'nodus-messenger'
$hostExe = $page.nodus.tool; $fuse = $page.args[[array]::IndexOf($page.args, '--fuse-itself') + 1]
if (-not (Test-Path $hostExe) -or $page.args -notcontains '--fuse-itself' -or -not (Test-Path $fuse)) { throw "instances.json names no host or no fusing checkout for nodus-messenger" }
$arguments = @('--canvas', $canvas, '--offscreen', '--rate', 60, '--serve-graph', 47664,
               '--keep-link', "coop:ws:127.0.0.1:47665:coop:$($key.Replace('\','/'))", '--share-control', 'coop', '--share-samples', 'coop',
               '--may-fuse', $fuse)
if (-not $Always) {
    foreach ($t in 'Chicken coop', 'Coop service rack', 'Service cabinet', 'Service cabinet/Render rack', 'Native head display', 'Native head display packet') { $arguments += '--rest-unwatched', "`"$t`"" }
    $arguments += '--watched-by', '"Native head input"', '--watched-display', "`"@Service cabinet/Player Camera.*:display=$Display`""
}
$p = Start-Process $hostExe -ArgumentList $arguments -WindowStyle Hidden -PassThru -WorkingDirectory $here `
     -RedirectStandardOutput "$here\out.log" -RedirectStandardError "$here\err.log"
[IO.File]::WriteAllText($pidFile, [string]$p.Id)
"running as $($p.Id), $moved device ports moved: http://127.0.0.1:47664/graph"
