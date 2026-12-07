param([double]$Hours=4)
$ErrorActionPreference='Stop'
$name='BlinkDRS Pi-only test recovery 20261203'
$existing=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if($existing -and (!(Test-Path (Join-Path $PSScriptRoot 'control.json')) -or $existing.Actions.Arguments -notlike ('*'+(Join-Path $PSScriptRoot 'recover.ps1')+'*'))){throw 'Existing recovery task belongs to another run'}
$when=(Get-Date).AddHours($Hours)
$action=New-ScheduledTaskAction -Execute (Join-Path $PSHOME 'pwsh.exe') -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -File "'+(Join-Path $PSScriptRoot 'recover.ps1')+'"')
$trigger=New-ScheduledTaskTrigger -Once -At $when
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 1)
$principal=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force|Out-Null
$state=[ordered]@{recovery_task=$name;recovery_due_central=$when.ToString('o');recovery_due_utc=([DateTimeOffset]$when).ToUnixTimeSeconds();planned_pause_hours=$Hours}
$state|ConvertTo-Json|Set-Content (Join-Path $PSScriptRoot 'control.json')
$state|ConvertTo-Json
