# Reload the idle Dell analyzer after budget qualification1.1.3,2026-12-10.
$ErrorActionPreference='Stop'
try{
 if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run this on Dell DRS01_SVR.'}
 $principal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
 if(!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
  Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "'+$PSCommandPath+'"') -Verb RunAs -Wait
  exit
 }
 $root=Join-Path $env:LOCALAPPDATA 'BlinkDRS/DellAnalyzer'
 $install=Get-Content (Join-Path $root 'pilot-install.json') -Raw|ConvertFrom-Json
 if($install.run_id -ne 'Dell-analyzer-service-20261206' -or $install.version -ne '1.1.2'){throw 'Expected the staged Dell analyzer1.1.2'}
 if((Get-Content (Join-Path $root 'config.json') -Raw|ConvertFrom-Json).enabled){throw 'Dell must be safely drained and disabled before this restart.'}
 if((Get-Content (Join-Path $root 'data/status.json') -Raw|ConvertFrom-Json).state -ne 'stopped'){throw 'Dell helper is not stopped; ask Sage to inspect it.'}
 $manifest=Get-Content (Join-Path $root 'package-hashes.json') -Raw|ConvertFrom-Json
 foreach($item in $manifest.files.PSObject.Properties){
  if([IO.Path]::GetFileName($item.Name) -ne $item.Name){throw 'Unsafe package name'}
  if((Get-FileHash -LiteralPath (Join-Path $root $item.Name) -Algorithm SHA256).Hash -ine $item.Value){throw ('Installed file mismatch: '+$item.Name)}
 }
 $task=Get-ScheduledTask -TaskName 'BlinkDRS Dell Analyzer'
 if($task.Actions.Arguments -notlike ('*'+$root+'*server_runner.py*')){throw 'Unexpected task ownership'}
 Export-ScheduledTask -TaskName $task.TaskName|Set-Content (Join-Path $PSScriptRoot 'installed-task.xml')
 $info=Get-ScheduledTaskInfo -TaskName $task.TaskName
 [ordered]@{state=[string]$task.State;last_result=$info.LastTaskResult;restart_count=$task.Settings.RestartCount;restart_interval=$task.Settings.RestartInterval}|ConvertTo-Json|Set-Content (Join-Path $PSScriptRoot 'task-state-before-restart.json')
 if($task.State -eq 'Running'){Stop-ScheduledTask -TaskName $task.TaskName;Start-Sleep -Seconds 3}
 $now=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
 Start-ScheduledTask -TaskName $task.TaskName
 [ordered]@{utc=$now;version='1.1.3';state='restart_requested';task=$task.TaskName;analyzer_enabled=$false}|ConvertTo-Json|Set-Content (Join-Path $PSScriptRoot 'restart-receipt.json')
 Write-Host 'Analyzer monitor restarted with fix1.1.3. Checking all three models; new claims remain paused for verification.'
 $end=(Get-Date).AddMinutes(12)
 while((Get-Date) -lt $end){
  $proof=Get-Content (Join-Path $root 'startup-check.json') -Raw|ConvertFrom-Json
  if($proof.version -eq '1.1.3' -and $proof.utc -ge $now -and $proof.passed){Write-Host 'Dell restart checks PASSED. Tell Sage: Dell analyzer restarted.' -ForegroundColor Green;break}
  $s=Get-Content (Join-Path $root 'server-status.json') -Raw|ConvertFrom-Json
  if($s.version -eq '1.1.3' -and $s.state -eq 'error'){throw $s.error}
  Start-Sleep -Seconds 3
 }
 if($proof.version -ne '1.1.3' -or $proof.utc -lt $now -or !$proof.passed){throw 'Qualification timed out; new claims remain paused for verification.'}
}catch{Write-Host $_ -ForegroundColor Red}
Read-Host 'Press Enter to close'
