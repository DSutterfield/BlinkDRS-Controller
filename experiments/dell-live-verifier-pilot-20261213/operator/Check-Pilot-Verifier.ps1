$ErrorActionPreference='Stop';$pkg=$PSScriptRoot;$root='C:\ProgramData\BlinkDRS\Verifier'
try{
 if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run only on Dell.'}
 $id=[Security.Principal.WindowsIdentity]::GetCurrent();$principal=[Security.Principal.WindowsPrincipal]::new($id)
 if(!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
  Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "'+$PSCommandPath+'"') -Verb RunAs -WindowStyle Hidden -Wait
  Get-Content -LiteralPath (Join-Path $pkg 'verifier-diagnostic.json');Read-Host 'Press Enter to close';exit
 }
 $svc=Get-CimInstance Win32_Service -Filter "Name='BlinkDRSVerifier'"
 $pidService=$svc.ProcessId
 function Samples {
  @(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -eq $pidService -or $_.ParentProcessId -eq $pidService } | ForEach-Object {
   [ordered]@{pid=$_.ProcessId;parent=$_.ParentProcessId;name=$_.Name;cpu_100ns=([uint64]$_.KernelModeTime+[uint64]$_.UserModeTime);read_bytes=$_.ReadTransferCount;write_bytes=$_.WriteTransferCount;created=$_.CreationDate}
  })
 }
 $before=Samples;Start-Sleep -Seconds 5;$after=Samples
 $protected=Get-Content -LiteralPath (Join-Path $root 'app/protected-files.json') -Raw|ConvertFrom-Json
 $app=@()
 foreach($v in $protected.PSObject.Properties){if($v.Name.StartsWith('app/')){$app+=@{name=$v.Name;matches=((Get-FileHash -LiteralPath (Join-Path $root $v.Name)).Hash -ieq $v.Value)}}}
 $events=@(Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=(Get-Date).AddMinutes(-30)} -MaxEvents 1000 -ErrorAction SilentlyContinue | Where-Object {$_.Message -match 'BlinkDRSVerifier|VerifierServiceHost'} | Select-Object -First 10 TimeCreated,Id,ProviderName,Message)
 $out=[ordered]@{read_only=$true;service_state=$svc.State;service_exit_code=$svc.ExitCode;pid=$pidService;before=$before;after=$after;protected_app_hashes=$app;status=(Get-Content -LiteralPath (Join-Path $root 'public/status.json') -Raw|ConvertFrom-Json);events=$events}
 [IO.File]::WriteAllText((Join-Path $pkg 'verifier-diagnostic.json'),($out|ConvertTo-Json -Depth 20))
}catch{[IO.File]::WriteAllText((Join-Path $pkg 'verifier-diagnostic.json'),(@{read_only=$true;error=$_.Exception.Message}|ConvertTo-Json));exit 1}
