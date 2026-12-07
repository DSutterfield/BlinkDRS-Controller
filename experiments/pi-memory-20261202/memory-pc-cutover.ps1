param([ValidateSet('Prepare','Stop','Install','Start','Verify','Rollback','Status')][string]$Action='Status')
$ErrorActionPreference='Stop'
$root='C:\Users\DanSu\AppData\Local\BlinkDRS\PCHelper'
$src=Join-Path $root 'versions\1.0.0\source'
$configPath=Join-Path $root 'config.json'
$backup=Join-Path $root 'backups\pi-memory-20261202'
$stageRoot=Split-Path -Parent $PSCommandPath
$files=[ordered]@{'animal_review_routes.py'='animal_review_routes_memory.py';'route_frame_store.py'='route_frame_store.py';'release_info.py'='memory-release-info.py';'pc_helper_background.py'='memory-pc-helper-background.py'}
function Write-Config($value) {
 $partial=$configPath+'.memory.partial'
 [IO.File]::WriteAllText($partial,($value|ConvertTo-Json -Depth 20))
 Move-Item -LiteralPath $partial -Destination $configPath -Force
}
function Hash($path) {(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()}
$cfg=Get-Content -LiteralPath $configPath -Raw|ConvertFrom-Json
if($Action -eq 'Prepare') {
 if(Test-Path -LiteralPath $backup){throw 'Existing cutover backup; inspect before reuse'}
 if($cfg.version -ne '1.0.62' -or @($cfg.source_sha256.PSObject.Properties).Count -ne 170){throw 'Unexpected installed helper baseline'}
 foreach($property in $cfg.source_sha256.PSObject.Properties){if((Hash (Join-Path $src $property.Name)) -ne $property.Value){throw "Installed source changed: $($property.Name)"}}
 if(Test-Path -LiteralPath (Join-Path $src 'route_frame_store.py')){throw 'New source module already exists'}
 New-Item -ItemType Directory -Path $backup|Out-Null
 Copy-Item -LiteralPath $configPath -Destination (Join-Path $backup 'config.json')
 foreach($name in $files.Keys){$target=Join-Path $src $name;if(Test-Path -LiteralPath $target){Copy-Item -LiteralPath $target -Destination (Join-Path $backup $name)}}
 Write-Output 'PC source and configuration verified and backed up; running helper unchanged'
} elseif($Action -eq 'Stop') {
 if(!(Test-Path -LiteralPath (Join-Path $backup 'config.json'))){throw 'Missing backup'}
 $cfg.enabled=$false;Write-Config $cfg
 Write-Output 'Graceful helper stop requested after remote lease drain'
} elseif($Action -eq 'Install') {
 $status=Get-Content -LiteralPath (Join-Path $cfg.data 'status.json') -Raw|ConvertFrom-Json
 if($cfg.enabled -or $status.state -ne 'stopped'){throw 'PC helper has not stopped gracefully'}
 if($cfg.version -ne '1.0.62'){throw 'PC helper baseline changed after backup'}
 foreach($property in $cfg.source_sha256.PSObject.Properties){if((Hash (Join-Path $src $property.Name)) -ne $property.Value){throw "Installed source changed before cutover: $($property.Name)"}}
 $pins=Get-Content -LiteralPath (Join-Path $stageRoot 'memory-paired-pins.json') -Raw|ConvertFrom-Json
 if(@($pins.PSObject.Properties).Count -ne 171){throw 'Unexpected paired pin count'}
 foreach($name in $files.Keys){
  $staged=Join-Path $stageRoot $files[$name]
  if((Hash $staged) -ne $pins.$name){throw "Staged hash differs: $name"}
  Copy-Item -LiteralPath $staged -Destination (Join-Path $src $name) -Force
 }
 foreach($property in $pins.PSObject.Properties){if((Hash (Join-Path $src $property.Name)) -ne $property.Value){throw "Paired source mismatch: $($property.Name)"}}
 $python=Join-Path $root 'versions\1.0.0\python\python.exe'
 & $python -B -c 'import pathlib,sys; [compile(pathlib.Path(p).read_text(),p,"exec") for p in sys.argv[1:]]' @($files.Keys|ForEach-Object{Join-Path $src $_})
 if($LASTEXITCODE -ne 0){throw 'PC source syntax failed'}
 $cfg.source_sha256=$pins;$cfg.version='1.0.63';$cfg.date_updated='2026-12-02';Write-Config $cfg
 Write-Output 'PC helper paired source installed and verified; remains stopped'
} elseif($Action -eq 'Start') {
 $offsets=[ordered]@{}
 foreach($number in 1..3){$log=Join-Path $cfg.data "logs/slot-$number.log";$offsets["$number"]=(Get-Item -LiteralPath $log).Length}
 [ordered]@{utc=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();offsets=$offsets}|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $stageRoot 'memory-pc-start.json')
 $cfg.enabled=$true;Write-Config $cfg
 Start-ScheduledTask -TaskName 'BlinkDRS PC Analysis Helper'
 Write-Output 'PC helper started using its existing scheduled task'
} elseif($Action -eq 'Verify') {
 $status=Get-Content -LiteralPath (Join-Path $cfg.data 'status.json') -Raw|ConvertFrom-Json
 if(!$cfg.enabled -or $cfg.version -ne '1.0.63' -or $status.version -ne '1.0.63' -or $status.state -ne 'running' -or ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds()-$status.updated_at) -gt 15){throw 'New helper is not running/fresh'}
 if(@($status.slots.PSObject.Properties).Count -ne 3 -or @($status.slots.PSObject.Properties|Where-Object{!$_.Value.alive}).Count -ne 0){throw 'Three live slots required'}
 foreach($property in $cfg.source_sha256.PSObject.Properties){if((Hash (Join-Path $src $property.Name)) -ne $property.Value){throw "Installed source mismatch: $($property.Name)"}}
 $pins=Get-Content -LiteralPath (Join-Path $stageRoot 'memory-paired-pins.json') -Raw|ConvertFrom-Json
 foreach($property in $pins.PSObject.Properties){if($cfg.source_sha256.($property.Name) -ne $property.Value){throw 'PC source contract differs from Pi manifest'}}
 $start=Get-Content -LiteralPath (Join-Path $stageRoot 'memory-pc-start.json') -Raw|ConvertFrom-Json
 foreach($number in 1..3){
  $log=Join-Path $cfg.data "logs/slot-$number.log";$stream=[IO.File]::Open($log,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
  try{$offset=[long]$start.offsets."$number";$stream.Position=if($stream.Length -lt $offset){0}else{$offset};$reader=[IO.StreamReader]::new($stream);$new=$reader.ReadToEnd()}finally{$stream.Dispose()}
  if($new -notmatch "Ready: slot .*slot-$number;"){throw "Slot $number has not completed model/source verification"}
 }
 $receipt=[ordered]@{passed=$true;version=$status.version;source_pins=@($cfg.source_sha256.PSObject.Properties).Count;paired_pin_manifest_sha256=(Hash (Join-Path $stageRoot 'memory-paired-pins.json'));slots=3;model_ready_slots=3;pid=$status.pid;updated_at=$status.updated_at;backup=$backup;utc=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()}
 $receipt|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $stageRoot 'memory-pc-verified.json');$receipt|ConvertTo-Json
} elseif($Action -eq 'Rollback') {
 $status=Get-Content -LiteralPath (Join-Path $cfg.data 'status.json') -Raw|ConvertFrom-Json
 if($status.state -ne 'stopped'){throw 'Stop helper gracefully before rollback'}
 foreach($name in $files.Keys){
  $saved=Join-Path $backup $name;$target=Join-Path $src $name
  if(Test-Path -LiteralPath $saved){Copy-Item -LiteralPath $saved -Destination $target -Force}
  elseif($name -eq 'route_frame_store.py' -and (Test-Path -LiteralPath $target)){Remove-Item -LiteralPath $target}
 }
 $old=Get-Content -LiteralPath (Join-Path $backup 'config.json') -Raw|ConvertFrom-Json;$old.enabled=$false;Write-Config $old
 Write-Output 'PC source/configuration restored; remains stopped for paired recovery'
} else {
 Get-Content -LiteralPath (Join-Path $cfg.data 'status.json')
}
