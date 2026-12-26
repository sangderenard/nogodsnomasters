# Walks the Play window's player to x,z points in turn, steering by the house's own map: goto.ps1 <heading in degrees from +z toward +x> "x,z" "x,z" ...
# It ends with the heading it last had, so the next call can start from it.
$f='F:\scratch\main\hands.ps1'; $h=[double]$args[0]
function Pos { $m=[regex]::Match((python -B F:\scratch\main\where.py)[0],'\[(.*?), (.*?), (.*?)\]'); ,@([double]$m.Groups[1].Value,[double]$m.Groups[3].Value) }
$p=Pos
foreach($t in $args[1..($args.Count-1)]){ $x,$z=$t -split ',' | ForEach-Object {[double]$_}
  for($i=0;$i -lt 7;$i++){
    $dx=$x-$p[0]; $dz=$z-$p[1]; $d=[math]::Sqrt($dx*$dx+$dz*$dz); if($d -lt .35){break}
    $want=[math]::Atan2($dx,$dz)*180/[math]::PI; $turn=((($want-$h+540)%360)+360)%360-180
    $n=[int](-$turn*628/90)          # a positive count turns right, toward -x
    $s=[math]::Round([math]::Min(2.5,$d/2.1),2)
    $o=pwsh -NoProfile -File $f in "turn:$n" "wait:0.1" "w:$s" "wait:0.35"; if($o){"$o"; exit 1}
    $h=$h+$turn; $q=Pos; $mx=$q[0]-$p[0]; $mz=$q[1]-$p[1]; $m=[math]::Sqrt($mx*$mx+$mz*$mz)
    if($m -gt .8*$d -or $m -gt 1.5){ $h=[math]::Atan2($mx,$mz)*180/[math]::PI }
    $p=$q; if($m -lt .25){"blocked at $($p -join ', ') going to $t"; break}
  }
  "at $($p -join ', ') heading $([math]::Round($h))"
}
