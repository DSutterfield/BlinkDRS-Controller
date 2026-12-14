# Protected verifier maintenance1.2.0,2026-12-14. Updates ONLY its pinned app files.
$ErrorActionPreference='Stop';$pkg=$PSScriptRoot;$root='C:\ProgramData\BlinkDRS\Verifier';$service='BlinkDRSVerifier'
function Write-Json($p,$v){[IO.File]::WriteAllText($p,($v|ConvertTo-Json -Depth 70))}
try{
 if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run this on Dell DRS01_SVR.'}
 $id=[Security.Principal.WindowsIdentity]::GetCurrent();$principal=[Security.Principal.WindowsPrincipal]::new($id)
 if(!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
  Write-Host 'Accept the administrator prompt. Only the protected verifier is updated; the three analyzers continue.'
  Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "'+$PSCommandPath+'"') -Verb RunAs -WindowStyle Hidden -Wait
  $result=Join-Path $pkg 'update-result.json'
  if(Test-Path -LiteralPath $result){Get-Content -LiteralPath $result}else{Write-Host 'No update receipt. Tell Sage; do not rerun.'}
  Read-Host 'Press Enter to close';exit
 }
 $hashes=Get-Content -LiteralPath (Join-Path $pkg 'update-hashes.json') -Raw|ConvertFrom-Json
 foreach($v in $hashes.PSObject.Properties){if([IO.Path]::GetFileName($v.Name) -ne $v.Name -or (Get-FileHash -LiteralPath (Join-Path $pkg $v.Name)).Hash -ine $v.Value){throw ('Staged hash mismatch: '+$v.Name)}}
 $spec=Get-Content -LiteralPath (Join-Path $pkg 'update.json') -Raw|ConvertFrom-Json
 $app=Join-Path $root 'app';$config=Get-Content -LiteralPath (Join-Path $app 'service.json') -Raw|ConvertFrom-Json
 if($config.version -ne $spec.expected_version -or $config.mode -ne $spec.expected_mode){throw 'Expected prior protected service; inspect before update.'}
 $status=Get-Content -LiteralPath (Join-Path $root 'public/status.json') -Raw|ConvertFrom-Json
 if($status.state -notin @('ready','waiting_protected_connection_or_inputs','connecting_protected_role','waiting_controller_priority')){throw 'Verifier is busy; inputs retained. Tell Sage.'}
 foreach($v in $spec.old_app_hashes.PSObject.Properties){if((Get-FileHash -LiteralPath (Join-Path $app $v.Name)).Hash -ine $v.Value){throw ('Installed source changed: '+$v.Name)}}
 $publicBefore=Get-Content -LiteralPath (Join-Path $root 'public/role-public-key.json') -Raw|ConvertFrom-Json
 if($publicBefore.fingerprint -ne 'SHA256:vbH1a2vbzAhI317bo5FyvBxyVEd+DM64oyxZfMehFQU'){throw 'Unexpected protected role identity'}
 $backup=Join-Path $root ('backups\pilot-update-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
 New-Item -ItemType Directory -Path $backup -Force|Out-Null
 $names=@($spec.old_app_hashes.PSObject.Properties.Name)+@('service.json','protected-files.json')
 foreach($name in $names){Copy-Item -LiteralPath (Join-Path $app $name) -Destination (Join-Path $backup $name)}
 Stop-Service -Name $service; (Get-Service $service).WaitForStatus('Stopped',[TimeSpan]::FromSeconds(30))
 try{
  foreach($name in $spec.old_app_hashes.PSObject.Properties.Name){Copy-Item -LiteralPath (Join-Path $pkg $name) -Destination (Join-Path $app $name) -Force}
  $config.version=$spec.version;$config.date_updated=$spec.date_updated;$config.mode='pilot-capable';Write-Json (Join-Path $app 'service.json') $config
  $protected=Get-Content -LiteralPath (Join-Path $app 'protected-files.json') -Raw|ConvertFrom-Json
  foreach($name in @($spec.old_app_hashes.PSObject.Properties.Name)+@('service.json')){$protected.('app/'+$name)=(Get-FileHash -LiteralPath (Join-Path $app $name)).Hash.ToLowerInvariant()}
  Write-Json (Join-Path $app 'protected-files.json') $protected
  foreach($name in $names){
   $p=Join-Path $app $name
   & "$env:SystemRoot\System32\icacls.exe" $p /reset /Q|Out-Null;if($LASTEXITCODE -ne 0){throw 'Protected file ACL reset failed'}
   & "$env:SystemRoot\System32\icacls.exe" $p /setowner '*S-1-5-32-544' /Q|Out-Null;if($LASTEXITCODE -ne 0){throw 'Protected owner verification failed'}
  }
  foreach($v in $spec.new_app_hashes.PSObject.Properties){if((Get-FileHash -LiteralPath (Join-Path $app $v.Name)).Hash -ine $v.Value){throw 'Copied file integrity failure'}}
  Start-Service -Name $service
 }catch{
  Stop-Service -Name $service -ErrorAction SilentlyContinue
  foreach($name in $names){Copy-Item -LiteralPath (Join-Path $backup $name) -Destination (Join-Path $app $name) -Force}
  Start-Service -Name $service
  throw
 }
 Write-Json (Join-Path $pkg 'update-result.json') @{passed=$true;message='Protected verifier update PASSED; awaiting Sage gateway activation.';version=$spec.version;backup=$backup;production_analyzers_changed=$false;private_key_copied=$false}
}catch{Write-Json (Join-Path $pkg 'update-result.json') @{passed=$false;message=$_.Exception.Message};exit 1}
