# Run once on Windows. pythonw has no console window, so closing one cannot kill the job.
param([string]$Machine = "desktop", [string]$Python = (Get-Command python -ErrorAction Stop).Source)
$ErrorActionPreference = "Stop"
$pythonw = Join-Path (Split-Path -Parent $Python) "pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe not found next to $Python" }
$publish = Join-Path $PSScriptRoot "publish.py"
$action = New-ScheduledTaskAction -Execute $pythonw -Argument ('"{0}" {1}' -f $publish, $Machine) -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$trigger = New-ScheduledTaskTrigger -Daily -At "20:00"
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 15)
$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive
Register-ScheduledTask -TaskName "LLRHook usage card" -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force
