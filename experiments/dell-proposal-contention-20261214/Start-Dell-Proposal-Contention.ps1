# Private same-clip thread recognition qualification1.0.0, December14,2026.
$ErrorActionPreference='Stop'
try {
 if($env:COMPUTERNAME -ine 'DRS01_SVR'){throw 'Run this file on Dell DRS01_SVR.'}
 $manifest=Get-Content (Join-Path $PSScriptRoot 'package-hashes.json') -Raw|ConvertFrom-Json
 foreach($item in $manifest.PSObject.Properties){
  if([IO.Path]::GetFileName($item.Name) -ne $item.Name){throw 'Unexpected package path'}
  if((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot $item.Name)).Hash -ine $item.Value){throw ('Package integrity mismatch: '+$item.Name)}
 }
 $python=Join-Path $env:LOCALAPPDATA 'BlinkDRS/DellBenchmark/runtime/python/python.exe'
 & $python -B (Join-Path $PSScriptRoot 'dell_ssd_test.py') 2>&1|Tee-Object -FilePath (Join-Path $PSScriptRoot 'profile-console.log')
 if($LASTEXITCODE -ne 0){throw 'Private profiling stopped. Evidence is retained; production configuration is unchanged.'}
 Write-Host 'Private profiling complete. Sage will check exact packets and resume live claims.'
}catch{Write-Host $_ -ForegroundColor Red}
Read-Host 'Press Enter to close'
