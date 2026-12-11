$ErrorActionPreference='Stop'
try {
 if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run this file on Dell DRS01_SVR.'}
 $root=Join-Path $env:LOCALAPPDATA 'BlinkDRS\DellBenchmark\offload-safety-20261210'
 $hashes=Get-Content (Join-Path $PSScriptRoot 'launcher-hashes.json') -Raw | ConvertFrom-Json
 foreach($entry in $hashes.PSObject.Properties){
  if((Get-FileHash -LiteralPath (Join-Path $root $entry.Name)).Hash -ine $entry.Value){throw ('Shadow launcher integrity mismatch: '+$entry.Name)}
 }
 $python=Join-Path $env:LOCALAPPDATA 'BlinkDRS\DellBenchmark\runtime\python\python.exe'
 & $python -B (Join-Path $root 'dell_parent.py')
 if($LASTEXITCODE -ne 0){throw 'Private shadow launcher failed; production is unchanged.'}
}catch{Write-Host $_ -ForegroundColor Red}
Read-Host 'Press Enter to close'
