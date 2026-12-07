# Permanent Dell analyzer installer 1.1.1, 2026-12-06.
$ErrorActionPreference='Stop'
$package=$PSScriptRoot
$taskName='BlinkDRS Dell Analyzer'
$root=Join-Path $env:LOCALAPPDATA 'BlinkDRS/DellAnalyzer'
$old=Join-Path $env:LOCALAPPDATA 'BlinkDRS/DellPilot'
$owned=$false
function Save-Json($path,$value){$temp=$path+'.install.partial';[IO.File]::WriteAllText($temp,($value|ConvertTo-Json -Depth 40));Move-Item -LiteralPath $temp -Destination $path -Force}
function Receipt($state,$extra=@{}){
 $value=[ordered]@{version='1.1.1';date_updated='2026-12-06';state=$state;utc=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();computer=$env:COMPUTERNAME;root=$root;task=$taskName}
 foreach($key in $extra.Keys){$value[$key]=$extra[$key]}
 Save-Json (Join-Path $package 'install-receipt.json') $value
}
try {
 if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run this installer on Dell DRS01_SVR, not on the laptop.'}
 $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
 $admin=[Security.Principal.WindowsPrincipal]::new($identity)
 if(!$admin.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
  $args='-NoProfile -ExecutionPolicy Bypass -File "'+$PSCommandPath+'"'
  Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList $args -Verb RunAs -Wait
  exit
 }
 $manifest=Get-Content -LiteralPath (Join-Path $package 'package-hashes.json') -Raw|ConvertFrom-Json
 foreach($item in $manifest.files.PSObject.Properties){
  if([IO.Path]::GetFileName($item.Name) -ne $item.Name){throw 'Unsafe package path'}
  if((Get-FileHash -LiteralPath (Join-Path $package $item.Name) -Algorithm SHA256).Hash -ine $item.Value){throw ('Package integrity mismatch: '+$item.Name)}
 }
 $prior=Get-Content -LiteralPath (Join-Path $old 'pilot-install.json') -Raw|ConvertFrom-Json
 if($prior.run_id -ne 'Dell-live-pilot-20261205-v1' -or $prior.user_sid -ne $identity.User.Value){throw 'The verified Dell runtime must belong to this Windows account.'}
 $runtime=$prior.runtime
 if(!(Get-Content -LiteralPath (Join-Path (Split-Path $runtime) 'Dell-Runtime-Check.json') -Raw|ConvertFrom-Json).passed){throw 'Verified runtime check is missing'}
 $cfg=Get-Content -LiteralPath (Join-Path $old 'config.json') -Raw|ConvertFrom-Json
 if($cfg.enabled){throw 'Old Dell pilot is still enabled; Sage must drain it first.'}
 $oldStatus=Join-Path $old 'data/status.json'
 if((Test-Path -LiteralPath $oldStatus) -and (Get-Content $oldStatus -Raw|ConvertFrom-Json).state -ne 'stopped'){throw 'Old Dell pilot has not stopped.'}
 $expected=Get-Content -LiteralPath (Join-Path $package 'expected-config.json') -Raw|ConvertFrom-Json
 foreach($property in $expected.PSObject.Properties){
  $actual=$cfg.($property.Name)|ConvertTo-Json -Depth 40 -Compress
  $wanted=$property.Value|ConvertTo-Json -Depth 40 -Compress
  if($actual -cne $wanted){throw ('Pilot configuration changed: '+$property.Name)}
 }
 $existing=Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
 if($existing){throw 'A permanent analyzer task already exists. Sage should inspect it before rerunning this installer.'}
 if(Test-Path -LiteralPath $root){throw 'DellAnalyzer already exists. Sage should inspect the retained installation first.'}
 $transportHashes=Get-Content -LiteralPath (Join-Path $package 'transport-hashes.json') -Raw|ConvertFrom-Json
 foreach($item in $transportHashes.PSObject.Properties){
  if([IO.Path]::GetFileName($item.Name) -ne $item.Name){throw 'Unsafe transport path'}
  if((Get-FileHash -LiteralPath (Join-Path $old ('transport/'+$item.Name)) -Algorithm SHA256).Hash -ine $item.Value){throw ('Transport integrity mismatch: '+$item.Name)}
 }
 Receipt 'installing'
 New-Item -ItemType Directory -Path $root,(Join-Path $root 'data/requests'),(Join-Path $root 'transport'),(Join-Path $root 'keys') -Force|Out-Null
 $owned=$true
 $serviceSid=[Security.Principal.SecurityIdentifier]::new('S-1-5-19')
 foreach($spec in @(@($root,[Security.AccessControl.FileSystemRights]::Modify),@($runtime,[Security.AccessControl.FileSystemRights]::ReadAndExecute))){
  $acl=Get-Acl -LiteralPath $spec[0]
  if($spec[0] -eq $runtime){Save-Json (Join-Path $package 'runtime-acl-before.json') @{path=$runtime;sddl=$acl.Sddl}}
  $rule=[Security.AccessControl.FileSystemAccessRule]::new($serviceSid,$spec[1],([Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit),[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow)
  $acl.AddAccessRule($rule);Set-Acl -LiteralPath $spec[0] -AclObject $acl
 }
 foreach($item in $manifest.files.PSObject.Properties){Copy-Item -LiteralPath (Join-Path $package $item.Name) -Destination (Join-Path $root $item.Name)}
 Copy-Item -LiteralPath (Join-Path $package 'package-hashes.json') -Destination (Join-Path $root 'package-hashes.json')
 foreach($item in $transportHashes.PSObject.Properties){Copy-Item -LiteralPath (Join-Path $old ('transport/'+$item.Name)) -Destination (Join-Path $root ('transport/'+$item.Name))}
 # Private key stays on Dell. Only LOCAL SERVICE, SYSTEM and Administrators can read it.
 foreach($name in @('id_ed25519','id_ed25519.pub')){Copy-Item -LiteralPath (Join-Path $old ('keys/'+$name)) -Destination (Join-Path $root ('keys/'+$name))}
 foreach($target in @((Join-Path $root 'keys'),(Join-Path $root 'keys/id_ed25519'),(Join-Path $root 'keys/id_ed25519.pub'))){
  $isDirectory=(Get-Item -LiteralPath $target).PSIsContainer
  $acl=if($isDirectory){[Security.AccessControl.DirectorySecurity]::new()}else{[Security.AccessControl.FileSecurity]::new()}
  $acl.SetAccessRuleProtection($true,$false);$acl.SetOwner([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'))
  foreach($sid in @($serviceSid,[Security.Principal.SecurityIdentifier]::new('S-1-5-18'),[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'))){
   $inherit=if($isDirectory){[Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit}else{[Security.AccessControl.InheritanceFlags]::None}
   $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,[Security.AccessControl.FileSystemRights]::FullControl,$inherit,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow))
  }
  Set-Acl -LiteralPath $target -AclObject $acl
 }
 $cfg.enabled=$false;$cfg.data=Join-Path $root 'data'
 Save-Json (Join-Path $root 'config.json') $cfg
 Save-Json (Join-Path $root 'pilot-install.json') ([ordered]@{run_id='Dell-analyzer-service-20261206';version='1.1.1';date_updated='2026-12-06';runtime=$runtime;root=$root;task=$taskName;principal='LOCAL SERVICE';package=$package})
 $trigger=New-ScheduledTaskTrigger -AtStartup
 $trigger.Delay='PT30S'
 $action=New-ScheduledTaskAction -Execute (Join-Path $runtime 'python/pythonw.exe') -Argument ('-B "'+(Join-Path $root 'server_runner.py')+'"') -WorkingDirectory $root
 $principal=New-ScheduledTaskPrincipal -UserId 'S-1-5-19' -LogonType ServiceAccount -RunLevel Limited
 $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
 Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'BlinkDRS Dell analyzer 1.1.1; three workers, Torch/OpenCV/proposal 1/1/1; no interactive sign-in required.'|Out-Null
 Start-ScheduledTask -TaskName $taskName
 Receipt 'qualifying_unattended_account' @{principal='LOCAL SERVICE';analyzer_enabled=$false}
 Write-Host 'Installed. Checking three models and the Pi connection under LOCAL SERVICE. No clips will be claimed.'
 $end=(Get-Date).AddMinutes(12)
 while((Get-Date) -lt $end){
  $check=Join-Path $root 'startup-check.json'
  $status=Join-Path $root 'server-status.json'
  if(Test-Path -LiteralPath $check){
   $proof=Get-Content -LiteralPath $check -Raw|ConvertFrom-Json
   if($proof.passed){Receipt 'ready_for_reboot_verification' @{proof=$proof;analyzer_enabled=$false};Write-Host 'Unattended model and Pi connection checks PASSED. Tell Sage: Dell installation passed. Keep this window open until Sage checks it.' -ForegroundColor Green;break}
  }
  if(Test-Path -LiteralPath $status){$s=Get-Content -LiteralPath $status -Raw|ConvertFrom-Json;if($s.state -eq 'error'){throw $s.error}}
  Start-Sleep -Seconds 3
 }
 if(!(Test-Path -LiteralPath (Join-Path $root 'startup-check.json'))){throw 'Startup qualification timed out; laptop analysis remains unchanged.'}
}catch{
 if($owned){$path=Join-Path $root 'config.json';if(Test-Path -LiteralPath $path){$cfg=Get-Content $path -Raw|ConvertFrom-Json;$cfg.enabled=$false;Save-Json $path $cfg}}
 Receipt 'error' @{error=$_.Exception.Message}
 Write-Host $_ -ForegroundColor Red
}
Read-Host 'Press Enter to close'

