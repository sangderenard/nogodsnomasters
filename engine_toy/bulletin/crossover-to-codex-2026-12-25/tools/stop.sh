#!/usr/bin/env bash
# Stops the running house the way it wants to be stopped: it saves itself first. The gateway stays, and shows "down".
P=$(powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='frontend_shell.exe'\" | Where-Object {\$_.CommandLine -match 'actor-house' -and \$_.CommandLine -match '--offscreen'} | Select-Object -First 1).ProcessId" | tr -d '\r')
[ -n "$P" ] || { echo "no house is running"; exit 0; }
powershell.exe -NoProfile -File C:/dev/Powershell/studio-game/tools-2026-12-22/stop-house.ps1 -Target "$P" -Event 1
for i in $(seq 1 90); do tasklist | grep -q " $P " || { echo "house $P stopped"; exit 0; }; sleep 2; done
echo "house $P did not stop in 180 s: look at it, do not lay over it"; exit 1
