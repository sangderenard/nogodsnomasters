#requires -RunAsAdministrator
<#
Moves the project from C:\dev\Powershell to F:\nogodsnomasters by leaving a link at the old path.
Nothing is reconfigured: every script, task, saved house, build tree and Git link keeps naming
C:\dev\Powershell, and Windows sends it to F:.

Run from an elevated PowerShell that is NOT standing inside C:\dev\Powershell:

    Set-Location C:\
    & 'F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\switch-to-new-drive.ps1'

Windows refuses to rename a folder while any program stands in it or runs from it. On 2026-12-24 that was:
every open Claude session's own program (each stands in C:\dev\Powershell even when idle), each session's
SpeakToMe connector, the round table and the agent tasks. -CloseEverything closes all of them. The Claude app
itself stays open; a closed session starts again when it is next sent a message, with its history.

Before running: no photo job in flight, the game window closed, and nothing you would mind being cut off.

  (no switch)   stop the services, copy what changed, rename the old folder aside, make the link,
                start the services, check.  If anything still stands in the folder it is listed, the
                services are started again and nothing is changed.
  -CloseEverything   the same, but closes whatever still stands in or runs from the folder first, and again
                right before the rename.
  -CloseApp     also close the Claude and ChatGPT (Codex) desktop apps when they hold the folder open, which
                both did on 2026-12-24, and reopen them afterwards on the logged-on desktop. Remote Control
                drops while Claude is closed, and anything Codex is running is cut off.
  -FixPermissions    check every file's permissions on F: again during the copy (done once already).

Do not send any Claude session a message while this runs: a session that gets one starts again inside the folder.
  -Undo         remove the link and put the old folder back.
  -DeleteOld    after you are satisfied: delete the old folder on C: (about 193 GB). Not reversible.
#>
param([switch]$Undo, [switch]$DeleteOld, [switch]$CloseEverything, [switch]$CloseApp, [switch]$FixPermissions)

$old   = 'C:\dev\Powershell'
$new   = 'F:\nogodsnomasters'
$aside = 'C:\dev\Powershell-old-20261224'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
Set-Location C:\; [Environment]::CurrentDirectory = 'C:\'

function Test-Link($p) { (Test-Path $p) -and ((Get-Item $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) }
function Get-FromOldPath {
    # Everything that keeps the folder in use: runs from it, stands in it, has a library loaded from it, or holds a
    # file or folder in it open (who-holds.ps1, beside this script). Rows: Id, Name, As, Why.
    @(& "$PSScriptRoot\who-holds.ps1" -Path $old -Quiet)
}
# Desktop apps that watch the folder without running from it (found 2026-12-24): the Claude app holds .git open,
# the ChatGPT (Codex) app holds the folder itself. They are closed whole and reopened afterwards.
$apps = @{ 'Claude_' = 'Claude_pzs8sxrjxfjjc!Claude'; 'OpenAI.Codex_' = 'OpenAI.Codex_2p2nqsd0c76g0!App' }
$script:reopen = @{}
function Close-App([string]$exe) {
    foreach ($k in $apps.Keys) {
        if ($exe -like "*\WindowsApps\$k*") {
            Get-CimInstance Win32_Process | Where-Object { "$($_.ExecutablePath)" -like "*\WindowsApps\$k*" } |
                ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
            $script:reopen[$k] = $apps[$k]; return $true
        }
    }
    return $false
}
$never = 'System', 'Registry', 'svchost.exe', 'csrss.exe', 'lsass.exe', 'services.exe', 'wininit.exe', 'winlogon.exe', 'smss.exe',
         'MsMpEng.exe', 'SearchIndexer.exe', 'SearchProtocolHost.exe', 'explorer.exe', 'sshd.exe', 'dwm.exe', 'MemCompression'
function Close-Standing([string]$what) {
    # True when nothing keeps the folder in use. Closes what does only under -CloseEverything; a desktop app only
    # under -CloseApp as well.
    foreach ($round in 1..3) {
        $left = @(Get-FromOldPath); if (-not $left) { return $true }
        if ($round -eq 1) {      # Write-Host: these lines must not become part of the function's answer
            Write-Host "${what}: $($left.Count)"
            $left | Group-Object Name | ForEach-Object { Write-Host ('  {0} x{1}  ({2})' -f $_.Name, $_.Count, "$($_.Group[0].Why)".Substring(0, [Math]::Min(90, "$($_.Group[0].Why)".Length))) }
        }
        if (-not $CloseEverything) { return $false }
        foreach ($p in $left) {
            # Never force-close Windows' own programs or this SSH connection: they are reported instead.
            if ($never -contains $p.Name -or $p.As -in 'SYSTEM', 'LOCAL SERVICE', 'NETWORK SERVICE') { continue }
            $exe = "$((Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)" -ErrorAction SilentlyContinue).ExecutablePath)"
            if ($exe -like '*\WindowsApps\*') { if ($CloseApp -and (Close-App $exe)) { continue }; if (-not $CloseApp) { continue } }
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        }
        Start-Sleep 2
    }
    return (-not @(Get-FromOldPath))
}
function Start-Apps {
    # Reopen closed apps on the desktop of whoever is logged on at the screen (an SSH shell cannot show a window).
    if (-not $script:reopen.Count) { return }
    $who = (Get-CimInstance Win32_ComputerSystem).UserName
    if (-not $who) { 'Nobody is logged on at the screen; open Claude and ChatGPT yourself.'; return }
    foreach ($id in $script:reopen.Values) {
        $act = New-ScheduledTaskAction -Execute 'explorer.exe' -Argument "shell:AppsFolder\$id"
        $as  = New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName 'Reopen app once' -Action $act -Principal $as -Force | Out-Null
        Start-ScheduledTask -TaskName 'Reopen app once'; Start-Sleep 6
        Unregister-ScheduledTask -TaskName 'Reopen app once' -Confirm:$false
        "Reopened on the desktop: $id"
    }
}
function Start-Stack($tasks) {
    foreach ($t in $tasks) { Enable-ScheduledTask -TaskName $t.TaskName -TaskPath $t.TaskPath | Out-Null }
    Start-Service Apache2.4
    'Apache started; the tasks that were enabled are enabled again.'
}

if ($DeleteOld) {
    if (-not (Test-Link $old))  { throw "$old is not a link. Nothing deleted." }
    if (-not (Test-Path $aside)) { throw "$aside does not exist. Nothing to delete." }
    if (Test-Link $aside)        { throw "$aside is itself a link. Nothing deleted." }
    if (-not (Test-Path "$old\nodus\.git")) { throw "The link does not reach the project. Nothing deleted." }
    "Deleting $aside ..."
    cmd /c rd /s /q "$aside"
    if (Test-Path $aside) { 'Some of it could not be deleted; see what is left:'; Get-ChildItem $aside -Force | Select-Object -First 20 }
    else { 'Deleted.' }
    Get-Volume C | ForEach-Object { 'C: free {0:n1} GB' -f ($_.SizeRemaining / 1GB) }
    return
}

if ($Undo) {
    if (-not (Test-Link $old))   { throw "$old is not a link. Nothing to undo." }
    if (-not (Test-Path $aside)) { throw "$aside is gone; the old folder cannot be put back." }
    Stop-Service Apache2.4 -Force
    [IO.Directory]::Delete($old, $false)      # removes the link only, never what it points at
    Rename-Item $aside $old
    Start-Service Apache2.4
    "Back on C:. Anything written through the link since the switch is on F: only."
    return
}

if (Test-Link $old)          { throw "$old is already a link. Nothing to do." }
if (-not (Test-Path $new))   { throw "$new does not exist." }
if (Test-Path $aside)        { throw "$aside already exists." }

# 1. Stop what runs from the old path.
$tasks = @(Get-ScheduledTask -TaskName 'SpeakToMe*' | Where-Object { $_.State -ne 'Disabled' })
foreach ($t in $tasks) { Stop-ScheduledTask -TaskName $t.TaskName -TaskPath $t.TaskPath -ErrorAction SilentlyContinue
                         Disable-ScheduledTask -TaskName $t.TaskName -TaskPath $t.TaskPath | Out-Null }
Stop-Service Apache2.4 -Force
Start-Sleep 8
if (-not (Close-Standing 'Still running from the folder or standing in it')) {
    Start-Stack $tasks; throw 'Close these yourself, or run again with -CloseEverything. Nothing was changed.'
}

# 2. Copy what changed since the last copy, reading protected files as a backup operator.
#    Permissions were put right on 2026-12-24 16:57; -FixPermissions checks every file's again (about 6 minutes more).
$log = "F:\nogodsnomasters-switch-$stamp.log"
$how = @('/E','/XJ','/SL','/B','/COPY:DATS','/DCOPY:DAT','/R:1','/W:1','/MT:16','/NP','/NFL','/NDL',"/LOG:$log")
if ($FixPermissions) { $how += '/SECFIX' }
robocopy $old $new @how | Out-Null
$rc = $LASTEXITCODE
Get-Content $log -Tail 10 | Where-Object { $_.Trim() }
if ($rc -ge 8) { Start-Stack $tasks; throw "The copy reported failures (exit $rc); see $log. Nothing was renamed." }

# 3. The top folder's own permissions (the copy does the rest).
Get-Acl $old | Set-Acl $new

# 4. Rename the old folder aside and put the link in its place. A session that was sent a message during the copy
#    has started again and stands in the folder (that refused the rename on 2026-12-24), so close again, then
#    rename at once, and try several times.
$renamed = $false; $why = $null
foreach ($try in 1..8) {
    [void](Close-Standing 'Keeping the folder in use before the rename')
    try { Rename-Item $old $aside -ErrorAction Stop; $renamed = $true; break } catch { $why = $_ }
    Start-Sleep 2
}
if (-not $renamed) {
    $still = @(Get-FromOldPath)          # looked at BEFORE anything is started again, so it names the real holders
    if ($still) { 'What kept the folder in use:'; $still | ForEach-Object { '  {0} {1} as {2}: {3}' -f $_.Id, $_.Name, $_.As, "$($_.Why)".Substring(0, [Math]::Min(110, "$($_.Why)".Length)) } }
    else { 'who-holds found nothing, so Windows itself has it (the search indexer or the virus scanner right after a big copy): wait a minute and run again.' }
    Start-Stack $tasks; Start-Apps
    throw "Windows would not rename $old. The copy is done; nothing else was changed. $why"
}
New-Item -ItemType Junction -Path $old -Target $new | Out-Null

# 5. Start again and check.
Start-Stack $tasks
Start-Apps
"link: $old -> $((Get-Item $old -Force).Target)"
"git through the link: $(git -c safe.directory=* -C "$old\nodus" log -1 --format='%h %s')"
Start-Sleep 25
foreach ($u in 'https://127.0.0.1:8766/', 'https://stichka.duckdns.org:8766/') {
    try { '{0} answers {1}' -f $u, (Invoke-WebRequest $u -SkipCertificateCheck -SkipHttpErrorCheck -TimeoutSec 20).StatusCode } catch { "$u does not answer: $($_.Exception.Message)" }
}
''
"The old folder is at $aside and is untouched. When you are satisfied, delete it with:  & '$PSCommandPath' -DeleteOld"
"To go back:  & '$PSCommandPath' -Undo"
