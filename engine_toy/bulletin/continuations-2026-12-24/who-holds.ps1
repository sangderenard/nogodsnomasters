<#
Names every running program that keeps Windows from renaming a folder: programs that run from it, stand in it,
have a library loaded from it, or hold a file or folder in it open. Changes nothing.

    & 'F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\who-holds.ps1'

From an elevated prompt it sees every account's programs; otherwise only your own (it says how many it could not see).
#>
param([string]$Path = 'C:\dev\Powershell', [switch]$Quiet)

try { [System.Diagnostics.Process]::EnterDebugMode() } catch {}
Add-Type -TypeDefinition @'
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using System.Text; using System.Threading;
public static class WhoHolds {
  [DllImport("ntdll.dll")] static extern int NtQuerySystemInformation(int cls, IntPtr buf, int len, out int ret);
  [DllImport("ntdll.dll")] static extern int NtQueryInformationProcess(IntPtr h,int c,ref PBI p,int l,out int r);
  [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(int a, bool i, int pid);
  [DllImport("kernel32.dll")] static extern bool DuplicateHandle(IntPtr sp, IntPtr sh, IntPtr tp, out IntPtr th, int access, bool inherit, int opts);
  [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
  [DllImport("kernel32.dll")] static extern int GetCurrentProcessId();
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
  [DllImport("kernel32.dll")] static extern int GetFileType(IntPtr h);
  [DllImport("kernel32.dll")] static extern bool ReadProcessMemory(IntPtr h,IntPtr a,byte[] b,int n,out int r);
  [DllImport("kernel32.dll", CharSet=CharSet.Unicode)] static extern int GetFinalPathNameByHandle(IntPtr h, StringBuilder sb, int n, int flags);
  [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr CreateFile(string n,int a,int s,IntPtr sec,int disp,int flags,IntPtr t);
  [StructLayout(LayoutKind.Sequential)] struct PBI { public IntPtr r1; public IntPtr Peb; public IntPtr r2a; public IntPtr r2b; public IntPtr pid; public IntPtr r3; }

  public static string StandsIn(int pid){
    IntPtr h=OpenProcess(0x0410,false,pid); if(h==IntPtr.Zero) return null;
    try{ PBI p=new PBI(); int r; if(NtQueryInformationProcess(h,0,ref p,Marshal.SizeOf(p),out r)!=0) return null;
      byte[] b=new byte[8]; if(!ReadProcessMemory(h,IntPtr.Add(p.Peb,0x20),b,8,out r)) return null; IntPtr pp=(IntPtr)BitConverter.ToInt64(b,0);
      byte[] u=new byte[16]; if(!ReadProcessMemory(h,IntPtr.Add(pp,0x38),u,16,out r)) return null; int len=BitConverter.ToUInt16(u,0); IntPtr buf=(IntPtr)BitConverter.ToInt64(u,8);
      byte[] s=new byte[len]; if(!ReadProcessMemory(h,buf,s,len,out r)) return null; return Encoding.Unicode.GetString(s);
    } finally { CloseHandle(h); } }

  static string NameOf(IntPtr h){
    string r=null;
    Thread t=new Thread(delegate(){ try{ if(GetFileType(h)!=1) return; StringBuilder sb=new StringBuilder(2048); int n=GetFinalPathNameByHandle(h,sb,2048,0); if(n>0&&n<2048) r=sb.ToString(); }catch{} });
    t.IsBackground=true; t.Start(); if(!t.Join(250)) return null; return r; }

  // pid -> the paths under `root` that the program holds open. `unseen` gets the pids whose handles could not be read.
  public static Dictionary<int,List<string>> Open(string root, HashSet<int> unseen){
    Dictionary<int,List<string>> found=new Dictionary<int,List<string>>();
    // Which object type number means "file": open one ourselves and look it up.
    IntPtr probe=CreateFile(Environment.GetFolderPath(Environment.SpecialFolder.Windows),0,7,IntPtr.Zero,3,0x02000000,IntPtr.Zero);
    int len=1<<24; IntPtr buf=IntPtr.Zero; int ret;
    while(true){ buf=Marshal.AllocHGlobal(len); int st=NtQuerySystemInformation(64,buf,len,out ret); if(st==0) break; Marshal.FreeHGlobal(buf); if((uint)st!=0xC0000004) return found; len=Math.Max(len*2,ret+(1<<20)); }
    long count=Marshal.ReadIntPtr(buf).ToInt64(); int me=GetCurrentProcessId(); int fileType=-1;
    for(long i=0;i<count;i++){ IntPtr e=IntPtr.Add(buf,16+(int)(i*40)); if((int)Marshal.ReadIntPtr(e,8).ToInt64()==me && Marshal.ReadIntPtr(e,16)==probe){ fileType=(ushort)Marshal.ReadInt16(e,30); break; } }
    Dictionary<int,IntPtr> procs=new Dictionary<int,IntPtr>(); string want=root.TrimEnd('\\').ToLowerInvariant();
    for(long i=0;i<count;i++){
      IntPtr e=IntPtr.Add(buf,16+(int)(i*40)); int pid=(int)Marshal.ReadIntPtr(e,8).ToInt64(); if(pid==me||pid==0) continue;
      if(fileType>=0 && (ushort)Marshal.ReadInt16(e,30)!=fileType) continue;
      uint access=(uint)Marshal.ReadInt32(e,24);
      if(access==0x0012019f||access==0x001a019f||access==0x00120189||access==0x00100000) continue;   // pipes that can hang a name query
      IntPtr hp; if(!procs.TryGetValue(pid,out hp)){ hp=OpenProcess(0x0040,false,pid); procs[pid]=hp; if(hp==IntPtr.Zero) unseen.Add(pid); }
      if(hp==IntPtr.Zero) continue;
      IntPtr dup; if(!DuplicateHandle(hp,Marshal.ReadIntPtr(e,16),GetCurrentProcess(),out dup,0,false,2)) continue;
      string name=NameOf(dup); CloseHandle(dup); if(name==null) continue;
      string low=name.ToLowerInvariant(); if(low.StartsWith("\\\\?\\")) low=low.Substring(4);
      if(low==want||low.StartsWith(want+"\\")){ List<string> l; if(!found.TryGetValue(pid,out l)){ l=new List<string>(); found[pid]=l; } l.Add(name.StartsWith("\\\\?\\")?name.Substring(4):name); }
    }
    foreach(IntPtr hp in procs.Values) if(hp!=IntPtr.Zero) CloseHandle(hp);
    Marshal.FreeHGlobal(buf); if(probe!=(IntPtr)(-1)) CloseHandle(probe);
    return found;
  }
}
'@

$root = $Path.TrimEnd('\')
$unseen = [System.Collections.Generic.HashSet[int]]::new()
$open = [WhoHolds]::Open($root, $unseen)
$rows = foreach ($p in Get-CimInstance Win32_Process) {
    $id = [int]$p.ProcessId; if ($id -eq $PID) { continue }
    $why = @()
    if ("$($p.ExecutablePath)" -like "$root\*") { $why += 'runs from it' }
    $in = [WhoHolds]::StandsIn($id); if ($in -and ("$in" -like "$root\*" -or $in.TrimEnd('\') -eq $root)) { $why += 'stands in it' }
    $mods = @(); try { $mods = @((Get-Process -Id $id -ErrorAction Stop).Modules | Where-Object { $_.FileName -like "$root\*" -and $_.FileName -ne $p.ExecutablePath }) } catch {}
    if ($mods) { $why += "library loaded from it ($($mods.Count), e.g. $($mods[0].FileName.Substring($root.Length)))" }
    if ($open.ContainsKey($id)) { $l = $open[$id]; $why += "holds open ($($l.Count), e.g. $(($l | Select-Object -Unique -First 2 | ForEach-Object { if ($_.Length -gt $root.Length) { $_.Substring($root.Length) } else { '(the folder itself)' } }) -join ' ; '))" }
    if ($why) {
        $owner = try { (Invoke-CimMethod -InputObject $p -MethodName GetOwner -ErrorAction Stop).User } catch { '?' }
        [pscustomobject]@{ Id = $id; Name = $p.Name; As = $owner; Why = ($why -join '; '); Known = [bool]("$($p.ExecutablePath)" -like "$root\*" -or ($why -contains 'stands in it')) }
    }
}
$rows = @($rows)
if (-not $Quiet) {
    "Programs keeping $root in use: $($rows.Count)   (could not look inside $($unseen.Count) programs of other accounts)"
    $rows | Sort-Object Known, Name | ForEach-Object { '{0,6} {1,-22} as {2,-14} {3}' -f $_.Id, $_.Name, $_.As, $_.Why }
}
if ($Quiet) { $rows }
