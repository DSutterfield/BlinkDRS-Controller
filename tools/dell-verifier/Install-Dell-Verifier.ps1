# Protected Dell verifier1.0.0,2026-12-10. Adds ONLY the verifier service.
$ErrorActionPreference='Stop'
$pkg=$PSScriptRoot;$service='BlinkDRSVerifier';$root=Join-Path $env:ProgramData 'BlinkDRS\Verifier';$owned=$false
function Json($p,$v){$tmp=$p+'.install.partial';[IO.File]::WriteAllText($tmp,($v|ConvertTo-Json -Depth 70));Move-Item -LiteralPath $tmp -Destination $p -Force}
function Run-Sc([string[]]$a){& "$env:SystemRoot\System32\sc.exe" @a|Out-Null;if($LASTEXITCODE -ne 0){throw 'Verifier service configuration failed'}}
function Secure($path,$sid,$rights,$userRead=$null){
 $acl=[Security.AccessControl.DirectorySecurity]::new();$acl.SetAccessRuleProtection($true,$false);$acl.SetOwner([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'))
 $inherit=[Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit
 foreach($id in @('S-1-5-18','S-1-5-32-544')){$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new($id),'FullControl',$inherit,'None','Allow'))}
 $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,$rights,$inherit,'None','Allow'))
 if($userRead){$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($userRead,'ReadAndExecute',$inherit,'None','Allow'))}
 Set-Acl -LiteralPath $path -AclObject $acl
}
try{
 if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run only on Dell DRS01_SVR.'}
 $identity=[Security.Principal.WindowsIdentity]::GetCurrent();$admin=[Security.Principal.WindowsPrincipal]::new($identity)
 if(!$admin.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
  Write-Host 'Accept the administrator prompt. Protected runtime setup may take a few minutes; the three analyzers continue.'
  Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "'+$PSCommandPath+'"') -Verb RunAs -WindowStyle Hidden -Wait
  $errorFile=Join-Path $pkg 'install-error.txt'
  if(Test-Path -LiteralPath $errorFile){Write-Host (Get-Content -LiteralPath $errorFile -Raw) -ForegroundColor Red}else{Write-Host 'Protected verifier installer finished. Tell Sage whether the public identity is ready.'}
  Read-Host 'Press Enter to close'
  exit
 }
 $manifest=Get-Content -LiteralPath (Join-Path $pkg 'installer-hashes.json') -Raw|ConvertFrom-Json
 foreach($v in $manifest.PSObject.Properties){if([IO.Path]::GetFileName($v.Name) -ne $v.Name -or (Get-FileHash -LiteralPath (Join-Path $pkg $v.Name)).Hash -ine $v.Value){throw ('Installer integrity failure: '+$v.Name)}}
 $install=Get-Content -LiteralPath (Join-Path $pkg 'install.json') -Raw|ConvertFrom-Json
 if((Get-Service -Name $service -ErrorAction SilentlyContinue) -or (Test-Path -LiteralPath $root)){throw 'Verifier already exists; Sage must inspect it before any update.'}
 $prod=$install.analyzer_root;$cfg=Get-Content -LiteralPath (Join-Path $prod 'config.json') -Raw|ConvertFrom-Json
 if(!$cfg.enabled -or $cfg.max_slots -ne 3){throw 'Expected three active analyzer workers; no analyzer settings were changed.'}
 [Diagnostics.Process]::GetCurrentProcess().PriorityClass='BelowNormal'
 $source=$install.runtime_source
 foreach($v in $install.source_pins.PSObject.Properties){if((Get-FileHash -LiteralPath (Join-Path $source ('source/'+$v.Name))).Hash -ine $v.Value){throw 'Native source pin changed'}}
 $parent=Split-Path $root
 if((Test-Path -LiteralPath $parent) -and ((Get-Item -LiteralPath $parent).Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Verifier parent must not be a reparse point'}
 New-Item -ItemType Directory -Path $root -Force|Out-Null;$owned=$true
 # Register but do not start until code, runtime and ACL verification completes.
 Run-Sc @('create',$service,'binPath=',('"'+(Join-Path $root 'VerifierServiceHost.exe')+'"'),'start=','delayed-auto','obj=',('NT SERVICE\'+$service),'DisplayName=','BlinkDRS Protected Verifier')
 $sid=([Security.Principal.NTAccount]::new('NT SERVICE',$service)).Translate([Security.Principal.SecurityIdentifier])
 Secure $root $sid 'ReadAndExecute'
 foreach($dir in @('app','runtime','keys','data','data\jobs','data\blobs','public')){New-Item -ItemType Directory -Path (Join-Path $root $dir) -Force|Out-Null}
 Secure (Join-Path $root 'keys') $sid 'Modify'
 Secure (Join-Path $root 'data') $sid 'Modify'
 Secure (Join-Path $root 'public') $sid 'Modify' $identity.User
 Write-Host 'Copying and checking the protected verifier runtime. Existing analyzers keep running.'
 $protected=@{};$runtimeFiles=Get-Content -LiteralPath (Join-Path $pkg 'runtime-files.json') -Raw|ConvertFrom-Json
 foreach($v in $runtimeFiles.PSObject.Properties){
  $rel=$v.Name.Replace('/','\');if([IO.Path]::IsPathRooted($rel) -or $rel.Split('\') -contains '..'){throw 'Unsafe runtime path'}
  $from=if($rel.StartsWith('ssh\')){Join-Path $prod ('transport\'+$rel.Substring(4))}else{Join-Path $source $rel}
  if((Get-FileHash -LiteralPath $from).Hash -ine $v.Value){throw ('Runtime input changed: '+$rel)}
  $to=Join-Path $root ('runtime\'+$rel);New-Item -ItemType Directory -Path (Split-Path $to) -Force|Out-Null;Copy-Item -LiteralPath $from -Destination $to
  if((Get-FileHash -LiteralPath $to).Hash -ine $v.Value){throw ('Runtime copy mismatch: '+$rel)}
  $protected['runtime/'+$v.Name]=$v.Value
 }
 foreach($name in $install.app_files){Copy-Item -LiteralPath (Join-Path $pkg $name) -Destination (Join-Path $root ('app/'+$name));$protected['app/'+$name]=(Get-FileHash -LiteralPath (Join-Path $root ('app/'+$name))).Hash.ToLowerInvariant()}
 $configuration=[ordered]@{version='1.0.0';date_updated='2026-12-10';mode='qualification';host=$install.host;port=$install.port;username='blink-verifier';host_key_type=$install.host_key_type;role='dell-verifier-v1';service_sid=$sid.Value;analyzer_root=$prod}
 Json (Join-Path $root 'app/service.json') $configuration;$protected['app/service.json']=(Get-FileHash -LiteralPath (Join-Path $root 'app/service.json')).Hash.ToLowerInvariant()
 # Read-only status access; analyzer keys remain protected by their explicit ACL.
 $acl=Get-Acl -LiteralPath $prod;Json (Join-Path $root 'public/analyzer-acl-before.json') @{path=$prod;sddl=$acl.Sddl}
 $rule=[Security.AccessControl.FileSystemAccessRule]::new($sid,'ReadAndExecute',([Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit),'None','Allow');$acl.AddAccessRule($rule);Set-Acl -LiteralPath $prod -AclObject $acl
 Add-Type -TypeDefinition (Get-Content -LiteralPath (Join-Path $pkg 'VerifierServiceHost.cs') -Raw) -ReferencedAssemblies @('System.dll','System.Core.dll','System.ServiceProcess.dll') -OutputAssembly (Join-Path $root 'VerifierServiceHost.exe') -OutputType WindowsApplication
 $protected['VerifierServiceHost.exe']=(Get-FileHash -LiteralPath (Join-Path $root 'VerifierServiceHost.exe')).Hash.ToLowerInvariant()
 # New code/runtime trees inherit ONLY the protected root ACL; strip any
 # source ACL/owner carried by file-copy APIs before the service can start.
 foreach($tree in @((Join-Path $root 'app'),(Join-Path $root 'runtime'))){
  & "$env:SystemRoot\System32\icacls.exe" $tree /reset /T /Q|Out-Null
  if($LASTEXITCODE -ne 0){throw 'Protected runtime ACL reset failed'}
 }
 $allowed=@('S-1-5-18','S-1-5-32-544',$sid.Value)
 foreach($path in @($root,(Join-Path $root 'app'),(Join-Path $root 'keys'))){
  $a=Get-Acl -LiteralPath $path
  foreach($ace in $a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])){if($ace.AccessControlType -eq 'Allow' -and $ace.IdentityReference.Value -notin $allowed){throw 'Unexpected verifier ACL principal'}}
 }
 Json (Join-Path $root 'public/protection.json') @{version='1.0.0';service_sid=$sid.Value;root_sddl=(Get-Acl -LiteralPath $root).Sddl;keys_sddl=(Get-Acl -LiteralPath (Join-Path $root 'keys')).Sddl;code_owner='S-1-5-32-544';analyzer_key_reused=$false;runtime_private_copy=$true}
 Json (Join-Path $root 'app/protected-files.json') $protected
 $receipt=[ordered]@{version='1.0.0';date_updated='2026-12-10';installed=$true;service=$service;service_sid=$sid.Value;root=$root;mode='qualification';status_share='\\DRS01_SVR\BlinkDRSVerifier';production_workers=3;private_key_copied=$false}
 Json (Join-Path $root 'public/install-receipt.json') $receipt;Json (Join-Path $pkg 'install-receipt.json') $receipt
 & "$env:SystemRoot\System32\icacls.exe" $root /setowner '*S-1-5-32-544' /T /Q|Out-Null
 if($LASTEXITCODE -ne 0){throw 'Protected code ownership failed'}
 $share=Get-SmbShare -Name 'BlinkDRSVerifier' -ErrorAction SilentlyContinue
 if($share){throw 'Verifier status share already exists; inspect before continuing.'}
 New-SmbShare -Name 'BlinkDRSVerifier' -Path (Join-Path $root 'public') -ReadAccess $identity.Name -EncryptData $true -FolderEnumerationMode AccessBased|Out-Null
 Run-Sc @('failure',$service,'reset=','86400','actions=','restart/60000/restart/60000/restart/60000')
 Start-Service -Name $service
 Write-Host 'Protected verifier installed. Waiting for its dedicated public identity...'
 $end=(Get-Date).AddMinutes(3)
 while((Get-Date) -lt $end){
  if(Test-Path -LiteralPath (Join-Path $root 'public/role-public-key.json')){Write-Host 'Protected verifier installed; public identity ready. Tell Sage. No live verification has moved.' -ForegroundColor Green;break}
  Start-Sleep -Seconds 2
 }
 if(!(Test-Path -LiteralPath (Join-Path $root 'public/role-public-key.json'))){throw 'Verifier identity is not ready; preserve this window and tell Sage.'}
}catch{
 if($owned){Stop-Service -Name $service -ErrorAction SilentlyContinue}
 Write-Host $_ -ForegroundColor Red
 [IO.File]::WriteAllText((Join-Path $pkg 'install-error.txt'),$_.Exception.Message)
}
# Elevated worker exits so the original visible launcher can report completion.
