param([string]$Label,[string]$Extra='')
$g='C:\dev\Powershell\studio-game'; $p="$g\tools-2026-12-22\restart-all.ps1"
Remove-Item F:\scratch\restart.txt,F:\scratch\restart.err -ErrorAction SilentlyContinue
Start-Process pwsh -WindowStyle Hidden -ArgumentList '-NoProfile','-File',$p,'-Label',$Label,'-Canvas',"$g\actor-house\studio-house-vine-native.canvas",'-Package','lit-plant-house','-Head','studio-house-vine-native.head.canvas' -RedirectStandardOutput F:\scratch\restart.txt -RedirectStandardError F:\scratch\restart.err
$t=0; while($t -lt 90){Start-Sleep 2;$t+=2; if((Get-Content F:\scratch\restart.txt -Raw -ErrorAction SilentlyContinue) -match 'Gateway'){break}}
Get-Content F:\scratch\restart.txt,F:\scratch\restart.err; "after $t s"
