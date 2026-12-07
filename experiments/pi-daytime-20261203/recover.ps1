param([switch]$ValidateOnly)
$ErrorActionPreference='Stop'
$state=Get-Content (Join-Path $PSScriptRoot 'control.json') -Raw|ConvertFrom-Json
if($state.recovery_task -ne 'BlinkDRS Pi-only test recovery 20261203'){throw 'Unexpected recovery task'}
if($ValidateOnly){[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'recovery-launch-validated.txt'),[DateTimeOffset]::UtcNow.ToString('o'));exit 0}
$receipt=[ordered]@{started_utc=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();helper_restart_requested=$false;pi_cleanup_ok=$false}
try {
 & 'C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/Control-Helper.ps1' -Action Start |Out-Null
 $receipt.helper_restart_requested=$true
 & dotnet 'C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll' (Join-Path $PSScriptRoot 'release-marker.sh') *> (Join-Path $PSScriptRoot 'recovery-pi.log')
 if($LASTEXITCODE -ne 0){throw 'Pi marker cleanup could not be verified'}
 $receipt.pi_cleanup_ok=$true
 $receipt.finished_utc=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
 $receipt|ConvertTo-Json|Set-Content (Join-Path $PSScriptRoot 'recovery-result.json')
 Unregister-ScheduledTask -TaskName $state.recovery_task -Confirm:$false
} catch {
 $receipt.error=$_.Exception.Message
 $receipt|ConvertTo-Json|Set-Content (Join-Path $PSScriptRoot 'recovery-result.json')
 throw
}
