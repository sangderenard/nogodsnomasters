# Drives the game window with real key and mouse input, only while it is in front and nobody else has used this PC:
#   hands.ps1 "turn:400" "w:1.5" "key:e" "click" "wait:0.5" "shot:name"
# turn/tilt are mouse counts; w,a,s,d hold the key that many seconds. SendInput carries scan codes, as a keyboard does.
Add-Type @'
using System;using System.Runtime.InteropServices;
public static class HD{
[StructLayout(LayoutKind.Sequential)]public struct I{public uint s;public uint t;}
[DllImport("user32.dll")]public static extern bool GetLastInputInfo(ref I i);
[DllImport("user32.dll")]public static extern uint SendInput(uint n,byte[] i,int s);
[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();
[DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);
[StructLayout(LayoutKind.Sequential)]public struct R{public int l,t,r,b;}
[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);[DllImport("user32.dll")]public static extern bool SetCursorPos(int x,int y);
[DllImport("user32.dll")]public static extern bool ShowWindow(IntPtr h,int c);
[DllImport("user32.dll")]public static extern uint MapVirtualKey(uint c,uint t);
public static uint Tick(){var i=new I();i.s=8;GetLastInputInfo(ref i);return i.t;}
public static void Mouse(int dx,int dy,uint f){var b=new byte[40];BitConverter.GetBytes(dx).CopyTo(b,8);BitConverter.GetBytes(dy).CopyTo(b,12);BitConverter.GetBytes(f).CopyTo(b,20);SendInput(1,b,40);}
public static void Key(char c,bool up){var b=new byte[40];b[0]=1;ushort sc=(ushort)MapVirtualKey(char.ToUpper(c),0);BitConverter.GetBytes(sc).CopyTo(b,10);BitConverter.GetBytes((uint)(8|(up?2:0))).CopyTo(b,12);SendInput(1,b,40);}
}
'@
$h=(Get-Process studio_shell | Select-Object -First 1).MainWindowHandle
if([HD]::GetForegroundWindow() -ne $h){
  $idle=([uint32][Environment]::TickCount-[HD]::Tick())/1000
  if($idle -lt 60){"somebody used this PC $idle s ago: nothing sent";exit 1}
  [HD]::Mouse(0,0,1); [void][HD]::ShowWindow($h,9); [void][HD]::SetForegroundWindow($h); Start-Sleep -Milliseconds 400
  if([HD]::GetForegroundWindow() -ne $h){'could not bring the game to the front';exit 1}
}
# The pointer starts inside the game, so a click can reach nothing else.
$r=New-Object HD+R; [void][HD]::GetWindowRect($h,[ref]$r); if($args -contains 'in'){[void][HD]::SetCursorPos([int]($r.l+0.85*($r.r-$r.l)),[int]($r.t+0.3*($r.b-$r.t))); Start-Sleep -Milliseconds 150}
foreach($a in $args){ if($a -eq 'in'){continue}
  if([HD]::GetForegroundWindow() -ne $h){"the game lost the front before $a";break}
  $k,$v=$a -split ':',2
  switch -regex ($k){
    '^turn$|^tilt$' { $n=[int]$v; $step=if($n -lt 0){-8}else{8}; for($i=0;$i -lt [math]::Abs($n)/8;$i++){ if($k -eq 'turn'){[HD]::Mouse($step,0,1)}else{[HD]::Mouse(0,$step,1)}; Start-Sleep -Milliseconds 4 } }
    '^[wasd]$'      { [HD]::Key($k[0],$false); Start-Sleep -Milliseconds ([int](1000*[double]$v)); [HD]::Key($k[0],$true) }
    '^key$'         { [HD]::Key($v[0],$false); Start-Sleep -Milliseconds 90; [HD]::Key($v[0],$true) }
    '^click$'       { [HD]::Mouse(0,0,2); Start-Sleep -Milliseconds 90; [HD]::Mouse(0,0,4) }
    '^wait$'        { Start-Sleep -Milliseconds ([int](1000*[double]$v)) }
    '^shot$'        { python -B "$PSScriptRoot/headctl.py" "shot:$v" }
  }
}

