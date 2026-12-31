Get-CimInstance Win32_Process -Filter "ProcessId = 37168" | Select-Object ProcessId,ParentProcessId,ExecutablePath,CommandLine | Format-List
