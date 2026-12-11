# Read-only verifier installer progress1.0.0,2026-12-10. No process/service changes.
$ErrorActionPreference='Stop'
$pkg=$PSScriptRoot;$root=Join-Path $env:ProgramData 'BlinkDRS\Verifier'
if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run this check on Dell DRS01_SVR.'}
$principal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if(!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
 Write-Host 'Accept the administrator prompt for a read-only progress check. Leave the original installer open.'
 Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "'+$PSCommandPath+'"') -Verb RunAs -WindowStyle Hidden -Wait
 $result=Join-Path $pkg 'install-progress.json'
 if(Test-Path -LiteralPath $result){
  $v=Get-Content -LiteralPath $result -Raw|ConvertFrom-Json
  Write-Host $v.summary
  if($v.error){Write-Host $v.error -ForegroundColor Red}
 }else{Write-Host 'The progress check did not produce a report. Tell Sage.'}
 Read-Host 'Press Enter to close'
 exit
}
function Snapshot{
 $rows=@()
 $expected=Join-Path $pkg 'Install-Dell-Verifier.ps1'
 foreach($p in @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe'")){
  if($p.CommandLine -and $p.CommandLine.IndexOf($expected,[StringComparison]::OrdinalIgnoreCase) -ge 0){
   $proc=Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue
   if($proc){$rows+=@{pid=$p.ProcessId;cpu_seconds=$proc.TotalProcessorTime.TotalSeconds;working_set_bytes=$proc.WorkingSet64;read_bytes=[uint64]$p.ReadTransferCount;write_bytes=[uint64]$p.WriteTransferCount}}
  }
 }
 $runtime=Join-Path $root 'runtime';$count=0;$last=$null;$lastTime=[DateTime]::MinValue
 if(Test-Path -LiteralPath $runtime){
  foreach($path in [IO.Directory]::EnumerateFiles($runtime,'*',[IO.SearchOption]::AllDirectories)){
   $count++;$modified=[IO.File]::GetCreationTimeUtc($path)
   if($modified -gt $lastTime){$lastTime=$modified;$last=$path.Substring($runtime.Length).TrimStart('\')}
  }
 }
 $svc=Get-Service -Name BlinkDRSVerifier -ErrorAction SilentlyContinue
 # Count from the sealed installer inventory; avoid reparsing its large JSON here.
 $expectedCount=29975
 return @{utc=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();installer_processes=$rows;copied_files=$count;expected_files=$expectedCount;newest_created_runtime_file=$last;service_state=if($svc){[string]$svc.Status}else{'not_created'};completion_receipt=(Test-Path -LiteralPath (Join-Path $pkg 'install-receipt.json'));identity_ready=(Test-Path -LiteralPath (Join-Path $root 'public/role-public-key.json'))}
}
$out=@{version='1.0.0';read_only=$true}
try{
 $a=Snapshot;Start-Sleep -Seconds 10;$b=Snapshot;$cpu=0.0;$read=0L;$write=0L
 foreach($p in $b.installer_processes){
  $old=@($a.installer_processes|Where-Object {$_.pid -eq $p.pid})
  if($old.Count -eq 1){$cpu+=$p.cpu_seconds-$old[0].cpu_seconds;$read+=[long]$p.read_bytes-[long]$old[0].read_bytes;$write+=[long]$p.write_bytes-[long]$old[0].write_bytes}
 }
 $out.first=$a;$out.second=$b;$out.cpu_seconds_delta=$cpu;$out.read_bytes_delta=$read;$out.write_bytes_delta=$write
 $out.progress_observed=($b.copied_files -gt $a.copied_files -or $cpu -gt 0.05 -or $read -gt 0 -or $write -gt 0 -or $b.identity_ready)
 if($b.identity_ready){$out.summary='The verifier identity is ready; tell Sage to check the connection.'}
 elseif($out.progress_observed){$out.summary=('Installer activity observed. Runtime files: '+$b.copied_files+' / '+$b.expected_files+'. Leave the original window open.')}
 elseif($b.installer_processes.Count -eq 0){$out.summary='No installer process was found. Tell Sage; do not rerun the installer yet.'}
 else{$out.summary='No progress was observed during this short sample. Tell Sage; leave the original window open.'}
 $errorFile=Join-Path $pkg 'install-error.txt';if(Test-Path -LiteralPath $errorFile){$out.error=Get-Content -LiteralPath $errorFile -Raw}
}catch{$out.error=$_.Exception.Message;$out.summary='The progress check needs Sage to inspect its report.'}
$temp=Join-Path $pkg 'install-progress.json.partial';[IO.File]::WriteAllText($temp,($out|ConvertTo-Json -Depth 20));Move-Item -LiteralPath $temp -Destination (Join-Path $pkg 'install-progress.json') -Force
