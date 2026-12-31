param([string]$Label = 'house', [string]$Extra = '')

$game = 'C:/dev/Powershell/studio-game'
$deployment = 'C:/Users/alber/.codex/worktrees/next-lay-1227'
$package = 'lit-go-to-house'
$launch = @{
    Label       = $Label
    Canvas      = "$game/actor-house/studio-house-go-to-native.canvas"
    Package     = $package
    Head        = 'studio-house-go-to-native.head.canvas'
    RuntimeRoot = "$game/$package/runtime"
    NodusRoot   = "$deployment/nodus"
    Profile     = $true
}
& "$game/tools-2026-12-22/restart-all.ps1" @launch
